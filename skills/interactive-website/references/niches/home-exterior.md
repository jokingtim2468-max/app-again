# Home exterior niches

Built on `ServiceGame` (`assets/starter/service-game.js`) and the rules in `references/business-games.md`. "Custom" means a small canvas or DOM mechanic that also works with keyboard and touch. Every mess texture is a real free-licence photo, logged in `img/CREDITS.md`. Items in [brackets] are placeholders.

### Pressure washing
- **Game: "Blast the driveway"**
  1. **Erase, grime** — spray the slabs; `mudFill`-style splatter filled with a real dirty-concrete photo (Unsplash "dirty concrete driveway", crop a mid-distance patch). Radius 38, goal 0.9.
  2. **Erase, oil and rust** (`strength: .55`, several passes) — texture from "oil stain concrete garage". Goal 0.85.
  3. **Erase, edges** (`rinse: true`) — black mildew along the curb line ("mildew concrete edge"); water streaks run off the edge.
- **Payoff & CTA:** sparkle reveal, then a drag slider from the start snapshot to clean. Button: "Get my free driveway quote".
- **Photos to source:** business's own driveway photo first; stock "modern house driveway" as fallback. Mask: hand-traced 30+ point polygon of the slab (rembg does not cut ground well), checked by eye. Three texture photos above. No people, plates or hoses with logos.
- **Randomize:** grime blob positions and sizes, texture offset, rotation and flip, 3–6 random stains, edge mildew starts at a random end.
- **Site (brief):**
  - Hero: real after photo with a "dirty / clean" drag slider. Headline states the real turnaround time, nothing invented.
  - Sections: services (driveway, pool deck, house wash, walkways), price per square foot, Florida city service-area map (Tampa, Orlando, Jacksonville, Naples, Sarasota), before/after gallery, [insurance and licence numbers], reviews only if real.
  - Florida angle: green algae and black mildew from humidity, sand and lovebugs on slabs, HOA wash-day rules.
  - Primary CTA: "Get my free quote", sticky on mobile.
  - Look: concrete grey, sun-yellow accent, big photos, system type. No purple gradients.

### Roof cleaning
- **Game: "Lift the black streaks"**
  1. **Erase, streaks** (`strength: .5`, low-pressure passes) — black algae streaks on shingles, texture from "black streaks roof shingles" at mid-distance, not macro.
  2. **Paint, cleaner** (`carryTo: 2`) — brush on the treatment; the reveal uses a real photo of thick white roof-cleaning foam. Goal 0.6.
  3. **Erase, rinse** (`rinse: true`, empty fill) — the foam and loosened streaks wash off, running down the pitch.
- **Payoff & CTA:** roof revealed in full colour with a before/after slider. Button: "Book a free roof wash".
- **Photos to source:** house with a shingle roof (Florida barrel tile roofs need their own game). Mask: roof plane only, hand-traced because rembg picks up trees and sky. Foam photo from the same angle as the roof.
- **Randomize:** streak count, lengths and positions; foam reveal starts from a random corner; texture flip each play.
- **Site (brief):**
  - Hero: "Streaks gone, roof life extended" with the drag slider.
  - Sections: services (soft wash, shingle, tile, metal), price range by roof size, service area, process in 4 steps, [licence and insurance numbers], real reviews only.
  - Florida angle: humidity drives algae growth, so most roofs need a wash every 1–3 years; tile roof care; hurricane-season inspections.
  - Primary CTA: "Get a free roof estimate".
  - Look: slate blue and white, plain sans-serif, roof-tile texture only as a section divider.

### Soft washing
- **Game: "Soft-wash the stucco"**
  1. **Erase, mildew** (`strength: .45`, `radius: 34`) — pink and black mildew on stucco; texture from "mildew stucco wall" at mid-distance.
  2. **Paint, cleaner foam** (`carryTo: 2`) — spray the wall with real foam photo (a foamed wall photo, not a car). Goal 0.6.
  3. **Erase, rinse** (`rinse: true`) — rinse the foam down. Streaks show the water running down the wall.
