# Visual review A: 11 showcase sites

Scope: `showcase/work/` for auto-detailing, boat-detailing, boat-lift, carpet-grout-cleaning, ceramic-coating, cuban-latin-cafe, fishing-charter, generator-install, golf-cart, hurricane-shutters, hvac.
Method: every `.html` page opened in Playwright at 375x812 (touch), 820x1180 (touch) and 1280x800. Scrolled in 400px steps with 120ms waits, back to top, fullPage screenshot, cropped to ~1600px tiles (desktop tiles resized to 2/3 width, 820 kept native). No site file was edited.

Tile folder: `/tmp/claude-0/s/300136095297/scratchpad/visA/<site>/` with names `<page>-<w375|w820|w1280>-tileN.png` (full-page source `...-full.png`). The `Back to all our sites` bar and its dark strip were ignored as instructed. Where a fixed element covers content in a tile, it is noted only when it is the site's own element.

Coverage note: every phone (375) and desktop (1280) tile was opened for index, services, work, book and golive on all 11 sites. At 820 I opened the first tile of most pages and a few others; the remaining 820 tiles were not each read. Those are the least-checked part of this review.

Checks not run: `compare-structure.js`, `audit-site.js`, `check-overlap.js` and the Playwright console/tap-target pass were not part of this visual brief. The overlaps listed below were seen by eye in the tiles.

Facts: the brief for this run did not include each business's Google profile, so facts are checked only against what is visible on the site (missing or unsourced items are flagged as "fact check" for the lead owner). Nothing was invented to fill gaps.

## Cross-site problems (same template on most sites)

These appear on most or all of the 11 sites. Fix once in the shared template, then rebuild.

1. **Demo wording shown to customers on every site.** Footer line "Sample site made by Gulfside Studio" (all 11 sites, every page). Nav and footer link "Make it live" / "Go live" / "Owner: make it live" (all 11). Serious. Fix: remove the credit line from the footer markup and the owner link from the nav and footer; keep the owner page reachable only by direct URL or drop it from the published folder.
2. **Owner-only `golive.html` content is public.** Each golive page is written to the owner ("This page is for the owner", "Demo only", "Replace the placeholders", checklists, Stripe/checkout copy, plan pricing). Serious on all 11. Fix: remove `golive.html` from the customer navigation and from the published folder, or move the checklist to the handoff document.
3. **Top bar overflows at 375 on several sites.** The Menu button is clipped at the right edge (auto-detailing, ceramic-coating, golf-cart). The logo overlaps the phone number (fishing-charter). Brand name truncated (hvac). Serious. Fix: in the header CSS for `max-width: 420px`, let the brand shrink or wrap and keep Call and Menu at fixed widths (`flex: none`), and check at 360px.
4. **Squashed table columns on phone.** Caption or row labels wrap one word per line in narrow columns (generator-install services, golf-cart index, hurricane-shutters index). Serious. Fix: at phone width, stack each row as label above value instead of a narrow column.
5. **Fixed yellow call bar over content (hurricane-shutters only, but same pattern).** Covers the countdown and the month strip on first screen and the booking fields while typing. Serious. Fix: remove the fixed bar on the form page and below 420px, or give it a bottom padding on `body`.
6. **Invented or unsourced facts (not in the business brief).** Many sites state hours, 24/7 lines, fees, warranties, permits, safety or legal rules, performance numbers and refund terms. Listed per site below. Serious. Fix: remove each line, and add it to the handoff "Ask the client" list.

---

## 1. auto-detailing (Sawgrass Shine), 10 issues

