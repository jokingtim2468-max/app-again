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

## Pass 3: sounds, casings, P90 optic, sensitivity, third-person B, spread
- Per-gun `ShotSound` attribute (free Creator Store audio): M4 113450029049580, AR-15 73134667815676, ACR 76727380063178,
  Tactical 6862108495, AS Val 5707240744 (suppressed), 9A-91 76530839776785, P90 92011177452282. Used for local and remote shots.
- Casing landing clink: GunSounds.Casing 9113631067, played on each casing's first Touched (verified 9/9 casings mid-burst).
- P90: Armory P90_RedDot welded on top of the receiver (P90_RedDot_Mounted), AdsDrop -0.02.
- Mouse sensitivity: 0.45 base, x0.6 when aiming.
- B = third-person over-the-shoulder: CameraMode Classic, zoom 6, Humanoid.CameraOffset (2.1,0.5,0), mouse locked,
  body faces camera yaw, viewmodel gun placed at the SWAT right shoulder (feet+4.45, right 0.55, fwd 0.75) aimed at the crosshair.
  The R15-held tool is hidden locally. Known gap: SWAT arms are static (no arm pose); other players see the R15-held tool.
- Spread (random cone): hip 1.6 deg, sights 0.3 deg, shoulder 0.9 deg (0.5 aiming); x1.6 while moving.

## Pass 4: sound timing, AR-15 volume, 9A-91 flip, terrorist body
- Measured every sound with AudioPlayer -> Wire -> AudioAnalyzer (PeakLevel per frame, Edit mode):
  ACR shot had 0.34 s silence -> `ShotStart` 0.33; 9A-91 0.03; MagOut click at ~0.95 s -> starts at 0.8;
  casing file has several clinks -> stopped after 0.3 s.
- AR-15 old sound peaked at 0.044 (vs ~1.0 for others) -> replaced with 136848948670737.
- 9A-91 model was mounted backwards on the tool (muzzle toward the camera): rotated 180 deg about the
  handle up axis through its extent centre (welds disabled during the move). New AdsDrop -0.17.
- SWAT model deleted (user: low poly, will supply another). StarterCharacter body is now a static clone of
  Team_B_Soldier ("BodyMesh"), welded to HumanoidRootPart.
- Avatar Auto Setup on Team_B_Soldier failed twice ("no progress for 5 min"). The mesh is split by
  material, not limb, and has no bones, so the arms cannot be posed. Needs a rigged model (armature) instead.

## Pass 5: terrorist rig in Blender (R15)
- Source: C:\Users\tj_do\Downloads\terrorist.glb (Sketchfab, 14 meshes, 1.5M tris, 0.89M verts, 1 material, no armature).
  This is why Roblox Avatar Auto Setup timed out twice.
- Blender 5.0.1: joined meshes, merged by distance 0.0001, Decimate (collapse) to 17,996 tris / 8,954 verts,
  scaled to 1.80 m (feet at z=0). Faces -Y; the character's right = -X.
- Joints found from horizontal cross-sections: shoulder z 1.42 x +-0.20; elbow z 1.12 x +-0.275; wrist z 0.88 x +-0.31;
  hip z 0.92 x +-0.12; knee z 0.50 x +-0.145; ankle z 0.10 x +-0.18; neck z 1.52; head top 1.80.
- Armature "R15Rig" with R15 bone names (HumanoidRootPart non-deform, LowerTorso, UpperTorso, Head, L/R UpperArm,
  LowerArm, Hand, UpperLeg, LowerLeg, Foot), parented with automatic weights: 0 unweighted verts.
  Gun-hold test pose deforms cleanly.
- Exported C:\Users\tj_do\Documents\ExtractionPvP\terrorist_r15.fbx (16 MB, textures embedded) and terrorist_r15.blend.
- Third-person gun moved from on top of the shoulder to under the right shoulder (feet+4.12, right 0.42, fwd 0.95, -6 deg cant).

## Pass 6: dry fire, P90 mag, reloads, AS Val recoil, arms, SWAT rig
- Dry fire: GunSounds.DryFire = rbxassetid://9117028601 (Moviola toggle switch, one sharp click at ~0.04 s),
  TimePosition 0.03, PlaybackSpeed 1.3, stopped after 0.12 s. One click per trigger pull (flag reset on mouse-up).
- P90: mag mesh was loose rounds only; added Model.MagazineShell (Glass, RGB 38,40,44, Transparency 0.28) welded over it.
  P90_RedDot_Mounted moved 0.43 forward onto the rail and 0.03 down (it was floating over the mag).
- Mag detection: tool attribute MagParts (exact names, comma separated) overrides name matching; name matching now ignores
  parts smaller than 0.2 studs (AR-15 mag button / ejection parts). 9A-91 MagParts = "Cube.020_Mag+cover_0".
- Reload rewrite (fraction of ReloadTime): 0-.15 cant left 38 deg and lift into view, .15-.30 mag pulled out,
  .30-.36 swap, .36-.53 new mag comes up, .53-.57 seat bump + MagIn, .60-.80 rack (only when empty), then rest.
  ReloadTime cut to 72% on every gun (attribute ReloadFast marks it done).
- Recoil: per-gun Recoil multiplier (AS Val 0.7, P90 0.6, 9A-91 0.85, M4 0.95); kick clamped (pos 0.22, rot 5 deg);
  faster spring return while aiming; pitch pivots around the eye point while aiming so the sight never rises into view.
- First-person arms (ARMS_PATCH): 2-bone IK, upper 1.15 / lower 1.2 studs, shoulders at camera (+-0.62,-0.7,0.25).
  Right hand on the grip, left on the handguard (0.42 x muzzle Z); during reload the left hand grabs the mag,
  goes to a pouch, brings the new mag, then racks. Sleeves RGB 44,46,42, gloves RGB 24,24,26.
- Sights: only glass/lens parts go see-through (0.6) while aiming; housings stay solid. The red dot is now a Neon part
  on the optic's aim line (moves with the gun). ACR scope is one mesh with an opaque window, so it can't be seen through.
- New SWAT: Vector (32 KSVR parts) and the 2x2x1 import RootPart removed, scaled to 5.625 studs, rigged with Avatar
  Auto-Setup (Development) -> Workspace.Review.SWAT_R15 (R15, HipHeight 2.75). Body texture comes in white.

## Pass 7: two-gun loadout, new sights
- StarterPack now holds only ACR and AS Val; the other five tools moved to ServerStorage.UnusedGuns (not deleted).
- AS Val: clone of the P90 red dot as Model.ASVal_RedDot, welded to the Handle at (-0.02, 0.39+half height, -0.12),
  sitting on the receiver cover (kryshka top y 0.39). Same rotation relative to the Handle as on the P90.
- ACR: one-mesh Scope_Scope_0 (opaque painted window) moved to ServerStorage.ACR_OldScope. Replaced with Sight_Pack
  "Sight 5" box holo scaled x2.6: ACR_HoloBody + Sight_Glass (Glass, RGB 120,150,140, Transparency 0.55),
  bottom at Handle y 0.365, z -0.02. Sight_Glass sets the ADS eye height automatically.
- Not yet verified while aiming (user was in their own playtest); hip view shows the ACR holo seated on the rail.
- Calibrated in ADS (626 px tall viewport, ~0.0015 studs per px): ACR holo needs no AdsDrop (dot centred in window);
  AS Val red dot needed AdsDrop -0.024 (dot was 16 px high in the window). Both windows are open and see-through.

## Pass 8: rigged SWAT as the player, real arms in 1st and 3rd person
- StarterCharacter is now the auto-rigged SWAT (Workspace.Review.SWAT_R15 copy). Old terrorist StarterCharacter kept
  in ServerStorage.OldStarterCharacter_Terrorist. Joints built with Humanoid:BuildRigFromAttachments() while parented
  to Workspace (it does nothing under StarterPlayer): 15 AnimationConstraints (Avatar Joint Upgrade, no Motor6Ds).
  Eyelash WrapLayer part welded to Head. Arm lengths: upper 0.77, lower 0.65, hand (wrist->grip) 0.29 studs.
- Arms: copies of the character's own UpperArm/LowerArm/Hand MeshParts (SurfaceAppearance kept, everything else
  stripped) live in Camera.Arms. Each segment is placed so its rig attachments land on the IK joints
  (align local attachment vector to the world bone, roll from camera up / hand up).
  First person: shoulders camera-relative R (0.45,-0.72,-0.2), L (-0.35,-0.72,-0.5); support hand at muzzleZ*0.42
  clamped to [-0.6,-0.4]. Third person: shoulders = UpperTorso Left/RightShoulderRigAttachment world positions,
  the real arm parts get LocalTransparencyModifier 1 and the posed copies show instead.
- IKControl (Position) on this rig did not converge (right hand ended 0.73 studs off, crossing the body), so it was
  dropped in favour of the analytic 2-bone solve.
