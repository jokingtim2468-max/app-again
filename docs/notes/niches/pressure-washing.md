---
title: Pressure washing (example site)
niche: pressure-washing
tags: [websites, florida, examples, pressure-washing]
status: rebuilt as split-screen poster (structure PASS, audit 0 fail 0 warn, game and seam tests pass)
---
# Pressure washing: example site

Folder: examples/pressure-washing/ (index, services, work, book, golive). Business in the copy: "Gulfside Pressure Co.", Tampa (fictional). Part of [[Florida niche sites]].

## Design (brief: "Split-screen before/after poster")
- Thin top bar: logo left, phone right, a 3px orange meter under the bar. No links in the bar; pages are reached from the footer and in-page links.
- Hero: full-bleed split. Left is the dirty slab, right is the clean one. The seam is a drag handle (mouse, touch, or arrow keys with Home/End). The dirty side is built at load from the clean photo plus a road film, the grime photo and the rust photo, all masked to the slab. The clean photo is img/hero-driveway.jpg, a crop of card-driveway.jpg (x 77 to 1321) so the 800x600 slab mask lines up.
- Game "Wash the slab": the same engine and step config as before (grime, oil and rust, curb mildew), with Skip, Do-this-step and Play again. The payoff is a before/after slider.
- Price by surface: a real table (driveway, pool deck, roof, house wash) with [price] placeholders. Stacks into rows on phones.
- Service area: four large city lines.
- Closing orange band and footer.
- Services: one row per surface with photo and method/watch-for spec, plus "What we will not do". Work: a route with a rail that fills as each step is read. Book: form with an error line and a confirmation. Make it live: owner checklist with [price] placeholders.

Palette: concrete #8a8d8f, wet black #111, safety orange #ff6a13. Fonts: Anton and Inter Tight, self-hosted in fonts/ (latin woff2).

## Game (unchanged behaviour)
Three steps, from driveway-game.js on service-game.js. Each play picks random grime, rust and curb mildew. Keys: mouse drag, arrow keys, "Do this step for me", "Skip to the result". Payoff: before/after slider with drag and arrow keys.

## Verification (2026-12-06)
- compare-structure: PASS.
- audit-site: 0 fail, 0 warn. One real fail was fixed: the services photo rows overflowed at 900px (grid track minimum plus aspect-ratio).
- Playwright (desktop 1280, phone 390x844, reduced motion): game to the end by mouse, keyboard, Skip and button; hero seam by mouse and arrow keys; phone touch drag on seam and game; no console errors.
- Native image drag was cancelling pointer drags; fixed by blocking dragstart and user-drag on photos.

## Open
- The game's dirty photos are the same stand-ins as before (overhead concrete, not a same-angle dirty driveway). The hero dirt is a film plus those photos, so it is still a stand-in look.
- Mask alignment on hero-driveway.jpg was checked by eye, not by pixel overlay.
- The phone bar fits at 390px but has little spare room; a longer business name would need a shorter logo.
- Prices are placeholders; no reviews, licences or years are claimed.
