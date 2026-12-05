# Food and events niches (Florida)

Shared rules for every game here. Engine and mask steps: `references/business-games.md`.
- Games run 20-60 s with 3-5 steps. Every step has keyboard, touch and "Skip to the result".
- Photos are the business's own first. Stock must be generic: no restaurant or truck logos, no readable menus with names, no identifiable faces. Log every stock image in `img/CREDITS.md`.
- Dish, cake and drink cutouts come from real photos on plain backgrounds, cut with `rembg` (`isnet-general-use`).
- Every mess or ingredient layout uses `Math.random` for position, density, flip and crop offset.
- Alcohol, food-safety and venue rules differ by county. Check the current rule before you publish.

### Restaurant
- **Game: "Plate the dish"** — 3 steps:
  1. **custom**: build the plate. Drag three real ingredient cutouts onto a real empty plate photo. Each snaps to its ring on the plate.
  2. **erase**: wipe the rim. Sauce smears on the plate rim, texture from a real sauce-smear photo through `mudFill`.
  3. **custom**: time the pass. A ticket timer counts down, and the player taps "Pass" at the right moment.
- **Payoff & CTA:** the plated dish side by side with the empty plate, plus the chef's note. Button: "Reserve a table".
- **Photos to source:** the house's own plates first. Stock: an empty white plate on a table (Unsplash "empty plate table"). Ingredient cutouts from real dish photos.
- **Randomize:** which ingredient comes first, sauce smear placement, the pass window's timing.
- **Site (brief):**
  - Hero: a real dish in warm light, with the headline about what's cooking today.
  - Sections: menu (with prices and allergen notes), story, private room, reservations, hours.
  - Florida angle: Spanish-language menu toggle, seafood from local docks, and tourist-heavy dinner hours.
  - DBPR Division of Hotels and Restaurants licence. Allergen notice on the menu.
  - Primary CTA: "Reserve a table". Colour: warm terracotta and cream. Type: serif display with clean sans body.

### Food truck
- **Game: "Build the order"** — 3 steps:
  1. **paint**: sauce the taco. `foamPainter` with a real sauce-spread photo, masked to the tortilla cutout.
  2. **custom**: add the toppings. Drag real topping cutouts onto the taco; each one that's placed counts toward the order.
  3. **custom**: hand it over. A ticket timer counts down, and the player taps "Hand out" at the right moment.
- **Payoff & CTA:** the finished order next to the empty tortilla. Button: "Order ahead".
- **Photos to source:** food truck at dusk with no logos on the body. Crop out the truck's name (Unsplash "food truck night"). Topping cutouts.
- **Randomize:** sauce spread, the topping order, the ticket's time limit.
- **Site (brief):**
  - Hero: the truck at dusk with the headline "Find us tonight".
  - Sections: menu, today's location and hours (updated by the owner), catering, order ahead.
  - Florida angle: afternoon storms rescheduling service, and Spanish toggle.
  - Florida mobile food units need a DBPR permit and a county location permit. Check local rules.
  - Primary CTA: "Order ahead". Colour: street-food red and yellow. Type: chunky sans.

### Bakery and cakes
- **Game: "Frost the cake"** — 3 steps:
  1. **paint**: spread the frosting. `foamPainter` with a real buttercream photo, masked to the cake top and sides.
  2. **paint**: add sprinkles. A second `foamPainter` pass with a real sprinkles photo, no `carryTo`.
  3. **custom**: cut the first slice. Drag a knife along a dotted line; a wobble shows the slice wrong.
- **Payoff & CTA:** the finished cake with the slice cut, plus a "fresh" timestamp. Button: "Order a cake".
- **Photos to source:** top-down cake with bare sponge (Unsplash "cake frosting top"). Buttercream and sprinkles textures from a real photo.
- **Randomize:** frosting spread, sprinkle density, the knife's cut line angle.
- **Site (brief):**
  - Hero: a cake cut open with the headline about Florida-made sweets.
  - Sections: cakes, pastries, custom orders, pickup, delivery area, booking.
  - Florida angle: buttercream melts in summer, so offer cool-box delivery, and Cuban pastries in Miami.
  - Florida cottage-food rules apply to home bakers. A commercial bakery needs a DBPR licence.
  - Primary CTA: "Order a cake". Colour: blush, cream and cocoa. Type: script accent with clean sans.

