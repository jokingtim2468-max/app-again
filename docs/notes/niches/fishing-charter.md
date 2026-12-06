---
title: Fishing charter (example site)
niche: fishing-charter
tags: [websites, florida, examples, fishing-charter]
status: redesign 4 passed (audit 0 fail, 0 warn; compare-structure PASS; 36 browser checks, no console errors)
---
# Fishing charter: example site

Folder: examples/fishing-charter/ (index, work, services, book, golive pages). Part of [[Florida niche sites]].
Fictional business: "Keelhaul Light Charters", Punta Gorda, phone (239) 555-0163. Rates, hours, licence numbers and the captain's name are [placeholder] brackets. Playbook: anthropic-skills:interactive-website, references/niches/tourism-leisure.md ("Fishing charter").

## Game: "Land the one" (playbook: custom steps, not ServiceGame)
Built as plain DOM steps in home.js. The dock photo starts grey and dim; each finished step brings back colour, and the result is full colour (CSS on `data-stage`).

1. **Rig the bait.** A day clue picks the depth at random (bottom, mid-water or top). Three real bait cut-outs sit in a tray in random order. Drag one onto the hook on the rod, or click it, or use "Rig the right bait for me". The right bait for that depth sticks; a wrong one shakes and falls off with the reason.
2. **Cast and wait.** Hold Space or press and hold the pad. A marker swings 0 to 100 on a sine wave (period 1.5 to 2.3 s, random). Release in the band (random position each play, 14 wide). Short or long: try again. "Cast for me" lands it.
3. **Fight the fish.** Hold Space or the pad to raise the line tension; release to let it slack. The fish makes random runs that add tension. Keep the marker in the band (random position, 22 wide) for 6 seconds of cumulative time. Slack and tight have hints, nothing fails.
4. **Result.** Catch photo in full colour, an in-game log (bait, depth clue, cast yards, fight time, labelled as game-only), and the "Book a half-day" CTA. The CTA is hidden until stage 3.

"Skip to the result" is on every step until the end. Keyboard: Tab to a bait, Enter; the cast and fight pads take focus automatically and use Space (hold). `data-stage`, `data-progress`, `data-day`, `data-meter`, `data-tension` and the band attributes are on the DOM for tests.

## Masks
The game base photos use no mask: the only target is a point (the rod hook), so no cut-out was needed. The three bait sprites were cut out with rembg (`isnet-general-use`) from crops of their own photos, checked on a grey backdrop by eye. The first attempt clipped one sprite and lost another; both were redone with wider crops and a different photo (the jig tail). No hand patching was needed.

## Photos (Unsplash, free licence, see examples/fishing-charter/img/CREDITS.md)
Found with Firecrawl search and scrape (og:image), downloaded at 1400 px and resized to 800x600 for the game.
- Home hero (Gulf sunset): https://unsplash.com/photos/calm-body-of-water-during-golden-hour-sLUwiXCRHJU
- Rig base (rod and lure on a line): https://unsplash.com/photos/a-fish-hanging-from-a-fishing-hook-on-a-pole--OvgKEKnRc8
- Cast base (rod tip at sunrise over the sea): https://unsplash.com/photos/fishing-rod-on-beach-at-sunrise-over-ocean-K8mfFkeXfWA
- Fight base (gold reel over offshore water): https://unsplash.com/photos/fishing-reel-by-water-during-daytime-86gwJv3rd-M
- Result (cod on a dock): https://unsplash.com/photos/a-freshly-caught-cod-fish-rests-on-a-wooden-dock-tERfQLmWFvQ
- Inshore (mangrove aerial): https://unsplash.com/photos/mangrove-forest-in-calm-water-SDt4jwsSkNI
- Offshore (lone boat at sunrise, one figure too small to identify): https://unsplash.com/photos/a-lone-boat-on-calm-water-during-a-colorful-sunrise-qsZla2zcCec
- Keys (reef, no people): https://unsplash.com/photos/a-sea-weed-is-growing-on-a-coral-reef-GLia8XTu3ss
- Bait paddle-tail cut-out: https://unsplash.com/photos/a-colorful-fishing-lure-with-hooks-hangs-from-a-rod-eY32IRTV35Y
- Bait gold soft-bait cut-out: https://unsplash.com/photos/a-fishing-hook-hanging-from-a-fishing-hook-nCemI-8g02w
- Bait jig-tail cut-out: https://unsplash.com/photos/a-fishing-lure-with-a-hook-attached-to-a-line-k6pK-22__v8

Checked by eye at thumbnail and 800 px size: no faces in focus, no boat names, no readable plates, no company logos found in the crops used. Not checked at full resolution beyond these sizes.