1. index | 375 | Top bar: "Menu" button cut off at the right edge; logo, Call and Book crowd the bar. | Let brand shrink, fix Call/Menu widths (see cross-site 3). | serious | `/tmp/claude-0/s/300136095297/scratchpad/visA/auto-detailing/index-w375-tile1.png` (also services-w375-tile1, book-w375-tile1, work-w375-tile1)
2. index, services, work, book, golive | all widths | Footer "Sample site made by Gulfside Studio"; desktop nav "Make it live". | Remove (cross-site 1). | serious | `.../index-w1280-tile1.png`, `.../index-w375-tile3.png`
3. golive | 375, 820, 1280 | Owner checklist page visible to customers ("This page is for the owner", "Example only. No checkout on this page"). | Remove from public nav and published folder (cross-site 2). | serious | `.../golive-w375-tile1.png`, `.../golive-w1280-tile1.png`
4. services | 375 and 1280 | "Florida weather, on the paint" copy: "Sun cooks the clear coat and fades black trim", "Salt air near the coast leaves a film...", "Summer storms... debris" are unsourced technical claims. | Delete the four lines; keep only what the owner gave (fact check). Add to Ask list. | serious | `.../services-w375-tile2.png`, `.../services-w1280-tile2.png`
5. services | 1280 | Ceramic coating copy "protects against UV and salt" is an unsourced claim. | Reword to the owner's own description. | serious | `.../services-w1280-tile1.png`
6. index | 375 | Add-on chips are different widths; "Headlight restoration" wraps to two lines, so the row looks ragged. | Give chips equal min-width or a 2-column grid on phone. | polish | `.../index-w375-tile2.png`
7. index / work | 1280 | Hotspot callouts on the work photo ("Lower bumper: road film and bug splatter") run past the photo's right edge and overlap each other. | Keep callouts inside the image box; offset the second callout. | polish | `.../work-w1280-tile1.png`
8. work | 1280 | Job card labels wrap unevenly ("CONDITION AT DROP-OFF", "PACKAGE AND ADD-ONS" on two lines, others on one). | Set label width or letter-spacing so all labels are one line, or accept two lines on all. | polish | `.../work-w1280-tile2.png`
9. work | 375 | Photo is a bright street shot of a red BMW, not a detail; off-theme for the dark page. | Use a close-up of a detail in progress, or add the owner's own photo (fact check). | polish | `.../work-w375-tile1.png`
10. book | 375 and 820 | "Ask for a quote" wraps to two lines in the package and add-on rows; the add-on grid leaves a hole on desktop (5 items in 2 columns). | Put the price text on its own line in a fixed slot; use a 3-column add-on grid or a single column. | polish | `.../book-w375-tile1.png`, `.../book-w1280-tile1.png`
Also noted: services 1280 is text-only with a large empty right column (design); every price says "Ask for a quote" (fact check: owner to confirm whether prices can be shown).

---

## 2. boat-detailing (Saltline Hull Co.), 9 issues

1. index, services, work, book, golive | all widths | Footer "Sample site made by Gulfside Studio"; desktop nav "Go live". | Remove (cross-site 1). | serious | `.../boat-detailing/index-w1280-tile1.png`, `.../index-w375-tile3.png`
2. index | 375 and 1280 | Gallery intro: "Scroll the strip sideways. Before and after pairs of the owner's boats replace these once they are supplied." Placeholder wording for customers. | Delete the sentence; the strip needs real before/after pairs (fact check). | serious | `.../index-w375-tile2.png`, `.../index-w1280-tile2.png`
3. index | 1280 | Gallery captions read "Sea salt close-up, standing in for the crust left after a run offshore" and "Mud texture, standing in for the film along the waterline". Stand-in photos admitted to the customer. | Replace with real photos or remove the tile; delete the "standing in" captions. | serious | `.../index-w1280-tile2.png`
4. work | 375 and 820 | "Scrub the waterline" photo is a blurred brown texture, not a hull. "Buff the oxidation" photo is a blurred beige texture, unidentifiable. Off-topic for the step. | Replace with a real photo of that step, or drop the image for that step. | serious | `.../work-w375-tile1.png`, `.../work-w375-tile2.png`
5. index | 1280 | Gallery tiles start at different heights (staggered tops) with no clear reason. | Align tops or set a deliberate offset pattern. | polish | `.../index-w1280-tile2.png`
6. work | 375 | "Protect the gelcoat" reuses the hull photo already in the index strip; "Rinse off the salt" reuses the salt photo. | Use different photos per step. | polish | `.../work-w375-tile2.png`
7. services | 1280 | "Every marina sets its own rules for dock washing and wastewater... some dockside work is only possible at certain marinas." Rule-type claim not in the brief. | Reword to "We check the marina's rules before we book." | serious | `.../services-w1280-tile1.png`
8. golive | 375 | Internal checklist visible: "The base photo is a teak-rail yacht...", "Confirm the marine contractor, insurance and any county business tax receipt", "replace the stock ones". Also unsourced insurance/licence claim. | Remove from the public site (cross-site 2). | serious | `.../golive-w375-tile1.png`
9. golive | 375 and 1280 | "Website price: quoted on request." | Fact check only; no price is shown. | minor | `.../golive-w375-tile1.png`

---

## 3. boat-lift (Manatee Pass Lift & Dock), 12 issues

