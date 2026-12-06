---
title: Lawn care example site
niche: Lawn care
tags: [websites, florida, examples, lawn-care]
status: rebuilt (redesign-6)
---
# Lawn care example site

Example site for a fictional business, rebuilt around its own design brief (`docs/design-briefs.md`, lawn-care row: seasonal almanac). Part of [[Florida niche sites]].

## Business
- Name: Palmetto Ridge Lawn Co. (fictional)
- Area: Lakeland, Winter Haven and Plant City
- Phone: (555) 555-0148. Placeholders in brackets: prices, service days, reply time, storm line, county feeding dates.
- No reviews, licences or years in business are shown.

## Design
- Pages: index, services (plans as rows), work (visit timeline with a sample note), book, golive (checklist, `[price]` only).
- Index order: month dial hero → game band → season table → St. Augustine vs Bahia guide → sign-off.
- Palette: St. Augustine green #3f7d3a, deep green #2c5e29, soil #5b4332, sun #f2c14e, paper #f6f3e8, ink #1f2a1c.
- Type: Bricolage Grotesque 700/800 (display), Source Sans 3 400/600/700 (text), self-hosted latin woff2 in `fonts/`.
- Top bar is solid on every page; phone adds a menu sheet and a bottom bar (Call, Plans, Book).
- Signature moment: the month dial. It starts at January and turns to the current month (shortest turn). Drag it, tap a month, or use arrow keys. Each month lists what is due and what to watch for. Reduced motion sets it at once.

## Game: "Mow the lawn yourself"
Unchanged engine and steps (`service-game.js`, the ServiceGame API). Steps: mow the tall grass, pull the weeds, clear the clippings. Base is the striped lawn photo, mask `lawn-mask.png`. The step list is drawn by the page (`.field-steps`); the engine's own step list is hidden. The CTA appears only at the result.

## Photos
Credits in `examples/lawn-care/img/CREDITS.md`. All are existing real photos. No St. Augustine or Bahia close-up was added, so the guide has no grass photo.

## Tests (redesign-6)
- `node tools/compare-structure.js examples/lawn-care examples`: PASS.
- `tools/audit-site.js`: 0 fail, 1 warn (eight hidden radio inputs under 40 px on the phone book page; their labels are the real tap targets).
- Playwright, `/tmp/claude-0/s/300136095297/scratchpad/test-lawn.js`: 18 pass, 0 fail. Covers dial turn on load, arrow keys, click, drag snap, game by mouse, touch (CDP touch events), keyboard, Skip, the do-step button, Play again, reduced motion, and no sideways scroll on phone. No console or page errors.

## Known gaps
- Feeding and blackout dates are general Central Florida timing; each county differs and the site says so.
- Dial drag on a phone takes over the touch on the dial itself.
- Not tested on real devices or other browsers.
