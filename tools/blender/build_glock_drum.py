#!/usr/bin/env python3
"""First-draft stylised Glock-style pistol with 50-round drum (faceted game prop).

Run:  bpyenv/bin/python tools/blender/build_glock_drum.py -- [--no-render]

All dimensions come from tools/blueprints/make_blueprints.py (mm). Each part is
an extruded side/front profile, boolean-trimmed where the blueprint shows a
second profile, then given a single flat chamfer (bevel, segments=1).

Axis map (blueprint -> Blender, metres):  X = z_bp (gun-left = -X),
Y = x_bp (muzzle +Y), Z = y_bp (up). Scale 0.001.
"""
import bpy  # must come before bmesh/mathutils in the bpy wheel
import bmesh
import importlib.util
import math
import os
import sys
import time

from mathutils import Matrix, Vector

ROOT = "/home/user/app-again"
ASSETS = os.path.join(ROOT, "assets", "glock_drum")
REND_DIR = os.path.join(ASSETS, "renders")
MODEL_DIR = os.path.join(ASSETS, "model")
os.makedirs(REND_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--no-render" not in ARGS

# ------------------------------------------------------------ blueprint data
_spec = importlib.util.spec_from_file_location(
    "make_blueprints", os.path.join(ROOT, "tools", "blueprints", "make_blueprints.py"))
BP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BP)

S = 0.001  # mm -> m

# Feed tower axis = the grip's rake (BP.RAKE_D). The drum is moved along x so its
# top-centre (y = -146 mm) lies exactly on that axis, so the tower runs straight
# down into it. The tower is built long and clipped flat at the grip bottom and
# inside the drum, so both ends are horizontal and hidden in the joints.
DRUM_TOP_Y = BP.DRUM_C[1] + BP.DRUM_R
_l_top = (DRUM_TOP_Y - BP.TOWER_TOP[1]) / BP.RAKE_D[1]
DRUM_CX = BP.TOWER_TOP[0] + _l_top * BP.RAKE_D[0]
BP.DRUM_C = (DRUM_CX, BP.DRUM_C[1])
BP.KEY_HEX = BP.regular(6, BP.KEY_R, BP.DRUM_C[0], BP.DRUM_C[1], 0.0)  # recentre key
TOWER_LEN = 65.0   # long enough to run past the drum top; clipped below
CLIP_BOTTOM_Y = -152.0  # inside the drum (drum surface >= -152.2 across the collar)
CLIP_TOP_Y = BP.TOWER_TOP[1]  # flat top flush with the grip bottom

GRIP_FRONT_B = [(-16, 2), (16, 2), (16, -102), (14, -104), (-14, -104), (-16, -102)]
FRAME_SIDE_B = [(54, 0), (180, 0), (180, -11), (175, -16)]   # starts at grip front strap
TG_OUTER_B = [(54, -16), (128, -16), (123.59, -41), (121, -44), (74, -44), (54, -38)]  # rear on grip strap
TG_INNER_B = [(60, -21), (121, -21), (118.4, -38), (60, -38)]  # ~6 mm wall all round
BEAVERTAIL_B = [(-10, 0), (13, 0), (13, -6), (-10, -7)]  # 7 mm thick at the tip


def frame_side_b():
    pts = list(FRAME_SIDE_B)
    for x0 in reversed(BP.RAIL_NOTCH_X):
        x1 = x0 + BP.RAIL_NOTCH_W
        pts += [(x1, -16), (x1, -16 + BP.RAIL_NOTCH_D), (x0, -16 + BP.RAIL_NOTCH_D), (x0, -16)]
    pts.append((54, -16))
    return pts


def P(x, y, z):
    """Blueprint mm (x muzzle, y up, z lateral) -> Blender metres (X=z, Y=x, Z=y)."""
    return (z * S, x * S, y * S)


def f_side(a, b, t):   # profile (x, y), extruded along blueprint z
    return P(a, b, t)


def f_front(a, b, t):  # profile (z, y), extruded along blueprint x
    return P(t, b, a)


def tower_at(l, s):
    return (BP.TOWER_TOP[0] + l * BP.RAKE_D[0] + s * BP.RAKE_N[0],
            BP.TOWER_TOP[1] + l * BP.RAKE_D[1] + s * BP.RAKE_N[1])


