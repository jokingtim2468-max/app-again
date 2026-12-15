---
title: Website production playbook (seed for a future skill)
tags: [studio, playbook, skill-seed]
---
# Website production playbook
Running log of what works for finding, designing, building, auditing, pitching and shipping local-trade websites. Will become a skill. Append to it every time we learn something.

## Find
- `/run-pipeline <niche> <city>` → lead-scout → top 10 by need score → owner picks.
- Pull facts only from the Google Maps profile: name, address, phone, hours, rating, review count, services, real review quotes (first name only), photos.
- Honor `data/suppression.csv`.

## Design
- Each site gets its own layout, type and palette from `docs/design-briefs.md`. Never a shared template.
- Always run anti-vibe-polish. Kill the tells: purple gradients, default Inter only, identical cards, 01/02/03 markers, ALL-CAPS eyebrows, middle-dot meta strings, arrows on every button.
- Glass only on floating chrome (the nav). Give it a solid fallback, and never put body text on glass.
- Use one depth moment (for example hero grain at 5%), not animation everywhere.
- Real photos only.
- Logo must be a real raster image at fixed paths (`img/brand/logo-icon-64/128.png`, `favicon-32.png`, `apple-touch-icon-180.png`) so it can be swapped. Keep the wordmark text in one place per page.

## Social proof
- Moving review stream only if the business has 10+ Google reviews. Use real, clearly positive reviews. Exclude worrying ones (e.g. a nervous or shaky pet).
- Label each card "Google review" with no per-card stars, since the individual ratings are unknown.
- Never fake reviews (FTC rule). Our own site uses a "what you get" stream of true promises instead.
- Streams: duplicated track with `aria-hidden`, pause on hover, static under reduced motion.

## Build / audit
- site-builder loads the interactive-website and anti-vibe-polish skills.
- site-auditor checks facts against Maps and uses the site as a customer would. Loop until no serious issues are left.
- Checks: `tools/check-overlap.js`, `tools/check-placeholders.js` (no leftover `{{`), Playwright at 375 and 1280, light and dark, with no horizontal scroll and no console errors.

## Pitch
- Short email of about 115 words: pitch-writer drafts it, email-auditor passes it.
- Must include the PO Box 541594 Orlando FL 32854 address and an opt-out line.
- Only claims our homepage makes.

## Pay / ship
- Stripe Checkout is server-priced. The webhook is the only proof of payment (amount, mode and livemode checked, events deduplicated).
- Sites run free until the client pays. Then buy the domain (owner OK first) and send a short, warm congrats email with the link.
- Deploys: site files live in KV, uploaded with `tools/upload-site.sh`, changed files only. The script now sets the CF token env itself.

## Branding lessons
- Logos must be real rendered images, not shape drawings. Tie the image to what we sell (websites), not the client trade. Satin plastic finish beats glass glare and fully matte.

## Marketing media
- Ad video: record a real Playwright browser doing the journey (email → demo → site → samples → chat → plan pick, stop before checkout), then edit with ffmpeg (zoompan, xfade, drawtext captions, logo end card). Cut 16:9 and 9:16.
- vidIQ: out of credits. Don't use it.
- Wordmarks animated letter-by-letter need &nbsp; for spaces, and the size must be checked per format (9:16 is narrow).
- Media is now owned by the `media-producer` agent (.claude/agents/media-producer.md). It follows the `media-production` skill (.claude/skills/media-production/SKILL.md).

## Media: customer-journey ad re-cut (2026-12-15)
- Playwright `recordVideo` and CDP screencast both capture at CSS pixels, so an iPhone context records at 393 px wide. For sharp 9:16 footage, loop `Page.captureScreenshot` with `clip:{x:pageX,y:pageY,width:393,height:852,scale:2}` (pageX/Y from `Page.getLayoutMetrics`), save timestamped JPEGs and build the clip with an ffmpeg concat list. About 17-20 fps; speeding up 1.5x hides it. Race each capture against a timeout or a navigation can hang the loop.
- Mobile menus hide desktop nav links: target `locator(sel).locator('visible=true')`.
- Render motion graphics deterministically: one compositor page with `render(t)`, screenshot every frame. Device frame, whips, captions, price pop, end card and grain all live in that page; the EDL drives it.
- Syne is very wide: hook lines at 1080 px wide need about 140 px max per word line; use Inter for caption pills so 6 words fit.
- Check live prices on the page before writing a price card (live pay page showed Plus $325 setup, normally $650, then $55/mo; the HTML source had other numbers).
- Sticky-header jitter in screenshot-loop capture comes from reading pageY and capturing in two calls (scroll moves in between). Fix: inject CSS so `body` is the scroller (`html{overflow:hidden;height:100%} body{height:100%;overflow-y:auto}`), scroll `document.body`, and capture a fixed `clip:{x:0,y:0,...,scale:DSF}`. Wait for `document.fonts.ready` + 2 rAFs after each navigation; Cloudflare pretty-URL redirects (work.html -> /work) need a retrying settle.
- 16:9 readability: record desktop at a 1280x720 viewport with deviceScaleFactor 1.5 (crisp 1920x1080 frames, UI 1.5x larger), device scale 0.9, plus a 1.1->1.3 push-in per shot toward the key area (EDL `zoom:[from,to,fx,fy]`).
- Frame interpolation of 17-20 fps captures to 30: `minterpolate mi_mode=mci` smears text badly on scrolls; `mi_mode=blend` reads as motion blur and is the safer choice. Slower real scrolls (1.5 s) also help. Force lazy images to load (set loading=eager, pre-scroll, decode) before recording a scroll shot.
- Keep pitch-email copy price-free so it can never disagree with the plan card; 9:16 "concept" tags go as a pill below a shrunken/lifted phone (phone s 0.70, y -71) and above y 1670.
- Better than interpolation: record in slow motion (CDP `Animation.setPlaybackRate` 0.5, scroll/wait timings x2), capture ~15-20 fps, then play every captured frame at 30 fps. True 30 fps at normal pace, no blended frames. Map marks to captured-frame index / 30.
- Freeze JS-driven carousels (Vanside home `.deck`) by replacing the node with its clone and disabling its CSS animation before recording.
