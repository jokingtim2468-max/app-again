# Business games: the visitor does the business's job

The engine is `assets/starter/service-game.js` (`ServiceGame`). The starter version was played through in headless Chromium (drag, keyboard, skip and resize). Re-test your own version every time (SKILL.md §7). It exposes `data-stage` and `data-progress` on `.sg-stage` so a Playwright script can check progress. Copy it, then change three things:

1. **Photo** (`img/...`): the subject in its finished, "after" state. See the image rules below.
2. **Mask** (`img/<subject>-mask.png`): a cutout that fits the subject **exactly**: opaque on the subject, transparent everywhere else. Dirt, foam and progress only count inside it, so a loose shape makes mess float over the road or sky and looks cheap. Make it with the steps in "Fitting the mask" below.
3. **Stages**: the real steps of the service, in the business's own words.

Stage fields:
| field | meaning |
|---|---|
| `name`, `hint`, `icon` | label in the step list, instruction text, emoji shown on the brush cursor |
| `mode` | `'erase'` = wipe a layer off (dirt, grime, weeds); `'paint'` = brush a layer on (foam, paint, frosting) |
| `radius` | brush size in canvas px (30–40 feels good at 800 wide) |
| `goal` | fraction of the outline that must be done (0.85–0.9; 1.0 frustrates people) |
| `fill(ctx,W,H,mask)` | erase stages: draws the layer to remove. For dirt use `mudFill(mudImg)`: soft splatters filled with a real mud photo crop (fine wet mud, no stones or plants, tiled with a pattern). `blotches()` is a flat-colour fallback only |
| `paint(ctx,x,y,r,all,mask)` | paint stages: draws one dab; `all=true` fills everything (used by "Do this step for me") |
| `rinse`, `strength` | erase stages: `rinse:true` adds water streaks running down and falling droplets (for washing soap away); `strength` 0–1 sets how much each pass removes (lower = more realistic, takes a few passes) |
| `carryTo` | paint stage only: index of the next stage that should wipe off what was painted (foam → wash) |

Effect layers (foam, mud, paint, frosting) also come from real photos. Never draw fake bubbles or blobs.

**Match the scale.** Take the effect from a photo of the *real service in progress, shot from about the same distance as the game photo* (for a detailer: a whole car covered in snow foam), never from a macro close-up. Close-up suds look like giant bubbles when stretched over a whole car. Old patch method below is superseded; use "Foam that looks real" at the end of this file. Old method:
1. Find a free photo of a car mid-detail, fully foamed (Unsplash search "car snow foam").
2. Sample patches only where the foam is thick and flat (roof, windscreen, hood). Avoid wipers, panel edges and thin runs on the doors, which turn grey and streaky.
3. Scatter many soft-edged patches at random over the game canvas, with random flips. Don't mirror-tile: that makes an obvious kaleidoscope pattern.
4. Map brightness to alpha (dark paint gaps become see-through, so the car shows through like real foam), and reduce saturation to about 35%.
5. Composite it over the subject photo inside the mask, look at it, and redo it if it looks fake. Show the user before moving on.

`ServiceGame` options: `root, label, W, H, drawBase, drawMask, stages, doneText, onDone, reduce`. Use `drawBase: photoBase(img)` and `drawMask: imageMask(maskImg)`; load both images with `decode()` before starting the game. `onDone` should reveal the booking CTA.

## Fitting the mask (do every step)

1. **Crop and resize the photo first** to the game size (e.g. 800×600). The mask must be made from this exact file, or it won't line up.
2. **Cut out the subject automatically:**
   ```
   pip install "rembg[cpu]"
   python3 -c "from rembg import remove,new_session;from PIL import Image
   a=remove(Image.open('img/car.jpg'),session=new_session('isnet-general-use')).split()[-1]
   a=a.point(lambda v:255 if v>128 else 0)
   out=Image.new('RGBA',a.size,(255,255,255,0));out.putalpha(a);out.save('img/car-mask.png')"
   ```
   (`isnet-general-use` is the most accurate general model. The first run downloads it, about 180 MB.)