1. index | 375 and 1280 | Lift-type names run into their tag with no gap: "Cantilever liftSide-mounted arms", "Floating liftRises with the water", "Hoist repairYour frame stays". | Put the tag on its own line (display:block) or add a gap. | serious | `.../boat-lift/index-w375-tile1.png`, `.../index-w375-tile2.png`, `.../index-w1280-tile1.png`
2. index | 375 CTA | "Call(555) 555-0129": missing space in the button text. | Add the space. | serious | `.../index-w375-tile2.png`
3. index, services, work, book, golive | all | Footer "Sample site made by Gulfside Studio"; desktop nav "Make it live". | Remove (cross-site 1). | serious | `.../index-w1280-tile1.png`
4. index | 375 and 1280 | "Sample water level (illustrative, not live tide data)" widget and "Most common on canals" tag. Tide chart looks like live data to a customer. | Keep the chart out of the public site, or label clearly and remove "Most common" (fact check). | minor | `.../index-w375-tile1.png`
5. services | 375 | Intro: "Every visit starts with a lift check... If you go ahead with the repair, the check fee comes off the job." Fee claim not in brief. | Remove or confirm the fee with the owner; add to Ask list. | serious | `.../services-w375-tile1.png`
6. book | 375 and 1280 | "What the check costs... the check fee is credited." Same fee claim. | Same as 5. | serious | `.../book-w375-tile1.png`, `.../book-w1280-tile1.png`
7. services | 1280 | "Docks and seawalls... We help with the permit paperwork", tag "Permit help". Permit claim. | Remove the permit line; add to Ask list. | serious | `.../services-w1280-tile1.png`
8. services | 375 and 1280 | "Cables and pulleys replaced with the same rating as the original." Technical claim. | Reword to what the owner says is done (fact check). | serious | `.../services-w375-tile2.png`
9. work | 1280 | Photo duplicated: the wooden dock/sparkle photo appears twice, and the lower one is captioned "An old steel lift frame in the water" but shows wood pilings. | Use a different photo for the second spot and fix the caption. | serious | `.../work-w1280-tile1.png`, `.../work-w1280-tile2.png`
10. work | 1280 | Step list ends halfway down; the photo column runs much longer, leaving an empty bottom-left block. | Sticky steps or balance the two columns. | polish | `.../work-w1280-tile1.png`
11. work | 375 | Several photos are heavy sun-glare sparkle shots; they read as overlays. | Use a less glare-heavy image or lower exposure. | polish | `.../work-w375-tile1.png`
12. golive | 375 and 1280 | "Put this site to work", "Demo only. Nothing is charged and nothing is sent", plan prices "Quoted on request", "Starter / Standard / Full". Owner page visible. | Remove (cross-site 2). | serious | `.../golive-w375-tile1.png`, `.../golive-w1280-tile1.png`

---

## 4. carpet-grout-cleaning (Pelican Grove Floor Care), 11 issues

1. index, services, work, book, golive | all | Footer "Sample site made by Gulfside Studio"; nav and footer "Make it live". | Remove (cross-site 1). | serious | `.../carpet-grout-cleaning/index-w1280-tile1.png`, `.../work-w375-tile2.png`
2. services, work, book | all | No photos below the hero (only one before/after photo on index). Services and work are text-only. | Add real job photos (fact check: owner photos). | serious (design) | `.../services-w375-tile1.png`, `.../work-w1280-tile1.png`
3. services | 375 and 1280 | "Stone and terracotta get a pH-matched product"; "Pet-safe products are used on request"; "enzyme treatment for pet and heat-season odor". Product and safety claims. | Remove and add to Ask list. | serious | `.../services-w375-tile1.png`, `.../services-w1280-tile1.png`
4. work | 375 and 1280 | "Mon to Sat, 8 am to 6 pm. Text us any time." Hours not in brief. | Fact check against the profile; remove if not confirmed. | serious | `.../work-w375-tile2.png`, `.../work-w1280-tile1.png`
5. index | 1280 | Sealer swatches: the clear-sealer swatch has a glossy gradient band (fake shine); both swatch grids are cut off at the right edge. | Remove the gradient; end the grid cleanly. | polish | `.../index-w1280-tile1.png`
6. index | 375 | "Bathroom floor and grout" heading touches the paragraph under it. | Add 8-12px gap. | polish | `.../index-w375-tile2.png`
7. index, services | 375 and 1280 | "Drying time: Timing depends on the job", repeated, reads oddly ("Drying time Timing..."). | Reword the label. | polish | `.../index-w375-tile1.png`
8. golive | 375 | "Demo page. The checkout below is simulated... On the live version, the button opens Stripe's secure checkout." Demo copy visible. | Remove (cross-site 2). | serious | `.../golive-w375-tile1.png`
9. golive | 375 | "within 3 business days" and "Cancel the monthly plan any time; the site is yours to keep". Commercial terms not in brief. | Remove; add to Ask list. | serious | `.../golive-w375-tile1.png`
10. work | 1280 | Right half empty beside the timeline. | Add a photo or narrow the section. | polish | `.../work-w1280-tile1.png`
11. services | 1280 | Dividers under bullet lists end short of the table width. | Match widths. | polish | `.../services-w1280-tile1.png`

