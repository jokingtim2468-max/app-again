---
title: Glock-style pistol + 50-rd drum — faceted game prop
tags: [3d-model, weapon, low-poly, faceted, blender, game-asset]
status: draft-1 awaiting user approval
date: 2026-12-03
---

# Glock-style pistol + 50-round drum (faceted prop)

Stylized exterior-only game prop (Unity / Roblox). No internal parts, no logos.
Related: [[3D Style Rules]] · [[Blender Headless Pipeline]]

## Files
| What | Path |
|---|---|
| Blueprint generator (all dims as mm data) | `tools/blueprints/make_blueprints.py` |
| Blueprint sheets (8 views + combined) | `assets/glock_drum/references/blueprints/` |
| Photo sources, dimension citations | `assets/glock_drum/references/sources.md` (photos themselves are gitignored — copyrighted) |
| Blender build script | `tools/blender/build_glock_drum.py` |
| Model | `assets/glock_drum/model/glock_drum.{blend,glb,fbx}` |
| Renders | `assets/glock_drum/renders/*.png` + `contact_sheet.png` |

## Pipeline
1. Haiku agent A: photo references (19 images; ProMag/KCI/Magpul-style drums on G17/G19). Missing: true front/rear/top photos — covered by blueprints.
2. Haiku agent B: orthographic blueprints (pure stdlib SVG → ImageMagick MVG raster; this ImageMagick has no SVG coder).
3. Haiku agent C: procedural bpy build — extrude each blueprint side polygon to its width, single-segment bevel, booleans for trigger-guard hole / serrations / ejection port.
4. Claude review: fixed blueprint front/rear (missing feed tower), sent draft back (tower rake reversed, guard solid, beavertail spike), relit renders.

Run: `<venv>/bin/python tools/blender/build_glock_drum.py` (bpy 5.3 from PyPI in a venv; no `blender` binary needed). `GLOCK_VIEWS=left,top` env var renders only those views.

## Key dimensions (mm)
| Part | Value |
|---|---|
| Slide | 186 L × 28 H × 25.5 W, top flat 17 + 4 mm chamfers |
| Overall length | 212 |
| Grip | 22° rake, 32 W, bottom at y −104 |
| Frame / dust cover | x 54→180, y −16→0, 29 W, 3 rail notches |
| Feed tower | 30 × 24, runs on grip rake, collar +4 mm |
| Drum | 16-gon, Ø120 × 70 thick, centre ≈ (−15, −206) |
| Drum lugs | 4 trapezoids at 45°/135°/225°/315°, 22→14 wide, 7 proud |
| Winding key | hex 20 across, 6 proud, gun-left face |
| Total height | ≈ 300 (sight top → drum bottom) |

Real-world basis: Glock 17 Gen5 published specs (glock.com): 202 L, 186 slide, 139 H w/ std mag, 25.5 slide W. Drum size estimated from photos (±15%).

## Materials (Principled BSDF, hex is sRGB)
| Material | Base | Metal | Rough |
|---|---|---|---|
| Nitride_Slide | #24272B | 0.85 | 0.38 |
| Polymer_Black (frame/grip) | #1C1C1E | 0 | 0.62 (spec 0.3) |
| Polymer_Matte (drum) | #161618 | 0 | 0.70 (spec 0.3) |
| Winding_Key | #2E3136 | 0.6 | 0.45 |
| Drum_Window_Smoke | #3A3F45 | 0 | 0.15, transmission 0.6, alpha 0.8 |
| Bore_Dark | #0B0B0C | 0 | 0.7 |

## Render setup (learned)
- Only Cycles CPU works in the cloud container (EEVEE/Workbench hang without GPU). 48 samples + OIDN, 1280×720.
- Near-black polymer needs **large** softboxes (0.7–1.0 m) for facet reflections. Tiny lights → silhouettes; big + bright → reads grey. Working values: Key 20 W, Key_L 12 W, Fill 5 W, Top 12 W, Rim 30 W, Rim_Low 8 W; AgX Medium High Contrast, exposure 0; world #2A2D31 @ 0.35.
- Camera fit: world bbox + 8% margin per side.
- Physical naming: `left.png` = camera on gun-left, muzzle pointing left. The blueprint "LEFT SIDE" sheet is drawn mirrored (muzzle right).

## Verified
- 3,578 triangles total (Roblox budget 8,000), 0 non-manifold edges, 0 loose verts in every mesh.
- Trigger guard has a real through-hole; tower is flush with grip bottom and drum top.
- All 8 renders reviewed by eye.

## Not done / open
- Draft 1 awaiting user approval (per workflow: if rejected, Claude models it personally from then on in that chat).
- No UVs/texture maps yet, no LOD1/LOD2, no collision hulls; FBX not test-imported into Unity/Roblox.
- Drum face recess/rib detail is light; window barely visible at render scale.
