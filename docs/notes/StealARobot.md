
## 2026-12-16 — v61: walk-in zones, Index, achievements, VIP, admin spawn/gift, guns, cars
- Zone gates: Barrier is a gray see-through wall (CanCollide off, Transparency 0.65). Posts/beam/BuyPoint removed. ZoneUnlock + ZoneGuide scripts disabled. No zone purchase anymore.
- Progress (SSS.Progress) + RS.Achievements: Index of eggs/robots, achievements, head titles (BillboardGui "AchTitle").
  - Saves to DataStore Progress_v1. "First 100" uses GlobalStats:IncrementAsync("UniquePlayers").
  - Needs Game Settings > Security > Enable Studio Access to API Services. Without it, data lasts only the session.
  - EggHatching fires ServerStorage.RecordHatch(owner, eggType, robotName).
- Achievements: Pioneer (first 100), VIP, Owner, Tutorial (first hatch), Speed 100/1k/10k/100k/1M, Collector (10 robots).
- VIP pass (ShopConfig PassVIP, Id 0 until created): VIP title and achievement, 1.5x money (RobotIncome), 1.5x speed gain (TreadmillSpeed).
- Speed Boost product is now a 2x speed-gain boost for 15 min (player attribute GainBoostUntil, stacks), not flat speed.
- Admin: the panel button is at right-middle. SPAWN (search, then click) and GIFT (player, then cash/speed/egg/item) menus.
  - Code: OwnerPanelGui.AdminMenus (client) and SSS.AdminTools (server, owner-checked).
  - To add spawnables, put a Model in ServerStorage.Spawnables.Cars or a Tool in Spawnables.Items.
- Guns: any Tool with attribute Gun=true (Damage, FireRate, Range). The client sends the aim point to RS.GunFire; SSS.GunServer handles rate limit, raycast, damage and tracer. The placeholder is "Blaster".
- Cars (free Toolbox, all scripts audited): Lambo (Aventador, radio stripped), Bugatti (Vision GT), Porsche (918), Go-Kart (custom).
  - Test drive: Lambo 60 studs/3s, Bugatti 229, Porsche 36.
  - The "Drivable Super Sports Car" didn't drive, so it was removed.
- Security sweep: 155 scripts scanned, no backdoor patterns. Owners list = 10291570788, 1812435371.
  - Leftover empty folder: Workspace."+- 2025 FPIU -+" (comment-only README) — harmless, not deleted.

## 2026-12-16 — v63: trading, rebirths, custom leaderboard, collect + Auto Collect pass
- Collecting: robots store earnings in attribute `Stored` (green "$X" tag above them). Run within 5 studs to collect (client RobotCollect fires RS.CollectRobot; the server checks the owner and a 70-stud range, because robots roam client-side).
  - Pass `PassAutoCollect` (ShopConfig, Id 0) pays straight to Money.
- Rebirth (SSS.Rebirth, RS.RebirthRequest): cost = 1e6 × 4^n, and each rebirth adds +25% income (RobotIncome).
  - Wipes: money, speed, Base/Treadmill levels, pen robots, placed eggs, and egg tools without the `FromRobux` attribute.
  - Kept: passes, Robux eggs (ShopService passes fromRobux=true to GiveEggHook), boosts, achievements, Index.
  - Saved in Progress_v1 as `rebirths`.
- Trading (SSS.TradeService, RS.TradeAction / TradeEvent): open to everyone.
  - Tradeable: pen robots (with `OwnerUserId`) and inventory egg tools. At most 12 items per side.
  - Removing an item clears both READY ticks and locks READY for 5s (scam protection).
  - Every item is re-checked on execute, and the receiver's pen must have room.
  - A traded robot's stored cash goes to the old owner. The player attribute `Trading` blocks rebirth mid-trade.
- EggHatching hooks: GiveRobotHook(player, name), FreeSlotsHook(player). Robots get a `RobotId` GUID.
- SocialUI (client):
  - Custom leaderboard top-right (Money, Rebirths); the default PlayerList is hidden.
  - Clicking a row or another player's character opens a player card with a green TRADE and a red EXIT button.
  - Incoming request popup with ACCEPT / DECLINE.
  - Trade window: you give / they give / your robots & eggs; READY shows "WAIT n" during the lock.
  - REBIRTH button on the left.
