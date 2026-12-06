# Iteration log

| # | What I tried | What happened | What I changed |
|---|---|---|---|
| 1 | Granola notes from the LEAP panel, three build ideas | Picked the emulator portfolio stress test as the most visual | Scoped to real assets an allocator would hold |
| 2 | ACE2 neural emulator on a rented H100 (quoted at ~600 credits) | Decided against renting for v1 | Built the GPU path anyway so it can be switched on later |
| 3 | Fetch ERA5 from the public WeatherBench 2 copy | First full-history request failed: data ends 10 Jan 2023 | Use 1979-2022 |
| 4 | Sanity check | Global warming trend 0.19 °C/decade; land warms ~1.4x the global mean. Both match published values | Kept |
| 5 | v1: regress each hazard count on global temperature and extrapolate | Farmland at -100%, hydro swinging ±100%. Counts extrapolated 2.5x past the observed warming range, and cell-level rain trends were noise | Switched to replaying real years with shifted weather (perturbed observations) |
| 6 | v2 with rain capped at ±15%/°C | Still -30% rain in places, hydro -95% | Rain smoothed over ~10°, capped at ±7%/°C; runoff elasticity to 1.5 |
| 7 | Farmland damage | Crop heat coefficient on all-year daily-max degree days overstated losses ~3-5x vs the growing-season literature | Coefficient -0.1%/degree-day, heat-only floor -40%, land-owner margin 0.8 |
| 8 | Result | -4.5% NAV at +1 °C, -8.6% at +2 °C ($525m of $6.1bn) | Kept |
| 9 | 3D globe with three.js | Library from a CDN and WebGL both unavailable in my check, so I could not prove it rendered | Rewrote as a 2D canvas globe; verified by screenshot |
| 10 | Hero figures overflowed; rainfall legend colours ran the wrong way | Fixed sizes and labels | Verified |
| 11 | Aidan: animated storms and heatwaves, 1-in-50 heat, El Niño / La Niña selector, still no GPU | All doable on a laptop from the historical record | Built a 44-year replay library (1979-2022), each year moved to today's climate using the trend, not that year's temperature, so El Niño warmth stays in |
| 12 | ENSO groups from NOAA's ONI index | Super El Niño 3 years, El Niño 6, neutral 14, La Niña 9; weak years left out | At +2 °C: all years -$509m, super El Niño -$293m, El Niño -$572m, neutral -$518m, La Niña -$494m |
| 13 | 1-in-50-year hottest day per asset (GEV fitted by L-moments to 44 annual maxima) | Today's 1-in-50 day comes back about every 7 years at +1 °C and every 2 years at +2 °C (median across assets) | Kept; shown as a map layer and in each asset card |
| 14 | Six real events replayed on the globe, 6-hourly, shifted for warming | Harvey/Irma 2017, Europe 2003, Russia 2010, Pacific NW 2021, India/Pakistan 2022, El Niño peak Dec 2015 | Rain drawn as cloud over temperature; checked desktop and mobile by screenshot |
