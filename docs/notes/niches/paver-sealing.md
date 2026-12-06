---
title: Paver sealing example site
niche: paver-sealing
tags: [florida-niche, example-site, partial]
status: partial
---
# Paver sealing: Coquina Coast Paver Care (fictional, Jacksonville, (555) 555-0115)

Folder: `examples/paver-sealing/`. Part of [[Florida niche sites]].

## Game (playbook, 2 steps)
1. Clean the grime: ServiceGame erase, goal .9, strength .3, radius 36, dirt from `img/mud.webp`.
2. Seal: ServiceGame paint, goal .6, radius 40, reveals a colour-graded copy of the same photo with a random sheen.
- Engine Skip used (HVAC hide rule removed). Engine edited so `data-stage` reaches 2 and `data-progress` 100 at the end.

## Photos
- paver-game.jpg: Sean-Paul McKee, Pexels 11373968 (800x600 crop, game base). Mask: rectangle with a 12px border (PIL), green overlay checked.
- paver-wet.jpg (mdreza jalali, Unsplash), paver-joints.jpg (Adham Ragab, Unsplash), paver-pool.jpg (Marty O'Neill, Unsplash, stamped concrete not brick), mud.webp (Zoshua Colah, Unsplash).

## Verification
- Auditor: 0 fail, 5 warn (phone tap targets: nav brand, Skip, radio inputs).
- Playwright (desktop 1280, phone 390, reduced motion): drag clean + seal reaches stage 2 / progress 100, CTA hidden at start and shown only at the end; Play again resets to stage 0 with CTA hidden; Skip and "Do this step" x2 reach the end; 0 console errors, 0 broken images.
- Keyboard-only: 1480 key moves cleaned only about 33%, so arrow-key play is impractical; keyboard users need the "Do this step" button.

## Known gaps (why partial)
- Dirt reads as round brown blotches (checked screenshot), not real paver grime. Needs a real stained-paver texture.
- Each stage clears in one drag pass, faster than the 20 to 60 s target.
- Dull and sealed looks are one photo with filters (ctx.filter; untested in Safari).
- No efflorescence step (no photo found). No counters (no real facts). img/CREDITS.md not written yet.
