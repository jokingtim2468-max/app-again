# Robot Heist: Audit of PLAN.md (v0.1)

Scope: skeptical review of PLAN.md dated 2026-12-15. Statistics use only the figures in PLAN.md (no new search). Likelihoods are judgment estimates, not measurements.

## 1. Audit findings

1. **[High] Cross-server raids are undefined.** Raids happen "in live servers", but a thief on server B must change the owner's base stored on server A. Without a design for this, items can be duplicated or lost. Fix: make the owner's base state authoritative in one place, route steal requests to the owner's server (MemoryStore/MessagingService), or only allow raids inside the owner's server instance. Decide this before M1.

2. **[High] Teleport-steal and remote spam.** A client "steal robot X" remote can be fired from anywhere. Fix: the server checks distance to the base entrance, carry state, cooldown, and that the robot is actually in the target base. Rate-limit per player and log rejects.

3. **[High] Speed hacks defeat the carry slowdown.** If carry speed is applied on the client, an exploit ignores it and outruns the owner's recover window. Fix: the server sets and validates max speed per state (position-delta checks).

4. **[High] Duplication via DataStore races.** "Retry with backoff", "autosave on a schedule" and "save on BindToClose" can overwrite newer data, and steal/craft/fuse can run twice in parallel. Fix: a session lock with an owner token, UpdateAsync only, one transaction per steal/craft/fuse, server-generated GUIDs for each part, and race tests (two simultaneous steals of one robot).

5. **[High] Part crates feed cash rate = pay for power.** Crates give parts, parts set the earning rate, so paid randomness buys income. This conflicts with "paid items are cosmetic or save time only". Fix: keep crates cosmetic, or make power items purchasable with no randomness. Show odds (plan does this) and add a cap or pity rule.

6. **[High] Under-13 audience and gambling-adjacent framing.** "Crate", "rarity" and a "Prototype" tier with cash value resemble loot boxes. Fix: review against current Roblox policy on paid random items, age-appropriate chat filtering (TextService), no player-to-player trading, no real-money value. Verify the policy text before launch; this audit did not check it.

7. **[Med] Shield purchase is pay-to-avoid-raids.** "Shield for a short time" is purchasable, which cuts against the plan's own "pure luck / pay to win" fix. Fix: earn-only shields, or a daily purchase limit and a cooldown.

8. **[Med] Defender meta can stalemate.** Turrets and guard bots may stop every raid, so thieves quit and cash keeps piling up. Fix: publish raid success rate as a tuning metric, cap turret density per base, and make guard bots cost cash that scales.

9. **[Med] Bounty farming and griefing.** Two alts can raid each other for bounty, and strong players can camp the yard. Fix: no bounty between recent pairs, per-victim raid cap per day, spawn protection in the yard.

10. **[Med] New-player experience is not designed.** No starter robot, no raid-free period, and veterans can raid newcomers immediately. Fix: starter robot, first 10 minutes raid-free, and a tutorial steal against a bot base.

11. **[Med] Stolen-robot economy is undefined.** It is unclear whether a thief's stolen robot earns cash, and when earnings stop while carried. Fix: specify earnings per state (carried, base, guard) and put it in the unit tests.

12. **[Med] Scope and estimates are too low.** M1–M4 total 4–5 weeks for one developer. M2 includes a "security pass" that must also cover cross-server design. M3 (DataStore, upgrades, UI) in one week is tight. M4 (low-poly art, animation, sound, QA, soft launch) in 1–2 weeks is not realistic. Fix: plan roughly 8–10 weeks solo, or add an artist and a QA pass.

13. **[Med] Arena is advertised as a fix but shipped last.** The "nothing to do late game" fix is in the pitch table but sits in M5, after launch and only if D1 ≥ 25%. Fix: either drop it from the pitch or move a minimal version into launch scope.

14. **[Med] Metrics are not measurable as written.** "Playing at once" is a live snapshot (the search numbers are too), so the 200-CCU kill rule needs a defined measurement. D1 ≥ 25% needs a cohort definition. The "small ad test" has no budget, and per the user's rules its cost needs confirmation before any spend. A 12-minute average session is 3–4 rounds, which is plausible but should be tracked.

