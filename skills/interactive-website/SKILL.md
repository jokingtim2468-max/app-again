---
name: interactive-website
description: Build complete, modern, award-style websites with scroll-driven animations (reveal-on-scroll, parallax, pinned/sticky sections, horizontal scroll, text splitting, progress bars, counters) and small interactive "games" or toys for visitors and customers (spin-to-win, scratch cards, quizzes/product finders, memory match, drag-to-compare sliders, mini arcade games that unlock discount codes). Use this skill whenever the user asks for a website, landing page, portfolio, product page, store front, or "site like the cool new ones", mentions scroll animations, parallax, GSAP, Lenis, smooth scrolling, micro-interactions, gamification, "interactive", "engaging", or wants something to keep visitors on the page — even if they don't name any of those techniques.
---

# Interactive Website

Build a finished, shippable site that feels like the ones people screenshot: motion tied to scrolling, tactile hover states, and at least one small thing a visitor can *play* with. The goal is engagement that serves the business (signups, sales, time on page), not motion for its own sake.

## 1. Pin down the brief (ask once, offer options)

Before writing code, get these, offering pick-from options so the user doesn't have to invent answers:

- **What is it?** business / product launch / portfolio / event / store / personal
- **Main action** a visitor should take (buy, book, sign up, contact)
- **Vibe**: bold & loud · clean & premium · playful · dark & techy · editorial
- **The service moment to turn into the game**: propose 2–3 ideas based on what the business actually does (see §4)
- **Stack**: default to a single `index.html` + `styles.css` + `main.js` with GSAP + Lenis from a CDN (no build step, opens anywhere). Use Vite/React/Next only if the user asks or already has that project.

If the user already gave enough, skip the questions and state your assumptions.

## 1b. Skills to load

- **Designing the site** (layout, type, colour, sections, the game screen): load `/figma:figma-use` and design the page in Figma first, then build from that design. If the Figma tools aren't connected, say so and design in code instead.
- **Auditing and fixing** (any review pass, before calling the site done): load `/anthropic-skills:anti-vibe-polish` and apply its checks, so the result doesn't look like a generic AI-made site.

## 2. Page structure that works