---

## 5. ceramic-coating (Gulf Glaze Coatings), 14 issues

1. all pages | 375 | Top bar: "M(enu)" button cut off at the right edge. | Fix header (cross-site 3). | serious | `.../ceramic-coating/index-w375-tile1.png`, `.../services-w375-tile1.png`, `.../work-w375-tile1.png`
2. index | 375, 820, 1280 | Hero photo overlay "Gloss meter, illustrative 86 GU" shows an invented gloss reading. | Remove the number and the overlay. | serious | `.../index-w375-tile1.png`, `.../index-w820-tile1.png`, `.../index-w1280-tile1.png`
3. index | 375 and 1280 | "How long each finish holds, roughly" bars rank Wax, Sealant, Ceramic coating; "Coating durability: given in the scope". Durability ranking not from brief. | Remove the bar chart and ranking; add to Ask list. | serious | `.../index-w375-tile2.png`, `.../index-w1280-tile1.png`
4. services | 375 | "Film brand and warranty named in the scope"; "Clear film... for stone chips and bug spots". Warranty and claim not in brief. | Remove warranty wording; add to Ask list. | serious | `.../services-w375-tile1.png`
5. index | 375 and 1280 | Layer diagram: the "Ceramic coating" bar has a glowing gradient band; teal gradient strip under the section reads as glare. | Flatten the gradient. | polish | `.../index-w375-tile2.png`, `.../index-w1280-tile1.png`
6. index | 375 and 1280 | "Get the scope in writing before any work starts." heading touches the paragraph under it. | Add gap. | polish | `.../index-w375-tile3.png`
7. services | 375 | Subtitle "Coating brand and cure time named in the scope" is cramped under the heading; "Quoted after the scope" repeated down the list. | Add spacing; vary the price line. | polish | `.../services-w375-tile1.png`
8. work | 375 | Highlighted step dot is on a different step from the others; "Step: correct" label is under the fixed bar. | Make the highlight a scroll state or remove it. | polish | `.../work-w375-tile1.png`
9. work | 1280 | Right half empty beside timeline. | Add a photo or narrow. | polish | `.../work-w1280-tile1.png`
10. book | 375 | "Prices and durations are filled in from the product sheet and the scope, not guessed here." Internal wording. | Reword for customers. | polish | `.../book-w375-tile1.png`
11. golive | 375 | "Make it live. This page is for the owner, not for customers"; "Replace the placeholders", "Swap the stock photos", "warranty terms". | Remove (cross-site 2). | serious | `.../golive-w375-tile1.png`
12. index, services, work, book | all | Footer "Sample site made by Gulfside Studio"; nav "Make it live". | Remove (cross-site 1). | serious | `.../index-w1280-tile1.png`
13. index | 820 | Hero photo is large and soft (upscaled droplets photo). | Use a sharper crop or smaller size. | polish | `.../index-w820-tile1.png`
14. index, footer | all | Footer hours "Mon to Sat, 8 am to 6 pm" not in brief. | Fact check (cross-site 6). | serious | `.../index-w375-tile3.png`

---

## 6. cuban-latin-cafe (La Ceiba Cafecito), 12 issues

1. index, visit | 375 and 1280 | "Hours at the window" card: no hours; only "Call for today's hours". Missing fact. | Ask owner for hours; do not invent. | serious | `.../cuban-latin-cafe/index-w375-tile2.png`, `.../visit-w375-tile1.png`, `.../index-w1280-tile2.png`
2. index, visit, menu | all | "Street address on request, Ybor City, Tampa." Address missing. | Ask owner for address. | serious | `.../index-w375-tile1.png`, `.../visit-w1280-tile1.png`
3. index, menu | all | "Allergen notice: ask at the window about nuts, dairy, eggs, gluten and pork." Allergen/safety statement not from brief. | Remove; add to Ask list. | serious | `.../index-w1280-tile1.png`, `.../menu-w375-tile2.png`
4. index | 375 | The tilted pastry decoration sits over the "Allergen notice" text on the board ("nuts, dairy" partly covered). Overlap. | Move the decoration off the text or put it behind the frame. | serious | `.../index-w375-tile2.png`
5. index | 375 and 1280 | "Ventanita hours" red sticker overlaps the arch photo's edge; tilt looks like a sticker stuck on. Decoration over board frame on desktop. | Keep inside the photo box. | polish | `.../index-w375-tile1.png`, `.../index-w1280-tile1.png`
6. index | 1280 | "Hours at the window" card is mostly empty below the one line. | Fill with address and hours (cross-site fact check) or shorten card. | serious (looks unfinished) | `.../index-w1280-tile2.png`
7. all | all | Every menu item says "Ask at the window"; no prices on any page. | Fact check: owner to say whether prices can be shown. | minor (design) | `.../menu-w1280-tile1.png`
8. index, menu, visit, work | all | Footer "Sample site made by Gulfside Studio"; nav "Make it live". | Remove (cross-site 1). | serious | `.../menu-w1280-tile1.png`
9. golive | 375 | "Demo page. The checkout below is simulated... Stripe's secure checkout"; "within 3 business days"; "Cancel the monthly plan any time". | Remove (cross-site 2) and commercial terms (Ask list). | serious | `.../golive-w375-tile1.png`
10. work | 375 | "Why a window" heading touches the paragraph above; "Sugar first, then the coffee" heading is tight. | Add spacing. | polish | `.../work-w375-tile1.png`
11. work | 375 | Blank cream band under the footer at the bottom of the page. | Remove empty space. | polish | `.../work-w375-tile2.png`, `.../index-w375-tile4.png`
12. index | 820 | Hero content hugs the left with empty right; photo arch small and centred below. Ragged. | Put the photo beside the text at 820. | polish | `.../index-w820-tile1.png`