15. **[Low] Name and discovery risk.** "Steal A Robot!" and "Hack and Steal a Robot" already exist, so "Robot Heist" risks search confusion. Fix: check name availability and trademark, and pick a title that does not reuse "steal".

16. **[Low] Kill rule is late.** Four weeks plus an ad test before a pivot decision means a theme change lands after most of the budget is spent. Fix: a leading-indicator check at week 2 of soft launch and a 8-week hard gate.

## 2. Statistical risk report

Input data (PLAN.md only): 40 steal-themed search results; about 34 under 1,000 players (34 used as exact); the top four were 388K, 142K, 44K and 7.2K; robot-themed entries were 0, 0, 365 and 343.

### 2a. Share under 1,000 players (Wilson, 95%)

- p̂ = 34/40 = 0.850, n = 40, z = 1.96, z² = 3.8416
- z²/n = 0.0960, z²/(2n) = 0.0480
- Center = (p̂ + z²/2n) / (1 + z²/n) = (0.8500 + 0.0480) / 1.0960 = 0.8193
- Half-width = z · sqrt(p̂(1 − p̂)/n + z²/4n²) / (1 + z²/n) = 1.96 · sqrt(0.0031875 + 0.0006003) / 1.0960 = 1.96 · 0.06155 / 1.0960 = 0.1101
- **95% CI = 0.709 to 0.929 (70.9% to 92.9%)**

### 2b. Share over 10K players (Wilson, 95%)

- Known over 10K: 388K, 142K, 44K, so 3/40 = 0.075 (7.2K is over 1K but under 10K).
- Center = (0.075 + 0.0480) / 1.0960 = 0.1122
- Half-width = 1.96 · sqrt(0.075 · 0.925/40 + 0.0006003) / 1.0960 = 1.96 · 0.04832 / 1.0960 = 0.0864
- **95% CI = 0.026 to 0.199 (2.6% to 19.9%)**
- Two entries over 1K are not listed, so the true count is between 3 and 5 (7.5% to 12.5%).

### 2c. Expected outcome per new steal-themed entry

| Outcome | Empirical share | 95% Wilson CI or range | Note |
|---|---|---|---|
| Fail (under 1K) | 85% (34/40) | 71% to 93% | |
| Niche (1K to 10K) | 2.5% (1/40) | up to 7.5% | 2 unlisted entries are unsplit |
| Hit (10K+) | 7.5% (3/40) | 2.6% to 19.9% | up to 12.5% if both unlisted are hits |

Robot-themed entries (4 reported): 4 of 4 under 1K, 0 of 4 over 1K. Wilson lower bound for 4/4 is 0.51, so the under-1K share is only bounded to 51% to 100%. Four entries cannot show whether the theme helps or hurts.

Caveat: this is a small, survivor-biased sample. It consists of search results, not all games ever released, and search favours games that are live and discoverable. Failed or abandoned releases are missing, so the true failure rate is likely higher than 85%. "Playing" is a snapshot taken on 2026-12-15, not lifetime players.

### 2d. Risk register (likelihoods are judgment estimates)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Stays under 200 CCU at 4 weeks (kill rule) | 80% | High | Gated prototype, 8-week hard gate, define CCU metric |
| Duplication via steal/craft race | 35% | High | Single-owner transactions, item ledger, race tests |
| Speed or teleport-steal exploits | 60% | Medium | Server-side validation and rate limits |
| Cross-server raid design unresolved | 50% | High | Decide architecture before M1 |
| Policy flag (paid random, under-13) | 25% | High | Policy review, cosmetic-only crates, odds disclosure |
| Scope slips 2x | 70% | Medium | Re-estimate; cut Arena from launch |
| Defender stalemate | 40% | Medium | Track raid success rate; cap turret density |
| Griefing drives new-player churn | 60% | High | Starter robot, raid-free start, spawn protection |
| Name collision and poor discovery | 30% | Low | Distinct title, trademark check |

## 3. Verdict

**Go-with-changes.** The sample does not show that steal-and-defend is the best idea: the genre is crowded, 85% of entries (95% CI 71% to 93%) sit under 1,000 players, and all four robot-themed entries are also under 1,000. Fund a 1 to 2 week gated graybox prototype of the steal and defend loop with an 8-week CCU check, not the full 8 to 10 week build. Resolve cross-server raids, the crate and shield monetization, and the metric definitions before any spend.
