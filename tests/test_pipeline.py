import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from emustress.hazards import compute_indices  # noqa: E402
from emustress.loss import noi_change, portfolio_impact  # noqa: E402


def synth(dT=0.0, wet=1.0, years=2, n=2):
    """Toy 6-hourly fields on a 4x8 grid: seasonal + diurnal cycle."""
    t = np.arange(int(years * 365 * 4))
    lat = np.linspace(-60, 60, 4)
    lon = np.linspace(0, 315, 8)
    day = t / 4
    base = 288 + 15 * np.cos(np.deg2rad(lat))[None, :, None] \
        + 8 * np.sin(2 * np.pi * day / 365)[:, None, None] \
        + 5 * np.sin(2 * np.pi * (t % 4) / 4)[:, None, None]
    T = np.broadcast_to(base[None], (n, len(t), 4, 8)) + dT
    rng = np.random.default_rng(0)
    P = rng.gamma(0.3, 3e-5, size=(n, len(t), 4, 8)) * wet
    coords = {"sample": range(n), "time": t, "lat": lat, "lon": lon}
    dims = ("sample", "time", "lat", "lon")
    return xr.DataArray(T, coords, dims), xr.DataArray(P, coords, dims)


def test_indices_respond_to_warming():
    b = compute_indices(*synth())
    w = compute_indices(*synth(dT=2.0))
    assert np.allclose(w.tmean - b.tmean, 2.0, atol=1e-3)
    assert (w.cdd18 >= b.cdd18).all() and (w.kdd29 >= b.kdd29).all()
    assert float(w.hot_days_35.sum()) >= float(b.hot_days_35.sum())


def test_dry_spell_and_precip():
    b = compute_indices(*synth())
    d = compute_indices(*synth(wet=0.5))
    assert np.allclose(d.precip, b.precip * 0.5, rtol=1e-4)
    assert (d.dry_spell >= b.dry_spell).all()


def test_signs_of_losses():
    h0 = dict(tmean=20, tmax_mean=26, hot_days_35=5, cdd18=900, kdd29=100, precip=800, dry_spell=20)
    h1 = dict(tmean=22, tmax_mean=28, hot_days_35=20, cdd18=1500, kdd29=250, precip=700, dry_spell=25)
    for t in ["data_centre", "solar_pv", "farmland", "hydro", "logistics", "residential", "water_utility"]:
        assert noi_change(t, h0, h1)["total"] < 0, t
    assert noi_change("solar_pv", h0, h0)["total"] == 0


def test_portfolio_runs_end_to_end():
    pf = pd.read_csv(ROOT / "portfolio" / "sample_portfolio.csv")
    b = compute_indices(*synth())
    w = compute_indices(*synth(dT=1.0))
    df = portfolio_impact(pf, b, w)
    assert len(df) == len(pf) * 2
    assert df.noi_pct.between(-1, 1).all()


def test_build_site(tmp_path, monkeypatch):
    from emustress import build_site
    red = tmp_path / "red"
    red.mkdir()
    for s, dT in [("base", 0), ("plus1", 1), ("plus2", 2)]:
        compute_indices(*synth(dT=dT)).to_netcdf(red / f"hazards_{s}.nc")
        np.savez(red / f"frames_{s}.npz", t2m=np.zeros((365, 4, 8), "uint8"),
                 lat=np.linspace(-60, 60, 4), lon=np.linspace(0, 315, 8), tmin=-40, tmax=45)
    out = tmp_path / "site"
    monkeypatch.setattr(sys, "argv", ["x", str(red), "--portfolio",
                        str(ROOT / "portfolio/sample_portfolio.csv"), "--out", str(out)])
    build_site.main()
    import json
    r = json.loads((out / "results.json").read_text())
    assert set(r["scenarios"]) == {"plus1", "plus2"}
    assert r["scenarios"]["plus2"]["nav_total_med"] < r["scenarios"]["plus1"]["nav_total_med"]
    from PIL import Image
    assert Image.open(out / "fields.png").size == (8, 16)
    assert Image.open(out / "frames_base.png").size == (8, 53 * 4)


def test_gev_recovers_known_return_level():
    from scipy.stats import genextreme
    from emustress.extremes import gev_lmom, return_level, return_period
    rng = np.random.default_rng(1)
    # scipy's c equals Hosking's k
    x = genextreme.rvs(0.1, loc=40, scale=1.5, size=(2000, 3), random_state=rng)
    p = gev_lmom(x)
    rl = return_level(p, 50)
    truth = genextreme.ppf(1 - 1 / 50, 0.1, loc=40, scale=1.5)
    assert np.allclose(rl, truth, atol=0.35)
    assert np.allclose(return_period(p, rl), 50, rtol=0.05)
    shifted = gev_lmom(x + 2.0)
    assert (return_period(shifted, rl) < 15).all()
