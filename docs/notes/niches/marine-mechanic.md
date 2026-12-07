---
title: Marine mechanic (outboard and boat engine repair)
niche: marine-mechanic
tags: [websites, florida, examples, marine]
status: rebuilt
---
# Marine mechanic (outboard and boat engine repair)

Example site: `examples/marine-mechanic/`. Brief: [[niche-build-brief]]. Row in [[Florida niche sites]].

## Redesign (redesign-21)
The example was rebuilt from the `marine-mechanic` row of `docs/design-briefs.md`: Big Shoulders Display and Inter (self-hosted in `fonts/`), ink #1a1a1a, salt white, marine yellow #f4c20d. Page order: service tag hero (stamp animation, with a "Stamp the tag again" button) → symptom log table → game → at the dock vs on the bench → book. Nav: solid top bar with a tag-shaped book button. Pages: index, services (service sheet), work ("Our yard" visit log), book, golive (`[price]` placeholders only). Old `home.css`/`home.js` removed; the game moved to `game.js`. The game steps and the engine (`service-game.js`) are unchanged in behaviour.

## Fictional business
Back Bay Outboard Service, Key Largo. Phone (555) 555-0137. Hours and service area are fictional placeholders. Prices on the services and golive pages are `[price]`, never a dollar amount. No reviews, licence numbers or stats are invented: counters are counts of steps on the page.

## Palette and type
Marine green is not used: the playbook's green and steel was kept as the template's navy, copper and frost (see `style.css`, unchanged from the template: navy #0E2433, copper #B8612A, frost #E4F0F3, ice #8FD3E8). Type: Barlow Condensed, Source Sans 3, IBM Plex Mono (unchanged from the template).

## Game: "Start it yourself" (three steps, random each play)
1. **Find the fault (custom DOM).** Tap the parts on a real outboard photo. The failed part is one of spark plug, fuel filter or water pump, picked at random each play. The throttle is a decoy that always passes. Once the fault is found the buttons lock for the 2 s "Found it" message.
2. **Clean the salt (ServiceGame erase).** Drag across the cowl; the salt crust rinses off inside the motor mask. Texture: template `img/mud.webp` through `mudFill`. Goal 0.85, strength 0.5. Stand-in texture, see below.
3. **Start it (custom DOM).** Hold "Hold to crank" for 1.4 s (or press and hold Space or Enter on the keyboard, or use "Start it for me"). On start a tell-tale water stream runs from the outlet and the result panel shows the part that was replaced.

CTA "Book a service" appears only at stage 3. "Skip to the result" is a DOM button outside the engine that works before anything loads. "Play again" re-randomises the fault.

## Photos
- `img/outboard.jpg`, `img/outboard-mask.png`: Pexels 8718838 by Çağın KARGI. The HONDA badge is inpainted with OpenCV (cv2.inpaint, Telea, over a hand-set 72x42 rect), cropped to 800x600. The mask is rembg `isnet-general-use`, blurred 1 px, checked by compositing over green: the motor, tiller and lower unit are covered; patched by eye, no further hand edits.
- `img/gearcase.jpg`: Pexels 8669061 by Stuart Reece, cropped to the gearcase only so the small stamp on the blade is out of frame.
- Photo credits: `examples/marine-mechanic/img/CREDITS.md`.

Limits: only two real photos were usable after searching. Several cards and pinned images reuse these two. The Unsplash candidates were not downloaded. No real salt-crust or corrosion photo was found in the searches, so the salt step uses the template's real dirt texture (it reads as rust and grime, not white salt).

## Playwright game test (redesign, foreground)
Run on desktop 1280, phone 390x844 with touch (CDP touch events), and reduced motion: fault found by tap, salt cleaned by mouse or touch, crank held, result, CTA only at the end, Play again. Keyboard path: Enter on parts, "Do this step for me", Space held to crank. Skip before load. No console or page errors. Screenshots in the scratchpad, not in the repo.

## Older test (template build, port 8837)
Desktop 1280x800, phone 390x844 and reduced motion (1280x800). Each run: hotspots do not overlap, CTA hidden on load, mouse path (taps, drag clean, hold crank), keyboard path (Enter, "Do this step for me", Space hold), CTA only at the end, Play again resets, Skip before load works, no console or page errors.

Result after the last fix: **39 of 39 passed** on all three viewports. The fix: the part buttons now lock once the fault is found (a stray tap had overwritten the "Found it" hint).

## Audit (`tools/audit-site.js`)
`0 fail, 10 warn`. Warnings: phone tap targets under 40 px (nav logo, the hotspot buttons, the skip link, form inputs), and under-13 px text on golive.html. Not fixed; the hotspot buttons on phone are the most important to fix next.

## Not tested
- The hotspot buttons were not looked at in a screenshot; only their boxes were checked for overlap.
- The tell-tale stream is drawn with CSS only, not checked on a real phone.
- Photos: no real shop photos; the business's own should replace all placeholders before going live.
