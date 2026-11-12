---
title: Video pipeline (Blender) for Monkee Mystery promos
tags: [marketing-master, monkee-mystery, video, blender, pipeline]
---
# Video pipeline (Blender)

Headless Blender renders promo clips of [[Monkee Mystery]], a Unity VR game. The
monkeys have **no legs**: head, torso and two arms. They move by planting their
hands and swinging the body over them, climbing, flinging and gesturing. Nothing
here poses frames by hand: motion is procedural and keyed onto the IK targets and
the root. See [[SPEC]] for the wider app.

Code: `video/blender/**`. Assets: `video/assets/**`. Test: `test/video-blender.test.js`
and `video/blender/tests/`.

## Files

| File | Role |
|---|---|
| `run.py` | Entry point. Reads a job, plans, renders PNG frames, encodes mp4 |
| `job.schema.json` | Job format (JSON Schema draft 2020-12 subset) |
| `schema_check.py` | Validator for that subset, used by `run.py` |
| `rig.py` | `auto_rig(mesh_obj)`: legless armature, IK, look target, weights |
| `motion.py` | Procedural actions. Pure-Python samples plus Bezier keyframing |
| `gait.py` | Arm-swing and climb planners (pure Python) |
| `springs.py` | Critically damped spring-damper (pure Python) |
| `cameras.py` | Shot planning: wide, follow, orbit, closeup, pov (pure Python) |
| `scene.py` | Import, lights, camera keys, EEVEE/Cycles settings, ground raycast (bpy) |
| `faceted.py`, `starter_parts.py` | Faceted solids for the starter models (pure Python) |
| `props.py` | Hand props. `make_revolver()` (pure Python) and the GLB export (bpy) |
| `make_starter_monkey.py` | Builds and exports the starter monkeys and test map |
| `render_previews.py` | Design previews (front, side, 3/4, back) |
| `examples/` | `example.job.json` (10 s, 9:16), `test_clip.job.json` (3 s clip), `revolver_reveal.job.json` (6 s, 9:16, the gun reveal) |

## Running

```bash
# inside Blender (the documented form)
blender --background --python video/blender/run.py -- --job video/blender/examples/example.job.json

# or with the bpy module (Python 3.11 wheel), from the repo root
python video/blender/run.py -- --job job.json

# no Blender needed: validate, or print the motion plan
python video/blender/run.py -- --job job.json --validate-only
python video/blender/run.py -- --job job.json --plan-only

# pure-Python unit tests
python3 -m unittest discover -s video/blender/tests -p "test_*.py"
```

Stdout carries one progress line per step, for the app to parse:

```
PROGRESS <0-100> <message>
```

Warnings come out as `WARN <text>`. Every line is flushed. Frames go to
`<output>_frames/` and are deleted unless `keep_frames` is true. ffmpeg is
`FFMPEG_BIN`, then `node_modules/ffmpeg-static/ffmpeg`, then `ffmpeg` on PATH. The
encode is H.264, CRF 18, yuv420p.

Presets: `9:16` is 1080x1920 and `16:9` is 1920x1080, both 30 fps. Use
`resolution_scale` (0.25 to 1; 0.5 gives 540x960 for 9:16) and `samples` to make quick
previews. `preview_scale` is the older name and is read only when `resolution_scale` is absent.

## Job format

```json
{
  "format": "9:16",
  "fps": 30,
  "engine": "eevee",
  "map": "video/assets/maps/test_map.glb",
  "characters": [
    { "id": "brown", "model": "video/assets/characters/monkey_brown.glb",
      "start": [-1.5, -1.0, 0.0], "facing": 0 }
  ],
  "shots": [
    { "duration": 3.0,
      "camera": { "type": "follow", "target": "brown", "distance": 3.0, "height": 1.1, "lag": 60 },
      "actions": [
        { "character": "brown", "action": "arm_swing_locomotion", "params": { "to": [0.5, -1.0, 0.0] } }
      ] }
  ],
  "output": "video/render/example.mp4"
}
```

