"""Reduced emulator output -> compact files the static site loads.

Inputs (from gpu/reduce.py): hazards_{base,plus1,plus2}.nc, frames_*.npz
Outputs in site/data/:
  results.json   portfolio + per-asset impacts (median and spread over members)
  fields.png     uint8 global delta maps (plus2 - base), see results.json["fields"]
  frames_*.png   uint8 weekly 2 m temperature frames for the globe
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from PIL import Image

from .loss import PARAMS, portfolio_impact


def write_png(path: Path, a: np.ndarray) -> None:
    """uint8 array of any rank -> lossless greyscale PNG, last axis = width."""
    a = np.ascontiguousarray(a, dtype="uint8").reshape(-1, a.shape[-1])
    Image.fromarray(a, mode="L").save(path, optimize=True)

SCENARIOS = ["plus1", "plus2"]
FIELD_SPECS = {  # name: (index, kind, lo, hi)
    "dtmax": ("tmax_mean", "abs", -1.0, 4.0),
    "dhot": ("hot_days_35", "abs", -10.0, 60.0),
    "dcdd": ("cdd18", "abs", -100.0, 900.0),
    "dprecip": ("precip", "pct", -40.0, 40.0),
}


def q8(a: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return np.clip(np.round((a - lo) / (hi - lo) * 254), 0, 254).astype("uint8")


def summarise(df: pd.DataFrame, pf: pd.DataFrame) -> list[dict]:
    out = []
    for a in pf.itertuples():
        d = df[df.id == a.id]
        drv = {c[4:]: float(d[c].median()) for c in d.columns if c.startswith("drv:") and d[c].notna().any()}
        h0 = {c[3:]: round(float(d[c].median()), 2) for c in d.columns if c.startswith("h0:")}
        h1 = {c[3:]: round(float(d[c].median()), 2) for c in d.columns if c.startswith("h1:")}
        out.append({
            "id": a.id,
            "noi_med": float(d.noi_pct.median()),
            "noi_lo": float(d.noi_pct.min()),
            "noi_hi": float(d.noi_pct.max()),
            "nav_med": float(d.nav_musd.median()),
            "members": [round(float(x), 5) for x in d.noi_pct],
            "drivers": drv, "h0": h0, "h1": h1,
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("reduced", type=Path)
    ap.add_argument("--portfolio", type=Path, default=Path("portfolio/sample_portfolio.csv"))
    ap.add_argument("--out", type=Path, default=Path("site/data"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    pf = pd.read_csv(a.portfolio)
    base = xr.open_dataset(a.reduced / "hazards_base.nc")
    mp = a.reduced / "meta.json"
    meta_in = json.loads(mp.read_text()) if mp.exists() else {}
    if meta_in.get("method", "").startswith("pattern"):
        meta_in["model"] = "Pattern-scaling emulator fitted per 1.5 degree cell on ERA5 1979-2022"
        meta_in["forcing"] = "each of 2013-2022 replayed with +1 C and +2 C more global warming"
    res = {
        "meta": {
            "model": meta_in.get("model", "ACE2-ERA5 (Ai2), 1 deg, 6-hourly"),
            "forcing": meta_in.get("forcing", "observed 2001-2010 SST and sea ice, +0/+1/+2 C uniform SST offset"),
            "members": int(base.sizes["sample"]),
            "years": float(base.attrs.get("n_years", 1)),
            "extra": meta_in,
        },
        "assets": pf.to_dict("records"),
        "scenarios": {},
        "params": PARAMS,
    }
    for s in SCENARIOS:
        p = a.reduced / f"hazards_{s}.nc"
        if not p.exists():
            continue
        scen = xr.open_dataset(p)
        df = portfolio_impact(pf, base, scen)
        per_member = df.groupby("member").nav_musd.sum()
        res["scenarios"][s] = {
            "assets": summarise(df, pf),
            "nav_total_med": float(per_member.median()),
            "nav_total_members": [float(x) for x in per_member],
        }

    # Global delta maps for the strongest scenario, ensemble median.
    top = xr.open_dataset(a.reduced / f"hazards_{SCENARIOS[-1]}.nc")
    b, t = base.median("sample"), top.median("sample")
    blobs, fields = [], {}
    for name, (idx, kind, lo, hi) in FIELD_SPECS.items():
        d = (t[idx] - b[idx]).values
        if kind == "pct":
            d = 100 * d / np.maximum(b[idx].values, 50.0)
        fields[name] = {"index": idx, "kind": kind, "lo": lo, "hi": hi,
                        "offset": sum(x.size for x in blobs)}
        blobs.append(q8(d, lo, hi))
    write_png(a.out / "fields.png", np.concatenate(blobs))
    res["fields"] = {"shape": list(blobs[0].shape), "lat0": float(base.lat[0]),
                     "lat1": float(base.lat[-1]), "lon0": float(base.lon[0]), "maps": fields}

    # Weekly globe frames.
    res["frames"] = {}
    for s in ["base", SCENARIOS[-1]]:
        f = a.reduced / f"frames_{s}.npz"
        if f.exists():
            z = np.load(f)
            wk = z["t2m"][::7]
            write_png(a.out / f"frames_{s}.png", wk)
            res["frames"][s] = {"shape": list(wk.shape), "tmin": float(z["tmin"]), "tmax": float(z["tmax"]),
                                "lat0": float(z["lat"][0]), "lat1": float(z["lat"][-1]), "lon0": float(z["lon"][0])}

    land = a.reduced / "land.npz"
    if land.exists():
        z = np.load(land)
        write_png(a.out / "land.png", z["land"].astype("uint8") * 255)
        res["land"] = {"shape": list(z["land"].shape), "lat0": float(z["lat"][0]),
                       "lat1": float(z["lat"][-1]), "lon0": float(z["lon"][0])}

    (a.out / "results.json").write_text(json.dumps(res, separators=(",", ":")))
    print("site data in", a.out)


if __name__ == "__main__":
    main()
