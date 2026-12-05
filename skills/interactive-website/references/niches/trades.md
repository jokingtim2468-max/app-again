# Trades niches

Built on `ServiceGame` (`assets/starter/service-game.js`) and the rules in `references/business-games.md`. "Custom" means a small canvas or DOM mechanic that also works with keyboard and touch. Every mess texture is a real free-licence photo, logged in `img/CREDITS.md`. Items in [brackets] are placeholders. Trade games teach the real steps; never show a live electrical or gas hazard as the fun part.

### HVAC and AC repair
- **Game: "Fix the AC"**
  1. **Custom, find the fault** — tap the condenser parts in order: dirty coil, capacitor, fan motor, filter. Each correct tap shows what it does. Keyboard: arrows move between parts, Enter taps.
  2. **Erase, dirty coil** (`strength: .5`, `radius: 34`) — grime on the fins; texture from "dirty AC condenser coils" (mid-distance). Goal 0.85.
  3. **Custom, set the thermostat** — drag the dial to the target temperature; the room photo cools as the dial moves.
- **Payoff & CTA:** unit running, room at target. Button: "Book a same-day tune-up".
- **Photos to source:** condenser unit on a pad (business's own first). Mask: unit cutout by rembg, checked by eye, since the unit is a clean object. Coil photo at mid-distance.
- **Randomize:** which part is faulty, grime pattern, thermostat target.
- **Site (brief):**
  - Hero: "Cool air when Florida needs it" with a quick-book line.
  - Sections: services (repair, tune-up, install, duct), price ranges, SEER2 efficiency note, financing, service area, [state licence number], reviews.
  - Florida angle: heat and humidity load, 24-hour emergency line, sizing for humid climate, hurricane-season backup.
  - Primary CTA: "Book a same-day repair".
  - Look: cool blue and warm white, big phone button.

### Plumbing
- **Game: "Stop the leak"**
  1. **Erase, water on the floor** (`strength: .6`) — the puddle shrinks; texture from "water puddle on tile floor" (mid-distance). Radius 36, goal 0.9.
  2. **Paint, seal the joint** (`radius: 24`) — reveal from a real photo of plumber's tape on a threaded fitting. Goal 0.5.
  3. **Custom, tighten the fitting** — turn the wrench in steps until the torque mark lines up. Keyboard: Enter turns.
- **Payoff & CTA:** dry floor, pressure gauge steady. Button: "Book a plumber".
- **Photos to source:** under-sink or pipe (business's own first). Mask: pipe area, hand-traced. Puddle and tape photos at mid-distance.
- **Randomize:** leak position, puddle size, which fitting leaks.
- **Site (brief):**
  - Hero: "Leaks found and fixed the first visit" with the gauge.
  - Sections: services (repair, drain, water heater, repipe, sewer), price ranges, 24-hour line, service area, [state licence number], reviews.
  - Florida angle: hard water scale, slab leaks, tropical storm backflow, polybutylene and galvanized replacement.
  - Primary CTA: "Call for emergency plumbing".
  - Look: steel blue and warm white, clear icons.

### Electrician
- **Game: "Wire the outlet"** (custom wiring)
  1. **Custom, kill the breaker** — tap the right breaker on a panel photo; a wrong one shows a warning. Keyboard: arrows select, Enter flips.
  2. **Custom, match the wires** — drag each wire to its terminal: black hot, white neutral, green or bare ground. A wrong colour snaps back.
  3. **Custom, test it** — a tester light goes green only when the outlet is correct and the breaker is back on.
- **Payoff & CTA:** outlet live and tested, tester green. Button: "Book a licensed electrician".
- **Photos to source:** panel and outlet (business's own first). Mask: panel and outlet photo, hand-traced. Wire colours are drawn as simple terminal labels on the real photo.
- **Randomize:** which breaker, wire order, the tester's first reading.
- **Site (brief):**
  - Hero: "Safe power, done to code" with the tester.
  - Sections: services (repairs, panels, EV chargers, lighting, surge protection), price ranges, service area, [state licence number], permit and inspection steps, reviews.
  - Florida angle: GFCI outlets near pools and wet areas, surge protection for lightning, hurricane backup power.
  - Primary CTA: "Book an electrician".
  - Look: safety yellow with dark slate, plain type.

### Generator install
- **Game: "Power the house"** (custom layout)
  1. **Custom, place the generator** — drag the unit onto the pad; it must sit outside, away from doors and windows by the manufacturer's distance. Red zones refuse a drop.
  2. **Custom, connect the transfer switch** — drag the gas line and the cable to their marked ports. Keyboard: arrows select, Enter connects.
  3. **Custom, test the switch** — flip the switch; the house lights come on in rooms one at a time.
- **Payoff & CTA:** lights on, transfer switch confirmed. Button: "Book a generator install".
- **Photos to source:** house with a side yard (business's own first). Mask: house and pad area, hand-traced. Generator photo cut out with rembg.
- **Randomize:** pad position within the allowed zone, room order, switch fault that the player must clear (optional).
- **Site (brief):**
  - Hero: "Whole-home backup for storm season" with the lights.
  - Sections: services (standby, portable, transfer switch, gas and propane), price ranges, service area, [licence and permit numbers], maintenance plans, reviews.
  - Florida angle: hurricane outages, load sizing for A/C, permits and HOA rules on placement, propane and natural gas options.
  - Primary CTA: "Get a backup power quote".
  - Look: steel grey and storm amber.

### Garage doors
- **Game: "Balance the door"** (custom slider)
  1. **Custom, lift and check the balance** — drag the door halfway up and let go; it must stay still. Keyboard: arrows lift, Enter releases.
  2. **Custom, tune the springs** — turn the spring tension until the door holds; each turn shows a mark on the gauge.
  3. **Erase, rust on the track** (`radius: 28`) — texture from "rusty garage door track" (mid-distance). Goal 0.9.
- **Payoff & CTA:** door balanced and still halfway up. Button: "Book a door service".
- **Photos to source:** garage door (business's own first). Mask: door panel polygon, hand-traced. Rust photo at mid-distance.
- **Randomize:** spring tension start, rust pattern, track length.
- **Site (brief):**
  - Hero: "Doors that open smooth and hold in wind" with the balance gauge.
  - Sections: services (repair, springs, openers, new doors), price ranges, wind-rated doors, service area, [licence numbers], reviews.
  - Florida angle: wind-rated doors and bracing kits for storm zones, salt-air rust, heat-warped panels.
  - Primary CTA: "Book a door check".
  - Look: garage-door red-orange and steel, bold type.

### Locksmith
- **Game: "Pick the lock"** (custom pin set)
  1. **Custom, set the pins** — hold to apply tension, then drag each pin up to the shear line; a pin that rises past the line drops back. Keyboard: arrows pick a pin, Space holds tension.
  2. **Custom, install the deadbolt** — drag the bolt into the door bore and align the screw holes.
  3. **Custom, test the lock** — turn the knob; the bolt must throw fully before the lock turns green.
- **Payoff & CTA:** door open and secured, bolt thrown. Button: "Call a locksmith now".
- **Photos to source:** door and lock (business's own first, or a generic stock door). Mask: door panel, hand-traced. No readable brand names on hardware.
- **Randomize:** pin count and heights, deadbolt position, which screws are set first.
- **Site (brief):**
  - Hero: "Locked out, sorted fast" with a call button.
  - Sections: services (lockout, rekey, deadbolts, car keys, smart locks), price ranges, response time in real terms, service area, [licence numbers], reviews.
  - Florida angle: impact-rated door hardware, storm-season lock checks, fraud-safe ID checks at the door.
  - Primary CTA: "Call for lockout help" (click-to-call).
  - Look: dark slate and gold accent, clear type.

### Appliance repair
- **Game: "Fix the dryer"** (custom diagnosis, then erase)
  1. **Custom, find the fault** — tap the parts in order: lint filter, heating element, thermal fuse, belt. Each correct tap explains the symptom.
  2. **Erase, lint** (`strength: .5`, `radius: 34`) — lint in the vent and filter; texture from "dryer lint" (mid-distance). Goal 0.9.
  3. **Custom, swap the part** — drag the new part into the slot; a match glows green.
- **Payoff & CTA:** dryer running, the drum turning. Button: "Book an appliance repair".
- **Photos to source:** dryer or fridge (business's own first). Mask: appliance cutout by rembg. Lint photo at mid-distance.
- **Randomize:** which part is faulty, lint density, slot order.
- **Site (brief):**
  - Hero: "Most fixes done in one visit" with the diagnosis tap-list.
  - Sections: services (washers, dryers, fridges, ovens, dishwashers), price ranges, parts policy, service area, [licence numbers], reviews.
  - Florida angle: heat and humidity overload compressors, clogged condenser coils on fridges, dryer lint fire risk, vent cleaning.
  - Primary CTA: "Book a repair visit".
  - Look: clean white and steel, friendly type.

### Handyman
- **Game: "Fix the list"** (custom to-do order)
  1. **Paint, patch the hole** (`radius: 26`) — reveal from a real photo of a patched and sanded drywall hole. Goal 0.5.
  2. **Paint, touch-up** (`radius: 36`) — reveal from a real photo of the matching wall paint. Goal 0.6.
  3. **Custom, hang the shelf** — drag the shelf onto the brackets and check the level bubble. Keyboard: arrows nudge, Enter sets.
- **Payoff & CTA:** wall repaired, shelf level. Slider before / after. Button: "Book a handyman visit".
- **Photos to source:** wall with a hole (business's own first). Mask: wall panel, hand-traced. Patch and paint photos at the same distance.
- **Randomize:** hole position, shelf height, touch-up start.
- **Site (brief):**
  - Hero: "Small jobs, done in one visit" with the slider.
  - Sections: task list with flat prices, service area, [licence and insurance numbers], reviews.
  - Florida angle: humidity swells trim and doors, caulk mold in baths, storm clean-up and window screens.
  - Primary CTA: "Book a handyman visit".
  - Look: warm workshop orange and cream, chunky type.

### Septic
- **Game: "Find the tank"** (custom dig and map)
  1. **Custom, find the lid** — tap the spots where the risers are likely: near the drain field marks and the house drain line. The metal probe beeps when close.
  2. **Erase, soil over the lid** (`radius: 38`) — uncover the lid; texture from "dirt lawn soil" (mid-distance). Goal 0.9.
  3. **Custom, keep traffic off the field** — drag cars and trees away from the drain field outline; the field must stay clear.
- **Payoff & CTA:** lid uncovered, field protected. Button: "Book a septic pump-out".
- **Photos to source:** yard with house (business's own first). Mask: yard polygon, hand-traced. Soil photo at mid-distance. No readable signs or property lines.
- **Randomize:** tank location, field shape, soil cover depth.
- **Site (brief):**
  - Hero: "Pumped on schedule, field protected" with the map.
  - Sections: services (pump-out, inspection, repair, drain-field work), price ranges, permits, service area, [licence numbers], reviews.
  - Florida angle: high water table and sandy soil, county health permits, septic-to-sewer conversions, flooding and storm recovery.
  - Primary CTA: "Book a pump-out".
  - Look: earth brown and sage, plain type.

### Well and water treatment
- **Game: "Clear the water"**
  1. **Erase, iron stains** (`strength: .5`) — rust stains in the basin and tub; texture from "rust stain sink" (mid-distance). Radius 34, goal 0.9.
  2. **Custom, test the water** — drag a test strip into the colour chart; the right colour sets the filter choice.
  3. **Paint, install the filter** (`radius: 28`) — reveal from a real photo of a whole-house filter tank. Goal 0.5.
- **Payoff & CTA:** water clear in the basin, test result shown. Button: "Book a water test".
- **Photos to source:** sink or basin (business's own first). Mask: basin polygon, hand-traced. Stain photo at mid-distance.
- **Randomize:** stain pattern, test colour result (within the real chart range), filter placement.
- **Site (brief):**
  - Hero: "Clear, safe water from your own well" with the test strip.
  - Sections: services (water tests, iron and sulfur filters, softeners, well pump service), price ranges, service area, [licence numbers], reviews.
  - Florida angle: iron and sulfur in shallow aquifers, hard water scale, county health guidance for private wells.
  - Primary CTA: "Book a water test".
  - Look: aqua and sand, clean sans-serif.

### Roofing inspection
- **Game: "Find the damage"** (custom hotspot hunt)
  1. **Custom, walk the roof** — tap five damage spots: missing shingle, lifted flashing, popped nail, ponding dip, granule loss. Keyboard: arrows move the cursor, Enter taps.
  2. **Custom, check the flashing** — drag the flashing piece to see if it lies flat against the wall; a gap shows a leak path.
  3. **Erase, storm debris** (`radius: 36`) — leaves and branches off the roof; texture from "leaves on roof" (mid-distance). Goal 0.9.
- **Payoff & CTA:** report with the damage count and photos. Button: "Get my roof report".
- **Photos to source:** roof (business's own first). Mask: roof plane, hand-traced. Debris photo at the same distance.
- **Randomize:** damage spot positions and types, debris pattern, which spot is hardest to see.
- **Site (brief):**
  - Hero: "Roof report with photos, before the storm" with the damage counter.
  - Sections: services (roof inspection, wind mitigation inspection, insurance claim help, repair), price, report sample with real photos, service area, [licence numbers], reviews.
  - Florida angle: hurricane-season checks, insurance wind-mitigation credits, post-storm claim documents, tile and shingle wind ratings.
  - Primary CTA: "Book a roof inspection".
  - Look: charcoal and orange report accents, clean tables.
