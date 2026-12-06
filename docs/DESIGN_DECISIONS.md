# Design decisions

## 1. Inspired by LEAP, not a copy of it
Columbia's LEAP centre panel (Climate Week, Sept 2026) made three points that shaped this:
AI emulators make climate simulation cheap; simple, physically grounded models retuned well can match
heavy ML at a fraction of the compute; and the hard part is defining what "good" looks like before
the model runs. I pointed those ideas at an allocator's question instead of a scientist's.

## 2. CPU pattern scaling first, neural emulator as the upgrade
- Pattern scaling (each grid cell's change per degree of global warming) is the workhorse emulator
  behind IPCC regional figures. It runs in five minutes on a laptop and every number is inspectable.
- ACE2 (Ai2's 450M-parameter emulator) is wired up in `gpu/` with the same output files. It would add
  physically consistent weather and ensembles from a model, at about 4 H100-hours.
- Decision: ship the CPU version, keep the GPU path ready. Cost and explainability won.

## 3. Replay real years instead of extrapolating counts ("perturbed observations")
Each scenario is a real year (2013-2022) with every 6-hourly temperature shifted by that cell's warming
pattern and rainfall scaled by its rainfall pattern. Hot-day counts and dry spells are then recomputed
from the shifted weather. This keeps real weather sequences (heatwaves, droughts) intact.

## 4. The delta method
Losses use only (warmer year minus same year as observed). Biases in the data, such as a daily maximum
read from four 6-hourly samples on a 1.5° box, appear on both sides and largely cancel.

## 5. Ten replayed years are the uncertainty band
Each of 2013-2022 gives one outcome per asset; each uses a different bootstrap draw of the warming
pattern. The spread shows how much an answer depends on the year's weather and on the fit.

## 6. Damage maths is deliberately simple and public
Seven asset types, each with two or three named drivers (cooling energy, panel heat loss, crop heat,
rainfall to runoff). Sensitivities come from public anchors (PV temperature coefficients, Schlenker and
Roberts on crop heat, runoff elasticities). All live in `params.yaml` and show on the page.
NAV change equals NOI change at a constant cap rate. Per-asset loss is floored at -60%.

## 7. Guardrails on rainfall
Rainfall trends in 44 years of data are noisy cell by cell. Rain patterns are smoothed over about 10°
and capped at ±7% per °C, in line with the few-percent-per-degree range in climate models.

## 8. A globe that needs no WebGL
The globe is drawn pixel by pixel on a 2D canvas (orthographic projection, precomputed per pixel), so
it renders anywhere, needs no 3D library, and the whole page loads about 1.3 MB.

## 9. What it is not
Not a forecast, not a damage model for underwriting, and the portfolio is illustrative. It is a
transparent, rerunnable stress test that shows where to look first.

## 10. El Niño selector, event replays and 1-in-50 heat (no GPU)
- **Library:** every year 1979-2022 is replayed, warmed to today's climate by the long-run trend only. That keeps each year's own El Niño or La Niña signal, so years can be grouped by ENSO phase (NOAA ONI, winter peak, weak years excluded).
- **Small samples:** super El Niño is 3 years, so treat that result as a story, not a statistic. The page says how many years sit behind each choice.
- **1-in-50 heat:** GEV fitted by L-moments to the 44 annual hottest days at each grid cell (Hosking 1990), refit after shifting by +1 and +2 °C. It assumes the shape of the extremes stays the same and only the level moves. That is the standard first-order assumption, and it is probably conservative for heat domes.
- **Events:** the real 6-hourly ERA5 weather replayed and warmed by the local pattern. Storm tracks and timing stay historical; only the temperature and rain intensity change (rain at about 7%/°C, the Clausius-Clapeyron rate).
