---
title: Vacation rental cleaning (Sandollar Turnover Co.)
niche: vacation-rental-cleaning
tags: [florida, example-site, short-term-rental, turnover-cleaning, game]
status: partial
---

# Vacation rental cleaning

Example site for `vacation-rental-cleaning` in `examples/vacation-rental-cleaning/`. Fictional business "Sandollar Turnover Co.", Destin FL, phone (555) 555-0125. Short-term rental is named; Airbnb and VRBO are not named as partners. Index: [[Florida niche sites]].

## Game (playbook: tourism-leisure, "Turn the unit")
1. Sweep the sand: erase mode, sand texture from `img/sand.jpg` masked to the floor (`img/floor-mask.png`).
2. Wipe the counter: erase mode, brown splashes filled from the spill crop, masked to the counter (`img/counter-mask.png`).
3. Make the bed: paint mode, linen texture over the bed crop (`img/bed-crop.jpg`, `img/bed-crop-mask.png`).
4. Reset the checklist: custom DOM step, 3 random items of 5 placed in random order, drag by pointer, click-to-select with arrow keys and Enter, "Do this step for me".

Engine: `service-game.js` (`ServiceGame`). Each play randomises mess placement and item order.

## Palette and type
Navy #0C3642, navy2 #15505E, teal #127C7A, teal-hi #4FC1B8, frost #E6F3F1, ice #9ED9D2, coral #E07A3F, paper #FFFFFF, ink #14202A, mute #55636E, line #D7DEE2. Barlow Condensed (display), Source Sans 3 (body), IBM Plex Mono.

## Photos and masks
Seven real free photos, each opened and checked by eye (credits in `img/CREDITS.md`). Masks are hand-drawn PIL polygons with a 1 px Gaussian blur, not rembg. The bed mask is an approximate outline.

## Checks
- Auditor (`tools/audit-site.js`, final run): 0 fail, 4 warn. Warnings are tap targets under 40 px: the brand logo on golive, services and work at phone width, and four inputs plus the logo on book at phone width.
- Game test (`/root/.claude/scratch-vrc/test-game.js`, run in the foreground on port 8831, final run after the CSS tweak): CTA hidden on load and Skip visible on load in every viewport. Mouse, keyboard, Skip and Play again all reach stage 4 with the CTA visible, and no page or console errors.
  - desktop-1280: mouse and keyboard pass.
  - phone-390: mouse and keyboard pass.
  - reduced-motion: mouse and keyboard pass. The mouse log shows the sweep recorded as stage "2" in one place, which the test accepted; the run still completed.
  - skip and Play again: skip reaches stage 4 with the CTA visible; Play again returns to stage 0 with the CTA hidden.

## Partial or untested
- The bed step uses a cropped photo and an approximate mask.
- The spill angle is overhead, which does not match the counter photo's angle.
- The header sheet was rendered but is too small to judge in detail.
- Four tap-target warnings remain (see Checks).
- No Lighthouse run.
- golive.html is text only, with [placeholder] values and no $ amounts.
- Real pricing, hours and the business's own photos are placeholders.