TOWER_SIDE = [tower_at(0, BP.TOWER_DEPTH / 2), tower_at(TOWER_LEN, BP.TOWER_DEPTH / 2),
              tower_at(TOWER_LEN, -BP.TOWER_DEPTH / 2), tower_at(0, -BP.TOWER_DEPTH / 2)]
COLLAR_SIDE = [tower_at(BP.COLLAR_START, 17), tower_at(TOWER_LEN - 2, 17),
               tower_at(TOWER_LEN, 15), tower_at(TOWER_LEN, -15),
               tower_at(TOWER_LEN - 2, -17), tower_at(BP.COLLAR_START, -17)]

# ------------------------------------------------------------ materials
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexcol(h):
    return tuple(srgb_to_lin(int(h[i:i + 2], 16) / 255.0) for i in (1, 3, 5)) + (1.0,)


def set_input(node, name, value):
    try:
        node.inputs[name].default_value = value
    except KeyError:
        print("  !! Principled input missing:", name, [i.name for i in node.inputs])


def make_mat(name, base, metal, rough, alpha=1.0, transmission=0.0, spec=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    set_input(bsdf, "Base Color", hexcol(base))
    set_input(bsdf, "Metallic", metal)
    set_input(bsdf, "Roughness", rough)
    if spec is not None:  # matte polymer: low specular so rough sheen does not wash out
        set_input(bsdf, "Specular IOR Level", spec)
    if alpha < 1.0:
        set_input(bsdf, "Alpha", alpha)
    if transmission > 0:
        set_input(bsdf, "Transmission Weight", transmission)
    return m


def build_materials():
    return {
        "nitride": make_mat("Nitride_Slide", "#24272B", 0.85, 0.38),
        "polymer": make_mat("Polymer_Black", "#1C1C1E", 0.0, 0.62, spec=0.3),
        "drum": make_mat("Polymer_Matte", "#161618", 0.0, 0.70, spec=0.3),
        "key": make_mat("Winding_Key", "#2E3136", 0.6, 0.45),
        "glass": make_mat("Drum_Window_Smoke", "#3A3F45", 0.0, 0.15, alpha=0.8, transmission=0.6),
        "bore": make_mat("Bore_Dark", "#0B0B0C", 0.0, 0.7),
        "floor": make_mat("Floor", "#1A1C1F", 0.0, 0.8),
    }


# ------------------------------------------------------------ mesh helpers
COLL = None


def add_prism(bm, pts, f, t0, t1):
    n = len(pts)
    r0 = [bm.verts.new(f(a, b, t0)) for a, b in pts]
    r1 = [bm.verts.new(f(a, b, t1)) for a, b in pts]
    bm.faces.new(r0[::-1])
    bm.faces.new(r1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))


def add_ring(bm, outer, inner, f, t0, t1):
    """Annulus prism (equal point counts), used for the bored barrel face."""
    n = len(outer)
    o0 = [bm.verts.new(f(a, b, t0)) for a, b in outer]
    o1 = [bm.verts.new(f(a, b, t1)) for a, b in outer]
    i0 = [bm.verts.new(f(a, b, t0)) for a, b in inner]
    i1 = [bm.verts.new(f(a, b, t1)) for a, b in inner]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((o0[i], o0[j], o1[j], o1[i]))
        bm.faces.new((i0[i], i0[j], i1[j], i1[i]))
        bm.faces.new((o0[i], o0[j], i0[j], i0[i]))
        bm.faces.new((o1[i], o1[j], i1[j], i1[i]))


def solid(name, specs):
    """Raw extruded object from (profile, to3d, t0, t1) specs; finalised later."""
    bm = bmesh.new()
    for pts, f, t0, t1 in specs:
        add_prism(bm, pts, f, t0, t1)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    return ob


def bevel_bm(bm, w, angle_deg=30.0):
    coords = [v.co for v in bm.verts]
    ext = min(max(c[i] for c in coords) - min(c[i] for c in coords) for i in range(3))
    off = min(w, 0.35 * ext)
    limit = math.radians(angle_deg)
    # Only bevel creased edges (dihedral above the limit): flat coplanar splits
    # and the 22.5 deg facet seams of the drum stay sharp.
    sharp = [e for e in bm.edges if e.calc_face_angle(0.0) > limit]
    if not sharp:
        return
    bmesh.ops.bevel(bm, geom=sharp, offset=off, offset_type='OFFSET',
                    segments=1, profile=0.5, affect='EDGES', clamp_overlap=True)


