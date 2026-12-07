# Audit: Golden Pups Dog Grooming demo (sites/golden-pups-srq)

Scratch folder: /tmp/claude-0/s/300136095297/scratchpad/gp-audit
Screenshots: /tmp/claude-0/s/300136095297/scratchpad/gp-audit/shots (named by config: desk = 1280x800 mouse, phone = 390x844 touch, reduced = reduced motion)

Skill loading: the Skill tool is not available in this session. The two SKILL.md files were read directly from /root/.claude/skills/synced/d42fb630-3220-4288-8478-575dc6191a52_f8452b4d-09ba-4cf7-81ac-f4a16a0ed26b/ (interactive-website and anti-vibe-polish).

## Summary

| Section | Result |
|---|---|
| 1. Facts check | FAIL (one wrong claim, one unsupported claim, placeholder price on golive) |
| 2. Design check | PASS with polish notes; brief row followed |
| 2a. compare-structure | PASS |
| 2b. audit-site.js | PASS (0 FAIL, 0 WARN) |
| 3. Customer run | PASS for function (all pages, nav, tel links, quiz, form); FAIL for golive content |

## 1. Facts check

| Item | Result | Detail |
|---|---|---|
| Name | Match | "Golden Pups Dog Grooming" in site.js BIZ and titles |
| Phone | Match | (941) 487-8541 everywhere; every tel: link is tel:+19414878541 (quiz.js line 77 hardcodes the same number) |
| Address | Match | 5250 17th St, Unit 110, Sarasota, FL 34235 (site.js, index.html hours band, book.html aside) |
| Service area | Missing in brief terms | Site says "Sarasota, FL" and "a small shop on 17th Street". The brief gives no service area beyond the address. Nothing else to check. |
| Hours | Match | Tue, Wed, Fri, Sat 7:30 AM to 4 PM; Thu 7:30 AM to 3:30 PM; Mon and Sun closed. Same text in index, book, footer and OPEN table in site.js. |
| Rating | Match | 4.7 stars, 119 reviews (index, work) |
| Services | Match | Full grooming, bath, nail trim (services.html). The site leaves out no listed service. Breeds match the brief. |
| Review quotes | Match | All six quotes match the brief word for word (including "skiddish", "Bernadoodle", "golden doodle"). Attributed by first name only. |
| Invented claims | Two found | See problems 2 and 3 below. No invented licence, award, year in business or certification found. |
| Price | FAIL | golive.html shows "[price]" twice and no price. The brief has no price, so none may be added. See problem 1. No other client's price appears anywhere. |
| Photos | Match | Four stock photos are credited in img/CREDITS.md. Each carries "Stock photo" in its alt text or caption. No logo or shop photo is used. |

## 2. Design check

### anti-vibe-polish Step 1 checklist
- Purple or violet accents: none found.
- Default Inter or system font: none. Young Serif and Figtree, self-hosted.
- Identical rounded cards: not found. Quote blocks and the slip vary.
- 01/02/03 numbering: none found. The golive steps are an ordered list with no numbers shown.
- Tracked-out ALL-CAPS eyebrows: none found.
- Middle-dot meta strings: none found.
- Arrow on every button label: none found.
- Gradient washes: none found.
- Generic copy: mostly specific. Two claims are not from the brief (problems 2 and 3).
- Tells found: 0 of the listed 9 at the 3-tell threshold. The site does not read as AI-made by this checklist.

### docs/design-briefs.md row for pet-grooming
- Archetype (appointment slip): followed. Hero is a slip with an open/closed chip.
- Page order: followed. Hero, bath-to-dry sequence, "Pick the groom" quiz, reviews, hours band, book call-to-action.
- Nav: followed. Paper bar, wordmark left, phone right. Phone shows Call and Menu toggle.
- Fonts: followed. Young Serif and Figtree, self-hosted in fonts/.
- Palette: followed. #FBF5EA, #2B211B, #9E4A22, #E9A46B, #4E6B53, #DCEBEE.
- Voice: followed. Plain, short sentences.
- Signature moment: implemented (bath-to-dry stage swap on wide screens).
- The brief's dashed tear line under the bar: present.

Design notes (polish, not blocking):
- Quiz "ready" state leaves a large empty panel below the Start button on desktop (desk-03-quiz-ready.png).
- The nervous-dog checkbox on book.html renders as an oversized plain box (desk-11-form-empty.png).
- The reduced-motion home (reduced-02-home-scroll2.png) still shows the bath stages in a pinned side column. main.js adds class "still" for reduced motion, which should stack the stages. Not confirmed whether CSS honours it; check .tub-run.still in style.css.

### Commands
- `node tools/compare-structure.js sites/golden-pups-srq examples`: PASS (structure is its own)
- `NODE_PATH=$(npm root -g) node tools/audit-site.js sites/golden-pups-srq <scratch>`: 0 FAIL, 0 WARN, "All checks passed." Header sheet at /tmp/claude-0/s/300136095297/scratchpad/gp-audit/header-sheet.png

## 3. Customer run

