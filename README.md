# Heat and Value

**What does a hotter world take off a real-asset portfolio?** 44 years of real weather, replayed 1 °C and 2 °C warmer, turned into cash flows at 36 illustrative assets. At +2 °C the median year costs $511m of a $6.1bn book, or 8.4%.

<a href="https://aidandu19.github.io/climate-emulator-stress/"><img alt="2.0 °C more warming takes 8.4% off this portfolio, beside a globe of real weather with the loss at each asset" src="docs/img/hero.jpg"></a>

**[Open the live globe](https://aidandu19.github.io/climate-emulator-stress/)** · [What it finds](#what-it-finds) · [How it works](#how-it-works) · [Run it](#run-it) · [55-second film](docs/media/launch.mp4)

**Why I built it.** In finance, climate risk usually shows up as one score in a spreadsheet. I wanted to connect real weather physics and data science to the numbers a portfolio actually runs on.

## What it finds

| | +1 °C | +2 °C |
|---|---|---|
| Median change in portfolio value | -$256m (-4.2%) | -$511m (-8.4%) |

- **Farmland and hydro are hit hardest**, losing 34% and 19% of their value at +2 °C. Solar loses 1%.
- **The year matters as much as the trend.** At +2 °C the replayed years run from a $3m loss to an $860m loss.
- **Rare heat stops being rare.** Today's 1-in-50-year hottest day comes back about every two years.

![Four maps at +2 °C: extra days above 35 °C, average daily high, cooling demand and rainfall](docs/img/maps.jpg)

## How it works

1. **Learn the pattern.** From ERA5 (1979-2022, every 6 hours, 1.5° grid), work out how each place's temperature and rain have moved per degree of global warming.
2. **Replay the weather.** Move every year to today's climate, then warm it by 1 °C and 2 °C. Real storms and heatwaves keep their shape.
3. **Turn weather into money.** Extra heat and changed rain become operating costs and revenue at each asset, then a change in value. Every assumption is in [`params.yaml`](src/emustress/params.yaml).

The page lets you pick the kind of year (super El Niño, El Niño, neutral or La Niña, from NOAA's index), plays six real storms and heatwaves 2 °C warmer, and fits each site's 1-in-50-year hottest day with an extreme-value (GEV) curve.

There is no language model in this project, so there is no prompt to describe. The numbers come from weather data and stated assumptions. [isotherm](https://github.com/aidandu19/isotherm) puts a Claude agent on top of these results.

## Run it
```bash
pip install numpy xarray netcdf4 pandas pyyaml requests numcodecs pillow
python cpu/era5_pattern.py --out data/reduced          # ~5 min on a laptop, streams ERA5 from public cloud
python cpu/era5_library.py                              # ~20 min: 44-year replay library + 6 event windows
PYTHONPATH=src python -m emustress.build_library_site data/library --out site/data
python -m http.server -d site                          # open http://localhost:8000
python -m pytest -q tests
```

<details>
<summary><b>GPU upgrade path (built, not run)</b></summary>

`gpu/` runs Ai2's open ACE2 neural climate emulator (450M parameters) for ocean-warming ensembles and
writes the same files, so the site works unchanged. `bash gpu/run_ensemble.sh 0.1 2` is a smoke test;
the full run is about 4 H100-hours.

</details>

<details>
<summary><b>Where everything lives</b></summary>

- `cpu/era5_pattern.py` CPU emulator: pattern scaling + perturbed-observation replay
- `gpu/` ACE2 configs, runner, reducer
- `src/emustress/hazards.py` 6-hourly weather to seven hazard indices
- `src/emustress/loss.py`, `params.yaml` hazard change to NOI and NAV change, every assumption editable
- `cpu/era5_library.py` per-year replay library, ENSO tags, event windows
- `src/emustress/extremes.py` GEV by L-moments, return levels and periods
- `src/emustress/build_library_site.py` results, maps and event frames to JSON + PNG for the page
- `site/index.html` the page (canvas globe, no WebGL needed)
- `docs/` design decisions, iteration log, talk track

</details>

## Limits

This is a sensitivity test, not a forecast. The portfolio is illustrative and the damage assumptions are first-order public anchors. Rain trends are noisy, so rain patterns are smoothed over about 10° and capped at 7% per degree.
