---
title: Boat lift installation and repair
niche: boat-lift
tags: [websites, florida, examples, marine]
status: redesigned
---
# Boat lift installation and repair

Example site: `examples/boat-lift/`. Brief: [[niche-build-brief]]. Row in [[Florida niche sites]]. Design row: `boat-lift` in `docs/design-briefs.md` (tide chart engineering).

## Fictional business
Manatee Pass Lift & Dock, Cape Coral. Phone (555) 555-0129. Licence, insurance, hours, reviews, counts and prices are `[placeholder]` brackets. The golive page shows `[price]`, never a dollar amount.

## Design (redesign-16)
- Archetype: tide chart engineering. Hero is a sample tide curve with a bunk marker and a slider. "Set it above the tide" jumps the marker to clear.
- Page order (home): chart hero, lift types table, "Check the lift yourself" game, upkeep timeline, closing call to action. Other pages: services (sticky photo ledger), a lift check (log sheet with time placeholders), book (form and spec sheet), make it live (rate rows and summary).
- Top bar: solid night navy, index-style tabs that stand up from its bottom edge. The phone menu opens a solid panel. The bar hides on scroll down and shows reading progress along its bottom edge.
- Palette: paper `#f2efe8`, night `#133040`, dock wood `#8b6a4a` (buttons, marker), water `#2a6f97` (curve, focus, progress), steel `#9aa5ad`. No purple.
- Fonts (self-hosted in `fonts/`, from @fontsource): Exo 2 600 and 700 for headings, Inter 400 and 600 for body. Tabular numbers for readings.
- Section classes are new: `chart-hero`, `kinds`, `playbox`, `upkeep`, `closing`, `ledger`, `logsheet`. No band, hook, pin, h-wrap, numbers, frost or marquee.

## The tide chart (hero)
- Illustrative sample curve, drawn in SVG (`#tide-curve`). Labelled as sample water level, not live tide data, in the HTML above the chart and in the page text.
- The bunk marker moves with a range slider (44 px tall on phone) and a "Set it above the tide" button. The status line says whether the bunks clear the sample high tide.
- On load (not reduced motion) the curve draws and the marker rises once, then the visitor takes over.

## The game: "Check the lift yourself"
Three steps, randomised each play, behaviour kept from the earlier build (logic in `tide.js`, markup in `index.html`, styles in `style.css`).
1. **Find the worn part.** Four "+" hotspots on a real photo of a boat on a dock lift. One of three part types is worn each play (motor cover, guide post and cable, bunk).
2. **Set the bunks for the tide.** A random tide line (42 to 58 percent) with a water tint. A slider raises the keel marker; the step clears when the keel is 6 percent above the tide line. "Set it for me" jumps to a clear position.
3. **Run the lift.** Hold the button (mouse, touch, or Space/Enter) and a load gauge fills; it drops back on release. "Run it for me" finishes the step.
- Keyboard: Tab to hotspots, Enter; arrows or End on the slider; Space or Enter to hold.
- "Skip to the result" works at any time. "Play again" gives a new worn part and tide line.
- The result card (with the book button) shows only at the end. No fixed bottom bar, so nothing covers it on a phone.

## Photos
- `img/hero-lift.jpg`, `img/game-lift.jpg`, `img/hull-detail.jpg`: Pexels photo 13048952 (boat on a dock lift, marsh behind, no readable names). `game-lift.jpg` is a 4:3 crop with hotspots placed by hand (motor covers, guide post, bunk).
- `img/lake-lift.jpg`, `img/lake-dock.jpg`: Unsplash photo by Quinn Simonson (old lift frame in a lake).
- Every photo caption and alt text says "stock photo" where it is used. No caption claims a stock photo is this business's job.
- Credits in `img/CREDITS.md`. Photos used in drags or stages have `draggable="false"` and no user-select.
- Gaps: two real photo sources only. No photo of a real lift check, the tide line, a cable close-up or a real motor. Replace with the owner's photos, ideally a before and after of a lift check.

## Known deviations
- The tide step does not move the boat. The photo is flat, so the bunk marker moves instead.
- The cable hotspot is the white guide post; no separate cable is clearly visible in the photo.
- The hero chart and the game step 2 use the same idea. The chart is a sample; the game uses the photo.

## Test results (redesign-16)
- Structure: `node tools/compare-structure.js examples/boat-lift examples` prints PASS.
- Auditor: `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/boat-lift <out>`: **0 fail, 2 warn**. Warns: hidden radio inputs under 40 px on phone (book, golive). The visible labels are the tap targets.
- Playwright (foreground, own static server): **45 pass, 0 fail**.
  - Desktop 1280 mouse: all steps, result card, play again. Desktop keyboard: Enter on hotspots, End on the slider, Space hold. Desktop skip.
  - Phone 390x844 touch: taps on hotspots, slider set, pointer hold dispatched in script.
  - Reduced motion: keyboard full run and skip, at 1280 and 390.
  - Console errors: none in any run.
- Screenshots in `/tmp/claude-0/s/300136095297/scratchpad/shots-boat-lift/` (home-1280.png, home-390.png, stage, done states). Read by eye: desktop hero (chart beside headline, above the fold), phone hero, game step 2 and result on phone, hotspot positions on the photo, services, work, golive.

## Not tested
- Real-device touch on the hold button (tested with dispatched pointer events and Playwright mouse, not a phone).
- Lighthouse scores.
- Book form validation and the make-it-live selection were checked by audit and the screenshot only, not clicked through in the test.
