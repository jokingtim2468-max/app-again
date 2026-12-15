# Guild Arena (working title): Design Plan v0.1

Original fast-paced, stylized arena shooter for Roblox (same genre as RIVALS, our own name, weapons, maps and art). Phase 2 of `docs/ROBLOX_MONEY_PLAN.md`.

## 1. Pillars
1. **Fast and skill-first:** quick fights, movement matters, small fair stat bonuses.
2. **Guild pride:** play for your guild, climb a seasonal guild ladder.
3. **Always something to unlock:** levels, mastery, cases, seasons.

## 2. Modes
| Mode | Players | Round | Ranked |
|---|---|---|---|
| Free-for-all | 8–12 | 5 min / first to 30 kills | No |
| Practice | 1 + bots | Unlimited | No, no XP |
| Duel | 1v1 | First to 5 rounds | Yes |
| Team | 2v2 / 3v3 / 4v4 | First to 5 rounds, ~2 min rounds | Yes |
| Guild War | 4v4 guild vs guild | Best of 3 maps | Guild ladder |

## 3. Combat
- Time to kill ~0.6–1.2 s at mid range; headshots x1.5.
- Camera: **third-person**, over-the-shoulder, shoulder swap (Q); aiming tightens to a closer over-the-shoulder view. Optional first-person toggle for aiming-down-sights only.
- Movement: sprint, jump, slide (from sprint), **combat roll** (dodge roll in any direction while aiming, ~0.5 s, 2 charges, 3 s recharge; brief reduced hitbox, no invincibility), mantle.
- Third-person fairness: the server checks line of sight from the weapon muzzle, not the camera, so players can't shoot around corners they only see with the camera.
- Respawn: 3 s in free-for-all; none inside a team round.
- Loadout: primary + secondary + 1 utility (grenade, smoke, flash, shield wall).

## 4. Weapons (launch set, 10)
| Role | Weapons |
|---|---|
| Close | Scattergun, SMG, Burst Pistol |
| Mid | Assault Rifle, Battle Rifle, LMG |
| Long | Marksman Rifle, Sniper |
| Special | Crossbow (bolts explode, delayed), Energy Blade |
All unlocked by about level 10. Same stats in every skin.

## 5. Attachments (stat; pay-to-skip, earnable)
| Slot | Examples | Benefit | Tradeoff |
|---|---|---|---|
| Laser | Red / Green / Ion | Tighter hip-fire spread | Beam reveals you |
| Sight | Holo / Red dot / 2x | Smaller aim cone | Slower aim-down-sights |
| Barrel | Compensator / Long | Less recoil / range | More visible flash / slower handling |
| Grip | Angled / Vertical | Faster aim-down-sights / less vertical recoil | Slight sway |
Rarity: Common → Rare → Epic → Legendary. Top rarity bonus capped ≤ 15%.

## 6. Progression and money
- XP: kill 100, assist 50, round win 250, match win 500, objective 150.
- Levels 1–100 per season + prestige badge. Weapon mastery at 100 / 500 / 1,000 kills.
- Cases: skins, charms, attachments; key tiers (Standard / Premium / Elite) with better rarity odds, all odds shown in full, pity counter, duplicates turn into currency.
- Boosters: 2x XP, 2x mastery, bonus streak rewards, guild boost, VIP +25% (max 3x).
- Season pass: 50 tiers, free + paid track, cosmetics only.

## 7. Matchmaking and anti-cheat
- Hidden skill rating (Glicko-2) + gear score; bots fill matches below the minimum player count; region-based servers.
- Server checks every shot (line of sight, range, fire rate), movement checks, stat outlier flags.
- Cheater pool (shadow ban) only after several independent signals; human review before permanent ban; appeal form.

## 8. Visual design
**Style (revised 2026-12-15, not sci-fi):** bright, daylight, playful-modern, like the RIVALS-style arena shooters on Roblox (reference only, nothing copied). Real-world modern guns, made chunky and stylized; Roblox-avatar-scale characters; saturated, sunny maps (town square, docks, backyard, warehouse); 3D props built from faceted angled plates and chamfered edges per our 3D rules.
**References studied:** ArtStation "Rivals-themed main menu UI" by Acts (bright blurred map backdrop, colored category tabs, big yellow Deploy button, level bar on top); dmproduction "Minimalistic Roblox Shooter UI Pack" (weapon grid with equip/price, detail panel on the right). Takeaways: the map itself is the menu backdrop (blurred), colorful category tabs, one big warm primary button, chunky readable bold font, weapon cards with silhouettes.
**Superseded:** the dark sci-fi foundry/neon concept images and the character render in `docs/pvp-arena/concepts/`.

| Token | Value | Use |
|---|---|---|
| Background / panels | `#0E1116` at 85% opacity | HUD backdrops, menus |
| Panel edge highlight | `#2A3240` 1 px | Frames |
| Primary accent (cyan) | `#22D3EE` | Your team, buttons, XP bar |
| Enemy (coral) | `#FB5E5E` | Enemy outlines, damage |
| Reward (amber) | `#F5B83D` | Currency, streaks, Legendary |
| Rarity | Common `#A3AAB8` · Rare `#3B82F6` · Epic `#A855F7` · Legendary `#F5B83D` | Case items, attachments |
| Success (emerald) | `#34D399` | Wins, confirmations |
| Display font | Bold condensed (e.g. Montserrat ExtraBold) | Titles, "VICTORY" |
| Numbers font | Monospace (e.g. RobotoMono) | Ammo, HP, timers, stats |
| Corner radius | 6 px (chamfered look) | Buttons, panels |

**HUD layout:** top-left score/timer · top-right kill feed · bottom-center HP + roll charges · bottom-right ammo + utility · centre reticle (changes with sight) · guild tag above names.
**Menus:** Play (mode cards) · Loadout (3D gun preview, attachment slots) · Cases (odds panel always visible) · Guild · Season pass · Settings.
**Interaction states:** Default / Hover (glow +10%) / Pressed (scale 0.96) / Disabled (40% opacity). Tweens 0.15 s, bounce easing on rewards.

## 9. Maps (launch, 4)
Small symmetrical arenas, 3 lanes, ~60×60 studs for duels, ~120×120 for 4v4: Foundry (industrial), Rooftops (neon city), Canyon Outpost (desert), Glacier Lab (ice).

## 10. Build plan (once Phase 1 funds it)
| Step | Content | Estimate |
|---|---|---|
| 1 | Movement + 3 guns + server hit checks, Practice mode | "2 weeks" |
| 2 | Free-for-all + Duel, 2 maps, matchmaking + bots | "2 weeks" |
| 3 | Progression, saving data, attachments | "2 weeks" |
| 4 | Cases + odds UI + Roblox restriction checks, shop | "1 week" |
| 5 | Team modes, guilds, Guild War, all maps | "3 weeks" |
| 6 | Anti-cheat pool, security audit, closed beta | "2 weeks" |
| 7 | Season 1 launch | "1 week" |
Total ≈ 13 weeks.