def finalize(ob, mat, w=0.0):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if w > 0:
        try:
            bevel_bm(bm, w)
        except RuntimeError as exc:
            print("  !! bevel failed on", ob.name, exc)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.use_smooth = False


def fix_normals(obj):
    """Raw extrusions can have inward faces; an inverted cutter cuts nothing."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()


def bool_op(ob, cutter, op):
    """Apply a boolean (EXACT) to ob using cutter, keep ob's name and material slot."""
    fix_normals(ob)
    fix_normals(cutter)
    mat = ob.data.materials[0] if ob.data.materials else None
    m = ob.modifiers.new("bool", 'BOOLEAN')
    m.object = cutter
    m.operation = op
    m.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    new_me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(m)
    old = ob.data
    ob.data = new_me
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cutter, do_unlink=True)
    if mat:
        ob.data.materials.clear()
        ob.data.materials.append(mat)


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


# ------------------------------------------------------------ parts
def build_parts(M):
    parts = {}

    # Slide: side profile trimmed by the front profile (top chamfers), then
    # ejection port inset, serration grooves and blind bore.
    slide = solid("Slide", [(BP.SLIDE_SIDE, f_side, -BP.SLIDE_HALF_W, BP.SLIDE_HALF_W)])
    trim = solid("c_slide_trim", [(BP.SLIDE_FRONT, f_front, 0.0, 186.0)])
    bool_op(slide, trim, 'INTERSECT')
    eject = solid("c_eject", [(BP.EJECT_PORT_SIDE, f_side, 11.25, 14.0)])
    bool_op(slide, eject, 'DIFFERENCE')
    serr_specs = []
    for x in BP.SERR_REAR_X + BP.SERR_FRONT_X:
        box = [(x - 0.8, 24.0), (x + 0.8, 24.0), (x + 0.8, 28.5), (x - 0.8, 28.5)]
        serr_specs.append((box, f_side, 9.0, 14.0))
        serr_specs.append((box, f_side, -14.0, -9.0))
    serr = solid("c_serr", serr_specs)
    bool_op(slide, serr, 'DIFFERENCE')
    bore_pts = BP.regular(8, BP.BORE_R, 0.0, BP.MUZZLE_Y)
    bore = solid("c_bore", [(bore_pts, f_front, 183.0, 190.0)])
    bool_op(slide, bore, 'DIFFERENCE')
    finalize(slide, M["nitride"], 2.0)
    parts["Slide"] = slide

    # Rear sight: side profile with the front-view notch from the rear profile.
    rs = solid("RearSight", [(BP.REAR_SIGHT_SIDE, f_side, -10.0, 10.0)])
    rs_r = solid("c_rs_rear", [(BP.REAR_SIGHT_REAR, f_front, 6.0, 22.0)])
    bool_op(rs, rs_r, 'INTERSECT')
    finalize(rs, M["nitride"], 0.4)
    parts["RearSight"] = rs

    fs = solid("FrontSight", [(BP.FRONT_SIGHT_SIDE, f_side, -2.0, 2.0)])
    finalize(fs, M["nitride"], 0.4)
    parts["FrontSight"] = fs

    # Barrel face: octagon ring (bore 8-gon, outer 8-gon), proud of the slide nose.
    bm = bmesh.new()
    outer = BP.regular(8, BP.MUZZLE_FACE_R, 0.0, BP.MUZZLE_Y)
    inner = BP.regular(8, BP.BORE_R, 0.0, BP.MUZZLE_Y)
    add_ring(bm, outer, inner, f_front, 184.5, 187.0)
    me = bpy.data.meshes.new("Barrel_Face")
    bm.to_mesh(me)
    bm.free()
    face = bpy.data.objects.new("Barrel_Face", me)
    COLL.objects.link(face)
    finalize(face, M["bore"], 0.3)
    parts["Barrel_Face"] = face

    # Frame / dust cover: side profile (with rail notches) trimmed by front profile.
    fr = solid("Frame", [(frame_side_b(), f_side, -14.5, 14.5)])
    fr_t = solid("c_frame_trim", [(BP.FRAME_FRONT, f_front, 50.0, 185.0)])
    bool_op(fr, fr_t, 'INTERSECT')
    finalize(fr, M["polymer"], 1.2)
    parts["Frame"] = fr

    # Trigger guard: real through-hole (outer minus inner opening).
    tg = solid("TriggerGuard", [(TG_OUTER_B, f_side, -BP.TG_HALF_W, BP.TG_HALF_W)])
    tg_h = solid("c_tg_hole", [(TG_INNER_B, f_side, -5.0, 5.0)])
    bool_op(tg, tg_h, 'DIFFERENCE')
    finalize(tg, M["polymer"], 0.8)
    parts["TriggerGuard"] = tg

    tr = solid("Trigger", [(BP.trigger_pts(), f_side, -BP.TRIGGER_HALF_W, BP.TRIGGER_HALF_W)])
    finalize(tr, M["polymer"], 0.6)
    parts["Trigger"] = tr

    # Grip: 22 degree rake from the side profile, trimmed by the front profile.
    gr = solid("Grip", [(BP.GRIP_SIDE, f_side, -BP.GRIP_HALF_W, BP.GRIP_HALF_W)])
    gr_t = solid("c_grip_front", [(GRIP_FRONT_B, f_front, -30.0, 60.0)])
    bool_op(gr, gr_t, 'INTERSECT')
    finalize(gr, M["polymer"], 2.0)
    parts["Grip"] = gr

    bt = solid("Beavertail", [(BEAVERTAIL_B, f_side, -BP.GRIP_HALF_W, BP.GRIP_HALF_W)])
    finalize(bt, M["polymer"], 0.6)
    parts["Beavertail"] = bt

    lip = solid("MagWellLip", [(BP.GRIP_LIP, f_side, -16.5, 16.5)])
    finalize(lip, M["polymer"], 0.6)
    parts["MagWellLip"] = lip

    rel = solid("MagRelease", [(BP.MAG_RELEASE, f_side, -17.5, -15.5)])
    finalize(rel, M["nitride"], 0.2)
    parts["MagRelease"] = rel

    stop = solid("SlideStop", [([(60, -3), (80, -3), (80, 0.5), (60, 0.5)], f_side, -15.5, -13.0)])
    finalize(stop, M["nitride"], 0.3)
    parts["SlideStop"] = stop

    clip_box = [(-60, CLIP_BOTTOM_Y), (60, CLIP_BOTTOM_Y), (60, CLIP_TOP_Y), (-60, CLIP_TOP_Y)]
    tower = solid("FeedTower", [(TOWER_SIDE, f_side, -BP.TOWER_HALF_W, BP.TOWER_HALF_W)])
    tower_clip = solid("c_tower_clip", [(clip_box, f_side, -30.0, 30.0)])
    bool_op(tower, tower_clip, 'INTERSECT')
    finalize(tower, M["drum"], 1.0)
    parts["FeedTower"] = tower

    collar = solid("Collar", [(COLLAR_SIDE, f_side, -14.0, 14.0)])
    collar_clip = solid("c_collar_clip", [(clip_box, f_side, -30.0, 30.0)])
    bool_op(collar, collar_clip, 'INTERSECT')
    finalize(collar, M["drum"], 1.0)
    parts["Collar"] = collar

    # Drum: 16-gon prism, 70 mm thick, window recess cut into the left face.
    drum = solid("Drum", [(BP.regular(BP.DRUM_SIDES, BP.DRUM_R, BP.DRUM_C[0], BP.DRUM_C[1]),
                           f_side, -BP.DRUM_HALF_T, BP.DRUM_HALF_T)])
    win_cut = solid("c_window", [(BP.window_pts(), f_side, -35.5, -33.5)])
    bool_op(drum, win_cut, 'DIFFERENCE')
    finalize(drum, M["drum"], 2.0)
    parts["Drum"] = drum

    lugs = solid("Drum_Lugs", [(BP.lug_pts(d), f_side, -BP.LUG_HALF_T, BP.LUG_HALF_T)
                               for d in BP.LUG_ANGLES])
    finalize(lugs, M["drum"], 0.8)
    parts["Drum_Lugs"] = lugs

    ribs = solid("Drum_Ribs", [(BP.rib_pts(d), f_side, -36.0, -35.0) for d in BP.RIB_ANGLES])
    finalize(ribs, M["drum"], 0.3)
    parts["Drum_Ribs"] = ribs

    glass = solid("Drum_Window", [(BP.window_pts(), f_side, -35.0, -33.5)])
    finalize(glass, M["glass"], 0.0)
    parts["Drum_Window"] = glass

    key = solid("WindingKey", [(BP.KEY_HEX, f_side, BP.KEY_Z0, BP.KEY_Z1)])
    finalize(key, M["key"], 0.4)
    parts["WindingKey"] = key

    return parts


