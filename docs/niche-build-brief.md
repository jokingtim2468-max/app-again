# Niche demo site build brief (one example site per Florida niche)

Goal: one finished, interactive example website per niche, for a fictional Florida business. These are portfolio examples and starting templates, not sites for real businesses.

## Before you start
1. Load the skill: Skill tool, `anthropic-skills:interactive-website`. Read its SKILL.md, `references/business-games.md`, `references/scroll-animations.md` and your niche's playbook in `references/niches/<file>.md` (the README lists which file).
2. Study the finished reference build: `templates/hvac-site/` (index.html, home.css, home.js, site.js, style.css, service-game.js, vendor/). Copy its structure.

## Build
- Folder: `examples/<niche-id>/` (kebab-case, e.g. `pool-service`). Copy `templates/hvac-site/` there, then change everything for the niche.
- Business: fictional, with a plain name that is clearly not a real company (e.g. "Gulfside Pool Co."). Phone (555) 555-01xx, Florida city. Footer note: "Example site for a fictional business. Photos: Unsplash."
- Edit `BIZ` in `site.js`, the nav labels, every page's copy (index, work, services, book, golive), palette and type from the playbook "Look". Never use the HVAC colors or copy.
- Home page = the skill's scroll story: split headline, hook lines, pinned steps, sideways services, counters (real facts only, no fake stats), the business game, marquee (promises, never fake reviews), final CTA.
- The game: exactly the playbook's steps. Use `ServiceGame` for erase/paint steps; small custom DOM steps for the rest (see `home.js` "Fix the AC" for the pattern: `data-stage`/`data-progress` on the game root, keyboard works, "Skip to the result", CTA only at the end, randomised every play).
- Photos: real photos only, never generated or drawn. Find them on Unsplash with Firecrawl (search `site:unsplash.com/photos <subject>`, then firecrawl_scrape the photo page with formats ["rawHtml"], read `metadata.og:image`, download `<url>?w=1400&q=78&fm=jpg` with curl). Free photos only (skip Unsplash+). Look at every photo with the Read tool: no other company names, logos, readable plates or identifiable faces as the focus. Put game photos at 800x600. Log all in `img/CREDITS.md`.
- Masks: rembg is installed (`isnet-general-use`). Make the mask from the exact resized game photo, composite a green check image and LOOK at it, patch by hand, blur 1px, save RGBA PNG. A polygon is OK for flat rectangular subjects (a window, a wall, a slab) if it fits exactly.
- Mess textures: real photos of that mess at similar distance. `img/grime-1.webp` and `img/mud.webp` (in templates/hvac-site/img) are real dirt you may reuse when it fits.
- Bundle libraries from `vendor/` (no CDN links: the preview blocks them). No external images or fonts except Google Fonts CSS.

## Verify (all required)
1. `cd /home/user/app-again && NODE_PATH=$(npm root -g) node tools/audit-site.js examples/<niche-id> /tmp/audit-<niche-id>` must end with 0 fail. Fix and re-run.
2. Write a Playwright script that serves the folder, plays the game at 1280x800, 390x844 and reducedMotion 'reduce' through every stage (drag for erase/paint, keyboard or the "Do this step" button for the rest), and confirms `data-stage` reaches the end and the CTA appears only then, with no console errors. Save screenshots to /tmp/shots-<niche-id>/ and Read them yourself. Fix anything ugly or broken.
3. Never claim something passed that you did not run.

## Write up
- `docs/notes/niches/<niche-id>.md`: YAML frontmatter (title, niche, tags, status), the fictional business, palette hex codes and fonts, the game steps and how each is built, photo sources, mask method, what the auditor and the game test reported (paste the summary lines), and what is not tested. Link [[Florida niche sites]].
- Append one row to `docs/notes/Florida niche sites.md`: `| <niche> | examples/<niche-id>/ | <game name> | passed/failed |`.

## Don'ts
- Don't touch other niches' folders, `data/`, `templates/`, or git. No commits.
- Don't invent reviews, licence numbers, awards or stats. Use [placeholder] brackets.

## When photos are hard to find
- Search Pexels and Pixabay too, not only Unsplash (Firecrawl search `site:pexels.com/photo <subject>`; Pexels images download from `images.pexels.com/photos/<id>/pexels-photo-<id>.jpeg?w=1400`). Both are free for commercial use.
- A mess texture may be cropped from any real photo that shows that mess clearly (a close-up is fine for a flat surface like a counter, tile, driveway or wall), as long as nothing else in the crop ghosts through. Darken or tint it only to match the base photo's light.
- If you still can't source real photos after about 15 searches, do not fake them and do not stop with nothing: build the site with the game steps whose photos you have, mark the missing step in the note, and add the row with status "partial".
