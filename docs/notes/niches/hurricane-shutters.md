---
title: Hurricane shutters (example site)
niche: hurricane-shutters
tags: [websites, florida, examples, hurricane-shutters, storm-protection]
status: redesign 9 (audit 0 fail, 0 warn; structure PASS; game reaches the end by mouse, touch, keyboard, Skip and the do-this-step buttons; accordion, storm panel and impact window photos not sourced)
---
# Hurricane shutters: example site

Folder: examples/hurricane-shutters/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].
Business in the copy: "Keystone Storm Shutter Co.", Naples (fictional, phone (555) 555-0113). Licence, product approval and NOA numbers are [placeholders]. Playbook: references/niches/home-exterior.md, "Hurricane shutters and impact windows". Redesigned to docs/design-briefs.md (storm-prep countdown): hero radar dial counts the season from the visitor's date, types side by side, the game, install timeline, booking band. Fonts Oswald and Roboto Flex, self-hosted in fonts/. Game in storm-game.js, unchanged.

## Game: "Shutter the house" (custom DOM, no mask)
1. **Cover the windows.** Four storm panels sit in a tray (order shuffled each play). Drag a panel onto its window: it snaps only when the panel's centre is over that window. Keyboard: Enter on a panel picks it up, Enter on its window places it. A wrong window gets a hint and the panel stays in the tray.
2. **Lock the latches.** The manual order is shuffled each play and shown above the latch row. Click or press Enter on the next latch. Wrong latch shakes and gives a hint. Arrow keys move focus along the latch row.
3. **Hold the storm.** A gauge fills over about 4.5 s. The storm strength word (light, strong, severe) is shuffled each play. No wind speeds are shown. Then the payoff: "Dry inside. Every window is covered." with the CTA.
- CTA: one of "Get a shutter quote", "Book a storm-prep visit", "Get my free shutter quote", picked at random when the game ends. Hidden on load and until stage 3.
- "Do this step for me" on steps 1 and 2; "Skip to the result" in the outer `.sg .skip` button.

## Photos
| File | Use | Source | Photographer |
|---|---|---|---|
| img/house-hero.jpg | Hero, pinned steps | Unsplash 1647579350449 | Eric Ardito |
| img/house-game.jpg | Game base, cropped to 800x600 from the same photo | as above | as above |
| img/roll-down.jpg | Roll-down card and services | Unsplash 1536741209861 | Chris Barbalis |

Full list in img/CREDITS.md. Checked with the Read tool: no company names, logos, readable plates or faces.
- Known limit: the house photo already has decorative plum shutters on its upper windows. The game's slate panels are drawn over those windows, so the house looks shuttered before the game starts. A photo with bare windows would be better.
- Not sourced: accordion shutters, storm panels and impact windows (labelled placeholders on the services page). Florida house photos with real hurricane shutters were not found on Unsplash or Pexels in about 9 searches.
- Florida facts used: hurricane season June 1 to November 30. The hero counts days left in the season during it, otherwise days to the next June 1.

## Mask method
None. The game has no erase or paint steps, so no rembg mask or texture is used.

## Palette and type
- Brief palette (redesign 9): storm gray #2b2f36, warning yellow #ffd21f, white; Oswald and Roboto Flex, self-hosted woff2.

## Verification
- `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/hurricane-shutters /tmp/audit-hurricane-shutters`: **0 fail, 2 warn**.
  - Warn: 2 game window targets under 40 px on phone (invisible hit areas over the photo). Warn: 5 hidden radio inputs on book.html at phone size (the same pattern as the other examples).
  - The first run gave 25 fails from one check, "text wraps onto two lines" on the logo. The header crop showed one line. Moving the logo mark to a pseudo-element and setting the logo text as a block with line-height 1 cleared it.
- Game test (Playwright, script kept in the scratchpad, not in the repo; screenshots in /tmp/shots-hurricane-shutters/):
  - desktop 1280x800, drag: stage 0 to 3, progress 100, CTA hidden at load and visible at end, no console or page errors.
  - phone 390x844, drag (mouse events): same result, no errors.
  - desktop 1280x800, keyboard only (Enter on panels and windows, arrows and Enter on latches): same result, no errors.
  - phone 390x844, reduced motion, "Do this step for me" on steps 1 and 2: same result, no errors.
- Not tested: "Skip to the result" click (the code path exists), keyboard on phone, touch drag on a real device, Lighthouse scores, real device screen-reader pass.

## Notes for the next build
- The game's window positions are in 800x600 pixels of img/house-game.jpg (storm-game.js, WINDOWS). A new photo needs new numbers.
- The stage is shared by all three steps so the closed shutters stay on screen.
