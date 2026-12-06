---
title: Boat lift installation and repair
niche: boat-lift
tags: [websites, florida, examples, marine]
status: partial
---
# Boat lift installation and repair

Example site: `examples/boat-lift/`. Brief: [[niche-build-brief]]. Row in [[Florida niche sites]].

## Fictional business
Manatee Pass Lift & Dock, Cape Coral. Phone (555) 555-0129. Licence, insurance, hours, reviews, counts and prices are `[placeholder]` brackets. The golive page shows `[price]`, never a dollar amount.

## Look
- Palette: deep marine `#0B2C3D` (navy), `#144257` (navy2), seafoam `#7FD1C1`, sea `#1F6F78`, brass `#C98A2B` (buttons, accent), brass-hi `#E3A94A`, sand `#F4EEE3`, ink `#13212B`, mute `#55656F`, line `#D5DEE0`, wrong-mark `#C24A2A`, ice `#9ADCE8`.
- Fonts (Google Fonts CSS only): Saira Condensed (headings), Lato (body), Roboto Mono (readings).

## The game: "Check the lift" (custom DOM, no canvas)
Three steps, each randomised per play. Built in `home.js`, markup in `index.html`, styles in `home.css`.
1. **Find the worn part.** Four numbered hotspots sit on a real photo of a boat on a dock lift (two motor covers, guide post and cable, bunk). One of three part types is worn each play (motor cover, guide post and cable, bunk). Tapping a sound part shows a short note; tapping the worn one marks it and advances after 2.2 s.
2. **Set the bunks for the tide.** A random tide line (42 to 58 percent of the stage height) with a water tint. A slider raises a bunk-height marker; the step clears when the marker sits 6 percent above the tide line. "Set it for me" jumps to a clear position.
3. **Run the lift.** Hold the button (mouse, touch, or Space/Enter) and a load gauge fills; it drops back on release. Full gauge advances the game. "Run it for me" finishes the step.
- Keyboard: Tab to hotspots, Enter; arrow keys on the slider; Space or Enter to hold.
- Skip to the result works at any time, before or after the game loads. Play again resets with a new worn part and tide line.
- The result CTA ("Book a lift check") is hidden on load (`[hidden]{display:none!important}`) and shows only at stage 3.

## Photos
- `img/hero-lift.jpg`, `img/game-lift.jpg`, `img/hull-detail.jpg`: Pexels photo 13048952 (boat on a dock lift, marsh behind, no readable names). `game-lift.jpg` is a 4:3 800x600 crop, with hotspots placed by hand after checking an overlay.
- `img/lake-lift.jpg`, `img/lake-dock.jpg`: Unsplash photo by Quinn Simonson (old lift frame in a lake). Crops only.
- Credits in `img/CREDITS.md`. Both photos were opened with the Read tool before use.
- No mask: the game is point-and-slide, not wipe, so rembg was not used.
- Gaps: only two real photos found after about 10 searches on Unsplash, Pexels and general web search. No photo of a dock lift with the tide or water line, no cable close-up, no real lift motor. Most section photos are crops of the same two. Replace with the owner's photos, ideally a before and after of a lift check.

## Known deviation from the brief
- The tide step does not move the boat. The photo is flat, and sliding the boat would reveal a hole behind it. A bunk-height marker moves instead, and the hint text says so.
- The cable hotspot is the white guide post; no separate cable is clearly visible in this photo.
- The footer note reads "Photos: Pexels and Unsplash." (the brief said Unsplash only, and two sources are used).

## Test results
- Auditor (`NODE_PATH=$(npm root -g) node tools/audit-site.js examples/boat-lift /tmp/audit-boat-lift`, rerun on the final files): **0 fail, 5 warn**: logo link under 40 px on phone (index, services, work); hidden radio inputs under 40 px on phone (golive, book). The skip button was enlarged to 44 px and is no longer flagged.
- Game test (Playwright, foreground, local server on 8833): **34 pass, 0 fail**.
  - Desktop 1280x800 mouse: part, tide, hold, CTA hidden until end, play again.
  - Desktop keyboard only: Enter on parts, arrows on the slider, Space hold, CTA at end.
  - Desktop skip: skip visible before the game, skip reaches stage 3 with CTA, play again, button-only path (find, tide, run for me).
  - Phone 390x844 mouse: full run.
  - Reduced motion (keyboard): full run.
  - Console errors: none in any run.
- Screenshots (not in project): `/tmp/shots-boat-lift/`. Read: phone inspect (hotspots do not overlap, the sticky call bar sits below content), desktop tide step (tide line and marker read clearly), desktop done state (CTA appears only at the end), desktop hero.

## Not tested
- The pinned scroll story and horizontal cards were not checked by screenshot (a scroll attempt missed the pin). The audit confirmed no broken images and no sideways scroll.
- Reduced-motion visuals of the pin and marquee, Lighthouse scores, and real-device touch on the hold button (tested with Playwright mouse only).
- The other inner pages were not clicked through beyond the audit (book form validation, golive plan selection, work story).