# ------------------------------------------------------------ checks
def check_mesh(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    nonman = sum(1 for e in bm.edges if not e.is_manifold)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    bm.free()
    return nonman, loose


# ------------------------------------------------------------ scene / render
def world_corners(objs):
    pts = []
    for ob in objs:
        pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return pts


def make_camera(name, persp):
    cd = bpy.data.cameras.new(name)
    cd.type = 'PERSP' if persp else 'ORTHO'
    cd.lens = 35.0
    cd.clip_start = 0.005
    cd.clip_end = 20.0
    co = bpy.data.objects.new(name, cd)
    COLL.objects.link(co)
    return co


def aim_quat(view_dir):
    """Camera rotation looking along view_dir with world +Z as image up
    (world +Y for straight top/bottom views)."""
    v = Vector(view_dir).normalized()
    back = -v                                   # camera local +Z
    up_w = Vector((0, 1, 0)) if abs(v.z) > 0.99 else Vector((0, 0, 1))
    right = up_w.cross(back).normalized()       # camera local +X
    up = back.cross(right).normalized()         # camera local +Y
    return Matrix((right, up, back)).transposed().to_quaternion()


def place_camera(cam, corners, ctr, view_dir, persp):
    v = Vector(view_dir).normalized()
    rot = aim_quat(v)
    dist = 1.0
    if persp:
        R = max((c - ctr).length for c in corners)
        dist = R / math.sin(math.radians(17.5)) * 0.95  # 35 mm lens, vertical half-fov
    loc = ctr - v * dist
    if not persp:
        # Fit the world bbox to the frame with an 8% margin each side (content
        # takes 84% of the width), then pan the camera so the box is centred.
        inv = (Matrix.Translation(loc) @ rot.to_matrix().to_4x4()).inverted()
        cam_pts = [inv @ c for c in corners]
        xs = [p.x for p in cam_pts]
        ys = [p.y for p in cam_pts]
        w = max(xs) - min(xs)
        h = max(ys) - min(ys)
        cam.data.ortho_scale = max(w / 0.84, h * 16.0 / (9.0 * 0.84))
        cx = (max(xs) + min(xs)) / 2.0
        cy = (max(ys) + min(ys)) / 2.0
        loc = loc + rot.to_matrix() @ Vector((cx, cy, 0.0))
    cam.location = loc
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = rot


def main():
    global COLL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    COLL = bpy.context.scene.collection
    M = build_materials()
    t0 = time.time()
    parts = build_parts(M)

    # Root empty at the grip/tower junction (blueprint (2, -104, 0) mm).
    root = bpy.data.objects.new("GlockDrum_Root", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.02
    root.location = P(BP.TOWER_TOP[0], BP.TOWER_TOP[1], 0.0)
    COLL.objects.link(root)
    bpy.context.view_layer.update()  # root matrix must be live before the parent inverse
    for ob in parts.values():
        ob.parent = root
        ob.matrix_parent_inverse = root.matrix_world.inverted()
        ob.data.name = ob.name  # boolean results leave ".00N" mesh names behind

    print("--- object -> material (verify)")
    for ob in parts.values():
        mats = [m.name if m else "NONE" for m in ob.data.materials]
        print(f"  {ob.name:14s} -> {', '.join(mats)}")

    print("--- per-part checks (tri, non-manifold edges, loose verts)")
    total_tri = 0
    total_nonman = 0
    for name, ob in parts.items():
        tc = tri_count(ob)
        nm, lv = check_mesh(ob)
        total_tri += tc
        total_nonman += nm
        print(f"{name:14s} tris={tc:5d} nonmanifold={nm} loose={lv}")
    print(f"TOTAL triangles = {total_tri}  (budget 8000)")
    print(f"TOTAL non-manifold edges = {total_nonman}  (must be 0)")
    print(f"build time {time.time() - t0:.1f}s")

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODEL_DIR, "glock_drum.blend"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(MODEL_DIR, "glock_drum.glb"),
                              export_format='GLB',
                              export_draco_mesh_compression_enable=False,
                              export_apply=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(MODEL_DIR, "glock_drum.fbx"),
                             apply_scale_options='FBX_SCALE_ALL',
                             axis_forward='-Z', axis_up='Y', use_mesh_modifiers=True)
    print("exported glb/fbx/blend to", MODEL_DIR)

    if not DO_RENDER:
        return
    render_views(parts, M)


def render_views(parts, M):
    scene = bpy.context.scene
    objs = list(parts.values())
    bpy.context.view_layer.update()  # parented children need fresh matrix_world
    corners = world_corners(objs)
    mn = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    mx = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    ctr = (mn + mx) / 2.0

    # Floor, a dark matte plane just under the lowest point.
    bm = bmesh.new()
    s = 2.0
    zf = mn.z - 0.002
    vs = [bm.verts.new((x, y, zf)) for x, y in ((-s, -s), (s, -s), (s, s), (-s, s))]
    bm.faces.new(vs)
    fme = bpy.data.meshes.new("Floor")
    bm.to_mesh(fme)
    bm.free()
    floor = bpy.data.objects.new("Floor", fme)
    COLL.objects.link(floor)
    floor.data.materials.append(M["floor"])
    floor.hide_render = False

    # Neutral grey world.
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    set_input(bg, "Color", hexcol("#2A2D31"))
    set_input(bg, "Strength", 0.35)

    # Softbox product rig. Near-black polymer (albedo ~0.01) shows its shape
    # through broad specular reflections, so the sources are large and placed
    # at different angles: each flat facet catches a different brightness,
    # which is what makes the faceted style read. Watts are absolute.
    def area(name, energy, size, offset, color):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.shape = 'RECTANGLE'
        ld.size = size
        ld.size_y = size * 0.6
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        COLL.objects.link(lo)
        lo.location = ctr + Vector(offset)
        lo.rotation_mode = 'QUATERNION'
        lo.rotation_quaternion = (ctr - lo.location).to_track_quat('-Z', 'Y')
    area("Key",     20.0, 0.70, ( 0.55, -0.45,  0.50), (1.0, 0.96, 0.92))
    area("Key_L",   12.0, 0.70, (-0.55, -0.40,  0.45), (1.0, 0.97, 0.94))
    area("Fill",     5.0, 0.90, ( 0.00, -0.80, -0.10), (0.92, 0.96, 1.0))
    area("Top",     12.0, 1.00, ( 0.00,  0.00,  0.80), (1.0, 1.0, 1.0))
    area("Rim",     30.0, 0.40, ( 0.10,  0.75,  0.35), (0.85, 0.93, 1.0))
    area("Rim_Low",  8.0, 0.50, ( 0.60,  0.40, -0.45), (0.85, 0.93, 1.0))
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
        scene.view_settings.exposure = 0.0
    except TypeError as exc:
        print("colour management setup failed, continuing:", exc)

    cyc = scene.cycles
    scene.render.engine = 'CYCLES'
    cyc.device = 'CPU'
    cyc.samples = 48
    try:
        cyc.use_denoising = True
        cyc.denoiser = 'OPENIMAGEDENOISE'
    except (AttributeError, TypeError) as exc:
        print("denoiser setup failed, continuing without:", exc)
        cyc.use_denoising = False
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'

    views = {
        "left": ((1, 0, 0), False),
        "right": ((-1, 0, 0), False),
        "front": ((0, -1, 0), False),
        "rear": ((0, 1, 0), False),
        "top": ((0, 0, -1), False),
        "bottom": ((0, 0, 1), False),
        "three_quarter_front_left": ((0.6, -0.7, -0.45), True),
        "three_quarter_rear_right": ((-0.7, 0.6, -0.45), True),
    }
    cam = make_camera("Cam", False)
    scene.camera = cam
    only = [v for v in os.environ.get("GLOCK_VIEWS", "").split(",") if v]
    for name, (vdir, persp) in views.items():
        if only and name not in only:
            continue
        cam.data.type = 'PERSP' if persp else 'ORTHO'
        place_camera(cam, corners, ctr, vdir, persp)
        floor.hide_render = (not persp) or (name == "bottom")  # no floor in ortho shots
        scene.render.filepath = os.path.join(REND_DIR, name + ".png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"rendered {name} in {time.time() - t:.1f}s")


if __name__ == "__main__":
    main()