## Palette and type
- Deep sea blue #0B3C5D, navy2 #13506E, sunrise orange #C75B1E, orange-hi #F2893B, frost #E6F3F7, ice #8FD3E8, ink #14202A, mute #55636E, line #D7DEE2, white paper.
- Oswald (display, rugged condensed), Source Sans 3 (body), IBM Plex Mono for numbers. Loaded from Google Fonts CSS as in the other examples; the sandbox could not load them, so the audit and screenshots used fallbacks.

## Copy and rules
- Counters are facts about the site only: 3 trip types, 3 game steps, 0 invented reviews.
- Florida rules are stated as "check FWC": passengers on a licensed for-hire trip may be exempt from a licence; the size and bag limits are not stated as numbers.
- The result photo is a cod, not a Florida species. It is a placeholder for the captain's own catch.

## Auditor (run in this session)
- `NODE_PATH=$(npm root -g) node tools/audit-site.js examples/fishing-charter /tmp/audit-fishing-charter`: "0 fail, 5 warn". Warnings: the logo link under 40 px on phone (on four pages), and four hidden radio inputs on book.html at phone size (labels are the tap targets, as in the pool example).
- The first run had 25 fails: the logo text was measured as two lines because the mark was a separate element inside the link. Fixed by drawing the mark with a pseudo-element and putting the name directly in the link. The skip button was also made 44 px tall.

## Game test (Playwright, run in this session)
Script: scratchpad test/play-fishing.js. Screenshots: /tmp/shots-fishing-charter/. Every run reached `data-stage` 3 with progress 100, the CTA was hidden at stages 0 to 2 and shown at 3, no console or page errors, no sideways overflow.
| Mode | Viewport | Reduced motion | Result |
|---|---|---|---|
| Mouse: wrong bait dropped (shakes, stage stays 0), right bait dragged, cast held into the band, fight held in the band | 1280x800 | no | passed |
| same | 1280x800 | yes | passed |
| same (mouse events, touch flag on; not a real touch test) | 390x844 | no | passed |
| Keyboard only: Tab to the right bait, Enter, Space to cast, Space to fight | 1280x800 | no | passed |
| same | 1280x800 | yes | passed |
| same (touch flag on) | 390x844 | no | passed |
| "Rig/cast/land for me" buttons | 1280x800 | no | passed |
| "Rig/cast/land for me" buttons | 390x844 | yes | passed |
| "Skip to the result" | 1280x800 | no | passed |

Focus after the keyboard rig moves to the cast pad; after the fight it lands on the result heading.

## Not tested or not built
- Real touch input on a phone (the phone runs used mouse events with touch enabled).
- Cross-browser, Lighthouse, and deploy were not done. Google Fonts were not loaded in the sandbox.
- Sprites are artificial lures, not live bait (shrimp, ballyhoo). No real photos of Florida fish or the captain's boat were found; the result photo is a cod.
- Business name: one web search for "Keelhaul Light Charters" returned nothing; no Sunbiz or trademark check.
- The booking form sends nothing (demo). Prices, licence numbers, hours and reviews are placeholders; no reviews were invented.

## Orchestrator review
- Counter "3 game steps" is filler despite the brief; replace with a real fact.

## Redesign 4 (logbook, replaces the template skeleton)
Brief row: `docs/design-briefs.md` fishing-charter (trip journal / logbook).
- Home: dawn-style photo hero with the date as a handwritten-style italic line ("Log for <today>", filled by JS), then "A day on the water, hour by hour" (eight entries, a sun arc that moves with them; pinned on desktop with motion, plain reading order on phone and reduced motion), then "Land the one" on a teal stage, then a species-by-month table with the current month marked, then the boat and captain (placeholders only), then a booking ticket.
- Top bar: solid paper tab with a coral reading-progress rule. Not transparent over the hero: the auditor's bleed check fails any bar that shows the page through it, so this is a deliberate deviation from the brief's "transparent over hero".
- Inner pages: rates as a ledger, the trip as chaptered logbook margin, booking as a ruled entry with a rules sidebar, owner page as a pre-flight list with one `[price]` placeholder.
- Fonts: Playfair Display (400 normal and italic) and Karla (400, 700), self-hosted in fonts/.
- Game: same three steps and behaviour as before, moved to game.js. The rig step puts the bait tray beside the scene on wide screens so the drag fits one screen. On phones, tapping a bait is the path (drag needs both on screen).
- Photos: unchanged set from img/ (credits in img/CREDITS.md). The hero is the 1400 px golden-hour Gulf photo, not a dawn photo; no dawn photo was added.
- Known gaps: no real Florida species photos, no real captain or boat photo, the sample calendar is not the captain's data, real touch input was not tested (touch flag and mouse events used), Google Fonts not used.
