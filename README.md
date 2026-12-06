# Climate emulator stress test for real assets

What happens to a real-asset portfolio's value if the world gets 1 °C or 2 °C hotter than today?
This project answers that with real weather, a cheap climate emulator and transparent damage maths,
and shows it on a spinning globe.

**Live page:** published as a private Claude artifact ("Emulated heat, real assets").

## In one paragraph
We took 44 years of global weather (ERA5, 1979-2022, every 6 hours, 1.5° grid), learned how each
place's temperature and rainfall have moved per degree of global warming, then replayed every year
from 2013 to 2022 as if the world were 1 °C and 2 °C warmer. For 36 illustrative assets (data centres,
solar, farmland, hydro, logistics, housing, a water utility) we turned the extra heat and changed rain
into operating costs and revenue, then into NAV. Result: about -4.5% of NAV at +1 °C and -8.6% at +2 °C,
with farmland and hydro hit hardest and solar barely moving.

## Run it
```bash
pip install numpy xarray netcdf4 pandas pyyaml requests numcodecs pillow
python cpu/era5_pattern.py --out data/reduced          # ~5 min on a laptop, streams ERA5 from public cloud
PYTHONPATH=src python -m emustress.build_site data/reduced --out site/data
python -m http.server -d site                          # open http://localhost:8000
python -m pytest -q tests
```

## GPU upgrade path (built, not run)
`gpu/` runs Ai2's open ACE2 neural climate emulator (450M parameters) for ocean-warming ensembles and
writes the same files, so the site works unchanged. `bash gpu/run_ensemble.sh 0.1 2` is a smoke test;
the full run is about 4 H100-hours.

## Layout
- `cpu/era5_pattern.py` CPU emulator: pattern scaling + perturbed-observation replay
- `gpu/` ACE2 configs, runner, reducer
- `src/emustress/hazards.py` 6-hourly weather to seven hazard indices
- `src/emustress/loss.py`, `params.yaml` hazard change to NOI and NAV change, every assumption editable
- `src/emustress/build_site.py` results to compact JSON + PNG for the page
- `site/index.html` the page (canvas globe, no WebGL needed)
- `docs/` design decisions, iteration log, talk track
