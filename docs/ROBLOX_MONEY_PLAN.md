# Roblox Money Plan (v1, 2026-12-15)

Goal: get the highest expected income from Roblox games with a small team and a small budget.
No plan guarantees income. About 85% of the steal-genre games we sampled stayed under 1,000 players (see robot-heist/AUDIT.md).
This plan works because it makes many cheap attempts, measures each one, and puts money only into games whose numbers prove they work.

## 1. Strategy: a portfolio of quick bets
- Build **small test versions in 1–2 weeks**, not big games. Aim for 4–6 attempts in the first 6 months.
- Every game shares one **core kit**: a safe save-data module, purchase handling, anti-cheat checks, the UI style, analytics, and the robot-part art library. Each new game costs less than the last.
- Pick genres with **proven demand and weak current games** (e.g. robot-themed steal-and-defend, an original battle royale). Never clone a specific game.

## 2. Picking a game (score each idea 1–5 per row, build only ideas that total 18+ out of 25)
| Criterion | What to check |
|---|---|
| Demand | The genre's top game has 20K+ players right now |
| Gap | The top games for this theme/twist have under 1K players |
| Scope | A playable test version is possible in 2 weeks or less |
| Clip-ability | Produces funny or impressive moments players want to share on TikTok |
| Monetization fit | Players will naturally pay for convenience and cosmetics |

## 3. Kill/keep rules for each test version (after about 2 weeks live with a ~$50–100 ad test)
| Metric | Kill | Iterate | Scale up |
|---|---|---|---|
| D1 retention | <15% | 15–25% | >25% |
| D7 retention | <4% | 4–8% | >8% |
| Avg session | <6 min | 6–12 min | >12 min |
| Like ratio | <75% | 75–85% | >85% |
| Payers / daily players | <0.5% | 0.5–2% | >2% |
**Kill:** reuse the code and start the next idea. **Iterate:** 1 more week of fixes, then measure again. **Scale up:** put the time and ad money into this one game.

## 4. Monetization (fair = longer lifespan and fewer refunds/reports)
- **Game passes:** VIP, 2x cash, extra slots, cosmetic packs. 3–6 passes in total, priced in a range (e.g. 49 / 149 / 399 / 999 Robux).
- **Developer products (repeat buys):** time-savers, boosts, limited-time cosmetics.
- **Premium Payouts:** Roblox pays you for the time Premium members spend in your game, so make that time worth it with a small Premium perk.
- **Season pass:** a free track plus a paid track each month, giving players a reason to come back.
- **Rules:** show odds on anything random, never sell outright power in PvP, and follow Roblox's paid-random-item rules (check the current policy before launch).

