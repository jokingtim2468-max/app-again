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
- License, permit office, price ranges, plan terms: all [placeholder]. Appliance wattages: none stated, typical only if added later.
- Facts used: hurricane season June 1 to November 30. No counters with invented numbers.

## Look
- Steel grey `#2A3138`, grey-blue `#3A434C`, storm amber `#E0A526` (hi) and `#A65E0E` (buttons), frost `#E6E9EC`, white paper.
- Type: Barlow Condensed (headings), Source Sans 3 (body), IBM Plex Mono (readings). Google Fonts CSS only.

## Game: "Power the house"
Steps follow the trades playbook (`generator-install` in `references/niches/trades.md`), built as custom DOM (no ServiceGame; no erase/paint step):
1. Place the generator: drag or arrow keys (Shift for fine steps) onto one of three random lawn pads. Red zones (doors and windows, the AC units) refuse a drop.
2. Connect the transfer switch: pick a line (click or drag), then press its port. Port order is shuffled each play.
3. Test the switch: flip the lever; the four rooms (kitchen, living room, bedroom, hallway) light one at a time in a shuffled order.
- The CTA ("Book a generator install") appears only at the end. Skip to the result and Play again work; Skip also works with the vendor scripts blocked.
- The brief's suggested outage steps (loads, sizing, flip) were not used because the playbook has its own steps; the brief says to use the playbook.

## Photos
- House side yard: Josh Lemmon, Unsplash, read in full (no faces, no readable plates or logos). Used for hero and game scene.
- Generator photo: NOT FOUND. About 14 searches on Unsplash, Pexels and Pixabay. Rejected for branding or wrong subject: turqpower (logo and URL), Bundu Power and SunSynk (logos), Atlas Copco (brand), Jackery and Zendure (brand), a cooling tower, a boat engine, a mine generator room. The game shows a labelled placeholder ("Generator [photo pending]") until a clean photo is found.
- Mask (rembg, hand patch): not made, because there is no generator photo yet.

## Verification
- Audit (`NODE_PATH=$(npm root -g) node tools/audit-site.js examples/generator-install /tmp/audit-generator-install`): `0 fail, 4 warn`.
  Warnings left: phone-bar tap targets on all pages, and four input fields on the book page (template markup).
- Game test (`/tmp/gen-test/game-test.js`, Playwright, 1280x800, 390x844 and reduced motion): `SUMMARY 37 passed, 0 failed`. Covered: house photo loads; CTA hidden on load; mouse drag, click and lever for all three steps; keyboard arrows and Enter for all three steps; Play again; Skip; no console or page errors; Skip with vendor scripts blocked.
- Screenshots: `/tmp/shots-generator-install/` (read: desktop start, desktop end, mobile step 2 after the padding fix).

## Not tested
- Real generator photo, mask and placement polish (step 1 uses a placeholder token).
- Lighthouse scores, real drag on touch devices, screen-reader pass.
- The pinned scroll story from the template was dropped (no second photo); the horizontal services row is text-only.
