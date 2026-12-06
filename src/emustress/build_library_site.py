"""Replay library -> site data: ENSO phases x warming levels, 1-in-50-year heat, events.

Baseline for every comparison: the average year of the 44-year record, moved to
today's climate. A scenario is the set of replay years in one ENSO phase at one
warming level, so the dial at 0 C with "Super El Nino" selected shows what a
1998- or 2016-type year would do to the book today.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from .build_site import write_png
from .extremes import gev_lmom, return_level, return_period
from .loss import PARAMS, nearest_cell, portfolio_impact

PHASES = ["all", "super_nino", "nino", "neutral", "nina"]
DGS = [0.0, 1.0, 2.0]
MAPS = {  # name: (index, kind, lo, hi)
    "dhot": ("hot_days_35", "abs", -20.0, 80.0),
    "dtmax": ("tmax_mean", "abs", -2.0, 5.0),
    "dcdd": ("cdd18", "abs", -200.0, 1000.0),
    "dprecip": ("precip", "pct", -40.0, 40.0),
}
T_LO, T_HI = -45.0, 50.0


def q8(a, lo, hi):
    return np.clip(np.round((np.nan_to_num(a, nan=lo) - lo) / (hi - lo) * 254), 0, 254).astype("uint8")


def summarise(df: pd.DataFrame, pf: pd.DataFrame, years: list[int]) -> list[dict]:
    out = []
    for a in pf.itertuples():
        d = df[df.id == a.id].sort_values("member")
        drv = {c[4:]: round(float(d[c].median()), 5) for c in d.columns if c.startswith("drv:") and d[c].notna().any()}
        out.append({
            "id": a.id,
            "noi": round(float(d.noi_pct.median()), 5),
            "m": [round(float(x), 5) for x in d.noi_pct],
            "drivers": drv,
            "h0": {c[3:]: round(float(d[c].iloc[0]), 2) for c in d.columns if c.startswith("h0:")},
            "h1": {c[3:]: round(float(d[c].median()), 2) for c in d.columns if c.startswith("h1:")},
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("library", type=Path)
    ap.add_argument("--portfolio", type=Path, default=Path("portfolio/sample_portfolio.csv"))
    ap.add_argument("--land", type=Path, default=Path("data/reduced/land.npz"))
    ap.add_argument("--out", type=Path, default=Path("site/data"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    pf = pd.read_csv(a.portfolio)
    lib = xr.open_dataset(a.library / "library.nc").load()
    pat = xr.open_dataset(a.library / "patterns.nc").load()
    enso = json.loads((a.library / "enso.json").read_text())
    years = [int(y) for y in lib.year.values]
    groups = {"all": years, **enso["groups"]}

    clim = lib.sel(dg=0.0).mean("year")
    res = {
        "meta": {"model": "Pattern-scaling emulator on ERA5 1979-2022, every year replayed in today's climate",
                 "years": [years[0], years[-1]]},
        "assets": pf.to_dict("records"), "params": PARAMS,
        "enso": groups, "scen": {},
    }

    blobs, maps = [], {}
    def add(name, arr2d, lo, hi, kind="abs"):
        maps[name] = {"lo": lo, "hi": hi, "kind": kind, "offset": sum(b.size for b in blobs)}
        blobs.append(q8(arr2d, lo, hi))

    for p in PHASES:
        ys = [y for y in groups[p] if y in years]
        res["scen"][p] = {}
        for dg in DGS:
            scen = lib.sel(year=ys, dg=dg).rename(year="sample")
            base = clim.expand_dims(sample=len(ys)).assign_coords(sample=scen.sample)
            df = portfolio_impact(pf, base.assign_coords(sample=range(len(ys))), scen.assign_coords(sample=range(len(ys))))
            tot = df.groupby("member").nav_musd.sum()
            res["scen"][p][str(int(dg))] = {"assets": summarise(df, pf, ys), "nav_m": [round(float(x), 2) for x in tot], "years": ys}
            med = scen.median("sample")
            for name, (idx, kind, lo, hi) in MAPS.items():
                d = (med[idx] - clim[idx]).values
                if kind == "pct":
                    d = 100 * d / np.maximum(clim[idx].values, 50.0)
                add(f"{p}:{int(dg)}:{name}", d, lo, hi, kind)
        print("phase", p, len(ys), "years", round(sum(res["scen"][p]["2"]["nav_m"]) / len(ys), 1))

    # 1-in-50-year hottest day from 44 annual maxima, at each warming level.
    fits = {dg: gev_lmom(lib["txx"].sel(dg=dg).values) for dg in DGS}
    rl = {dg: return_level(fits[dg], 50) for dg in DGS}
    for dg in DGS:
        add(f"rl50:{int(dg)}", rl[dg], 10.0, 60.0)
    rp = {dg: return_period(fits[dg], rl[0.0]) for dg in DGS}
    ext = {}
    for row in pf.itertuples():
        ij = nearest_cell(lib, row.lat, row.lon)
        i, j = ij["lat"], ij["lon"]
        ext[row.id] = {
            "record": round(float(lib["txx"].sel(dg=0.0).values[:, i, j].max()), 1),
            "rl50": [round(float(rl[dg][i, j]), 1) for dg in DGS],
            "rp_of_today50": [round(float(min(rp[dg][i, j], 500)), 1) for dg in DGS],
        }
    res["extremes"] = ext
    add("tslope", pat["tslope"].values, 0.0, 3.0)
    add("pslope", pat["pslope"].values, -0.07, 0.07)

    shape = list(blobs[0].shape)
    write_png(a.out / "fields.png", np.concatenate(blobs))
    res["fields"] = {"shape": shape, "lat0": float(lib.lat[0]), "lat1": float(lib.lat[-1]), "lon0": float(lib.lon[0]), "maps": maps}

    z = np.load(a.land)
    write_png(a.out / "land.png", z["land"].astype("uint8") * 255)
    res["land"] = {"shape": list(z["land"].shape), "lat0": float(z["lat"][0]), "lat1": float(z["lat"][-1]), "lon0": float(z["lon"][0])}

    res["events"] = {}
    for f in sorted(a.library.glob("event_*.npz")):
        e = np.load(f)
        eid = f.stem[6:]
        t = q8(e["t2m"] - 273.15, T_LO, T_HI)
        mm = e["tp"] * 1000.0
        p8 = np.clip(np.round(np.log1p(mm) / np.log1p(40.0) * 254), 0, 254).astype("uint8")
        write_png(a.out / f"ev_{eid}_t.png", t)
        write_png(a.out / f"ev_{eid}_p.png", p8)
        res["events"][eid] = {"title": str(e["title"]), "start": str(e["start"]), "frames": int(t.shape[0]),
                              "tlo": T_LO, "thi": T_HI, "pmax": 40.0}
    (a.out / "results.json").write_text(json.dumps(res, separators=(",", ":")))
    for old in ("frames_base.png", "frames_plus2.png"):
        (a.out / old).unlink(missing_ok=True)
    print("site data in", a.out)


if __name__ == "__main__":
    main()