---

## 7. fishing-charter (Keelhaul Light Charters), 13 issues

1. all pages | 375 | Top bar: logo "Keelhaul Light Charters" overlaps the phone "(239) 555-0163" in the header (text on text). Menu box touches the right edge. | Fix header (cross-site 3). | serious | `.../fishing-charter/index-w375-tile1.png`, `.../services-w375-tile1.png`, `.../book-w375-tile1.png`
2. all | all | Footer "Owner: make it live" and "Sample site made by Gulfside Studio"; nav "Make it live" on some pages. | Remove (cross-site 1). | serious | `.../index-w375-tile3.png`, `.../services-w375-tile2.png`
3. index | 375 | Seasonal feed chart: the month grid runs off the right edge (Jan, Feb cut; Dec clipped) with no visible scroll cue. | Make the chart fit (abbreviate months or stack by species). | serious | `.../index-w375-tile2.png`
4. index | 375, 820, 1280 | "When each fish is on the feed" Peak / Good / Slow grid and "A typical year... Check FWC for closed seasons and size limits" are invented bite data and a regulatory pointer. | Remove the grid and the FWC line; add to Ask list. | serious | `.../index-w375-tile2.png`, `.../index-w1280-tile2.png`, `.../index-w820-tile2.png`
5. index | 1280 | Large blank band (about 300px) between the timeline and the feed section; the timeline steps after the first are very faint until scrolled. | Remove space; keep step contrast high (see animation review). | serious (looks unfinished) | `.../index-w1280-tile1.png`, `.../index-w1280-tile2.png`
6. services, book | 375 and 1280 | "A fishing licence is needed by most anglers; passengers on a licensed for-hire trip may be exempt, so check FWC before you go." Licence and legal claim. | Remove; add to Ask list. | serious | `.../services-w375-tile2.png`, `.../book-w375-tile1.png`, `.../book-w1280-tile1.png`
7. services, book | all | "Weather rule", "Cancellation... before any payment is taken", "trip moves or is credited". Policy claims not in brief. | Remove or confirm with owner. | serious | `.../book-w1280-tile1.png`
8. work | 375 | "Nobody steps aboard until the safety brief is done"; life jacket line. Safety claim. | Remove; add to Ask list. | serious | `.../work-w375-tile1.png`
9. book | 375 | "Notes for the captain" textarea shows an extra empty box beneath the placeholder line (looks like two fields). | Fix textarea styling. | polish | `.../book-w375-tile1.png`
10. golive | 375 and 1280 | Internal pre-flight list visible to customers: "Captain's USCG licence number", "Current FWC size and bag limits", "Every item is a placeholder". | Remove (cross-site 2). | serious | `.../golive-w375-tile1.png`, `.../golive-w1280-tile1.png`
11. index | all | Hero date "Log for Thursday, December 10" is hard-coded text. | Make it a generated date or a fixed sentence. | polish | `.../index-w820-tile1.png`
12. services | 375 | Trip-type descriptions indent differently from headings. | Align. | polish | `.../services-w375-tile1.png`
13. work | 1280 | Long timeline with large photos; reads fine. Listed only so the fixer knows it was checked. | none | polish | `.../work-w1280-tile1.png`

---

## 8. generator-install (Lighthouse Point Generator Co.), 15 issues