A proven scroll story (adapt, don't copy blindly):

1. **Hero** — big headline split into words/letters that animate in; one CTA; subtle background motion (gradient drift, particles, or 3D object).
2. **Problem / hook** — text that reveals line-by-line as you scroll.
3. **Pinned showcase** — section pins while 3–4 features swap or a product rotates (scrubbed to scroll).
4. **Horizontal scroll gallery** — cards slide sideways while user scrolls down.
5. **Numbers** — counters that count up when visible.
6. **The business game** — a playable version of the service (§4) ending in the before/after payoff and the booking CTA.
7. **Social proof** — marquee of logos/testimonials.
8. **Final CTA + footer** — with a scroll-to-top and a progress indicator throughout.

## 3. Scroll animation toolkit

Read `references/scroll-animations.md` for copy-ready code for every pattern below. Summary:

| Effect | Tool |
|---|---|
| Smooth scroll | Lenis, synced to GSAP ticker |
| Fade/slide up on enter | GSAP ScrollTrigger `batch`, or IntersectionObserver + CSS for zero-dependency |
| Parallax layers | ScrollTrigger `scrub` on `yPercent` |
| Pin + step through content | ScrollTrigger `pin: true` with a timeline |
| Horizontal scroll | pin wrapper, tween track `x` by `-(scrollWidth - innerWidth)` |
| Split text | wrap words/chars in spans yourself (no paid plugins) then stagger |
| Counters, progress bar, marquee | small helpers in reference |
| Native option | CSS `animation-timeline: view()` / `scroll()` as progressive enhancement |

Rules that keep it feeling premium instead of janky:
- Animate only `transform` and `opacity`. Never animate `top/left/width/height`.
- Easing: `power3.out` / `expo.out` for entrances; `none` for scrubbed motion.
- Durations 0.6–1.2 s; stagger 0.05–0.1 s. Motion should *settle*, not bounce around.
- Respect `prefers-reduced-motion`: disable smooth scroll, pinning, and parallax; keep simple fades. This is an accessibility requirement, not optional.
- Content must be readable with JS off — set hidden start states via a `.js` class on `<html>`, not inline in HTML.
- Call `ScrollTrigger.refresh()` after images/fonts load.

## 4. The business game (the centerpiece)

The game is a playful **mini-simulation of the business's own service**, so the visitor *feels* what the business does. A car detailer's site lets you scrub a dirty car until it shines; a lawn care site lets you mow stripes; a barber lets you trim a cut. Generic games (spin wheels, memory match) are secondary extras at most. Ask "what does this business physically do, and what's the satisfying moment?" and turn that moment into the game.

Read `references/business-games.md`: it has a full, tested **wipe-to-clean engine** (car detailing) that adapts to most service businesses, plus a table of game ideas by industry.

Design rules:
- **Same steps as the real service.** Detailer: pre-rinse → snow foam → rinse the soap away → polish, then the shine reveal. Use the business's real steps and words, so the game also explains the service.
- **Before → after payoff.** Finishing reveals the "after" state with a sparkle/shine moment, then the CTA tied to it ("Want your car to look like this? Book a detail").
- **Short:** 20–60 s. Show progress (% clean, step 2 of 4).
- **Real photos only, never drawn or generated art.** Use the business's own photos first (before/after shots are ideal). If they have none, use free-license stock photos that are *generic*: no other business's name, logo, signage, watermark or readable plates (for a detailer, a nice car like a BMW is fine). Credit them in `img/CREDITS.md` and mark them as placeholders. Full rules are in `references/business-games.md`.
- **Never a fixed pattern.** Every mess (dirt, foam, haze, weeds, stains) is randomised each play: a random window of the real source photo, random flip, offset, scale and tilt (`randomSheet`), random spray positions, and a random pick when you have several real sources (`pick`). Two plays must never look the same.
- **It must look photographed on the subject, not pasted.** Only take textures from real photos of the *same kind of subject shot from about the same angle and distance* (a foamed car from the front for a front-view car). Light them with the subject photo's own light (`settle` multiplies by a light map from the photo, `makeShade`), add a soft contact shadow under thick layers (foam), and turn the texture's own brightness into opacity so the subject shows through where it really would (foam drips, thin dust). If a source shows another object's shapes (wheels, logos, headlights) through the texture, reject it.
- **The play area fits the subject exactly.** Mess and progress follow the subject's real outline via a cutout mask (made with `rembg`, checked by eye, patched by hand). Never use a rough box or polygon. Steps are in `references/business-games.md` → "Fitting the mask".
- Works with mouse, touch (`touch-action:none` on the play area) and keyboard (arrow keys or a "do this step" button for every action), and has a visible "Skip to the result" button (the starter engine has all of these).
- Lazy-start when scrolled into view; never autoplay sound.
- Rewards (discount codes) are labelled demo until the user wires a real backend; no rigged or fake-urgency mechanics.

### Niche playbooks
`references/niches/` holds a playbook per business type (game steps, photos to source, what to randomise, and a brief on the rest of the site), grouped by file: home-exterior, home-interior, outdoor-pool, trades, vehicle-marine, beauty-wellness, food-events, tourism-leisure, professional-retail. Read `references/niches/README.md` first: it has the index and the steps for a niche that isn't listed yet. When you build for a new niche, **add its playbook to the right file (or a new file) and to the README index before finishing**, in the same template, so the skill grows with every site.

Optional generic extras live in `references/mini-games.md` (spin wheel, scratch card, quiz/service finder, before/after slider, memory match, arcade). Reskin them with the business's theme if used.

## 5. Polish layer

- Custom cursor (optional; disable on touch devices).
- Magnetic buttons, tilt cards on hover (desktop only).
- Page-load intro: short (≤1.5 s) logo/progress loader, skippable.
- Fluid type with `clamp()`, a real type pairing (display + clean body), a deliberate 4–6 colour palette in CSS variables. Avoid generic purple-gradient "AI" look unless asked.
- All site imagery follows the same photo rule as the game: the business's own first, generic free-license stock second, never illustrations you draw yourself.
- Semantic HTML, alt text, meta/OG tags, favicon.

## 6. Performance budget

- Lighthouse Performance ≥ 90 on desktop, ≥ 75 on mobile.
- Images: `loading="lazy"`, `width`/`height` set, modern formats.
- Kill heavy effects on mobile if they drop frames (`ScrollTrigger.matchMedia`).
- No layout shift from animations.

## 7. Verify before saying done

Run the audit with `/anthropic-skills:anti-vibe-polish` loaded, fix what it finds, then do the browser checks below.


1. Serve locally (`npx serve` or `python3 -m http.server`).
2. Use Playwright (pre-installed) to: load the page, check that every image loads (no console errors) and the mask fits (screenshot of step 1), scroll in steps taking screenshots at each section, play each game by dragging through every stage and by the keyboard (arrow keys and "Do this step for me"), reading `data-stage`/`data-progress` to confirm each stage completes and the CTA appears only at the end, check the console has no errors, and repeat at a 390×844 mobile viewport and with `reducedMotion: 'reduce'`.
3. Look at the screenshots yourself and fix anything broken or ugly.
4. Report honestly what was tested vs. not.

A ready starter you can copy and fill in is in `assets/starter/` (index.html, styles.css, main.js, service-game.js, img/) — it already wires Lenis + GSAP, reduced motion, reveal, parallax, pin, horizontal scroll, counters, and a playable "clean the car" game (swap the photos, mask and steps for any other business).

## 8. Deliver

- Files in a clear folder, README with how to run and how to edit content/colours/prizes.
- Offer to deploy (Vercel / Netlify / Cloudflare Pages / GitHub Pages) if those tools are connected.
