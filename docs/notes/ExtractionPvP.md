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

## Map candidates (Sketchfab, all CC-BY 4.0 — credit author in-game)
| Pick | Faces | Link | Credit |
|---|---|---|---|
| GAME READY MILITARY BASE ASSET PACK | 58k | https://sketchfab.com/3d-models/47c0a32b43bf42abbb743458fbd95114 | Oxygen3D |
| modular military base low poly | 15k (37 textures, 67 MB glb) | https://sketchfab.com/3d-models/cc96aa9f48b547df8844074bf14e63fe | Salah3D |
| Military base | 10k | https://sketchfab.com/3d-models/9b8348bd887e404a9790e13a2656049b | JuliaIce |
| City map free | 246k (too heavy whole; split) | https://sketchfab.com/3d-models/00c4aa34478b492bafa37bd198587d14 | Katydid |
Props: Green Shipping Container (alpha_Arts), Wooden Camouflage Military Box (alpha_Arts), Set of Cardboard Boxes, Traffic Cones (NotAnotherApocalypticCo.) — all CC-BY.

## 2026-12-17 armory pass (Studio place "Place1", placeId 86218267176247)
Workspace/Armory: Rifle_M4, Rifle_AR15, Rifle_ACR (+ACR_SpareMag/2, ACR_Suppressor, ACR_Scope, ACR_Foregrip, Ammo_Rounds), Rifle_Tactical, Rifle_ASVal, Rifle_9A91 (+Suppressor_9A91; loose stock/bullet still inside model), SMG_P90 (+P90_* attachments). All rifles 4.2 studs, muzzle +X.
Workspace/Review: 2 soldier characters = the two opposing teams (user decision), chest rig, gun-icon sheet (UI), loose sights/mags.
Unplaced: 1-part model 375x437x2048 at (1984,-1029,670) — maybe map, unconfirmed.

## ADS reticle and shoulder-aim pass (2026-12-17)
- Red centre-dot reticle (4px, #FF2828) shows while holding right-click in sight mode; it marks the point of aim.
- Optic parts (glass/lens/scope/sight/reddot/holo/optic, size < 1 stud) are drawn at LocalTransparencyModifier 0.8 while aiming.
- ADS eye point: the EOTech glass centre when present, else the highest part top + 0.02; per-tool `AdsDrop` attribute (negative = raise gun).
  Tuned: M4 -0.042, Tactical -0.09, 9A-91 -0.19 (front post); ACR, AR-15, P90, AS Val default.
- B toggles the player attribute `ShoulderAim`: gun at CFrame(0.28,-0.34,-1.75), 4 degree roll, FOV 58, white 4-arm crosshair with a black outline; optics stay solid.
- SWAT model: strapped rifle (Object_35..39) removed from Team_A_Soldier and StarterCharacter.SWATBody.
- Verified by muted playtest screenshots for all 7 guns (sight) and M4/P90/ACR/9A-91 (shoulder).