1. all pages | 375 | Footer phone number hidden at phone width (three tel links are `display:none`), leaving "Call" with no number. A customer cannot read the number from the footer. Verified in the DOM. | Show the number at all widths (fix the CSS that hides the span). | serious | `.../generator-install/index-w375-tile3.png`, `.../generator-install/work-w375-tile1.png`
2. book | 375 | "Rather talk to someone? Call . Mon to Sat, 7 am to 6 pm." Phone number missing (same bug as 1). | Same fix. | serious | `.../book-w375-tile1.png`
3. services | 375 | Caption "Installed cost is written after the load calculation" squashed into a narrow column, one word per line. | Stack at phone width (cross-site 4). | serious | `.../services-w375-tile1.png`
4. services | 375 | "Installed cost: Quoted after the load calculat..." runs off the right edge (text clipped). | Let the value wrap. | serious | `.../services-w375-tile1.png`
5. services | 1280 | "Four things we will not do": carbon monoxide, "lineworker can be hurt", "unsafe for everyone on that line", "Exhaust is the danger". Safety claims not in brief. | Remove; add to Ask list. | serious | `.../services-w1280-tile1.png`, `.../services-w375-tile2.png`
6. index | 375 and 1280 | "Rough size" kW figures ("typical 3 to 4 kW running" etc) are performance numbers with no source. | Remove the kW ranges; keep the checkboxes (Ask list). | serious | `.../index-w375-tile2.png`, `.../index-w1280-tile1.png`
7. index | 375 and 820 | "Hurricane season June 1 to November 30" date claim. | Fact check. | minor | `.../index-w375-tile1.png`
8. book | 375 and 1280 | "Quote terms: Permit and license details are given in the written quote." Permit/licence claim. | Remove; Ask list. | serious | `.../book-w375-tile1.png`, `.../book-w1280-tile1.png`
9. golive | 375 | "I agree to the service terms and the refund policy: a full refund within 3 days of paying, half on days 4 to 7, none after 7 days." Invented refund guarantee. | Remove; Ask list. | serious | `.../golive-w375-tile1.png`
10. golive | all | "Demo page. The checkout below is simulated... Stripe"; "Quoted in writing" prices; "Put this site to work". | Remove (cross-site 2). | serious | `.../golive-w375-tile1.png`, `.../golive-w1280-tile1.png`
11. all | all | Footer "Sample site made by Gulfside Studio"; nav "Go live". | Remove (cross-site 1). | serious | `.../index-w1280-tile1.png`
12. index | 375 | Dashboard card: house photo fades into a gradient band; card partly under the fixed bar. | Remove the gradient band or make it flat. | polish | `.../index-w375-tile1.png`, `.../index-w820-tile1.png`
13. work | 375 | Load-list rows wrap ("Measured on the site visit" over 2-3 lines); "Circuits checked room by room" title wraps while the others do not. | Set row widths; shorten the value. | polish | `.../work-w375-tile1.png`, `.../work-w375-tile2.png`
14. work | 1280 | Left column empty below the heading while the checklist runs long. | Sticky heading or balance. | polish | `.../work-w1280-tile1.png`
15. index | 1280 | "What the install looks like" timeline leaves the right half empty. | Use the space (photo) or narrow. | polish | `.../index-w1280-tile2.png`

---

## 9. golf-cart (Fairway Cove Carts), 11 issues

1. all pages | 375 | Top bar: "Menu" button cut off at the right edge. | Fix header (cross-site 3). | serious | `.../golf-cart/index-w375-tile1.png`, `.../services-w375-tile1.png`, `.../book-w375-tile1.png`
2. index | 375 | "The service sheet" table: the "What is included" column is squashed to three-word lines, rows very tall. | Stack rows at phone width (cross-site 4). | serious | `.../index-w375-tile1.png`, `.../index-w375-tile2.png`
3. index | 375 | "Pay over time, or pay up front... Your lender sets the rate and term after you pick a cart." Lender/finance claim not in brief. | Remove; Ask list. | serious | `.../index-w375-tile1.png`, `.../index-w820-tile1.png`
4. index | 375 and 1280 | "Before you drive it on a public road... Find out which roads your city or county allows golf carts on... registration and insurance steps." Legal/ordinance guidance. | Remove; Ask list. | serious | `.../index-w375-tile1.png`, `.../index-w1280-tile1.png`
5. services | 1280 | "Florida law (Chapter 316, Florida Statutes) sets separate rules for golf carts on public roads" and ordinance lines. Statute citations. | Remove the citation and the rules block; Ask list. | serious | `.../services-w1280-tile1.png`
6. golive | 375 and 1280 | Owner checklist visible: "This page is for the shop owner", "Anything in brackets on the site is a placeholder", "Log each one in ../../shared/CREDITS.md" (raw file path shown to customers), "Check licences and insurance". | Remove (cross-site 2); never show file paths. | serious | `.../golive-w375-tile1.png`, `.../golive-w1280-tile1.png`
7. all | all | Nav "Make it live"; footer "Sample site made by Gulfside Studio". | Remove (cross-site 1). | serious | `.../work-w1280-tile1.png`
8. index | 375 | Seat-colour swatches (green, red, black, white) sit beside a yellow cart photo that matches none of them. | Use a photo in the chosen colour or drop the swatches. | polish | `.../index-w375-tile1.png`
9. services | 375 | "Batteries, undercarriage and sand" image is a plain sand close-up; no cart or battery shown. Off-topic. | Use a photo of the battery or undercarriage. | polish | `.../services-w375-tile1.png`
10. services | 375 and 1280 | Hero cart photo reused as the "New and used carts" image on the same page. | Use a different photo. | minor | `.../services-w375-tile1.png`
11. services | 1280 | Right half of the rules block empty. | Balance layout. | polish | `.../services-w1280-tile1.png`

