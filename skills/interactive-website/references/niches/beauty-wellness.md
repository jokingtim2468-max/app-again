# Beauty and wellness niches (Florida)

Shared rules for every game here. Engine and mask steps: `references/business-games.md`.
- Games run 20-60 s with 3-5 steps. Every step has keyboard, touch and "Skip to the result".
- Photos are the business's own first. Stock must be generic, with no identifiable faces (crop to hair, hands, backs, or non-face areas), no logos, no plates, and no readable names. Log every stock image in `img/CREDITS.md`.
- Masks come from `rembg` (`isnet-general-use`) and must fit the subject exactly.
- Every mess uses `Math.random` for position, density, flip and texture-crop offset, so no two plays match.
- Health, beauty and medical niches: never show a result the service can't reliably produce. Use "what to expect" timelines, not promised outcomes.

### Barber
- **Game: "Clean up the fade"** — 3 steps:
  1. **erase**: clipper the overgrown sides. Texture: a real photo of shaggy hair at the back of a head (crop, no face), through `mudFill` with a hair-coloured tint.
  2. **erase**: trim the top. A longer hair layer, same crop method, `strength: .5` so it takes a few passes.
  3. **custom**: line up the neckline. Drag a blade-line guide along the neck edge; it wobbles if the player strays.
- **Payoff & CTA:** before and after slider of the back of the head. Button: "Book a chair".
- **Photos to source:** back-of-head photo of a clean fade (Unsplash "fade haircut back"), no face. Shaggy-hair texture: "messy hair back of head".
- **Randomize:** the overgrown patch shape and density, the trim line's start side, the neckline wobble.
- **Site (brief):**
  - Hero: a clean fade in a barber chair, headline "Walk out sharper".
  - Sections: services and prices, booking, the barber team, reviews, location.
  - Florida angle: heat and sweat, and the Spanish-speaking customer base. Add an ES toggle.
  - Florida barbers need a DBPR barbering licence for each barber and shop. Show the licence number.
  - Primary CTA: "Book a chair". Colour: black, cream and barber-pole red. Type: bold condensed.

### Hair salon
- **Game: "Tone and blow out"** — 3 steps:
  1. **paint**: apply the toner. `foamPainter` with a real photo of a toned-hair sample, masked to the hair.
  2. **erase**: rinse out the colour. Erase with `rinse: true` and `strength: .55` over a real-looking residue layer (`fill: () => {}` to reuse what was painted).
  3. **custom**: pick the blowout. A slider from straight to volume, with the photo changing its hair texture.
- **Payoff & CTA:** before and after of the back of the head, plus a "color care" tip. Button: "Book a colour".
- **Photos to source:** hair from behind, colour-treated (Unsplash "hair colour back view"). Toner sample from a real photo.
- **Randomize:** toner patch positions, rinse streaks, the blowout's start point.
- **Site (brief):**
  - Hero: a shiny blowout, headline "Colour that lasts through the humidity".
  - Sections: colour, cut, blowout, treatments, the team, booking.
  - Florida angle: humidity frizz and summer chlorine, and a Spanish toggle.
  - Hair products: only claim what the brand's own test says. No medical claims.
  - Primary CTA: "Book a colour". Colour: blush and deep plum. Type: editorial serif with sans body.

### Nail salon
- **Game: "Paint the set"** — 3 steps:
  1. **paint**: base coat. `foamPainter` with a real nail-polish photo, masked to the nail shapes, clipped by a nail-shape mask.
  2. **paint**: colour coat, two passes. Each pass adds more colour and a `goal` near 0.85.
  3. **custom**: file the free edge. Drag a file along the tip outline; uneven strokes show the shape wrong.
- **Payoff & CTA:** the finished set next to the bare nails. Button: "Book a set".
- **Photos to source:** a close-up of a hand with bare nails, no face (Unsplash "manicure hand close up"). Polish colour photo.
- **Randomize:** colour choice, the nail that is painted first, the file wobble.
- **Site (brief):**
  - Hero: a close-up of a finished set.
  - Sections: services, colour library, nail art, prices, booking.
  - Florida angle: humidity and UV lamp use, and tourists booking a set before a trip.
  - Florida nail salons are licensed by DBPR. Show the licence and the sanitation rules.
  - Primary CTA: "Book a set". Colour: pink-and-cream palette with one bold accent. Type: clean display.

### Lash and brow studio
- **Game: "Shape the brows"** — 3 steps:
  1. **custom**: map the brow shape. Drag three points along a real brow-close-up photo. The curve shows the shape guide.
  2. **paint**: fill the brow. `foamPainter` with a real brow-hair photo, masked to the brow.
  3. **custom**: set the brows. Tap or press Enter to brush them up, and watch the hair lie flat.
