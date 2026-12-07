---
title: Cuban and Latin cafe example site
niche: cuban-latin-cafe
tags: [websites, florida, examples, food, cafe]
status: partial (redesign-14)
---
# Cuban and Latin cafe example site

Example folder: `examples/cuban-latin-cafe/`. Built from `templates/hvac-site/`. See [[Florida niche sites]].

## Fictional business
- Name: La Ceiba Cafecito (fictional)
- City: Tampa (Ybor City)
- Phone: (555) 555-0121
- Hours and all prices: [placeholder]. No reviews, awards or stats.

## Look
- Palette: red `#C8102E` (buttons, links), warm yellow `#F2B705` / `#F9D65C` (accents, game line), cream `#FFFBF2` (paper), frost `#FCEFCB`, espresso brown `#3B1B12` (navy blocks), ink `#2B1A12`, mute `#6B5346`.
- Type: Barlow Condensed (bold display) and Source Sans 3, IBM Plex Mono for the ticket number. Loaded from Google Fonts CSS.

## Pages
- `index.html` (home: hero, hook, pinned steps, horizontal menu cards, the window game, marquee, final CTA)
- `menu.html` (replaces Services)
- `work.html` (labelled "Our story", a pinned sample morning)
- `book.html` (labelled "Order ahead"; pickup form, no payment)
- `golive.html` (the template's make-it-live page; all `$` amounts replaced with `[price]`)

## Game: "Pour the cafecito" (2 of the playbook's 3 steps)
1. **Pour the cafecito** (custom). Hold the cup (pointer, or Space / Enter from the keyboard) so the liquid rises. Let go while it is on the dashed LINE (band ±0.05). Too full spills and resets. "Do this step for me" pours to the line. Built in `home.js`, drawn on a canvas over `img/cafecito-cup.jpg`.
2. **Take the order** (custom). Drag each pastry from the tray onto the ticket, or select it to add it (keyboard path). The ticket order and the tray order are shuffled each play, and the ticket number is random. "Do this step for me" adds both.
- Result: the "Cafecito poured. Order on the ticket." panel with the **Order ahead** button and a "Pedir ahora" label. The CTA is hidden until the last stage. Skip works from page load and sets the result directly. Play again re-randomises the line and the order.
- **Not built: step 2 of the playbook, "wipe the counter" (erase, `ServiceGame` with espresso drips).** No counter or spill photo passed the review. See photos below.

## Photos (all real, from Unsplash and Pexels; logged in `img/CREDITS.md`)
- `hero-pastelitos.jpg`: pastry plate (Pexels, The_a DoTe). Used for hero, menu, story.
- `cafecito-cup.jpg`: empty espresso cup on a black surface (Unsplash, Inc inductgroup). Cropped to 800x600 for the pour step. No logo.
- `pastelito-pollo.png`: cut-open chicken pastry (Pexels, Change C.C). rembg cut-out, largest component. Label is a placeholder for the guava / chicken pastelito photo.
- `pastelito.png`: one pastry from the sugar-dusted plate (Pexels, The_a DoTe). rembg cut-out, top edge trimmed, which leaves a flat top.
- Rejected, with reason: espresso-cup row and counter photos (third-party logos on cups and machine), Starbucks cup (logo), a counter with sugar packets and a tray (brand text).
- Mask method: rembg (`isnet-general-use`) through its Python API. The `rembg` CLI is broken here (missing `filetype`). The cut-outs were checked on a green background by eye.
- Searches used: about 20 (over the brief's 15). Guava pastelito and espresso counter photos were not found.

## Verification (run in the foreground, both by this build)
- `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/cuban-latin-cafe /tmp/audit-cuban-latin-cafe`: **0 fail, 10 warn**. Warnings: phone tap targets under 40 px (nav logo, hidden radio inputs, Skip) and small text in the template's `golive.html`.
- Game test (`/tmp/claude-0/s/300136095297/scratchpad/game-test.js`, port 8829): **54 of 54 checks passed**. Covers desktop 1280x800, phone 390x844 and reduced motion 1280x800. Each viewport ran mouse (hold, drag, click, Play again), keyboard (Space to pour, Enter to order), Skip, and the "Do this step for me" buttons. No console or page errors in any run.
- Screenshots in `/tmp/shots-cuban-latin-cafe/` (desktop pour mid-step, result, hero; phone and replay states). The hero and pour screenshots were read by eye. Pour fill is a flat trapezoid inside the cup, not a true liquid surface, and the LINE label crosses the handle at some line heights.

## Not tested or partial
- Erase / wipe step: not built (no photo).
- Phone and tablet visual review of every page beyond the auditor and game test, and Lighthouse scores.
- The pastry labels do not match the photos: they are placeholders.
- Horizontal and pinned motion checked only in the screenshots taken by the game run, not across scroll positions.
- Forms do not send anything (demo).
- Counter photos (hero reuse on story and menu pages): the same photos appear on several pages.

## Redesign (redesign-14)
- The example no longer uses the shared skeleton. Layout follows the design brief row: chalkboard hero (CSS chalk texture, wooden frame, arched photo window, 3:05 cafecito clock counting down from the visitor's clock), printed board menu with leader dots, flag-blue counter for the game, crema story with a timeline, hours board and find-us.
- Pages: index, menu (tabs), work ("Our story"), visit (replaces book), golive. Nav is a solid brown bar; Spanish toggle swaps nav and labels only.
- Game: same steps and behaviour as before, now in `game.js`. Motion in `motion.js`. `home.css` and `home.js` removed.
- Verified: auditor 0 fail 0 warn; compare-structure PASS; Playwright 21 of 21 checks; screenshots in the scratchpad folder.
- Gaps: wipe-the-counter step not built; game and clock strings partly English; no ES translation of the game; prices and hours are placeholders.
