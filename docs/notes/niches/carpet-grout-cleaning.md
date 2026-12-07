---
title: Carpet, tile and grout cleaning (example site)
niche: carpet-grout-cleaning
tags: [websites, florida, examples, carpet, grout]
status: redesigned
---
# Carpet, tile and grout cleaning

Example site: `examples/carpet-grout-cleaning/`. Brief row: `docs/design-briefs.md` (close-up texture study). Index: [[Florida niche sites]].

## Business (fictional)
- Pelican Grove Floor Care, Clearwater. Phone (555) 555-0127. Area: Clearwater, Largo, Dunedin, Safety Harbor (Pinellas County).
- Prices, drying times and any years in business are placeholders ([price], [hours]). No reviews, licences or stats.

## Design (redesign, built from the brief)
- Pages: index, services, work, book, golive. Shared `site.js` builds the top bar and footer.
- Top bar: solid, slim (58px). Links from 1000px; phone and Book button from 700px; Call and Menu on phones.
- Palette: tile white #f5f5f2, tile2 #e9e9e4, grout gray #8b8a85, teal #1fa39a (graphics), teal-dark #0c6e68 (buttons and text), ink #1b2220.
- Type: Libre Franklin 400/600/800, self-hosted in `fonts/`.
- Home order: macro hero (grout close-up, dirty/clean seam you drag or slide, zooms on scroll) → room cards in three sizes (living, kitchen, bath) → game → two seal options (clear vs tinted, CSS grout swatches) → booking strip.
- Signature: the macro zoom on the grout line as you scroll. Reduced motion shows a static macro view.
- Game: "Clean the grout yourself", one erase stage over the real tile photo (`grout-game.js` + `service-game.js`). Mouse, touch, keyboard, "Do this step for me", Skip before and after load, Play again. Play again scrolls the stage back into view (it used to jump the page away from the stage).

## Photos
- Only real photo: `img/tile-floor.jpg` (Unsplash, Everest Louis). Used for the hero (macro crop, dirty overlay made from `mud.webp` and `grime-1.webp`) and the game base. The hero caption says it is a treatment of a stock photo, not a job.
- Credits: `img/CREDITS.md`. Wikimedia Commons search returned HTTP 429 during this build, so no room, carpet or sealer photos were added.

## Verification (last run)
- `node tools/compare-structure.js examples/carpet-grout-cleaning examples`: PASS.
- Auditor: 0 fail, 0 warn.
- Playwright (`/tmp/claude-0/s/300136095297/scratchpad/carpet-test/carpet-test.js`): 34 pass, 0 fail. Covers desktop 1280 mouse game to end, Play again, keyboard sweep, Do-this-step, Skip before and after load; phone 390x844 touch game and seam, menu; reduced motion game; no console errors on all pages.
- Screenshots: `/tmp/claude-0/s/300136095297/scratchpad/shots-carpet/` (home-1280.png, desk-*.png, phone-*.png).

## Gaps (honest)
- One real photo only. Room cards and seal options are type and CSS; no room, carpet or sealer photos yet.
- The engine warns that the game mask covers the whole canvas (it is a full-frame rectangle, as before). The dirt is a stand-in texture, not dirty grout lines.
- Not tested: Firefox, Safari, real touch hardware, Lighthouse scores.
- The skill tools (`Skill`, `anti-vibe-polish`) were not available as tools; the SKILL.md files under `/root/.claude/skills/synced/` were read and applied by hand.