- Limits: the posed arms are local only (other players won't see them yet); the SWAT body texture imports white.

## Pass 9 — hold position, reload tilt, first-person arms (2026-12-17)
- Hip viewmodel offset `CFrame.new(0.5,-0.55,-1.45)` -> `CFrame.new(0.78,-0.6,-1.4)` (gun sits further right).
- Reload roll flipped: `math.rad(-(magUp and -30 or 38)*amt+20*rackTilt)` — the gun now cants left (counter-clockwise) while reloading.
- FP arm IK shoulders (camera space): R (0.85,-0.98,0.0), L (0.05,-0.98,-0.7). Upper-arm mesh hidden in first person (LocalTransparencyModifier 1) so only forearms and hands show; it stays visible in shoulder view.
- Left hand on the mag sits 0.12 below it (was 0.22).
- Verified in a muted playtest: hip hold, and the left-cant reload at ~0.45 s.
- SWAT texture: body SurfaceAppearance (color 74648091425206 etc.) copied onto all 14 R15 body parts. The image is Approved and Active, fetch status is Success, and EditableImage pixels are dark (~45), but it renders WHITE even as a plain Decal, and on the original static import too. The head (auto-setup atlas 83029682318121) renders fine. Likely fix: re-upload the body texture or re-bake it in Blender (needs the user's consent for the upload).

### Pass 9b — mag swap from the belt pouch
Reload timeline (fraction of ReloadTime):
- 0–0.12: left hand moves to the mag. 0.15–0.30: mag pulled out with the hand on it.
- 0.30: old mag thrown. Clone velocity `camera:VectorToWorldSpace(-7,-3,-4)`, spin `(4,0,9)`, Debris 5 s.
- 0.30–0.38: hand reaches to the left-hip pouch at camera-space (-0.45,-1.35,-0.45), off-screen. 0.38–0.42: grabs.
- 0.42–0.53: new mag is visible and rides in the hand. `travel = pouchF:Lerp(seatF, ease)`, where pouchF translates the seated frame so mag[1] sits at the pouch, plus a -25°/20° tilt. 0.53–0.57: seats.
- Verified with a sampled position log (8 s reload, client-only): hand at the pouch (-0.50,-1.41,-0.43) at about 0.55; mag reappears there at about 0.62 and is seated by about 0.72; the thrown mag lands about 5 studs to the side.

### Pass 9c — SWAT texture fixed
- Root cause: the body SurfaceAppearance's extra maps (normal 89052754638958 / roughness 135340405254039 / metalness 97152804099093) made the whole SurfaceAppearance render blank white. The color map alone renders fine.
- Re-uploaded the color map (with the user's consent) via `AssetService:CreateAssetAsync(EditableImage, Enum.AssetType.Image)`: copied pixels from 74648091425206 -> new Image **106216212222425** "SWAT_Body_Color" (Approved).
- All 29 body SurfaceAppearances (StarterCharacter, Review.SWAT_R15, ServerStorage.SWAT_New) now use ColorMap 106216212222425 with NormalMap/RoughnessMap/MetalnessMap cleared.
- Verified: edit-view render is dark tactical gear; muted playtest first-person arms are dark gloves and sleeves.
- Possible follow-up: re-upload the normal/roughness/metal maps the same way to get surface detail back.

## Map search — compact underground lab (2026-12-18)
Goal: a smaller underground-research-lab style map. Use an original layout; don't copy any existing game's map.
- Rejected (backdoor-style free models, deleted): 84759812059003, 111635165339856 (30 parts plus disguised scripts like "CoreSkyboxSystem" and "LightConfig" in a BodyGyro), 121630287271766 (3 parts plus an obfuscated "PoseTexture" script).
- Rejected: 3454815563 "Dark Sci Facility" is an obby tower, not a combat map (scripts were harmless colour pulses).
- Kept in `ServerStorage.MapKits` (scripts checked, harmless):
  - 9492009547 "Sci-fi hallway set" by GinCaesar: 564 parts, 332 meshes, 22 lights. Good-quality corridor modules plus a cross junction; bright blue space-station look. Usable as corridor pieces if the materials are darkened.
  - 13379017130 "Sci-Fi Tunnel Kit" by DevynSSJ: 597 parts, 60x19x110, a small closed L-shaped block.
- Conclusion: no ready-made free map fits. Options: build an original compact lab facility in Studio (possibly reusing the hallway modules), or import a Sketchfab facility model.

## Map_Rust crop — paused (2026-12-18)
Status: analysis only, **nothing in Map_Rust has been changed or deleted yet**. Original is also in the user's inventory as asset 112653646109397.

Findings (current, unscaled coordinates):
- **Scale is ~4.5–5x too small**: barrel 0.73 studs tall (real ≈3.5), truck 4.25 long (real ≈20), lawn chair 0.67.
- Fenced compound core: X -160..-70, Z -15..120; densest at X -135..-95, Z 2..33 (com_pipe x470, oilrig_storage_tank, cargo containers, chain-link fence, me_metal_rust_02/03 roofs).
- Scattered debris (lower-left in user's view): X -130..-25, Z 135..170.
- Ground level ≈ Y 45 (small-part bottoms: 10% 44.6, median 45.1).
- Ground/background are a few giant merged meshes (dirt_sand_01 2048x145x1919, rock_cliffwall_* up to 1761x473x1871, bg_facades_vegitation01, rock_brown4, dirt_cracked_01_dec...). They cannot be clipped, and their collision hulls are coarse (raycasts return ~61–72 where the real ground is ~45), so don't use raycasts for heightmaps.
- screen_capture saves a JPG under the session tool-results folder, so the backdrop pictures can be made from captures.

Planned next steps:
1. Capture 8 outward panoramas from the compound before cutting (for the backdrop).
2. Keep only parts whose centre is in about X -180..-20, Z -40..175 and that are smaller than about 120 studs; delete the giant ground and background meshes.
3. Scale the kept props by about 4.5x around (-115,45,17).
4. Replace the ground with sand Terrain at Y≈45 under the scaled play area.
5. Add a void gap ring (about 150–300 studs), invisible boundary walls, and a ring of backdrop panels with the uploaded panoramas (asset uploads need the user's OK).
6. Run a muted playtest, then save notes and remind the user to press Ctrl+S.

## Map_Rust materials pass (2026-12-18, studio_id 9d32ca4f-b449-4e9d-b78c-87b314968655)
- The FBX import had **no textures** (0/4093 MeshParts with a TextureID, 0 SurfaceAppearances), so every look is set by name rules.
- 28 overlay meshes (`*_dec`, `*decal*`, `*stain*`, grime, oil_leak) are hidden: Transparency 1, CanCollide/CanQuery/CastShadow off. They caused the patchy brown and green z-fighting on the sand.
- Sand/dirt/ground: Sand (196,170,126). Rock/cliff/stone/pebble: Rock (138,112,84). Plants: Grass (86,98,52), bark (96,78,58), reeds (110,112,62).
- Water (water/ocean/river): SmoothPlastic (44,88,104), Transparency 0.25, Reflectance 0.08. Glass rendered white glare.
- **All metal is stainless/silver** (user request), 1484 parts: SmoothPlastic (184,187,191), Reflectance 0. Roofs/corrugated/me_metal_rust*: DiamondPlate (160,163,168). Roblox `Metal` material was rejected because it tints strongly blue from the sky.
- Leftovers: lightsticks Neon orange, bomb cases dark green, lawn chairs off-white, tires Rubber black, misc Concrete tan.
- Crop, scale, gap and backdrop are still to do (see the "Map_Rust crop" plan above).
- Revision (same day): metal is now Roblox `Metal` material with no reflectance, colour randomised per part in v=128..152 as RGB(v, v+3, v+7). That's 1480 parts. Treadplate removed (it looked garish on walls and tanks).
- **Lighting.EnvironmentSpecularScale 1 → 0.3** so curved steel stops mirroring the blue sky. Set it back to 1 to undo.
- Concrete: 28 parts (concrete/barrier/plaster/stonewall/slab/floor names) use the built-in `Concrete` material, RGB(158,154,146).
- The user asked to "clone the actual CoD looks". Declined: we don't copy CoD's textures or art style. An original desert-industrial look was offered instead.

## Map_Rust free textures pass (2026-12-18)
- Removed the 6 flag meshes (prop_flag_neutral*, mtl_flag_neutral). Capture-the-flag won't be used. The green bomb-objective cases are kept as crates.
- Free Creator Store decals, resolved to image IDs with `InsertService:LoadAsset(decalId)` → `Decal.Texture`. Nothing was uploaded.
  - Brushed aluminium decal 6350384727 (by Daemqn) → image 6350384720
  - Realistic seamless grass decal 8386665943 (by milkbath1) → image 8386665917
  - Seamless HD metal decal 955551835 (by chrisf051998) → image 955551808
  - Tried and rejected: brushed steel 117195280059295 (image 117413157943974), which tinted too dark navy.
- MaterialVariants in MaterialService:
  - `RP_BrushedSteel`: Metal, ColorMap 6350384720, StudsPerTile 2. On 1402 parts, colour randomised as RGB(g+4, g+3, g) with g in 138..160.
  - `RP_RealGrass`: Grass, ColorMap 8386665917, StudsPerTile 3. On 1442 plant parts, tint (150,160,120).
  - `RP_PaintedMetal`: Metal, ColorMap 955551808, StudsPerTile 4.
    - 46 barrels in random oil-drum colours: blue (36,70,120), red (140,38,30), yellow (196,150,40), olive (70,82,52), black (40,40,42).
    - 21 propane tanks in off-white (214,212,204).
    - 32 bomb cases in olive (64,80,54).
- 94 bark/trunk parts: Wood (92,74,56).
- Playtest fix: the imported Map_Rust parts were all **unanchored** (4087), so the map exploded on Play. Anchored all of them in Edit. For playtests, teleport the player server-side to (-90,52,20) facing the compound; there's no SpawnLocation on the map yet.

## Map_Rust cropped + scaled (2026-12-18)
- Scale ×4.6 (`Model:ScaleTo`) with WorldPivot (-100,45,67). Check: metal door 7.3 studs tall, barrel 3.4. The scaled bbox is 792x139x1138 centred (-117,93,8).
- Nothing was deleted. Moved to ServerStorage:
  - `MapRust_Background`: 21 meshes with max dimension >300 studs (ground/cliffs/ocean/facades). They can't be scaled past the 2048 mesh cap.
  - `MapRust_OutsidePlayArea`: 1084 parts with centres outside X -180..-20, Z -40..175 (unscaled).
- 2982 parts were kept and scaled.
- Ground: Terrain Sand FillBlock 832x1177, top Y=44, plus 24 FillBall dunes near the edges.
- Workspace.MapBounds has 4 invisible 200-tall boundary walls at bbox+20.
- Test spawn on open sand at (-20,50,-60) facing the compound, saved in the workspace attribute RustSpawn. There's no SpawnLocation yet.
- Removed the workspace attributes MuteTest/TestSpawn so the user's own playtests have sound. Only mute when Claude runs a test on its own.
- Still to do: gap ring + picture backdrop (the horizon is empty sky now), a real SpawnLocation, and team spawns.

## Pass 10: viewmodel hands, mouse, walk bob (2026-12-18)
- MOUSE_PATCH: while a gun is equipped, `UIS.MouseBehavior=LockCenter` and `UIS.MouseIconEnabled=false`. The cursor icon is back once unequipped. Verified: the icon reads false in play.
- The viewmodel values can now be set live through workspace attributes, read each frame with these defaults:
  - VM_GripPos (0,-0.2,0.14), VM_GripRot (-70,0,0)
  - VM_ForeFrac 0.78 and VM_ForeMin -1.45: support hand Z = clamp(muzzleZ*frac, min, -0.4). The old clamp of -0.6 kept the hand behind the AS Val mag.
  - VM_ForePos (0.03,0.06,0), VM_ForeRot (-45,0,-150). The fingers point up the gun's left side, so the static open-hand glove reads as a grip.
  - VM_ShR (1.1,-1.3,0.2): the right forearm enters from the bottom-right corner instead of a blob mid-screen.
  - VM_ShL (0.4,-1.0,-2.3): the left shoulder sits forward so the IK reaches the handguard. The measured hand→target error is 0.06.
- Verified by screenshot: AS Val hand on the handguard ahead of the mag. The ACR was checked before the +0.05 x nudge; recheck it.
- BOB_PATCH: the walk bob scales with horizontal speed and eases in and out (bobAmt lerps at dt*6, freq 4+spd*0.32).
  - Amplitude is 0.014/0.012 with a small roll and pitch, reduced 85% while aiming.
  - It's shared through `vmMotionCF` (bob plus 0.6×sway) and applied to the arm shoulders, so the arms move with the gun.
  - Not verified in motion yet. A still screenshot can't show it; the user should walk and run to judge.

## Pass 11: video feedback fixes (2026-12-18)
From the user's 10 s video, frames reviewed with ffmpeg contact sheets:
- HAND_AIM: the support hand is now `H*CFrame.lookAt(pos, pos+VM_ForeDir, VM_ForeUp)` in handle space. Defaults: dir (1,0.45,-0.35), up (0,1,0), pos (0.1,0.07,fore).
  - The fingers wrap under the handguard to the far side, so the rigid open-glove mesh reads as a grip.
  - Verified on AS Val in hip fire and ADS: the red dot is clear and the hand is below the sight line. ACR not rechecked.
- EJECT_PATCH: casings start offset to the camera's right (+0.08, +0.12 while aiming) and fly right/down. They used to fly through the ACR sight picture. Not verified in a firing test.
- Look: MouseDeltaSensitivity 0.45 → 0.3 (workspace attr VM_Sens overrides). Sway gain 0.002 → 0.0012, clamp 0.06 → 0.035, lerp 8 → 5.
- Walk bob halved: 0.007/0.006 translation, 0.3°/0.4° rotation.
- Shoulder view: the gun's shoulder height is low-passed (`tpY`, dt*6) so the run animation's bounce no longer shakes it.
- 265 floating props (Size.Magnitude <40) dropped onto the Terrain when nothing else of the map was under them. Bigger bushes (≥40) were left alone.

## Pass 12: auto-grip gloves + grip markers (2026-12-18)
Script: `StarterPlayer.StarterPlayerScripts.GunTestClient` (Studio only; not in this repo).

### Why
The SWAT hand mesh is a flat open hand and can never wrap a grip, and the left arm was too short, so the forearm floated in front of the camera. Hands are now built and posed by code.

### Hand rig (AUTO_GRIP)
- Faceted block gloves (no round shapes): palm, knuckles, cuff, thumb pad, and 4 fingers of 3 segments plus a 2-segment thumb. Colour `rgb(34,35,39)`. Scale `GS = VM_GloveScale` (default 1.25).
- Palm frame: -Z = finger direction, +Y = back of hand. The index finger and thumb are on -X for the right hand and +X for the left.
- Finger solver: each joint's bend (max 100°; thumb 45°) is found by bisection (14 steps) until the segment tip lies on a cylinder of radius r across the palm.
  - Cylinder centre in palm space: (y = -(0.05·GS + r), z = -0.05·GS).
  - Results are cached per radius (`floor(r*200+.5)`).
- Arms are lengthened for first person: `VM_ArmLen` 1.55 along the arm, `VM_ArmThick` 0.72.
- The forearm is a hexagonal sleeve made of 3 slabs (w/√3 × w × L) rotated 0°/60°/120°. Two squares at 45° made a star shape.

### Grip markers (the "mark it and it grips" system)
Put an Attachment under the gun's **Handle**:
- `Grip_R`: firing hand
- `Grip_L`: support hand

| Marker part | Meaning |
|---|---|
| Position | centre of the thing gripped |
| X axis (yellow arrow) | the side the palm sits on |
| Y axis (orange arrow) | along the grip, toward the thumb |
| attribute `Radius` | grip radius (how far the fingers curl) |
| attribute `Standoff` (optional) | palm distance from the centre, if different from Radius (flat handguards) |

`palmFrom(marker, side)`:
- F (finger wrap direction) = Y×X for the right hand, X×Y for the left.
- palm = centre + X·(standoff + 0.05·GS) − F·0.05·GS.
- Palm rotation = fromMatrix(X×(−F), X).

With no markers, the auto-scan builds the same markers:
- Pistol grip: from a part named "ruchka" or "grip".
- Vertical foregrip: from a part named "fore…grip".
- Otherwise a cup hold under the handguard 0.45 studs ahead of the mag (palm down, thumb forward).

### Automatic gun placement (HAND_ANCHOR)
- Hip position = `VM_Hand` (camera space, default (0.46,-0.51,-0.87)) − Grip_R centre, so every gun's pistol grip lands in the same spot.
- A Tool attribute `VM_Hip` overrides this; the ACR uses (0.47,-0.53,-1.3).

### RAY_TOP
One-mesh guns have a bounding box far above the rail (ACR box top 0.66, real rail 0.44). The rack pose now ray-casts the real top at handle z −0.35. Viewmodel parts are made CanQuery for the cast, then restored.

### Markers placed (handle space)
| Gun | Marker | Centre | X | Y | Radius / Standoff |
|---|---|---|---|---|---|
| ACR | Grip_R | (0.02,-0.09,0.375) | (1,0,0) | (0,cos18°,-sin18°) | 0.055 |
| ACR | Grip_L | (0.02,0.30,-0.36), cup behind the angled foregrip | (-0.35,-0.94,0) | (0,0,-1) | 0.09 / 0.12 |
| AS Val | Grip_R | (-0.02,-0.01,0.13) | (1,0,0) | (0,cos18°,-sin18°) | 0.06 |
| AS Val | Grip_L | (-0.02,0.2465,-0.78) | (0,-1,0) | (0,0,-1) | 0.107 / 0.1495 |

The ACR grip was found by ray-casting its mesh from the side; the grip spans z 0.3–0.45 and y 0 to −0.19.

### Shooting references used
- Firing hand high on the grip, elbow tucked.
- Support hand in a traditional cup under the handguard, or on the angled foregrip with the palm heel against the ramp.
- ADS: stock in the shoulder pocket, cheek weld, eye behind the optic.
- Sources: primaryarms C-clamp guide, gundigest AR-15 support hand, shootingillustrated support-hand position, letsgoshooting standing position, devforum "first-person element of an FPS".

### Verified (Studio playtest screenshots + coloured debug clones)
- **ACR hip:** right hand wraps the pistol grip; left hand in a cup under the handguard, fingers over the right side.
- **ACR ADS:** holo centred.
- **ACR reload:** mag out (hand cups the old mag), new mag from the hip pouch, seat, rack (palm on the receiver ahead of the optic after RAY_TOP).
- **ACR shoulder view (B):** holds the rifle.
- **AS Val hip:** unchanged from pass 11.

### Not verified
- Looking far up or down. The arms are camera-relative, so the pose is the same.
- Inspect with the ACR.
- Other players seeing the arms.

## Pass 13: realistic tracers + impacts (2026-12-18)
Hands sign-off for pass 12, all checked by screenshot:
- ACR inspect: gun cants, mag drops partly out, left hand cups its base.
- Looking 60° up and 60° down: hold unchanged.

### Research (sources)
- Tracers are usually 1 round in 5 ("four-to-one"); ball rounds are not seen in flight. Source: [Wikipedia: Tracer ammunition](https://en.wikipedia.org/wiki/Tracer_ammunition).
- Most modern tracers have a delay element and light a short way past the muzzle. Same source.
- NATO tracers burn red/orange; Russian tracers are usually green. US M856 is orange-tip and traces red. Sources: [FAS M856](https://man.fas.org/dod-101/sys/land/m856.htm), Wikipedia.
- Muzzle velocities (1 stud = 0.28 m): 5.56×45 ≈ 900 m/s ≈ 3200 studs/s; 9×39 subsonic ≈ 295 m/s ≈ 1050 studs/s.

### TRACER_PATCH (`GunTestClient`, `bullet(origin, hit, tool)`)
- **Hit point:** a ray-cast fixes the real hit point, normal and material up front. Every round lands after dist/speed, and only every `TracerEvery`th round is drawn.
- **Tracer:** two Attachments in Terrain (head and tail) joined by a Beam.
  - FaceCamera, Segments 1, LightInfluence 0, core LightEmission 0.35, Brightness 4.
  - Colour: head = TracerColor lerped 55% toward (255,240,200); from 12% along, TracerColor.
  - Transparency: 0 at the head, 0.35 at 25%, 1 at the tail.
- **Halo:** a cloned Beam, additive (LightEmission 1), transparency 0.7→1, widths ×4 / ×3, Brightness 2.
- **PointLight on the head:** Range 7, Brightness 1.6, no shadows.
- **Width:** head = max(0.04, cameraDist·0.0035) with 0.85–1.15 flicker; tail = max(0.01, dist·0.001). This keeps it a few pixels wide at any range.
- **Streak** = min(speed·0.03, 40) studs (eye persistence); `TracerStreak` attribute overrides it.
- **Hidden until** `TracerIgnite` studs (default 6), so it never covers the sight.
- From the shooter's own eye the tracer flies straight away and reads as a receding dot; side-on it is a thin glowing streak.
- **Lesson:** a fully additive beam vanishes on white sand and sky, so the core must blend partly solid.

### Per-Tool attributes
| Tool | MuzzleVelocity | TracerEvery | TracerColor |
|---|---|---|---|
| ACR (5.56) | 3200 | 5 | (255,80,45) red-orange |
| AS Val (9×39) | 1050 | 5 | (120,255,120) green |

Other players' shots (Shot.OnClientEvent) pass their tool too, so they get the same tracers.

### Impacts (`impactFX`)
- **Surface colour:** `Terrain:GetMaterialColor(material)` for terrain, otherwise the part colour.
- **Dust:** smoke_main.dds tinted 40% toward grey; 7 particles (3 on metal), lifetime 0.35–0.7 s, speed 2–5, drag 6, thrown along the surface normal.
- **Metal** (Metal, DiamondPlate, CorrodedMetal, Foil): 6–10 sparks, sparkles_main.dds, lifetime 0.08–0.22 s, speed 10–22, gravity −40.
- **Mark:** angled flat square 0.09, surface colour darkened 55% (75% on metal), lasts 10 s. Only on anchored surfaces.

### Verified (playtest)
- Beams spawn, ignite after 6 studs and move at the set speed (logged positions).
- Side-on look of the red and green tracers (frozen copy using the same settings).
- First-person receding tracer dot.
- 12 dust bursts with sand colour; sand-tinted marks.

### Not verified
- Metal sparks: not shot at metal.
- Night or dark-map look.
- Another player's tracers (needs 2 clients).

## Pass 14: old SWAT arms on the new rig (2026-12-18)
The user rejected the block gloves and hex sleeves ("Thats horrible use the old arms new rig").
- OLD_ARMS (GunTestClient, ARMS_PATCH): the character's own LowerArm and Hand MeshParts (SurfaceAppearance kept) are visible again in first and third person.
  - They are placed by the new rig: grip markers (Grip_R/Grip_L), palmFrom, HAND_ANCHOR and the 2-bone IK.
- The block gloves and hex sleeves are still built, but hidden (LocalTransparencyModifier 1).
  - Workspace attribute `VM_ArmStyle` = "old" (default) or "glove" switches between them live.
- Mesh roll: `seg(P.low, lA, lB, elbow, wrist, pinky)` and `seg(P.hand, hA, hB, wrist, palm, pinky)`.
  - `pinky = (R and 1 or -1) * palmCF.XVector`. When an R15 arm hangs, the mesh's +Z is the pinky side.
- The flat hand can't curl, so the support hand is turned forward along the handguard: `tg * CFrame.Angles(0, -rad(VM_OldFingerFwd = 55), 0)`, applied before the IK.
  - Without it, the left fingers stuck straight out to the right under the handguard while aiming down sights.
- Verified in a muted playtest with the ACR (screenshots):
  - Hip: the left hand lies under the handguard, fingers forward.
  - ADS: the holo is centred and no fingers poke out.
  - Reload: the left hand pulls the mag.
- Known: the right hand sits low on the pistol grip, mostly off-screen at hip. Its fingers are flat and don't wrap the grip.
- Not checked: AS Val, third person, inspect.

## Pass 15: finger-bone hand rig, side rack, muzzle light (2026-12-18)
User: "Fix the animation and the hands are still not right" (after the mag-dump video). Earlier ask: "map the whole arm with pivot points then use bones … put the arms over it".

### HandRig (ReplicatedStorage.HandRig; mirror in `games/extraction-pvp/src/shared/HandRig.luau`)
EditableMesh rig built at runtime from the character's own hand mesh. No Blender, no asset upload.
1. `CreateEditableMeshAsync(Content.fromUri(MeshId))`; weld UV-seam duplicate vertices (key `%.4f`), build an edge graph.
2. Dijkstra from the wrist cuff (`(P-W)·(G0-W).Unit < 0.03`). Fingertips = local maxima of the distance within 0.05 (top 5, ≥0.045 apart). Bone line = path back from each tip; shortest = thumb.
3. Joints along each line. Thumb: 0.30/0.58/0.80 × tipD, max 25/40/45°. Fingers: m, m+0.45(tD−m), m+0.75(tD−m) with m = min(0.56·Dmax, tD−0.1), max 90/100/70°.
4. Skin: nearest line within 0.06 with t > J1−0.04, then **region-grow 8 rings over the mesh graph** (e < 0.12). Without the growth, 129 far-side finger vertices stayed in the rest pose and became spikes.
5. Pivots = centroid of owned vertices at each joint. Palm frame `Hf = fromMatrix(S, N×E, −N)`; same convention as palmFrom (+Y back of hand, −Z fingers, thumb on −X for the right hand).
6. `pose(r, off)`: bisection per joint until the segment end touches the grip cylinder; smoothstep blend ±0.015 around each joint; results cached per (r, off).
- SWAT right hand (mesh 102115432328726): 757 welded nodes, build 0.27 s, 525 skinned, curl 0.070. Pose cost ~1 ms when not cached.
- Debug renders (scale 10, grip cylinder r 0.6): `docs/notes/img/handrig_fist.jpg`, `docs/notes/img/handrig_palm.jpg`. All four fingers wrap the cylinder, no spikes.

### GunTestClient integration (RIG_HANDS)
- buildArms: `HandRig.new(h, "R"/"L")` → `rig:makePart(h, VM_HandScale)` replaces the flat hand clone. On failure it warns and keeps the flat clone.
- Render: `handCF = palmTarget * rig:palmLocal():Inverse()`; IK wrist target = `handCF * rig:wristLocal()`; `P.hand.CFrame = handCF + (wrist − wristT)`; `rig:pose(r, off)` from the grip marker radius/standoff (`oR`/`oL`; mag 0.05 during reload, 0.03 on the charging handle).
- VM_OldFingerFwd is skipped for rigged hands.
- **Blocker:** in a playtest `CreateEditableMeshAsync` fails: "EditableMesh is not accessible. Go to the Security Tab in Experience Settings". The user must turn on **Experience Settings → Security → Allow Mesh / Image APIs** (Creator Dashboard: Configure → Settings → Enable Mesh / Image APIs). It worked in Edit (plugin context). Until it is on, the flat hand is used.

### SIDE_RACK
- The left hand pulls the ACR's left-side forward charging handle instead of reaching over the top.
- Palm frame: `H * fromMatrix((G.left−0.07, G.rackY−0.05, G.rackZ + 0.2·pull), X=(0,0,1), Y=(−1,0,0))`; back of hand out to the left, fingers up.
- scanGrips: `G.rackZ = tool VM_RackZ or −0.55`, `G.rackY = G.top − 0.1`, `G.left` = ray-cast from −X onto the receiver (fallback −0.08).
- Verified (ReloadTime set to 10 s on the client): the left hand sits on the left of the receiver, forearm low-left, no slab across the camera. `docs/notes/img/acr_side_rack.jpg`.

### FLASH_LIGHT
- Muzzle PointLight Range 10 / Brightness 5 / orange → Range 4 / Brightness 1.1 / (255,228,180), no shadows, on an attachment 0.45 ahead of the flash.
- Verified while firing: the gun and arms keep their colour.

### Not verified yet
- Rigged hands in a playtest (blocked by the security setting). Left-hand rig chirality is only checked in code.
- AS Val, third person.

## Pass 16: hand placement on the ACR (2026-12-18)
User: "the back hand should be holding the grip, front holding the bottom of the barrel". They also said Gemini is linked through MCP to help, but no Gemini tool shows up in this cloud session. The PC has a `.gemini` (Antigravity) folder but no `gemini` command on PATH.

### Measured ACR profile (handle space, ray-cast on a temporary Workspace copy)
- Pistol grip: y −0.03 … −0.21, z 0.30–0.49 at the top tapering to 0.34–0.37 at the bottom, x −0.02 … 0.06. Centre about (0.02, −0.12, 0.40), nearly vertical.
- Mag: y down to −0.36, z −0.07 … −0.30.
- Angled foregrip part: z −0.4 … −0.8, underside y 0.04 → 0.16.
- Handguard: z −0.4 … −1.2, underside y 0.17–0.18 at z −0.9 … −1.0, top 0.44, x −0.045 … 0.085.
- Suppressor: z −1.25 … −1.9, y 0.21 … 0.35.

### Markers (StarterPack.ACR.Handle)
| Marker | Before | Now |
|---|---|---|
| Grip_R | pos (0.02, −0.09, 0.375), rake 18°, r 0.055, no standoff | pos (0.02, −0.11, 0.40), rake 8°, Radius 0.06, Standoff 0.045 (palm flat on the grip side) |
| Grip_L | pos (0.02, 0.30, −0.36), r 0.09, off 0.12 (at the receiver) | pos (0.02, 0.30, −0.97), X (−0.25, −0.97, 0).Unit, Y (0, 0, −1), Radius 0.1, Standoff 0.14 (cups the handguard underside, ahead of the angled foregrip) |
| VM_Hip | (0.47, −0.53, −1.3) | (0.44, −0.45, −1.42) |

- Why VM_Hip changed: the grip sat at camera y −0.64 at depth 0.9 (the screen edge is ±0.63), so the right hand was below the screen.
- Screenshot: `docs/notes/img/acr_hip_pass16.jpg`. The front hand is under the forward handguard. The right hand is now on screen, but the flat fallback mesh still reads as under the grip, not wrapped round it.
- Still blocked: the curled HandRig hands need **Allow Mesh / Image APIs** (Experience Settings → Security). The console still says "EditableMesh is not accessible".

## Pass 17: rigged hands live in game (2026-12-18)
- Claude turned on **Experience Settings → Security → Allow Mesh / Image APIs** through the user's PC (File → Experience Settings → Security, toggle, Save). The user said "You have control of my pc". "Allow Loading Third Party Assets" was left off.
- Playtest: `LeftHand(RIG) RightHand(RIG)`. Both viewmodel hands are now HandRig EditableMesh parts with curled fingers.
- Left arm reach: the forward Grip_L (handle z −0.97) sits 2.39 studs from the camera, but the arm only reached 1.91. Fix: `workspace.VM_ShL = (−0.45, −1.35, −0.45)` (default was (−0.55, −1.1, 0.1)). Lower, so the elbow end of the forearm stays off-screen. Measured: hand at z −2.35 against the −2.39 target; palm placement error 0.000.
- Grip_L X changed from (−0.25, −0.97, 0) to (0.3, −0.95, 0).Unit. The palm sits slightly right of the underside, fingers wrap up the right side, and the wrist points down-left, toward the shoulder. With the old left tilt the wrist pointed up-left and the hand floated left of the gun.
- Chirality checked: for the left hand, fingers point across under the handguard (+X camera) and the thumb points forward along the barrel.
- Screenshots: `docs/notes/img/acr_hip_rigged.jpg` (hip: right hand wraps the grip, left hand under the handguard) and `docs/notes/img/acr_ads_rigged.jpg` (ADS: holo centred).
- Known: the left thumb reads as a small hook on the left side of the gun (rest abduction; thumb max bend 25/40/45°).

## Pass 18: side angled foregrip + rubber-banded laser (2026-12-18)
User asked: "add a titled grip on the left side and a laser on the top of the gun with the visual that its rubber banded on".

### Parts (StarterPack.ACR.Addons, all faceted, no round parts)
- Each part has a WeldConstraint Handle→part, plus Anchored=false, CanCollide/CanQuery/CanTouch=false, Massless, CastShadow=false. 42 parts in total.
- Octagonal prism helper `oct(name, cf, w, L)`:
  - Two crossed boxes (w×k and k×w, with k = 0.4142·w).
  - Plus 4 corner WedgeParts of a×a, with a = (w−k)/2.
  - This is the standard way to make a round-looking bar without a cylinder.
- **SideAFG (tilted grip, left side):**
  - Clamp 0.05×0.07×0.12 at handle (−0.075, 0.27, −0.85), plus a 0.02-thick lip.
  - Body: octagon w 0.072, length 0.24, along axis (−0.63, −0.76, −0.17).Unit (about 40° out to the left, slight forward rake).
  - End cap: octagon w 0.084.
  - 3 finger ridges.
  - Colour (38,39,43) SmoothPlastic.
  - First placed at z −1.0, then moved back 0.15 so the clamp sits **between the two rubber bands**.
- **Laser:**
  - Body: octagon w 0.058 × 0.24 at (0.118, 0.392, −0.85), canted −62° about Z, so it sits on the upper-right corner of the rail.
  - Colour (46,52,44).
  - Front cap, switch, a neon red `Laser_Aperture` and a dark `Laser_IRPort`.
  - Attachment `LaserEmitter` on the aperture, looking along Handle.LookVector (parallel to the bore).
- **Rubber bands (`RubberBand1/2`):**
  - At z −0.766 and −0.934, offset by ±0.005 so they aren't perfectly straight.
  - Each band is the 2D convex hull of the handguard section (x −0.047…0.087, y 0.168…0.442) plus the 8 laser octagon corners.
  - One slab per hull edge: thickness 0.008, width 0.022, pushed out by half the thickness.
  - Colour (196,150,96), Material Rubber.

### Why the laser is canted, not dead-centre on top
- The first version had the laser on top at a 45° cant (centre y 0.455). When aiming, the band and the laser body showed in the lower half of the holo window (eye ≈ y 0.50).
- Lowering it (top of band = y 0.450, only 0.008 above the rail) leaves just a thin tan line at the very bottom edge of the window.
- Any band around the handguard has to cross the rail top, so that line can't be avoided.
- Screenshot: `docs/notes/img/acr_laser_ads.jpg`.

### Front hand
- `Grip_L` was moved onto the side grip (the old under-handguard CF is saved in the attribute `Old_CF_UnderHandguard`):
  - Position = grip root + axis·0.14.
  - Y = −axis (thumb toward the gun).
  - X = the rear direction made perpendicular to the axis (the palm sits behind the grip).
  - Radius 0.038, Standoff 0.034.
- Left-hand chirality checked: n×f = thumb = −axis.
- Reach: the hand moved with the grip one-for-one, so it is not reach-limited.
- Screenshots:
  - `docs/notes/img/acr_sideafg_wrap.jpg`: palm behind the grip, fingers round the far side.
  - `docs/notes/img/acr_sideafg_side.jpg`.
- Known: the thumb still sticks out a little (same thumb-hook issue as Pass 17).

### LASER_PATCH (GunTestClient, end of file)
- BindToRenderStep "GunLaser" runs at Camera+3.
- It finds `LaserEmitter` in camera.Viewmodel and raycasts 400 studs, excluding the camera and the character.
- Beam from the emitter to a Terrain attachment:
  - Width 0.008 → 0.02, LightEmission 1.
  - Transparency 0.35 → 0.8.
- Dot: a BillboardGui diamond.
  - Rotated square plus a lighter core; no round shapes.
  - Size UDim2.new(0.05, 7, 0.05, 7), so it never shrinks below ~7 px.
  - Red PointLight, Range 1.2.
- **T** toggles the laser.
- Client-only: other players don't see it yet.
- Screenshot: `docs/notes/img/acr_laser_hip.jpg`.

### Debug view trick (no Edit render needed)
- Clone `camera.Viewmodel`, plus each `camera.Arms` BasePart (set Archivable=true for the clone; the Arms model itself is not archivable), into `workspace.FrozenVM`, all anchored.
- Move the live models to ReplicatedStorage.
- Force the camera each frame with BindToRenderStep at RenderPriority.Last+50.
- This gives orbit shots of the real IK pose.

## Pass 18b: same add-ons on the AS Val (main gun for these) (2026-12-18)
User: "Also use asval for this mainly".

### Measured AS Val handguard (handle space, raycast on a workspace clone)
- Handguard (`tsivka`): z −0.384 … −0.681.
  - Top y 0.383; the narrow top cover is x −0.053 … 0.016.
  - Mid width x −0.086 … 0.049.
  - Underside y 0.181 (z −0.5) → 0.215 (z −0.65).
- The mag reaches forward to z −0.487, so bands must stay at z ≤ −0.51 or they would cut through it.
- Red dot centre: (−0.02, 0.488, −0.12). That is 0.1 above the handguard top, more room than on the ACR.

### StarterPack["AS Val"].Addons (51 parts, same builders as the ACR)
- **SideAFG:**
  - Clamp at (−0.108, 0.27, −0.59).
  - Same octagon grip: axis (−0.63, −0.76, −0.17), w 0.072, length 0.24.
  - Sits between the bands.
- **Laser:**
  - Centre (0.046, 0.392, −0.59), cant −45°.
  - Same parts and LaserEmitter as the ACR.
- **Rubber bands:**
  - At z −0.522 and −0.658.
  - Hull of 8 handguard points plus the laser octagon.
  - Band top y 0.429.
- **Grip_L:**
  - Moved onto the grip: grip root + axis·0.14, Y = −axis, X = rear perpendicular.
  - Radius 0.038, Standoff 0.034.
  - The old values are kept in the attributes Old_CF / Old_Radius / Old_Standoff.

### Verified (muted playtest)
- Hip (`docs/notes/img/asval_addons_hip.jpg`): the grip sticks out to the left with the hand on it, the bands are visible, and the beam runs downrange.
- ADS (`docs/notes/img/asval_addons_ads.jpg`): the red-dot window is completely clear, and the beam converges just under the reticle.
- Close-up (`docs/notes/img/asval_addons_wrap.jpg`): the grip is clamped between the bands; the palm is behind the grip and the fingers wrap the far side.
- Not verified: reload/inspect with the side grip; third person.

## Pass 19: hands actually wrap the grips (GRIP_FIX), 2026-12-18

**Request:** "Ok hands still need fixing".

**Root causes, found on a hand bench (rigged hand plus an orange octagon rod in front of the camera):**
1. The grip cylinder sat a palm-width away. Its centre was at `S + N*(off+0.0625) + E*0.0625`, so the fingers closed on empty air and the gun sat outside the fist.
2. The joint solver only tested the tip of the segment it was bending. A segment that started inside the rod stayed straight and went through it.
3. The thumb's bending axis (`dir x N`) was nearly zero because the thumb points almost along the palm normal, so the thumb hung open.

**Fix in `ReplicatedStorage.HandRig.pose()`** (mirrored in `games/extraction-pvp/src/shared/HandRig.luau`):
- `HandRig.GN = 0.006` and `HandRig.GE = 0.0`. The grip now rests on the palm pad: its centre is `off + GN` off the palm surface and `GE` along the fingers.
- Contact radius is `Rt = r/k + 0.016`.
- Each joint `j` samples 4 points on every remaining segment `j..3`. It turns up to its limit and stops at the largest angle where none of those points is inside the grip: a 3° scan, then 8 bisection steps. If the segment already touches the grip, it does not turn.
- Limits: fingers 90°/100°/70°. The thumb is 60° per joint and turns about the grip axis `±Hf.XVector`, with the sign picked so the tip moves toward the fingers.
- A pose takes about 1 ms and is cached per (r, off) pair.

**`GunTestClient.palmFrom`** (Studio only): rigged hands (`VM_ArmStyle == "old"`) now use `HandRig.GN/GE` as the palm gap. The block gloves keep the old `0.05*GS` gap.

**Bench angles after the fix (MCP/PIP/DIP, degrees):**

| Digit | Left hand | Right hand |
|---|---|---|
| Thumb | 27/0/0 | 19/0/0 |
| Index | 90/100/70 | 76/0/31 |
| Middle | 63/0/0 | 76/0/70 |
| Ring | 46/100/16 | 53/0/70 |
| Little | 44/0/55 | 40/100/70 |

**Playtest check (AS Val, frozen viewmodel, debug camera):**
- Right hand: fingers wrap the front of the pistol grip, and the index finger is at the trigger guard.
- Left hand: wraps the angled side grip, with the grip cap showing below the little finger.
- Aiming down sights: the red dot is centred and the sight is not blocked.

Screenshots:
- ![right](img/hands_gripfix_right.jpg)
- ![left](img/hands_gripfix_left.jpg)
- ![under](img/hands_gripfix_under.jpg)
- ![hip](img/hands_gripfix_hip.jpg)

**Still open:**
- The right forearm looks thick (`VM_ArmThick 0.72`).
- The left middle finger's middle and end joints stay straight on the bench.
- Not checked yet: reload and inspect with the side grip, the ACR with GRIP_FIX, and third person.

## Pass 20: wrist bone in line with the forearm (WRIST_FIX) and trigger finger, 2026-12-18

**Request:** the user's reference photo, `img/ref_rifle_hold.png`. In it the firing hand is on the pistol grip with the index finger straight along the frame and the thumb round the back. The support hand wraps a foregrip, with the forearm coming in from the side. The user asked: "make each part a different bone so the wrist doesnt point out like that".

**Diagnosis:** the hand was snapped to one fixed angle taken from its grip marker. The forearm came from two-bone IK off the shoulder. Nothing linked the two, so the wrist kinked:
- About 53° on the right hand.
- About 104° on the left hand, which made it stand upright with the thumb out.

**Bone chain** (`GunTestClient`, block `WRIST_FIX`, right after the pole is computed): shoulder → elbow → forearm (twist follows the hand) → wrist → hand → finger bones (HandRig). Each frame, for a rigged hand:
1. **Turn the hand around its grip.** A hand wrapped round a cylinder can turn about the cylinder's axis and stay wrapped. The turn is about `tg.XVector` (the grip axis), through the cylinder centre `tg.Position - tg.YVector*(off + HandRig.GN)`.
   - Support hand: the full ±180° in 15° steps, cost 0.02·θ². The thumb stays on the same end of the grip.
   - Firing hand: only ±25° in 5° steps, cost 0.5·θ². It stays palm-on-the-side of the pistol grip.
2. **Forearm direction (first person).** The upper arm is never seen, so the forearm follows the hand:
   - `f = e` (wrist straight) when the hand axis `e` (HandRig `E`, wrist → knuckles) is within `VM_ForearmCone` (30°) of a reference direction. Otherwise `f` is that reference turned 30° toward `e`.
   - The elbow is placed at `wrist - f*U2`.
   - Reference directions, elbow → wrist in camera space, taken from the photo:
     - `VM_ForeDirR = (-0.35, 0.45, -0.82)`: from low behind on the right.
     - `VM_ForeDirL = (0.6, 0.3, -0.75)`: in from the left, nearly level, elbow out.
3. **Third person** keeps the real two-bone IK and also searches the elbow swing about the shoulder → wrist line (±30°).
4. **Cost:** `flex² + 2.5·dev²` plus the turn/swing penalties. Flex is the wrist angle in the hand's E-N plane, `dev` the side bend in the E-A plane; side bend is weighted higher, as on a real wrist.
   - Search: a grid, then 5° and 2.5° refinement steps.
   - The result eases toward the best pose (rate 12/s, shortest way round the angle), and only moves when the best is better by more than 0.01, so it doesn't jitter.
5. `VM_WristFix = false` turns it off.

**Trigger finger** (`HandRig`):
- The index finger is found in `new()` as the finger whose knuckle sits nearest the thumb's base.
- `pose(r, off, idxOut)`: with `idxOut`, the index joints are capped at 12°/6°/4°, so it lies straight along the frame. The cache key gets an `i` suffix.
- `GunTestClient` passes `idxOut` for the right hand when not firing and not reloading.

**Other:** `VM_ArmThick` default changed from 0.72 to 0.56 (thinner forearms).

**Checked in a playtest** (AS Val, frozen viewmodel):
- Measured wrist misalignment before the change: right 53°, left 104°.
- Afterwards, the screenshots show the left forearm running straight into the hand from the bottom-left of the screen, and the right hand wrapping the pistol grip with its forearm in line.

Screenshots:
- ![hip](img/wrist_hip.jpg)
- ![ads](img/wrist_ads.jpg)
- ![front-right](img/wrist_front_right.jpg)
- ![left](img/wrist_left.jpg)

**Still open:**
- From the left side, the support hand sits high on the angled grip. The photo uses a vertical foregrip under the barrel, so moving `Grip_L` there would match it more closely.
- Not checked yet: reload, the ACR, and third person with WRIST_FIX.

## Pass 21: hands fully wrap the pistol grip and the canted grip; debug hand colour; stippled tan grip, 2026-12-18

**Requests:**
- "Make sure to scale it to properly and fully grip the actual back grip and the canted one."
- "change the hand color so you can see where it is no clipping and or out of place also change the grip texture to actual grippy texture so the small dots and then change the color to tan search canted grip for reference make sure its a real image"

### Why the fingers didn't reach round the grip
Measured from the glove mesh: knuckle to fingertip is only about 0.15 mesh units, about 1.5x the palm thickness. Real fingers reach round a pistol grip because they are about as long as the palm. The arc each fingertip reached round the grip outline (1 = front strap, 2 = far-face corner, more than 2 = on the far face) was:

| Hand scale | AS Val pistol grip (r 0.031) | ACR pistol grip (r 0.04) | Canted grip (left) |
|---|---|---|---|
| x0.95 | 1.2–1.9, 0–1 fingers on the far face | almost none | 2 of 4 |
| x1.25 | 1 finger | almost none | 2 of 4 |
| x1.4 + SEAT 0.3 + SQUISH 0.02 | 2 fingers | almost none | 2 of 4 |

Scaling the whole hand up makes it look like a giant hand. Making the **fingers** longer fixes the actual problem.

### HandRig changes (`ReplicatedStorage.HandRig`, mirrored to `games/extraction-pvp/src/shared/HandRig.luau`)
- **PALM_SURFACE:** the palm face is the 90th-percentile height of the bare palm vertices between the heel and the knuckles. The old `max()` caught the thumb base, which sat about 0.07 too high on the left SWAT hand.
- **GRIP_SHAPE (stadium):** the grip cross-section is a flat-sided oval.
  - `r` = half its thickness; `Depth` = half its front-to-back length.
  - Signed distance: `qe -= clamp(qe, -ea, ea)` with `ea = (depth - r)/k`.
- **GRIP_DIAG:** the grip axis lies along the knuckle line (index knuckle to pinky knuckle), not square to the hand. Yaw is clamped to ±40°. Measured: R 7°, L −22°. `Hf.XVector` is the grip axis, and `Eg = Ax × N`.
- **GRIP_CENTRE:** the palm frame is centred along the grip on the wrapping fingers (the firing hand's index is left out), so the fingers don't hang off the end of the grip.
- **PALM_SEAT:** the grip rests on the real palm vertices, using only the strip under the wrapping fingers so the thumb pad can't lift it.
  - `dn` = 97th percentile of `qn + sqrt(R2² - qe²)`, with `R2 = Rg + GN/k`.
  - Then `dn -= SQUISH/k`. `gripE` returns `(ce, dn)`.
- **WRAP solver:** each finger's three joints are searched together.
  - Search: a 10° grid, then refinement at 5°, 2.5° and 1.2°.
  - Cost: penetration 200·d²; contact d² beyond the first half-segment; plus `3·(Rg - qn)²` while the tip has not reached the far face.
  - Finger thickness = the 35th percentile of owned-vertex distance from the knuckle→PIP segment, clamped to 0.02–0.045.
- **KNUCKLE_SEAT:** the front strap sits at the mean knuckle line minus `SEAT ×` finger thickness. The search only fine-tunes within ±0.015. This replaced an unrestricted search that preferred a fist in front of the grip.
- **FINGER_LEN = 1.3:** each wrapping finger is stretched 30% along its own bone line, sliding the cross-sections out so it gets longer but not thicker.
  - Done after TRIGGER_FINGER so the firing hand's index is left alone; stretched, it reached into the magazine.
  - The thumb is not stretched either.
- **Constants:** `GN=0.006 GE=0 DIAG=1 SEAT=0.3 SQUISH=0.01 FINGER_LEN=1.3`.

### GunTestClient (Studio only)
- `scanGrips` reads the marker's `Depth` attribute and passes it to `pose`.
- `palmFrom`: `local ge,dn = rig:gripE(r, off, depth)`, then `gN, gE = HandRig.GN + dn, ge`.
- WRIST_FIX turns about the cylinder centre `tg.Position - tg.YVector*(o + GN + dn) - tg.ZVector*ge`. There is no turning when `depth > r*1.2`, because a flat-sided grip can't roll in the hand.
- **HAND_DEBUG_COLOR:** if the workspace attribute `VM_HandColor` (a Color3) is set, the viewmodel hands drop their SurfaceAppearance and texture and become flat SmoothPlastic in that colour. Currently set to cyan `(0,200,255)` so clipping is easy to see. **Delete the attribute to get the glove back.**

### Grip markers (Edit; old values kept in `P21_Old*` attributes)
- **AS Val `Grip_R`:**
  - Radius 0.031, Standoff 0.031, Depth 0.068.
  - Moved +0.05 along its Y (toward the thumb). The original CFrame is in `P21_OldCF`.
- **ACR `Grip_R`:** Radius 0.04, Standoff 0.04, Depth 0.09.
- **`Grip_L` on both guns:** 0.039.
- **`VM_HandScale`:** 0.95.

### Tan stippled canted grip
- **Reference (real product photo):** BCM Gunfighter short vertical grip, FDE. It has a stippled panel of small raised dots. Sampled colours: panel (164,138,115), smooth (176,151,128). Photo not committed (product image); source linked below.
- **Colour:** all 34 `SideAFG*` parts on the AS Val and ACR are set to RGB(170,145,120) Plastic. Old colours are kept in `P21_OldColor`.
- **New LocalScript `StarterPlayerScripts.GripStipple`** (mirror: `games/extraction-pvp/src/client/GripStipple.client.luau`):
  - Builds a 64×64 EditableImage colour map: staggered rows of 8 cone-shaped dots per tile, shading 0.80–1.08 so dot tops are lighter and gaps darker.
  - Builds a matching normal map.
  - Puts a `Texture` on all 6 faces of each grip part (not the rail clamp), 0.035 studs per tile, with `NormalMapContent` set in a pcall.
  - Nothing is uploaded.
- **Gotcha:** a Texture has its own `LocalTransparencyModifier`. The first-person-hidden world copy of the gun left its grip textures floating in view. Fix: copy each part's LTM and Transparency onto its Stipple textures every frame (only for the equipped tool).
- **Published games:** EditableImage and EditableMesh need the editable-API setting on (HandRig already needs it).

### Verified (playtest, frozen viewmodel, cyan hands, audio muted)
- **AS Val, left side:** the fingers come round the front strap and their tips sit on the far face. The trigger finger lies straight and stops short of the magazine.
- **AS Val, right side:** the palm and back of the hand cover the grip, with the knuckles curled round the front.
- **Canted grip:** seen from the side and straight up its axis, the left hand wraps all the way round. The tan dots are visible.
- **ACR:** the same wrap. This screenshot was taken before the trigger-finger stretch fix.
- **First person:** no stray floating grip.

Screenshots:
- ![AS Val left](img/grip21_aval_left.jpg)
- ![AS Val right](img/grip21_aval_right.jpg)
- ![canted side](img/grip21_canted_side.jpg)
- ![canted axis](img/grip21_canted_axis.jpg)
- ![ACR left](img/grip21_acr_left.jpg)
- ![first person](img/grip21_first_person.jpg)

**Still open:**
- The left sleeve/forearm is oversized and reads as a big black block in first person.
- One left fingertip pokes slightly past the canted grip's far edge.
- Not checked yet: reload and third person with the new fit.

**Sources:**
- BCM vertical grip, short, FDE: https://bravocompanyusa.com/bcm-vertical-grip-short-flat-dark-earth/
- A3 Tactical 45° angled foregrip: https://www.opticsplanet.com/a3-tactical-picatinny-45-degree-angled-foregrips.html

---

## Pass 22: quarter-zip sleeves with a wrinkled fabric texture, gripping cuffs, skin tone (2026-12-18)

**Request:** "find a good sleeve texture with wrinkles then make that go up to the hand as if its a quarter zip so the cuff around the wrist is gripping the wrist rather than just sitting on it and then the rest of the visible skin turn to a caucasian skin color". This also covers the Pass 21 item "left sleeve is oversized".

### Texture source
- **Poly Haven "Denim Fabric"** by Rob Tuytel, CC0: https://polyhaven.com/a/denim_fabric. It has real creases. The ambientCG fabrics I checked were flat weaves with no wrinkles, and the "WrinklesBrush" results were sculpt brushes, not textures.
- **Pipeline (Python, scratch only):**
  1. Start from the 1k OpenGL normal map.
  2. FFT-integrate it to a height map.
  3. High-pass with `exp(-(r/0.004)^2)` removed.
  4. Downsample to 128×128.
  5. Clip to the 1st–96th percentile and quantise to 6 bits.
  6. Encode as one base64-alphabet character per pixel: 16384 characters, 16 rows of 1024.
- **Stored in** `ReplicatedStorage.FabricWrinkle` (repo mirror `games/extraction-pvp/src/shared/FabricWrinkle.luau`, byte-identical; source hash 2142907627 with the Studio hash formula h=(h*31+byte)%2147483647). Data checksum verified in Studio: 62174356.
- **Nothing uploaded.** Everything is built at runtime with EditableImage and EditableMesh.

### Engine findings (important)
- **A game script cannot set a SurfaceAppearance's `ColorMapContent` or `NormalMapContent` at runtime** ("lacking capability Plugin"). Only `MeshPart.TextureContent = Content.fromObject(EditableImage)` works, so there is no runtime normal map.
  - Fix, `LIT_CREASES` in Sleeve: take normals from the height map (strength 3.2) and light them from the upper left, L=(-0.45,0.55,0.70) normalised.
  - Shade = `(0.45+0.55*lit)*(0.82+0.30*height)*(0.95+0.10*speckle)` × charcoal (58,61,66).
  - The cuff rib knit (64×8 texture, 4 px triangular ribs) is lit the same way: `(0.62+0.30*v)*(1-0.22*slope)` × (46,48,53).
- **EditableMesh winding:** Roblox draws the side whose vertices run **counter-clockwise as seen by the viewer**.
  - Tested by placing two single-triangle MeshParts in front of the camera: CCW drew, CW was culled.
  - Mid-pass I had flipped this the wrong way, which made the sleeve render inside out: you could see into the tube and the hand showed through the cuff (`img/sleeve22_before_inside_out.jpg`).
  - Correct rule for my quad layout (p00,p01 on ring 0; p11,p10 on ring 1): outward faces are `1,2,3 / 1,3,4`; inward faces are `1,3,2 / 1,4,3`.
- **Raycasts don't hit CanQuery=false parts.** To find what pokes through, temporarily set CanQuery=true on `Camera.Arms`, or hide one part at a time and re-screenshot. Hiding parts is what identified the right thumb (below).

### Sleeve module (`ReplicatedStorage.Sleeve`, mirror `games/extraction-pvp/src/shared/Sleeve.luau`)
- **Construction:** two rigid runtime MeshParts per arm. 12 flat sides, per-quad normals (flat shading), no round shapes.
- **Cuff (quarter-zip rib knit):**
  - Its inside is the hand mesh's own wrist cross-section: percentiles 6–94 of vertices with e∈[0, FRONT+0.012] along Am and N.
  - Constants: GRIP 0.002, WALL 0.012, CUFF_LEN 0.11 studs.
  - The front edge sits FRONT=0.025 mesh units past the wrist joint, over the base of the hand.
  - It has a knit front rim plus an inside lip.
  - It rides on the hand frame: Z = −E (hand axis), X = Am projected.
- **Body:**
  - Starts at the cuff top (CUFF_LEN−0.03), aims at the elbow, and runs **PAST_ELBOW = 0.7 studs** beyond it so its end leaves the screen (on the ACR it used to stop mid-screen with an open end).
  - Rings, as × outer cuff half-axes oa/ob:
    - 1.03 at the cuff top.
    - Bunched folds 1.18 / 1.12 / 1.24 / 1.16 / 1.27 / 1.22, each with a fold bulge of 3–5% at different angles.
    - 1.30/1.32 at 0.21 studs.
    - Then the forearm: ea = oa×1.36, eb = max(ob×1.5, oa×1.24) at the elbow, ×1.05 at the far end.
  - The texture tiles once round the sleeve, with the seam on the palm side (uOff 0.66).
  - Pass 22 first used 1.62 elbow and 1.22–1.38 folds (too bulky near the camera). A slimmer 1.08–1.19 let the right thumb show through.
- **API:** `Sleeve.new(rig,parent,len0)`, `:update(handCF,elbow)`, `:setHidden(ltm)`, `:Destroy()`.

### GunTestClient (Studio only)
- **Creation:** `P.sl = require(RS.Sleeve).new(P.rig, armF, P.U2)` after arm scaling, unless `workspace VM_Sleeve == false`. Destroyed with the arm.
- **Old branch:** after the hand is placed, `P.sl:update(P.hand.CFrame, elbow)` runs and `P.low.LocalTransparencyModifier = 1`, so the old lower-arm mesh is hidden.
- **setHidden:** `P.sl:setHidden(old and 0 or 1)` follows the hand's first/third-person hide.
- **Left forearm (WRIST_FIX, first person):**
  - New per-side cone `VM_ForearmConeL` (default **25°**).
  - New default `VM_ForeDirL` = **(0.55, 0.6, −0.58)** in camera space (elbow→wrist; was (0.6, 0.3, −0.75)).
  - The old direction ran the left forearm straight at the camera: the elbow was 0.45 in front of the camera, above the wrist, and covering the hand.
  - With 12° the wrist bent so far that a finger cut through the sleeve.
  - With (0.35, 0.7, −0.62) the left sleeve crossed the right thumb on the pistol grip, so the thumb showed through it.
- **Skin:** `workspace VM_HandColor` = **Color3.fromRGB(222,170,138)**. It was the Pass 21 cyan debug colour, then (234,190,160), which read too pale.

### Verified (playtest, audio muted)
- **AS Val, first person:**
  - The left forearm comes up from the lower left.
  - The ribbed cuff sits on the left wrist with the bunched folds above it.
  - No skin pokes through either sleeve.
  - The right cuff is on the wrist at the pistol grip.
- **ACR, first person:** the left sleeve runs off-screen, and the right cuff's rib knit is visible on the wrist.
- **Close-up of the left cuff:** the cuff wraps the wrist, with no gap and no clipping.

Screenshots:
- ![AS Val first person](img/sleeve22_asval_first_person.jpg)
- ![ACR first person](img/sleeve22_acr_first_person.jpg)
- ![left cuff close-up](img/sleeve22_left_cuff_closeup.png)
- ![before: inside-out winding](img/sleeve22_before_inside_out.jpg)

**Still open:**
- The wrinkles read faintly at first-person distance. If wanted: raise S (crease strength) or tile the texture twice round the sleeve.
- Not checked yet: reload, sprint, and third person with sleeves.
- The published game needs the editable-API setting on, the same as for HandRig.

---

## Pass 23: gun pulled back and lowered, back hand fixed (2026-12-18)

**Request:** "Pull back the gun a little so they can actually see the grip so move the hand down slightly and fix the back hanf"

### Changes
- **Gun position (AS Val and any gun without its own `VM_Hip`):** the HAND_ANCHOR spot, where the pistol grip lands in camera space, moved from (0.46, −0.51, −0.87) to **(0.44, −0.56, −1.02)**. That is 0.15 studs farther from the camera and 0.05 lower.
  - The right hand and sleeve no longer fill the lower right, and the pistol grip shows between the fingers and the palm.
  - Tried live with `workspace VM_Hand` first. Moving the gun *closer* and lower, (0.44, −0.6, −0.8), pushed the right hand off-screen.
  - The ACR keeps its own `VM_Hip` (0.44, −0.45, −1.42), so its position is unchanged.
- **Back (firing) hand, HandRig `FINGERS_TOGETHER` (TOGETHER = 0.6):** the glove's fingers are modelled spread, so round the pistol grip they had a finger-wide gap between each one and looked like a claw.
  - Each wrapping finger (not the thumb) is moved along the knuckle row toward the fingers' middle by 40% of its offset.
  - The move fades in from 0.04 before the knuckle over 0.05 mesh units, so the palm doesn't tear.
  - Pivots move too, and the palm frame (knuckle line, grip diagonal, grip centring) is worked out after the move.
  - Applies to both hands and every gun.
- **Support hand on the canted grip:** `Grip_L` slid **0.03 studs down the grip** (along −Y, away from the rail) on the AS Val and the ACR. The old CFrame is backed up in the attachment attribute `P23_OldCF`.

### How it was checked
- **Frozen viewmodel:** clone every visible BasePart under `Camera` (Viewmodel + Arms) into `workspace.FrozenVM`, anchored and with Archivable toggled for the clone. Then unequip and use `screen_capture` with `camera_position`/`look_at_position` to view the grips from any angle.
- **Views used:** a close-up from the player's angle, the right side of the pistol grip, and the left side of the canted grip.
- **Mirror check:** the repo mirror `games/extraction-pvp/src/shared/HandRig.luau` matches Studio (length 21169, hash 1306712745).

Screenshots:
- ![before](img/hold23_before_first_person.jpg)
- ![after](img/hold23_after_first_person.jpg)
- ![back hand before](img/hold23_back_hand_before.jpg)
- ![back hand after](img/hold23_back_hand_after.jpg)
- ![canted grip, left side](img/hold23_canted_left_side.jpg)
- ![ACR](img/hold23_acr_first_person.jpg)

**Still open:**
- In first person the tan canted grip is still mostly hidden behind the left sleeve, because the forearm comes up from the lower left across it. Showing it would need the left elbow lower or the gun rolled.
- The ACR's position is not changed.

## Pass 23b and Pass 24: shorter cuff, and first-person framing from a user reference

**Requests**
- Pass 23b: "move the hand down on the canted a little more … shorten the sleave a little".
- Pass 24: the user shared a screenshot of another Roblox shooter and asked for "1/1 like this". It was then corrected: "the hand in the example is on the grip not the top of the gun".
- Policy: only the generic first-person conventions were matched (framing, barrel angle, how the support hand sits, a dark sleeve). That game's art, its gold-chain cosmetic and its exact composition were not copied. The reference image is not committed.

**Reference reading (from a zoomed crop)**
- Gun big, low and to the right, with the barrel angled in so the muzzle sits near the screen centre.
- Firing hand off-screen.
- Support hand is a fist beside the left side of the gun's front end: back of the hand to the camera, knuckles up, wrist and cuff below.
- Forearm rises from the bottom-left at about 45 degrees. Plain dark sleeve to the wrist.

**Changes (Studio is the source of truth)**

`GunTestClient` (Studio only):
- `HIP_ANGLE`: the gun now turns about its pistol grip. `hip = CFrame.new(handGoal) * R * CFrame.new(-vmGripC)`, where `R = Angles(VM_HipRot)` in degrees (pitch, yaw, roll); yaw + turns the muzzle left.
  - Defaults: handGoal `(0.47,-0.75,-0.6)` (was `0.44,-0.56,-1.02`); HipRot `(14,12,-6)`.
  - A tool with its own `VM_Hip` is rotated about its handle origin instead.
- `LEFT_HOLD`: `VM_LeftHold` = `"top"` (default; uses marker `Grip_LTop`) or `"canted"` (uses `Grip_L`).
  - The marker scan now also picks up `Grip_LTop`.
- Support forearm:
  - `VM_ForeDirL` default `(0.75,0.62,-0.3)` (was `0.55,0.6,-0.58`).
  - `VM_ForearmConeL` default `12` (was `25`).

`Grip_LTop` markers ("side clamp": palm on the left side of the handguard, fingers over the top):

| Gun | Position (handle space) | X axis | Y axis | Radius / Standoff / Depth |
|---|---|---|---|---|
| AS Val | (-0.018, 0.27, -0.60) | (-1, 0.12, 0) | (0, 0, 1) | 0.07 |
| ACR | (0.02, 0.30, -0.62) | (-1, 0.12, 0) | (0, 0, 1) | 0.09 |

- The AS Val handguard was measured by raycasting a temporary workspace copy (tools in StarterPack are not hit by rays): X -0.086..0.049, Y 0.18..0.38, Z -0.35..-0.65.
- The ACR's `VM_Hip` was removed so it uses the shared pistol-grip anchor. The old value `(0.44,-0.45,-1.42)` is kept in the `P24_OldHip` attribute.

`Sleeve`:
- Pass 23b: `FRONT 0.025 -> 0.0` (cuff ends at the wrist). New `MEASURE=0.037` keeps the wrist cross-section measurement the same.
- Pass 24: `BODY (58,61,66) -> (34,35,38)`; `CUFF (46,48,53) -> (26,27,30)`.
- Mirror verified: 10558 bytes, hash 1891520561.

**What was learned**
- `HandRig` locks the support hand against turning about its grip when the grip's depth is more than 1.2× its radius. Keep a round grip (depth = radius) when the solver should pick the roll to suit the forearm.
- A fist on the canted grip sits below the gun, so a forearm rising from the bottom-left always covers it with the sleeve. The side clamp keeps the fist level with the gun, so it stays visible, as in the reference.
- Rolling the gun clockwise points a left-side canted grip downward; rolling counter-clockwise points it left, which turns the fist knuckles-up.

**Screenshots**
- Before: ![before](img/hold24_before_first_person.jpg)
- Rejected over-the-top hold: ![over top](img/hold24_asval_over_top_rejected.jpg)
- Canted-grip option (roll +15, steep forearm): ![canted](img/hold24_asval_canted_option.jpg)
- Chosen side clamp on the AS Val: ![AS Val](img/hold24_asval_side_clamp.jpg)
- Chosen side clamp on the ACR: ![ACR](img/hold24_acr_side_clamp.jpg)

**Not verified yet**
- Reload, sprint, ADS and third person with the new hip pose.
- Whether the right thumb pokes through the left sleeve at cone 12 (that was seen at cone 12 in Pass 22).
- The Pass 23 back-hand inspection was paused when this request came in. With the new framing the firing hand is off-screen.

## Pass 25 + 26: recoil feel, free look, canted grip default, riser, laser hits, impacts, health/shield, plates and stims (2026-12-18)

Tags: #roblox #extraction-pvp #fps #health #vfx. Related: [[ExtractionPvP]] pass 24 (framing), pass 21 (canted grip).

All code is in Studio (`StarterPlayer.StarterPlayerScripts.GunTestClient`, about 86k chars, and `ServerScriptService.GunTestServer`).
These two scripts are not mirrored in the repo. Press Ctrl+S in Studio to keep them.

### Pass 25: recoil and Left Alt free look (verified this pass)

- Recoil per shot: view kick 0.55 to 0.85° up plus up to ±0.23° sideways. It springs back at a rate of 14/s (`VM_RecoilReturn`).
  - Gun: kick back 0.11 studs, tip 2.6°, yaw shake ±1.2°, roll shake ±2.5°.
  - Screen roll shake: ±0.9°, re-applied after the camera script every frame.
  - Hip fire takes the full amount; ADS takes 0.6×. The tool attribute `Recoil` scales everything.
- Holding Left Alt keeps the aim (`flAim`) while the camera turns freely, up to ±100° yaw and ±60° pitch. On release the view swings back at a rate of 14/s.
  - Playtest: the camera turned 50° and the gun stayed on the old aim. After release, camera vs gun was 18.4°, which is the normal hip angle.
  - Screenshot: `img/p26_free_look_alt.jpg`.

### Canted grip is the default support hold

- `VM_LeftHold` now defaults to `"canted"`. Set it to `"top"` for the over-the-top side clamp.
- Canted framing defaults:

| Setting | Value |
|---|---|
| `VM_Hand` | (0.5, -0.74, -0.55) |
| `VM_HipRot` | (14, 12, 15) |
| `VM_ForeDirL` | (0.45, 0.85, -0.3) |
| `VM_ForearmConeL` | 35 |

- Screenshot: `img/p26_canted_default.jpg`.

### Optic riser (AS Val)

- `AS Val.OpticRiser` is a model built from flat parts only:
  - body
  - two 45° chamfer slabs
  - top plate
  - wider rail foot
  - three-slab hex cross bolt
  - dark lightening slot
- Height 0.09 studs (about 25 mm). Colour (38,39,42), metal. Every part has a WeldConstraint to the Handle.
- `ASVal_RedDot` moved up by 0.09. The weld was disabled, the part moved, then the weld re-enabled. The old offset is saved in the attribute `P26_OldRel`.
- ADS follows automatically, because the eye height comes from the gun's top bound.
- `riser` was added to the grip-scan skip list.
- Screenshot: `img/p26_ads_riser_laser_dot.jpg`.

### Laser hits

- Bug: before this pass the dot never showed, because the line `bb.Parent=workspace.Terrain` had ended up inside a comment.
- Each frame a ray is cast from the `LaserEmitter` (400 studs). It ignores the camera and your own character, so it hits walls, props and other players.
  - The beam ends at the hit.
  - The dot is a BillboardGui (Brightness 3, size 0.07 studs + 9 px): a red glow diamond (shimmers with noise), a red diamond and a white-hot core.
  - A PointLight (range 1.8, brightness 4) lights the surface.
- Toggle with T. This fires `GunTestRemotes.LaserToggle`, and the server sets the tool attribute `LaserOn`.
- Other players' lasers are drawn by every client from that player's third-person tool emitter, ignoring that player's character.

### Impacts: sparks, chips, bullet holes that wrap edges

- Sparks fly along the ricochet (`reflect(dir, normal)` plus normal×0.5).
  - Metal: 14 to 22 streaks (VelocityParallel, Squash -2.2), speed 14 to 32, gravity -55, plus a 0.05 s flash light.
  - Concrete, brick, rock and similar: 2 to 5 smaller sparks.
  - Everything else: dust in the surface colour plus 4 to 7 dark chips.
- Bullet hole: a 7×7 grid, 0.2 studs across.
  - Each vertex is raycast onto the hit instance only (Include filter).
  - If a vertex misses (past an edge), bisect 5 times along its direction to find the edge, then cast back from just outside the side face at depth = the distance left over. The vertex lands on the side face, so the hole folds round the corner.
  - UVs follow the flat layout, so the image continues round the edge.
- Texture: one 64×64 EditableImage. An irregular 9-sided dark hole (straight edges), a scorched halo and 6 cracks.
- Memory budget: one EditableMesh per hole failed after 3 holes ("reaching memory budget limits"), because the hand rig and sleeves already use most of it. The fix:
  - one scratch EditableMesh
  - `Clear()` it and build the hole
  - `AssetService:CreateDataModelContentAsync` gives fixed (opaque) content, about 17 ms
  - `CreateMeshPartAsync(content)`, about 16 ms
  - A queue holds at most 6 pending holes; at most 40 holes, oldest removed first.
- Texture alpha only blends if the MeshPart is drawn in the transparent pass, so `Transparency=0.02`. Without it the holes were solid black squares.
- Screenshots: `img/p26_bullet_holes.jpg`, `img/p26_bullet_hole_edge_wrap.jpg`.

### Health and damage (server-authoritative)

- 150 total: Humanoid 100 HP plus player attribute `Shield` 50. The shield soaks damage first.
- Hit zones: head ×2, torso ×1, arms and legs ×0.75.
- Passive regen is off: there is an empty `StarterCharacterScripts.Health` script.

| Weapon | Body damage | Fire rate | Body shots to kill | Time to kill (body) | Headshots to kill |
|---|---|---|---|---|---|
| AS Val | 22 | 14/s | 7 | 0.43 s | 4 |
| ACR | 25 (was 27) | 10/s | 6 | 0.50 s | 3 |

- Playtest: 2 torso hits plus 2 headshots on a dummy = 132 damage (2×22 + 2×44). Matches.

### Plates (key 4) and stims (key 5)

- The server owns the counts: `Plates` (start 3), `Stims` (start 2), `Using`. `GunTestRemotes.UseItem` takes "plate", "stim" or "cancel".
- One item at a time.
  - Plates are refused at full shield; stims are refused at full health.
  - The effect lands after a delay: plate at 2.0 s (shield to 50), stim at 2.8 s (+50 HP).
  - Busy until 3.0 s or 3.95 s.
  - Nothing is used up on death, weapon swap or cancel.
  - The server refuses shots while `Using=="plate"`.
- Plate animation, 3.0 s:
  - 0 to 0.45 s: the gun lerps onto the sling (camera space (0.42,-1.15,-0.35), pitch -70° with a strap swing).
  - Both hands go to the pouch, bring the plate up in front (0.02,-0.5,-0.95), and push it down into the carrier (0,-1.45,-0.32).
  - 1.9 to 2.1 s: slap.
  - 2.1 to 2.5 s: right hand back to the slung gun.
  - 2.5 to 3.0 s: gun back up and the left hand back on the canted grip.
  - Plate model: flat slabs in a coyote cover (128,112,82) with chamfered top corners, 0.82×1.0×0.07 studs.
  - Screenshots: `img/p26_plate_in_hands.jpg`, `img/p26_plate_done_gun_back.jpg`.
- Stim animation, 3.95 s: the support (front) hand does it all.
  - Hip (0 to 0.3 s), then up into view.
  - Thumb flicks the red cap off (physics, at 0.8 s).
  - Wind up, then slam into the firing forearm just above the wrist (clamped inside the bottom-right of the view; the gun jolts).
  - Press the button, hold 1.5 s.
  - Pull out and shake (the gun shakes too, because it's the stung arm).
  - Throw the pen (physics, at 3.38 s); the hand goes back to the canted grip.
  - Stim model: three-slab hex prisms. Olive body, yellow band, orange needle end, red safety cap.
  - Screenshots: `img/p26_stim_cap_pop.jpg`, `img/p26_stim_in_arm.jpg`.
- While the stim is used you can still shoot one-handed, with spread ×2 of the current stance (`VM_StimSpread`, so hip 3.2°, ADS 0.6°) and recoil ×1.5. Plates block shooting.
- HUD (bottom-left): two cyan shield segments, a health bar (turns red under 30), and a RobotoMono line `HP SH [4]PLATE n [5]STIM n`. The Roblox health bar is hidden.

### Not done or not verified

- Third-person (shoulder) mode: items are blocked there; animations are first person only. Other players don't see the plate or stim animation yet.
- The ACR's optic has no riser (it's an EOTech-style holo; the user asked about the red dot).
- Not tested with two real clients (other players' lasers, damage from another player).

## Pass 27: straight canted hold, dark canted grip, sleeve rebuilt (2026-12-18)

User feedback: "it should point straight not tilted and the sleeve is still messed up same with the grip it should match the gun".

### Gun points straight
- `GunTestClient`: canted-hold default `VM_HipRot` (pitch, yaw, roll) changed from **(14,12,15)** to **(2,0,0)**. Roll and inward yaw were what made the barrel cross the screen diagonally. The top-hold default (14,12,-6) is unchanged.
- A workspace attribute `VM_HipRot` still overrides the default for live tuning.

### Grip matches the gun
- All `SideAFG_*` parts on every StarterPack tool (34 parts: AS Val and ACR) recoloured from FDE tan (170,145,120) to **(40,41,45)**: the gun's dark polymer, next to the riser's (38,39,42).
- `GripStipple` base colour changed to match, so the stippled dots stay but are dark.

### Sleeve (`ReplicatedStorage.Sleeve`)
- Cause:
  - The old texture was a high-passed Poly Haven *denim* map, so on the tube its twill read as long pinstripes.
  - The near-black colour (34,35,38) hid any creases.
  - The fold rings went in and out (1.18, 1.12, 1.24, 1.16…), so they looked like stacked blocks.
- New texture, built in code (no upload), 128 px round the arm by 256 px along the whole sleeve (v=0 at the cuff):
  - 46 short, near-horizontal, strong folds bunched over the cuff (v 0–0.18).
  - 14 longer diagonal folds on the forearm (v 0.18–0.5).
  - 16 deeper folds at the elbow (v 0.5–0.66).
  - 5 faint long hanging folds.
  - Fold profile is uneven: a steep top edge with a long slope below. One box blur, light baked from the upper left (slope scale 1.6), plus occlusion and a weave speckle. `Random.new(27)` makes it the same every time.
- Geometry:
  - `SIDES` 12 → 16 (still flat-shaded facets, no round shapes).
  - Rings widen steadily from cuff to elbow: 1.03 → 1.14 → 1.19 → 1.23 → 1.26 → 1.28 × wrist, then 0.90/0.96/1.0 × elbow, with fold bulges of 0.02–0.035 at offset angles.
- Body UV now spans the full length (`tube(...,vOff)` takes an optional v offset).
- Colours: body (48,50,55), cuff (36,37,41).
- `ReplicatedStorage.FabricWrinkle` is no longer required by anything, but it was left in place.
- Bug hit: a fold's x position was a fraction, so the table index was nil and the left sleeve failed to build. Fixed with `math.floor`.

### Verified (solo playtest, audio muted)
- Hip view: barrel and laser point straight, no roll; the canted grip is dark under the hand. No console errors.
- Side close-up: slanted folds round the arm instead of long stripes.
- Images: `img/p27_before_tilted.jpg`, `img/p27_sleeve_side_before.jpg`, `img/p27_sleeve_side_after.jpg`, `img/p27_straight_final.jpg`.

### Not verified
- Aiming down sights with the new hip pose (the ADS pose has its own code path).
- The plate and stim animations with the straight hold.
- The ACR in first person.

## Pass 28: front hand (thicker canted grip, skin texture) and gun pushed forward (2026-12-18)

User asks: "Fix front hand", then, partway through, "move the gun forward more".

### Front hand: what was wrong
- Measured in the `Grip_L` marker frame, the hand was already on the grip: the fist centre was about 0.08 along the grip axis, about 0.01 off it, with the wrist on the palm side.
- Cause: the canted grip was only 0.072 studs thick (radius 0.036, about 2 cm), against a realistic hand about 0.30 wide (8.4 cm). The fingers closed round a pencil-thin stub into a lump and hid the grip.
- Cause: the bare skin was one flat colour (SmoothPlastic), so nothing showed it was a hand.

### Fixes
- **Canted grip thickened.** All `SideAFG_*` parts except the clamp and lip, on the AS Val and the ACR, were thickened ×1.45 round the grip axis. The body was lengthened 0.05 at the bottom, and the cap moved down 0.05.
  - `Grip_L` Radius went 0.039 → 0.057.
  - Old values are kept in the attributes `P28_OldCF`, `P28_OldSize` and `P28_OldRadius`; `P28_Thick` marks a done tool.
  - Welds were disabled, the parts moved, then the welds re-enabled.
  - Seen from below, the grip bottom now pokes out under the little finger.
- **`HandRig:skinTexture(base)`** (ReplicatedStorage.HandRig), called from GunTestClient's HAND_COLOR branch. `VM_HandSkin=false` turns it off.
  - The hand only used a 0.095 × 0.049 corner of the SWAT glove atlas (u 0.139–0.234, v 0.664–0.712), so its UVs are stretched to fill a 384×192 EditableImage with a 2 px border.
  - Every mesh triangle is drawn in UV space, with a little over one pixel of slack, using rest-pose positions.
  - Each texel is shaded from the nearest finger bone line:
    - palm-side joint creases: ×0.70, 0.0045 wide
    - back-side triple wrinkle lines at PIP/DIP: ×0.86, 0.007 apart
    - knuckles: ×1.06, tinted (0.86,0.55,0.50) at 12%
    - nails on the back of the last segment past u=0.38: tint (0.93,0.80,0.76) at 55%, rim ×0.84, free edge ×1.10
    - redder fingertip pads
    - crevices where two fingers meet: down to ×0.80
    - grain: ×0.975–1.025
  - Takes about 1 s per hand at start-up, with no upload.

### Gun forward
- GunTestClient canted `handGoal` default changed from **(0.5,-0.74,-0.55)** to **(0.5,-0.74,-0.8)**. It is camera-space, so the whole gun moves 0.25 studs further from the eye.
- The `VM_Hand` attribute still overrides it.
- The receiver, magazine well and firing hand on the pistol grip are now in view.

### Verified (solo playtest, audio muted)
- Both hands have the EditableImage skin applied. No console errors.
- The new forward default loads with no attribute set.
- Images: `img/p28_hand_left_before.jpg`, `img/p28_hand_under_thick_grip.jpg`, `img/p28_hand_skin_closeup.jpg`, `img/p28_gun_forward_final.jpg`.

### Not verified
- The skin detail is subtle at normal play distance.
- Aiming down sights, reload, plate and stim with the new forward pose.
- The ACR in first person.

## Pass 29 — new soldier models (hipfire + ADS .blend) inspected (2026-12-21)

**Input:** `Soldier_ASVAL_Hipfire.blend`, `Soldier_ASVAL_ADS.blend` (~378 MB each, zstd .blend, 373.7 MB of packed textures: 30× 4096² + 4× 2048² + 1024² reticle). Opened headless with `bpy 5.3.1` (pip venv, Python 3.13, Cycles CPU — Workbench/EEVEE need EGL, not in the container).

**Contents (same in both files, only the pose differs):**
- Character: Sketchfab import `Mark_1_Olive_IdlePose.fbx`, Reallusion CC rig `Object_5` (116 bones, `CC_Base_*`, e.g. `CC_Base_L_Hand_055`, `CC_Base_R_Hand_081`, `CC_Base_L/R_Eye_046/045`). Height 1.667 m.
  - Meshes (all skinned, 114 vgroups): head 121 (3.4k tris), helmet 123/125 (26.8k), plate 127 (5.3k), **gloves 129 (6.2k)**, pouches 131–151 (~16k), glasses 153, boots 155 (5.3k), **jacket 157 (8.5k, has the sleeves)**, 159, pants 161 (7.9k), eyes 163/165. Body ≈ 120k tris.
- Rifle `ASVAL_Custom_Rifle_Root` (static, ~60k tris) in 7 collections: receiver, integral suppressor barrel, stock, tan mag, tan canted foregrip (B25U-style mount), holo sight (EXPS3-style body 6k tris + reticle plane), Perst-4-style laser (~25 small parts). Materials: blued steel, machined steel, matte black polymer, FDE tan polymer (+accent).
- Camera `Studio_Camera` (40 mm), 4 studio lights.

**Pose data (Blender metres, Z up, character faces ≈ -Y):**
| | eye midpoint | holo reticle | eye→reticle | pistol grip centre | foregrip centre |
|---|---|---|---|---|---|
| Hipfire | (-0.034,-0.097,1.618) | (-0.068,-0.347,1.526) | 0.269 m, 9 cm below eye | (-0.124,-0.288,1.348) | (0.126,-0.508,1.353) |
| ADS | (-0.116,-0.104,1.596) | (0.007,-0.363,1.580) | 0.287 m, on eye line | (-0.033,-0.294,1.401) | (0.179,-0.550,1.410) |
- Gun root yaw: hip −141° (with ~2° roll), ADS −150° (level).

**Roblox import notes:** helmet mesh 26.5k tris exceeds the per-MeshPart triangle limit; for a viewmodel only gloves + jacket sleeves + arm/finger bones + rifle are needed (~15k arm tris + rifle). Import needs an FBX/glTF upload through Open Cloud (user consent required). Textures should be downsized (4096² → 1024²).

**Licence flags (not resolved):** the character is a Sketchfab download (licence not stated in the file); the holo sight texture carries a real brand logo — remove it before shipping. Preview renders are kept out of the repo until the licence is confirmed.

### Pass 29b — viewmodel build from the soldier models (2026-12-21)
Pipeline (headless bpy 5.3.1, scripts kept in the session scratchpad, not the vault):
1. **Camera frames.** Eye = midpoint of `CC_Base_L/R_Eye`.
   - Hipfire camera forward = gun barrel axis (gun root local +Y).
   - ADS camera forward = eye → holo reticle centre.
   - Up = world Z, made orthogonal to forward.
   - C = [right, up, -forward, eye], so C⁻¹ gives Roblox camera axes directly. Studs = metres / 0.28.
2. **Arms.**
   - The gloves (Object_129) and jacket (Object_157) have their pose baked in. The jacket is cut to the faces whose vertices are all dominated by the 48 bones under `CC_Base_L/R_Upperarm`, leaving 3.1k tris.
   - Joined into `VM_Arms`: 9,315 tris, 5,663 verts.
   - Weights: at most 4 per vertex, normalised. Bones outside the kept set fold into the strongest kept bone, or the same-side Upperarm.
3. **Rig.** New armature `VM_Rig`: `VM_Root` plus the 48 arm/finger bones. Its rest pose is the **hipfire pose** in camera space.
4. **Texture.** One 2048×1024 atlas (`VM_ArmsAtlas`): gloves on the left half, jacket on the right, each downsized from 4096 to 1024. UVs remapped to u×0.5 (+0.5 for the jacket).
5. **Gun.** Parts merged by material into flat-colour MeshParts (no image textures, so the brand-logo texture is dropped). Gun parts and their material colours:
   | Part | Tris | Colour / Material |
   |---|---|---|
   | VM_Gun_Blued | 8k (decimated) | RGB 30,31,35 Metal |
   | VM_Gun_Steel | 3.7k | RGB 45,48,54 Metal |
   | VM_Gun_Polymer | 4.2k | RGB 21,22,24 SmoothPlastic |
   | VM_Gun_Tan (canted grip) | 0.7k | RGB 110,91,67 |
   | VM_Gun_Mag (tan + accent ribs) | 5.2k | RGB 110,91,67 / 90,73,52 |
   | VM_Holo_Body | 6k | dark metal |
   | VM_Holo_Glass | 4 | Glass |
   | VM_Laser | 8k (decimated) | dark polymer |
6. **ADS pose.**
   - Each bone has delta = B_ads_cam · B_hip_cam⁻¹ (camera space). The gun has its own delta.
   - This is independent of bone-axis conventions.
   - Stored in `src/shared/VMSoldierPose.lua` (generated).
7. **Export.** `VM_ASVal_Arms.fbx` (3.0 MB, atlas embedded), with add_leaf_bones off and no animation.
   - Verified by re-importing it in Blender: max rest bone error 0.0 studs, and the ADS render centres the holo.
8. **Runtime.** `src/shared/SoldierVM.lua`.
   - Fits camera space to the imported part's space from 3 bones (R_Hand, L_Hand, L_Upperarm) and logs the residual over all bones.
   - Each frame: `Transform_i = Rest_i⁻¹ · D_parent(t)⁻¹ · D_i(t) · Rest_i`, with `D(t) = identity:Lerp(delta, t)`.
   - Rigid gun parts get `armsCF · G(t) · restOffset`.

Status: FBX built and verified in Blender. **Not yet uploaded to Roblox or wired into GunTestClient.** The upload needs the file on the user's PC; the mesh is kept out of the public repo because the model's licence is unconfirmed.
