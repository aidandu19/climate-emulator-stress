"""CPU path: a pattern-scaling climate emulator fitted on 45 years of ERA5.

No GPU needed. Instead of a neural emulator re-simulating the atmosphere, we
learn, for every 1.5 degree grid cell, how each hazard index has moved per
degree of global warming over 1979-2022 (ERA5 reanalysis, WeatherBench 2
copy on public Google Cloud storage). Then we replay each of the last ten
years (2013-2022) in a world 1 C and 2 C warmer than today.

  member k  = calendar year 2013+k as observed       -> baseline
            + slope (bootstrap draw k) x dGMST       -> scenario

Writes the same files gpu/reduce.py writes, so build_site.py and the site
work unchanged: hazards_{base,plus1,plus2}.nc, frames_{base,plus2}.npz, land.npz
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import sys
import time
from pathlib import Path

import numpy as np
import requests
import xarray as xr
from numcodecs import Blosc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from emustress.hazards import compute_indices  # noqa: E402

URL = ("https://storage.googleapis.com/weatherbench2/datasets/era5/"
       "1959-2023_01_10-6h-240x121_equiangular_with_poles_conservative.zarr")
CH = 8               # time steps per chunk
T0 = np.datetime64("1959-01-01T00")
BLOSC = Blosc()
S = requests.Session()
S.mount("https://", requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=32))


def get(path: str) -> bytes:
    for attempt in range(5):
        try:
            r = S.get(f"{URL}/{path}", timeout=60)
            r.raise_for_status()
            return r.content
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def arr(path: str, shape, dtype="<f4") -> np.ndarray:
    return np.frombuffer(BLOSC.decode(get(path)), dtype=dtype).reshape(shape)


def year_block(var: str, year: int, pool) -> np.ndarray:
    """All 6-hourly steps of one calendar year, shape (time, lon, lat)."""
    i0 = int((np.datetime64(f"{year}-01-01T00") - T0) / np.timedelta64(6, "h"))
    i1 = int((np.datetime64(f"{year + 1}-01-01T00") - T0) / np.timedelta64(6, "h"))
    chunks = range(i0 // CH, (i1 - 1) // CH + 1)
    parts = list(pool.map(lambda c: arr(f"{var}/{c}.0.0", (CH, 240, 121)), chunks))
    block = np.concatenate(parts)
    off = i0 - chunks[0] * CH
    return block[off:off + (i1 - i0)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--first", type=int, default=1979)
    ap.add_argument("--last", type=int, default=2022)
    ap.add_argument("--recent", type=int, default=10)
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    cache = a.out / "annual_indices.nc"

    lat = arr("latitude/0", (121,), "<f8")
    lon = arr("longitude/0", (240,), "<f8")
    lsm = arr("land_sea_mask/0.0", (240, 121))
    np.savez_compressed(a.out / "land.npz", land=(lsm.T > 0.5).astype("uint8"), lat=lat, lon=lon)
    w = np.cos(np.deg2rad(lat))[None, :] * np.ones((240, 1))
    w /= w.sum()

    years = list(range(a.first, a.last + 1))
    if cache.exists():
        ann = xr.open_dataset(cache).load()
    else:
        per_year, gmst = [], []
        with cf.ThreadPoolExecutor(a.workers) as pool:
            for y in years:
                t = time.time()
                T = year_block("2m_temperature", y, pool)
                P = year_block("total_precipitation_6hr", y, pool)
                gmst.append(float((T.mean(0) * w).sum()) - 273.15)
                dims = ("sample", "time", "lat", "lon")
                co = {"sample": [0], "time": np.arange(T.shape[0]), "lat": lat, "lon": lon}
                Td = xr.DataArray(T.transpose(0, 2, 1)[None], co, dims)
                Pd = xr.DataArray((np.maximum(P, 0) * 1000.0 / 21600.0).transpose(0, 2, 1)[None], co, dims)
                per_year.append(compute_indices(Td, Pd).isel(sample=0, drop=True))
                if y == a.last:  # frames for the globe: weekly mean of the latest year
                    daily = Td.isel(sample=0).coarsen(time=4, boundary="trim").mean() - 273.15
                    np.save(a.out / "latest_daily.npy", daily.values.astype("float32"))
                print(y, f"GMST {gmst[-1]:.2f}C", f"{time.time() - t:.0f}s", flush=True)
        ann = xr.concat(per_year, dim=xr.DataArray(years, dims="year", name="year"))
        ann["gmst"] = ("year", np.array(gmst))
        ann.to_netcdf(cache)

    # Pattern scaling: per-cell OLS slope of each index on GMST, bootstrapped.
    g = ann["gmst"].values
    recent = years[-a.recent:]
    rng = np.random.default_rng(42)
    n_mem = a.recent
    names = [v for v in ann.data_vars if v != "gmst"]
    slopes = {}
    for k in range(n_mem):
        idx = rng.integers(0, len(years), len(years)) if k else np.arange(len(years))
        gx = g[idx] - g[idx].mean()
        for v in names:
            Y = ann[v].values[idx]
            Y = Y - Y.mean(0)
            slopes.setdefault(v, []).append(np.tensordot(gx, Y, axes=(0, 0)) / (gx ** 2).sum())
    # v2 "perturbed observations": shift each recent year's actual 6-hourly
    # weather by the local warming pattern instead of extrapolating index counts
    # (v1, which produced absurd -100% farm losses; see docs/ITERATION_LOG.md).
    def smooth(a, k):
        pad = np.pad(a, ((k, k), (0, 0)), mode="edge")
        pad = np.concatenate([pad[:, -k:], pad, pad[:, :k]], axis=1)  # wrap lon
        out = np.zeros_like(a)
        for di in range(-k, k + 1):
            for dj in range(-k, k + 1):
                out += pad[k + di:k + di + a.shape[0], k + dj:k + dj + a.shape[1]]
        return out / (2 * k + 1) ** 2

    tsl = [smooth(x, 1) for x in slopes["tmean"]]
    pmean = np.maximum(ann["precip"].values.mean(0), 50.0)
    psl = [np.clip(smooth(x / pmean, 3), -0.07, 0.07) for x in slopes["precip"]]

    out = {n: [] for n in ("base", "plus1", "plus2")}
    with cf.ThreadPoolExecutor(a.workers) as pool:
        for k, y in enumerate(recent):
            T = year_block("2m_temperature", y, pool).transpose(0, 2, 1)
            P = np.maximum(year_block("total_precipitation_6hr", y, pool), 0).transpose(0, 2, 1) * 1000.0 / 21600.0
            co = {"sample": [k], "time": np.arange(T.shape[0]), "lat": lat, "lon": lon}
            dims = ("sample", "time", "lat", "lon")
            for name, dg in (("base", 0.0), ("plus1", 1.0), ("plus2", 2.0)):
                Td = xr.DataArray((T + dg * tsl[k])[None], co, dims)
                Pd = xr.DataArray((P * (1 + dg * psl[k]))[None], co, dims)
                out[name].append(compute_indices(Td, Pd))
            print("replayed", y, flush=True)
    for name, parts in out.items():
        ds = xr.concat(parts, "sample")
        ds.attrs.update(scenario=name, n_years=1.0)
        ds.to_netcdf(a.out / f"hazards_{name}.nc")
    slopes["tmean"] = tsl

    # Globe frames: the latest observed year, and the same year shifted by the
    # per-cell mean-temperature pattern for +2 C. Quantised to uint8.
    daily = np.load(a.out / "latest_daily.npy")  # (day, lat, lon)
    tslope = np.median(np.stack(slopes["tmean"]), 0)
    for name, dg in [("base", 0.0), ("plus2", 2.0)]:
        q = np.clip((daily + tslope * dg + 40) / 85 * 255, 0, 255).astype("uint8")
        np.savez_compressed(a.out / f"frames_{name}.npz", t2m=q, lat=lat, lon=lon, tmin=-40.0, tmax=45.0)
    land_slope = float(np.median(tslope[lsm.T > 0.5]))
    meta = {"method": "pattern scaling on ERA5", "years": [a.first, a.last], "recent": recent,
            "gmst_trend_per_decade": float(np.polyfit(years, g, 1)[0] * 10),
            "land_warming_per_degree_global": land_slope}
    (a.out / "meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
