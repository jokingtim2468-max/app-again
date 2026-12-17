---
tags: [roblox, extraction-pvp]
---
# Extraction PvP — progress

- Code: `games/extraction-pvp/` (raid loop, loot, extraction, server-checked shooting, trader, DataStore stash). Not playtested yet.
- 2026-12-17: user imported 16 Sketchfab models into Studio **Place1** (Workspace, all named `Sketchfab_Scene`). Nothing renamed/moved yet.
  - Guns: M4 (`m1a4_104_low.fbx`), AR-15 (`AR-15 LP.fbx`), P90 + all modules (`P90All_Modules.FBX`).
  - Attachments: suppressor (`Suppresor`), scope (`Sight 1`), red dot (`ZERVG`), handguard, STANAG 30 mag, extended mag.
  - Possible map: model with `Cylinder001` parts, ~375×437×2048 studs — unconfirmed.
  - Unknown: models with parts `Body`, `korobka`, `Object_35..`, `node_0`, `Cube.047`, `Main body/Mag+cover` — ask user.
  - Scales wildly inconsistent (P90 ~1234 studs, mags <1 stud).
- Next: move to `ServerStorage/Assets/{Weapons,Attachments,Map,Unsorted}`, normalize scale (rifles ~4.2 studs), screenshot unknowns for user, then hook into weapon config + attachment slots.
