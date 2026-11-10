# Soldier + AR-15 (original procedural models)

Built from scratch with Python scripts in Blender 4.0 (headless). The reference models the user supplied
(non-commercial licence) were used only to measure proportions; none of their meshes are included.

| File | What | Tris |
|---|---|---|
| `export/AR15_Carbine.(blend/glb/fbx)` | AR-15 style carbine, real scale (0.89 m), muzzle +X | ~5.2k |
| `export/Soldier_AR15.(blend/glb/fbx)` | Rigged soldier (19 bones) + rifle parented to `hand.R`, action `HoldRifle_Ready` | ~10.3k + 5.2k |
| `export/Camo.png` | Generated camo texture | |
| `refs_render/` | Review renders from every angle | |

Rebuild:
```
blender -b --python models/scripts/build_ar15.py -- models/export
blender -b --python models/scripts/build_soldier.py -- models/export
```

Specs: meters, Z-up, character faces -Y, 1.80 m tall. Colours: coyote gear (0.36,0.28,0.18),
ranger green (0.22,0.24,0.16), tan boots, black rifle.

Known v1 limits: blocky mitten hands (no fingers), balaclava instead of a face, the camo texture
does not show in the preview renders, the body is a smooth tube without cloth folds.
Roblox: needs re-rigging to R15 to use Roblox animations (static mesh import works now, under the
20k tri limit per part). Steam (Unity/Unreal): import the FBX.

## Status (step-by-step rebuild)

- Step 1 (done, awaiting review): `AR15_Carbine` v2 - profile-built with real boolean cutouts, ~17.5k tris,
  Cycles studio renders in `refs_render/ar15_*`. Render with `scripts/render_studio.py`.
- Step 2 (not started): soldier rebuild. The v1 soldier exports were removed; `build_soldier.py` still
  targets the old rifle script and needs rewriting.
