# Home interior niches

Built on `ServiceGame` (`assets/starter/service-game.js`) and the rules in `references/business-games.md`. "Custom" means a small canvas or DOM mechanic that also works with keyboard and touch. Every mess texture is a real free-licence photo, logged in `img/CREDITS.md`. Items in [brackets] are placeholders.

### House cleaning and maid service
- **Game: "Reset the kitchen"**
  1. **Erase, crumbs and dust** — sweep the counter; texture from "crumbs on kitchen counter" (mid-distance). Radius 34, goal 0.9.
  2. **Paint, spray cleaner** (`carryTo: 2`) — reveal from a real photo of a cleaner mist on a counter. Goal 0.6.
  3. **Erase, wipe** (`rinse: true`, empty fill) — the cleaner wipes off; streaks follow the wipe direction.
  4. **Erase, shine** (`strength: .4`) — buff the counter; a light haze photo lifts off. Goal 0.9.
- **Payoff & CTA:** kitchen counter bright, sparkle reveal. Slider dirty → clean. Button: "Book my first clean".
- **Photos to source:** clean kitchen (business's own first). Mask: counter and backsplash, hand-traced polygon (appliances and cabinets are not part of the wipe). Textures as above.
- **Randomize:** crumb positions and count, wipe start point, the streak direction.
- **Site (brief):**
  - Hero: "A home that stays reset" with the slider and a booking line.
  - Sections: services (standard, deep, move-out, recurring), price by bedroom count, service area, cleaner vetting in plain words, [insurance and bonding], reviews only if real.
  - Florida angle: sand and pollen tracked in from the lanai, humidity mold in showers, palmetto bugs and ant trails.
  - Primary CTA: "Book a clean".
  - Look: soft sea-green and warm white, rounded buttons, large photos.

### Carpet, tile and grout cleaning
- **Game: "Lift the traffic dirt"**
  1. **Erase, traffic dirt** — dark walkways on the carpet; texture from "dirty carpet traffic lane" (mid-distance). Radius 36, goal 0.9.
  2. **Paint, extraction shampoo** (`carryTo: 2`) — reveal from a real photo of foamy carpet shampoo. Goal 0.6.
  3. **Erase, extract** (`rinse: true`, `strength: .55`) — the hot-water extraction pulls the soil and shampoo out, streaks run to the edge.
- **Payoff & CTA:** carpet fibers bright, slider before / after. Button: "Book a deep clean".
- **Photos to source:** living room with carpet or tile (business's own first). Mask: floor area only, hand-traced polygon. Textures as above.
- **Randomize:** traffic-lane count and positions, shampoo start point, texture offset and flip.
- **Site (brief):**
  - Hero: "Carpets that come up brighter" with the slider.
  - Sections: services (carpet, tile and grout, upholstery, sealing), price per room, service area, drying-time note, [insurance], reviews.
  - Florida angle: sand grit wears carpet fibers, humid grout grows mold, pet odor in summer heat.
  - Primary CTA: "Book a carpet clean".
  - Look: fresh blue-white, plain sans-serif.

### Mold remediation
- **Game: "Contain and clean"**
  1. **Erase, mold on drywall** (`strength: .6`) — black mold on painted drywall; texture from "mold on painted wall" (mid-distance, no close-ups). Radius 34, goal 0.85.
  2. **Paint, containment and antimicrobial** — reveal from a real photo of a plastic-sheet barrier and a treated wall. Goal 0.5.
  3. **Erase, HEPA vacuum** — dust removed from the wall; texture from "dust on wall" (mid-distance). Goal 0.9.
- **Payoff & CTA:** wall clean, a clearance-reading meter reads low. Button: "Book a mold assessment".
- **Photos to source:** interior wall (business's own first). Mask: the wall panel, hand-traced polygon. Textures as above.
- **Randomize:** mold patch positions and shapes, the containment barrier start, dust spread.
- **Site (brief):**
  - Hero: "Find it, contain it, prove it's clear" with the meter.
  - Sections: services (inspection, remediation, post-test), price ranges, service area, [Florida mold licence and insurance numbers], process, reviews only if real.
  - Florida angle: humidity and A/C failures cause mold fast; insurers and lenders want post-test letters; remediation follows the state rules for licensed mold contractors.
  - Primary CTA: "Book an assessment".
  - Look: clinical clean, white and teal, no fear imagery.

### Water and flood damage restoration
- **Game: "Pull the water"**
  1. **Erase, standing water** (`strength: .6`, squeegee-style) — water on the floor; texture from "flooded room floor" (mid-distance). Radius 40, goal 0.9.
  2. **Erase, wet stain on the wall** — dark wet band; texture from "water stain wall" (mid-distance). Goal 0.85.
  3. **Paint, antimicrobial treatment** — reveal from a real photo of a fine antimicrobial mist on a wall (mid-distance, from the same angle as the room). Goal 0.5.
- **Payoff & CTA:** room dry, moisture meter reads green. Button: "Start my dry-out".
- **Photos to source:** flooded room (business's own, or stock "flooded room" with no identifiable people). Mask: floor and wall band, hand-traced polygon. Textures as above.
- **Randomize:** water spread, wall-stain shape and height, the order the stages are shown.
- **Site (brief):**
  - Hero: "Water out in hours, not days" with a moisture meter.
  - Sections: services (extraction, drying, content packout, mold prevention), 24/7 line, service area, [licence numbers], claims help, reviews.
  - Florida angle: storm and flash-flood events, humidity slows drying, documenting photos for insurers.
  - Primary CTA: "Call for emergency dry-out" as a click-to-call button.
  - Look: calm blue and grey, high contrast text, large phone button.

### Interior painting
- **Game: "Roll the room"**
  1. **Paint, cut in the corners** (`radius: 22`) — reveal from a real photo of a painted corner in the chosen colour. Goal 0.5.
  2. **Paint, roll the walls** (`radius: 40`) — reveal from a real photo of a painted wall. Goal 0.6.
  3. **Erase, peel the tape** — masking tape on trim; texture from "blue painters tape" (mid-distance). Goal 0.9.
- **Payoff & CTA:** room in colour, slider from bare to finished. Button: "Get my room quote".
- **Photos to source:** room (business's own first). Mask: wall polygons, hand-traced around doors and windows. Colour photos from the same distance.
- **Randomize:** brush-stroke order, which wall starts, tape positions.
- **Site (brief):**
  - Hero: "Clean lines, fast turnaround" with the slider.
  - Sections: services (interior, trim, cabinets, ceilings), price per room, colour consult, service area, [licence and insurance], warranty terms, reviews.
  - Florida angle: humidity slows drying, so schedule around rain season; light coastal colors hide salt marks; mold-resistant paint in bathrooms.
  - Primary CTA: "Book a painting estimate".
  - Look: warm neutrals with one accent, large colour swatches.

### Flooring
- **Game: "Lay the planks"**
  1. **Erase, old floor** — strip old carpet or tile; texture from "old carpet removed floor" (mid-distance). Radius 40, goal 0.9.
  2. **Custom, drag the planks** — drag planks into rows; each row's end joints must be at least a plank length apart. Keyboard: arrows select a plank, Enter places it.
  3. **Paint, finish** (hardwood only) — reveal from a real photo of finished oak flooring. Goal 0.6.
- **Payoff & CTA:** floor laid, staggered joints shown. Slider old → new. Button: "Get my floor quote".
- **Photos to source:** room with floor (business's own first). Mask: floor polygon, hand-traced. Plank and finish photos from the same angle.
- **Randomize:** plank colour and grain, row offsets, the first row's start wall.
- **Site (brief):**
  - Hero: "Floors that handle Florida humidity" with the slider.
  - Sections: services (LVP, tile, hardwood, sealing), price per square foot, moisture and subfloor check, service area, [licence numbers], warranty terms, reviews.
  - Florida angle: slab moisture, vapour barrier under floating floors, expansion gaps, sand and grit.
  - Primary CTA: "Book a free measure".
  - Look: oak and stone neutrals, plain type.

### Kitchen and bathroom remodel
- **Game: "Swap the look"**
  1. **Erase, old backsplash** — tile removed; texture from "old tile wall" (mid-distance). Radius 40, goal 0.9.
  2. **Paint, new tile** (`radius: 36`) — reveal from a real photo of white subway tile. Goal 0.6.
  3. **Custom, pick the finish** — tap a cabinet or hardware swatch; the scene recolours through a crossfade (keyboard: arrows then Enter).
- **Payoff & CTA:** new kitchen or bath, slider old → new. Button: "Book a design visit".
- **Photos to source:** kitchen or bath (business's own first). Mask: backsplash wall, hand-traced polygon. Tile and swatch photos.
- **Randomize:** tile pattern offset, which swatch is pre-highlighted, the demo start wall.
- **Site (brief):**
  - Hero: "Kitchens and baths built for humid air" with the slider.
  - Sections: services (kitchen, bath, showers, tile, cabinets), design steps, price ranges, service area, [licence and permit notes], warranty, reviews.
  - Florida angle: moisture-resistant board in wet areas, mold-resistant grout, HOA and permit timing.
  - Primary CTA: "Book a design visit".
  - Look: quiet neutrals with one accent, tile-grid dividers.

### Junk removal
- **Game: "Clear the garage"** (custom sort)
  1. **Custom, sort the items** — drag each item (a real cut-out photo) into bins: donate, recycle, haul. Keyboard: arrows select, Enter sorts. Wrong bin shakes it back.
  2. **Custom, load the truck** — drag the heavy items into the truck bed in the right order. A timer counts the loading time.
  3. **Erase, sweep the floor** — dust and debris texture from "garage floor dust" (mid-distance). Goal 0.9.
- **Payoff & CTA:** empty garage, total cleared. Button: "Book a junk pickup".
- **Photos to source:** cluttered garage (business's own first). Each item is a real photo cut out with rembg, not drawn. Mask: floor polygon.
- **Randomize:** item set and order, bin sizes, the sweep start.
- **Site (brief):**
  - Hero: "Gone today, quoted first" with a price line.
  - Sections: services (garage, estate, yard waste, storm debris), price by truck load, service area, recycling policy in plain words, [licence and insurance], reviews.
  - Florida angle: post-storm debris pickup, yard waste from palms, heat-sensitive items.
  - Primary CTA: "Get a same-day quote".
  - Look: bold yellow and dark grey, sturdy type.

### Moving
- **Game: "Pack the truck"** (custom fit)
  1. **Custom, pack the boxes** — drag boxes into the truck outline; heavy boxes go on the floor. A box that overlaps another is refused.
  2. **Paint, wrap the furniture** (`radius: 40`) — reveal from a real photo of a moving blanket over a sofa. Goal 0.6.
  3. **Erase, sweep the empty room** — dust and crumbs texture from "empty room floor" (mid-distance). Goal 0.9.
- **Payoff & CTA:** truck full and tidy, a load count. Button: "Get a moving quote".
- **Photos to source:** truck interior and room (business's own first). Box and furniture photos cut out with rembg.
- **Randomize:** box sizes and count, the wrap start, the sweep start.
- **Site (brief):**
  - Hero: "Moved with care, quoted fairly" with the load count.
  - Sections: services (local, long-distance, packing, storage), price by room, service area, [USDOT or state numbers where needed], insurance, reviews.
  - Florida angle: summer heat in trucks, storm-season moves, condo move-in rules and elevator slots.
  - Primary CTA: "Get a moving quote".
  - Look: friendly orange and navy, large type.

### Organizing
- **Game: "Clear the closet"** (custom sort)
  1. **Erase, floor clutter** — texture from "pile of clothes" (mid-distance). Radius 36, goal 0.9.
  2. **Custom, sort by category** — drag each item to keep, donate or toss. Keyboard: arrows select, Enter sorts.
  3. **Custom, label the bins** — tap each bin slot and type a label from a fixed list; the shelves fill in order.
- **Payoff & CTA:** neat closet with labelled bins. Slider before / after. Button: "Book an organizing visit".
- **Photos to source:** closet (business's own first). Mask: closet polygon. Clothes and item photos cut out with rembg.
- **Randomize:** clutter layout, item set, bin order.
- **Site (brief):**
  - Hero: "A closet that stays sorted" with the slider.
  - Sections: services (closets, pantries, garages, home offices), price per room, process, service area, reviews.
  - Florida angle: humidity in closets, mold-resistant bins, hurricane kit storage.
  - Primary CTA: "Book an organizing visit".
  - Look: sage green and cream, neat grid.
