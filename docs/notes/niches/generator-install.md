---
title: Generator installation: example site
niche: generator-install
tags: [florida, trades, generators, hurricane, example-site]
status: partial
---

# Generator installation: example site

Example site: `examples/generator-install/`. Links: [[Florida niche sites]].

## Fictional business
- Name: Lighthouse Point Generator Co. (fictional)
- City: Tallahassee and the Big Bend. Phone: (555) 555-0119. After-hours line: [placeholder]
- License, permit office, price ranges, plan terms: all [placeholder]. Golive uses [price] only.
- Facts used: hurricane season June 1 to November 30. No counters with invented numbers.

## Design (redesign 12, from docs/design-briefs.md)
- Archetype: power status board. Dark instrument panels, green = running, amber = grid or warning.
- Type: Rajdhani (headings and readings), Inter (text). Self-hosted in `fonts/` (latin woff2 from @fontsource).
- Palette: panel #14171c, panel #1c2128, power green #3ddc84, amber #ffb300. The install log is a light spec sheet.
- Page order: hero (status panel with load meter) → rough sizing calculator → "Power the house" game → install log → book CTA.
- Nav: solid dashboard top bar with a status dot; solid background, hides on scroll down.
- Pages: index, services (spec table, not cards), work ("How we work": load list sheet and test-run checklist), book (quote form, demo), golive (simulated checkout, [price] only).
- Signature moment: the load meter needle springs toward its reading as you scroll; reduced motion jumps to the value.
- Sizing calculator: typical appliance kW ranges, labelled as a rough guide, not a load calculation or quote. Peak = running high + the largest motor-start allowance.
- Game steps (unchanged from the playbook): place the generator on a pad clear of red zones (amber here), connect the transfer switch lines, test the switch room by room. Skip, Play again, mouse, touch, keyboard and reduced motion all work.
- Fix in this pass: dragging a line (chip) onto its port now works (the chip captures the pointer).

## Photos
- House side yard: Josh Lemmon, Unsplash, read in full (no faces, no readable plates or logos). Used for the hero panel and the game scene. Credit in `img/CREDITS.md`.
- Generator photo: NOT FOUND. Wikimedia Commons has standby generator photos under CC BY-SA 2.0, but they show generator buildings, not home units, and the Commons image host returned errors during this pass. Unsplash and Pexels block automated access (bot challenge), so they were not searched in this pass. The game token is labelled only "Generator unit".

## Verification (redesign 12)
- `node tools/compare-structure.js examples/generator-install examples`: PASS.
- Auditor: 0 fail, 0 warn.
- Browser test (Playwright, 1280x800, 390x844 with touch, reduced motion): 23 pass, 0 fail, no console errors. Covered: needle low on load and at 58 after scroll; mouse drag and chip-to-port drag; keyboard arrows and Enter on all three steps (focus set by script, not by Tab); touch drag and taps; Play again; Skip; calculator by mouse, keyboard and tap; Skip with vendor and motion scripts blocked.
- Screenshots: `/tmp/claude-0/s/300136095297/scratchpad/shots-generator-install/`.

## Not tested
- Real generator photo, and a mask for it.
- Lighthouse scores, real touch hardware, screen-reader pass.
- Header contact sheet checked by the auditor pixel test only; thumbnails too small to judge by eye.
