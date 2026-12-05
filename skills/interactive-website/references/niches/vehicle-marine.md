# Vehicle and marine niches (Florida)

Shared rules for every game here. Engine and mask steps: `references/business-games.md`.
- Games run 20-60 s with 3-5 steps. Every step has keyboard, touch and "Skip to the result".
- Each photo is the business's own first. Stock fallbacks must be generic: no logos, no plates, no hull numbers, no identifiable faces. Log them in `img/CREDITS.md`.
- Masks come from `rembg` (`isnet-general-use`) and must fit the subject exactly.
- Every mess uses `Math.random` for position, density, flip and texture-crop offset, so no two plays match.

### Auto detailing
- **Game: "Wash the car"** — starter `detailerStages()`, 4 steps:
  1. **erase**: drag to pre-rinse road grime. Texture: `mudFill(mudImg)`, a wide "mud splash car" shot (Unsplash), not a macro.
  2. **paint**: spray snow foam. `foamPainter(foamImg)`, a real foam photo from the same angle (Unsplash "snow foam car"). `carryTo: 2`.
  3. **erase**: rinse off the soap. `fill: () => {}`, `rinse: true`, `strength: .55`.
  4. **erase**: buff swirl marks. Haze plus circular swirl strokes, clipped to the mask.
- **Payoff & CTA:** before/after slider on the same photo. Button: "Book a detail".
- **Photos to source:** dark or metallic sedan or SUV, 3/4 front view, no plate. Foam photo from the same angle. Mud photo, wide.
- **Randomize:** splatter spots and density, which side the grime starts on, the mud crop offset and flip, swirl angles.
- **Site (brief):**
  - Hero: the car half-washed, headline about Florida sun, salt and bugs.
  - Sections: packages, ceramic add-on, gallery, service area, booking.
  - Florida angle: salt air near the coast, UV fade, and a "before you drive north" winter detail for snowbirds.
  - Spanish toggle on the home page and the booking form.
  - No licence needed. Don't promise to remove paint defects.
  - CTA: "Book a detail". Colour: graphite and off-white, one warm accent. Type: condensed grotesk.

### Ceramic coating
- **Game: "Prep and seal the paint"** — 3 steps:
  1. **erase**: remove contamination spots (iron fallout, tree sap). Texture: a real photo of sap or bug spots on a panel shot at car-door distance. Use `mudFill`-style splatter with that crop.
  2. **erase**: polish out the haze. Same swirl fill as the detailer, with a higher `goal` for correction.
  3. **custom**: apply the coating. Paint-style sheen, and the player drags in long even passes. Show a "flash" timer and a bar that fills when the coat is even.
- **Payoff & CTA:** slider of the same panel, before (hazed) and after (glossy). Button: "Book a coating consult".
- **Photos to source:** dark coupe or SUV, door and fender panels. Sap-spot texture (Unsplash "tree sap car" or "bug splatter windshield").
- **Randomize:** spot positions and count, pass order, the sheen angle of the highlight.
- **Site (brief):**
  - Hero: a water bead on a black panel, headline about UV and salt protection.
  - Sections: what coating does and doesn't do, tiers, warranty terms, gallery, booking.
  - Florida angle: UV, heat cycles, salt, hurricane-season debris cleanup.
  - Warranty and durability claims need the product's own test data cited. Keep them honest.
  - Primary CTA: "Book a consult". Colour: deep blue-black with cool steel. Type: clean sans.

### Window tint
- **Game: "Pick the film"** — 3 steps:
  1. **custom**: slider "How dark?" from 5% to 70% light transmission. A real photo of a car on a Florida highway in sun. The photo darkens and glare drops as the player moves the slider.
  2. **custom**: legal check. A vertical marker shows the Florida minimums (front side windows must allow at least 28% light; verify current Fla. Stat. 316.2953). The slider locks the wrong choices and explains why.
  3. **paint**: apply film to the windows. Stamp a real dark-tint photo through `foamPainter`-style reveal, masked to the glass only.
