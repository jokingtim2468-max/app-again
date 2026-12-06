---
title: Soft washing (example site)
niche: soft-washing
tags: [websites, florida, examples, soft-washing]
status: partial (audit 0 fail, 5 warn; game test passed on desktop, phone and reduced motion; foam is a stand-in)
---
# Soft washing: example site

Folder: examples/soft-washing/ (index, services, work, book, golive pages). Part of [[Florida niche sites]].

## Fictional business
"Mangrove Bay Soft Wash", Fort Myers, phone (555) 555-0111 (placeholder). Copy covers stucco walls, lanai screens and fences. Licence number is shown as "Licence [number] on request"; no reviews, awards or stats are invented. Footer note (site.js `demoNote`): "Example site for a fictional business. Photos: Unsplash and Pexels."

## Palette and type (from style.css)
- navy #123C3A, navy2 #1C524E, copper #2B8C78, copper-hi #56C2A6, frost #E7F3EF, ice #A8E6D6, paper #FFFBF4, ink #17302D, mute #56706B, line #D8E5E0, hot (accent) #E2552B.
- Fonts: Nunito 700/800 (display), Source Sans 3 400/600 (body), IBM Plex Mono 500 (mono). Loaded by a Google Fonts CSS import in style.css, the only external request.

## Game: "Wash the stucco"
Built on the ServiceGame engine (copied from templates/hvac-site). Three steps, the ones a crew follows on a house wash:

1. Erase the mildew: erase brush over a random window of the mildew photo, cut into random blotches (count, size and place change each play), lit by the wall's own light. Goal 90%. Erase strength .3 (was .45; see below).
2. Cleaner foam: paint brush over the foam texture, clipped to the wall mask. Goal 60%. Carried into stage 3.
3. Rinse it off: erase brush with rinse streaks and drops over the foam. Goal 90%. Strength .55.

"Do this step for me" is the engine button, hidden when the game ends. "Skip to the result" is the page's own button (guarded so a click before the game loads is a no-op). The CTA ("Book my house wash" plus "Play again") appears only at the end. Keyboard: the stage takes focus, arrow keys move the brush.

## Photos (img/CREDITS.md has the full list)
- stucco-hero.jpg: orange stucco house wall (Unsplash).
- wall.jpg and wall-mask.png: flat yellow stucco wall with a plaster cornice (Pexels 35824952). Cornice excluded from the mask.
- mildew.jpg: green and black growth, cropped from a moss-stained concrete photo (Unsplash). Stand-in: no free photo of mildew on stucco was found.
- foam-detail.webp: pores cropped from the plain hood foam of a foamed car (copied from the interactive-website skill starter). Stand-in for cleaning foam on a wall. The foam surface is built on the wall's own shape each play.

## Mask method
Polygon mask for the wall (800x600), traced by hand around the flat wall and excluding the cornice. Checked by eye with a green tint. rembg was not used for this one. Saved as RGBA PNG with the subject opaque in alpha, as ServiceGame requires.

## Build change this round
- home.js: mildew erase strength .45 to .3. The first test finished stage 1 in one full sweep, so it was lowered as the brief says. It still finishes in one full sweep (see results), so further lowering is a candidate if a real visitor stroke proves faster than the test sweep.
- home.js: the page's Skip button threw "Cannot read properties of null" when clicked before the game loaded (it is visible on load). The handler now does nothing in that case.

## Auditor
`NODE_PATH=$(npm root -g) node tools/audit-site.js examples/soft-washing /tmp/audit-soft-washing`
```
0 fail, 5 warn
WARN  1 tap targets under 40px: Mangrove Bay Soft Wash   (services.html@phone, work.html@phone)
WARN  2 tap targets under 40px: Mangrove Bay Soft Wash | Skip to the result   (index.html@phone)
WARN  5 tap targets under 40px: ... | INPUT | INPUT | INPUT | INPUT   (golive.html@phone)
WARN  6 tap targets under 40px: ... | INPUT | INPUT | INPUT | INPUT   (book.html@phone)
```
The logo warning was an auditor bug and is fixed. The remaining warnings are the nav logo, the page skip link and hidden radio inputs on phone. Not fixed in this round.

## Game test (Playwright, scratchpad script soft-washing-test.js, served with python3 http.server on port 8824)
Each configuration ran 25 checks. Result: 25 pass, 0 fail for desktop 1280x800, phone 390x844 and reduced motion (1280x800). Checks per run:
- CTA hidden on load and during the game; appears only at the end; engine Do-this-step hidden at the end.
- Mouse drag through all three stages; data-stage reaches 3; no console errors.
- Keyboard: Tab reaches the stage; arrow keys finish all three stages (about 2000 key presses); CTA shows.
- "Do this step" button: focus and Enter three times; steps 1,2,3 done; data-stage 3; CTA shows.
- Skip to the result: data-stage 3; CTA shows; skip hidden at the end.
- Play again: data-stage 0; CTA hidden; engine button and skip visible again; label reset; a drag after it changes the wall.
- Before-load Skip click: no error after the guard fix (before the fix it threw).

Notes from the run:
- Each stage finished in one full zigzag sweep (rows 22px apart) with the mildew at strength .3. The sweep is denser than a casual stroke, so visitors will probably need more than one pass; this was not measured.
- Console warning (not an error): Canvas2D "willReadFrequently" on the mask/base canvas. It does not stop the game. Not fixed.
- The engine sets data-stage to 3 only after its 1.8 s finish animation, not when the last stage completes. Harmless, but tests must wait.
- Screenshots: /tmp/shots-soft-washing/ (desktop-, phone-, reduce- prefixed). The mildew reads as spotted growth in the screenshots; the blotches are rounded and fairly uniform, so it still looks a little stylised. The foam reads as a foam sheet with pores. End state is clean wall with the cornice.

## Not tested
- Real touch input (tests used mouse and keyboard, not touch events) and real phones.
- Firefox and Safari.
- Visual review of the services, work, book and golive pages beyond the auditor.
- Whether the Google Fonts import loads (the preview may block it, as with the CDN links).
- Foam is a car-foam stand-in, not foam on a wall (status partial for this reason).
- Business details (phone, area, licence) are placeholders.
