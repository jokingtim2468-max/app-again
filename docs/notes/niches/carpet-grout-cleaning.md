---
title: Carpet, tile and grout cleaning (example site)
niche: carpet-grout-cleaning
tags: [websites, florida, examples, carpet, grout]
status: partial
---
# Carpet, tile and grout cleaning

Example site: `examples/carpet-grout-cleaning/`. Brief: docs/niche-build-brief.md. Index: [[Florida niche sites]].

## Business (fictional)
- Pelican Grove Floor Care, Clearwater. Phone (555) 555-0127. Area: Clearwater, Largo, Dunedin, Safety Harbor.
- Prices, drying times and years in business are bracketed placeholders ([price], [hours], [years], [time]). No reviews, licence numbers or stats.

## Look
- Palette: navy #0B3350, navy2 #14496B, accent #1F6FB2, accent light #4DA3E0, frost #EAF4FB, ice #9ED6F2, hot #E2552B, ink #14202A, mute #55636E, white paper.
- Type: Inter for headlines and body (Google Fonts CSS only).

## Game: "Clean the grout" (partial, one step)
1. **Erase, grout grime** (ServiceGame erase, radius 40, strength .35, goal .8). Base: a real tile floor photo at 800x533 (`img/tile-floor.jpg`). Mask: full-frame rectangle (`img/tile-mask.png`, opaque), since the whole photo is the floor.
   - Dirt: `mud.webp` and `grime-1.webp` (both from the skill starter), laid as random sheets over the whole floor, lit with the floor photo's light (`settle`). This is a stand-in: it reads as a dirty film, not as dirty grout lines.
   - Tuning: radius 30, strength .3, goal .85 stalled at about 75% in tests (each stroke removes too little). Changed to radius 40, strength .35, goal .8.
- **Not built:** step 2 (seal the grout, paint) and the carpet extraction step. No sealer photo and no carpet photo with traffic lanes were found.
- Game ends with a result line and "Book a floor clean". The CTA is hidden on load with `[hidden]{display:none!important}`.
- Skip: the outer "Skip to the result" works before the game loads (shows the result directly) and after (clicks the engine's skip).

## Photos
- Tile floor: "Brown and white ceramic floor tiles" by Everest Louis, Unsplash (free licence). Source: https://unsplash.com/photos/brown-and-white-ceramic-floor-tiles-bnV0OHChRcM. Used for the hero, the game and every card and story image.
- Mud and grime textures: reused from the skill starter (see the starter's CREDITS).
- Checked and rejected:
  - Unsplash+ terracotta mosaic (plus.unsplash.com), excluded as premium.
  - Pexels 9462638 (hand brushing a wall of white tiles): a wall with soap suds, not dirty grout.
  - Unsplash oXVNjt3kFJI (wood floor with a rug) and HUqJeFO0ZBw (styled room with a small red carpet): not carpet-cleaning subjects.
- No real dirty-grout close-up and no carpet photo found after about 14 searches. Replace the textures when found.
- Credits: `img/CREDITS.md`.

## Build notes
- Template: `templates/hvac-site/` copied and changed. Removed HVAC photos and copy. Pages: index, work, services, book, golive.
- golive.html: every dollar amount replaced with [price] (16 in total). Nothing else on the page shows a price.
- Palette and fonts swapped in style.css and home.css. Scroll story, Lenis, GSAP and ServiceGame unchanged.
- Pinned story and horizontal cards use the single tile photo, so they repeat it. Replace with real photos.

## Verification
- Auditor: `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/carpet-grout-cleaning /tmp/audit-carpet-grout-cleaning`
  - Summary: `0 fail, 10 warn`. Warnings: tap targets under 40px on phone (nav logo, skip link, four to six inputs on book and golive), text under 13px on golive.
- Game test (Playwright, server on 8832, serves the folder): **22 pass, 0 fail**.
  - Desktop 1280x800, mouse drag: reaches the end in 8 passes; CTA hidden on load and visible at the end; Play again resets and reaches the end again in 8 passes; no console errors.
  - Phone 390x844, mouse drag: reaches the end in 9 passes; CTA visible at end; no console errors.
  - Desktop, keyboard only (arrow keys, 18 rows): reaches the end; CTA visible; no console errors.
  - "Do this step for me" engine button: reaches the end; CTA visible; no console errors.
  - Skip before the game loads: CTA shows at once; the game does not start over the result; no console errors.
  - Skip after the game loads: CTA visible at the end; no console errors.
  - Reduced motion: reaches the end in 8 passes; CTA visible; no console errors.
- Screenshots (read by eye): `/tmp/shots-carpet-grout-cleaning/` (desk-start, desk-done, phone-start, phone-done, reduce-done). The start frame shows a muddy film over the tile, and the end frame shows the cleaned tile with the progress bar full and the result line.
- Test script: `/tmp/claude-0/s/300136095297/scratchpad/carpet-test/game-test.js`.

## Not tested
- Seal and carpet steps (not built).
- Firefox and Safari, real touch devices, Lighthouse scores.
- Pages other than index, work, services, book and golive were checked only by the auditor (layout and console), not by a click-through.
- Real dirty-grout photo: the dirt is a stand-in, so the game does not yet look like grout grime.
