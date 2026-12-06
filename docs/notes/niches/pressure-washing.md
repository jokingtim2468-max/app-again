---
title: Pressure washing (example site)
niche: pressure-washing
tags: [websites, florida, examples, pressure-washing]
status: passed (audit 0 fail, 1 warn; game test passed on desktop, phone, reduced motion)
---
# Pressure washing: example site

Folder: examples/pressure-washing/ (index, services, work, book, golive pages).
Business in the copy: "Gulfside Pressure Co.", Tampa (fictional, placeholder details). Part of [[Florida niche sites]].

## Game: "Blast the driveway"
Three steps, the ones a crew uses on a grimy driveway. Built on the ServiceGame engine (copied from templates/hvac-site, with a new `wand` brush that paints clean stripes).

1. Spray the grime: wand erase over a grime sheet (photo darkness used as alpha, lit by a light map from the base photo). Goal 90%.
2. Oil and rust: lighter wand erase over a rust stain sheet. Goal 85%.
3. Curb mildew: wand plus rinse effect over a mildew band along the bottom edge. Goal 85%.

Each play picks a random window, flip and offset of the grime/rust photos and random blob positions, so no two plays match. "Do this step for me" and "Skip to the result" buttons are present; keyboard arrows work. The payoff is a before/after slider (drag, touch or arrow keys) built from a snapshot of the base plus all grime layers.

Driveway mask: hand-traced polygon (800x600), 1px blur, saved as RGBA PNG. rembg (isnet-general-use) was tried and rejected because it picked the house, not the slab.

## Palette and type
- Navy #1F262B, navy2 #2E373E, sun yellow #F2B705, sun-hi #FFD043, frost #EBEEF0, ice #A9D6E3, ink #1A2025, mute #5B656C, line #D3D9DD.
- System font stack (no Google Fonts import).

## Photos (all Unsplash, free licence; see examples/pressure-washing/img/CREDITS.md)
- Driveway base: https://unsplash.com/photos/modern-white-house-two-garage-doors-and-concrete-driveway-mledaZ8XtVM
- House card: https://unsplash.com/photos/modern-white-house-with-large-windows-and-a-concrete-driveway-W7XqqixNnII (crop)
- Patio card: https://unsplash.com/photos/circular-paved-patio-with-low-stone-wall-and-green-bushes-NvApISBMvXY
- Walkway card: https://unsplash.com/photos/wildflowers-growing-between-paving-stones-pIca3LDmm48
- Grime layer: https://unsplash.com/photos/a-close-up-of-a-dirty-surface-with-black-spots-P2t3V68kNvw
- Rust layer: https://unsplash.com/photos/textured-concrete-surface-with-stains-and-imperfections-v5vkr3ZMjtc

## Verification
- Auditor (`NODE_PATH=$(npm root -g) node tools/audit-site.js examples/pressure-washing`): `0 fail, 1 warn`. Warning: 4 tap targets under 40px on book.html at phone size (hidden radio inputs; likely false positives).
- Game test (Playwright, 1280x800, 390x844 touch, reduced motion): all three viewports reach stage 2, progress 100, payoff visible, 0 console errors after the willReadFrequently fix.

## Not done / open
- No dirty-driveway or black-mildew photo at a similar angle was found. The grime and rust layers are overhead concrete photos and the mildew layer is the grime photo tinted green-grey. Swap in real photos before use.
- The wand stripe look was not checked closely by eye (screenshots show the slab clean after stage 1, not the stripe texture).
- The hero has no dirty/clean slider; counters show site facts only; no real before/after gallery.
- Phone tap-target warning on book.html is probably from hidden radio inputs.
- golive page is a checklist, not a payment page. No licence, insurance or review numbers were invented; all such details are [placeholders].
- Business details (hours, phone, area) are placeholders.

## Orchestrator review (2026-12-06)
- Auditor re-run by orchestrator: 0 fail, 1 warn.
- Grime layer is too faint on desktop: the dirty start barely differs from clean. Needs heavier, real same-angle dirty-driveway texture.
- "3 steps in the game below" counter is filler; replace with a real site fact.
- Status: usable draft, needs a game-art pass before showing clients.
