---
title: Ceramic coating and paint protection example site
niche: Ceramic coating and paint protection
tags: [websites, florida, examples, ceramic-coating]
status: redesigned
---
# Ceramic coating and paint protection example site

Example site for a fictional business, built from the interactive-website skill and the vehicle-marine playbook ("Ceramic coating" section). Brief: [[niche-build-brief]] (docs/niche-build-brief.md). Part of [[Florida niche sites]].

## Business
- Name: Gulf Glaze Coatings (fictional, not a real company). Miami, Coral Gables, Doral and the Keys.
- Phone: (555) 555-0131.
- Placeholders, no invented claims: coating brand, durability years, warranty terms, cure time, every price (`[price]`).

## Look
- Palette: night #061322, deep blue #0B3D66, steel blue #1C5C8F, chrome #C9D3DC, chrome highlight #F2F6FA, ice #7FC8F0, accent #3FA9F5, paper #F3F6F9, ink #0A1A2A.
- Type: Chakra Petch (display, Google Fonts CSS) and Manrope (body).
- Different from the HVAC and auto-detailing sites: blue-black with chrome, a dash-style display face, and a game that works on decontamination and sheen rather than wiping dirt off a whole car.

## Game: "Prep the panel yourself" (2 steps, built)
1. **Decontaminate** (erase, `strength` 0.3, so it takes several passes). The layer is a real photo of dried water rings and residue (alpha cut from the photo's bright rims). Each play randomises the window, flip and tilt (`randomSheet`), lit by the base photo's light (`settle`).
2. **Apply the coating** (paint, goal 0.7). A coat sheen with beads, built from a blurred copy of the same photo (smooth reflections) plus its bright glints. Brushed areas take on the gloss.
- Payoff: after the coat, about 34 water beads sit on the panel, then roll down and off, drawn in code on an overlay (small, not a photo). The CTA ("Book a consult") appears only at the end.
- Step 3 "polish out the swirls" is **not built**: no real swirl-mark or haze photo was found in about 13 searches.

## Photos (see img/CREDITS.md)
- panel.jpg: dark glossy hood, cropped from a Pexels photo; the headlight and wiper are kept out of frame. Base of the game and hero.
- beaded-hood.jpg: hood with dried water rings and streaks (Pexels). Pinned step 1 photo, and the source of both game layers.
- water-spots.png, coat-sheen.png: layers cut from beaded-hood.jpg (not new photos).
- panel-mask.png: rectangle inset 4% from the edges, made in this build. A panel close-up is flat, so the rectangle is the honest fit; the engine's warning for near-full masks is avoided by the inset.
- Rejected: an Unsplash car-wash photo (readable plate), a Pexels hood with a chrome emblem, and two Unsplash+ results.
- Photographer names are not recorded in CREDITS.md yet: fill them from each page before launch.

## Verification
- Auditor (`tools/audit-site.js`, final run after the last edit): **0 fail, 0 warn**. "All checks passed."
- Game test (Playwright, scratch script; served on 8834, not kept in the repo): **23 pass, 0 fail**, no console errors.
  - desktop 1280x800, mouse: decontaminate and coat both reach `data-stage` 2 / `data-progress` 100; CTA hidden until the end; Play again resets to stage 0 and hides the CTA.
  - phone 390x844, mouse: same results.
  - desktop, keyboard only (arrow keys, starting from the top-left): decontaminate and coat both complete; CTA shown at the end.
  - reduced motion, "Do this step for me" button: both steps complete; Play again resets.
  - Skip before the game loads (no scroll): the result shows at once and the CTA appears.
  - Skip in the game: completes both steps and shows the CTA.
- Not tested: the real game on a touch screen, a tablet width, Safari or Firefox, Lighthouse scores, and screen-reader reading of the game steps.

## Notes
- `[hidden]{display:none!important}` in style.css keeps the CTA hidden on load.
- `service-game.js` changes from the template: `data-stage` and `data-progress` are set at the end (100 and the last stage index), and `skip()` is returned for the outer Skip button, which works before the game loads.
- The Skip button is outside the engine; the engine's own copy is hidden (`.sg-ui .sg-skip`).

## Redesign (redesign-18)
- Layout is its own: light silver "bench" surface, carbon solid top bar (48px), sections hero / exploded layers (dark) / prep test / relative protection bars / closing (dark) / footer. Type: Syne (display) and Inter (body), self-hosted in fonts/.
- Signature moment: the hero test panel carries water beads that roll off as you scroll (scroll-driven, no pinning). Reduced motion: beads stay put.
- Gloss meter reading (86 GU) is illustrative and labelled as such. Durability, cure time and coating brand are [placeholder]. Protection bars show order only, not years.
- Game: same two steps and engine (decontaminate, apply the coating). Stage is focusable; Skip works before load and during play.
- Verification: auditor 0 fail, 0 warn. compare-structure PASS. Playwright at 1280 and 390 (touch): mouse, touch, keyboard, Skip and reduced motion all reach stage 2 with no console errors. Not tested: Safari/Firefox, a real touch device, Lighthouse.
- Photo credits unchanged (img/CREDITS.md); photographer names still to fill before launch.

