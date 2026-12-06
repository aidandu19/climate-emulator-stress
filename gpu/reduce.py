"""Reduce one scenario's 6-hourly ACE2 output to hazard indices + globe frames.

Writes:
  <out>/hazards_<scenario>.nc   (sample, lat, lon) annual-mean indices
  <out>/frames_<scenario>.npz   daily-mean 2 m temperature for member 0,
                                first year, 2-degree grid, uint8-quantised,
                                for the animated globe on the site
Raw 6-hourly files are large (~15 GB per scenario); delete them after this.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from emustress.hazards import compute_indices  # noqa: E402

T_MIN, T_MAX = -40.0, 45.0  # degC range for frame quantisation


def find_predictions(run_dir: Path) -> Path:
    for name in ("autoregressive_predictions.nc", "predictions.nc"):
        if (run_dir / name).exists():
            return run_dir / name
    hits = sorted(run_dir.glob("*predictions*.nc"))
    if not hits:
        raise FileNotFoundError(f"no prediction file in {run_dir}")
    return hits[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    ds = xr.open_dataset(find_predictions(a.run_dir), chunks={"time": 1460})
    if "sample" not in ds.dims:
        ds = ds.expand_dims("sample")
    t2m, pr = ds["TMP2m"].load(), ds["PRATEsfc"].load()

    idx = compute_indices(t2m, pr)
    idx.attrs["scenario"] = a.scenario
    idx.to_netcdf(a.out / f"hazards_{a.scenario}.nc")

    daily = t2m.isel(sample=0, time=slice(0, 365 * 4)).coarsen(time=4, boundary="trim").mean() - 273.15
    daily = daily.coarsen(lat=2, lon=2, boundary="trim").mean()
    q = np.clip((daily.values - T_MIN) / (T_MAX - T_MIN) * 255, 0, 255).astype("uint8")
    np.savez_compressed(a.out / f"frames_{a.scenario}.npz", t2m=q,
                        lat=daily["lat"].values, lon=daily["lon"].values,
                        tmin=T_MIN, tmax=T_MAX)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
