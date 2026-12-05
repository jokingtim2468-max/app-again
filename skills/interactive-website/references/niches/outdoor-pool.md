# Outdoor and pool niches

Built on `ServiceGame` (`assets/starter/service-game.js`) and the rules in `references/business-games.md`. "Custom" means a small canvas or DOM mechanic that also works with keyboard and touch. Every mess texture is a real free-licence photo, logged in `img/CREDITS.md`. Items in [brackets] are placeholders.

### Pool cleaning and service
- **Game: "Clear the pool"**
  1. **Erase, leaves and debris** — skim the surface; texture from "leaves floating on pool water" (mid-distance). Radius 36, goal 0.9.
  2. **Erase, algae on the tile line** (`strength: .5`) — dark green film; texture from "algae pool tile" (mid-distance, no macro). Goal 0.85.
  3. **Erase, green water** (`strength: .4`, `rinse: true`) — the green tint lifts and the water clears. Goal 0.9.
- **Payoff & CTA:** water crystal blue, sparkle. Slider green → clear. Button: "Book weekly pool service".
- **Photos to source:** pool (business's own first). Mask: water surface polygon, hand-traced, not rembg. Textures as above.
- **Randomize:** leaf count and positions, algae line position, the green-water start point.
- **Site (brief):**
  - Hero: "Crystal water every week" with the slider.
  - Sections: plans (weekly, bi-weekly, one-off), pricing per month, service area, chemical and equipment notes, [licence and insurance], reviews.
  - Florida angle: summer algae blooms after storms, Saharan dust and lovebugs, sand from landscaping, lanai screen debris.
  - Primary CTA: "Start my pool plan".
  - Look: pool aqua and white, bold sans-serif, large photos.

### Pool resurfacing
- **Game: "Re-plaster the pool"**
  1. **Erase, old stains and flaking plaster** — texture from "old pool plaster stain" (mid-distance). Radius 40, goal 0.9.
  2. **Paint, new finish** (`radius: 40`) — reveal from a real photo of a new pebble pool finish. Goal 0.6.
  3. **Custom, fill with water** — drag a water-level slider up the wall to the skimmer line; the pool photo fills as it goes.
- **Payoff & CTA:** pool refilled, finish sparkling. Slider old → new. Button: "Get a resurfacing quote".
- **Photos to source:** pool interior (business's own first). Mask: pool interior polygon, hand-traced. Plaster and pebble photos from the same distance.
- **Randomize:** stain positions, finish texture offset, the water-level start.
- **Site (brief):**
  - Hero: "Re-plaster and pebble finishes for Florida pools" with the slider.
  - Sections: services (plaster, pebble, quartz, tile), price per square foot, timeline in weeks, service area, [licence numbers], warranty terms, reviews.
  - Florida angle: high water table and hydrostatic pressure, summer heat on finishes, pool permits and cage rules.
  - Primary CTA: "Get a free resurfacing quote".
  - Look: aqua and deep navy, clean lines.

### Lawn care
- **Game: "Mow the lawn"**
  1. **Erase, tall grass** — overgrown patches; texture from "overgrown grass lawn" (mid-distance). Radius 38, goal 0.9.
  2. **Erase, weeds** (`radius: 28`) — dandelions and clover; texture from "weeds in lawn" (mid-distance). Goal 0.85.
  3. **Erase, clippings** (`rinse: true`) — blow the clippings off; grass clipping texture from "grass clippings" (mid-distance). Goal 0.9.
- **Payoff & CTA:** stripes shown on the lawn. Slider before / after. Button: "Book my lawn plan".
- **Photos to source:** lawn with house (business's own first). Mask: lawn polygon, hand-traced. Textures as above.
- **Randomize:** patch positions, weed count, clipping spread and stripe direction.
- **Site (brief):**
  - Hero: "A lawn that looks like the good house on the block" with the slider.
  - Sections: plans (mow, edge, fertilize, weed), price per visit, service area, [licence and insurance], reviews.
  - Florida angle: St. Augustine, Bahia and Zoysia grass types, chinch bugs and brown patch in summer, sandy soil, HOA mowing heights.
  - Primary CTA: "Start my lawn plan".
  - Look: grass green and cream, simple layout.

### Landscaping
- **Game: "Plant the bed"**
  1. **Erase, weeds and old mulch** — texture from "weeds garden bed" (mid-distance). Radius 36, goal 0.9.
  2. **Paint, fresh mulch** (`radius: 40`) — reveal from a real photo of dark hardwood mulch. Goal 0.6.
  3. **Custom, plant the shrubs** — drag each shrub from a tray to a marked spot; spacing rings show if it is too close.
- **Payoff & CTA:** bed finished with shrubs. Slider before / after. Button: "Get a landscape plan".
- **Photos to source:** garden bed (business's own first). Mask: bed polygon, hand-traced. Shrub photos cut out with rembg.
- **Randomize:** weed layout, mulch texture offset, shrub set and spot order.
- **Site (brief):**
  - Hero: "Beds that stay full all year" with the slider.
  - Sections: services (design, planting, mulch, hardscape), price per bed, service area, [licence numbers], reviews.
  - Florida angle: Florida-friendly native plants, salt tolerance near the coast, drought rules on watering, sandy soil amendment.
  - Primary CTA: "Get a free design call".
  - Look: leafy green and warm brown, friendly serif headings.

### Tree trimming
- **Game: "Trim the canopy"** (custom sort)
  1. **Custom, dead and crossing branches** — tap the dead or crossing branches to cut them; live branches stay. A wrong tap costs a point.
  2. **Custom, clear the line** — drag the branches near the power line away from it; keyboard: arrows select, Enter moves.
  3. **Erase, clean-up** — leaves and sawdust texture from "tree trimmings on lawn" (mid-distance). Goal 0.9.
- **Payoff & CTA:** tree shaped and open, with a safety score. Button: "Book a tree trim".
- **Photos to source:** tree in a yard (business's own first). Each branch is a real photo cut out with rembg. Mask: tree cutout by rembg, checked by eye.
- **Randomize:** branch set and position, which are dead, the power-line position.
- **Site (brief):**
  - Hero: "Safe, shaped trees after storm season" with the score.
  - Sections: services (trim, removal, storm clean-up, palm trimming), price by tree, service area, [licence and insurance numbers], reviews.
  - Florida angle: palm trimming (not hurricane cuts), storm damage, local permits for protected trees, power-line clearance.
  - Primary CTA: "Get a free tree estimate".
  - Look: forest green and sky blue, rugged type.

### Irrigation and sprinklers
- **Game: "Fix the zones"** (custom placement)
  1. **Erase, dry patches** — brown spots on the lawn; texture from "dry brown lawn patch" (mid-distance). Radius 36, goal 0.9.
  2. **Custom, place the heads** — drag each sprinkler head onto the map; the coverage circle fills the lawn and the score rises. Keyboard: arrows move, Enter places.
  3. **Custom, set the run time** — a slider sets how long each zone runs; too long shows puddles on the lawn.
- **Payoff & CTA:** lawn green and even, coverage meter 100%. Button: "Book an irrigation check".
- **Photos to source:** lawn (business's own first). Mask: lawn polygon. Brown patch photo from the same distance.
- **Randomize:** dry patch positions, head map layout, the zone order.
- **Site (brief):**
  - Hero: "Even water, lower bills" with the coverage meter.
  - Sections: services (checks, repairs, new zones, smart controllers), price per zone, service area, [licence numbers], reviews.
  - Florida angle: local watering restrictions, rain sensors required on automatic systems, reclaimed water hookups, sandy soil needs short runs.
  - Primary CTA: "Book an irrigation check".
  - Look: water blue and lawn green, clean sans-serif.

### Pest control (including termite tenting and mosquito)
- **Game: "Seal the house"** (custom hotspots, then paint)
  1. **Custom, find the gaps** — tap six entry points: a door sweep, window seal, pipe penetration, weep hole, vent, garage gap. Each hotspot shows a fact when found.
  2. **Paint, caulk** (`radius: 26`) — reveal from a real photo of exterior caulk sealing a gap. Goal 0.6.
  3. **Custom, the perimeter** — drag a sprayer along the house base to treat a band; the band turns from grey to treated as it passes.
- **Payoff & CTA:** house sealed, count of gaps left 0. Button: "Book a free inspection".
- **Photos to source:** house base and wall (business's own first). Mask: house wall and base band, hand-traced. Caulk photo at the same distance.
- **Randomize:** gap positions and which six are used, the sprayer path start.
- **Site (brief):**
  - Hero: "Pests out, gaps sealed" with the gap count.
  - Sections: services (general pest, termite, tenting, mosquito, rodents, ants), plans, service area, [FDACS pest control licence number], warranty terms, reviews.
  - Florida angle: palmetto bugs, fire ants, Formosan termites, mosquitoes after rain, lovebugs; termite tenting needs advance notice and a pet and plant plan.
  - Primary CTA: "Book a free inspection".
  - Look: calm green and white, no creepy bug imagery.

### Lawn fertilization
- **Game: "Feed the lawn"**
  1. **Paint, granules** (`carryTo: 2`) — spread the granules; reveal from a real photo of fertilizer granules on grass. Goal 0.6.
  2. **Erase, water in** (`rinse: true`, `strength: .5`) — water washes the granules into the lawn. Goal 0.9.
- **Payoff & CTA:** lawn deep green. Slider pale → green. Button: "Book my fertilization".
- **Photos to source:** lawn (business's own first). Mask: lawn polygon, hand-traced. Granule photo from the same distance.
- **Randomize:** spread pattern, water-in start, the lawn's pale-patch positions.
- **Site (brief):**
  - Hero: "Feeding schedules for Florida grass" with the slider.
  - Sections: plans, price per application, service area, [licence numbers], reviews.
  - Florida angle: many Florida counties and cities restrict nitrogen and phosphorus in the rainy season, so the schedule must follow the local ordinance.
  - Primary CTA: "Book a feeding".
  - Look: lawn green, plain type.

### Sod installation
- **Game: "Lay the sod"** (custom drag and fill)
  1. **Erase, bare soil and weeds** — texture from "bare soil weeds" (mid-distance). Radius 38, goal 0.9.
  2. **Custom, drag the sod rolls** — drag each roll into the bare patch; staggered joints score higher, gaps show as holes. Keyboard: arrows select, Enter places.
  3. **Paint, water it in** (`radius: 40`) — reveal from a real photo of fresh green sod. Goal 0.6.
- **Payoff & CTA:** green lawn laid. Slider bare → sod. Button: "Get a sod quote".
- **Photos to source:** yard (business's own first). Mask: yard polygon, hand-traced. Sod photo from the same distance.
- **Randomize:** roll sizes, which patch starts, the water-in pattern.
- **Site (brief):**
  - Hero: "Instant lawn, watered right" with the slider.
  - Sections: grass types (St. Augustine, Zoysia, Bermuda), price per square foot, install steps, service area, reviews.
  - Florida angle: sod works best in the warm season, daily watering for the first weeks, sandy soil prep.
  - Primary CTA: "Get a sod quote".
  - Look: fresh green and earth brown.

### Fencing
- **Game: "Set the posts"** (custom level)
  1. **Custom, dig the holes** — tap the marked spots to dig; each hole must reach the depth line on the gauge.
  2. **Custom, plumb the post** — drag the post until the level bubble sits in the middle, then hold to set the concrete.
  3. **Paint, stain** (`radius: 40`) — reveal from a real photo of stained cedar fence boards. Goal 0.6.
- **Payoff & CTA:** straight fence with a sheen. Slider raw → stained. Button: "Get a fence quote".
- **Photos to source:** fence line (business's own first). Mask: fence panel polygon, hand-traced. Stain photo at the same distance.
- **Randomize:** post spacing, hole depths, the stain start point.
- **Site (brief):**
  - Hero: "Straight, solid, built for wind" with the level bubble.
  - Sections: services (wood, vinyl, aluminium, chain link, gates), price per linear foot, survey and permit steps, service area, [licence numbers], reviews.
  - Florida angle: wind-load and code, salt air corrodes cheap hardware, HOA height and colour rules, property survey before digging.
  - Primary CTA: "Get a fence quote".
  - Look: cedar brown and steel grey.

### Dock and seawall building
- **Game: "Build the dock"** (custom build)
  1. **Custom, drive the pilings** — tap each piling to drive it; the depth gauge stops at the seabed line.
  2. **Custom, lay the stringers** — drag each stringer across the pilings; it snaps to the tops.
  3. **Custom, decking boards** — drag boards across the stringers, staggering the joints. Keyboard: arrows select, Enter places.
  4. **Paint, finish** — reveal from a real photo of a sealed composite or treated dock deck. Goal 0.6.
- **Payoff & CTA:** dock finished over the water. Button: "Book a dock consult".
- **Photos to source:** waterfront with dock or seawall (business's own first). Mask: dock or wall polygon, hand-traced. Deck photo at the same distance.
- **Randomize:** piling positions, board colour and grain, the first board's start.
- **Site (brief):**
  - Hero: "Docks and seawalls built for salt water" with the build gauge.
  - Sections: services (docks, seawalls, boat lifts, repairs), price per foot, permit steps, service area, [licence and insurance numbers], reviews.
  - Florida angle: state and county permits for waterfront work, marine-grade fasteners, storm surge, manatee-zone rules.
  - Primary CTA: "Book a waterfront consult".
  - Look: deep teal and weathered wood.

### Artificial turf
- **Game: "Roll out the turf"**
  1. **Erase, natural grass** — texture from "grass clippings" (mid-distance). Radius 40, goal 0.9.
  2. **Paint, turf fibers** (`radius: 40`) — reveal from a real photo of green synthetic turf. Goal 0.6.
  3. **Paint, infill** (`radius: 30`) — reveal from a real photo of rubber infill between fibers. Goal 0.5.
- **Payoff & CTA:** yard fully turf, the fiber sheen. Slider grass → turf. Button: "Get a turf quote".
- **Photos to source:** yard (business's own first). Mask: yard polygon, hand-traced. Turf and infill photos at the same distance.
- **Randomize:** clipping spread, turf colour tone, infill start point.
- **Site (brief):**
  - Hero: "Green that never needs mowing" with the slider.
  - Sections: products (pet, play, putting), price per square foot, install steps, service area, [licence numbers], warranty terms, reviews.
  - Florida angle: heat on the surface (cool-turf options, shade), sand and drainage base, pet cleanup.
  - Primary CTA: "Get a turf quote".
  - Look: fresh green and sun-warm accent.
