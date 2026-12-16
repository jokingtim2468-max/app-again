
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
