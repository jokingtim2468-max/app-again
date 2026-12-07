---
title: Golf cart sales, service and customization (example site)
niche: golf-cart
tags: [websites, florida, examples, golf-cart]
status: redesigned as a configurator showroom (audit 0 fail, 0 warn; compare-structure PASS; game test passed on desktop, phone touch, reduced motion, keyboard and Skip; only stock photos, no Florida street photo)
---
# Golf cart sales, service and customization: example site

Folder: examples/golf-cart/ (index, services, work, book, golive pages). Part of [[Florida niche sites]].
Fictional business: "Fairway Cove Carts", Ocala, phone (555) 555-0139. Prices, hours and licence details are [price] / [hours] / [placeholder] brackets. Playbook: anthropic-skills:interactive-website, references/niches/vehicle-marine.md ("Golf cart sales and service").

## Look
- Palette (style.css): navy/palm green #123B2A, copper/palm green #1F7A4D, sunny yellow accent #F5C518, focus yellow #F5D547, frost #F3F7E6, paper #FFFFFF, ink #17231C, muted #4F5E55, line #D9E0D2, hot #E2552B.
- Fonts: Baloo 2 (display), Nunito Sans (body), loaded from Google Fonts CSS as the template does.

## Game: "Build your cart" (playbook steps)
1. **Clean the sand** (ServiceGame `erase`, real beach-sand photo through `grimeFill`, randomised sheet and flip each play). Progress is measured inside the cart's cutout mask. Keyboard arrows, "Do this step for me" and drag all work.
2. **Dress the seats** (custom DOM, not a photo texture). A colour swatch set is shuffled each play, and a random order-sheet colour is the target. The colour is laid on the seats with a `mix-blend-mode: color` overlay clipped to a polygon of the seat outline. Wrong picks say so. Keyboard: swatches are buttons.
3. **Fit the add-ons** (custom DOM, tap to place, not drag). Three add-ons (LED light bar, lift kit, rear flip seat) are shuffled each play. Pick an add-on, then tap its spot on the cart. A wrong spot names where that add-on goes. Keyboard: chips and spots are buttons.
- CTA ("Build your cart") appears only at stage 3 (`[hidden]` and `.fx-done hidden`). Skip works before the game loads. Play again restarts with new randoms.
- Deviations from the playbook: step 2 uses colour swatches instead of a vinyl-texture paint, and step 3 is tap-to-place rather than drag. Both were chosen to keep the seat step reliable with one cutout mask. Price bands are [price] placeholders.
- Not built: a battery check and street-legal checklist game (not in the playbook). The street rules are text on the Golf carts page instead.

## Photos
| File | Source | Notes |
|---|---|---|
| img/cart.jpg | Unsplash, Click Jeth, yellow cart on a paved drive | Cropped to 4:3 at 800x600; the "Bunker Park" nose sign and the Yamaha rear lettering were hand-patched out (approximate fills, check at full size). |
| img/cart-mask.png | rembg isnet-general-use on cart.jpg | Checked by eye; grass remnants between the seat back and rear frame removed by a colour rule in a 395-505 x 295-350 box. 1px edge blur. |
| img/sand.jpg | Unsplash, BP Miller, fine beach sand | Used as the erase texture. |

Credits in img/CREDITS.md. Rejected: a grey beach cart (Samuel Overla) with a small rear label that could not be checked, and a white six-seat cart (Karl Joshua Bernal) with a visible make badge. Florida street photo and a vinyl seat photo were not found, so the other pages reuse the cart photo.

## Florida content
- Services page: golf carts and low-speed vehicles. Statute citations from official search snippets (flsenate.gov and leg.state.fl.us, 2026 Florida Statutes): s. 316.212 limits golf cart use on public roads to designated roads; s. 316.2122 allows low-speed vehicles on roads posted 35 mph or less. Each line is tagged [check current law], and the page says cities and counties can add rules. Equipment and registration requirements were not checked and are not stated.
- golive.html has no $ amounts. The only prices are [price].

## What the auditor and the game test reported
Audit (`NODE_PATH=$(npm root -g) node tools/audit-site.js examples/golf-cart /tmp/audit-golf-cart`):
> 0 fail, 5 warn
> WARN 1 tap targets under 40px: Fairway Cove Carts (logo link, phone, all pages)
> WARN 6 tap targets under 40px: INPUT x4 (radio inputs, book.html at phone size)

Game test (Playwright, foreground, server on 8838, run on the built folder):
- desktop 1280x800 mouse: sand 23 drag rows to stage 1; wrong colour then right colour; wrong add-on spot then all three; stage 3, CTA visible, no console errors.
- phone 390x844 mouse: same path to the end, CTA visible, no console errors.
- reduced motion 1280x800: same path to the end, CTA visible, no console errors.
- keyboard 1280x800: 60 arrow presses moved the sand brush 0% to 26%; "Do this step for me" finished stage 1; seat colour and each add-on placed by Tab, Enter; CTA visible; Play again returns to stage 0.
- skip before load (390x844): CTA hidden and game not started on load; Skip gives stage 3 and CTA visible; Play again loads the game and hides the CTA.
Screenshots: /tmp/shots-golf-cart/ (checked by eye: seat tint and add-on spots in place, call bar clear of the phone "Do this step" button).

## Not tested or partial
- Lighthouse scores not run.
- The phone warnings (logo, radio inputs) were left as in the template.
- Cart photo reused across hero, pin and services. No palm-street photo.
- Seat overlay polygon is approximate, so the tint can spill a few pixels onto the dash edge.
- Drag for add-ons not built. Playbook calls for drag.
- Reduced-motion check used the same flow as the mouse run, not a separate visual review.


## Redesign (configurator showroom, 2026-12)
- Layout: the game is the first screen ("Build your cart before you buy it"), beside a runway of the three steps and four seat-colour dots. Then financing worksheet and street-rules checklist, a service table (not cards), a dark visit band, footer. Pages: index, services (Carts and service), work (Buying steps, a dashed route), book (Visit), golive (Make it live, owner checklist).
- Nav: solid cream bar with folder tabs (active tab filled fairway green); under 1080px a Menu button. No fixed bottom bar, so nothing covers the phone result card.
- Type: Outfit 400/600/800 self-hosted in fonts/. Palette: fairway #1F6F43, deep #154E30, cream #F6F1E3, ink #15241B, chrome #B7BFC2, sun #F2B33D (sun button uses ink text).
- Game: same ServiceGame steps and config as before (sand, seats, add-ons), code in game.js (replaces home.js). Seat colours are round dots.
- Financing: [price], [placeholder] only. Street rules: Chapter 316 pointer, general guidance, check current Florida rules.
- Test notes: synthetic CDP touch drags leave a Lenis catch-up scroll; the phone test waits 2.5 s after programmatic scroll before tapping. Not a game bug, but a real user tap during a fling is also swallowed by Chrome.
