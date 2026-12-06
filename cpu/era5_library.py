"""Replay library: all 44 ERA5 years, moved to today's climate, at +0/+1/+2 C.

Why every year: El Nino and La Nina change weather around the world, and the
record holds 3 super El Ninos, 6 El Ninos and 9 La Ninas since 1979. Replaying
each year lets the site condition on the ENSO phase, and 44 hottest days per
site are enough for a 1-in-50-year estimate.

  shift(year, dG) = local pattern x (trend GMST in 2022 - trend GMST in year + dG)

The trend line (not the raw GMST) is used, so El Nino's own global warmth is
kept in the replay rather than subtracted out.

Also saves 6-hourly windows of famous events (heatwaves, hurricanes) for the
animated globe, moved to today's climate.

Outputs in --out:
  library.nc     (year, dg, lat, lon) for each hazard index
  patterns.nc    per-cell warming and rain patterns
  enso.json      ENSO phase per replay year
  event_<id>.npz 6-hourly T2m and precipitation for each event
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import sys
from pathlib import Path

import numpy as np
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from era5_pattern import T0, arr, year_block  # noqa: E402
from emustress.hazards import compute_indices  # noqa: E402

# NOAA CPC Oceanic Nino Index episodes, labelled by the calendar year after the
# winter peak (when the global impact lands). Weak events are left out of both
# lists and out of "neutral", so each group is clean.
ENSO = {
    "super_nino": [1983, 1998, 2016],
    "nino": [1987, 1988, 1992, 1995, 2003, 2010],
    "nina": [1989, 1999, 2000, 2008, 2011, 2012, 2018, 2021, 2022],
    "neutral": [1979, 1981, 1982, 1986, 1990, 1991, 1993, 1994, 1997, 2002, 2004, 2013, 2014, 2020],
}

EVENTS = {
    "eu2003": ("2003-07-28", "2003-08-16", "European heatwave, August 2003", 10.0, 47.0),
    "ru2010": ("2010-07-18", "2010-08-12", "Russian heatwave, summer 2010", 40.0, 55.0),
    "pnw2021": ("2021-06-20", "2021-07-04", "Pacific Northwest heat dome, June 2021", -120.0, 48.0),
    "atl2017": ("2017-08-22", "2017-09-14", "Hurricanes Harvey and Irma, 2017", -80.0, 25.0),
    "sasia2022": ("2022-04-20", "2022-05-10", "India and Pakistan heatwave, spring 2022", 73.0, 27.0),
    "nino2015": ("2015-12-01", "2015-12-31", "Super El Nino peak, December 2015", -150.0, 0.0),
}


def smooth(a, k):
    pad = np.pad(a, ((k, k), (0, 0)), mode="edge")
    pad = np.concatenate([pad[:, -k:], pad, pad[:, :k]], axis=1)
    out = np.zeros_like(a)
    for di in range(-k, k + 1):
        for dj in range(-k, k + 1):
            out += pad[k + di:k + di + a.shape[0], k + dj:k + dj + a.shape[1]]
    return out / (2 * k + 1) ** 2


def window(var, start, end, pool):
    i0 = int((np.datetime64(start + "T00") - T0) / np.timedelta64(6, "h"))
    i1 = int((np.datetime64(end + "T00") - T0) / np.timedelta64(6, "h"))
    ch = range(i0 // 8, (i1 - 1) // 8 + 1)
    block = np.concatenate(list(pool.map(lambda c: arr(f"{var}/{c}.0.0", (8, 240, 121)), ch)))
    return block[i0 - ch[0] * 8:i0 - ch[0] * 8 + (i1 - i0)].transpose(0, 2, 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reduced", type=Path, default=Path("data/reduced"), help="holds annual_indices.nc from era5_pattern.py")
    ap.add_argument("--out", type=Path, default=Path("data/library"))
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    ann = xr.open_dataset(a.reduced / "annual_indices.nc").load()
    years = ann["year"].values.tolist()
    g = ann["gmst"].values
    gx = g - g.mean()
    def slope(v):
        Y = ann[v].values - ann[v].values.mean(0)
        return np.tensordot(gx, Y, axes=(0, 0)) / (gx ** 2).sum()
    tsl = smooth(slope("tmean"), 1)
    pmean = np.maximum(ann["precip"].values.mean(0), 50.0)
    psl = np.clip(smooth(slope("precip") / pmean, 3), -0.07, 0.07)
    trend = np.polyval(np.polyfit(years, g, 1), years)
    to_now = {y: float(trend[-1] - trend[i]) for i, y in enumerate(years)}
    lat = arr("latitude/0", (121,), "<f8")
    lon = arr("longitude/0", (240,), "<f8")
    xr.Dataset({"tslope": (("lat", "lon"), tsl.astype("float32")), "pslope": (("lat", "lon"), psl.astype("float32"))},
               coords={"lat": lat, "lon": lon}).to_netcdf(a.out / "patterns.nc")

    dgs = [0.0, 1.0, 2.0]
    lib = a.out / "library.nc"
    if not lib.exists():
        rows = []
        with cf.ThreadPoolExecutor(a.workers) as pool:
            for y in years:
                T = year_block("2m_temperature", y, pool).transpose(0, 2, 1)
                P = np.maximum(year_block("total_precipitation_6hr", y, pool), 0).transpose(0, 2, 1) * 1000.0 / 21600.0
                co = {"sample": [0], "time": np.arange(T.shape[0]), "lat": lat, "lon": lon}
                per = []
                for dg in dgs:
                    s = to_now[y] + dg
                    Td = xr.DataArray((T + tsl * s)[None], co, ("sample", "time", "lat", "lon"))
                    Pd = xr.DataArray((P * np.maximum(1 + psl * s, 0))[None], co, ("sample", "time", "lat", "lon"))
                    per.append(compute_indices(Td, Pd).isel(sample=0, drop=True))
                rows.append(xr.concat(per, dim=xr.DataArray(dgs, dims="dg", name="dg")))
                print("year", y, f"shifted {to_now[y]:+.2f} C to today", flush=True)
        ds = xr.concat(rows, dim=xr.DataArray(years, dims="year", name="year"))
        ds.to_netcdf(lib)

    phase = {y: p for p, ys in ENSO.items() for y in ys}
    (a.out / "enso.json").write_text(json.dumps({"groups": ENSO, "by_year": {str(y): phase.get(y, "weak") for y in years}}, indent=1))

    with cf.ThreadPoolExecutor(a.workers) as pool:
        for eid, (start, end, title, *_c) in EVENTS.items():
            if (a.out / f"event_{eid}.npz").exists():
                continue
            y = int(start[:4])
            T = window("2m_temperature", start, end, pool) + tsl * to_now[y]
            P = np.maximum(window("total_precipitation_6hr", start, end, pool), 0) * np.maximum(1 + psl * to_now[y], 0)
            np.savez_compressed(a.out / f"event_{eid}.npz", t2m=T.astype("float32"), tp=P.astype("float32"),
                                start=start, title=title, lat=lat, lon=lon)
            print("event", eid, T.shape, flush=True)


if __name__ == "__main__":
    main()
