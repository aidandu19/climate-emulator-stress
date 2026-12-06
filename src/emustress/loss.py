"""Hazard deltas -> NOI / NAV impact per asset.

Delta method: every loss is driven by (scenario - baseline) from the SAME
emulator and the SAME ensemble member, so the emulator's own biases (and the
low bias of a daily max taken from four 6-hourly samples) largely cancel.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
import yaml

PARAMS = yaml.safe_load((Path(__file__).with_name("params.yaml")).read_text())


def nearest_cell(ds: xr.Dataset, lat: float, lon: float) -> dict:
    """Index of the grid cell nearest an asset. Handles 0..360 longitudes."""
    lons = ds["lon"].values
    if lons.max() > 180 and lon < 0:
        lon = lon % 360
    i = int(np.abs(ds["lat"].values - lat).argmin())
    j = int(np.abs(lons - lon).argmin())
    return {"lat": i, "lon": j}


def _cooling(p, h0, h1):
    d_cdd = h1["cdd18"] - h0["cdd18"]
    rel = d_cdd / np.maximum(h0["cdd18"], p["cdd_floor"])
    return rel


def noi_change(asset_type: str, h0: dict, h1: dict) -> dict:
    """Fractional NOI change and its drivers for one asset, one member."""
    p = PARAMS[asset_type]
    m = p["margin"]
    drivers: dict[str, float] = {}

    if asset_type == "data_centre":
        cool = p["energy_share_of_revenue"] * p["cooling_share_of_energy"] * p["weather_sensitive_share"]
        drivers["cooling energy"] = -cool * _cooling(p, h0, h1) / m
        drivers["hot-day derates"] = -p["sla_cost_per_hot_day"] * (h1["hot_days_35"] - h0["hot_days_35"]) / m
    elif asset_type == "solar_pv":
        drivers["panel heat loss"] = p["temp_coeff_per_degC"] * (h1["tmax_mean"] - h0["tmax_mean"]) / m
    elif asset_type == "farmland":
        y = p["yield_per_kdd"] * (h1["kdd29"] - h0["kdd29"])
        d = p["yield_per_dry_day"] * (h1["dry_spell"] - h0["dry_spell"])
        drivers["extreme heat on yield"] = max(y, p["floor"]) / m
        drivers["drought on yield"] = d / m
    elif asset_type == "hydro":
        dp = (h1["precip"] - h0["precip"]) / max(h0["precip"], 1.0)
        drivers["rainfall to runoff"] = p["runoff_elasticity_to_precip"] * dp / m
        drivers["evaporation"] = p["generation_per_degC"] * (h1["tmean"] - h0["tmean"]) / m
    elif asset_type in ("logistics", "residential"):
        cool = p["opex_share_of_revenue"] * p["energy_share_of_opex"] * p["weather_sensitive_share"]
        drivers["cooling opex"] = -cool * _cooling(p, h0, h1) / m
        k = "tenant_heat_cost_per_hot_day" if asset_type == "logistics" else "insurance_creep_per_hot_day"
        label = "tenant heat stress" if asset_type == "logistics" else "insurance creep"
        drivers[label] = -p[k] * (h1["hot_days_35"] - h0["hot_days_35"]) / m
    elif asset_type == "water_utility":
        dp = (h1["precip"] - h0["precip"]) / max(h0["precip"], 1.0)
        drivers["sales volume"] = p["volume_elasticity_to_precip"] * dp / m
        drivers["dry-spell costs"] = p["cost_per_dry_day"] * (h1["dry_spell"] - h0["dry_spell"]) / m
    else:
        raise KeyError(asset_type)

    total = float(np.clip(sum(drivers.values()), -1.0, 1.0))
    return {"total": total, "drivers": {k: float(v) for k, v in drivers.items()}}


def _cell(ds: xr.Dataset, member: int, ij: dict) -> dict:
    sel = ds.isel(sample=member, lat=ij["lat"], lon=ij["lon"])
    return {k: float(sel[k]) for k in ds.data_vars}


def portfolio_impact(portfolio: pd.DataFrame, base: xr.Dataset, scen: xr.Dataset) -> pd.DataFrame:
    """One row per (asset, member) with NOI change and dollar NAV change."""
    rows = []
    n = base.sizes["sample"]
    for a in portfolio.itertuples():
        ij = nearest_cell(base, a.lat, a.lon)
        for mbr in range(n):
            h0, h1 = _cell(base, mbr, ij), _cell(scen, mbr, ij)
            r = noi_change(a.asset_type, h0, h1)
            rows.append({
                "id": a.id, "member": mbr, "noi_pct": r["total"],
                "nav_musd": r["total"] * a.value_musd,
                **{f"drv:{k}": v for k, v in r["drivers"].items()},
                **{f"h0:{k}": v for k, v in h0.items()},
                **{f"h1:{k}": v for k, v in h1.items()},
            })
    return pd.DataFrame(rows)
