# Business games: the visitor does the business's job

The engine is `assets/starter/service-game.js` (`ServiceGame`). It has been tested in Chromium on desktop and mobile, with drag and with the keyboard button. Copy it, then change three things:

1. **Photo** (`img/...`): the subject in its finished, "after" state. See the image rules below.
2. **Outline** (`carOutline`): 8–12 points around the subject in canvas coordinates (canvas = photo size, e.g. 800×600). Dirt and progress only count inside it. Find the points by opening the photo and reading off coordinates. Take a screenshot to check that dirt sits on the subject only.
3. **Stages**: the real steps of the service, in the business's own words.

Stage fields:
| field | meaning |
|---|---|
| `name`, `hint`, `icon` | label in the step list, instruction text, emoji shown on the brush cursor |
| `mode` | `'erase'` = wipe a layer off (dirt, grime, weeds); `'paint'` = brush a layer on (foam, paint, frosting) |
| `radius` | brush size in canvas px (30–40 feels good at 800 wide) |
| `goal` | fraction of the outline that must be done (0.85–0.9; 1.0 frustrates people) |
| `fill(ctx,W,H,mask)` | erase stages: draws the layer to remove. Use `blotches()` for organic mess |
| `paint(ctx,x,y,r,all,mask)` | paint stages: draws one dab; `all=true` fills everything (used by "Do this step for me") |
| `carryTo` | paint stage only: index of the next stage that should wipe off what was painted (foam → wash) |

`ServiceGame` options: `root, W, H, drawBase, drawMask, stages, doneText, onDone, reduce`. `onDone` should reveal the booking CTA.

## Image rules (important)

- **Never draw or generate the subject yourself** (no canvas-drawn cars, no SVG illustrations standing in for real things). Real photos only.
- **First choice: the business's own photos.** Ask for them (before/after shots are perfect: the "after" is the base layer).
- **Fallback: free-license stock** (Unsplash, Pexels, Pixabay: check that the license allows commercial use and skip "Unsplash+" / premium images). The photo must be **generic**:
  - no other business's name, logo, signage, shop front or watermark
  - no readable license plates, faces of identifiable people, or phone numbers
  - the product's own make is fine (a BMW for a detailer), but avoid shots where a badge is the focus. Pick a nice, aspirational example of the subject.
- Look at every downloaded image yourself before using it. Crop to the subject and resize to the game size (around 800 px wide, JPG quality ~80).
- Record each stock image in `img/CREDITS.md` (photographer, URL, license) and mark it as a placeholder to replace with the business's own photos.
- Unsplash's download links block scripts. Get the `images.unsplash.com/photo-...` URL from the photo page's `og:image` (a scraper works), then add `?w=1400&fm=jpg&q=80`.

## Game ideas by business

| Business | Game | Steps (stages) | Mode mix |
|---|---|---|---|
| Car detailer | Wash the car | rinse mud → snow foam → wash → polish swirls | erase, paint+carry, erase, erase |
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
