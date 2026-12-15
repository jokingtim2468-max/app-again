---
name: media-production
description: Make top-tier ads, promo videos, reels, demo walkthroughs and stills for Vanside Sites or a client site. Uses real browser recordings plus motion graphics and ffmpeg. Use whenever a video, ad, reel, GIF, thumbnail or social media asset is asked for.
---
# Media production (Vanside Sites)

Goal: media that stops a scroll in the first second and sells a real thing we really do. It should never look like a slideshow of zooms.

## Hard rules
- **Real footage only.** Record real pages in headless Chromium (Playwright `recordVideo`). Never fake UI states that our product does not have. Label concepts (e.g. the chat panel) on screen as "concept".
- **True claims only.** Copy comes from `showcase/index.html`, or for client sites from that client's real Google facts. No invented reviews, prices, stats or testimonials.
- **Never submit a real checkout,** send an email or log in to a real account on camera.
- **Brand:** Vanside Sites. Logo files are `showcase/img/brand/logo-icon-128.png` and `brand/vanside-icon-600.png`.
  - Colors: charcoal #14171a, orange #E2683C, off-white #F3F1EC.
  - Type: Syne for display, Inter for UI.
- **No paid generators** (vidIQ etc.) without the owner's OK.
- **Non-destructive.** Raw footage goes in `scratchpad/<job>/raw/` and is never edited in place. Each cut is a declarative EDL JSON (clip, in, out, speed, transform keyframes, overlays, transitions). One render script reads the EDL.

## Formats
- 16:9 at 1920x1080 from a desktop context.
- 9:16 at 1080x1920 from a REAL mobile context (`devices['iPhone 14 Pro']`, isMobile, hasTouch). Never crop desktop footage for a phone cut.
- 1:1 at 1080x1080 only when asked.
- Encode: H.264 high, yuv420p, crf 18 final / 32 draft, `-movflags +faststart`, 30 fps.

## Pacing (top-tier bar)
- **0–1.5 s:** a kinetic-type hook that names the viewer's problem or the payoff.
- **Shots:** 1.5–3 s each. No dead scrolling over 1 s; speed footage up 1.5–3x.
- **Length:** 15–25 s for ads, 30–45 s for a walkthrough.
- **Ending:** the last 2 s are a logo animate-in with the URL and one call to action.

## Motion layer (required, not optional)
Build an HTML/GSAP (or WAAPI) scene, record it with Playwright, and composite it with ffmpeg overlay or alphamerge. Include at least these:
- a device frame (phone bezel or browser window) the footage plays inside, with spring easing and a slight 3D tilt in and out
- whip, slide or mask transitions of 0.2–0.35 s (`xfade` slideleft, smoothleft, circleopen) — no plain fades
- caption pills that slide or type in, synced to the on-screen action, max 6 words
- tap and click bursts at the real cursor positions
- one "price/plan card pop" or a number count-up, where it's true
- subtle film grain or a light leak at 3–5% opacity — not more

Easing: cubic-bezier(.2,.8,.2,1) for entrances, spring for pops. Nothing linear except tickers.

## Audio
- Silent is acceptable.
- Use music only from a license-clear source the owner supplies, or royalty-free with written terms saved in `docs/media/LICENSES.md`.
- Add SFX (whoosh on transitions, soft tick on taps) only from the same license-clear sources.
- Mix music to -14 LUFS with SFX 6 dB under.

## Process
1. Write a one-paragraph brief: audience, platform, hook, CTA, length.
2. Write a shot list as a table: shot, seconds, footage, motion element, caption.
3. Record the raw footage (desktop and mobile contexts separately).
4. Build the motion scenes, then the EDL, then a draft render.
5. **QC:**
   - Extract a frame every 2 s from each cut and look at each one.
   - Check: text inside the safe area (9:16 keeps 250 px clear top and bottom), captions readable on every background (use a solid pill), no old branding, no layout overlap, no truncated text, and the first frame works as a thumbnail.
   - Fix and re-render. Final render only after a clean QC.
6. Deliver to `docs/media/<name>-<ratio>.mp4`, with scripts and EDLs in `tools/media/`.
7. Log lessons in `docs/notes/website-production-playbook.md`.
8. Report: paths, duration, size, and any known weaknesses — honestly.