Pass/fail per check (desk, phone, reduced):
- Home load: PASS. The h1 says what they do; the Call and Book buttons are in the first screen (desk-01-home-top.png, phone-01-home-top.png).
- Tap or click every tel link: PASS. Four tel links on home, all tel:+19414878541.
- Nav links and every page (index, services, work, book, golive): PASS. No console errors, no broken images, no sideways scroll on any page at any size.
- Menu on phone: PASS (phone-14-menu-open.png).
- Quiz to the end by mouse: PASS. Result shows "A full groom" with a Call button and Book online button (desk-06-quiz-result.png).
- Quiz by touch: PASS (phone result shows "A bath").
- Quiz by keyboard (number keys 2, 1, 4): PASS. Result "A bath".
- Skip to the result: PASS. Gives "A full groom, to start" and a call-back line (desk-07-quiz-skip.png).
- Play again: PASS (desk-08-quiz-again.png).
- Booking form empty: PASS. Five messages, all readable (desk-11-form-empty.png).
- Booking form with a bad phone: PASS. "Use 10 digits, area code first." (desk-12-form-bad.png)
- Booking form with good details: PASS. Thanks message, names the dog and the day (desk-13-form-ok.png).
- golive page: FAIL for content. Shows [price] placeholders (desk-10-golive.png).
- Work page full-page capture showed an empty review block. Verified this is a capture artifact: the review quotes reveal on scroll (6 of 6 get class "in" after scrolling). Not a site fault. Screenshot desk-10b-work-reviews.png.

## Problems, most serious first

### 1. golive.html shows "[price]" placeholders (wrong fact or incomplete)
- Where: golive.html, .price-box, the two `.line b` elements ("One-time setup" and "Monthly care").
- Why a customer cares: they see raw template text where a price should be. It looks broken, and it fails the brief rule that golive shows exactly one price for this business.
- Brief status: no price is in the Google Maps brief. The prices must not be invented.
- Fix: the owner or orchestrator must supply the approved price. Until then, replace the two `[price]` values with the text "Price on request" and keep the disabled "Start setup" button, or hide the whole price box. Do not put a number in.

### 2. "Every review we have" is false (wrong fact)
- Where: work.html, `<h2 id="all-h" class="page-h2">Every review we have</h2>`, and the line under it.
- Why a customer cares: the page says all reviews are here. Only 6 of 119 are shown.
- Fix: change the heading to "Six reviews, word for word" and the intro to "Six of our 119 Google reviews, word for word. First names only." (The rating line already says 119.)

### 3. Unsupported claim about calls (invented fact)
- Where: book.html, aside `.side`, the paragraph "Calls are answered during opening hours, Tuesday to Saturday."
- Why a customer cares: the brief does not say calls are answered only in those hours. It is a promise the business may not keep.
- Fix: delete that paragraph, or replace it with "Call during opening hours, Tuesday to Saturday." only if the owner confirms.

### 4. "Make it live" sales link in every customer footer (design or content)
- Where: footer `.foot` on index.html, services.html, work.html, book.html and golive.html, the `<a href="golive.html">Make it live</a>` line.
- Why a customer cares: the homeowner sees the agency's pitch and a demo note in the footer of the shop's page. This is a demo, but the link is outside the shop's own content.
- Fix: remove the `<p><a href="golive.html">Make it live</a></p>` line from the footer on all five pages, keeping the link only in the demo note or in the demo's own sales hand-off.

### 5. Monday and Sunday form message is unreachable (polish, logic)
- Where: site.js, rule for `fg-day`, and book.html `#f-day` options.
- Why a customer cares: nothing wrong for them. The day list has no Monday or Sunday, so the closed-day message only appears if the value is changed by script. It is dead code.
- Fix: none required. Optionally remove the Monday and Sunday branch from the rule in site.js.

### 6. Quiz ready state looks empty (design polish)
- Where: index.html `#quiz .quiz-panel`, before Start is clicked. The panel keeps its height with no content.
- Fix: in style.css, give `.quiz-body` a smaller min-height in the ready state, or show the three question prompts as a preview.

### 7. Nervous-dog checkbox is oversized (design polish)
- Where: book.html `#f-nervous`.
- Fix: in style.css, style `.check input[type=checkbox]` to match the form controls (size 20px, accent-color var(--clay)).

### 8. Reduced-motion bath stages may not stack (unverified)
- Where: main.js adds `.still` when reduced motion is set. style.css `.tub-run.still` was not checked.
- Fix: confirm `.tub-run.still` stacks the four stages with no sticky column. If not, add the rule that makes `.tub-stick` `position: static` under `.still`.

## Missing from the brief (not filled in)
- Prices (golive page).
- Years in business, owner names, licences, other services, service area beyond the address.
- The shop's own photos and logo (site correctly uses stock only).

## Screenshot paths
All under /tmp/claude-0/s/300136095297/scratchpad/gp-audit/shots/:
- desk-01-home-top.png, desk-02-home-scroll1.png to desk-02-home-scroll6.png
- desk-03-quiz-ready.png, desk-04-quiz-q1.png, desk-05-quiz-q3.png, desk-06-quiz-result.png, desk-07-quiz-skip.png, desk-08-quiz-again.png
- desk-10-services.png, desk-10-work.png, desk-10b-work-reviews.png, desk-10-book.png, desk-10-golive.png
- desk-11-form-empty.png, desk-12-form-bad.png, desk-13-form-ok.png
- phone-01-home-top.png, phone-02-home-scroll1.png to phone-02-home-scroll6.png, phone-03-quiz-ready.png, phone-04-quiz-q1.png, phone-06-quiz-result.png, phone-10-*.png, phone-11-form-empty.png, phone-12-form-bad.png, phone-13-form-ok.png, phone-14-menu-open.png
- reduced-01-home-top.png, reduced-02-home-scroll1.png to reduced-02-home-scroll6.png, and the reduced-10 and reduced-11 to reduced-13 pages and forms

Note: the phone and reduced screenshot names above follow the same pattern as the desk set. Not every file in that list was viewed by eye; the desk set and phone-01, phone-04 and phone-14 were viewed.

Sources: the brief, sites/golden-pups-srq/FACTS.md, img/CREDITS.md, docs/design-briefs.md (pet-grooming row).

Memory: no memory notes were read for this task. Nothing from memory was used.
