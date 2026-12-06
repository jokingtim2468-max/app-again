---
title: Florida niche sites
tags: [websites, florida, examples]
---
# Florida niche sites
One example site per niche, built with the interactive-website skill. Brief: docs/niche-build-brief.md

| Niche | Folder | Game | Audit + game test |
|---|---|---|---|
| HVAC and AC repair | templates/hvac-site/ | Fix the AC | passed |
| Pressure washing | examples/pressure-washing/ | Blast the driveway | passed (0 fail, 1 warn; game passed on all 3 viewports) |
| Pool cleaning and service | examples/pool-service/ | Clear the pool | passed (0 fail, 1 warn; game passed on desktop, phone, reduced motion) |
| Screen enclosure and pool cage repair, rescreening | examples/pool-cage-rescreening/ | Re-screen the cage | passed (0 fail, 1 warn: hidden radio inputs on book.html at phone size; game passed on desktop, phone and reduced motion, plus keyboard and button path) |
| House cleaning and maid service | (none) | Reset the kitchen | blocked: 2 builders could not source real mess photos; parked for a later pass |
| Fishing charter | examples/fishing-charter/ | Land the one | passed (0 fail, 5 warn: logo link and hidden radio inputs under 40 px on phone; game passed on desktop and phone, normal and reduced motion, keyboard-only, button and skip paths) |
| Boat detailing | examples/boat-detailing/ | Bring the hull back | partial (0 fail, 1 warn; desktop and phone drag reach the end; keyboard-only and reduced-motion not confirmed; waterline and oxidation are stand-in textures) |
| Lawn care | examples/lawn-care/ | Mow the lawn | partial (0 fail, 5 warn: logo link and hidden radio inputs under 40 px on phone; game passed on desktop, phone and reduced motion, keyboard-only, Skip and button paths; no Florida lawn photo found, base is a striped lawn from another region) |
| Auto detailing | examples/auto-detailing/ | Wash the car | partial (0 fail, 5 warn: nav logo and hidden radio inputs under 40 px on phone; game passed on desktop, phone, reduced motion, keyboard-only, Do-this-step and skip paths; no before/after slider, Florida touch photos not sourced) |
| Roof cleaning | examples/roof-cleaning/ | Lift the streaks | partial (0 fail, 1 warn: four hidden radio inputs on book.html at phone size; game passed to the end by drag on desktop, phone and reduced motion, by the Do-this-step button, and by Skip; streak and foam textures are stand-ins, not black streaks or roof-cleaning foam) |
| Hurricane shutters | examples/hurricane-shutters/ | Shutter the house | partial (0 fail, 2 warn: two game targets under 40 px and hidden radio inputs on phone; game passed to the end by drag on desktop and phone, by keyboard on desktop, and by the do-this-step button in reduced motion; accordion, storm panel and impact window photos not sourced) |
| Paver sealing | examples/paver-sealing/ | Clean and seal the pavers | partial. Blotchy dirt texture, one-pass stages, keyboard play impractical |
| Soft washing | examples/soft-washing/ | Wash the stucco | partial |
| Plumbing | examples/plumbing/ | Stop the leak yourself | partial (0 fail, 10 warn: phone tap targets and template text under 13 px; game test 36 pass, 0 fail across desktop mouse, keyboard, phone and reduced motion; erase step and water-heater photo not built) |
| Generator installation | examples/generator-install/ | Power the house | partial (0 fail, 4 warn; game test 37 pass, 0 fail across desktop, mobile and reduced motion; generator photo not sourced, step 1 uses a placeholder token) |
| Junk removal | examples/junk-removal/ | Clear the garage yourself | partial (audit 0 fail, 10 warn; game test 43 pass, 0 fail across desktop, phone, keyboard, skip and reduced motion; sweep texture reused, not a real dust photo) |
| Cuban and Latin cafe | examples/cuban-latin-cafe/ | Pour the cafecito | partial (audit 0 fail, 10 warn; game test 54 pass, 0 fail across desktop, phone and reduced motion, mouse, keyboard, skip and button paths; wipe-the-counter step not built, no counter photo found) |
| Carpet, tile and grout cleaning | examples/carpet-grout-cleaning/ | Clean the grout | partial (audit 0 fail, 10 warn; game test 22 pass, 0 fail across desktop mouse, phone mouse, keyboard, button, skip before and after load, Play again and reduced motion; grout dirt is a mud and road-film stand-in, no real dirty-grout photo; seal and carpet steps not built) |
| Boat lift installation and repair | examples/boat-lift/ | Check the lift | partial (audit 0 fail, 5 warn: logo link and hidden radio inputs under 40 px on phone; game test 34 pass, 0 fail across desktop mouse, desktop keyboard, desktop skip and button paths, phone mouse and reduced-motion keyboard; boat is not moved in the tide step, a bunk-height marker moves instead; only two real photos sourced, other sections reuse crops) |
| Vacation rental cleaning | examples/vacation-rental-cleaning/ | Turn the unit | partial (audit 0 fail, 4 warn: tap targets under 40 px on phone for the logo and book inputs; game test passes mouse, keyboard, Skip and Play again across desktop, phone and reduced motion; bed photo is a crop with an approximate mask; spill angle does not match the counter photo) |
| Ceramic coating and paint protection | examples/ceramic-coating/ | Prep the panel | partial (audit 0 fail, 0 warn; game test 23 pass, 0 fail across desktop mouse, phone mouse, desktop keyboard, reduced-motion button, skip before load and skip in game; polish step not built, no real swirl-mark photo found) |
| Mobile mechanic | examples/mobile-mechanic/ | Check the engine bay | partial (audit 0 fail, 10 warn; game test 52 pass, 0 fail across desktop mouse, phone mouse, reduced motion, desktop and phone keyboard, Skip and Play again; clean step is a mud patch, not a part-cutout drag; no brake or tire photo) |
| Window tint | examples/window-tint/ | Pick the film | passed (audit 0 fail, 0 warn; game test passes mouse, keyboard, Skip and Play again on desktop, phone and reduced motion; step 2 is an erase of a bubble haze, not a paint; photos are three real Unsplash crops, outlines are polygons) |
| Marine mechanic (outboard and boat engine repair) | examples/marine-mechanic/ | Start it yourself | partial (audit 0 fail, 10 warn; game test 39 pass, 0 fail across desktop, phone, keyboard, skip and reduced motion; two real photos reused across cards, salt step uses a dirt texture stand-in, no real salt-crust photo found) |
| Golf cart sales, service and customization | examples/golf-cart/ | Build your cart | partial (audit 0 fail, 5 warn: logo link and radio inputs under 40 px on phone; game test passed on desktop, phone and reduced motion, keyboard path, Skip before load and Play again; only two real photos, no Florida street photo, seat step is colour swatches and add-ons are tap-to-place) |
