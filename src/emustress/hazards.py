"""Turn 6-hourly emulator output into annual hazard indices per grid cell.

Input: ACE2 prediction fields with dims (sample, time, lat, lon):
  TMP2m     2 m air temperature, K
  PRATEsfc  surface precipitation rate, kg m-2 s-1 (= mm/s)

Output: xarray Dataset with dims (sample, lat, lon), one variable per index,
each the mean over the simulated years. Indices are chosen because each maps
to a cost line on a real asset (see params.yaml and loss.py).
"""
from __future__ import annotations

import numpy as np
import xarray as xr

STEPS_PER_DAY = 4  # ACE2 runs a 6-hour step
DRY_DAY_MM = 1.0   # WMO convention for a dry day

INDEX_UNITS = {
    "tmean": "degC",            # annual mean of daily mean 2 m temperature
    "tmax_mean": "degC",        # annual mean of daily max (from 4 six-hourly samples)
    "hot_days_35": "days/yr",   # days with Tmax > 35 C
    "cdd18": "degC-days/yr",    # cooling degree days, base 18 C on daily mean
    "kdd29": "degC-days/yr",    # extreme heat degree days above 29 C on Tmax
    "precip": "mm/yr",          # annual precipitation
    "dry_spell": "days",        # longest run of dry days in a year, averaged over years
    "txx": "degC",              # hottest day of the year (annual max of daily max), averaged over years
}


def _daily(da: xr.DataArray, how: str) -> xr.DataArray:
    n = da.sizes["time"] // STEPS_PER_DAY * STEPS_PER_DAY
    da = da.isel(time=slice(0, n))
    coarse = da.coarsen(time=STEPS_PER_DAY, boundary="trim")
    return getattr(coarse, how)()


def _longest_run(dry: np.ndarray) -> np.ndarray:
    """Longest run of True along axis 1 of a (sample, day, cell) bool array."""
    run = np.zeros(dry.shape[0:1] + dry.shape[2:], dtype=np.int32)
    best = run.copy()
    for t in range(dry.shape[1]):
        run = np.where(dry[:, t], run + 1, 0)
        best = np.maximum(best, run)
    return best


def compute_indices(t2m_k: xr.DataArray, prate: xr.DataArray) -> xr.Dataset:
    """Annual-mean hazard indices for each sample and grid cell."""
    tmean = _daily(t2m_k, "mean") - 273.15
    tmax = _daily(t2m_k, "max") - 273.15
    pr_mm = _daily(prate, "mean") * 86400.0

    n_days = tmean.sizes["time"]
    n_years = n_days / 365.25
    out = {
        "tmean": tmean.mean("time"),
        "tmax_mean": tmax.mean("time"),
        "hot_days_35": (tmax > 35.0).sum("time") / n_years,
        "cdd18": (tmean - 18.0).clip(min=0).sum("time") / n_years,
        "kdd29": (tmax - 29.0).clip(min=0).sum("time") / n_years,
        "precip": pr_mm.sum("time") / n_years,
        "txx": tmax.max("time"),
    }

    # Longest dry spell per calendar-length year block, then average.
    dry = (pr_mm < DRY_DAY_MM).transpose("sample", "time", ...)
    spatial = [d for d in dry.dims if d not in ("sample", "time")]
    arr = dry.values
    yr = 365
    spells = []
    for start in range(0, arr.shape[1] - yr + 1, yr):
        flat = arr[:, start:start + yr].reshape(arr.shape[0], yr, -1)
        spells.append(_longest_run(flat))
    spell = np.mean(spells, axis=0).reshape((arr.shape[0],) + arr.shape[2:])
    out["dry_spell"] = xr.DataArray(
        spell, dims=["sample", *spatial],
        coords={k: dry.coords[k] for k in ["sample", *spatial] if k in dry.coords},
    )

    ds = xr.Dataset({k: v.astype("float32") for k, v in out.items()})
    for k, u in INDEX_UNITS.items():
        ds[k].attrs["units"] = u
    ds.attrs["n_years"] = float(n_years)
    return ds