- **Payoff & CTA:** split view of the car with and without film, plus the heat-rejection number from the film maker's spec sheet. Button: "Book a tint".
- **Photos to source:** car side and 3/4 view with glass visible, no plate (Unsplash "car windows sunlight"). Dark tint texture from a shop-neutral photo of film or glass.
- **Randomize:** the sun angle and glare spot each play, the film starting shade, the mask on which windows are shown.
- **Site (brief):**
  - Hero: sunlit windshield, headline about heat and glare, with a legal note.
  - Sections: film types, heat and UV numbers, Florida limits, warranty, booking.
  - Florida angle: heat, UV, and the front-side 28% rule. Say it clearly.
  - Show each film's own stated numbers. Don't invent heat-rejection figures.
  - Primary CTA: "Book a tint". Colour: charcoal with a sun-yellow highlight. Type: wide grotesk.

### Paint protection film (PPF)
- **Game: "Lay the film"** — 3 steps:
  1. **erase**: pick off stone chips and bug spots from the front bumper. Texture: chip and spot photos at car-panel scale.
  2. **custom**: roll the film. The player drags a film strip across the hood. Edges snap to the panel outline. Random bubbles appear; clicking or tapping one squeegees it out. Keyboard: arrows move the strip, Enter squeegees.
  3. **paint**: buff the edges until the film blends. Clear sheen on the edge mask only.
- **Payoff & CTA:** before and after slider of the nose, with a close-up of chips stopped by the film. Button: "Book a PPF quote".
- **Photos to source:** front bumper and hood, dark or white car (Unsplash "front bumper car close"). Chip and bug-spot textures.
- **Randomize:** chip and spot placement, bubble count and position, the strip's start edge.
- **Site (brief):**
  - Hero: a close-up of the nose, headline about stone chips.
  - Sections: coverage map (full front, track pack, full car), self-heal explanation, warranty, booking.
  - Florida angle: highway speeds on I-75 and I-95, gravel and bug splatter, and salt spray near the coast.
  - Sell protection, not invisibility. Show the warranty terms the manufacturer gives.
  - Primary CTA: "Get a PPF quote". Colour: brushed steel and white. Type: thin sans.

### Mobile mechanic
- **Game: "Check the engine bay"** — 3 steps:
  1. **custom**: tap-to-inspect hotspots on a real engine-bay photo: battery terminals, oil cap, coolant reservoir, serpentine belt. Each tap reads a one-line note. Keyboard: Tab cycles the hotspots, Enter inspects.
  2. **custom**: drag the part into its slot, for example a new battery onto the tray. The part is a cutout of a real part photo. It snaps only when it's the right slot.
  3. **erase**: wipe the dipstick and the oil fill with a dirt layer from `mudFill`, then reveal the clean cap.
- **Payoff & CTA:** the engine bay side by side, sorted and tidy. Button: "Book a visit".
- **Photos to source:** a clean, mid-size engine bay with no brand badge in focus (Unsplash "engine bay"). Part cutouts from real photos on a plain background.
- **Randomize:** which hotspot is the problem each play, the part's slot order, grime placement.
- **Site (brief):**
  - Hero: "We come to your driveway", the van in a real driveway with no plates.
  - Sections: services, price guide (honest "starts at"), service area, reviews, booking.
  - Florida angle: heat-stressed batteries, A/C repairs, and mobile service for condo parking lots.
  - Florida shops need a business tax receipt for each county served. Check locally.
  - Primary CTA: "Book a visit". Colour: safety orange on asphalt grey. Type: utility sans.

### Auto body and collision
- **Game: "Sand, prime, match"** — 3 steps:
  1. **erase**: sand off the rust and scuff layer. Texture: a real photo of rust or scuff at panel scale, through `mudFill`.
  2. **paint**: spray the grey primer. Reveal a real primer photo with a `foamPainter`-style brush, no `carryTo`.
  3. **paint**: spray the colour coat. A real photo of a matched paint panel, with a "colour match" meter that fills as the player covers the repair.
- **Payoff & CTA:** the repaired panel next to the untouched one. Button: "Get a free estimate".
- **Photos to source:** a car door with a light scuff (Unsplash "car door scratch"). Primer and colour-panel photos of your own work, if you have them.
- **Randomize:** scuff position and length, the order the player covers it, the colour-match meter's target.
- **Site (brief):**
  - Hero: a repaired door in soft light, headline about straight repairs.
  - Sections: insurance claims help, repair steps, warranty, gallery, estimate form.
  - Florida angle: parking-lot dings in busy Tampa and Miami, and hail and hurricane-debris damage claims.
  - Insurance talk: say you work with direct-pay and insurer claims. Don't promise the insurer will pay.
  - Primary CTA: "Get an estimate". Colour: dark metal with a bright body-shop yellow. Type: heavy grotesk.

