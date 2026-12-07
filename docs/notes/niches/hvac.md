---
title: HVAC example site (thermostat-first)
niche: hvac
tags: [websites, florida, examples, hvac]
status: redesigned
---
# HVAC example site (thermostat-first)

Folder: examples/hvac/. Fictional business: **Sawgrass Air & Heat**, Ocala, FL, phone (555) 555-0142. Example site, not a lead. Photos: Unsplash (stock, labelled as stock on the site). Part of [[Florida niche sites]]. Brief row: docs/design-briefs.md, row `hvac`.

## Design (redesign-23)
- Archetype: thermostat-first. The hero is a dial, not a photo. Page order (home): dark hero with the dial, symptom finder, Fix the AC game, plans as rows, book band, footer.
- Nav: solid white top bar with a hairline and a heat-orange reading-progress line on its bottom edge. Desktop shows links, phone and a Book button. Under 1000px it shows Call and Menu; under 560px the logo is shortened to "Sawgrass". No bottom bar anywhere, so nothing covers the game's result card.
- Pages: index, services (five rows, not cards), work ("How a visit goes": the photo follows the step in view), book (form, plus a safety panel), golive (steps, and [price] placeholders only).
- Type: Sora 600/700 (display) and Inter 400/600 (text), self-hosted in fonts/ from @fontsource (OFL, licence files copied).
- Palette: night #0e1c28 (hero), paper #f3f7fb, ink #0f1f2c, cool blue #1e88e5 for the dial arc and focus rings, button fill #1565c0 (white text 5.75:1), heat orange #ff7043 with ink text (6.1:1), sky-soft #e2f0fc, deep #0d3b66 (book band).
- Voice: friendly and plain. No invented reviews, licences, years, awards or prices. Plans say "priced in writing before work starts".
- Signature moment: the dial reads 94 in heat orange and falls to the setpoint in cool sky as you scroll through the hero.

## The dial
- Reading: `output#reading`, labelled "Indoor, illustrative" and "not a measurement from a home" in the note. Starts at BIZ.startTemp (94). Eases linearly to the setpoint over the hero's own scroll distance (ScrollTrigger `top top` to `bottom top`). No pin, so the top bar and the page flow are untouched (a pinned hero was flagged by the auditor as fixed at the top).
- Setpoint: `svg[role=slider]`, default 72 (BIZ.setpoint), range 60 to 85. Mouse and touch drag (pointer events, `touch-action:none`), arrows one degree, Page Up and Down five, Home and End to the limits. Changing it re-paints the reading at the current scroll position.
- Reduced motion: no entrance tween, the reading still follows scroll (a readout, not an animation).

## Symptom finder
Five symptoms: not cooling, short cycling, ice on the line, water at the air handler, a new noise. Each opens: why it happens (plain words), "Check these first" (three checkbox-style lines, no numbers), "Switch it off at the thermostat first if" (a warning box), "Call us if", and a Book button. Buttons carry `aria-pressed`; the panel is `aria-live=polite`. Content is data in home.js.

## Game: "Fix the AC" (game.js)
Step config and behaviour moved from templates/hvac-site/home.js into game.js. Same three real steps as a no-cool call.
1. Find the part (custom): four labelled parts on the condenser photo. Test them. The failed part is random each play (capacitor, fan motor or contactor). The coil is never the fault, it is the next step.
2. Clean the coil (ServiceGame, erase, strength .5, radius 34, goal .85, rinse on): grime from grime-1.webp and mud.webp, laid over the coil mask (coil-mask.png). Loads its photos only when this step opens.
3. Set the thermostat (native range input, 64 to 84): the living room photo warms as the setpoint is lowered. Target is random between 68 and 72 each play.
- Result card: "Running, and N degrees inside" with Book a visit and Play again. The CTA is hidden until the end.
- Skip to the result: a button under the panel, hidden at the end, works before any photo has loaded.
- Play again destroys the old engine instance first (`destroy()`).
- Engine change: service-game.js here has a guard at the top of `brush()` (`if (cur >= stages.length) return`). The race it stops is a pointer event after the last stage throwing on `stages[cur]`. The template copy has not been changed.

## Photos (img/CREDITS.md)
- Used: unit.jpg (condenser, from a crop with the sticker covered), room.jpg, gauges.jpg, repair.jpg, electrical.jpg, coil-clean.jpg, heatpump.jpg, plus coil-mask.png and the two dirt textures for the game.
- Removed from the copy: ac-unit.jpg (the sticker is visible) and arrive.jpg (a tech beside a vehicle in the frame, not needed) and install.jpg (unused).
- Every page labels stock photos as stock, not a past job.
- Photographer names are not recorded in the source copy. Gap, see below.

## Tests
- Compare: `node tools/compare-structure.js examples/hvac examples` printed **PASS: structure is its own**.
- Audit: `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/hvac /tmp/claude-0/s/300136095297/scratchpad/audit-hvac` ended with **0 fail, 0 warn**. Header sheet read by eye: solid bar, one row of links at 1280 and 1440, progress line sits on the bar edge, no bleed.
- Playwright (foreground, one command, server started and killed inside the script), results in the scratchpad test file hvac-test.js: all checks PASS, console and page errors: none.
  - Desktop 1280x800: dial keyboard (arrows, Page Up and Down, Home, End), drag, reading falls on scroll (94 to 76 at 420px, to the setpoint at hero end), symptom finder opens, game by mouse to the end (sweep, thermostat), CTA shows only at the end, Play again, Skip.
  - Keyboard only: Enter on the parts, Do this step for me for the coil, arrow keys on the thermostat to the target.
  - Phone 390x844 with touch (CDP touch events): coil sweep by touch, thermostat, skip; result card on screen at top 98 to 344px; no fixed element in the lower half of the screen.
  - Reduced motion 1280x800: dial keyboard works, skip shows the result.
  - Other pages: book refuses an empty form, accepts a valid one (ZIP five digits, phone 10 digits), golive shows [price] placeholders, the work page photo follows the step.
- Screenshots: /tmp/claude-0/s/300136095297/scratchpad/shots-hvac/ (home-1280.png taken 4.2 s after load, symptoms-1280.png, game-done-1280.png, game-thermo-390.png, game-result-390.png, home-390.png, book-1280.png, fix-start-1280.png). Read by eye: hero dial, symptom panel, result card on phone, and book layout.
- Contrast: every button and text pair listed above is at least 4.5:1 (computed from the palette, not sampled from the DOM).

## Gaps and not tested
- The disabled "Start setup" button on golive is at 50% opacity, so it is below 4.5:1 by design (disabled controls are exempt). It is the only one.
- Unsplash photographer names are missing from img/CREDITS.md. Add them before anything goes live.
- Lighthouse was not run. The home page loads GSAP, ScrollTrigger and Lenis (about 130 KB minified) plus the game photos only when the step opens. Images total about 1.6 MB; the largest could be recompressed.
- The symptom content is general guidance for a demo, written for a non-expert homeowner. Have a licensed tech check the wording before live use.
- Only Chromium was used. No Safari or Firefox run.
- The page is fully static; forms do not send, and the plans carry no prices on purpose.
