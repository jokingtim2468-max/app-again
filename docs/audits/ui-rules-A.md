# UI rules audit, group A (12 example sites)

Date: 2026-12-09. Auditor: measurement pass (Playwright + source read). No site file was edited.

Sites: auto-detailing, boat-detailing, boat-lift, carpet-grout-cleaning, ceramic-coating, cuban-latin-cafe, fishing-charter, generator-install, golf-cart, hurricane-shutters, hvac, junk-removal.

## How this was measured

- Every .html page of each site was loaded from file:// at 375x812 (touch, mobile) and 1280x800, 1.5 s after load.
- Raw numbers: `/tmp/claude-0/s/300136095297/scratchpad/uiA/measure.json` (per site, per page, per width). Scripts are in the same folder (`measure.js`, `summ2.js`, `forms.js`, `good.js`).
- Form probes: empty submit, a bad phone ("12"), then a fill of every text field (`good.js`). Results in `forms.json` and `good.out` in the same folder.
- Screenshot: `/tmp/claude-0/s/300136095297/scratchpad/uiA/fish_desk.png` (fishing-charter hero, desktop, used to check a contrast false positive). No other screenshots were taken.
- Not done: frame-by-frame animation stepping (kept to source reads, per the brief's "do not take many screenshots"), keyboard-only pass, pressed-state check on buttons, and a full success-state check for hurricane-shutters (its success text is in markup, `Got it, <name>`, but the probe did not trigger it).
- Contrast is approximate: the probe skips text placed over photos. Hero text on fishing-charter and junk-removal was flagged by the probe; the fishing hero was checked visually and is legible, so those hits are treated as false positives.
- Pages were loaded from file://. One console error (fishing-charter, Playfair italic font blocked by CORS on file://) may not occur over http. Re-check over http before calling it a bug.

## Checks that pass on all 12 sites

- rule 10: body text is 16px or more on every site (16 to 18.4px). Small text (13 to 15px: captions, "fine print", table headers) is listed per site below.
- rule 9: no `target=_blank` links, logo goes to index.html on every site, nav sits behind a "Menu" button of 44px or more (except where noted).
- rule 11: no page-load pop-ups or modals found; no horizontal scroll at either width; layout shift (CLS) under 0.06 at both widths on every page (highest: ceramic-coating work.html desktop 0.051).
- rule 7: every booking form has `type=tel` on the phone field, `type=email` on email, `autocomplete` on name/phone/email/zip, and a visible label above each field (no placeholder-only fields). Typed values are kept after an error (checked on all forms).
- rule 8: every form gives a visible response after submit (the success text is a demo message such as "Request received" or "REQUEST SENT.", not a real send; the demo wording is itself listed under rule 13).
- Zoom is allowed on all sites (viewport meta has no `maximum-scale`).
- rule 2: a `tel:` link exists on every site (the call links are listed per site below for the first screen).

## Problems that affect all 12 sites

- rule 7, serious: no site checks the phone format. Phone "12" is accepted on every booking form and no message appears about the phone. Fix in each site's `site.js` (the form submit handler): add a check such as `/\d{10}/` on the digits of the phone field and show "Add a 10-digit phone number" next to the field (use the existing `.err`/status element pattern used for the other messages).
- rule 13, serious: "Demo" wording is visible on customer pages on every site: page footers (`demoNote`), booking-page notes, success panels. This is intended for the demo, but it must come out before any site goes live. Listed per site below.
- rule 5, minor: no site shows a real rating, review count or guarantee line beside the main button. The brief for each business must supply the real figures. Do not invent them. Where none exist, a line such as "Written quote before any work starts" (already on hvac and golf-cart) is the fallback.
- rule 2, minor: no site links an address to a map (no `maps` link on any page). Street addresses are missing from all 12 sites, showing only a service area. If the brief gives an address, add it with `https://www.google.com/maps/search/?api=1&query=<address>`.

---

## auto-detailing (Sawgrass Shine Auto Detail)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 2 | On a 375px phone the first screen has no call button. The header `.tel` link is hidden on phone, and the "Call" ghost button in the hero row is below the fold (first visible call link at about y 3064 on index.html). A customer who wants to call cannot do it from the first screen. | In `index.html`, show a `tel:+18135550147` link in the header on phone (remove the phone-hide rule for the header tel in `style.css`), or move the existing ghost "Call" button in the hero row (`index.html` line ~69) above the fold. | serious |
| 6 | Every price says "Quoted on request" (index.html line 46 table row "Price", and the packages). No prices shown, so the customer has no idea of cost. | Put the owner's real prices from the brief into the price row in `index.html` (table around line 46) and in `services.html`. If the brief has no prices, leave the text but add the included items next to each package. | serious |
| 10 | "No" and "Not included" cells in the comparison table are grey (`rgb(92,92,102)`) on near-black (`rgb(11,11,12)`): 2.98:1, below AA 4.5:1. The text carries meaning, so it matters. | In `style.css`, change the colour of the table cells that hold "No" / "Not included" (the `td` in the spec table) to `#8e8e9a` (about 5.9:1 on `#0b0b0c`). | serious |
| 5 | No rating or review count beside "Book a detail" or "Send booking request". | Add the real rating and review count from the brief next to the hero button in `index.html`. Do not invent a number. | minor |
| 7 | The phone field accepts "12" and no message appears about it. | Phone check in `site.js` (see the all-sites note). | minor |
| 10 | Form labels at 15px (`book.html`, `LABEL` elements) and spec-table headings at 13 to 14px. | In `style.css` set the label and `th` font sizes to at least 16px and 14px respectively. | minor |
| 11 | Two images (`img/wash-rear.jpg`) have no `width`/`height` attributes on `index.html`. Causes layout shift when loaded. | Add `width` and `height` attributes matching the file's pixel size to those `<img>` tags. | minor |
| 13 | `book.html` line 65: visible "This is a demo form. Nothing is sent." | Remove the line before go-live, or hide it with a `demo` class that is off on the live site. | minor |

Call links on the first screen: none (see rule 2). Hero CTA "Book a detail" at y 655, visible. Tap targets: all 44px or larger.

Summary: 3 serious, 5 minor. Main gap: no phone in the first screen; prices read "on request".

---

## boat-detailing (Saltline Hull Co.)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 13 | `index.html` line 25-26, visible caption under the hero photo: "Placeholder photo. The owner's own boat goes here before this goes live." This is placeholder copy on the customer page. | Delete the `<figcaption>` (line 26), and replace `img/hero.jpg` with the owner's own boat photo from the brief, or with a credited stock photo listed in `img/CREDITS.md`. | serious |
| 2 | On a 375px phone the first screen shows the name and the Menu button only. The first call link is at about y 3972 on index.html. | Add a `tel:+12395550163` link in the header (the `header` markup in `index.html`) and make sure it is visible at phone width in `style.css`. | serious |
| 6 | Every package shows "Quoted on request" (`index.html` lines 38, 48, 58, and in `services.html`). | Put the owner's real prices from the brief in the `.from` paragraphs (`index.html` lines 38, 48, 58). If none, say what each package includes next to the price line. | serious |
| 13 | `book.html` line 45: "This demo sends nothing. A real request would reach the office..." is visible in the success panel. | Remove the sentence or move it behind a demo flag. | minor |
| 5 | No rating or review count near the main button. | Add real figures from the brief beside "Book a detail" (`index.html` line ~40). | minor |
| 1 | On `book.html` the submit button "Send request" is at y 1287 on phone, below the fold. The form itself begins above the fold, so this is minor. | Optional: add a short line of text above the form that names what happens next. | minor |
| 10 | Small type: `.fine` paragraphs at 14px. | In `style.css` set `.fine` to 15px minimum. | minor |

Summary: 3 serious, 4 minor. The placeholder caption on the home page is the worst item on this site.

---

## boat-lift (Manatee Pass Lift & Dock)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 2 | First screen on phone has the name and Menu only. First call link at y 3417 (index.html). | Add `tel:5555550129` in the header on phone (`index.html` header markup and `style.css`). | serious |
| 6 | "The check is quoted on request" on index and book pages. No price shown. | Show the check price from the brief, or the fee and credit rule, with a number. | serious |
| 10 | Labels at 15.04px (`book.html`), captions 13.4 to 14.4px (`services.html`, `work.html`, `index.html` `.kind-tag`, `.when`). | In `style.css` set captions and `.kind-tag`/`.when` to at least 15px and labels to 16px. | minor |
| 11 | Images with no `width`/`height`: 1 on `services.html`, 3 on `work.html`. | Add `width` and `height` attributes to those `<img>` tags. | minor |
| 3 | "Set it above the tide" CTA sits at y 814 on phone, just below the fold. | Move the tide-chart intro above the hero button, or reduce hero height in `style.css`. | minor |
| 5 | No rating or review count near the main button. | Add real figures from the brief beside "Book a lift check". | minor |
| animation (rule 5 of the animation rules) | `tide.js` starts the bunk marker at 20% ("Under the water line") and only tweens to 84% when motion is on. With reduced motion the visitor sees the start state, not the finished "Clear" state. | In `tide.js`, change `setBunk(20);` to `setBunk(reduce ? 84 : 20);`. | minor |

Summary: 2 serious, 5 minor. Phone call and the price are the two gaps.

---

## carpet-grout-cleaning (Pelican Grove Floor Care)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 13 | "Example site for a fictional business." is in the `<meta name="description">` of `index.html` (line 3), `services.html` (line 3), `work.html` (line 3), `book.html` (line 3). This text shows up in search results. | Delete the sentence from each meta description. Remove the matching footer line too (`demo-note` in `book.html` line 51 and `index.html` footer). | serious |
| 6 | "Quoted on request" for price per room, per square foot and per bathroom (`index.html` lines 20, 57, 65, 77). No figures. | Put the owner's real prices from the brief in the `.price` `<b>` elements. If none, state the basis (for example, "per room, quoted before we start") and what is included. | serious |
| 3 | Header "Pelican Grove" link is 106x40, "Call" 58x40, "Menu" 67x40. Nav and service links in the body are 40px tall. Below the 44px minimum. | In `style.css` set `.top a`, `.top button` and the service-list links to `min-height:44px`. | minor |
| 10 | Small type: `dt` 13.44px on `services.html` (18 items), price lines 14.72px, figcaption 14.4px. | In `style.css` set `dt`, `.price`, `figcaption` to 16px minimum. | minor |
| 11 | Two images with no `width`/`height` on `index.html`. | Add `width` and `height` to those `<img>` tags. | minor |
| 2 | No address and no maps link. Only "Serving Largo, Dunedin..." text. | Add the business address from the brief with a maps link, if the brief has one. | minor |
| 13 | `book.html` line 37: visible "Demo only. Nothing is sent from this page." | Remove before go-live. | minor |
| 1 | `book.html`: primary "Request my visit" is at y 1251 on phone (below the fold). Form fields start above. | Optional: add a sticky "Request my visit" bar at the bottom on phone, or leave as is. | minor |
| 5 | No rating or review count near the main button. | Add real figures from the brief beside "Book a visit" on `index.html` (line ~15). | minor |

Summary: 2 serious, 6 minor. Meta-description demo text and the "Quoted on request" price lines are the big items.

---

## ceramic-coating (Gulf Glaze Coatings)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 2 | The header call link (`.top .tel`, `index.html` line 21) is hidden at widths up to 1180px (`style.css` line 57: `.top .tel,.top .quote{display:none}`). First visible call on phone is at about y 3306. | In `style.css` line 57 remove `.top .tel` from the hide rule, or add a visible "Call" button in the first screen of `index.html`. | serious |
| 13 | `work.html` line 43: visible "Until then, the photos on this demo are stock, not jobs." A customer will read this as a fake gallery. | Delete the sentence, and replace the stock photos with the owner's real job photos from the brief, credited in `img/CREDITS.md`. | serious |
| 3 | Header brand link 172x40, footer links 335x40 high. Below 44px. | In `style.css` give `.top a` and the footer links `min-height:44px`. | minor |
| 10 | Body text at 16px; small "fine" lines at 13px. | Raise `.fine` to 15px minimum. | minor |
| 5 | No rating or review count near "Book a consult". | Add real figures from the brief. | minor |
| 6 | No prices on the page. The booking page says the scope is in writing. | Check the brief. If the brief has prices, add them to `services.html`. If not, say what the scope includes. | minor |
| 11 | CLS 0.051 on `work.html` at desktop width (under 0.1, passes). | No change required. | minor |

Summary: 2 serious, 4 minor. Phone call is hidden by CSS, and the stock-photo sentence must go.

---

## cuban-latin-cafe (La Ceiba Cafecito)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 2 | "Find us": "Street address on request, Ybor City, Tampa" (`index.html` line ~131). No address and no maps link. Customers cannot get directions. | Add the street address from the brief, linked to `https://www.google.com/maps/search/?api=1&query=<address>`, in the "Find us" block on `index.html` and `visit.html`. | serious |
| 2 | Hours read "Call for today's hours" (`index.html` lines 62 and 125; `site.js` line 7). Hours are not plain text. | Put the hours from the brief as plain text in `index.html` (`data-biz="hours"`) and in `site.js` line 7. If the brief has no hours, keep the "call" wording and say so in the report. | serious |
| 13 | Footer demo note on every page: "Example site for a fictional business. Photos: Pexels and Unsplash..." (`index.html` line 146, `menu.html` 96, `visit.html` 61, `work.html` 52). | Remove the sentence before go-live. Keep the photo credits in `img/CREDITS.md`. | serious |
| 10 | `golive.html` checkout option sticker and checkbox are 40x40 (below 44). | In `style.css` set the checkbox hit area to 44px. | minor |
| 1 | The primary "Pedir ahora" on `index.html` goes to `visit.html#call` and the page has no direct phone link above the fold. The phone link is at y 4820. | Make "Pedir ahora" a `tel:5555550121` link on phone, or keep it and add the number in the header. | minor |
| 12 | Spanish and English both used. Consistent, not a problem. | No change. | minor |

Summary: 3 serious, 3 minor. No map link and "call for hours" leave a visitor with no way to find the window.

---

## fishing-charter (Keelhaul Light Charters)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 6 | "Rates and boat details: on request" on the home hero (`index.html` line 21). `services.html` line 3 meta says "Rates on request." Line 12: "Ask for the current rate when you book." No figure anywhere. | Put the rate schedule from the brief into `services.html` (the "Rates" page) and show the starting rate in the hero line on `index.html` line 21. If the brief has no rates, state what is charged per trip type with the source. | serious |
| 2 | First screen on phone has the name and Menu only. First call link at about y 4254 on `index.html`. `book.html` has no phone link at all. | Add `tel:+12395550163` to the header on `index.html`, and to the `book.html` form intro. | serious |
| 13 | `index.html` line 56: visible "A sample year for the demo. Replace it with the captain's own logbook before you publish." | Delete the sentence. Replace the sample table with the captain's real logbook from the brief, or remove the table until it is real. | serious |
| 13 | "Closed seasons and size limits come from FWC" (`index.html` line 56). This is a regulatory claim not in the brief. | Check with the owner, or remove the claim. | minor |
| 1 | Hero has "Read a day on the water" (orange, primary) beside "Book a date" (outline). The main action is booking, but the primary button is the reading link. | In `index.html` hero, swap the classes so "Book a date" is `.btn` and "Read a day on the water" is `.btn quiet`. | minor |
| 13 | `book.html` line 12: visible "This is a demo form. It does not send anything." | Remove before go-live. | minor |
| 11 | Console error: Playfair italic font "blocked by CORS" and a preload warning. Only seen on file://. | Re-check over http. If it shows over http too, fix the `<link rel=preload>` crossorigin attribute in `index.html` `<head>`. | minor |
| 10 | Probe flagged 13 contrast hits on the hero text ("Florida", "Log for Wednesday..."). The hero is photo-backed and the text is legible in the screenshot. | Not a failure. No change. | minor |

Summary: 3 serious, 4 minor. No rates and no phone on the booking page are the big items.

---

## generator-install (Lighthouse Point Generator Co.)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 13 | `index.html` line 3 meta: "Example site for a fictional Florida generator installer." `book.html` line 3: "Demo form: nothing is sent." Both show in search. | Delete both sentences from the meta descriptions. | serious |
| 13 | `book.html` line 13 and 42, `golive.html` line 20: visible "Demo form: nothing is sent" and "Demo page. The checkout below is simulated". | Remove before go-live. | minor |
| 13 | `index.html` line 23: "Demo reading" label on the power-status panel, contrast 4.49:1 (just under 4.5). | Keep the label but make it 4.5:1 or more: set its colour to `#8f9aa6` in `style.css`. | minor |
| 3 | "Home" logo link is 43x44 px (1 px short). | In `style.css` set the logo `min-width:44px`. | minor |
| 7 | Phone field accepts "12" (no format check). | See the all-sites note. | minor |
| 5 | No rating or review count near "Size my generator" or "Request my quote". | Add real figures from the brief. | minor |

Summary: 1 serious, 5 minor. Main CTA "Size my generator" sits at y 464 on phone: fine. Meta description demo text is the item to fix first.

---

## golf-cart (Fairway Cove Carts)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 2 | First screen on phone has the name, the Menu button and "Book a visit". First call link at about y 3901 on `index.html`. | Add a visible-on-phone `tel:5555550139` link to the header markup in `index.html` and `style.css`. | serious |
| 6 | `index.html` line 76: "Prices are set from the shop's current list." No list appears on the page. | Put the price list from the brief on `services.html`. If the brief has none, state what the quote includes. | serious |
| 13 | `book.html` line 72: visible `demoNote` (set by `data-biz="demoNote"`). Content is from the demo fill. | Check the `demoNote` value in `site.js` and remove the line before go-live. | minor |
| 7 | Name, phone and ZIP are not marked required (book.html). A customer can submit with no contact details; the success text still appears. | Add `required` to name and phone in `book.html`. | minor |
| 5 | No rating or review count near "Book a visit". | Add real figures from the brief. | minor |

Summary: 2 serious, 3 minor. Phone is not reachable from the first screen; no price list.

---

## hurricane-shutters (Keystone Storm Shutter Co.)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 1 | Phone first screen shows "Call (555) 555-0113" (good), but the hero's main "Book a measure" is at y 896, below the fold (812). | Move "Book a measure" up in `index.html` hero, or make the Call button the primary and "Book a measure" the secondary. | minor |
| 13 | `book.html` line 38 (success panel): "In this demo nothing was sent." | Remove before go-live. | minor |
| 3 | Radar sweep (`style.css`, `@keyframes sweep`, 5s infinite) keeps running when the panel is off-screen. Not a vehicle; no motion error. | Pause it with an IntersectionObserver on the panel (`home.js`). | minor |
| 11 | CLS 0.041 on `index.html` at desktop width (under 0.1, passes). | No change. | minor |
| 5 | No rating or review count near the main button. | Add real figures from the brief. | minor |

Summary: 0 serious, 5 minor. Call button is above the fold and works. Form good path not confirmed in the probe (success text is in markup).

---

## hvac (Sawgrass Air & Heat)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 13 | Footer on every page: "Demo site for Sawgrass Air & Heat, a fictional business. Sample content, not live until approved. Photos: Unsplash, see img/CREDITS.md." | Remove the sentence from the footer in each page's markup before go-live. Keep the photo credit line only in `img/CREDITS.md`. | serious |
| 13 | `book.html` line 13: "This form is a demo: it does not send anything." | Remove before go-live. | minor |
| 6 | "Priced in writing before work starts" (lines 72, 81) and no figures. | Add the service-call fee or price range from the brief if one exists. | minor |
| 7 | Phone field accepts "12". | See the all-sites note. | minor |
| 8 | `book.html` success message has no `role="status"` or `aria-live`; screen readers do not hear it. | Add `role="status"` to the success panel on `book.html`. | minor |
| 5 | No rating or review count near "Book a visit". | Add real figures from the brief. | minor |

Summary: 1 serious, 5 minor. Phone is reachable on the first screen; the footer "fictional business" line must go.

---

## junk-removal (Seagrape Haul & Clear)

| rule | what's wrong | exact fix | severity |
|---|---|---|---|
| 1 | Hero "Get a quote" (`index.html` line 18) sits at y 811 to 863 on a 812px phone. Only one pixel is above the fold. The main action is effectively below the fold. | In `style.css` reduce the hero's top padding or the headline size on phone so "Get a quote" ends above 812px, or move the button above the headline. | serious |
| 6 | No prices or price basis on the page. The success text says "the price by truck load" but the figure is not shown. `motion.js` line 6 comment says "prices stay placeholders". | Show the price per truck load from the brief in `index.html` (near the truck section) and `services.html`. | serious |
| 10 | Golive primary "Continue to secure checkout" is `rgb(111,106,92)` on `rgb(215,207,189)` (3.48:1). Button text below AA. | In `golive.html` / `style.css`, darken the button text to `#4a463c` (about 6:1) or lighten the background. | serious |
| 13 | `book.html` line 22: "Four lines and a note. Nothing is sent in this demo." | Remove before go-live. | minor |
| 10 | Thirteen decorative collage images have `alt=""` (correct for decoration). The readout "1/4" and "Full" is the only info, and it is exposed through `aria-valuetext`. | No change required. | minor |
| 5 | No rating or review count near "Get a quote". | Add real figures from the brief. | minor |
| 1 | Main collage section scrolls with the truck; desktop pinned hero works. | No change. | minor |

Summary: 3 serious, 3 minor. Hero CTA straddles the fold; no price shown; checkout button text fails contrast.

---

## Summary, one line per site

- auto-detailing: 3 serious (no phone on first screen, "on request" prices, grey "No" cells at 2.98:1), 5 minor.
- boat-detailing: 3 serious (placeholder photo caption on home, no phone on first screen, "quoted on request" packages), 4 minor.
- boat-lift: 2 serious (no phone on first screen, "quoted on request" check fee), 5 minor, plus one reduced-motion tide state.
- carpet-grout-cleaning: 2 serious ("Example site for a fictional business" in four meta descriptions, "quoted on request" prices), 6 minor.
- ceramic-coating: 2 serious (phone hidden by CSS below 1180px, "stock, not jobs" sentence on the gallery page), 4 minor.
- cuban-latin-cafe: 3 serious (no address or map link, "call for today's hours", fictional-business footer), 3 minor.
- fishing-charter: 3 serious ("on request" rates, no phone on first screen or on booking page, "sample year for the demo" text), 4 minor.
- generator-install: 1 serious (fictional business in meta descriptions), 5 minor.
- golf-cart: 2 serious (no phone on first screen, no price list), 3 minor.
- hurricane-shutters: 0 serious, 5 minor (main hero button below fold; sweep keeps running off-screen).
- hvac: 1 serious (footer says the business is fictional), 5 minor.
- junk-removal: 3 serious (hero CTA straddles the fold, no price shown, checkout button text 3.48:1), 3 minor.

## Serious issues only (summary)

1. Demo and fictional-business wording on customer pages, in meta descriptions and footers, on 8 of 12 sites (carpet-grout-cleaning, generator-install, cuban-latin-cafe, hvac, fishing-charter, boat-detailing placeholder photo caption, ceramic-coating "stock, not jobs", fishing-charter "sample year").
2. No phone link on the first phone screen for 6 sites (auto-detailing, boat-detailing, boat-lift, ceramic-coating, fishing-charter, golf-cart), and no phone at all on the fishing-charter booking page.
3. "Quoted on request" or no prices on 6 sites (auto-detailing, boat-detailing, boat-lift, carpet-grout-cleaning, fishing-charter, golf-cart, junk-removal). Needs prices from each brief. Not invented here.
4. cuban-latin-cafe has no address or map link, and hours are "call for today's hours".
5. junk-removal: hero "Get a quote" button straddles the 812px phone fold; checkout button text 3.48:1.
6. auto-detailing: grey "No" cells at 2.98:1.
