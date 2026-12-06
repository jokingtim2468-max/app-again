---
title: Lawn care example site
niche: Lawn care
tags: [websites, florida, examples, lawn-care]
status: partial
---
# Lawn care example site

Example site for a fictional business, built from the interactive-website skill and the outdoor-pool playbook ("Lawn care" section). Brief: [[niche-build-brief]] (docs/niche-build-brief.md). Part of [[Florida niche sites]].

## Business
- Name: Palmetto Ridge Lawn Co. (fictional, not a real company)
- Area: Lakeland, Winter Haven and Plant City
- Phone: (555) 555-0148
- Placeholders in brackets: prices, service days and area list, reply time, licence and insurance numbers, storm line.
- Counters (real business facts, placeholders marked): 6 service days a week, 3 cities in the area, 24 hours to reply.

## Look
- Palette: deep grass green #173A24, green #25533A, accent green #6E9A2E, lime #9CC45A, cream #F4F1E4, ink #1E2A1F, muted #5B6B5C, line #E2DCC8, hot #D9622B, paper #FFFFFF.
- Type: Fraunces (headings, serif), Source Sans 3 (body), IBM Plex Mono (readings).

## Game: "Mow the lawn yourself"
Built on `ServiceGame` (service-game.js from the HVAC template, unchanged). Each stage is an erase layer over a neat striped lawn; the layer is redrawn from a real photo each play.
1. **Mow the tall grass** (erase, radius 38, goal 0.9): overgrown grass photo over the whole lawn. Visible at the start.
2. **Pull the weeds** (erase, radius 28, goal 0.85): 12 to 17 random clumps of the dandelion photo, placed on the lawn each play. Clumps are brightened so the white heads read against the photo's dark background.
3. **Edge and clear the clippings** (erase, radius 40, goal 0.9, rinse: true as in the playbook): cut-grass photo over the lawn.
Payoff: the striped lawn shows. The CTA "Book my lawn plan" appears only at the end.

Deviations from the playbook: the step names follow the brief (mow, weeds, edge). The playbook's clippings step is "blow the clippings off" with a rinse effect; it is kept as written, though the water drops look odd on grass.

## Photos and masks
Full list with sources: `examples/lawn-care/img/CREDITS.md`. Summary:
- Game base: "Green grass field with mowing stripes" (Unsplash, photo-1795092014335). This is an aerial shot of a striped lawn, not a Florida lawn. **No Florida neat-lawn photo was found** after about 12 searches on Unsplash and Pexels, so the base is the closest real neat lawn and the row is marked partial.
- Mask: `lawn-mask.png`, a rectangle inset 10 px into the frame. Flat and full-frame, so no rembg or hand trace was needed.
- Weeds layer: dandelion photo (Unsplash, photo-1653127181697), real. Clumps are stand-in texture cut from that photo, not a photo of a weedy Florida lawn.
- Clippings layer: real Pexels photo (11400234), cropped to the lower left away from the trimmer and legs.
- Tall grass layer: real Unsplash photo (photo-1633618950930), sunset-lit seed heads in long grass. Its light does not match the base.
- Pages: Florida house with palms (hero, Unsplash photo-1708114118406); lawn and house photos for the services and steps.

## Engine notes
- Template bug, not fixed in the template: `templates/hvac-site/home.css` has `.sg-ui .sg-skip{display:none}`, which hides the game's "Skip to the result" button on every site built from it. In this example it is changed to `.sg-skip[hidden]{display:none}`. Other examples built from the template may have the same bug.
- `data-stage` on `.sg-stage` stops at the last stage index (2). The end of the game is shown by the hint text, the hidden Skip button and the CTA becoming visible, not by a value of 3.
- The visible step list (`.fx-steps`) follows the stage in home.js (the engine's own `.sg-steps` list is hidden in the template CSS).

## Audit (tools/audit-site.js, run twice)
```
Audit of /home/user/app-again/examples/lawn-care
0 fail, 5 warn

WARN  1 tap targets under 40px: Palmetto Ridge Lawn Co.
      on: golive.html@phone, index.html@phone, services.html@phone, work.html@phone
WARN  5 tap targets under 40px: Palmetto Ridge Lawn Co. | INPUT | INPUT | INPUT | INPUT
      on: book.html@phone
```
The warnings are the logo link and the hidden radio inputs on phone, the same kind as the other examples. Output folder: /tmp/audit-lawn-care.

## Game test (Playwright, served on port 8811 inside the test script, script in the builder's scratch folder)
- Desktop 1280x800, drag: stage 0 to 1 to 2 to finish; CTA hidden until the end. PASS.
- Phone 390x844, drag: same. PASS.
- Reduced motion 1280x800, drag: same. PASS.
- Keyboard only (arrow keys on the focused stage), desktop: all three stages and the result. PASS.
- Skip button, desktop: jumps to the result, CTA shown. PASS.
- "Do this step for me" button, phone, reduced motion: three presses reach the result. PASS.
- Console and page errors: none in any run. The engine logs one Canvas2D "willReadFrequently" warning (not an error), same as the other examples.
Result: 30 pass, 0 fail. Screenshots: /tmp/shots-lawn-care/.

## Not tested
- Real device touch (the phone run used mouse events with mobile emulation).
- Other browsers.
- Form submission beyond the demo message (nothing is sent by design).
- Florida lawn photos for the base and clumps (see Photos).