- **Payoff & CTA:** before and after of the brow close-up. Button: "Book a brow".
- **Photos to source:** brow close-up, crop with no full face (Unsplash "eyebrow close up"). Brow-hair texture.
- **Randomize:** brow starting point, the shape guide's tilt, the hair direction.
- **Site (brief):**
  - Hero: a close-up of set brows.
  - Sections: lash and brow services, aftercare, pricing, booking.
  - Florida angle: humidity and sunscreen, and Spanish-speaking clients.
  - Lash work is cosmetology. Florida requires a DBPR licence. Show it.
  - Primary CTA: "Book a brow". Colour: warm neutrals. Type: soft serif.

### Med spa
- **Game: "What to expect"** — 3 steps, no results shown:
  1. **custom**: tap the concern on a real face-free photo of skin (a cheek crop, no face). The hotspot names the treatment type.
  2. **custom**: recovery timeline. Drag a bar along days 0-14 to see downtime and redness per treatment.
  3. **custom**: consult checklist. Sort real question cards ("What is the licence?", "Who does the procedure?") into "ask" and "already know".
- **Payoff & CTA:** a "what to expect" summary with the provider's name and licence. Button: "Book a consult".
- **Photos to source:** cheek-and-jaw crop, no face (Unsplash "skin close up"). No before/after results.
- **Randomize:** which concern is shown first, the timeline's downtime length (from each treatment's own data), the checklist order.
- **Site (brief):**
  - Hero: a clinic room with a headline about a licensed provider.
  - Sections: treatments, what to expect, the licensed providers, consultation, policies.
  - Florida angle: sun-damage concerns, and snowbirds booking before they drive north.
  - Florida med spas need a licensed provider, under the Board of Medicine or Nursing. Show the names and licence numbers.
  - Medical claims need FDA and FTC support. No "results guaranteed" and no before/after photos without release and disclosure.
  - Primary CTA: "Book a consult". Colour: soft grey, sage and white. Type: quiet sans.

### Massage therapy
- **Game: "Find the knots"** — 3 steps:
  1. **custom**: tap the tension points on a real back photo (no face, shoulders visible). Each knot shows a short description. Random points each play.
  2. **custom**: set the pressure. Hold to press, and the meter must stay in the comfort band. Going too hard shows a warning.
  3. **erase**: wipe the tension away. A soft tension layer from `mudFill`-style splatter, `strength: .35`.
- **Payoff & CTA:** relaxed back with the tension points cleared, plus a short note on comfort and communication. Button: "Book a massage".
- **Photos to source:** a back with shoulders, no face (Unsplash "massage back"). Tension-layer texture from a neutral photo.
- **Randomize:** knot positions and count, the comfort band's width, which side the tension starts on.
- **Site (brief):**
  - Hero: a calm room and the headline "Work out the tension".
  - Sections: massage types, pricing, the therapists and their licences, booking, policies.
  - Florida angle: after the heat and the beach, and a Spanish toggle.
  - Florida massage therapists are licensed (DOH). Massage establishments need a licence. Show it.
  - Keep the copy clinical and non-sexual. No "release" or "happy ending" wording.
  - Primary CTA: "Book a massage". Colour: eucalyptus and warm sand. Type: airy sans.

### Tattoo studio
- **Game: "Stencil and shade"** — 3 steps:
  1. **custom**: place the stencil. Drag a stencil cutout onto a real arm photo (a forearm crop, no face). It snaps and turns to match the arm's curve.
  2. **paint**: outline. A brush paints the ink along the stencil. Uses a real tattoo-ink photo from the studio's own work.
  3. **paint**: fill and shade. A `foamPainter`-style reveal with a real shaded-ink photo, masked to the stencil.
- **Payoff & CTA:** the healed-look photo of the studio's own piece, with an aftercare card. Button: "Book a consult".
- **Photos to source:** the studio's own pieces and arm photos, with written consent. Generic arm photo from Unsplash. No face.
- **Randomize:** stencil position on the arm, rotation, the shading's start point.
- **Site (brief):**
  - Hero: the artist's own work on a forearm.
  - Sections: artists, portfolio, booking, aftercare, policies.
  - Florida angle: summer sweat and sun, and the DOH tattoo-establishment permit.
  - Florida bans tattooing minors. Put 18+ on the booking form. Verify the current rule.
  - Show only the artist's own work or work with the client's permission.
  - Primary CTA: "Book a consult". Colour: black, bone and one ink colour. Type: hand-lettered display.

