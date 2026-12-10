# Visual review B: 12 showcase sites

Scope: `showcase/work/<id>/` for junk-removal, marine-mechanic, mobile-mechanic, paver-sealing, plumbing, pool-cage-rescreening, pool-service, pressure-washing, roof-cleaning, soft-washing, vacation-rental-cleaning, window-tint. No site file was edited.

Method: each .html page served from `showcase/` and captured with Playwright at 375x812 (touch), 820x1180 (touch) and 1280x800. Pages scrolled in 400px steps with 120ms waits, then back to top, then fullPage screenshot. Tiles of about 1600px were cut with PIL; 1280 tiles were resized to 2/3 width. The "Back to all our sites" bar was ignored. Tile folder: `/tmp/claude-0/s/300136095297/scratchpad/visB/<site>/`, named `<page>-<width>-tN.png` (full pages as `<page>-<width>.png`).

Also run: a DOM overflow probe at 375px across all 12 index pages, a text scan for demo and placeholder wording, and a live viewport check of the pinned truck section on junk-removal (`junk-removal/vp-1280-y600.png`, `vp-1280-y1200.png`). Console and page errors: none on the final run. The first run used the wrong server root (shared assets 404'd) and was discarded.

Not checked in this pass (no brief supplied for this visual task): facts against a Google profile, the design-briefs row, the structure, audit-site and overlap scripts, animation frames, and the customer walk-through. The orchestrator asked for the visual review only.

Per-section pass/fail for this review:
- Layout and overflow at 375, 820 and 1280: FAIL on window-tint (Menu button and scale label clipped), vacation-rental-cleaning (overlapping timeline cards, squashed caption, clipped photo callout), and marine-mechanic (4px tag overflow). Broken functionality, not layout: soft-washing (empty finder on load) and paver-sealing (blank phone line).
- Broken or missing images: PASS (0 broken images on all 180 captures).
- Sideways scroll: PASS on the full-page captures; one 4px overflow each on window-tint and marine-mechanic at 375 (see below).
- Customer-visible placeholder, demo or file-path wording: FAIL on all 12 sites.
- Invented or inferred claims (warranty, refund, legal, licence, state rules): FAIL on plumbing, window-tint, vacation-rental-cleaning, pool-cage-rescreening (placeholder pricing), soft-washing and roof-cleaning (placeholder pricing).

---

## Problems, most serious first

### A. Shared across all 12 sites (serious)

1. Customer footer shows the build note, a raw file path, and fictional-business wording. Every site's footer (the `demoNote` value in each `site.js`) reads "Example site for a fictional business. Photos: Pexels and Unsplash (see ../../shared/CREDITS.md)." Some variants: marine-mechanic "Photos: Pexels (see ../../shared/CREDITS.md)"; junk-removal "Sample site made by Gulfside Studio"; pool-service "Photos: Unsplash." Tiles: `marine-mechanic/index-375-t3.png`, `plumbing/index-375-t4.png`, `pool-cage-rescreening/index-375-t3.png`, `pool-service/index-375-t5.png`, `vacation-rental-cleaning/index-375-t5.png`, `window-tint/index-375-t4.png`.
   Fix: in each site's `site.js`, empty the `demoNote` value (or drop the element) so no customer page shows "fictional", "example", "Photos:" or a `../../` path. Keep the credit list in `img/CREDITS.md` only.

2. Demo and placeholder notices in the booking and go-live copy. Visible on the customer pages:
   - "This form is a demo: it does not send anything" (pool-cage-rescreening `book.html`, `pool-service/book.html`, `mobile-mechanic/book.html` "Demo form: nothing is sent").
   - "This is a demo form. Nothing is sent and no card is taken." (vacation-rental-cleaning `book.html`, `vacation-rental-cleaning/book-375-t2.png`).
   - "Demo page. The checkout below is simulated" (plumbing `golive.html`, `plumbing/golive-375-t1.png`).
   - "Example page: the prices below are set per business before launch." (window-tint `golive.html`, `window-tint/golive-375-t1.png`).
   - "Set-up and monthly terms are placeholders for this demo" (pool-cage-rescreening `golive.html`, `pool-cage-rescreening/golive-375-t1.png`).
   - "Prices are placeholders until they are set" (soft-washing `golive.html`, `soft-washing/golive-375-t1.png`).
   - "Example site for a fictional business" on pool-service `golive.html`, `pool-service/golive-375-t1.png`.
   Fix: move these notes to the showcase chrome or delete them from the site copy. Where a price is not set, show "Quoted on request" (the wording already used elsewhere) instead of "placeholders".

3. Placeholder photo copy shown to customers:
   - window-tint `index.html` hero caption "Front side window at sunset. A stock photo, not a job of ours." (`window-tint/index-375-t1.png`).
   - window-tint `work.html` caption "Stock photo for the look of the job. Our own job photos go here once we have them." (`window-tint/work-375-t1.png`).
   - pool-cage-rescreening `work.html` captions "Stock photo from Unsplash, not one of our jobs." (`pool-cage-rescreening/work-375-t1.png`).
   - junk-removal `index.html` hero caption describes the photo as a placeholder for owner job photos (`junk-removal/index-375-t1.png`).
   Fix: replace with a plain, true caption about the work shown, or remove the caption; never mention stock, Unsplash or "our own photos go here". Use real trade photos credited in `img/CREDITS.md`.

4. Raw file path in customer copy: vacation-rental-cleaning "Photo sources are credited in ../../shared/CREDITS.md." (`vacation-rental-cleaning/index-375-t2.png`, `work-375-t2.png`). Same path appears in the footer on all sites (item 1).
   Fix: delete the sentence from the page; keep the credit in `img/CREDITS.md`.

5. Invented or inferred claims that must come out (and go to "Ask the client", per the rules):
   - plumbing `golive.html`: a refund policy "a full refund within 3 days of paying, half on days 4 to 7, none after 7 days" (`plumbing/golive-375-t1.png`, `golive-375-t2.png`, `golive-1280-t1.png`). Remove; ask the client for their policy.
   - plumbing `work.html`: "Parts covered by a repair warranty" (`plumbing/work-820-t3.png`). Remove.
   - plumbing `services.html`: "Permit and inspection handled where the work needs one." (`plumbing/services-375-t2.png`, `services-820-t1.png`). Remove; ask.
   - window-tint `services.html`: "The film maker's warranty, and ours on the install" (`work-375-t3.png`), "Warranty term: set by the film maker" (`services-820-t2.png`), and "does not interfere with phone or radio signal" (`services-1280-t1.png`). Remove; ask.
   - window-tint `index.html` footer link "Florida light limits" (targets `services.html`) and the spec-sheet text "The figure the side-window rules are about" (`window-tint/index-820-t2.png`, `index-1280-t2.png`). Rename the link to "Shade guide" and reword the sentence to "Light in is on the film maker's spec sheet." Remove the state-rule implication.
   - vacation-rental-cleaning `golive.html`: "Licence or registration: the state vacation rental registration number, added before launch." (`vacation-rental-cleaning/golive-375-t1.png`, `golive-820-t1.png`). Remove the state-registration line; ask the client.
   - mobile-mechanic `services.html`: "If a quote is turned down, you pay only for the call-out and any test we ran." (`mobile-mechanic/services-820-t1.png`). Policy not in the brief; remove or ask.

### B. Broken or unusable (serious)

6. soft-washing `services.html`: the finder panel is empty on load. `surfaces.js` defines `show()` but never calls it, so "Plants", "Cleaner", "Watch for" and "Rinse" show with no text until a tab is tapped. Tiles `soft-washing/services-375-t1.png`, `services-1280-t1.png`.
   Fix: add `show('stucco');` after the `tabs.forEach(...)` line at the end of `surfaces.js`.

7. paver-sealing `book.html`: the "Rather talk to someone?" phone line is empty ("Call . Mon to Sat"). `site.js` line 57 fills only `[data-call]`, while `book.html` line 41 uses `data-call` but the mobile copy uses `data-call-foot`. Tile `paver-sealing/book-375-t1.png`.
   Fix: in `site.js` line 57, change the selector to `[data-call], [data-call-foot]` (or set the text on `data-call-foot` as well).

8. window-tint, all pages at 375: the masthead "Menu" button runs past the right edge of the viewport (DOM right edge 379px at a 375px viewport). Tiles `window-tint/index-375-t1.png`, `services-375-t1.png`, `work-375-t1.png`, `book-375-t1.png`.
   Fix: shrink the masthead gap or the "Book a tint" padding at phone width, or let the logo name truncate, so the Menu button sits inside 375px.

9. window-tint `index.html`, shade scale at 375: the "5% light in" tag is clipped at the left edge of the screen (`window-tint/index-375-t2.png`). At 820 and 1280 the same tag overlaps the "5%" tick label (`index-820-t2.png`, `index-1280-t2.png`).
   Fix: clamp the tag's left position to the bar's bounds (for example `max(0%, min(100% - tagwidth, ...))`), and offset the tick label below the tag at narrow widths.

10. vacation-rental-cleaning `services.html`, 375: the table caption "Rate sheet. Scope on the left, rate on the right." sits in a narrow column, one word per line (`vacation-rental-cleaning/services-375-t1.png`). This is the same squashed-caption fault as the lawn-care example.
    Fix: give the caption full width (remove the narrow max-width or column on the caption element) on phone.

11. vacation-rental-cleaning `index.html`, 820: the timeline cards overlap each other, and the "Checkout" card's text is cut under the "Sand and floors" card (`vacation-rental-cleaning/index-820-t2.png`).
    Fix: at 640–1023px, use the stacked timeline (one column) or reduce card width so neighbouring cards never overlap.

12. vacation-rental-cleaning `work.html`, 375: the callout "Window and blind checked" is clipped at the photo's left edge and reads "Vindow" (`vacation-rental-cleaning/work-375-t1.png`).
    Fix: clamp callout positions inside the photo box at phone width (for example, move the callout's dot and label right by a fixed inset).

13. marine-mechanic `index.html`: the "Service tag" card runs 4px past the phone width (DOM right edge 379px). Tile `marine-mechanic/index-375-t2.png`, tag region.
    Fix: give the tag `max-width:100%` and `box-sizing:border-box` on phone.

14. pool-service `index.html` and `work.html`, phone: ruled background lines from the sample-visit card run through the "Tuesday, sample visit" heading and the first rows (`pool-service/work-375-t1.png`, `work-375-t2.png`).
    Fix: move the ruled background so it sits only under the list rows, not under the heading.

### C. Design and polish (minor unless stated)

15. junk-removal `index.html`, 820: the "3/4 nearly full" label sits on the top edge of the truck photo (`junk-removal/index-820-t1.png`). Fix: move the label inside the photo with padding.

16. junk-removal desktop home: the large gap between hero and "Price by load" in the full-page capture is the GSAP pin spacer, not a bug. Checked live in `junk-removal/vp-1280-y600.png` and `vp-1280-y1200.png`: the truck fills correctly. Not a defect; no change.

17. mobile-mechanic `index.html`, 820 and 1280: the van icon is tilted at rest in the static capture (`mobile-mechanic/index-820-t1.png`, `index-1280-t1.png`). Check the rest pose in the animation pass; a resting van should be level.

18. mobile-mechanic `golive.html`: the price card label "One-time setup" wraps so "a" and "month" sit alone on lines (`mobile-mechanic/golive-375-t1.png`). Fix: widen the price column or reduce the price size at phone width.

19. mobile-mechanic `book.html`, 375: the bottom action bar sits directly on the showcase "Back to all our sites" bar, with no gap (`mobile-mechanic/book-375-t1.png`). Showcase chrome interaction, minor.

20. mobile-mechanic `work.html`, 375: the two photos above the cards are different heights, so the row looks ragged (`mobile-mechanic/work-375-t2.png`). Fix: give both photos the same aspect ratio and `object-fit: cover`.

21. plumbing `index.html`, 375: the "Before we arrive" checkboxes sit at different heights from their labels (labels wrap to 2 lines while the box is top-aligned). Minor (`plumbing/index-375-t2.png`).

22. pool-service `services.html`, 375: "Included in each visit" table has very narrow columns; the first column labels wrap to four lines (`pool-service/services-375-t1.png`). Fix: stack the plan columns as cards on phone, or widen the first column.

23. window-tint `services.html`, 375: the "Choosing a shade" heading touches its paragraph with no gap (`window-tint/services-375-t1.png`); the same tight gap appears under "Three kinds of film" (`services-820-t1.png`). Fix: add margin below the section headings.

24. window-tint `index.html`, 375: the hero photo caption sits on a tan band that is clipped by the back bar in the capture (`window-tint/index-375-t1.png`). Showcase chrome; minor.

25. pool-cage-rescreening `index.html`: diagram captions "Drawn for this page, not a photo of a job." are customer-facing meta notes (`pool-cage-rescreening/index-820-t2.png`). Minor wording. Fix: caption as "Diagram of a bay" and move the note to the footer or delete.

26. vacation-rental-cleaning `index.html`: the "Sample report" photos are stock images labelled "Stock photos for layout only" (`vacation-rental-cleaning/index-375-t2.png`). The label is honest but the section is the product; replace with the owner's real turnover photos once supplied. Ask the client.

27. Roof-cleaning: the owner checklist and demo-form wording are visible on the customer pages (see item 2). The before/after pair noted in the brief's examples was not verified in this pass.

28. Blank or tall spacers: none beyond the expected gaps at the top of several pages.

---

## Per-site count

Counts are of real issues (serious or minor). Items that are shared across sites are counted once per site they appear on.

- junk-removal: 3 (items 1, 3, 15)
- marine-mechanic: 2 (items 1, 13)
- mobile-mechanic: 5 (items 2, 5 policy line, 17, 18, 20)
- paver-sealing: 2 (items 2, 7)
- plumbing: 6 (items 1, 2, 5 refund, 5 warranty, 5 permit, 21)
- pool-cage-rescreening: 5 (items 1, 2, 3, 25)
- pool-service: 4 (items 1, 2, 14, 22)
- pressure-washing: 2 (items 1, 2)
- roof-cleaning: 2 (items 1, 2)
- soft-washing: 3 (items 2, 6, golive placeholder pricing under item 2)
- vacation-rental-cleaning: 8 (items 1, 4, 5 licence line, 10, 11, 12, 26, and the demo-form note under item 2)
- window-tint: 9 (items 1, 2, 3, 5 warranty and Florida links, 8, 9, 23, 24)

Every site has at least one serious issue, so none is "clean".

## Screenshot paths

- Full pages: `/tmp/claude-0/s/300136095297/scratchpad/visB/<site>/<page>-<375|820|1280>.png`
- Tiles: `/tmp/claude-0/s/300136095297/scratchpad/visB/<site>/<page>-<width>-tN.png`
- Live viewport checks: `/tmp/claude-0/s/300136095297/scratchpad/visB/junk-removal/vp-1280-y600.png`, `vp-1280-y1200.png`
- Capture logs with per-page heights, broken-image and error lists: `/tmp/claude-0/s/300136095297/scratchpad/visB/run1.json`, `run2.json`, `run3.json`

## One line per site

- junk-removal: 3 issues
- marine-mechanic: 2 issues
- mobile-mechanic: 6 issues
- paver-sealing: 2 issues
- plumbing: 6 issues
- pool-cage-rescreening: 5 issues
- pool-service: 4 issues
- pressure-washing: 2 issues
- roof-cleaning: 2 issues
- soft-washing: 3 issues
- vacation-rental-cleaning: 8 issues
- window-tint: 9 issues
