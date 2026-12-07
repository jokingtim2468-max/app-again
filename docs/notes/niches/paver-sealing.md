---
title: Paver sealing example site
niche: paver-sealing
tags: [florida-niche, example-site, partial]
status: partial
---
# Paver sealing: Coquina Coast Paver Care (fictional, Jacksonville, (555) 555-0115)

Folder: `examples/paver-sealing/`. Part of [[Florida niche sites]].

## Design (redesign, swatch book)
- Brief: Material swatch book (docs/design-briefs.md). Index order: hero swatch grid, game, matte / wet-look slider, four-step process, booking call. Solid travertine top bar with file-tab links.
- Swatches are buttons: they seal in turn on scroll, flip on click, tap or Enter, and preview on mouse hover. "Show all as found" / "Seal all" resets them.
- Fonts: DM Serif Display, DM Sans (latin woff2 in fonts/).

## Game (2 steps, unchanged order)
1. Clean the grime: erase, goal .9, strength .12, radius 36. Grime = dark film from img/paver-wet.jpg (random window, blurred so joint lines fade, lit by the patio photo), not painted blobs. About 3-4 mouse sweeps.
2. Seal: paint, goal .8, radius 28 (a full set of strokes, not one sweep).
- Engine: keyBoost option (arrow keys move a brush 2.6x larger); role=application; Skip and Do this step kept.

## Photos
- paver-game.jpg: Sean-Paul McKee, Pexels 11373968 (800x600, game base). Mask: paver-mask.png (rectangle with a 12px border, checked by eye).
- paver-wet.jpg (mdreza jalali, Unsplash), paver-joints.jpg (Adham Ragab, Unsplash), paver-pool.jpg (Marty O'Neill, Unsplash, stamped concrete not brick), mud.webp (Zoshua Colah, Unsplash, unused now). Full list in img/CREDITS.md.

## Verification (redesign)
- compare-structure: PASS. audit-site: 0 fail, 0 warn.
- Playwright (1280, 390 touch via CDP, reduced motion): swatches seal on load, toggles work; grime needs 3-4 mouse sweeps; keyboard arrows finish both steps (about 460 presses); Skip, Do this step and Play again work; 0 console errors, 0 broken images, no sideways scroll on phone.

## Known gaps
- No real before-and-after pair. The sealed side and wet-look slider are colour-graded copies of the same photos.
- Only six real paver photos. Unsplash and Pexels search pages and Wikimedia were blocked or rate-limited, so no extra paver photos were added.
- The grime still shows a faint edge where the photo window ends. Efflorescence step not built (no photo).
- Price is not set here: golive shows [price].