## 5. Growth
- **Thumbnail and icon A/B tests** (Roblox's built-in testing): this is the single biggest lever for clicks.
- **Sponsored ads:** small daily budget, raised only for games in the "Scale up" column.
- **Weekly updates** with a tag in the title ([UPD], seasonal emoji). Games that update often stay on the charts.
- **TikTok/YouTube Shorts:** 3 clips a week from funny moments in the game.
- **Community:** a Discord or Roblox group, update announcements, codes for free rewards.

## 6. Protecting the income
- Everything that matters runs on the server, so cheaters can't add currency, duplicate items or teleport-steal.
- Safe save data with session locking; test for duplication before launch.
- Ban exploiters with clear rules, keep logs, and roll back damage.
- Know the copycat risk: ship updates faster than copies can catch up.

## 7. Timeline
| Month | Focus |
|---|---|
| 1 | Core kit + Robot Heist test version, soft launch, ad test |
| 2 | Kill/iterate/scale decision; second test version (original battle royale or a physics game) |
| 3–4 | Scale the best game (weekly updates, season pass); 1–2 more test versions |
| 5–6 | Put everything into the top 1–2 games; consider a sequel or VR version of the winner |

## 8. Budget guardrails
- Ad spend: at most ~$100 per test version until a game reaches "Scale up".
- Never spend money that hasn't been planned for; scale ad spend only while the game earns more than the ads cost.
- Track income vs. costs monthly in one spreadsheet.

## 9. Realistic expectations (estimates, not verified payout data)
- Most test versions: little to no income.
- One game that lasts at ~1–2K players: probably low thousands of dollars a month.
- One game at 10K+ players: potentially life-changing money, but only a small share of games ever get there.

## 10. Roadmap
**Update 2026-12-15: priority changed.** The PvP game (Guild Arena, `docs/pvp-arena/DESIGN.md`) is now the main project. Robot Heist is parked (`docs/notes/parked-robot-heist.md`). Quick trend games are optional side projects for extra income, not a requirement before the PvP game.

### Original two-phase roadmap (superseded)
**Phase 1 — Funding (months 1–6):** use the fast-follower factory (2–4 quick games a month, drop or keep each by its numbers). Goals: income, the shared code kit, and a Roblox group/Discord audience of about 10K+ members.
**Phase 2 — Sustainable PvP (starts when Phase 1 brings in steady income):** one original long-term fast-paced PvP game with guilds: a stylized (not realistic) arena shooter in the same genre as RIVALS, with our own weapons, maps, art and name, launched to the Phase 1 audience.

### Phase 2 design rules
- **Cosmetics only.** Skins, effects, emotes, kill banners, season pass cosmetics. The same gun has identical stats in every skin. Nothing paid changes damage, speed, hitboxes or visibility (skins can't be camouflage or hide the player).
- **Balance:** every weapon fits a role (close/mid/long). Weekly look at weapon stats; reduce anything with a win rate far above the others.
- **Skill-based matchmaking:** a hidden skill rating (Glicko-2 or similar) per player, wider search range when few players are online, bots fill matches below a minimum, separate visible ranked mode with seasons.
- **Anti-cheat (server-authoritative):** the server checks every hit (line of sight, distance, fire rate, ammo), movement (speed, teleport), and flags impossible stats (headshot rate, reaction time).
- **Cheater pool ("shadow ban"):** players flagged with high confidence are matched only with other flagged players, without being told, so cheat makers get slower feedback. Before banning: require several independent signals, keep logs, have a human review before any permanent ban, and offer an appeal path. False positives are the main risk.
- **Modes:** Free-for-all (drop-in, always available), Practice (aim range, bots, movement course, no rating change), Duels 1v1, Team 2v2 / 3v3 / 4v4 (casual and ranked).
- **Guilds:** players create or join guilds; guild-vs-guild 4v4 matches; guild ranking ladder each season; guild tag and cosmetic banners (cosmetic only).
- **Style:** bright, stylized and readable; faceted low-poly art; over-the-top but fair weapons (each with a clear role); small, tight arenas built for duels and 4v4.
- **Progression (earned by playing, never bought as power):**
  - XP from kills, assists, objectives and wins (wins and team play worth more than kills, to discourage stat-padding).
  - Player level → unlocks cosmetics, titles, emotes. Weapons unlock early (by level ~10) and are equal in power, never stronger with level.
  - Weapon mastery per gun: kill milestones unlock mastery skins/charms for that gun (e.g. 100/500/1,000 kills).
  - Kill streak rewards: visual only (banners, effects), no extra power.
  - Guild XP from members' matches → guild levels, banners, seasonal guild ranks.
  - Prestige/season reset: optional, with an exclusive badge.
  - Anti-abuse: no XP in Practice; XP limit against the same opponent repeatedly; cheater-pool players earn no rewards.
- **Shop (cosmetic only):** skin cases, gun cases, charm cases, cosmetic attachments (scopes, grips, wraps that change looks only; zero stat change: no accuracy, recoil or range bonus), plus direct purchases of featured skins.
- **Paid random items: Roblox rules (checked 2026-12-15, Creator Hub "Paid random items policy" + DevForum update of May 26):**
  - Show numerical odds for **every** possible item **before** purchase; odds add up to 100%; applies to keys/tokens bought with Robux too.
  - Luck boosts / pity systems must show their effect in numbers, and displayed odds update live.
  - Every outcome must give something; no "nothing" results.
  - Use PolicyService per player (`ArePaidRandomItemsRestricted`, `IsPaidItemTradingAllowed`): hide cases and/or trading where restricted.
  - Opening animation must not mislead (no showing rare items that weren't actually rolled). Server-side odds must match the displayed odds exactly; log every roll.
  - Violations = game removed and account suspended.
- **Stat attachments (pay-to-skip, decided 2026-12-15):** lasers (tighter hip-fire spread), holo/red-dot sights (smaller aim cone), etc. come in rarities, from cases AND from progression. Rules that keep it fair:
  - **Everything from a case can be earned by playing**, on a reasonable path (target: a full set for one gun in ~10–15 hours of play; tune with data).
  - **Small, capped bonuses** (e.g. top rarity ≤ ~10–15% better than base on any one stat), and each attachment has a tradeoff (laser shows your position, sights slow aim-down-sights) so none is strictly best.
  - **Key tiers:** more expensive keys give better rarity odds; every tier shows its exact odds before purchase (Roblox rule).
  - **Ranked and guild wars:** account level needed to enter (e.g. 15) so most players have earned a basic set; matchmaking also counts total attachment strength (gear score) next to skill.
  - Track win rates by attachment rarity; if paid-early players win noticeably more, weaken the bonuses or shorten the earn path.
- **Progress boosters (speed up, never skip):** 2x XP (timed, e.g. 1h/24h), 2x weapon mastery XP, bonus kill-streak/match rewards (more XP or currency, never combat power), guild XP boost for the whole guild, VIP pass with a permanent +25% XP. Boosters stack to a max of 3x total. No direct buying of levels or mastery. Free boosts from events, codes and daily logins so non-payers get some too.
- **Fairness extras:** pity counter (guaranteed rare after N opens, shown on screen), duplicate protection or duplicates convert to currency, every case item also obtainable directly or through crafting.
- **Fast pace:** short time to kill but not instant, quick respawns in FFA, rounds of about 2–3 min in team modes, movement skill (dash/slide) matters.