---

## 10. hurricane-shutters (Keystone Storm Shutter Co.), 13 issues

1. index | 375 | Fixed yellow "Call (555) 555-0113" bar sits over the countdown ring ("June 1, 2027" partly covered) on the first screen. | Hide the fixed bar until scrolled past the hero, or move it. | serious | `.../hurricane-shutters/index-w375-tile1.png`
2. index | 375 | "Four ways to cover a window" table: row labels ("How it closes", "Best for", "What to plan for") squashed into a tiny narrow column, wrapping to two lines. | Stack at phone width (cross-site 4). | serious | `.../index-w375-tile1.png`, `.../index-w375-tile2.png`
3. index, services, work | all widths | "Hurricane season June 1 to November 30"; "Storm season opens June 1". Date claim not in brief. | Fact check (minor). | minor | `.../index-w375-tile1.png`
4. index, services, work | all | Regulatory and permit claims: "We file what the county asks for before install day", "Timing depends on the county", "product approval number goes on every quote", "Laminated glass rated for wind-borne debris". | Remove; Ask list. | serious | `.../index-w375-tile2.png`, `.../services-w375-tile2.png`, `.../work-w375-tile1.png`
5. work | 375 | Month strip shows Jul to Dec; Jan to Jun are off-screen with no cue; the Dec cell sits lower and taller. The fixed yellow bar covers the strip. | Fit the 12 months (abbreviate) or wrap. | serious | `.../work-w375-tile1.png`
6. book | 375 | Fixed yellow call bar covers the ZIP and "Best time" fields while typing. | Hide the bar on form pages or lift it. | serious | `.../book-w375-tile1.png`
7. book | 1280 | "The measure: Ask about the measure fee when you book." Fee claim not in brief. | Remove; Ask list. | serious | `.../book-w1280-tile1.png`
8. golive | 375 and 1280 | "This is an example site... these items need the owner's details", "Florida licence number and insurance certificate", "Miami-Dade NOA numbers". Owner page visible. | Remove (cross-site 2). | serious | `.../golive-w375-tile1.png`, `.../golive-w1280-tile1.png`
9. all | all | Nav "Make it live"; footer "Sample site made by Gulfside Studio". | Remove (cross-site 1). | serious | `.../golive-w1280-tile1.png`
10. services | 375 | Impact windows "The product approval number goes on every quote." Product approval claim. | Remove; Ask list. | serious | `.../services-w375-tile2.png`
11. services | 1280 | Impact windows row: "A frame that suits the new glass. The product approval number goes on every quote." Same claim. | Same. | serious | `.../services-w1280-tile1.png`
12. index | 375 and 820 | Countdown caption "The count uses the date on your device. The sweep is decoration and shows no weather." Looks like a sales gimmick; disclose or drop. | Keep or drop (minor). | minor | `.../index-w820-tile1.png`
13. index | 375 | Footer "Call for today's hours. Storm line: call the main number." Hours not given. | Fact check. | minor | `.../index-w375-tile3.png`

---

## 11. hvac (Sawgrass Air & Heat), 12 issues

