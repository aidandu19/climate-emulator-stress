# Which model, why, and what a GPU would change

## The ladder (also on the page)
| Approach | Example | How it works | Strength | Weakness | Compute |
|---|---|---|---|---|---|
| Full physics model | CMIP6 models (IPCC) | Solves the equations of motion, radiation and moisture on a 3D grid, step by step (the dynamics you study: pressure gradients, Coriolis, lapse rates, convection) | Physically consistent, can simulate unseen futures | Months on a supercomputer; ~100 km grid; clouds and rain still "parameterised" (approximated) | Very high |
| Hybrid physics + AI | Google NeuralGCM | Physics solver for large-scale flow; a neural net learns the small-scale bits physics gets wrong | Best of both; very accurate statistics | Needs GPU + training data; newer | High |
| Pure AI emulator | Ai2 ACE2 (450M params) | Neural net trained on ERA5 steps the atmosphere 6 hours at a time, given ocean temperatures | ~1,500 simulated years/day on one GPU | Can drift outside training range; black box | Medium (1 GPU) |
| Pattern scaling + real weather (used) | IPCC regional "pattern scaling" | Per place, change per degree of global warming, measured over 1979-2022; replay real years shifted by it | Laptop, 5 minutes, fully traceable, keeps real heatwaves | Assumes smooth scaling; cannot create new weather patterns; noisy rain | Tiny |

## Assumptions in the version on the page
1. Local change scales linearly with global mean temperature (fitted per 1.5° cell on 44 years).
2. Future weather looks like 2013-2022 weather, shifted: same sequence of heatwaves and dry spells, warmer.
3. Temperature shifts additively; rain scales multiplicatively, smoothed ~10°, capped at ±7%/°C.
4. Daily high taken from four 6-hourly readings (biased low; cancels in the delta).
5. Value change = operating income change at a constant cap rate; per-asset floor -60%.
6. Damage sensitivities are public, first-order anchors (see params.yaml).

## Would a GPU help?
What it would add:
- **Living weather on the globe.** ACE2 would simulate the atmosphere itself: you would watch storms, heatwaves and monsoons move across the globe every 6 hours, in today's world and a warmer one side by side. This is the biggest visual gain.
- **New weather, not just shifted old weather.** A model can move the jet stream or change monsoons; pattern scaling cannot.
- **Tail risk.** Hundreds of simulated years instead of ten replayed ones gives 1-in-50 or 1-in-100-year heat and drought, which is what insurers and lenders care about.
What it would not change much:
- The headline. Uncertainty is dominated by the damage assumptions, not the weather model.
- Resolution: ACE2 is 1° (~100 km), similar to what we use.
Caveats: ACE2 is driven by ocean temperatures, and +2 °C oceans sit at the edge of what it was trained on.
Cost: about 4 hours on one H100 via Higgsfield (120 credits/hour), roughly 480-600 credits with setup.