- Units are metres, Z up. `start` is the **ground** point under the root (the hips).
  The root sits one arm reach above it. `facing` is degrees about +Z; 0 means the
  chest faces -Y.
- Relative paths resolve against the repo root. The job file itself resolves from the
  current directory.
- Each shot runs its actions for each character. An action with no `start` begins
  when that character's previous action ends. `start` is seconds into the shot.
  Gaps are filled with `idle`. A shot never runs past its duration: a late action is
  cut short and a `WARN` line says so.
- Camera `target` is a character id or an `[x, y, z]` point.
- A character may carry `props`, each attached to a hand bone with a Child Of constraint:

```json
"props": [
  { "id": "revolver", "bone": "RightHand", "offset": [0, 0, 0], "rotation": [0, 0, 0] }
]
```

  `offset` is in the bone's local frame, in metres. `rotation` is XYZ Euler, in degrees.
  A prop named by `id` must exist in `props.py` (`PROP_FILES`).
- `aim`, `shoot` and `hit_fall` name their targets. `target_character` is read at the start of
  the shot (the target's head point), so the order of characters inside a shot does not matter.
  A character cannot target itself.

### Camera types

| type | what it does | useful fields |
|---|---|---|
| `wide` | static, offset from the target | `distance` (9), `height` (2.4) |
| `follow` | behind the facing direction; the position is a spring that lags and settles | `distance` (3.2), `height`, `lag` (60), `handheld` |
| `orbit` | circles the target | `orbit_degrees` (90), `distance`, `height` |
| `closeup` | in front of the face, spring-smoothed | `distance` (0.9), `lag` (90) |
| `pov` | at the head, looking where the character faces, handheld noise | `handheld` (0.5) |

## Actions and params

Every action keys the root, the hand targets and the spine/head bones. Hands that
are planted never move while locked (see Smoothness below). Unknown params are
rejected.

| action | params | what happens |
|---|---|---|
| `idle` | `duration` (s) | breathing bob and chest sway. Hands stay planted |
| `arm_swing_locomotion` | `to` [x,y,z] (required), `duration` (s), `speed` (m/s, 1.2), `max_swing_deg` (35), `lift` (0.7 x reach) | hand over hand. Each hand plants on the ground found by raycast. The body swings over the pivot. Steps and timing come from the distance |
| `climb` | `points` [[x,y,z],...] **or** `target` [x,y,z] + `height` (m), `frames_per_grab`, `standoff` (0.2) | grabs points up a surface, alternating hands. With `target`, grabs are generated from the target and height (the wall sits at the target's x and y, the climb ends at the target's z). The body hangs in front of the wall |
| `jump_fling` | `to` (required), `duration` (1.2 s), `height` (0.6) | ballistic hop. Arms fling, then both hands plant at the landing |
| `look_around` | `duration` (2.5), `yaws_deg` ([-45, 40, -20, 0]) | head turns, with a spring lag. Hands stay planted |
| `wave` | `hand` "L"/"R" (R), `duration` (2), `count` (3) | one hand rises to shoulder height and waves. The other stays planted |
| `scared_recoil` | `distance` (0.5), `duration` (1.0) | steps back, hands go up, chest pulls back, then a small shiver |
| `celebrate` | `duration` (2.2), `cycles` (2) | arms up in a V, hops, head rocks, arms return to rest |
| `aim` | `target_character` **or** `target` [x,y,z] (one of them), `hold` (s, 0.6) | the right hand rises by IK to a point on the line from the shoulder to the target, at 80 per cent of the arm length, in 0.45 s, then holds. The head's look target springs from straight ahead to the aim point, so the head lags and settles. The chest leans 0.06 rad toward it. The left hand stays planted |
| `shoot` | `target_character` (required), `hold` (s, 0.35) | `aim` for `hold`, then fires on the frame after it. That frame has a `muzzle_flash` event. For the next 0.2 s the hand kicks up for three frames and the torso jolts back, and springs settle both |
| `hit_fall` | `from` [x,y,z] (required, the shooter), `duration` (2.0) | a recoil of 0.18 m away from `from` over 0.12 s, with the chest turning to face the shooter. Then the torso tips back to 1.45 rad over 0.8 s with ease-in, the hips land, a spring bounce settles them and the arms go limp (the hands drop to the ground beside the body). No blood |
| `lower_arm` | `duration` (0.8) | the right hand returns to its rest point on the ground, from wherever it is |

Muzzle flash: a `muzzle_flash` event becomes a faceted, flat star of emission `#FFC857`
at strength 30, at the barrel tip of the character's `revolver` prop, plus a short point
light. Both are on for two frames only (scene.add_muzzle_flash).

`validate_action` in `motion.py` is the source of truth for these fields.

## Smoothness

- **Bezier keys with AUTO_CLAMPED handles** on every channel. Nothing is linear.
  Sampled paths are already eased (smoothstep and sine arcs), so the keys follow
  smooth curves.
- **Hands never slide.** The planner returns the same world position for every frame
  of a contact, and the keys reflect that exactly. The test suite checks it.
- **Reach.** Locked hands stay within the arm reach of the root. The climb anchors and
  the swing pivots are chosen so the convex reach ball holds. The tests check this.
- **Secondary motion.** The chest lean is a critically damped spring driven by the
  root's forward acceleration, so the torso lags the body and settles. The head yaw
  lags lateral acceleration. Both are computed in Python and baked to keys.
- **Motion blur** is on, with a 0.5 shutter.
- **Camera springs.** Follow and closeup cameras are critically damped springs, so
  they lag and settle.
- **Renders** use EEVEE by default, with `Standard` view transform so colours match the
  authored palette.

## Models

### Starter monkeys

`make_starter_monkey.py` builds two variants from convex faceted parts: no spheres,
chamfered edges, no 90-degree cut-offs. Origin at the hips, chest facing -Y, hands
on the ground at z = -0.61.

| variant | fur | face | accent | tris |
|---|---|---|---|---|
| `monkey_brown` | #6B4423 | #D9B38C | eyes #2B2F3A | 1240 |
| `monkey_mystery` | #2B2F3A | #2B2F3A | chest sigil and eyes #10B981 | 1284 |
| `monkey_mother` | #6B4423 | #E3C49A | eyes #2B2F3A, bow #2B2F3A, hair tuft on the crown | 1460 |

`monkey_mother` is the brown variant at scale 1.1, with a lighter face and a faceted
bow and hair tuft (planar chamfered plates). The scale is applied to the export, so the
origin stays at the hips. Rebuild only this model with `--mother-only`.

Test map `video/assets/maps/test_map.glb` (616 tris): a ground slab with its top at
z = 0, six faceted rocks, and a faceted tree trunk with knot stubs to climb.

Rebuild:

```bash
blender --background --python video/blender/make_starter_monkey.py
```

### Props

`props.py` builds faceted props from convex hulls, the same way as the monkeys.

| prop | parts | tris | GLB |
|---|---|---|---|
| `revolver` | octagonal barrel and cylinder, chamfered frame, guard and grip | 348 | `video/assets/props/revolver.glb` |

Gunmetal `#3A3F47` and wood grip `#5A3A22`. The barrel points to -Y. The origin is where
the frame meets the hand, and the muzzle is at `props.MUZZLE`. Rebuild with
`blender --background --python video/blender/props.py`.

### Exporting the Unity map

1. In Unity, install the **FBX Exporter** package (Package Manager, Unity Registry).
2. Select the map's root GameObject in the hierarchy. Export only the map, not the
   characters.
3. **GameObject > Export To FBX**. Choose a path under `video/assets/maps/`.
4. In the export options, turn on **Embedded Textures** (the render needs them and
   the path stays self-contained). Leave the scale at 1.
5. Set the map path in the job. The importer uses the default FBX import settings,
   which give Z-up in Blender.

### Replacing the starter monkeys with your own

`auto_rig(mesh)` works from the mesh geometry, so your model needs:

- **Legless**: head, torso and two arms only. No leg bones.
- **Arms out, roughly T-pose or hanging**: the arms are the outermost lateral
  vertices. The rig finds shoulders, elbows, wrists and hands from them. Hands
  should be the lowest parts of the arms.
- **Facing -Y** in Blender (Unity -Z forward after the FBX export with
  `axis_forward=-Z, axis_up=Y`). Left is +X.
- **Head on top**, neck narrower than the torso. The rig finds the neck from the
  central width profile.
- **Transforms applied**, one mesh (or several that `run.py` joins). Triangle count
  well under 100k; manifold is preferred.
- **Origin is not required at the hips.** The rig moves the mesh so the measured hips
  land on the origin.

If a model fails, `auto_rig` raises a clear error, or the rig log shows a low weight
coverage. Override the landmarks by passing `landmarks={"hips_z": ..., "chest_z": ...,
"neck_z": ...}` to `auto_rig`.

## Rig

Bone names use Unity Humanoid names: `Root`, `Hips`, `Spine`, `Chest`, `Neck`,
`Head`, `LeftShoulder`, `LeftUpperArm`, `LeftLowerArm`, `LeftHand`,
`LeftThumbProximal`, `LeftThumbDistal`, `LeftIndexProximal`, `LeftIndexIntermediate`,
`LeftIndexDistal`, and the same set on the right.

- IK on each `LowerArm` (chain 2) with targets `hand_IK.L` / `hand_IK.R` at the wrist,
  and pole targets `pole_elbow.L/R` behind the elbows.
- The `Head` has a Damped Track to `look_target`, on the head's local **+Z**. The face is
  +Z (world -Y at rest). Earlier this was -Y, which pointed the back of the head at the
  target. Checked in Blender: the face lands within 0.84 to 0.99 of the direction to the target.
- The spine, chest, neck and head pose bones use **XYZ Euler** rotation. Blender pose bones
  default to quaternion, which silently ignores the `rotation_euler` keys the motion library
  writes. Before this fix the chest lean and head turns had no effect in any action.
- `shoulder_up` and `arm_len` are measured with the other landmarks. The aim reach uses them.
- The look target (the head's Damped Track goal) is keyed by `aim`, `shoot`, and `hit_fall`
  only when they set one. Otherwise it keeps its rest position.
- Weights come from Blender's automatic (heat) method. Vertices with no weight snap to
  their nearest bone. A distance-based fallback runs if heat coverage is below 90%.

**Unity note:** Unity's *Humanoid* avatar needs legs, so a legless rig cannot map to
the Humanoid rig. Import the FBX with **Animation Type: Generic**. The bone names still
match, so you can drive them by name.

## Status and limits

- The pipeline has been run in this environment with the Blender 5.0.1 bpy wheel
  (Python 3.11), headless, with EEVEE through a software GL context.
- No real Blender binary was available. The `blender` command was checked through a
  shim that runs the same script with bpy.
- Unity import of the exported FBX is not verified here.
- Previews: `video/assets/previews/` (see the design review notes in [[marketing-master-log]]).
- `revolver_reveal.job.json` renders the gun reveal at 540x960 with 8 samples, to
  `video/assets/previews/revolver_reveal.mp4`. Its contact sheet is `revolver_reveal_sheet.png`.
- Two rig fixes change how existing actions look, and the existing model files are unchanged:
  the Head track axis (-Y to +Z, see Rig) and the XYZ rotation mode of the spine and head,
  so the chest lean and head turns now take effect.