### Tire shop
- **Game: "Check the tread and the lugs"** — 3 steps:
  1. **custom**: the penny test. Drag a penny across a real tire tread photo. The tread depth shows as a bar. Keyboard: arrows slide the penny.
  2. **custom**: sort the tyres by use. Drag real tyre cutouts into "all-season", "wet", "heat" bins. Wrong bins get a short explanation.
  3. **custom**: torque the lugs in star order. Tap the lug nut pattern from a real wheel photo. A wrong order shows a warning. The right order turns each nut green.
- **Payoff & CTA:** a tread depth readout and a "safe to drive" call, with an honest note about the test. Button: "Book a tire check".
- **Photos to source:** a tyre tread close-up and a wheel face with five lug nuts (Unsplash "tire tread", "lug nuts wheel").
- **Randomize:** tread wear level each play, which bin a tyre cutout belongs to, the lug nut pattern.
- **Site (brief):**
  - Hero: a tyre and the headline "Ready for the wet season".
  - Sections: tyre types, alignment, puncture repair, price list, hours, booking.
  - Florida angle: summer heat blow-outs, rainy-season tread, rental-car tyres on I-4 and I-95.
  - Show tread-depth standards as the law says, and check the current rule.
  - Primary CTA: "Book a tire check". Colour: asphalt with a clean white and a safety-yellow accent. Type: blunt grotesk.

### Boat detailing
- **Game: "Bring the hull back"** — 3 steps:
  1. **erase**: wipe off salt crust. Texture: a real salt-crust photo on white fibreglass, through `mudFill`.
  2. **erase**: lift the waterline algae. Texture: a real green-grime photo at hull scale.
  3. **paint**: apply the protectant. A real sheen photo through `foamPainter`, masked to the hull.
- **Payoff & CTA:** before and after of the hull, with the waterline line visible. Button: "Book a boat detail".
- **Photos to source:** white centre console or cuddy cabin, side view. Crop out the hull ID and registration numbers. Use Unsplash "boat hull" for scale.
- **Randomize:** salt patch positions, the waterline height, which side the crust starts on.
- **Site (brief):**
  - Hero: a clean hull at a Florida marina.
  - Sections: hull, deck, canvas, engine flush, packages, booking.
  - Florida angle: salt every trip, dock-side service at Stuart, Fort Myers and Naples marinas, and hurricane-season haul-out.
  - Marina rules differ per dock. Check before you promise on-site work.
  - Primary CTA: "Book a detail". Colour: navy and seafoam. Type: rounded sans.

### Boat rental
- **Game: "Pre-departure check"** — 3 steps:
  1. **custom**: drag safety gear onto a real boat deck photo: life vests, fire extinguisher, first aid kit, flares. Each one snaps to its locker. Keyboard: Tab selects an item, arrows move it, Enter drops it.
  2. **custom**: tap the inspection points: fuel line, bilge, steering, horn. Random ones are "not ok", which the player must spot.
  3. **erase**: wipe the dew off the seats before the family arrives. Texture: real dew or spray photo, `mudFill`-style.
- **Payoff & CTA:** "Ready to go" card with the checklist done, plus a short safety brief. Button: "Reserve a boat".
- **Photos to source:** a clean deck photo with no names on the hull (Unsplash "boat deck"). Gear cutouts from real photos on plain backgrounds.
- **Randomize:** which gear is missing, which inspection point is wrong, dew placement.
- **Site (brief):**
  - Hero: a family on a rented pontoon at sunset, with no faces showing if they are identifiable.
  - Sections: boats and sizes, rules, safety, price list, reservation.
  - Florida angle: rentals on the Intracoastal and in the Keys, boater safety ID rules (FWC), and afternoon storms.
  - Check the rules that apply to your boat size and the FWC boater-safety requirements before you rent to anyone.
  - Primary CTA: "Reserve a boat". Colour: sun-faded blue and white. Type: rounded sans.

### Marine mechanic
- **Game: "Flush and service"** — 3 steps:
  1. **custom**: attach the salt-water flush. Drag the hose onto the engine's flush port in a real outboard photo. The port glows when it lines up.
  2. **custom**: change the oil. Tap the drain plug and the oil fill in the right order.
  3. **erase**: wipe off the salt and grime on the cowling. Texture: `mudFill` with a real salt-grime photo.
