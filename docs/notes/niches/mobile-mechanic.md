---
title: Mobile mechanic (example site)
niche: mobile-mechanic
tags: [websites, florida, examples, auto-repair]
status: redesigned
---
# Mobile mechanic

Example folder: `examples/mobile-mechanic/`. Built per [[Florida niche sites]] and docs/niche-build-brief.md.

## Fictional business
- Roadside Palm Mobile Repair, Gainesville, FL. Phone (555) 555-0135. Area: Gainesville, Alachua County and Ocala.
- Prices, labour rate, warranty, hours and diagnostic policy are `[placeholder]` brackets. No reviews, licences or stats are invented.

## Look (redesign, per docs/design-briefs.md)
- Palette: shop red `#C62828`, asphalt `#262626`, paper `#F2F2F2`. Ink `#1D1D1D`, muted `#4D4D4D`.
- Type: Saira Condensed 700/800 for headings, Saira 400/600 for text (self-hosted in `fonts/`).
- Layout: route hero (inline SVG van drives the route as you scroll; illustrative, not a live map), job sheet, engine-bay game on a dark bay, till-receipt price examples, red booking band. Phone bottom dock (Call, Book, Services) slides away while the game is on screen.
- Old notes below (asphalt/Archivo/orange) are superseded.

## Game: "Check the engine bay" (3 steps)
1. **Find the fault (custom DOM).** One real engine-bay photo (`img/engine.jpg`, 800x600) with three real `<button>` spots: battery terminals, coolant reservoir cap, air filter box. The symptom and the faulty spot are random each play. Tapping a good spot reads a one-line check; tapping the faulty one turns it red and moves on after 2.2 s.
2. **Clean the part (erase, `ServiceGame`).** The mask is an ellipse over the faulty spot only. A real mud texture (`mud.webp`, random rotation and offset each play, uneven darker build-up) sits inside that ellipse. Drag or arrow keys wipe it off; "Do this step for me" finishes it. **Deviation:** the playbook's part-cutout drag and dipstick step were not built, because no plain-background battery photo was found. This step stands in for them.
3. **Start it up (custom DOM).** Hold the "Hold to crank" button (or Space/Enter) for about 1.8 s; release and the reading falls back. "Crank for me" fills it automatically. Voltage climbs from 11.8 to 12.6 V. Ends on the result for the faulty part and shows the CTA.

The CTA block is hidden on load (`[hidden]{display:none!important}`). Skip works from load, before the photos decode.

## Photos
- `img/engine.jpg`: "Open Hood of a Car", Sergey Meshkov (Pexels @19x14), pexels 8478228. Cropped to 4:3. The blue battery sticker and a white barcode sticker are covered by a cloned patch. Brand logos on the other candidates (Chevrolet, Energizer, a Hyundai badge) rejected.
- `img/mechanic.jpg`: "Mechanic at Work", Sergey Meshkov (@19x14), pexels 8478268. Seen from behind, no face.
- `img/cables.jpg`: Daniel @ bestjumpstarterreview.com, pexels 5572271.
- `img/mud.webp`, `img/grime-1.webp`: copied from the HVAC template's real dirt textures.
- Credits: `img/CREDITS.md`.
- Gap: no photo for brakes and tires (the services card shows `[photo to add]`). The pinned section and the services cards reuse the same three photos as crops.

## Mask method
No rembg mask was needed. The game base is a full photo. Only the erase mask is drawn: an ellipse per faulty spot (battery rx 64/ry 48 at 500,360; coolant 44/42 at 370,347; air box 62/38 at 489,277). The spots were checked against a marker overlay before use.

## Verification
- Redesign check: auditor `0 fail, 0 warn`; `tools/compare-structure.js examples/mobile-mechanic examples` PASS; play test (desktop, phone, reduced motion by mouse, keyboard and Skip) 29 pass; phone touch test pass.
- Older (pre-redesign) auditor run: 0 fail, 10 warn. Warnings: `Skip` and the nav logo under 40 px on phone; four hidden radio inputs on book.html and golive.html; template text under 13 px on golive.html. Header sheet not reviewed by eye.
- Game test (`/tmp/claude-0/s/300136095297/scratchpad/mm-test.js`, port 8836, server killed after): **52 pass, 0 fail**. Covered: desktop mouse, phone mouse, reduced motion (mouse), desktop keyboard, phone keyboard, Skip and Play again at desktop and phone. Every run reaches stage 3 and the CTA shows only at the end, with no console errors. Symptom randomisation: 3 symptoms seen over 8 plays.
- Screenshots: `/tmp/shots-mobile-mechanic/`. The "cranking" frame was taken after the end state, so it does not show a mid-hold state.

## Not tested
- Real touch devices (phone runs used mouse events; `touch-action:none` is set).
- Lighthouse scores.
- Visual check of the full home scroll story and all four inner pages by eye (only the game frames were read).
- Reduced-motion keyboard path.

Links: [[Florida niche sites]]
