---
title: Auto detailing (example site)
niche: auto-detailing
tags: [websites, florida, examples, auto-detailing]
status: partial (audit 0 fail, 5 warn; game passed on desktop, phone, reduced motion, keyboard-only, Do-this-step and Skip; before/after slider and Florida photo steps not built)
---
# Auto detailing: example site

Folder: examples/auto-detailing/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].
Fictional business: "Sawgrass Shine Auto Detail", Tampa, St. Petersburg and Clearwater, phone (813) 555-0147. Prices, hours and counters are [placeholder] brackets.
Playbook: references/niches/vehicle-marine.md, "Auto detailing". Built from templates/hvac-site/ (structure only; all copy, colours and fonts replaced).

## Look
- Graphite #1C1F24, graphite2 #2B3038, off-white #F3F1EC, paper #FFFFFF, ink #15181C, mute #5A6068, line #DAD6CC.
- One warm accent: amber #F0A202 (hover #FFBE3D, shadow #8A5B00).
- Type: Saira Condensed (headlines), Public Sans (body), JetBrains Mono (numbers). Loaded from Google Fonts CSS.

## Game: "Wash the car yourself" (ServiceGame, four stages)
Engine and stage functions from the skill starter (service-game.js, identical to templates/hvac-site/service-game.js), via `detailerStages([foam], mud, null)`:
1. **Pre-rinse** (erase, radius 38, goal 90%): mudFill with mud.webp, splatter heavier low on the car, randomised each play.
2. **Snow foam** (paint, goal 60%, carries to layer 2): foamPainter with foam-detail.webp, fitted to the car's shape and lit with the photo's own light.
3. **Rinse off** (erase, goal 90%, rinse streaks and drops): removes the foam.
4. **Polish** (erase, goal 90%): haze plus procedural swirl strokes clipped to the car. The swirls are drawn, not photographed.

home.js mirrors ServiceGame's data-stage and data-progress onto `#fix`, and drives the four-step list. The CTA "Want yours to shine like this? Book a detail" is hidden until the finish animation ends (or the reduced-motion finish). Counters are bracketed placeholders, not animated; the counter script animates any `data-count` once real numbers exist.

## Photos
- car.jpg: Roberto Nickson, Unsplash zu95jkyrGtw (skill starter base). The starter photo shows a BMW roundel and an M3 badge, which the brief does not allow as a focus. Both were inpainted out (OpenCV TELEA, wide mask); car-mask.png is the starter mask, unchanged. Orange car, not the dark or metallic car the playbook asks for.
- wash-rear.jpg: Pixabay, "Black sedan in automatic car wash", https://pixabay.com/photos/car-wash-clean-wash-automobile-2179231/ (Pixabay licence). Rear view, blank plate. Hero and pinned steps.
- foam-detail.webp, mud.webp: skill starter textures (not photos of this game's exact mess).
- Credits: examples/auto-detailing/img/CREDITS.md.

## Photo search log
About 12 search or scrape calls. Rejected: Unsplash black BMW 3 Series (BMW roundel and readable Georgian plate), Unsplash grey Toyota Camry (plate and readable signage: Whole Foods, Dumpster Services), Unsplash Perodua foam wash (manufacturer logo on grille), Pixabay black car wash (usable but rear view, not 3/4 front). No clean dark 3/4 front photo with no logos was found within budget.

## Gaps
- No before/after slider (playbook payoff). The game's finished car is the payoff.
- No protectant or sheen step (playbook design had none for this niche; not built).
- No Florida touch photos: no lovebug, salt or UV-fade photo was sourced, so none are in the game. Copy mentions salt, sun and summer rain only as text.
- Photo of a dark or metallic car from 3/4 front, no logos: not found. Swap in the owner's own photos.
- Only two real car photos are on the pinned steps (crops of the same two). Services are text-only cards.
- Footer says "Photos: Unsplash and Pixabay."

## Auditor and game test
- Audit (tools/audit-site.js examples/auto-detailing /tmp/audit-auto-detailing): 0 fail, 5 warn. Warns: the nav logo link under 40 px tap height on phone (golive, index, services, work), and 4 radio inputs under 40 px on book.html at phone width (labels are the tap targets, same as the other examples).
- Play-through (Playwright script in /tmp/ad-test/play.js, not in the repo), port 8822, all stages reach data-stage 3 with progress 100 and the CTA visible only then, no non-font console errors:
  - Desktop 1280x800, drag: 0 -> 1 -> 2 -> 3 -> done, CTA shown at the end.
  - Phone 390x844, drag: same sequence, CTA shown at the end.
  - Reduced motion (phone size), drag: same sequence, CTA shown at the end.
  - Desktop, keyboard only (arrow keys, no mouse): same sequence, CTA shown at the end.
  - Desktop, "Do this step for me" x4: all four stages complete, CTA shown. data-progress reads 0 on this path (engine behaviour; step list still shows all done).
  - Phone, "Skip to the result": reaches the end, CTA shown.
- Screenshots: /tmp/shots-auto-detailing/.

## Not tested
- Cross-browser testing, Lighthouse, deploy.
- Real photos from the business. None exist yet.
