# Talk track (plain English)

## What it is, in one breath
"I built a climate stress test for a real-asset portfolio. It takes 44 years of real global weather,
learns how each place has changed as the planet warmed, replays the last ten years in a world 1 and
2 degrees hotter, and turns the extra heat and changed rain into lost value, asset by asset, on a globe."

## 30-second version (recruiter, coffee chat)
At Columbia's LEAP centre during Climate Week, the message was that AI emulators are making climate
modelling cheap enough for anyone to run. I wanted to see what that means for an allocator. So I built
a stress test: real weather from 1979 to 2022, a lightweight emulator that runs on a laptop, and 36 sample
assets from Phoenix data centres to Free State maize. Two degrees more warming takes about 8.6% off the book,
but almost all of it sits in farmland and hydro. Solar barely moves. That is the useful part: it tells you
where to spend diligence time.

## 2-minute version (interview)
1. **Question.** If warming runs 1-2 °C past today, which assets in a diversified real-asset book lose value,
   and by how much?
2. **Data.** ERA5, the standard global record of past weather, every 6 hours on a 1.5° grid, 1979-2022.
3. **Emulator.** For every grid cell, how much did temperature and rain move per degree of global warming?
   Land warms about 1.4x the global average, and the Alps about twice it; the data shows that on its own.
4. **Replay.** Take each real year from 2013 to 2022 and shift its weather by that pattern. That keeps real
   heatwaves and dry spells, just hotter. Ten years gives ten outcomes, so you get a range, not one number.
5. **Money.** Each asset type has two or three named drivers: cooling energy for data centres, panel heat
   loss for solar, crop heat for farmland, rain to river flow for hydro. Change in operating income becomes
   change in value at a constant cap rate.
6. **Answer.** +1 °C: about -4.5% of NAV. +2 °C: about -8.6%, roughly $525m of $6.1bn.
   Farmland -33%, hydro -16%, data centres -7.5%, solar -1%.
7. **So what.** The risk is concentrated, not spread evenly, and some of it is counter-intuitive.

## Three findings worth saying out loud
- **Solar is the least exposed.** Hotter panels lose about 0.4% of output per degree; that is a rounding
  error next to farmland.
- **Cool-climate data centres lose more, in percentage terms, than Phoenix.** Frankfurt is designed around
  free outside-air cooling; add heat and its cooling bill jumps from a small base. Phoenix already pays
  for heat (113 days above 35 °C today, about 160 at +2 °C).
- **Hydro can win or lose.** Southern Brazil and the Alps dry and lose a third of value; the Zambezi gets
  wetter and gains. Rain is the noisiest signal, so the page shows the year-to-year range.

## What the page looks like (so you can describe it)
- Dark first screen: the headline is the finding ("+2 °C more global warming takes $525m off a $6.1bn
  real-asset book"), three figures under it, and a slowly spinning globe on the right.
- The globe has three modes: 2022 as it happened, 2022 two degrees warmer (both animate week by week through
  the year), and "hot-day change", which paints extra days above 35 °C. Red spikes rise out of each asset,
  taller where more value is lost. Drag to spin it.
- Below: a ranked table of every asset with ten red ticks for the ten replayed years. Click a row and the
  globe turns to that asset; a side panel shows what drives the loss and the before/after weather numbers.
- Then four world maps of change (hot days, daily max, cooling demand, rainfall), and every assumption in a table.

## Questions you will get, and answers
- **"Is this a forecast?"** No. It is a sensitivity test: what if today's weather were warmer. Useful for
  ranking exposure, not pricing it.
- **"Why not a big AI model?"** The repo has one ready: Ai2's ACE2, a 450M-parameter neural emulator, set up
  to run on a rented H100 for about four hours. I shipped the laptop version first because every number is
  explainable, which matters more to an investment committee than model size. LEAP's own researchers made
  the same point: a well-tuned simple model often matches the heavy one.
- **"How do you know the numbers are sane?"** The data gives 0.19 °C of warming per decade and land warming
  1.4x the global mean, both in line with published figures. My first version gave farmland -100%; I traced it
  to extrapolating past the data's range and rebuilt the method. The iteration log shows each fix.
- **"Biggest weakness?"** Damage functions are first-order and public; a real deployment would calibrate them
  to the manager's own operating data. Rain trends are noisy. The portfolio is illustrative.
- **"What would you do next?"** Run the GPU ensemble, add flood and wildfire, and plug in a real holdings file.

## Words to use / avoid
Say "stress test", "sensitivity", "range across years". Avoid "prediction", "forecast", "AI says".
