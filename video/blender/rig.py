"""Legless auto-rig for the monkeys (Blender, bpy).

auto_rig(mesh_obj) reads the mesh's bounds and vertex clusters, places a
legless skeleton, parents the mesh with automatic weights, and adds IK and
look constraints. There is no leg chain. The bones use Unity Humanoid names so
they map to Unity's Humanoid bones where the names match. The Humanoid
avatar itself needs legs, so import the FBX with a Generic rig in Unity.

Layout (Blender world, Z up, facing -Y, Left = +X):
    Root -> Hips -> Spine -> Chest -> Neck -> Head
    Chest -> LeftShoulder -> LeftUpperArm -> LeftLowerArm -> LeftHand
          -> LeftThumbProximal -> LeftThumbDistal
          -> LeftIndexProximal -> LeftIndexIntermediate -> LeftIndexDistal
    (same for the Right side, mirrored in X)

IK: the LowerArm bone of each side has an IK constraint. Its target is the
hand_IK.L / hand_IK.R empty, which sits at the wrist, and its pole target is
pole_elbow.L / R behind the elbow. The Head has a Damped Track towards
look_target.

Landmarks are found from the mesh geometry (see measure_landmarks). A
`landmarks` dict can override any of them, for meshes where the heuristic fails.
"""
import math
from dataclasses import dataclass, field

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

from motion import Dims

SIDES = {"L": "Left", "R": "Right"}
ARM_BONES = ["Shoulder", "UpperArm", "LowerArm", "Hand"]
THUMB_BONES = ["ThumbProximal", "ThumbDistal"]
FINGER_BONES = ["IndexProximal", "IndexIntermediate", "IndexDistal"]
CENTRE_BONES = ["Root", "Hips", "Spine", "Chest", "Neck", "Head"]


@dataclass
class CharacterRig:
    armature: object
    mesh: object
    hand_targets: dict                 # {"L": empty, "R": empty} at the wrists
    pole_targets: dict                 # {"L": empty, "R": empty}
    look_target: object
    bone_names: dict                   # Unity-style name per role, e.g. "Chest"
    dims: Dims
    landmarks: dict = field(default_factory=dict)
    weight_method: str = ""


def bone_name(side_key, part):
    return f"{SIDES[side_key]}{part}"


def _world_verts(mesh_obj):
    mw = mesh_obj.matrix_world
    return [mw @ v.co for v in mesh_obj.data.vertices]