### Coffee shop
- **Game: "Pull the shot and pour"** — 3 steps:
  1. **custom**: pull the shot. A timing bar, and the player taps when the pointer is in the target band.
  2. **paint**: pour the milk. `foamPainter` with a real milk-foam photo, masked to the cup's top.
  3. **erase**: wipe the cup rim. A drip layer from `mudFill`, lifting as the player wipes.
- **Payoff & CTA:** the finished latte in the cup, with the barista's name. Button: "Order a drink".
- **Photos to source:** a latte cup from above (Unsplash "latte art"). Milk-foam texture from a real photo.
- **Randomize:** the target band's position, pour pattern, drip placement.
- **Site (brief):**
  - Hero: a latte with the headline "Your first sip is on us" (only if the offer is real and terms are listed).
  - Sections: drinks, the cafecito list, the beans, a loyalty card, hours.
  - Florida angle: Cuban coffee and cafecito, iced drinks for summer, and Spanish-language menu toggle.
  - Florida food-service rules apply. Keep the menu's allergen notice up.
  - Primary CTA: "Order a drink". Colour: espresso brown and milk white. Type: rounded serif.

### Catering
- **Game: "Set the buffet"** — 3 steps:
  1. **custom**: set the headcount. A slider sets the number of guests, and the dishes needed update.
  2. **custom**: drag the dishes onto the buffet. Real dish cutouts snap to chafing-dish spots on a real buffet photo.
  3. **erase**: wipe the spill. A sauce spill layer from `mudFill`, removed before the guests arrive.
- **Payoff & CTA:** the set buffet, with the headcount and a "starts at" price. Button: "Get a quote".
- **Photos to source:** a buffet table with clean chafing dishes (Unsplash "buffet table"). Dish cutouts from the caterer's own photos.
- **Randomize:** headcount start point, which dish is missing, spill placement.
- **Site (brief):**
  - Hero: a full buffet with the headline "Feed the whole room".
  - Sections: packages, menus, service levels, delivery area, quote form.
  - Florida angle: hot-weather food safety (hold temperatures) and outdoor events in heat.
  - Florida food-service rules apply to catering. Use a licensed kitchen, and check the county permit.
  - Primary CTA: "Get a quote". Colour: linen white, deep green and brass. Type: classic serif.

### Cuban and Latin cafe
- **Game: "Pour the cafecito"** — 3 steps:
  1. **custom**: pour the coffee. Hold to pour into a real small cup until the line is met.
  2. **erase**: wipe the counter. Espresso drips with `mudFill`, lifting as the player wipes.
  3. **custom**: take the order. Drag real pastry cutouts (pastelito, croqueta) onto a ticket, with a Spanish label beside each.
- **Payoff & CTA:** the counter clean, the cup full, the ticket filled in. Button: "Pedir ahora" (order now) with an English button beside it.
- **Photos to source:** a small espresso cup on a counter (Unsplash "espresso cup"). Pastry cutouts from the café's own photos.
- **Randomize:** the pour line's height, drip placement, the ticket's item order.
- **Site (brief):**
  - Hero: a cafecito at the counter, headline in Spanish and English.
  - Sections: menu, pastries, catering for family events, hours, location.
  - Florida angle: Spanish-first, with an ES toggle on every page. Miami, Hialeah, Tampa and Orlando.
  - The same food-service rules as any restaurant. Keep allergens on the menu.
  - Primary CTA: "Pedir ahora" with an English "Order now" beside it. Colour: warm yellow, red and cream. Type: bold display.