3. **Check it by eye:** composite a 50% green tint over the photo wherever the mask is on, save it, and look at it. Every part of the subject must be green (mirrors, spoilers, wheels, antenna) and nothing else (shadow, road, people, background).
4. **Patch misses by hand:** fill missing parts with `ImageDraw.polygon(..., fill=255)` and erase extra areas with `fill=0`, then check again. Repeat until it is exact. (The starter's mask needed one patch: the left mirror.)
5. **Soften the edge** with a `GaussianBlur(1–1.5)` so the dirt edge looks natural, then save again as an RGBA PNG (the cutout lives in the alpha channel; a greyscale PNG with no alpha is read as a full rectangle, and the engine warns about it).
6. **Check in the game:** start the page, take a screenshot of step 1 (dirt layer) and confirm the dirt follows the subject's outline exactly.
7. If `rembg` can't be installed, paint the mask by hand in an image tool, or as a last resort trace a dense polygon (30+ points) and pass `drawMask: polygonMask(points)`. It must still pass steps 3–6. A loose box or rough shape is never acceptable.

## Image rules (important)

- **Never draw or generate the subject yourself** (no canvas-drawn cars, no SVG illustrations standing in for real things). Real photos only.
- **First choice: the business's own photos.** Ask for them (before/after shots are perfect: the "after" is the base layer).
- **Fallback: free-license stock** (Unsplash, Pexels, Pixabay: check that the license allows commercial use and skip "Unsplash+" / premium images). The photo must be **generic**:
  - no other business's name, logo, signage, shop front or watermark
  - no readable license plates, faces of identifiable people, or phone numbers
  - the product itself may be a recognisable make (a nice car like a BMW for a detailer is fine: a car's own badge is not another *business*). Never show another service business, dealer, shop or rival brand, and don't make a badge the focus of the shot.
- Look at every downloaded image yourself before using it. Crop to the subject and resize to the game size (around 800 px wide, JPG quality ~80).
- Record each stock image in `img/CREDITS.md` (photographer, URL, license) and mark it as a placeholder to replace with the business's own photos.
- Unsplash's download links block scripts. Get the `images.unsplash.com/photo-...` URL from the photo page's `og:image` (a scraper works), then add `?w=1400&fm=jpg&q=80`.

## Game ideas by business

| Business | Game | Steps (stages) | Mode mix |
|---|---|---|---|
| Car detailer | Wash the car | pre-rinse grime → snow foam (real suds photo) → rinse the soap away → polish swirls | erase, paint+carry, erase+rinse, erase |
| Window cleaner | Squeegee a dirty window | spray → squeegee streaks | paint+carry, erase |
| Pressure washing | Blast a grimy driveway | spray → watch clean stripes appear | erase |
| Landscaper / lawn | Mow the lawn stripes, pull weeds | weed → mow → edge | erase ×3 |
| House painter | Paint the wall | tape → roll primer → roll colour | paint ×3 |
| Cleaner / maid | Clean a messy room or kitchen counter | spray → wipe → shine | paint+carry, erase, erase |
| Dentist | Brush the plaque off teeth | brush → floss → polish | erase |
| Barber / salon | Trim and style (hair layer erased by clippers) | clip sides → trim top | erase |
| Bakery | Frost and decorate a cake | frost → sprinkles | paint ×2 |
| Pool service | Skim leaves, clear green water | skim → shock → clear | erase |
| Roofer / gutter | Clear leaves from gutters, swap damaged shingles | erase | erase |
| Tattoo / nail artist | Colour in a design | outline → fill | paint |
| Pet groomer | Wash and fluff a muddy dog | rinse → shampoo → dry | erase, paint+carry, erase |

If a business doesn't fit "wipe/paint" (a restaurant, gym, tutor), use a **quiz or builder** themed on its service instead (build your burger, plan your workout, find your class), using `references/mini-games.md` as a base. Every visual must still be the business's own or a generic stock photo.

## Foam that looks real (learned the hard way)
Scattered foam patches and translucent foam read as fake: round red holes everywhere. Real snow foam is thick, near-opaque white; paint shows only through **vertical drips and runs**. Do this instead:
1. Find a real photo of a foamed car **from the same angle** as your car photo (e.g. Unsplash "snow foam car").
2. Crop it to the foamed car and stretch it to your mask's bounding box.
3. Alpha = whiteness: `clip((max-150)/65) * clip((0.28-saturation)/0.14)`, blur 0.7 px. White foam is opaque, the dark car underneath becomes transparent, and the background is dropped by saturation and by your mask.
4. Measure how much of the car the full foam covers (≈70%) and set the foam stage `goal` below it (0.6).
5. Draw it at full alpha in `foamPainter`. Spraying reveals it; never lower its opacity.
6. **Randomise and blend.** Pass the sheets as arrays (`detailerStages([foam1, foam2], mud, [grime1])`). Each play `pick`s one, takes a random 72–100% window of it, flips it at random, and shifts and tilts it slightly (`randomSheet`). `settle` then lights it with the car photo's own light map (`makeShade`) and gives foam a soft contact shadow, so it looks photographed on this car rather than pasted.
7. **Reject sources that ghost.** If a texture shows another object's shapes through it (the SUV's wheels or headlights, a side-view car silhouette on a front-view car), drop it. Use only same-angle sources. One good source plus random windows beats three mismatched ones.
8. **Build the layer on YOUR subject, not someone else's.** Laying a whole foamed car from another photo over yours ghosts that car's grille, vents and wipers, because the model and proportions differ. `foamSheet` builds the foam from your own car instead:
   - It covers your car's mask almost opaque.
   - It thins where your own photo has dark openings (`makeHoles`: grille, intakes, glass).
   - It cuts pores as holes, from random windows of a plain-foam patch of a real photo (`foam-detail.webp`, holding only the bubble gaps), so the paint shows through the gaps as in real foam.
   - It adds lit lumps for volume, a few thinner sliding patches, and fresh soft drip runs.

   The same idea works for any layer: real-photo detail, but the shape comes from the subject itself.