1. index, book, work, services | all widths | Hours "Mon to Sat, 7 am to 7 pm. Emergency line 24/7." and "usually the same day" (callback). Hours and 24/7 line not in brief. | Fact check (cross-site 6). | serious | `.../hvac/index-w375-tile1.png`, `.../index-w1280-tile1.png`, `.../book-w375-tile1.png`
2. index | 375 and 1280 | Hero dial "Indoor, illustrative 94" with "Setpoint 72°F" is a made-up reading that drops as you scroll. Looks like live data. | Remove or replace with a static illustration with no number. | serious | `.../index-w375-tile1.png`, `.../index-w1280-tile1.png`
3. index | 375 and 1280 | "Florida runs the AC most of the year. A check before the hot months catches most of what a summer would break." Performance claim. | Remove the "catches most" claim; Ask list. | serious | `.../index-w375-tile2.png`, `.../index-w1280-tile1.png`
4. book | 375 | "Before you call, check this": "Smell gas... leave the house, then call the gas company or 911"; "switch the system off at the thermostat, keep away from the box". Safety instructions not from the business. | Remove or have the owner supply the wording; Ask list. | serious | `.../book-w375-tile1.png`, `.../book-w1280-tile1.png`
5. index, services | 375 | "Never open the electrical box or the air handler wiring yourself" and "Switch it off at the thermostat first if you smell burning" under "Not cooling". Safety guidance not from the business. | Same as 4. | serious | `.../index-w375-tile2.png`
6. index | 375 | Header brand truncated to "Sawgrass" (the full name is "Sawgrass Air & Heat" on desktop). | Let full name show or shorten consistently. | polish | `.../services-w375-tile1.png`, `.../index-w375-tile1.png`
7. book | 375 | Placeholder "Model sticker, what you tried, a ga..." is cut off in the textarea/input. | Shorter placeholder. | polish | `.../book-w375-tile1.png`
8. golive | 375 and 1280 | "Demo only. This button does not charge anyone. Checkout is connected when the business approves." Demo copy; primary "Start setup" button looks disabled (faded). | Remove (cross-site 2); make the button look enabled or remove it from public view. | serious | `.../golive-w375-tile1.png`
9. all | all | Nav "Make it live"; footer "Sample site made by Gulfside Studio". | Remove (cross-site 1). | serious | `.../index-w1280-tile1.png`
10. index | 375 | "AC repair" heading sits right under the photo caption with almost no gap. | Add spacing. | polish | `.../services-w375-tile1.png`
11. work | 375 | "The photo follows the step you are reading" but on phone the photo sits above all steps, so the promise does not work. | Reword or make the photo sticky on desktop only. | polish | `.../work-w375-tile1.png`, `.../work-w1280-tile1.png`
12. book | 375 | Textarea/input and dropdown labels fine; "Area code first." helper sits well. Listed as checked. | none | polish | `.../book-w375-tile1.png`

---

## Per-site count (issues listed above)

- auto-detailing: 10
- boat-detailing: 9
- boat-lift: 12
- carpet-grout-cleaning: 11
- ceramic-coating: 14
- cuban-latin-cafe: 12
- fishing-charter: 13
- generator-install: 15
- golf-cart: 11
- hurricane-shutters: 13
- hvac: 12

No site is "clean".

## Five most serious problems

1. Owner-only and demo content is public on all 11 sites: golive pages, "Make it live" nav/footer links, and "Sample site made by Gulfside Studio" in every footer. golf-cart and fishing-charter show raw file paths or internal checklists.
2. Invented or unsourced facts, including a made-up refund policy (generator-install golive), a fake gloss reading "86 GU" and durability ranking (ceramic-coating), invented bite-season data plus licence/FWC claims (fishing-charter), Florida statute citations and lender claims (golf-cart), allergen and missing hours/address (cuban-latin-cafe), and 24/7 and permit claims (hvac, hurricane-shutters, boat-lift).
3. Phone number missing at phone width on generator-install (footer shows "Call" with no number; booking card reads "Call ."), and "Call(555)" with no space on boat-lift.
4. Layout breaks at 375: header Menu clipped on auto-detailing, ceramic-coating and golf-cart; logo overlaps phone on fishing-charter; squashed table columns on generator-install, golf-cart and hurricane-shutters; lift-type names run together on boat-lift.
5. Overlaps and cut-offs: fixed yellow call bar covers the hurricane countdown, month strip and booking fields; pastry decoration covers allergen text on cuban-latin-cafe; feed chart cut off at the right edge on fishing-charter; generator-install services text clipped at the right edge.

## Fixes shared across sites (apply once)

- Remove "Sample site made by Gulfside Studio" from every footer and "Make it live"/"Go live"/"Owner" links from nav and footer.
- Remove golive pages from the published set (or keep them off every menu and out of the customer folder).
- Header at 360-420px: keep Call and Menu fixed width, let brand shrink.
- Tables: stack label above value below 480px.
- Show full phone number in every footer and contact card at all widths.
- Remove unsourced statements and add each to the handoff "Ask the client" list (see cross-site 6).

Screenshot folder: `/tmp/claude-0/s/300136095297/scratchpad/visA/`