def measure_landmarks(points, overrides=None):
    """Find torso, head and arm landmarks from a point cloud (Blender world, Z up).

    Returns a dict with: cx, cy, minz, maxz, height, halfw, hips_z, chest_z,
    neck_z, arms {"L": {...}, "R": {...}}. Each arm holds shoulder, elbow, wrist,
    hand_tip, hand_bottom and hand_centre.
    """
    if len(points) < 20:
        raise ValueError("auto_rig needs a mesh with at least 20 vertices")
    xs = [p.x for p in points]
    ys = [p.y for p in points]
    zs = [p.z for p in points]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    minz, maxz = min(zs), max(zs)
    H = maxz - minz
    cx, cy = (minx + maxx) / 2.0, (miny + maxy) / 2.0
    halfw = (maxx - minx) / 2.0
    if H <= 0 or halfw <= 0:
        raise ValueError("auto_rig needs a mesh with non-zero height and width")

    # arms are the outermost lateral vertices; the torso is the central column
    lateral = [abs(p.x - cx) for p in points]
    arm_cut = 0.62 * halfw
    arm_pts = [p for p, d in zip(points, lateral) if d >= arm_cut]
    core_pts = [p for p, d in zip(points, lateral) if d < 0.5 * halfw]

    # width profile of the central column over height, to find the neck and hips
    bins = 40
    width = [0.0] * bins
    for p in core_pts:
        b = min(bins - 1, int((p.z - minz) / H * bins))
        width[b] = max(width[b], abs(p.x - cx))
    lo, hi = int(0.55 * bins), int(0.92 * bins)     # neck search window (upper body)
    neck_bin = min(range(lo, hi), key=lambda b: width[b] if width[b] > 0 else 9e9)
    neck_z = minz + (neck_bin + 0.5) / bins * H
    torso_bins = range(int(0.25 * bins), neck_bin)
    hips_bin = max(torso_bins, key=lambda b: width[b]) if len(torso_bins) else int(0.45 * bins)
    hips_z = minz + (hips_bin + 0.5) / bins * H
    chest_z = neck_z - 0.04 * H
    # the head sits above the neck, the chest below it
    if not (minz < hips_z < chest_z < neck_z < maxz):
        hips_z = minz + 0.43 * H
        chest_z = minz + 0.72 * H
        neck_z = minz + 0.76 * H

    arms = {}
    for key, sign in (("L", 1), ("R", -1)):
        side = [p for p in arm_pts if (p.x - cx) * sign > 0]
        if len(side) < 4:
            raise ValueError(f"auto_rig could not find the {SIDES[key]} arm (too few lateral vertices)")
        side.sort(key=lambda p: p.z)
        n = len(side)
        low = side[: max(2, n // 7)]
        high = side[-max(2, n // 7):]
        hand_bottom = low[0].z
        hand_c = sum((p for p in low), Vector()) / len(low)
        shoulder = sum((p for p in high), Vector()) / len(high)
        shoulder = Vector((shoulder.x, cy, shoulder.z))
        # wrist: the arm vertices just above the hand cluster, centred on the hand
        mid_band = [p for p in side if hand_bottom + 0.15 * H < p.z < hand_bottom + 0.30 * H]
        wrist = (sum(mid_band, Vector()) / len(mid_band)) if mid_band else hand_c
        elbow_band = [p for p in side if abs(p.z - (shoulder.z + wrist.z) / 2) < 0.08 * H]
        if elbow_band:
            elbow = sum(elbow_band, Vector()) / len(elbow_band)
        else:
            elbow = (shoulder + wrist) / 2
        elbow.x += sign * 0.04 * H           # elbows bulge outward
        hand_tip = Vector((hand_c.x, hand_c.y, hand_bottom + 0.06 * H))
        arms[key] = {
            "shoulder": shoulder,
            "elbow": elbow,
            "wrist": Vector((wrist.x, wrist.y, wrist.z)),
            "hand_centre": Vector((hand_c.x, hand_c.y, hand_c.z + 0.5 * (hand_c.z - hand_bottom))),
            "hand_tip": hand_tip,
            "hand_bottom": hand_bottom,
        }
    out = {"cx": cx, "cy": cy, "minz": minz, "maxz": maxz, "height": H, "halfw": halfw,
           "hips_z": hips_z, "chest_z": chest_z, "neck_z": neck_z, "arms": arms}
    if overrides:
        for k, v in overrides.items():
            if k in ("arms",):
                continue
            out[k] = float(v)
    return out


def _edit_bones_new(arm, name, head, tail, parent=None):
    eb = arm.data.edit_bones.new(name)
    eb.head = Vector(head)
    eb.tail = Vector(tail)
    eb.roll = 0.0
    if parent is not None:
        eb.parent = arm.data.edit_bones[parent]
    return eb


def _build_skeleton(arm, lm):
    cx, cy = lm["cx"], lm["cy"]
    H = lm["height"]
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        _edit_bones_new(arm, "Root", (cx, cy, lm["minz"]), (cx, cy, lm["hips_z"]))
        _edit_bones_new(arm, "Hips", (cx, cy, lm["hips_z"]), (cx, cy, lm["hips_z"] + 0.05 * H), "Root")
        mid = (lm["hips_z"] + lm["chest_z"]) / 2
        _edit_bones_new(arm, "Spine", (cx, cy, lm["hips_z"] + 0.05 * H), (cx, cy, mid), "Hips")
        _edit_bones_new(arm, "Chest", (cx, cy, mid), (cx, cy, lm["chest_z"]), "Spine")
        _edit_bones_new(arm, "Neck", (cx, cy, lm["chest_z"]), (cx, cy, lm["neck_z"]), "Chest")
        _edit_bones_new(arm, "Head", (cx, cy, lm["neck_z"]), (cx, cy, lm["maxz"]), "Neck")
        for key in ("L", "R"):
            a = lm["arms"][key]
            sh = a["shoulder"]
            chest_top = Vector((cx, cy, lm["chest_z"] - 0.05 * H))
            sname = bone_name(key, "Shoulder")
            uname = bone_name(key, "UpperArm")
            lname = bone_name(key, "LowerArm")
            hname = bone_name(key, "Hand")
            _edit_bones_new(arm, sname, chest_top, sh, "Chest")
            _edit_bones_new(arm, uname, sh, a["elbow"], "Chest")
            _edit_bones_new(arm, lname, a["elbow"], a["wrist"], uname)
            _edit_bones_new(arm, hname, a["wrist"], a["hand_centre"], lname)
            wrist = a["wrist"]
            hc = a["hand_centre"]
            hb = a["hand_bottom"]
            inward = -1.0 if key == "L" else 1.0
            # thumb: a short two-bone chain on the inner side of the hand
            tp = Vector((hc.x + inward * 0.25 * H * 0.12, hc.y, hc.z))
            td = Vector((tp.x + inward * 0.25 * H * 0.10, tp.y - 0.02 * H, hb + 0.02 * H))
            _edit_bones_new(arm, bone_name(key, "ThumbProximal"), tp, td, hname)
            _edit_bones_new(arm, bone_name(key, "ThumbDistal"), td, td + Vector((0, 0, -0.03 * H)),
                            bone_name(key, "ThumbProximal"))
            # index finger chain running down from the hand centre
            p0 = Vector((hc.x - inward * 0.02 * H, hc.y, hc.z - 0.02 * H))
            p1 = Vector((p0.x, p0.y, (p0.z + hb) / 2))
            p2 = Vector((p0.x, p0.y, hb + 0.01 * H))
            p3 = Vector((p0.x, p0.y, hb))
            _edit_bones_new(arm, bone_name(key, "IndexProximal"), p0, p1, hname)
            _edit_bones_new(arm, bone_name(key, "IndexIntermediate"), p1, p2, bone_name(key, "IndexProximal"))
            _edit_bones_new(arm, bone_name(key, "IndexDistal"), p2, p3, bone_name(key, "IndexIntermediate"))
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")


def _add_targets(arm, lm, prefix):
    """Hand IK empties at the wrists, pole empties behind the elbows, a look target."""
    coll = bpy.context.collection
    targets, poles = {}, {}
    for key in ("L", "R"):
        a = lm["arms"][key]
        e = bpy.data.objects.new(f"{prefix}hand_IK.{key}", None)
        e.empty_display_type = "PLAIN_AXES"
        e.empty_display_size = 0.05
        e.location = a["wrist"]
        coll.objects.link(e)
        targets[key] = e
        pole = bpy.data.objects.new(f"{prefix}pole_elbow.{key}", None)
        pole.empty_display_type = "PLAIN_AXES"
        pole.empty_display_size = 0.05
        pole.parent = arm
        local_elbow = a["elbow"]
        pole.location = Vector((local_elbow.x, local_elbow.y + 0.35 * lm["height"], local_elbow.z))
        coll.objects.link(pole)
        poles[key] = pole
    look = bpy.data.objects.new(f"{prefix}look_target", None)
    look.empty_display_type = "PLAIN_AXES"
    look.empty_display_size = 0.05
    look.parent = arm
    look.location = Vector((lm["cx"], lm["cy"] - 2.0, lm["neck_z"] + 0.2 * lm["height"]))
    coll.objects.link(look)
    return targets, poles, look


def _add_constraints(arm, targets, poles, look, prefix):
    pb = arm.pose.bones
    for key in ("L", "R"):
        lname = bone_name(key, "LowerArm")
        c = pb[lname].constraints.new("IK")
        c.target = targets[key]
        c.pole_target = poles[key]
        c.chain_count = 2
        c.pole_angle = math.radians(-90)
        c.use_tail = True
        c.iterations = 500
        c.use_stretch = False
    c = pb["Head"].constraints.new("DAMPED_TRACK")
    c.target = look
    c.track_axis = "TRACK_Z"   # the face is the head bone's local +Z (world -Y at rest)
    c.influence = 0.6


def _parent_mesh(mesh_obj, arm, lm):
    """Parent the mesh to the armature with automatic weights, with a fallback."""
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        method = "automatic (heat)"
    except RuntimeError:
        _weights_by_distance(mesh_obj, arm)
        method = "distance fallback"
        bpy.ops.object.select_all(action="DESELECT")
        mesh_obj.parent = arm
        mod = mesh_obj.modifiers.get("Armature") or mesh_obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
    bpy.ops.object.select_all(action="DESELECT")
    return method


def _weights_by_distance(mesh_obj, arm):
    """Fallback: weight each vertex to the nearest bones by distance to bone segments."""
    segs = {}
    for b in arm.data.bones:
        segs[b.name] = (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local)
    groups = {n: mesh_obj.vertex_groups.new(name=n) for n in segs}
    mw = mesh_obj.matrix_world
    for v in mesh_obj.data.vertices:
        p = mw @ v.co
        dists = []
        for n, (h, t) in segs.items():
            seg = t - h
            L2 = seg.length_squared or 1e-9
            u = max(0.0, min(1.0, (p - h).dot(seg) / L2))
            d = (p - (h + seg * u)).length
            dists.append((d, n))
        dists.sort()
        best = dists[:3]
        inv = [(1.0 / (d + 1e-3) ** 2, n) for d, n in best]
        total = sum(w for w, _ in inv)
        for w, n in inv:
            groups[n].add([v.index], w / total, "REPLACE")
    mesh_obj.parent = arm
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm


def _fill_unweighted(mesh_obj, arm):
    """Give any vertex with no weight the weight of its nearest bone. Returns the count."""
    segs = {b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local)
            for b in arm.data.bones}
    mw = mesh_obj.matrix_world
    fixed = 0
    for v in mesh_obj.data.vertices:
        if sum(g.weight for g in v.groups) > 0:
            continue
        p = mw @ v.co
        best, best_name = 9e9, None
        for n, (h, t) in segs.items():
            seg = t - h
            u = max(0.0, min(1.0, (p - h).dot(seg) / (seg.length_squared or 1e-9)))
            d = (p - (h + seg * u)).length
            if d < best:
                best, best_name = d, n
        group = mesh_obj.vertex_groups.get(best_name) or mesh_obj.vertex_groups.new(name=best_name)
        group.add([v.index], 1.0, "REPLACE")
        fixed += 1
    return fixed


def _merge_doubles(mesh_obj, dist=1e-5):
    """Weld duplicate vertices. Imported flat-shaded meshes have one vertex per face corner,
    which breaks the heat weight solver across the seams."""
    import bmesh  # type: ignore
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()
    return before - len(mesh_obj.data.vertices)


def _weighted_fraction(mesh_obj):
    if not mesh_obj.data.vertices:
        return 0.0
    ok = sum(1 for v in mesh_obj.data.vertices if sum(g.weight for g in v.groups) > 0)
    return ok / float(len(mesh_obj.data.vertices))


def auto_rig(mesh_obj, prefix="", landmarks=None):
    """Rig a legless monkey mesh. Returns a CharacterRig.

    mesh_obj: the imported mesh, with its transforms applied and its origin at the hips.
    prefix:   name prefix for the armature and the target empties (e.g. "mon1_").
    landmarks: optional overrides for hips_z, chest_z, neck_z, minz, maxz, cx, cy.
    """
    if mesh_obj.type != "MESH":
        raise ValueError("auto_rig needs a mesh object")
    points = _world_verts(mesh_obj)
    lm = measure_landmarks(points, landmarks)
    # move the mesh so the measured hips sit at the origin: the armature origin is the root (hips)
    shift = Vector((-lm["cx"], -lm["cy"], -lm["hips_z"]))
    mesh_obj.location += shift
    merged = _merge_doubles(mesh_obj)
    bpy.context.view_layer.update()        # refresh matrix_world before re-measuring
    shifted = None
    if landmarks:
        shifted = {}
        for k, v in landmarks.items():
            if k in ("cx", "cy"):
                shifted[k] = float(v) + shift[0 if k == "cx" else 1]
            elif k in ("hips_z", "chest_z", "neck_z", "minz", "maxz"):
                shifted[k] = float(v) + shift[2]
    lm = measure_landmarks(_world_verts(mesh_obj), shifted)
    arm_data = bpy.data.armatures.new(f"{prefix}MonkeyRig")
    arm = bpy.data.objects.new(f"{prefix}MonkeyRig", arm_data)
    bpy.context.collection.objects.link(arm)
    arm.location = (0.0, 0.0, 0.0)
    _build_skeleton(arm, lm)
    targets, poles, look = _add_targets(arm, lm, prefix)
    _add_constraints(arm, targets, poles, look, prefix)
    # pose bones default to quaternion; the motion library keys Euler angles on the spine and head
    for name in ("Spine", "Chest", "Neck", "Head"):
        arm.pose.bones[name].rotation_mode = "XYZ"
    method = _parent_mesh(mesh_obj, arm, lm)
    coverage = _weighted_fraction(mesh_obj)
    if coverage < 0.90:
        # heat weights did not cover the mesh: rebuild with distance weights
        for g in list(mesh_obj.vertex_groups):
            mesh_obj.vertex_groups.remove(g)
        for mod in list(mesh_obj.modifiers):
            mesh_obj.modifiers.remove(mod)
        _weights_by_distance(mesh_obj, arm)
        method = "distance fallback (heat weights incomplete)"
    unweighted = _fill_unweighted(mesh_obj, arm)

    # reach = root-to-wrist distance at rest; clearance = wrist height above the lowest hand point
    reach = max(
        (Vector((lm["cx"], lm["cy"], lm["hips_z"])) - lm["arms"][k]["wrist"]).length
        for k in ("L", "R")
    )
    clearance = max(0.005, min(lm["arms"][k]["wrist"].z - lm["arms"][k]["hand_bottom"] for k in ("L", "R")))
    lateral = abs(lm["arms"]["L"]["shoulder"].x - lm["cx"])
    shoulder_up = max(0.05, sum(lm["arms"][k]["shoulder"].z for k in ("L", "R")) / 2.0 - lm["hips_z"])
    arm_len = max((lm["arms"][k]["shoulder"] - lm["arms"][k]["wrist"]).length for k in ("L", "R"))
    dims = Dims(reach=reach, lateral=max(0.05, min(lateral, reach * 0.9)), clearance=clearance,
                shoulder_up=shoulder_up, arm_len=max(0.1, arm_len))
    names = {k: k for k in CENTRE_BONES}
    for side in ("L", "R"):
        for part in ARM_BONES + THUMB_BONES + FINGER_BONES:
            names[f"{side}{part}"] = bone_name(side, part)
    rig = CharacterRig(armature=arm, mesh=mesh_obj, hand_targets=targets, pole_targets=poles,
                       look_target=look, bone_names=names, dims=dims, landmarks=lm,
                       weight_method=method + (f", {unweighted} unweighted verts snapped" if unweighted else "")
                       + (f", {merged} duplicate verts welded" if merged else ""))
    return rig