- **Payoff & CTA:** wall colour returns; slider "before / after". Button: "Book my house wash".
- **Photos to source:** stucco house (business's own photo first). Mask: rembg cutout of the house, then fix the roof and trees by hand. Mildew texture and foam photo from the same distance as the wall.
- **Randomize:** mildew patches (shape, size, position) and their number; foam reveal order; texture flip.
- **Site (brief):**
  - Hero: "Gentle wash, no etched stucco" with the drag slider.
  - Sections: services (house, lanai screen, roof-adjacent walls, fences), pricing by storey and square foot, service area, process, [licence numbers], real reviews.
  - Florida angle: pink and black mildew on stucco in humid months, salt film near the coast, lanai screens need low pressure.
  - Primary CTA: "Get a free house wash quote".
  - Look: warm white and sea-green, rounded corners, large photos.

### Window cleaning
- **Game: "Squeegee the glass"**
  1. **Paint, cleaning solution** (`carryTo: 2`) — spray the pane; the reveal uses a real photo of soap suds on glass (Unsplash "window soap suds squeegee").
  2. **Erase, squeegee** (`rinse: true`) — pull the suds off in streaks; goal 0.9.
  3. **Erase, lovebug splatter** — insects stuck to the glass; texture from "lovebugs windshield" (mid-distance, generic bugs only). Radius 30, goal 0.9.
- **Payoff & CTA:** glass clear, light reflection sparkle. Slider "before / after". Button: "Get my window quote".
- **Photos to source:** a house window (business's own first). Mask: the pane only, hand-traced polygon. Suds and bug photos as above.
- **Randomize:** splatter count and positions, the streak angle (flip or rotate the texture), where the suds start.
- **Site (brief):**
  - Hero: "Streak-free glass, inside and out" with the drag slider.
  - Sections: services (inside, outside, tracks, screens), pricing per window, service area, [insurance], real reviews.
  - Florida angle: lovebug season, salt film on coastal glass, hard-water spots from sprinklers, spring pollen.
  - Primary CTA: "Book a window clean".
  - Look: clean blue-white, thin lines, no gradients.

### Gutter cleaning
- **Game: "Clear the gutter"**
  1. **Erase, debris** — scoop leaves, palm seeds and grit. Texture from "wet leaves in gutter" (mid-distance). Radius 36, goal 0.9.
  2. **Erase, flush** (`rinse: true`) — water flushes the run down the downspout; the drops fall away.
  3. **Custom, seam check** — drag a finger along the gutter; tap any sagging seam to mark it (DOM hotspots, keyboard arrows move the cursor).
- **Payoff & CTA:** clear run with a flow arrow down the downspout. Button: "Book gutter cleaning".
- **Photos to source:** eave and gutter run of a house (business's own first). Mask: the gutter band, hand-traced, narrow, checked by eye. Debris texture photo.
- **Randomize:** debris pile positions, sag points, the flush starting point.
- **Site (brief):**
  - Hero: "Gutters that actually drain" with a before/after photo.
  - Sections: services (cleaning, flushing, guard install), pricing by storey, service area, [insurance], reviews.
  - Florida angle: palm fronds and seed pods fill gutters fast; afternoon storms need working drains; roof and gutter inspection after hurricanes.
  - Primary CTA: "Get a free gutter quote".
  - Look: white and dark slate, plain layout.

### Exterior painting
- **Game: "Paint the house"**
  1. **Erase, chalk and mildew** — faded, chalky finish; texture from "faded chalky painted wall" (mid-distance).
  2. **Paint, primer** — reveal from a real photo of primed white wall. Goal 0.5.
  3. **Paint, body colour** (`radius: 40`) — reveal from a photo of the finished colour. Goal 0.6.
  4. **Paint, trim** (`radius: 20`) — fine brush on trim; photo of white trim. Goal 0.5.
- **Payoff & CTA:** whole house in colour; slider faded → finished. Button: "Get my painting estimate".
- **Photos to source:** house (business's own, before and after). Mask: rembg cutout of the house, then patch the roof and windows by hand. Colour photos from the same distance.
- **Randomize:** chalk patch positions, brush-stroke order, which wall starts first.
- **Site (brief):**
  - Hero: "Exterior paint that handles Florida sun" with the slider.
  - Sections: services (full exterior, trim, stucco, soffits), price per square foot, colour-consult steps, service area, [licence numbers], warranty text (real terms only), reviews.
  - Florida angle: UV fade and humidity mildew; many HOAs approve colour lists, so offer a palette check.
  - Primary CTA: "Book a colour consult".
  - Look: warm neutral palette with a clear accent, large colour swatches.

### Screen enclosure and pool cage repair, rescreening
- **Game: "Re-screen the cage"**
  1. **Erase, old screen** — rip out the torn screen. Texture from "torn window screen" (mid-distance); radius 40, goal 0.9.
  2. **Paint, new screen** — reveal from a real photo of fiberglass screen mesh at mid-distance. Goal 0.6.
  3. **Custom, spline the frame** — drag along the frame groove to lock the spline; the path must cover the full frame or it fails.
- **Payoff & CTA:** screen tight and clean, the cage bright. Slider old → new. Button: "Book a rescreen".
- **Photos to source:** pool cage or lanai (business's own). Mask: hand-traced panel polygon (the mesh is see-through, rembg fails). Screen photo as above.
- **Randomize:** tear positions and sizes, the spline path's start point, the screen weave flip.
- **Site (brief):**
  - Hero: "Pool cages rescreened, built for storms" with the slider.
  - Sections: services (rescreen, repair, new cages, patio enclosures), price per square foot, service area, [licence and insurance], warranty, reviews.
  - Florida angle: storm and hurricane damage, sand and lovebug holes, insect screen versus solar screen.
  - Primary CTA: "Get a free screen quote".
  - Look: aluminium grey, bright sky blue accent, plain type.

### Hurricane shutters and impact windows
- **Game: "Shutter the house"** (custom, no mask needed)
  1. **Custom, drag the shutters** — drag four shutter panels from the side of the photo onto their windows; they snap only when the window is covered.
  2. **Custom, lock the latches** — tap each latch in the order the manual shows. Keyboard: arrows select, Enter locks.
  3. **Custom, wind check** — a wind gauge rises; the house stays dry only if every window is covered. Keep the meter bounded.
- **Payoff & CTA:** house photo with the wind gauge pinned low and the storm sound off. Button: "Get a shutter quote".
- **Photos to source:** a house with windows and one with shutters (business's own first). Each window position is a fixed coordinate on the photo.
- **Randomize:** the storm intensity, the panel order in the tray, the latch sequence (shown each play).
- **Site (brief):**
  - Hero: "Storm-ready by Friday" with a short hurricane-prep timeline.
  - Sections: services (roll-down, accordion, panel and impact windows, doors), [Florida Product Approval or Miami-Dade NOA numbers], financing, service area, reviews.
  - Florida angle: wind-zone and code rules, insurance wind-mitigation credits, permit timing before the season.
  - Primary CTA: "Book a storm-prep visit".
  - Look: storm slate and warm signal orange, strong type.

### Paver sealing
- **Game: "Bring the patio back"**
  1. **Erase, grime and efflorescence** — dark grime and white haze; texture from "dirty paver patio" and "efflorescence paving" (mid-distance). Radius 36, goal 0.9.
  2. **Paint, sealer** (`radius: 40`) — reveal from a real photo of wet-look sealed pavers. Goal 0.6.
- **Payoff & CTA:** colour deepens with a wet-look sheen. Slider dull → sealed. Button: "Book a paver seal".
- **Photos to source:** paver patio (business's own first). Mask: hand-traced patio polygon, checked by eye. Textures as above.
- **Randomize:** grime and haze positions, sealer start point, texture flip.
- **Site (brief):**
  - Hero: "Pavers that stay rich in the Florida sun" with the slider.
  - Sections: services (clean, sand, seal, repair, re-levelling), price per square foot, sealer options, service area, [licence numbers], reviews.
  - Florida angle: sand joints wash out in rain, sealers need re-application after heavy rain or pressure washing, humidity mold.
  - Primary CTA: "Get a sealing quote".
  - Look: terracotta and stone grey, earthy but clean.

### Roofing
- **Game: "Re-roof the house"**
  1. **Erase, tear-off** — strip the old shingles; texture from "old asphalt shingles roof" (mid-distance). Radius 40, goal 0.9.
  2. **Custom, underlayment** — drag the underlayment roll across the deck; the strip must overlap the last one. Keyboard: arrows move a strip.
  3. **Paint, new shingles** (`radius: 36`) — reveal from a real photo of new asphalt shingles; coverage follows the staggered courses. Goal 0.6.
- **Payoff & CTA:** new roof in full colour; slider old → new. Button: "Book a roof inspection".
- **Photos to source:** house with a roof (business's own first). Mask: roof plane, hand-traced (rembg takes trees and sky). Textures as above.
- **Randomize:** tear-off start point, strip offsets, the new shingle colour shown on each play.
- **Site (brief):**
  - Hero: "Wind-rated roofs for Florida" with the slider.
  - Sections: services (shingle, tile, metal, repairs), pricing by square, process, warranties (real terms only), service area, [licence and insurance numbers], reviews.
  - Florida angle: wind ratings and code, permits, hurricane claims help, tile vs shingle choice.
  - Primary CTA: "Get a free roof inspection".
  - Look: charcoal and warm white, no gradients.

### Solar panel cleaning
- **Game: "Wash the panels"**
  1. **Erase, dust and pollen** (`strength: .5`) — yellow pollen and dust film; texture from "pollen dust on solar panel" (mid-distance). Radius 34, goal 0.9.
  2. **Erase, salt and droppings** — "bird droppings solar panel" texture; the dark cells stay dark. Goal 0.85.
  3. **Erase, rinse** (`rinse: true`) — water-only pass, with a power gauge climbing in the corner.
- **Payoff & CTA:** panels dark and clean, output gauge at 100%. Button: "Book a panel clean".
- **Photos to source:** array of panels on a roof (business's own first). Mask: hand-traced panel polygon per array. Textures as above.
- **Randomize:** dust and pollen pattern, dropping count and spots, water pass start.
- **Site (brief):**
  - Hero: "Clean panels, more sun hours" with the output gauge.
  - Sections: services (rinse, soft wash, inspection), price per panel, service area, [licence and insurance], reviews.
  - Florida angle: pollen season, salt spray near the coast, wash in the morning, since panels are too hot to rinse safely in the afternoon.
  - Primary CTA: "Get a free panel quote".
  - Look: solar blue and sun yellow, clean sans-serif.
