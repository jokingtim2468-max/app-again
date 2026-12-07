---
title: Soft washing (example site)
niche: soft-washing
tags: [websites, florida, examples, soft-washing]
status: built (redesign-11): audit 0 fail, 16 warn; structure PASS; game passed by mouse, touch, keyboard, Skip, Play again and reduced motion
---
# Soft washing: example site

Folder: examples/soft-washing/ (index, services, work, book, golive). Part of [[Florida niche sites]].

## Design (follows the soft-washing row in docs/design-briefs.md)
- Pages: index (arrive, versus, wash-sec, surfaces, ask), services (surface finder), work (the visit as a route), book, golive (one plan, [price] placeholders only).
- Top bar: solid cream bar with rounded bottom corners, one row, links hidden under 1120px behind Menu. Corner bleed is a WARN (about 1%), not a FAIL.
- Hero: arch-shaped photo with a mist layer. Signature: the mist drifts off the arch as the hero scrolls away (ScrollTrigger scrub sets --d). Reduced motion keeps the mist still.
- Versus: two halves of one soft shape (grey "High pressure", mint "Soft wash").
- Game sits in a mint band after the versus section, with the slate stage. Same engine and step config as before (mildew erase .3, foam paint, rinse .55).
- Fonts: Nunito 700/800 and Nunito Sans 400/600, self-hosted in fonts/ (latin woff2 from @fontsource). No external requests.
- Palette: cream #f4efe6, paper #fbf8f2, mint #9ed8c5, deep mint #2d6f5d, slate #3a4a52, ink #263238.

## Copy rules kept
No reviews, licences, years or awards. Licence line removed. Business details are placeholders in BIZ (site.js). Hours are a placeholder.

## Photos (img/CREDITS.md)
Unchanged: stucco-hero.jpg, wall.jpg, wall-mask.png, mildew.jpg, foam-detail.webp. The mildew is a stand-in (moss on concrete). Foam is a car-foam stand-in.

## Tests (run this round)
- compare-structure: PASS.
- Auditor (tools/audit-site.js): 0 fail, 16 warn. Warns: five hidden radio inputs under 40px on book at phone; faint corner bleed about 0.6 to 1.5% at the rounded bottom of the bar.
- Playwright (scratch script soft-washing-test.js, 25 checks): desktop mouse through all three stages, Play again; keyboard arrows plus Do-this-step; Skip to the result; phone 390x844 with CDP touch events through all three stages; reduced motion mouse run; services finder; golive shows only [price]. No console or page errors. Mist value rises on scroll (desktop) and stays still under reduced motion.
- Screenshots: /tmp/claude-0/s/300136095297/scratchpad/shots-soft-washing/ (home-1280.png, home-390.png, index-full-1280.png, index-full-390.png, game and page shots).

## Gaps
- The orange hero photo is warm, not pastel. A paler stucco photo would suit the brief better.
- Mildew and foam are stand-ins (see CREDITS).
- Real phones, Firefox and Safari were not tested. The Google Fonts import is gone; fonts are local.
- The phone call bar covers the bottom of the result card when the game ends.
- The "Skip before load" check only proves no error is thrown.
