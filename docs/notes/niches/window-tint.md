---
title: Window tint example site
niche: window-tint
tags: [websites, florida, examples, window-tint]
status: passed
---
# Window tint example site

Folder: examples/window-tint/. Fictional business: **Sunshield Coast Tint**, West Palm Beach, phone (555) 555-0133. Example site for a fictional business. Photos: Unsplash. Part of [[Florida niche sites]].

## Game: "Pick the film"
1. **Pick the shade** (custom): a range slider (5% to 70% light let through) over a real car window photo. A CSS overlay, clipped to the glass outline, darkens the glass live. The legal note changes with the slider. "Use this shade" stays disabled until the shade passes the limit for that window.
2. **Squeegee the film on** (ServiceGame, erase, strength .3, goal .9): a real photo of soap bubbles, made grey and lifted, sits as a haze layer over the tinted glass. Drag, touch or arrow keys push it out. Step button: "Do this step for me".
3. **See the cabin** (custom): a before and after pair of the same window, plus a simple gauge. The gauge needle is illustrative only. Heat rejection is shown as [placeholder: film maker's rated figure].

Randomised each play: which of the two real window photos is used (rear side or front side window), the starting shade (15% to 69%), and the bubble layout (ServiceGame's random sheet). The CTA "Book a tint" is hidden until the end (`[hidden]{display:none!important}`). Skip to the result is a static button and works before anything loads. Play again rebuilds the game.

## Florida light limits (checked)
- Front side windows: at least 28% of light in, reflectance no more than 25%. Fla. Stat. 316.2953 (confirmed on flsenate.gov, 2025 and 2026 text).
- Rear side windows (behind the driver): at least 15% of light in. Fla. Stat. 316.2954 (confirmed on flsenate.gov, 2024 and 2026 text).
- Windshield: not stated on the site; marked [check current law] on the services page.
- The game gates each window on its own limit: rear window needs 15%, front needs 28%.

## Palette and type
- Charcoal #16181B (glass), #22252A (game panel), sun-yellow #F4B400 with #FFC93C hover, paper #FBFAF7, ink #15171A, mute #5B6066, line #E2E0DA.
- Archivo (wide grotesk) via Google Fonts CSS, display weight 800, stretch 118%.

## Photos (img/CREDITS.md)
- win-rear.jpg: Yeh Xintong (@blsnki), Unsplash. Rear side window from inside. Crop to 4:3, 800x600.
- win-front.jpg: Václav Pechar, Unsplash. Front side window at sunset. Crop to 4:3, 800x600.
- bubbles.jpg: Daniele Levis Pelusi, Unsplash. Macro of soap bubbles. Made grey, lifted, 800x600.
- Checked by eye: no badges, logos, plates or readable names in the frames.

## Mask method
- Polygons, not rembg. The glass outline is flat enough for a polygon (per the brief). Each polygon was drawn on the photo, checked by eye, and reused as a canvas mask (ServiceGame) and as the CSS clip-path (same numbers, converted to percent).

## Engine change
- service-game.js here is a copy of the template engine with one guard: the queued coverage check now returns when the last stage has finished. Without it, a pointer event in the frame after the last stage throws `Cannot read properties of undefined (reading 'mode')` (seen on the phone run). The template in templates/hvac-site/ still has the race; not changed here, as the brief limits changes outside this folder.

## Tests
- Audit: `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/window-tint /tmp/audit-window-tint` ended with **0 fail, 0 warn**. Header sheet checked by eye.
- Game test (Playwright, foreground, server on 8835, killed after): desktop 1280x800, phone 390x844, reduced motion 1280x800. Results:
  - Mouse: shade set, use button disabled below the limit (checked at 10%), squeegee sweep completes, step 3 gauge, CTA visible at the end, Play again returns to step 1.
  - Keyboard: range slider (arrow keys), "Use this shade" (Enter), squeegee by arrow keys in serpentine rows (step advances on its own, about 3 s), then "Read the cabin".
  - Skip: works from step 1 (goes to result with CTA visible).
  - Console and page errors: none after the engine guard.
- Screenshots in /tmp/shots-window-tint/ (squeegee start and result, all three viewports), read by eye: overlay sits on the glass, result CTA shows only at the end, phone layout holds.

## Not tested or partial
- The Do-this-step button in the squeegee step after keyboard completion: the step advances by itself, so the button is not exercised there.
- Skip before the photos finish decoding was not timed separately; the skip path does not depend on them.
- Touch on a real device: not tested (pointer events in headless Chromium only).
- Phone: the fixed bottom call bar sits over the lower part of the result card on short screens (not a failure of the audit).
- Gauge and heat numbers are placeholders by design. The photos are generic, not the business's own.