- Admin: Spawn lists robots (into your pen). Gift adds robots (count) and rebirths (negative removes).
- Tested solo: collect, rebirth wipe, robot gifting, leaderboard, rebirth dialog. NOT tested: two-player trading (the Studio test here is single-player).

## Zones 4–10 (save v65)
| Zone | Gate z | Egg (key) | Boss | Chase speed | Recommended speed pts | Sell price |
|---|---|---|---|---|---|---|
| 4 | 250 | Circuit (CircuitEgg) | Firewall | 60 | 539 | 250,000 |
| 5 | 315 | Plasma (PlasmaEgg) | Surge | 82 | 784 | 2.5M |
| 6 | 380 | Quantum (QuantumEgg) | Paradox | 110 | 1,114 | 25M |
| 7 | 445 | Nebula (NebulaEgg) | Supernova | 149 | 1,559 | 250M |
| 8 | 510 | Inferno (InfernoEgg) | Meltdown | 201 | 2,317 | 2.5B |
| 9 | 575 | Void (VoidEgg) | Oblivion | 272 | 4,096 | 25B |
| 10 | 640 | Celestial (CelestialEgg) | Omega | 367 | 8,680 | 250B |

- Gate z = 185 + 65(k-3); eggs = Zone3Eggs cloned +65(k-3) z; boss scripts = BossOverclock clone, CHASE = 45·1.35^(k-3), PATROL = 9+2(k-3), SAFE_Z = gate-10, HOME z gate+45; boss model scale 1+0.1(k-3).
- 35 robots (5 per egg) in ReplicatedStorage.Robots are PLACEHOLDER recolors (attr Placeholder=true, BaseModel) — need user design approval.
- Income = floor(200·3^(k-3)·{0.5,0.8,1.2,2,4}); odds 40/30/18/9/3; hatch 60+15(k-3)s.
- Verified in playtest: 16 eggs per zone with correct EggType, all 7 bosses spawn and patrol, GiveRobotHook("Celestia Prime") ok, no script errors. Not verified: catching a player at high chase speeds.
- v66: zone robots now share one body per zone (user OK'd same design per zone): Z4 Robot-9000, Z5 Sparky, Z6 Gearhead, Z7 Nova Drone, Z8 Titan Prime, Z9 Robot-9000 ×1.25, Z10 Sparky ×1.25. Zone main/accent colors; brighter + bigger by rarity; Legendary gets Metal material.
- v68: fixed zone-robot NameTag/InfoTag text (were showing base robot's name/rarity/income). Visually checked all 35 in a lineup.

## v70 — egg chain, mutations, Owner Bot
- Egg chain rule (user): 10 zones, 10 eggs, 5 robots each; each egg's lowest (40%) = previous egg's Legendary, then 4 new Uncommon/Rare/Epic/Legendary at 30/18/9/3%.
  Incomes: new = L(prev)×{1.3,1.7,2.2,3}, so the top robot ×3 per zone (Titan Prime 200 → Celestia Prime 3,936,600).
  New zone 2 (Gearhead, ice blue): Frostbit, Icicle, Snowplow, Blizzard. Zone 3 (Nova Drone, gold): Rivet, Piston, Turbine, Overdrive.
  Removed the unused zone 4–10 Commons: Byte Bug, Zapling, Qubit, Stardust, Ember, Shade, Halo.
- Mutations (rolled on hatch in EggHatching.spawnRobot, multiply Income): Galaxy 0.3% ×5, Rainbow 1% ×3, Diamond 2.5% ×2, Gold 6% ×1.5. Shown ABOVE rarity on InfoTag (tag grows 1.5×; Rainbow/Galaxy use a UIGradient).
- spawnRobot now keeps the template scale (fullScale), so bigger zone robots stay big.
- Owner Egg → only "Owner Bot" (was Omega Overlord, renamed): Income 1e18, attr Infinite → shows ∞/s. Money is capped at 9e18; the $/s IntValue is clamped.

## v71 — Events
- ReplicatedStorage.EventConfig: events (10 min each): DiamondRain/GoldRush/RainbowStorm/GalaxyNight (10x that mutation + falling neon rain), LuckySurge (3x all), DoubleMoney, DoubleSpeed. Several can run at once; state = workspace attr Event_<Key> = end os.time(). Helpers: active(), moneyMult(), speedMult(), mutationMult(), personal(player, "Money"|"Gain"|"Luck").
- Mutations STACK during any event: each mutation rolls on its own (chance × event mult × personal Luck 2x); multipliers multiply; label "Diamond + Gold". Outside events: single roll.
- ServerScriptService.EventService: random event every hour (HOURLY 3600); StartHook (bought events, adds time if already running); AdminEvent remote (owner-checked): start / stop / announce, scope "server" or "global" (MessagingService topic SAR_GlobalAdmin, only works in the published game), boost self 2x Money/Gain/Luck 15 min (stacks).
- Shop products (ids 0 until made): EventRandom (cheap) + Event<Key> per event (set 2x the Random price in the Dashboard). Buying starts it for that server and thanks the buyer.
- Client EventUI: top-middle banner rows with timers, big announcements (6 s), rain.
- Owner panel: Gift moved to (20,834) (it overlapped Spawn), new EVENTS button (194,834) → window: This server / All servers, Announce, Random, each event, Stop all, Boost yourself.
- Verified: 3 events at once, stacked mutations on 10 hatches, announce banner, admin remote calls, Events window. Not verified: global events across real servers (Studio only).

## v72 — Bought boosts
- ShopConfig cards with Options (each option = own dev product, Id 0 until created): Boost{Money,Gain,Luck} (Self, "ONLY APPLIES TO YOU") at 30m/1h/3h/1d = 150/250/600/2000 R$; ServerBoost{...} at 5x (750/1250/3000/10000).
- ShopConfig.byId now returns (item, option). ShopService grants via BoostService.GrantHook.
- BoostService: attrs <Kind>BoostUntil (self) / Server<Kind>BoostUntil (everyone in the buyer's current server, follows them); stacks; saved in DataStore Boosts_v1; announces "name: 2x Money for all for 1 hour!!!" and "name joined with ...".
- EventConfig.server(kind), EventConfig.boost(player, kind) = personal × server; used by RobotIncome (Money), EggHatching (Luck), TreadmillSpeed (server Gain; personal Gain = old GainBoostUntil).
- Admin announcements are prefixed "username: ".
- EventUI banner shows server boosts (with who) and "YOUR 2X ..." rows; timers show h:mm:ss.

## v75 — Shop redesign, starter pack, top event banner
- EventUI banner anchored to the very top (0.5,0,0,4), compact rows.
- New StarterPlayerScripts.ShopUI: chunky tabbed shop (STARTER/PASSES/BOOSTS/EVENTS/CASH), pop-in tweens, hover/press scale, HUD 🧺 SHOP button with "!" badge; restyled AWARDS/REBIRTH HUD buttons. Wheel prompt fires ShopUI.Open.
- Starter Pack (ShopConfig.StarterPack, OneTime): 3x Rare Egg (Fast, 15 s hatch via GiveEggHook 5th arg HatchTime), +$500K, 2x luck 30 min. StarterPackBought persisted in Boosts_v1.
- Verified in playtest: shop renders; GiveEggHook(p,"RareEgg",3,true,15) gives 3 "Rare Egg (Fast)" tools with HatchTime=15.
- Not verified: real purchase (Ids are 0 → shows SOON), DataStore persistence.
- Figma mockup "Shop Redesign v2" (file FDiN6BPI6rygRYqmgKHq73) — Figma Starter plan MCP limit reached.

- Starter Pack price: R$150 (ShopConfig Price=150, WasPrice=300). Banner shows pulsing "50% OFF" badge + crossed-out "R$ 300"; button sub shows "R$ 150". Create the dev product at 150 R$.
- Starter banner: ribbon no longer cut off; empty space filled with "Popular Picks" pass tiles.
- Haiku agent: INDEX HUD button now restyled (keyOf matches child TextLabel); UPGRADES window restyled (visual only) in ShopMenus.
- SideBar (ShopUI): left column = SHOP + MENU. MENU slides out a panel: PLAY (Index/Awards/Rebirth, reparented original buttons, ZIndex 5) and SETTINGS (Music toggle reparented from MusicToggle). Panel closes after choosing.
- Settings (SideBar MENU): Music, Sound effects (mutes workspace Sounds, BaseVol attr), Hide others' robots (LocalTransparencyModifier on other pens' Robots, refresh 2s), Low graphics (GlobalShadows off, particles/trails/beams off). Client-only, reset on rejoin.
- Private servers: target 50 R$/month (set in Creator Dashboard; Open Cloud PATCH failed with an MCP token header error). ShopConfig.PRIVATE_MULT=2: server boosts + events use PrivateId/PrivatePrice in private servers; server publishes workspace attr IsPrivateServer (client cannot read PrivateServerId). Not enforced server-side yet if a normal-price id is bought in a private server.
- Bosses (all 9 Boss* scripts): dirt puffs (6 sand bits, 0.55s tween) under the stepping foot on each step; catch is a coin flip (BossAttack = Kick|Throw). Kick: right leg winds back 0.4s, boots at KICK_HIT=0.55s; BossAlert freezes the player then launches 110 fwd / 45 up with "<BOSS> KICKED YOU!".
- AntiCheat (ServerScriptService): 4 Hz server check. Speed/teleport vs player's MoveSpeed attr x1.6 +14 (teleport > max(120, 3x allowed)); fly = airborne >2.5s without falling. Pull back to last good spot; 12 strikes/min = kick. Exempt: owners (unless AC_TestAsPlayer), seats, PlatformStand, 3s after spawn, BossHit 4s, BatHit 3s, AC_Grace attr. Verified: 200-stud teleport and hover both pulled back; normal walk/jump = no strikes.
- Remote hardening (Haiku agent, v86): rate limits on OwnerPanel/AdminTools/collect/sell/equip/trade/rebirth; setMusic inf fix; Gun owner-gated + finite aim; egg pickup 15-stud server range check. Open: treadmill AFK farm (any belt, no motion check) needs a design decision.
- Treadmills: own base only. Each Map.Treadmills.StarterTreadmillN has attribute Pen="PenN" (nearest pen, 52 studs). TreadmillSpeed treadmillUnder returns nil unless that pen OwnerUserId == player; TreadmillAutorun does not lock on to others' belts. Verified: own +8 in 4s, other +0.
- TreadmillAutorun: red "NOT YOUR TREADMILL!" pop-in popup (4s cooldown) when stepping on another base's treadmill.

## Owner Sheriff (Valorant revolver)
- Tool `ServerStorage.Spawnables.Items.Sheriff`, built from workspace "Valorant Revolver" scaled 0.45. Invisible Handle sits at the grip with the barrel along -Z; Muzzle attachment at the barrel tip; parts are welded.
- Attributes: Gun=true, FireRate 0.35, Range 500, Damage 50, Tracer="Sheriff". Client uses the Blaster's GunClient.
- GunServer: `sheriffTracer` draws a fading neon streak, a muzzle flash with a PointLight, a hit spark and a shot sound. Firing is still owner-only and server-raycast.
- `ServerScriptService.OwnerSheriff`: on each owner spawn it removes the Bat and gives the Sheriff.
- Verified in a playtest: the Bat was replaced, 4 shots killed a test dummy, and the gun is held barrel-forward (screenshot).

## Quick fixes (after the Sheriff)
- Volume slider: ShopUI moves `MusicToggle.VolumePopup` into the Settings panel, always shown at (1,-56,0,26), 124x30. In BackgroundMusic the music button now mutes/unmutes when the slider sits in Settings. The slider track is (1,-60) and the % label is 38x20. Checked with a screenshot.
- Egg names: Zone 1 CommonEgg = "Scrap Egg", Zone 2 UncommonEgg = "Frost Egg", Zone 3 RareEgg = "Engine Egg" (the config keys are unchanged so saves keep working). Shop texts updated.
- Wall clipping: SpeedEngine sweeps now start BACKSTEP 1.2 studs behind the player (a Blockcast that starts touching a wall ignores it). SKIN went from 0.1 to 0.6.
- Signs: SHOP (16x5.4), BUY (12x4, +2 offset) and UPGRADES (11x2.4, +4.2 offset) billboards are sized in studs, not pixels, with MaxDistance 300. Checked with screenshots.
- The Valorant Revolver source model moved from the map to ServerStorage.

## Zone rebuild, phase 1 (layout + biomes + speeds)
- The old 160-wide corridor with dirt cliffs (3,364 parts), 82 trees, CorridorDecor, CorridorGround and CorridorSnowfall was removed.
- New layout for 30 zones: zone k spans z = 60+(k-1)*140 to +140, playable x ±150, with terrain cliffs at |x| 160–200 and an end wall at z 4260. Map attributes: ZoneStart=60, ZoneDepth=140, ZoneHalfWidth=150, BiomeNames (pipe-separated).
- Biome terrain (per-material colours, set globally): 1 Snow, 2 Glacier, 3 Ground (scrapyard), 4 Pavement (circuit), 5 Mud (plasma), 6 Salt (quantum), 7 Basalt (nebula), 8 CrackedLava (inferno), 9 Slate (void), 10 Limestone (celestial), 11 Ice (crystal), 12 Asphalt (toxic), 13 Rock (storm), 14 Sand (tidal), 15 LeafyGrass (jungle), 16 Sandstone (desert), 17 Grass pink (candy), 18 Concrete (neon city), 19 Brick (clockwork), 20 Cobblestone (dragon), 21–30 reuse materials (Slate, Limestone, Salt, Pavement, Asphalt, Ice, Rock, Basalt, WoodPlanks, Glacier).
- Gates 2–30 moved to their zone's entrance line, barrier widened to 300, and the sign title now reads "ZONE k · BIOME". The 16 eggs per zone are scattered across x ±130, z0+30..z0+125, at least 16 studs apart. ChampionShrine moved to z 4230.
- Bosses (all 29): HOME (0,1,z0+80), patrol x ±120 and z0+35..z0+128, SAFE_Z = z0. CHASE = 85% of moveSpeed(the sign's recommended speed), PATROL = 20%, RETURN = 50%. New WINDUP 0.9 s: the boss stands still after spotting a thief. Zone 11 Shatter dropped from 422 to 377; Apex from 6006 to 713.
- Sheriff gets Item="Sheriff" so the custom EggHotbar shows it (that was why it seemed missing). Verified: slot 1 shows the Sheriff.
- Still to do: biome props/decor, new guard creatures per zone (designs need the user's approval), unique egg shapes, themed robots, refining the treadmill and fences.

## Fixes: big eggs, upgrade window, ground level, sell hut
- Wild eggs are shown at 1.8x: in `EggHatching.setupWildEgg` (WILD_SCALE), keeping the base on the ground, with CanCollide=false on all parts and the prompt range raised to 12. `pickUp` scales the egg back to 1x, so carried and pen eggs are unchanged.
- Upgrade window bug: `btn.MouseLeave:Connect(release)` passed the mouse X coordinate as the scale (about 21x). It now calls release(1).
- Terrain grid: a terrain surface can't sit at y=1. The biome floor is now WriteVoxels with full cells for y -8..0 (surface y=2). WoodPlanks collides differently (surface 0), so zone 29's floor is Concrete. A ZoneRamp WedgePart (320 wide, z 43–49) bridges spawn y=1 to y=2. Zone eggs sit with their bottom at y=2; bosses use GROUND_Y=2.
- SellHut scaled 0.8 (now 10.8 per side, next to the Buy stall's 9.6x13x7); SELL billboard is stud-sized at 9x3.
- Still waiting: the Buy stall avatar ("hatrobloxreallybad" isn't a Roblox username; need the exact name or user ID).

## 2026-12-16 — F-14 jet, egg size, zones 16–30 finished (saves v112–v119)

### Egg size
- EggHatching `WILD_SCALE` 1.8 -> 1.35. `pickUp` now calls `egg:ScaleTo(1)` after removing Nest/PromptHolder, so a carried egg is normal size (before, it stayed 1.8x in your arms).

### Robot incomes (co-owner left them at 0)
- Income attribute and InfoTag text parsed from EggConfig comments: pattern `Robot = "X", Chance = N},  -- Rarity $1,234/s`.

### F-14 Tomcat (owner/admin only)
- Template: `ServerStorage.Spawnables.Cars["F-14 Tomcat"]` (Jet=true). Invisible Body 12x4x38 (PrimaryPart, -Z = nose) + welded massless meshes, PilotSeat, MissileSpawn/MachineGun/FlareSpawn markers, LinearVelocity + AlignOrientation (MaxAngularVelocity 2.4, Responsiveness 40), Afterburner particles. Health 400. Original kit kept in `ServerStorage.F14_Original`.
- Spawn: owner panel Spawn list -> AdminTools.spawnCar sees Jet attr -> `JetServer.SpawnJetHook`. Spawns 140 studs up, 60 ahead, already moving at 200, seats the owner, SetNetworkOwner(pilot). One jet per owner; empty jet removed after 15 s.
- `ServerScriptService.JetServer`: remotes in `ReplicatedStorage.JetRemotes` (Missile, Gun, Flares, Crash), all validate pilot seat + isOwner + rate limits.
  - Missiles: speed 620, turn 4.5 rad/s, life 30 s, cooldown 1.2 s, 220 dmg in 22 radius. Unlimited. Flares (FlaresUntil) make them retarget the nearest live flare.
  - Gun: 0.07 s, range 1400, 12-degree cone from nose, 14 dmg to players, 9 to jets.
  - Flares: Q, 6 s cooldown, 12 neon flares with smoke Trail + sparks, velocity 0.8x jet.
- `StarterPlayerScripts.JetClient`: mouse-aim (camera yaw/pitch, jet AlignOrientation follows with bank), W/S throttle (max 380), A/D roll, Shift boost +180 for 3 s (9 s cd), E barrel roll, LMB gun, F/RMB missile, Q flares. Radar: SelectionBox + label for every player and jet within 4000 (players cyan, jets red, locked yellow); lock = 18-degree cone held 0.6 s. HUD top-right. Fallback poll starts flight if Seated was missed.
- Sounds (free Creator Store): engine 82496091617037 (two out-of-step copies, x1.13 pitch, noise drift) + drone 1843769253 for wind; missile 717392973; gun 9116361236; boom 138533090376585; flare 1744630742; incoming warning 8704526479.
- Admin leave cleanup: AdminTools PlayerRemoving destroys every instance with `SpawnedBy == UserId` (cars, jets, missiles, flares).
- Verified: flight, lock, missile hit (400 -> 180) and kill, flares visible, all sounds load. Not verified: admin-leave cleanup, flare decoy vs a live missile.

### Zones 16–30 content
- 60 robots built with `ServerStorage.TEMP_RobotsA_Lib` (co-owner's builder). Faceted only (blocks, wedges, chamfered tops; no spheres/cylinders).
  - Tiers: Uncommon cube-bot (bouncy), Rare walker (walk), Epic tank (mech, x1.1), Legendary big humanoid with aura (mech, x1.2).
  - Per-zone palette {primary, secondary, accent, material} + signature: Desert nemes, Candy lollipop, Neon fins, Clockwork gear+key, Dragon horns+wings, Ghost wisps (glass), Solar ray crown, Lunar crescent, Cyber antennas+circuits, Atomic electrons, Rainbow stripes+arc, Titan crest, Cosmic star shards, Infinity double loop, Godly halo+wings.
- Egg templates Ghost..Godly (21–30): clones of DragonEggTemplate recoloured by luminance (neon -> accent, dark -> secondary, rest -> primary) plus the zone signature topper. Shapes are still shared (user wants unique egg shapes later).
- `Map.Zones.Zone16Eggs`..`Zone30Eggs`: 16 eggs each, x +-130, z0+30..z0+125 (z0 = 60+(k-1)*140), min spacing 16, grounded by raycast. Verified in a playtest: all 240 got Pick Up prompts, no errors.
