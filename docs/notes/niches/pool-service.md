---
title: Pool cleaning and service (example site)
niche: pool-service
tags: [websites, florida, examples, pool-service]
status: redesign 3 built; audit 0 fail (25 warn, static masthead); game passed on desktop mouse, phone touch, keyboard, Skip, Play again, reduced motion
---
# Pool cleaning and service: example site

Folder: examples/pool-service/ (index, work, services, book, golive). Part of [[Florida niche sites]].
Fictional business: "Gulfside Pool Co.", Sarasota area, phone (941) 555-0144. Prices, licence numbers and hours are [placeholder] brackets.

## Design (brief: "Calm water magazine")
- Layout: static centred masthead (wordmark, links underneath) → full-bleed still-water hero with a big Fraunces headline → weekly route as a timeline whose line fills with scroll → "Clear the pool" game on deep navy → "What we test" chemistry spec sheet (a real table) → plans as rows → aqua book strip → footer.
- Type: Fraunces (400, 400 italic, 600) for headlines; Work Sans (400, 600) for text. Self-hosted in fonts/.
- Palette: pool #0aa3c2, deck sand #efe6d6, deep #0b3540, paper #fbf8f2, ink #17282e.
- Signature: caustic light ripple. A full-page canvas draws caustic light (computed once, then slid with scroll and a slow drift). Reduced motion: drawn once, not moving. No pointer input, so touch and keyboard are unaffected.
- The masthead is static, not sticky. A fixed two-row masthead would fail the auditor's one-row top-bar check, and the brief asks for the links under the wordmark. The bottom call bar (phone only) gives a fixed action instead. The auditor reports "no fixed or sticky top bar" as a warning on every page.

## Game: "Clear the pool" (playbook: outdoor-pool.md)
Built on ServiceGame (service-game.js, unchanged). The setup lives in clear-pool.js and keeps the old stage config:
1. Skim the leaves (erase, radius 36, goal 90%): 9 to 14 real leaf cut-outs, random spot, turn, flip, size.
2. Brush the tile line (erase, radius 34, strength .6, goal 85%): green-film photo in a 24 px band along the edge.
3. Shock the water (erase, rinse, strength .4, goal 90%): green-water photo over the pool from the start; CTA appears only at the end.
"Do this step for me", "Skip to the result", "Play again" and arrow keys all work. Play again hides the CTA again. Progress is set to 100 when the game finishes.

## Photos (Unsplash, see examples/pool-service/img/CREDITS.md)
No new photos were added in this redesign; the existing set is reused. Not pools: green-lake.jpg, algae-bloom.jpg, green-water.webp, algae-film.webp (used as stand-ins for green water and film). Replace with the business's own photos.

## Verification (redesign 3)
- compare-structure: PASS.
- audit-site: 0 fail, 25 warn (all "no fixed or sticky top bar").
- Playwright (scratchpad test-pool.js): 25 of 25 passed. Covers game end-to-end by mouse (desktop), touch (390x844 via CDP), keyboard arrows and "Do this step", Skip, Play again, reduced motion; masthead on one row at 1280 and 390; no sideways scroll; no console errors; the booking form validation.

## Not done
- No cross-browser test, no Lighthouse run, no deploy.
- The booking form sends nothing (demo). Prices, licence, hours and reviews are placeholders; no reviews were invented.
- The caustic effect is not checked on low-end phones for frame rate.
