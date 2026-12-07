---
title: Screen enclosure and pool cage repair, rescreening (example site)
niche: pool-cage-rescreening
tags: [websites, florida, examples, pool-cage, screen-enclosure]
status: rebuilt as blueprint sheet (audit 0 fail; game passed on desktop, phone touch, reduced motion, keyboard and button paths)
---
# Screen enclosure and pool cage repair, rescreening: example site

Folder: examples/pool-cage-rescreening/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].
Business in the copy: "Heronwood Screen & Cage Co.", Tampa (fictional, placeholder details). Playbook: references/niches/home-exterior.md, "Screen enclosure and pool cage repair, rescreening".

## Game: "Re-screen the cage"
Three steps, the ones a crew does on a torn-screen call. Built on the ServiceGame engine (copied from templates/hvac-site) for the two mesh steps, and a small custom canvas for the spline.

1. Rip out the old screen: erase over a torn-screen layer. Two or three of the five bays are torn each play, and each tear is a random window of a real torn-screen photo (random size, offset, flip). Goal 90%.
2. Stretch the new screen: paint over a fine mesh layer (real mesh photo, alpha from mesh brightness, random window per bay). Goal 60%.
3. Spline the frame: custom canvas. The groove is the top and bottom edge of each bay (about 1,450 px). Drag, or arrow keys walk the groove 24 px a press. The start point and groove order are random each play. Goal 90% (the playbook says the full frame; 90% is the pass mark used by the other games).

Payoff: a before/after slider (old screen on the left, new on the right) and the booking CTA. The CTA is hidden until the last stage. "Do this step for me" and "Skip to the result" are present. Arrow keys work on the mesh steps and the spline.

## Photos (all Unsplash, free licence per search snippets; see examples/pool-cage-rescreening/img/CREDITS.md)
- Game base and mask: photo-1653322462057-b791bd8badeb (screened pool enclosure in rain, palms). Mask traced by hand, five rectangles inset from the frame, checked with a green overlay (rembg is not used: the mesh is see-through).
- Torn screen: photo-1761052056661-05a554df6ff4 (window screen with a hole). Its alpha texture is derived from mesh darkness with a 38% grey wash.
- New mesh: photo-1784329118061-5d326aeca02d (fine mesh in a white frame). Frame edge cropped out; alpha from brightness with a 50% floor.
- Cards and hero: photo-1656443876192-22c578744a04 (screened enclosure at sunset) and photo-1618868460433-bd99af641e47 (screened pool with spa, evening).

## Palette and type
- Aluminium navy #1B2832, navy2 #2B3D49, sky #1F8FD1, sky-hi #5CC0F0, ice #A9D8EE, frost #E4F0F3, ink #14202A, mute #55636E, line #D7DEE2.
- Barlow Condensed, Source Sans 3 and IBM Plex Mono from Google Fonts (carried over from the template).

## Verification
- Auditor (`NODE_PATH=$(npm root -g) node tools/audit-site.js examples/pool-cage-rescreening /tmp/audit-pool-cage-rescreening`): 0 fail, 1 warn (five hidden radio inputs on book.html at phone size, likely false positives).
- Game test (Playwright, mouse drags through all three stages, 1280x800, 390x844 and reduced motion): every run reached stage 3 with progress 100, the CTA shown only at stage 3, 0 console errors.
- Keyboard and button path (Playwright): "Do this step for me" for both mesh steps, arrow keys for the spline; reached stage 3, CTA shown, 0 console errors at 1280x800 and at 390x844 with reduced motion.
- Screenshots were read by eye: the old torn bays read as dark grey screen, the new mesh as a fine grid, the slider works.

## Not done / open
- The torn-screen photo is a close-up of window screen, not a pool cage. Its mesh is coarser than a cage would be, and the tear is larger in scale. A mid-distance photo of a torn pool-cage panel was not found.
- The new mesh reads a bit grey over the panels. A brighter, closer photo of fresh fiberglass screen would be better.
- Photographer names are not recorded. Licence is based on Unsplash search snippets ("free to use under the Unsplash licence"), not checked on each photo page.
- The hero has no old/new slider; the slider is only in the game payoff.
- The work page story uses sample times and readings, labelled as sample values.
- The spline groove covers the top and bottom edge of each bay, not the vertical posts.
- Phone-size tap-target warnings from the auditor were reduced (logo and skip button). The hidden radio inputs on book.html are still flagged; they are probably false positives.
- Business details, prices, licence and insurance, warranty terms and after-hours number are [placeholders]. No reviews, stats or awards were invented.
- Real Unsplash licence pages were not opened; the snippet licence text was used.


## Rebuild (blueprint sheet, redesign-24)
- Design: navy drafting hero with the photo under a navy film, a grid, and a white cage elevation that draws itself (stroke-dashoffset). Desktop nav is a left rail; phone gets a solid top bar with a menu sheet. Screen-type section cut (SVG, drawn on scroll) with a text key on phone, a spec table for the three screens, the game ("Re-screen a bay yourself"), a measurements FAQ and a job-ticket booking form on book.html.
- Sections on home: hero, screen types, game, FAQ, closing band. No band/hook/pin/h-wrap/numbers/frost/marquee classes.
- Fonts: IBM Plex Sans 400/600 and IBM Plex Mono 400/500, self-hosted in fonts/ (latin woff2 from @fontsource).
- Game code moved into game.js (same stage config and behaviour, ids renamed to rig). service-game.js and vendor/ unchanged.
- Fixes found while testing: the game area now has user-select none (a text-selection drag cancelled the paint stage with pointercancel); the page skip button jumps to the result from any stage.
- Test: Playwright on desktop 1280, phone 390 touch (CDP), reduced motion, keyboard arrows and buttons. All game paths reached stage 3 with the result card; result card not covered by the top bar. Screenshots in scratchpad shots-cage.
- Gaps: no photos of real screen types (the section cut is a drawing, the stock photos are labelled as stock); no desktop top bar, so the auditor warns on desktop and tablet widths (the rail is the nav); price stays [price] on golive; no lead row exists for this example, so no price was written to leads.csv.
