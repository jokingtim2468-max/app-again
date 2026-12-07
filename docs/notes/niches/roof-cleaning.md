---
title: Roof cleaning and soft wash (example site)
niche: roof-cleaning
tags: [websites, florida, examples, roof-cleaning, soft-wash]
status: redesigned (science explainer, brief row roof-cleaning; audit 0 fail, 0 warn; game passed on desktop, phone touch, reduced motion, keyboard and Skip; stand-in textures)
---
# Roof cleaning and soft wash: example site

Folder: examples/roof-cleaning/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].

## Redesign (current)
Rebuilt from the brief row "roof-cleaning" in docs/design-briefs.md: a science explainer, not the shared band/pin/numbers skeleton.
- Order on home: hero with a magnifier over the stain, "How the streak gets there" (four steps on a rail that fills with scroll), "Lift the streaks yourself" (game), "No pressure. The soft wash is slower on purpose." (power washer vs soft wash, with a 15 to 20 minute dwell scale), closing estimate band.
- Signature: the magnifier starts over the whole photo and zooms onto the stained patch (roof-before.jpg, the lens shows the same photo magnified). Works by mouse, touch (pan-y, drag or tap), keyboard (arrows, shift for bigger steps, plus and minus for zoom, Home returns) and reduced motion (no zoom tween).
- Nav: solid paper top bar, one row; collapses to a Menu button under 1180px.
- Type: Space Grotesk (500, 700) and Inter (400, 600), self-hosted in fonts/. Palette: terracotta #b5532d, algae #2f3b2a, sky #dbe9f4, paper #fbfcfd.
- Inner pages: services (one row per service plus a standard visit list), work (native-range before and after slider, sample visit log), book (estimate form, same validation), golive (checklist, [price] placeholder).
- The game config is unchanged (same three steps and masks); the game moved to after "How the streak gets there".
- Checks: compare-structure PASS; audit-site 0 fail, 0 warn; Playwright: game to the end by mouse (1280), touch (390), keyboard (Do this step) and Skip, and reduced motion; magnifier keys and back-to-stain; 0 console errors.
- Open: the stain photo is a moss-covered roof, not a black-streak roof; the foam layer is still car foam. Licence, insurance, prices and hours stay as placeholders.
Business in the copy: "Tidewater Roof Wash Co.", Sarasota (fictional, phone (555) 555-0109, licence and insurance as [placeholders]). Playbook: references/niches/home-exterior.md, "Roof cleaning". Built on the pool-service example (same engine and page set).

## Game: "Lift the streaks yourself"
Three steps from the playbook, on the ServiceGame engine (service-game.js copied from examples/pool-service):
1. Lift the streaks: erase over a dark stain layer (strength .5, radius 36, goal 85%). The layer is a real photo's darkness, random window, flip and offset each play, lit by the roof's own light (settle).
2. Soft-wash the cleaner: paint a foam layer on the roof (foamPainter, radius 40, goal 60%). Carried to layer 3 when done.
3. Gentle rinse: erase the cleaner with a water-rinse effect (rinse: true, goal 85%). The rinse runs down the roof with drips.

Mask: two hand-traced roof planes (the left gable slope and the right slope), with the dormer window cut out. Checked with a green overlay. Not rembg, which would have taken the sky and trees.

The user's brief had a third step "choose the low-pressure setting". The playbook's rinse step was used instead, as the brief asked to follow the playbook steps. Copy says "no power washer on shingles", which follows the ARMA bulletin below.

Payoff: the estimate CTA ("Book a free roof wash") appears only when the last stage completes. "Do this step for me" and "Skip to the result" are present.

## Photos (free stock; see examples/roof-cleaning/img/CREDITS.md)
- Base and mask: Pexels 18098285 (shingle house with palms). Clean roof, the "after" state.
- Stain layer: Pexels 40840552 (moss-covered roof). Stand-in: moss and dark staining, not black algae streaks.
- Foam layer: Unsplash photo-1761312833954-6aea4a8f8b73 (foam on a car hood). Stand-in: car foam, not roof-cleaning foam.
- Story and cards: Pexels 40840552, 17490212 (moss-covered tiles), 221525 (orange tile roof).
- Photo search: about 14 Firecrawl searches and scrapes for Unsplash, Pexels and Pixabay, to find a mid-distance black-streak roof and a roof cleaning foam photo. Neither was found in a usable form. The brief's fallback applies: the game ships with stand-ins for those two layers, and the status is partial.
- Not used: Unsplash photo-1674485117944-08d58861b2ba (spray-foam insulation on a flat roof with a worker in frame).

## Facts used (real, cited)
From the ARMA technical bulletin "Algae Discoloration of Roofs" (revised June 2024, asphaltroofing.org):
- Gloeocapsa magma is probably the most prevalent algae species behind the discoloration.
- The discoloration may appear uniform or as streaks, and is often mistaken for dirt, soot or tree droppings.
- "DO NOT use a power washer" on algae. High-pressure washing is likely to damage asphalt roofing.
- Avoid scrubbing, which may loosen and remove granules.
- Leave the solution on for at least 15 minutes and no more than 20, then rinse gently with water.
The counters on the home page use these numbers (15 minimum dwell, 20 maximum dwell, 0 power washers on shingles).

## Palette and type
- Slate navy #1E2F3F, navy2 #2C4259, slate blue #3F6E8F, slate light #8DB4CF, frost #EEF2F6, ice #A9C7DB, ink #14202A, mute #55636E, line #D7DEE2.
- Barlow (display), Source Sans 3 (body), IBM Plex Mono (figures), from Google Fonts.

## Verification
- Auditor (`NODE_PATH=$(npm root -g) node tools/audit-site.js examples/roof-cleaning /tmp/audit-roof-cleaning`): 0 fail, 1 warn ("4 tap targets under 40px: INPUT on book.html@phone", the hidden radio inputs, the same false positive as the other builds).
- Game test (Playwright on a local server at port 8823, now stopped):
  - desktop 1280x800, mouse drag: stage 0 to 1 to 2, CTA hidden until the end, then shown. 0 console errors.
  - phone 390x844, mouse drag: same path, CTA shown only at the end. 0 console errors.
  - reduced motion, 1280x800, drag: same path, CTA at the end. 0 console errors.
  - keyboard path, 1280x800: "Do this step for me" for each stage. Reached the end, CTA shown. 0 console errors.
  - Skip, 390x844: "Skip to the result" finished the game, CTA shown after the end animation (about 1.8 s). 0 console errors.
- Screenshots were read by eye: the start state, the phone hero and the end state with the CTA. The stain layer reads as dark blotches on the roof, not as black streaks, which is the main gap.
- Two test notes: data-stage stays at the last index (2) when the game ends, and data-progress is not updated by the Skip or button paths (engine behaviour, same as the pool game).

## Not done / open
- Stain layer and foam layer are stand-ins (see Photos). Replace with a black-streak roof photo at mid-distance and a real roof cleaning foam photo from the same angle.
- Photographer names were not recorded for Pexels photos. Licence is per the Pexels and Unsplash free terms, not checked on each page.
- Licence number, insurance, prices, service area and hours are [placeholders]. No reviews, awards or stats were invented.
- The work page timings and readings are sample values, labelled as such.
- Keyboard-only navigation of the game was tested with the button path only (not arrow keys on the play area).
- Lighthouse was not run.