### Spray tan
- **Game: "Even it out"** — 3 steps:
  1. **erase**: wipe the streaks and blotches. A real photo of uneven spray-tan streaks on an arm crop (no face), through `mudFill`.
  2. **paint**: spray the even layer. `foamPainter` with a real even-tan photo, masked to the body.
  3. **custom**: check the mist. Hold to spray, and the meter must stay in an even band.
- **Payoff & CTA:** before and after of the arm, with the tan's shade name. Button: "Book a tan".
- **Photos to source:** arm or leg crop with no face (Unsplash "spray tan"). Streak texture.
- **Randomize:** streak positions, the spray start point, the tan shade.
- **Site (brief):**
  - Hero: an even tan with the headline "Glow, no sun".
  - Sections: shades, packages, aftercare, booking.
  - Florida angle: tourists and the bridal rush, and heat-safe application rooms.
  - Tan products must follow the manufacturer's directions. No "no-risk" claims.
  - Primary CTA: "Book a tan". Colour: warm bronze and cream. Type: soft sans.

### Gym and personal trainer
- **Game: "Build the week"** — 3 steps:
  1. **custom**: pick the goal. Tap one of three real photos (strength, cardio, mobility) and the program's shape changes.
  2. **custom**: drag workout blocks onto a 7-day timeline. Overlapping blocks show a warning.
  3. **custom**: check the form. Tap the joints on a real squat photo (no face) to read the cue for each one.
- **Payoff & CTA:** the week's plan with a short coaching note. Button: "Book a session".
- **Photos to source:** a squat or deadlift from behind, no face (Unsplash "squat gym"). Gym floor photo.
- **Randomize:** which goal the program starts with, the block order, which joint's cue appears first.
- **Site (brief):**
  - Hero: a trainer's hand on a barbell.
  - Sections: training types, trainers, pricing, free trial, waiver.
  - Florida angle: summer heat training and outdoor parks.
  - No medical claims. Clients with conditions need a doctor's note. Use a waiver.
  - Primary CTA: "Book a session". Colour: black, chalk white and one hot accent. Type: heavy condensed.

### Yoga studio
- **Game: "Find your mat space"** — 3 steps:
  1. **custom**: place the mat. Drag a mat cutout onto a real studio floor photo. It snaps into a clear space away from the wall.
  2. **custom**: hold the pose. Hold Space to keep a balance meter in the band. Each breath cue appears in text.
  3. **custom**: choose a class. A slider from gentle to strong; the photo's light changes with the class time.
- **Payoff & CTA:** a calm studio with the class schedule. Button: "Book a class".
- **Photos to source:** a bright studio floor with no faces (Unsplash "yoga studio"). Mat cutout from a real photo.
- **Randomize:** the mat's start spot, the balance band's width, the class order.
- **Site (brief):**
  - Hero: an empty studio with morning light.
  - Sections: classes, teachers, schedule, first class free, policies.
  - Florida angle: heat and humidity, so a hot-yoga warning, and the outdoor class in the parks.
  - No medical claims about healing or treating conditions. Don't use "clinical" language.
  - Primary CTA: "Book a first class". Colour: sage, white and warm wood. Type: airy sans.

### Chiropractor
- **Game: "Where does it hurt?"** — 3 steps:
  1. **custom**: tap the area that feels tight on a real back photo (no face). The tap reads one plain line of information.
  2. **custom**: set the desk. Drag the monitor and chair cutouts onto a real desk photo until the screen sits at eye level. The chair snaps to the right height.
  3. **custom**: book the visit. A three-option card: first visit, follow-up, or ask a question.
- **Payoff & CTA:** a desk set up well with the visit card. Button: "Book a visit".
- **Photos to source:** back photo with no face (Unsplash "back pain"). A real desk photo with a monitor cutout.
- **Randomize:** the tight area's hotspot, the monitor's start height, the order of the visit cards.
- **Site (brief):**
  - Hero: a clean desk with the headline about posture and neck pain.
  - Sections: conditions we see, the visit, the doctor, insurance, booking.
  - Florida angle: the desk-job crowd in Tampa and Orlando, and snowbird back care.
  - Florida chiropractors are licensed by the Board of Chiropractic Medicine. Show the licence.
  - Never say "cures" or "guaranteed". Use "helps many patients with" only with support.
  - Primary CTA: "Book a visit". Colour: clinical white with a calm teal. Type: clean sans.

