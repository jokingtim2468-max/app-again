---
title: Auto detailing (example site)
niche: auto-detailing
tags: [websites, florida, examples, auto-detailing]
status: redesigned (dark showroom, brief row auto-detailing); audit 0 fail, 0 warn; structure compare PASS; play-through all pass
---
# Auto detailing: example site

Folder: examples/auto-detailing/ (index, services, work, book, golive). Part of [[Florida niche sites]].
Fictional business: "Sawgrass Shine Auto Detail", Tampa, St. Petersburg and Clearwater, phone (813) 555-0147. All prices, times and hours are [price] / [time] / [hours] placeholders.
Design source: docs/design-briefs.md, row "auto-detailing" (dark full-bleed car under a spotlight, game right away, spec table, add-on chips, book).

## Design
- Hero: the black sedan (img/wash-rear.jpg) on the right half of the screen, dim. A spotlight shows the car at full brightness. It follows the mouse, a finger (pointer events, touch-action pan-y) or the arrow keys when the hero has focus. On arrival it sweeps onto the car (motion only; reduced motion starts lit).
- Game (#wash-game) directly under the hero: the four real steps from service-game.js (pre-rinse, snow foam, rinse off, polish) with the step list in a side column on desktop. Lazy start when near the screen. "Want yours to shine like this? Book a detail" shows only at the finish.
- Packages: a spec table (three visits by item, Yes/No, [time] and [price] rows). Add-ons: square chips that link to book.html?add=... and tick that add-on.
- Services: ruled rows (no cards), Florida weather notes as a list.
- Work: the front-view car (img/car.jpg) with three pinned spots, a list of what is checked, and a paper job card.
- Book: grouped form (car, package radio, add-on checkboxes, visit). Validation in site.js; demo never sends.
- Golive: placeholders only ([price]).
- Type: Archivo Black (display, uppercase) and Archivo (text), self-hosted from @fontsource in fonts/ (latin woff2).
- Palette: ink #0b0b0c, panel #141417, line #2b2b33, text #f2f2ee, mute #a6a6b0, candy red #d7263d (the only action colour, glowing), paper #ece9e1 for the job card and the plan card.
- Top bar: solid black, one row: wordmark, links (desktop), phone (desktop), Book button, Menu (phone). Red progress line along its bottom edge.

## Files
- style.css, site.js (BIZ, shell, nav, booking form), motion.js (Lenis, GSAP reveals, spotlight, game mount), service-game.js (engine, unchanged), vendor/ (GSAP, ScrollTrigger, Lenis).
- Removed: home.css, home.js (old shared skeleton).

## Photos
- wash-rear.jpg: Pixabay, "Black sedan in automatic car wash" (https://pixabay.com/photos/car-wash-clean-wash-automobile-2179231/), Pixabay licence. Blank plate. Hero and spotlight.
- car.jpg: Roberto Nickson, Unsplash zu95jkyrGtw. BMW roundel and M3 badge inpainted out earlier. The kidney grille is still visible, so this is not logo-free; swap it for the owner's photo. Game base and the work page.
- car-mask.png, foam-detail.webp, mud.webp: skill starter assets (see img/CREDITS.md).

## Test status (see the Florida niche sites note for the full log)
- tools/compare-structure.js examples/auto-detailing examples: PASS.
- tools/audit-site.js: 0 fail, 0 warn.
- Play-through (Playwright, scratchpad script, not in the repo): desktop 1280 mouse, keyboard and Skip; phone 390 touch (CDP) and Skip; reduced motion mouse. All reach stage 3 with the CTA shown. Spotlight follows the mouse. Book prefill from ?add= and the validation message pass. No sideways scroll. No console errors.

## Gaps
- No before/after slider (the game's finished car is the payoff). The work page uses one photo and annotations only.
- Only two real car photos. The car.jpg kidney grille remains. No Florida touch photos (lovebugs, salt, UV fade).
- Spanish toggle from the playbook not built.
- Hours, prices, times and addresses are placeholders; no reviews, licences, years or awards are claimed.
- Cross-browser testing, Lighthouse and deploy not done.