### Seafood shack
- **Game: "Crack the stone crab"** — 3 steps:
  1. **custom**: find the seam. Tap the claw at the seam the shell wants (a random seam each play, a real claw photo). The right seam opens cleanly.
  2. **erase**: wipe the tray. Shell fragments from a real photo, through `mudFill`, cleared on the tray.
  3. **custom**: sort the order. Drag the claws and sides onto the tray, with the seasonal note.
- **Payoff & CTA:** a cracked claw on the ice, with the season date shown. Button: "Order the claws".
- **Photos to source:** stone crab claws on ice (Unsplash "crab claws ice"). Tray and paper photo.
- **Randomize:** seam position on each claw, the fragment pattern, the order sides come in.
- **Site (brief):**
  - Hero: a platter of claws on ice, headline about the Florida season.
  - Sections: menu, season dates, market prices, the dock, hours.
  - Florida angle: stone crab season runs mid-October to May 1 (check the current rule). Dock-to-table seafood and hurricane closures.
  - Sourcing claims: only say "local" when you buy from the boat. Keep the FDACS and DBPR licences visible.
  - Primary CTA: "Order the claws". Colour: sea blue, bleached wood and white. Type: nautical slab.

### Bartending service
- **Game: "Pour the drink"** — 3 steps, nonalcoholic demo:
  1. **custom**: pick the drink. Tap a real cocktail photo; the glass shape changes.
  2. **custom**: pour to the line. Hold to pour a liquid meter; it must stop at the marked line.
  3. **custom**: garnish. Drag real garnish cutouts (lime, mint, salt rim) onto the glass.
- **Payoff & CTA:** the finished drink with the bartender's name. Button: "Book a bartender".
- **Photos to source:** a cocktail on a bar (Unsplash "cocktail bar"). Garnish cutouts from real photos on plain backgrounds.
- **Randomize:** the drink on offer, the pour line's height, the garnish order.
- **Site (brief):**
  - Hero: a finished cocktail with the headline "Bar service for your event".
  - Sections: packages, drinks menu, staffing, licensing, booking.
  - Florida angle: wedding and corporate events in Orlando and Miami, and the Spanish toggle for families.
  - Florida liquor rules apply. The venue or your licence holds the liquor. Check the DBPR rules for server age and training before you publish.
  - Primary CTA: "Book a bartender". Colour: brass, oak and deep green. Type: vintage display.

### Wedding venue
- **Game: "Set the room"** — 3 steps:
  1. **custom**: drag the tables into the room. Real table cutouts snap onto a real empty ballroom photo, and the layout must keep the aisle clear.
  2. **erase**: wipe the dust before guests arrive. Dust from `mudFill`, lifted with a soft brush.
  3. **custom**: run the day. A timeline from ceremony to last dance. Drag blocks to fit the time; overlaps show a warning.
- **Payoff & CTA:** the set room lit up, with the day's timeline. Button: "Check your date".
- **Photos to source:** the venue's own room photos first. Stock: an empty ballroom (Unsplash "empty ballroom"). Table cutouts from a real layout photo.
- **Randomize:** the room's dust pattern, table count, the timeline's first block.
- **Site (brief):**
  - Hero: a lit room with a palm view, headline about a Florida wedding.
  - Sections: spaces, packages, the day's timeline, gallery, tours, check your date.
  - Florida angle: outdoor ceremonies in heat, an indoor backup for storm season, and destination weddings.
  - Hurricane and cancellation policy in writing. Don't promise an outdoor date.
  - Primary CTA: "Check your date". Colour: ivory, sage and gold. Type: classic serif.

### Photographer
- **Game: "Frame the shot"** — 3 steps:
  1. **custom**: frame it. Drag the focus box over a real scene photo, and the thirds grid shows when the subject sits well.
  2. **custom**: expose. A slider sets the light; a histogram appears as a real photo's tones.
  3. **custom**: pick the keeper. Sort three real shots into "keep", "edit", "delete" by sharpness and framing.
