---
title: Plumbing example site
niche: plumbing
tags: [websites, florida, examples, plumbing, interactive-game]
status: rebuilt
---
# Plumbing example site

Folder: `examples/plumbing/`. Index: [[Florida niche sites]]. Brief: docs/niche-build-brief.md. Playbook: `interactive-website/references/niches/trades.md` ("Plumbing").

## Fictional business
- Cypress Line Plumbing, Orlando (also Winter Park, Kissimmee, Sanford). Phone (555) 555-0117.
- Prices, fee, hours, licence and warranty term are bracketed placeholders. No reviews, stats or licence numbers are invented.

## Palette and type
- Steel blue `#2F6F8F`, light steel `#6FB3D1`, deep slate navy `#0E2433`, steel shadow `#1d4a63`, frost `#E4F0F3`, ice `#8FD3E8`, warm white paper `#FBF9F5`, ink `#14202A`.
- Barlow Condensed (headings), Source Sans 3 (body), IBM Plex Mono (readings). Google Fonts CSS only.

## Game: "Stop the leak yourself" (custom DOM steps, no ServiceGame)
1. **Find the leak.** Tap four parts on a real under-sink photo (`img/leak.jpg`): supply valve, braided hose, top joint, drain pipe. One is random each play and is the real leak; the others read dry. Stage advances after the find, with a short pause.
2. **Snug the fitting.** `img/fitting.jpg` with a dial overlay. Each "Turn a quarter" press rotates the dial 90 degrees. The number of turns needed is random (3 to 5) each play. Keyboard: the button is focusable, Enter works.
3. **Run the tap.** `img/faucet.jpg` with a gauge overlay. "Run the tap" starts a 2.6 s ramp (1 ms with reduced motion); the needle settles and the step completes.
- CTA "Book a plumber" appears only at stage 3. "Skip to the result" and "Play again" are present.
- The playbook's step 2 (paint plumber's tape) and erase step (water on the floor) are **not built**. The erase step would need a real puddle texture that matches the floor photo; no matching photo was sourced. The custom steps follow the brief's "most plumbing steps are custom" direction.

## Photos (see `examples/plumbing/img/CREDITS.md`)
- Pexels 6419128 (Anıl Karakaya): `pipe.jpg`; `leak.jpg` is a 4:3 crop of it.
- Pexels 7220892 (cottonbro studio): `sink.jpg`; `fitting.jpg` is a crop of it.
- Pexels 4194862 (kaboompics): `faucet.jpg`.
- Unsplash ex8HCpm2S1A (Niloufar Mirhadi): `puddle.jpg`.
- Rejected after reading: a boiler with a visible brand, a red backflow valve with a visible maker name, a radiator thermostat with a maker mark, and an Unsplash+ plumber photo (paid).
- Missing: a water heater photo (the water-heater service card has no image), a plumber arriving at a home, and a drain-snake photo. Some photos are reused across the page. Mask method: not applicable, since no ServiceGame stage uses a cutout.

## Verification
- Auditor: `node tools/audit-site.js examples/plumbing` gives **0 fail, 10 warn**. The warns are phone tap targets under 40 px (logo link, hidden radio inputs on book/golive, the skip link), and template text under 13 px on golive.
- Game test (Playwright, `interactive-website` path, port 8827, run in the foreground): **36 pass, 0 fail**.
  - 1280x800 mouse: start CTA hidden; find, snug, run each reach the next stage; CTA visible at the end; progress 100; no console errors.
  - 1280x800 keyboard only (focus + Enter for every step): same result.
  - 390x844 mouse: same result, and skip and play-again pass.
  - 1280x800 reduced motion: same result.
  - Skip to the result and Play again pass on desktop and phone.
- One earlier phone run timed out waiting for the turn button (reported "not visible" for 30 s). It was not reproduced on the rerun. Cause not found; the suite passed on that rerun, 36 of 36.
- Layout fix during testing: on phones the four hotspots overlapped each other and the sticky call bar covered them, so they are stacked as full-width buttons below the photo at 640 px and under.
- Screenshots (not in the repo): under the scratchpad `plumb/shots/`.

## Not tested or partial
- Reduced-motion run used `reducedMotion: 'reduce'`; no real assistive technology test.
- Only three real photos are used for the game; the pin and service cards reuse them.
- Real pricing, licence numbers and reviews: none.
- golive.html is the template's simulated checkout, labelled as a demo, with no plumbing copy changes.
- The HVAC template's unused CSS (`.cool`, `.sg-stage`) remains in the stylesheets.


## Redesign (emergency dispatch, rebuilt from the brief)
- Rebuilt from `docs/design-briefs.md` ("Emergency dispatch"). No shared section skeleton: index is hero (huge phone number), triage ("Water where it shouldn't be?": Leak, Clog, No hot water open their own do-this-now steps), game, "Before we arrive" checklist, service price sheet, call-out band. Sticky bottom call bar on every page.
- Fonts self-hosted in `fonts/` (Barlow Condensed 700/800, Barlow 400/500/600, latin woff2 from @fontsource). No external requests.
- Palette: copper #b87333 (copper ink #8a4f1c for small text), water blue #1d6fb8 (water ink #155a98), white, ink #101c27.
- Game logic kept (random leaking part, random 3 to 5 quarter turns, mouse, touch, keyboard, Skip, Play again) and moved to `game.js`. On phones the four leak spots now stack as full-width buttons under the photo (they overlapped before, and a tap could land on the wrong part).
- Pages rewritten: index, services, work (dispatch-log run sheet), book, golive. `home.js` and `home.css` removed. Price stays a `[price]` placeholder. Fee, range, licence and warranty remain bracketed placeholders.
- Verification: compare-structure PASS; audit-site 0 fail, 0 warn; Playwright 56 checks pass with no console errors (triage, mouse, keyboard, touch, Skip, Play again at 1280 and 390, reduced motion). Test script lives in the scratchpad, not the repo.
- Gaps: no real assistive technology test; erase (puddle) step and a water-heater photo still not built; the game's four spots are placed by eye on the leak photo; GSAP scroll effects only checked by screenshot, not by Lighthouse.