- **Payoff & CTA:** a clean outboard with the service sticker. Button: "Book a service".
- **Photos to source:** outboard motor side view, with no brand logo in focus (Unsplash "outboard motor"). Crop out the badge.
- **Randomize:** which port the hose needs, the order of the oil steps, grime placement.
- **Site (brief):**
  - Hero: an outboard on a dock with the headline "Salt water is hard on engines".
  - Sections: service list, flush after every trip, winterizing, pickup and delivery, booking.
  - Florida angle: salt water on every trip, summer heat, and storm-season haul-out.
  - Warranties and service bulletins are the manufacturer's. Don't promise coverage.
  - Primary CTA: "Book a service". Colour: marine green and steel. Type: industrial sans.

### Golf cart sales and service
- **Game: "Clean and customise"** — 3 steps:
  1. **erase**: brush off the sand and dust. Texture: a real beach-sand photo through `mudFill`.
  2. **paint**: re-dress the seats. A real photo of new vinyl seat fabric through `foamPainter`.
  3. **custom**: choose add-ons. Drag an LED light bar, a roof, and a lift kit onto the cart. Each one shows its price band.
- **Payoff & CTA:** before and after of the cart, with the price band shown as a range. Button: "Build your cart".
- **Photos to source:** golf cart 3/4 view on a sunny street, no logos (Unsplash "golf cart"). Sand and vinyl textures.
- **Randomize:** sand layout, seat colour order, the add-on that appears first.
- **Site (brief):**
  - Hero: a cart on a Florida street with palm shadows.
  - Sections: new and used, service, add-ons, financing with a disclaimer, service area.
  - Florida angle: golf-cart rules change by city. Many coastal towns allow street use with conditions, so check your city's ordinance.
  - Financing: show lender terms and the required disclosures.
  - Primary CTA: "Book a service". Colour: sunny yellow and palm green. Type: friendly sans.

### RV storage
- **Game: "Park your rig"** — 3 steps:
  1. **custom**: pick the bay from a real aerial photo of the storage lot. Bays are hotspots. Tap one to see the size and price band.
  2. **custom**: drive the RV in. Drag a rig cutout along a path between the lanes. Bumping a wall resets the attempt, with a hint.
  3. **custom**: secure the rig. Tap the tie-down points on the cutout: wheel chocks, stabilizers, and the hurricane straps.
- **Payoff & CTA:** the rig parked and tied down, with a "storm ready" badge. Button: "Reserve a bay".
- **Photos to source:** aerial of a fenced lot, with no other company's sign in view (Unsplash "RV storage aerial"). RV cutout from a real photo on a plain background.
- **Randomize:** which bays are free, the path's start lane, the tie-down points.
- **Site (brief):**
  - Hero: the lot from above, with the headline "Dry, fenced, hurricane-ready".
  - Sections: bay sizes, gate and camera, storm plan, rates, booking.
  - Florida angle: hurricane tie-down rules, summer heat in the bays, and snowbirds who store rigs for the summer.
  - Show the storm plan you actually follow. Don't promise the rig stays dry.
  - Primary CTA: "Reserve a bay". Colour: sand and sky blue. Type: plain sans.

### Car wrap
- **Game: "Peel and lay the wrap"** — 3 steps:
  1. **erase**: strip the old colour. A real photo of an old matte paint or wrap texture, through `mudFill`, lifting to the colour underneath.
  2. **paint**: lay the new vinyl. A real vinyl colour photo through `foamPainter`, masked to the body panels.
  3. **custom**: trim the edges. The player drags along the panel edge. The trim line follows the mask, and a wobble counts as a crooked edge.
- **Payoff & CTA:** before and after slider of the car, with the new colour in matte or gloss. Button: "Get a wrap quote".
- **Photos to source:** a car with a plain body colour and no badges in focus (Unsplash "car side profile"). A real vinyl wrap sample photo; crop any logo.
- **Randomize:** which panel the player starts on, the wrap pattern's flip and offset, the trim line's wobble.
- **Site (brief):**
  - Hero: a matte wrapped car in Florida sun.
  - Sections: colours and finishes, full and partial wraps, care guide, gallery, quote.
  - Florida angle: sun fade on dashboards, heat on vinyl edges, and hurricane-season debris.
  - Brand wraps need the client's own logo. Don't show a rival brand as an example.
  - Primary CTA: "Get a wrap quote". Colour: bold accent over matte black. Type: wide sans.
