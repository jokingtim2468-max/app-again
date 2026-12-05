# Tourism and leisure niches (Florida)

Shared rules for every game here. Engine and mask steps: `references/business-games.md`.
- Games run 20-60 s with 3-5 steps. Every step has keyboard, touch and "Skip to the result".
- Photos are the business's own first. Stock must be generic: no tour or charter company logos, no boat names or hull numbers, no readable registrations, no identifiable faces. Log every stock image in `img/CREDITS.md`.
- Masks come from `rembg` (`isnet-general-use`) and must fit the subject exactly.
- Every mess, school or hazard layout uses `Math.random` for position, density, flip and crop offset.
- Florida tourism runs on weather, tides and state rules. Show the current rule and the cancellation policy on every booking page.

### Fishing charter
- **Game: "Land the one"** — 3 steps:
  1. **custom**: rig the bait. Drag a real bait cutout (shrimp, ballyhoo, jig) onto a real hook photo. The right bait for the day's depth is the one that sticks.
  2. **custom**: cast and wait. Hold to cast; a release-timing bar sets the distance. Release in the band.
  3. **custom**: fight the fish. Hold Space to keep the line tension in the green band while the fish runs. Let go too often and the line goes slack.
- **Payoff & CTA:** the fish photo (the client's own, with consent) and the catch log. Button: "Book a half-day".
- **Photos to source:** open water from the boat, with no boat name in shot (Unsplash "fishing offshore"). Bait cutouts from real photos on plain backgrounds.
- **Randomize:** which bait is right, cast distance, the fish's run pattern.
- **Site (brief):**
  - Hero: an offshore spread at sunrise with the headline "Florida fish, your day".
  - Sections: trips (inshore, offshore, Keys), rates, the captain, what to bring, booking.
  - Florida angle: Gulf and Atlantic species by season, and snowbird anglers.
  - Paid charters need a USCG-licensed captain. Clients need a Florida fishing licence unless exempt (check FWC). Show the captain's licence.
  - Primary CTA: "Book a half-day". Colour: deep sea blue and sunrise orange. Type: rugged sans.

### Dive and snorkel shop
- **Game: "Gear up and clear your mask"** — 3 steps:
  1. **custom**: gear check. Drag mask, fins and snorkel onto a real diver photo. Each piece snaps to its spot and a missing piece shows a note.
  2. **erase**: clear the fogged mask. A fog layer from `mudFill`-style splatter on a real glass photo, wiped with a soft brush.
  3. **custom**: spot the fish. Tap the hotspots on a real reef photo: parrotfish, sea turtle, a grouper. Tap all three before the timer ends.
- **Payoff & CTA:** a clear mask over the reef, with the site's trip list. Button: "Book a trip".
- **Photos to source:** a reef from above with no people in frame (Unsplash "coral reef Florida"). Diver with gear, no face (Unsplash "snorkel mask"). Fog texture from a real photo.
- **Randomize:** which gear is missing, fog patch placement, the fish's hotspot positions.
- **Site (brief):**
  - Hero: a reef with the headline "Florida Keys, close to the water".
  - Sections: trips, certifications, gear rental, the boat, booking, weather rule.
  - Florida angle: Key Largo and Key West reefs, and Key West's reef-safe sunscreen rule (check the current ordinance).
  - Only say "certified" if the agency is named and the course is current. Offer a waiver before any trip.
  - Primary CTA: "Book a trip". Colour: turquoise and sand. Type: clean sans.

### Airboat tours
- **Game: "Steer through the marsh"** — 3 steps:
  1. **custom**: steer the route. Drag the wheel to follow a marked path through a real marsh photo. Bumps into the reeds reset the wheel.
  2. **custom**: spot the gator. Tap the hotspot where a real alligator hides in the reeds (random per play). Tap it before the boat passes.
  3. **erase**: clear the spray. A water-spray layer from `mudFill`, wiped from the lens.
- **Payoff & CTA:** the ride map with the gator spot marked. Button: "Book a ride".
- **Photos to source:** Everglades marsh with no people or boats in shot (Unsplash "everglades marsh"). An alligator in the reeds, crop with no other company's signs.
- **Randomize:** the route's path, gator position, spray pattern.
- **Site (brief):**
  - Hero: a marsh at golden hour with the headline "Glide the Everglades".
  - Sections: tours, times, safety, the captain, booking, what to wear.
  - Florida angle: Everglades access permits, the FWC rules on feeding wildlife, and afternoon storms.
  - Never feed the alligators. Show the wildlife rules on the site.
  - Primary CTA: "Book a ride". Colour: swamp green and rust. Type: rugged sans.

### Kayak and paddleboard rental
- **Game: "Clear the path"** — 3 steps:
  1. **custom**: gear up. Drag a life vest and a paddle onto a real kayak photo. The kayak only sits right when both are on.
  2. **erase**: clear the path. Floating weed from a real photo, wiped by the paddle. Texture from `mudFill`.
  3. **custom**: paddle the stroke. Hold and release in rhythm with a moving marker; the boat follows your rhythm.
- **Payoff & CTA:** the kayak on the clear water with the route name. Button: "Reserve a kayak".
- **Photos to source:** kayak on calm water from above (Unsplash "kayak calm water"). Weed texture from a real photo.
- **Randomize:** weed patch placement, the rhythm's tempo, the gear's start position.
- **Site (brief):**
  - Hero: a kayak on mangrove water, headline "Paddle at your pace".
  - Sections: rentals, tours, safety, park rules, booking.
  - Florida angle: state park rules, tides and current, and the lightning-day closure.
  - Show the life-vest rules for paddlecraft (state and Coast Guard; verify the current text). Take waivers before rental.
  - Primary CTA: "Reserve a kayak". Colour: aqua and white. Type: rounded sans.

### Vacation rental and short-term cleaning
- **Game: "Turn the unit"** — 4 steps:
  1. **erase**: sweep the sand off the tile. Sand texture from a real photo of a beach-condo floor, through `mudFill`.
  2. **erase**: wipe the kitchen counter. A spill layer, cleared with a soft brush.
  3. **paint**: make the bed. `foamPainter` with a real photo of white linen, masked to the bed.
  4. **custom**: reset the checklist. Drag the remote, the pillows and the keys back to their spots in a real photo of the room.
- **Payoff & CTA:** the unit ready for check-in, with a checklist ticked. Button: "Book a cleaning".
- **Photos to source:** a tiled condo living room with no personal items (Unsplash "empty condo living room"). Sand and linen textures from real photos.
- **Randomize:** sand patch layout, spill position, the bed's pillow arrangement.
- **Site (brief):**
  - Hero: a freshly turned unit with the headline "Ready before the next guest".
  - Sections: services, cleaning checklist, turnover times, pricing, booking.
  - Florida angle: beach sand every day, and the summer guest rush.
  - Florida requires a DBPR vacation rental license for transient rentals (ch. 509), plus any local registration. Check the owner's licence before you clean.
  - Primary CTA: "Book a cleaning". Colour: coastal white with teal. Type: clean sans.

### Theme-park ticket and travel agent
- **Game: "Plan the day"** — 3 steps, no park logos:
  1. **custom**: pick the ticket. Compare three real generic ticket cards (1-day, 2-day, annual) on a slider. Each card shows the terms as printed.
  2. **custom**: drag ride cards onto a day timeline. Blocks that overlap or run past close show a warning.
  3. **custom**: choose the rest. Drag a hotel or a lunch card onto the timeline, with the price shown.
- **Payoff & CTA:** the day plan and the total cost, with a note on price changes. Button: "Get a quote".
- **Photos to source:** a generic Florida beach or boardwalk with no park names (Unsplash "Florida boardwalk"). No theme-park logos, mascots or trademarks.
- **Randomize:** which ticket is recommended, the timeline's first ride, the surprise hotel card.
- **Site (brief):**
  - Hero: a Florida day plan with the headline "Your Florida trip, planned".
  - Sections: tickets, packages, planning help, reviews, booking.
  - Florida angle: tourist crowds, heat, and afternoon storms.
  - Florida requires a seller-of-travel registration with the state (FDACS, ch. 559; verify). Show your registration number.
  - Never promise a discount that isn't in the park's own price list.
  - Primary CTA: "Get a quote". Colour: sunny yellow and sky blue. Type: friendly sans.

### Golf course and instructor
- **Game: "Read the green"** — 3 steps:
  1. **custom**: read the putt. Drag a line across a real putting-green photo until it lines up with the slope arrows.
  2. **custom**: stroke the putt. Hold and release; the meter must stop in the band for the line's distance.
  3. **custom**: check your grip. Tap the hand positions on a real grip photo (no face) to see the feedback.
- **Payoff & CTA:** the putt sinking, with the lesson plan. Button: "Book a lesson".
- **Photos to source:** aerial of a putting green (Unsplash "golf green aerial"). Golf grip close-up with no face.
- **Randomize:** the green's slope and break, the strength target, the grip's hand position.
- **Site (brief):**
  - Hero: a green at sunrise, headline "Lessons that stick".
  - Sections: lessons, junior programs, course tee times, memberships, booking.
  - Florida angle: summer rain and heat, and the snowbird season.
  - Tee-time and fee claims must match the course's own rates. Show the cancellation policy.
  - Primary CTA: "Book a lesson". Colour: fairway green and cream. Type: classic serif with clean sans.

### Surf school
- **Game: "Catch the set"** — 3 steps:
  1. **custom**: read the surf. Tap when a real wave photo's set peaks; the tap timing sets the wave you'll catch.
  2. **custom**: pop up. Drag the hands from the chest to the feet on a real surfer cutout (no face), in the right order.
  3. **custom**: check the safety. Drag the leash to the ankle and the flag to the lifeguard tower.
- **Payoff & CTA:** a clean ride photo with the lesson plan. Button: "Book a lesson".
- **Photos to source:** a real wave peeling (Unsplash "surf wave Florida"). A surfer cutout with no face.
- **Randomize:** the set's timing, the pop-up sequence, the safety check's order.
- **Site (brief):**
  - Hero: a student catching a wave with the headline "Learn to surf in a day".
  - Sections: lessons, age groups, safety, beach flags, booking.
  - Florida angle: Atlantic beaches from Jupiter to Cocoa, rip currents, and lightning closures.
  - Use the county beach flag system on the site. Instructors need current lifeguard or instructor certification.
  - Primary CTA: "Book a lesson". Colour: ocean teal and sunset coral. Type: relaxed sans.

### Sunset cruise
- **Game: "Catch the sunset"** — 3 steps:
  1. **custom**: pick the cruise. A time slider moves the sun's position on a real sea-horizon photo.
  2. **custom**: drag the sun to the horizon. The sun follows the drag; it must land within the horizon band.
  3. **custom**: take the shot. Tap when the sun touches the water; a photo frame flashes.
- **Payoff & CTA:** the sunset frame with the cruise's name and time. Button: "Book a sunset cruise".
- **Photos to source:** a real sunset over the Gulf or Atlantic, no boat names (Unsplash "sunset Gulf Florida"). A boat cutout from the company's own photo.
- **Randomize:** the sun's starting position, the horizon band's height, cloud placement.
- **Site (brief):**
  - Hero: a sunset from the deck, headline "Florida's best hour".
  - Sections: cruises, times, drinks rules, captain, booking, policies.
  - Florida angle: the Gulf sunset from Clearwater and Naples, and afternoon storms.
  - Passenger limits and alcohol rules apply, and the captain needs the right licence. Show the rules.
  - Primary CTA: "Book a sunset cruise". Colour: sunset orange, deep blue and gold. Type: wide sans.

### Escape room
- **Game: "Find the clues"** — 3 steps:
  1. **custom**: search the room. Tap three random hotspots on a real room photo to find the clues.
  2. **custom**: crack the lock. Dial the combination; each correct digit clicks into place.
  3. **custom**: beat the clock. A countdown runs; the player taps "Escape" when the last clue is placed.
- **Payoff & CTA:** the door open and the time shown on the wall. Button: "Book a room".
- **Photos to source:** a real room with props, no faces, no logos (Unsplash "escape room puzzle", "vintage room"). Lock cutout from a real photo.
- **Randomize:** clue positions, combination digits, the countdown's start.
- **Site (brief):**
  - Hero: a locked door with the headline "Can you get out in 60 minutes?".
  - Sections: rooms, difficulty, groups, waivers, booking.
  - Florida angle: hot summer nights and weekend tourist groups.
  - Fire code limits the group size per room. Post the occupancy number and an exit plan.
  - Primary CTA: "Book a room". Colour: deep red, black and brass. Type: bold condensed.
