---
title: Junk removal (example site)
niche: junk-removal
tags: [websites, florida, examples, junk-removal, home-interior]
status: partial (audit 0 fail, 10 warn; game test 43 pass, 0 fail across desktop and phone (mouse, keyboard, Skip, Play again) and reduced motion; sweep step uses a reused grit texture, not a real dust photo)
---
# Junk removal: example site

Folder: examples/junk-removal/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].
Business in the copy: "Seagrape Haul & Clear", Pensacola (fictional, phone (555) 555-0123). Hours, prices per truck load, licence and insurance are [placeholders]. Playbook: references/niches/home-interior.md, "Junk removal". Built on the template structure of templates/hvac-site/ (same page set and top bar); the game is new.

## Palette and type
- Bold yellow #F2B705 (hover #FFCF3A) and dark grey #25292C (second grey #363C41), paper #F3F2EC. Button text is dark ink, never white on yellow.
- Barlow Condensed (headings), Source Sans 3 (body), IBM Plex Mono (numbers). Google Fonts CSS only.

## Game: "Clear the garage yourself" (custom DOM, plus one ServiceGame step)
1. **Sort the items.** Five items from a fixed set of eight are shown each play: the two haul items always, and three of the six donate or recycle items, in random order. Each item is a numbered dot on the real garage photo. Tap or Enter the dot, then choose Donate, Recycle or Haul away. A wrong bin shakes the dot and gives the reason. A right bin ticks the item; all five ticked moves on.
2. **Load the truck.** The two haul items are tapped onto the truck bed. A meter fills, a timer runs, and the estimate shows the placeholder "[price per load]". Not tap-ordered by weight: the playbook's heavy-first order and drag-and-drop were simplified to tap-to-load.
3. **Sweep the floor.** ServiceGame erase over the real empty-shed photo, masked to the floor (a polygon, which fits a flat slab). The layer uses the template's grit texture (grime-1.webp with mud.webp). Goal 0.85, strength 0.45. Mouse drag, arrow keys, and "Do this step for me" all work.
- Payoff: "Garage cleared." with a same-day quote CTA. Hidden on load and until stage 3.
- "Skip to the result" is a visible button outside the game, works before anything has loaded, and "Play again" re-randomises the items.
- On phones the numbered dots are 40 px and spaced so none overlap (closest centres about 48 px at 390 px wide). The sticky call bar slides away while the game is on screen.
- Counters are removed: the site has no real figures to count.

## Photos
| File | Use | Source | Photographer |
|---|---|---|---|
| img/junk-garage.jpg | Game step 1, services and work cards | Unsplash AuJMUwMBlP8 | seeetz |
| img/junk-curbside.jpg | Hero, pinned step 1, curbside cards | Unsplash y9LIQmxqkNE | Ruoyu Li |
| img/junk-empty-garage.jpg | Game step 3 base | Pexels 12771396 | Kevin Chuang |

Full list in img/CREDITS.md. All three were read with the Read tool. Cropped to remove a beer sign and a partial shelf label (garage) and a speaker with a readable logo (curbside). The Pexels shed still shows a faint red tag hanging from the roof; it is far from the floor.
- Known limits: only three photos, reused across cards. No photo of a single cut-out item, so the sort step uses numbered dots on one photo instead of cut-out items. The sweep texture is dirt from the skill starter and reads as stains more than dust.

## Verification
- `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/junk-removal /tmp/audit-junk-removal`: "0 fail, 10 warn". The warnings: phone tap targets in the template top bar and form inputs, "Skip to the result" at 36 px on phones (index), and the golive page's small text and inputs (its checkout is the template's unchanged upsell copy).
- Game test (Playwright, Chrome, http://127.0.0.1:8830): 1280x800 and 390x844 each run mouse, keyboard, skip-first, and play-again; plus reduced motion at 1280x800. 43 checks, 43 pass, 0 fail. No console errors. Screenshots: /tmp/shots-junk-removal/ (read: desktop start, mobile start, desktop sweep, desktop end, mobile end).
- Not tested: real touch devices (Playwright used mouse on a 390 px viewport), Firefox or Safari, Lighthouse scores, the golive checkout beyond the template's own run.
