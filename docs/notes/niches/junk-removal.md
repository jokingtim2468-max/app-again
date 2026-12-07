---
title: Junk removal (example site)
niche: junk-removal
tags: [websites, florida, examples, junk-removal, home-interior]
status: redesigned (truck-load archetype; audit 0 fail, 0 warn; compare-structure PASS; 22 game and scroll checks pass, 0 fail)
---
# Junk removal: example site

Folder: examples/junk-removal/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].
Business in the copy: "Seagrape Haul & Clear", Pensacola (fictional, phone (555) 555-0123). Hours, prices per truck load, licence and insurance are placeholders: "[price]", "[hours to confirm]". Playbook: references/niches/home-interior.md, "Junk removal". Brief: docs/design-briefs.md, junk-removal row (truck-load archetype).

## Design (rebuilt from the brief, not from the shared template)
- Home order: pinned hero with the truck bed, price by load (ledger), the game, what we take and what we leave, closing panel. Nav labels: Home, How we work, What we take, Book a load, Make it live.
- Hero: a cut-away pickup bed (CSS: green cab wall, black rails, steel floor, scale marks 1/4, 1/2, 3/4, Full). Real item photos stack up as you scroll; the cardboard level line rises with them. On desktop the hero pins while the bed fills; on phones it is not pinned (the copy is taller than the screen) and the bed fills as its section scrolls past. Reduced motion: the full bed shows at once, no pin.
- Top bar: solid truck-green bar with a cardboard progress strip. Below 1080 px the links fold into a Menu panel; below 560 px the quote button is hidden (the Menu has "Book a load").
- Fonts: Bebas Neue (headings), Rubik (text), both self-hosted in fonts/ (latin woff2).
- Palette: truck green #2e7d32 (deep #1d4f21), cardboard #c49a6c, black #161816, paper #f4f0e6. No purple.
- Game: "Clear the garage yourself", same three steps and behaviour as before (sort the items, load the truck, sweep the floor with ServiceGame). Code in game.js; the step track is a three-part bar above it. Placed after price by load, as the brief says.

## Files
- style.css (new), site.js (BIZ block, top bar, footer, reveal, booking form), motion.js (Lenis, GSAP, bed fill), game.js (game), service-game.js and vendor/ (shared engine and libraries, unchanged).
- Old home.css and home.js were removed.

## Photos
| File | Use | Source | Photographer / licence |
|---|---|---|---|
| junk-garage.jpg | Game step 1, services and work | Unsplash AuJMUwMBlP8 | seeetz (Unsplash) |
| junk-curbside.jpg | Services curbside row; crops for the bed | Unsplash y9LIQmxqkNE | Ruoyu Li (Unsplash) |
| junk-empty-garage.jpg | Game step 3 base; estate and work pages | Pexels 12771396 | Kevin Chuang (Pexels) |
| load-cardboard-stack.jpg | Truck bed; cardboard row | Wikimedia Commons, Cardboard boxes by Henry Soderlund | CC BY 2.0 |
| load-mixed-debris.jpg | Truck bed; storm debris row | Wikimedia Commons, Junk Pile Tzeret Street 02 | CC BY-SA 3.0 |
| load-*.jpg (other tiles) | Truck bed tiles | Crops of the two Unsplash photos above | As those photos |

Full list in img/CREDITS.md. Commons search was rate-limited after the first few queries, so only two single-subject Commons photos were added.

## Verification (redesign-13)
- compare-structure: PASS.
- audit-site: 0 fail, 0 warn (all five widths, the top bar, anchors, tap targets, console).
- Playwright (22 checks, 0 fail): desktop 1280 mouse, keyboard and Skip; "Play again" re-randomises; bed fills on scroll (0.34 to about 0.72 by mid-pin, 4 to 9 pieces); reduced motion shows the full bed (13 pieces) and Skip works; phone 390x844 with real touch events (CDP touch drags for the sweep, taps for sorting and loading) and Skip; no console errors.
- Screenshots: /tmp/claude-0/s/300136095297/scratchpad/shots-junk-removal/ (home-1280.png taken 4.5 s after load, home-1280-filling.png, home-1280-full.png, home-390.png, home-390-bed.png, game and inner pages).

## Honest gaps
- Only three Unsplash/Pexels photos plus two Commons photos. Most truck tiles are crops (and some mirrored copies) of the same two Unsplash photos. Real before/after photos from the business would replace all of them.
- The sweep texture is still the skill starter's dirt, which reads as stains more than dust.
- Not tested: real phones, Firefox or Safari, Lighthouse scores, and the golive checkout beyond its own simulated steps.
- On phones the bottom call bar covers the lower part of the bed at first load. The golive radio inputs are 44 px hit areas under their labels; the agree checkbox is 44 px.
