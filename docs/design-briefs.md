---
title: Per-business design briefs
tags: [websites, florida, design]
---
# Per-business design briefs

**Rule:** no two sites share a layout. Only two things are reused from `templates/hvac-site`:

- the game engine (`service-game.js`)
- the vendor scripts (GSAP, ScrollTrigger, Lenis)

Each brief below sets the following for its site:

- the layout archetype
- the page order
- the nav style
- the type pair (self-hosted woff2 from `@fontsource`, in `fonts/`, so no external requests)
- the palette
- the voice
- the signature moment: the one thing a visitor remembers

Keep each site's existing game, photos and masks, but place the game where the brief says. The game is not always the third section.

**Banned on every site:**

- the navy "band" stripes
- the "hook / pin / h-wrap / numbers / frost / marquee / cta" sequence
- a pill nav floating over a hero photo
- 01/02/03 numbering
- identical card grids

`node tools/compare-structure.js examples/<id>` fails a site whose section-class sequence matches another site's.

| Site | Archetype | Page order | Nav | Type (display / text) | Palette | Voice | Signature moment |
|---|---|---|---|---|---|---|---|
| pressure-washing | Split-screen before/after poster | Full-bleed split hero (left dirty, right clean, drag seam) → game → price-by-surface table → service area map list → book | Thin top bar, logo left, phone right only | Anton / Inter Tight | concrete #8a8d8f, wet black #111, safety orange #ff6a13 | blunt, short sentences | Hero seam you drag before you scroll |
| pool-service | Calm water magazine | Big serif headline over still water photo → weekly route explainer as a timeline → game → chemistry "what we test" spec sheet → plans → book | Centered wordmark, links under it | Fraunces / Work Sans | pool #0aa3c2, deck sand #efe6d6, deep #0b3540 | reassuring, routine | Caustic light ripple on scroll |
| pool-cage-rescreening | Blueprint / technical | Grid-paper hero with cage line drawing over photo → panel types diagram → game → measurements FAQ → book | Left vertical rail nav on desktop | IBM Plex Mono / IBM Plex Sans | blueprint #12355b, white lines, screen gray #6b7378 | precise, spec-driven | Cage lines draw themselves (SVG stroke) |
| fishing-charter | Trip journal / logbook | Dawn photo hero with handwritten date → "your day" hour-by-hour log → game → species by season calendar → boat + captain → book a date | Transparent over hero, becomes logbook tab | Playfair Display italic / Karla | dawn coral #f2795a, gulf teal #0e5a63, paper #f6f1e7 | storytelling, first person | Hour-by-hour log pinned while the sun position moves |
| boat-detailing | Marina yacht-club elegant | Narrow centered hero, hull photo framed like a brochure → packages as a three-column price card with rope dividers → game → before/after gallery strip → book | Centered with anchor monogram | Cormorant Garamond / Jost | navy #0d1b2a only in text, white, brass #b08d57 | refined, quiet | Brass rule lines animate across sections |
| lawn-care | Seasonal almanac | Hero is a month wheel showing what is due now → game → plan table by season → St. Augustine vs Bahia guide → book | Bottom sticky bar on phone | Bricolage Grotesque / Source Sans 3 | St. Augustine green #3f7d3a, soil #5b4332, sun #f2c14e | neighborly | The month wheel turns to the current month |
| auto-detailing | Garage spec sheet / dark showroom | Dark full-bleed car under spotlight → game right away → packages as a spec comparison table → add-on chips → book | Minimal dark bar, glowing book button | Archivo Black / Archivo | black #0b0b0c, spotlight white, candy red #d7263d | confident, gearhead | Spotlight follows the cursor over the car |
| roof-cleaning | Science explainer | Hero headline "Those black streaks are alive" with a zoom-in microscope circle on a streak → how algae spreads (scroll steps) → game → no-pressure method → book | Simple top bar | Space Grotesk / Inter | roof terracotta #b5532d, algae #2f3b2a, sky #dbe9f4 | educational | Microscope zoom into the streak |
| hurricane-shutters | Storm-prep countdown | Hero shows hurricane season dates and a live "days until June 1" counter → shutter types side by side → game → install timeline → book | Bold top bar with alert stripe | Oswald / Roboto Flex | storm gray #2b2f36, warning yellow #ffd21f, white | urgent but calm | Season countdown and a radar sweep |
| paver-sealing | Material swatch book | Hero is a grid of real paver swatches that flip from dull to sealed → game → sealer finishes (matte, wet look) compare → process → book | Tab-style nav | DM Serif Display / DM Sans | travertine #e7dccb, brick #9c4a2f, sealer gloss highlight | crafty | Swatch tiles flip to sealed on hover/scroll |
| soft-washing | Gentle, soft pastel | Rounded soft hero, house photo with mist overlay → why not pressure (side by side) → game → surfaces list → book | Soft rounded bar | Nunito / Nunito Sans | stucco cream #f4efe6, coastal mint #9ed8c5, slate #3a4a52 | gentle | Mist overlay drifts off as you scroll |
| plumbing | Emergency dispatch | Huge phone number hero, "Water where it shouldn't be?" triage buttons (leak, clog, no hot water) → game → what to do before we arrive → service list → book | Sticky call bar always visible | Barlow Condensed / Barlow | pipe copper #b87333, water blue #1d6fb8, white | direct, calming in a crisis | Triage buttons open the right fix-it steps |
| generator-install | Power status dashboard | Hero is a house panel showing "Grid: OFF / Generator: ON" with a live load meter → sizing calculator → game → install steps → book | Dashboard-style top bar with status dot | Rajdhani / Inter | dark panel #14171c, power green #3ddc84, amber #ffb300 | technical, reassuring | Load meter needle settles on scroll |
| junk-removal | Truck-load visual | Hero is a cartoon-free truck bed cross-section filled with real item photos → price by load fraction (1/4, 1/2, full) → game → what we take / don't → book | Chunky top bar | Bebas Neue / Rubik | truck green #2e7d32, cardboard #c49a6c, black | funny, quick | Truck bed fills as you scroll |
| cuban-latin-cafe | Café menu board | Chalkboard-style menu hero with ventanita hours → menu as a printed board → game (pour cafecito) → the ventanita story → find us + hours | Menu tabs, no "book" | Abril Fatface / Lato | café brown #3b2418, crema #e8c99b, Cuban flag accents red #cf2a2a blue #0b3d91 | warm, bilingual (Spanish words) | 3:05 cafecito clock |
| carpet-grout-cleaning | Close-up texture study | Hero is a macro grout line, split clean/dirty → room-by-room cards (kitchen, bath, living) → game → seal options → book | Slim bar | Libre Franklin / Libre Franklin | tile white #f5f5f2, grout gray #8b8a85, fresh teal #1fa39a | tidy | Macro zoom on grout as you scroll |
| boat-lift | Tide chart engineering | Hero is a tide graph with the lift height marker → lift types table → game → maintenance schedule → book | Side tab nav | Exo 2 / Inter | dock wood #8b6a4a, water #2a6f97, steel #9aa5ad | engineering | Live-looking tide curve with marker |
| vacation-rental-cleaning | Host checklist / ops board | Hero is a turnover checklist that ticks itself → turnover timeline (checkout 10am → check-in 4pm) → game → photo report sample → host plans → book | App-like tab bar | Manrope / Manrope | linen #faf8f4, teal #0f766e, coral #ef6f5e | efficient | Checklist ticks in time with a clock |
| ceramic-coating | Lab / gloss test | Hero is a water bead macro with a gloss meter readout → layers diagram (clear coat, coating) → game → protection years comparison → book | Ultra-thin bar | Syne / Inter | carbon #111316, gloss cyan #4fd1ff, silver | premium technical | Water beads roll off on scroll |
| mobile-mechanic | We-come-to-you map | Hero is a route line from van to your driveway → what we can fix in the driveway → game → price examples → book | Bottom action bar on phone | Saira Condensed / Saira | shop red #c62828, asphalt #262626, paper #f2f2f2 | practical | Van icon drives along the route on scroll |
| window-tint | Architect's window schedule with a light ruler | Hero is a headline over a front-window photo and a schedule table (FS, RS, WS: least light in, by glass) → light ruler, a sample film slides along a 0 to 100% scale as you scroll → Pick the film game (dark panel, shade picker) → what the spec sheet says → call band → book | Solid paper top bar, square monogram tag, a teal progress line; phone gets Menu and Book only, no bottom bar | Instrument Serif / Instrument Sans | paper #F2EFE7, ink #1C2124, smoke #5A6267, film teal #245E5A, brick #9A3B26 (too dark), dark game panel #1C2124 | plain, exact, no hype; says what the law says and what it does not | Light ruler: the sample film's light-in marker slides from too dark to legal as you scroll |
| marine-mechanic | Service log / engine tag | Hero is a stamped engine service tag over an outboard photo → common problems by symptom → game → haul-out vs dockside → book | Tag-shaped book button | Big Shoulders Display / Inter | outboard black #1a1a1a, salt white, marine yellow #f4c20d | salty, honest | Stamp animation on the tag |
| golf-cart | Configurator showroom | Hero is the cart on a turntable with color dots → game (build your cart) is the hero section itself → financing / street-legal checklist → service → visit | Showroom tabs | Outfit / Outfit | fairway #1f6f43, cream #f6f1e3, chrome | fun, retirement community friendly | Build-your-cart as first screen |
| hvac | Thermostat-first, folder examples/hvac | Dark hero with a thermostat dial reading the indoor temp → symptom finder (what it is doing → what to check first) → Fix the AC game → plans as rows → book band | Solid white top bar, Menu on phones, no bottom bar | Sora / Inter | cool blue #1e88e5 (fills #1565c0 for AA), heat orange #ff7043 with ink text, night #0e1c28 | friendly | Dial reads 94 and falls to the setpoint as you scroll |
| pet-grooming | Appointment slip: the shop's own paper salon card, not a brochure | Hero is a tear-off appointment slip with a live open or closed line worked out from the hours → bath-to-dry scroll (four real stills, bath, towel, dry, finished, pinned while you scroll) → "Pick the groom" quiz that ends at Call to book → reviews as a loose quote list with no cards → hours and address band → book | Solid paper bar with a dashed tear line under it, wordmark left, phone button right; on phones a Call button and a Menu toggle | Young Serif / Figtree (self-hosted woff2) | paper #FBF5EA, ink #2B211B, clay #9E4A22 (buttons, white text 6:1), apricot #E9A46B (shapes only), sage #4E6B53 (text), bubble #DCEBEE (quiz panel) | warm, plain, owner-run, short sentences, no hype | Bath-to-dry sequence: one dog stage after another as you scroll, with the stage name changing and the photos never shown as this shop's own dogs |

## Rebuild steps (per site)

1. Read this row and the niche note `docs/notes/niches/<id>.md`.
2. Keep `img/`, the game's step config, `service-game.js` and `vendor/`. Delete `style.css` and `home.css`, and rewrite `index.html`, `services.html`, `book.html` and `work.html` from scratch to the brief.
3. Self-host the two fonts. Copy the woff2 files from `npm i @fontsource/<font>` into `fonts/`.
4. Run `tools/audit-site.js` (it must report 0 fail) and `tools/compare-structure.js examples/<id>` (it must pass). Look at the screenshots yourself.
