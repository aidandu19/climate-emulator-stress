# Climate emulator stress test for real assets

**Live site: https://aidandu19.github.io/climate-emulator-stress/**

## Launch film

[![55-second launch film, click for the version with sound](docs/media/launch.gif)](docs/media/launch.mp4)

**Why I built it.** In finance, climate risk usually shows up as one score in a spreadsheet. I wanted to connect real weather physics and data science to the numbers a portfolio actually runs on.

What happens to a real-asset portfolio's value if the world gets 1 °C or 2 °C hotter than today?
This project answers that with real weather, a cheap climate emulator and transparent damage maths,
and shows it on a spinning globe.

**Live page:** published as a private Claude artifact ("Emulated heat, real assets").

## In one paragraph
We took 44 years of global weather (ERA5, 1979-2022, every 6 hours, 1.5° grid), learned how each
place's temperature and rainfall have moved per degree of global warming, then replayed every year
from 1979 to 2022, moved to today's climate, as if the world were 1 °C and 2 °C warmer. For 36 illustrative assets (data centres,
solar, farmland, hydro, logistics, housing, a water utility) we turned the extra heat and changed rain
into operating costs and revenue, then into NAV. Result: about -4.2% of NAV at +1 °C and -8.4% at +2 °C
(-$509m of $6.1bn), with farmland and hydro hit hardest and solar barely moving.

The page also lets you pick the kind of year (super El Niño, El Niño, neutral, La Niña, from NOAA's
index), plays six real storms and heatwaves on the globe 2 °C warmer, and shows each asset's
1-in-50-year hottest day from an extreme-value (GEV) fit. Today's 1-in-50 day recurs about every
2 years at +2 °C.

## Run it
```bash
pip install numpy xarray netcdf4 pandas pyyaml requests numcodecs pillow
python cpu/era5_pattern.py --out data/reduced          # ~5 min on a laptop, streams ERA5 from public cloud
python cpu/era5_library.py                              # ~20 min: 44-year replay library + 6 event windows
PYTHONPATH=src python -m emustress.build_library_site data/library --out site/data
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
- `cpu/era5_library.py` per-year replay library, ENSO tags, event windows
- `src/emustress/extremes.py` GEV by L-moments, return levels and periods
- `src/emustress/build_library_site.py` results, maps and event frames to JSON + PNG for the page
- `site/index.html` the page (canvas globe, no WebGL needed)
- `docs/` design decisions, iteration log, talk track
