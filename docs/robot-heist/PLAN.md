# Robot Heist — Mock Plan (v0.1)

Working title. An original steal-and-defend Roblox game with a robot theme. It uses genre mechanics only: no names, art, maps or characters from any existing game.

## Market data (Roblox live search, 2026-12-15)
- Genre leaders: Steal An Egg 388K playing, Steal a Brainrot 142K, Steal an Anime Pack 44K, Steal with Spider Arms 7.2K.
- Robot/mech-themed entries: Steal A Robot! 0, Hack and Steal a Robot 0, Steal and Build [MECH] 365, Build A Mech! 343.
- Of 40 steal-themed search results, about 34 had under 1,000 players. The genre is crowded, and most entries fail.

## Core loop (each round about 3–5 minutes)
1. **Scavenge:** robot parts (head, core, limbs, chassis) spawn in a shared central yard. Each part has a rarity: Common, Rare, Epic, Mythic, Prototype.
2. **Assemble:** snap parts together at your base. The finished robot earns cash every second, based on the rarity of its parts.
3. **Steal:** walk into another player's base, grab one robot (you carry it slowly) and get home.
4. **Defend:** place turrets, laser doors and guard bots built from spare parts. A guard bot is a robot that defends instead of earning.
5. **Upgrade:** spend cash on more base slots, better traps and fusing parts together.

## What we do better than the genre leaders
| Common complaint | Our fix |
|---|---|
| Robbed while offline | Bases are locked while you're offline. Raids only happen in live servers. |
| Pure luck / pay to win | Parts can be crafted; whether a raid works depends on route and timing. Paid items are cosmetic or save time only. |
| Nothing to do late game | Weekly Robot Arena: you bring your own robot to fights with a ranked ladder. |
| Thieves never get caught | Thief is slowed while carrying; the owner gets a "recover" window and a bounty. |

## Monetization (low-risk)
- Game passes: extra base slot, VIP paint shop, second guard bot.
- Developer products: part crate (odds shown on screen, as Roblox rules require), shield for a short time.
- Never: buying a guaranteed steal or making your own base unraidable forever.

## Technical (Luau, server-authoritative)
- The server owns all parts, cash, robots and stealing. The client only sends what the player is trying to do, which the server then checks.
- Remotes are rate-limited and checked: distance, cooldowns, carry state.
- DataStore: session locking, retry with backoff, autosave on a schedule, saves on BindToClose.
- Rojo project, strict typing, unit tests for the earnings math and the steal state machine.

## Milestones
| # | Milestone | Estimate |
|---|---|---|
| M1 | Graybox: yard, bases, assemble, earn cash | 1 week |
| M2 | Steal/defend loop plus security pass | 1 week |
| M3 | Saving data, upgrades, UI | 1 week |
| M4 | Faceted robot models (low-poly), polish, soft launch | 1–2 weeks |
| M5 | Arena mode (after launch, only if D1 retention ≥ 25%) | 2 weeks |

## Success metrics (soft launch)
- D1 retention ≥ 25%, D7 ≥ 8%, average session ≥ 12 minutes, like ratio ≥ 85%.
- Kill/pivot rule: if fewer than 200 people are playing at once after 4 weeks plus a small ad test, change the theme or the core loop.
