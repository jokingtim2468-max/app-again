---
title: Pool cleaning and service (example site)
niche: pool-service
tags: [websites, florida, examples, pool-service]
status: passed (audit 0 fail, 1 warn; game test passed on desktop, phone and reduced motion)
---
# Pool cleaning and service: example site

Folder: examples/pool-service/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].
Fictional business: "Gulfside Pool Co.", Sarasota area, phone (941) 555-0144. Prices, licence numbers and hours are [placeholder] brackets.

## Game: "Clear the pool" (playbook: outdoor-pool.md)
Built on ServiceGame (copied from templates/hvac-site, with two small changes in this copy: layers stack in stage order, and a stage can set `early: true` so its layer shows from the start).

1. **Skim the leaves** (erase, radius 36, goal 90%): a random 9 to 14 real leaf cut-outs scattered on the water, each with a random spot, turn, flip and size. Lit by the pool photo's own light.
2. **Brush the tile line** (erase, radius 34, strength .6, goal 85%): a real green-film photo, shown only in a 24 px band along the pool edge (the mask shrunk inward). The band is brushed along the edge.
3. **Shock the water** (erase, rinse, strength .4, goal 90%): a real green-water photo over the whole pool, shown from the start and lifted to reveal the clear blue base. The CTA "Book weekly pool service" appears only at the end.

Each play picks a random window of the textures and random leaf placements. "Do this step for me" and "Skip to the result" are present; arrow keys brush. The game loads when it nears the screen.

## Water mask
The base pool photo was checked for its water area by colour threshold, then replaced by a rectangle below the coping (a flat rectangle is allowed for a slab or a pool). rembg was not used for the pool. For the leaves, rembg picked only three of eight leaves, so GrabCut (OpenCV) was run inside eight boxes drawn by hand; seven sprites were kept (one dark cluster dropped).

## Palette and type
- Deep teal navy #063245, navy2 #0B4A5C, pool aqua #0A7F93, aqua-hi #3CC7D6, frost #E6F6F8, ice #8FD3E8, ink #14202A, mute #55636E, line #D7DEE2, white paper.
- Barlow (display, bold) and Source Sans 3 (body), IBM Plex Mono for numbers.

## Photos (Unsplash, free licence, see examples/pool-service/img/CREDITS.md)
- Game base: https://unsplash.com/photos/an-aerial-view-of-a-pool-with-blue-water-pA8jj0M7iSw
- Green water tint: https://unsplash.com/photos/green-algae-bloom-in-clear-lake-water-from-above-U3uQ4I-kBf8 (a lake photo, not a pool; used as the tint)
- Algae film: https://unsplash.com/photos/green-algae-bloom-on-the-surface-of-water-MgdiGN1ynNI (a bloom, not a pool)
- Leaves: https://unsplash.com/photos/leaves-floating-on-the-surface-of-clear-blue-water-4gT4tR12aps
- Hero: https://unsplash.com/photos/clear-blue-swimming-pool-water-with-white-edge-0O0gBS1vCvw
- Service: https://unsplash.com/photos/a-clean-blue-swimming-pool-awaits-bEqtPJ-c5pc
- Tiles: https://unsplash.com/photos/sunlight-patterns-on-a-tiled-swimming-pool-surface-Y9nTsIPvaxk
- Photos not used because they were Unsplash+ or showed another company's branding: a skimmer brand photo, an above-ground pool photo (Unsplash+).
- Gap: no free photo of a technician at work was found. The green-water and algae textures are lake or bloom photos, not pools. Replace with the business's own photos.

## Auditor and game test (run in this session)
- `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/pool-service /tmp/audit-pool-service`: "0 fail, 1 warn". The one warning: 4 radio inputs on book.html under 40 px on phone (the labels are the tap targets; inputs are visually hidden).
- Playwright play-through (scratchpad script, screenshots in /tmp/shots-pool-service/): full drag play to the end at 1280x800 (desktop) and reduced motion; full drag play at 390x844 (phone); "Do this step for me" button path at phone size. Each reached stage 3 (data-stage 2 to end, progress 100). The CTA was hidden until the last stage and shown after it. No console or page errors.
- Keyboard: a short sample of arrow keys completed stage 1 on desktop, not the whole game.
- Screenshots were read by eye. The first pass had the tile-line band too thin on phone; it was widened 16 to 24 px and its strength raised .5 to .6.

## Not tested or not built
- Keyboard-only play through all three stages (only the first stage was tried with arrows).
- The before/after slider from the playbook ("slider green to clear") was not built; the game is the payoff.
- The booking form sends nothing (demo). Prices, licence, hours and reviews are placeholders; no reviews were invented.
- Cross-browser testing, Lighthouse, and deploy were not done.