### Dentist
- **Game: "Brush the plaque off"** — 3 steps:
  1. **erase**: brush off the plaque. A real photo of tooth close-ups (mouth crop, no face) with a yellow plaque layer through `mudFill`, which the player sweeps across.
  2. **custom**: floss between teeth. Drag a floss strand between two teeth in the photo; a wrong path snags.
  3. **erase**: polish the stain. A light stain layer, `strength: .4`.
- **Payoff & CTA:** before and after of the teeth, with the cleaning schedule. Button: "Book a cleaning".
- **Photos to source:** a real teeth close-up, mouth crop, no face (Unsplash "teeth close up"). Plaque texture from a real dental photo.
- **Randomize:** plaque patches, the floss path's start tooth, the stain level.
- **Site (brief):**
  - Hero: a bright smile crop, no face, with the headline "Clean teeth, no drama".
  - Sections: cleanings, emergencies, the dentists, insurance, booking.
  - Florida angle: sugary drinks and heat-related dry mouth, and emergency visits after the storm.
  - Florida dentists are licensed by the Board of Dentistry. Show the licence.
  - Whitening claims need the product's data. Keep them within the rules.
  - Primary CTA: "Book a cleaning". Colour: clean white and fresh blue. Type: friendly sans.

### Pet grooming
- **Game: "Wash the muddy dog"** — 4 steps, the table in `business-games.md`:
  1. **erase**: pre-rinse the mud. `mudFill` on a real photo of a dog, masked to the dog.
  2. **paint**: shampoo foam. `foamPainter` with a real dog-bath-suds photo, `carryTo` the rinse stage.
  3. **erase**: rinse the suds. `rinse: true`, `fill: () => {}`.
  4. **custom**: brush out the tangles. Drag a brush along the coat; knots pop out as the brush passes.
- **Payoff & CTA:** before and after of the dog, with a clean-coat card. Button: "Book a groom".
- **Photos to source:** a real dog with a clean coat and a muddy one (Unsplash "dog bath", "muddy dog"). Owner's dog with consent.
- **Randomize:** mud patch positions and density, foam start point, tangle count.
- **Site (brief):**
  - Hero: a dog just out of the bath, headline "Clean, dry, happy".
  - Sections: groom packages, add-ons, pricing by size, booking, policies.
  - Florida angle: heat and summer parks, the mud season after the rains, and a short-cut option for heat.
  - Never leave dogs in a hot car or dryer. Show a vet-referral policy.
  - Primary CTA: "Book a groom". Colour: teal and cream. Type: rounded sans.

### Veterinarian
- **Game: "Check the exam"** — 3 steps:
  1. **custom**: tap the exam points on a real dog photo: ears, eyes, teeth, paws, belly. Each hotspot gives a plain line to ask the vet.
  2. **custom**: vaccine timeline. Drag the shot cards onto a year timeline. The right order for the age is random per play.
  3. **custom**: tick check. Tap the tick spots on the coat; a hint explains what a tick looks like.
- **Payoff & CTA:** a finished exam checklist with a clear "call us if" list. Button: "Book a visit".
- **Photos to source:** a real dog or cat photo (Unsplash "dog vet", "cat vet"), no owner faces. Exam-room photo.
- **Randomize:** which hotspot is the concern, the vaccine order, the tick spots.
- **Site (brief):**
  - Hero: a calm exam room with the headline "Care for every age".
  - Sections: services, the vets, emergencies, pricing guide, booking.
  - Florida angle: heartworm and ticks year-round, and the hot-car warning.
  - Florida vets are licensed by the Board of Veterinary Medicine. Show the licence.
  - No diagnosis online. Use "call us if" lists.
  - Primary CTA: "Book a visit". Colour: green and warm cream. Type: friendly sans.

### Dog training
- **Game: "Hold the stay"** — 3 steps:
  1. **custom**: pick the method. Sort real method cards (treat, clicker, verbal) into "try first" and "later". Each card explains itself.
  2. **custom**: hold the stay. Hold Space while a real dog photo sits; the stay timer counts up and the dog "moves" on a break.
  3. **custom**: reward. Tap the treat at the right moment in a timing band.
- **Payoff & CTA:** a short report card of the session. Button: "Book a class".
- **Photos to source:** a real dog sitting, with no owner's face (Unsplash "dog sit"). Treat cutout.
- **Randomize:** which method appears first, the stay length, the timing band's position.
- **Site (brief):**
  - Hero: a dog sitting with the headline "Calm dogs, happy owners".
  - Sections: classes, private lessons, trainers, reviews, booking.
  - Florida angle: heat walks and leash rules in county parks.
  - Don't say "certified" unless the trainer holds a named certificate from the issuer.
  - Primary CTA: "Book a class". Colour: warm orange and cream. Type: friendly sans.