- **Payoff & CTA:** the keeper shot, with a note on the edit. Button: "Book a session".
- **Photos to source:** the photographer's own work with model releases. Stock: a golden-hour beach scene with no faces (Unsplash "golden hour beach").
- **Randomize:** the scene's start framing, the light level, which shot is blurry.
- **Site (brief):**
  - Hero: the photographer's best frame.
  - Sections: sessions, weddings, events, portfolio, pricing, booking.
  - Florida angle: golden hour at the beach, and sunsets in Key West and St. Pete.
  - Only show people with a signed release. No identifiable faces without consent.
  - Primary CTA: "Book a session". Colour: neutral warm grey with one colour from the portfolio. Type: minimal sans.

### DJ
- **Game: "Mix the room"** — 3 steps:
  1. **custom**: read the crowd. Drag the energy dial to match the dance-floor photo's mood (no faces).
  2. **custom**: beatmatch. Two waveforms; slide until the lines match. The bar fills as they line up.
  3. **custom**: drop the track. Tap at the right beat; the crowd photo lights up on the drop.
- **Payoff & CTA:** the room at its peak, with the set's playlist. Button: "Book a DJ".
- **Photos to source:** a dance floor with no identifiable faces (Unsplash "dance floor lights"). Waveform is drawn from real audio data, not art.
- **Randomize:** the crowd energy target, the waveform offset, the drop timing window.
- **Site (brief):**
  - Hero: the room lit up, headline about your night.
  - Sections: packages, genres, sound and lights, past events, booking.
  - Florida angle: weddings, quinceañeras (add a Spanish toggle), and pool parties in the heat.
  - Venues need public performance licences from the music rights organizations, and the DJ should say who pays.
  - Primary CTA: "Book a DJ". Colour: black and neon accent. Type: squared display.

### Event rentals (tents, bounce houses)
- **Game: "Stake the tent"** — 3 steps:
  1. **custom**: tap the stake spots on a real lawn photo. The spots are random each play, and a wrong spot warns of a utility line.
  2. **custom**: drag the bounce house onto the lawn. It snaps to the flat area, away from trees.
  3. **custom**: check the wind. A slider sets the wind speed; above the limit, the player must add weights or cancel.
- **Payoff & CTA:** the tent staked, the bounce house placed, and the wind check passed. Button: "Check availability".
- **Photos to source:** a flat lawn with no signs (Unsplash "lawn tent"). Tent and bounce house cutouts from the company's own photos, with no logos.
- **Randomize:** stake spot layout, the bounce house's spot, the wind speed.
- **Site (brief):**
  - Hero: a tent on a lawn at dusk.
  - Sections: tents, bounce houses, delivery, setup, weather policy, booking.
  - Florida angle: hurricane season cancellations, wind-speed limits for tents, and afternoon storms.
  - Local fire and permit rules apply to tents. Check the county.
  - Primary CTA: "Check availability". Colour: sky blue and white, with a strong accent. Type: friendly sans.

### Florist
- **Game: "Arrange the bouquet"** — 3 steps:
  1. **custom**: drag the stems into the vase. Real flower cutouts snap to the vase's rim so the stems fan out evenly.
  2. **paint**: wrap the stems. `foamPainter` with a real ribbon photo, masked to the stem base.
  3. **erase**: trim the leaves. Leaf bits from a real photo, cleared with the brush.
- **Payoff & CTA:** the finished bouquet in the vase, with the flower list. Button: "Order flowers".
- **Photos to source:** a vase on a table with no logos (Unsplash "flower vase"). Flower and ribbon cutouts from the florist's own photos.
- **Randomize:** which stem goes in first, the ribbon's start point, the leaf-trim pattern.
- **Site (brief):**
  - Hero: a bouquet in a vase, headline about local blooms.
  - Sections: bouquets, weddings, subscriptions, delivery, order form.
  - Florida angle: tropical flowers like bird-of-paradise and heliconia, and heat cooling in delivery vans.
  - Plant imports and cut flowers: check the USDA rules for imported stems.
  - Primary CTA: "Order flowers". Colour: sage, blush and cream. Type: serif display.
