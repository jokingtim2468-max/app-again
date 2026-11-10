"""Original procedural tactical soldier, rigged, posed holding the AR15_Carbine at ready.
Character faces -Y, +Z up, 1.80 m tall. Character right = -X.
Run: blender -b --python build_soldier.py -- <out_dir>
"""
import bpy, bmesh, sys, os, math, mathutils
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
from mlib import material, box, cyl, sph, loft, tris, R
import build_ar15
import numpy as np

V = mathutils.Vector


def camo_image(path, size=512, seed=7):
    """Generate an original multi-tone woodland/arid camo pattern."""
    rng = np.random.default_rng(seed)

    def noise(scale):
        n = rng.random((size // scale + 2, size // scale + 2))
        img = np.kron(n, np.ones((scale, scale)))[:size, :size]
        # cheap blur for blob shapes
        for _ in range(3):
            img = (img + np.roll(img, scale // 3, 0) + np.roll(img, scale // 3, 1) + np.roll(img, -scale // 3, 0)) / 4
        return img

    base = np.zeros((size, size, 3))
    cols = [(0.55, 0.47, 0.34), (0.38, 0.36, 0.26), (0.27, 0.25, 0.18), (0.17, 0.15, 0.11)]
    base[:] = cols[0]
    for i, (sc, th) in enumerate([(48, 0.52), (32, 0.56), (16, 0.6)]):
        m = noise(sc) > th
        base[m] = cols[i + 1]
    img = bpy.data.images.new("Camo", size, size)
    px = np.ones((size, size, 4))
    px[..., :3] = base ** 2.2  # to linear
    img.pixels = px.ravel()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    return img


# ---- skeleton (A-pose) -------------------------------------------------------
BONES = [  # name, head, tail, parent
    ("hips", (0, 0, 0.94), (0, 0, 1.10), None),
    ("spine", (0, 0, 1.10), (0, 0, 1.30), "hips"),
    ("chest", (0, 0, 1.30), (0, 0, 1.47), "spine"),
    ("neck", (0, 0.01, 1.47), (0, 0.0, 1.57), "chest"),
    ("head", (0, 0.0, 1.57), (0, 0.0, 1.80), "neck"),
]
for s, sx in (("L", 1), ("R", -1)):
    BONES += [
        (f"shoulder.{s}", (sx * 0.03, 0, 1.43), (sx * 0.18, 0, 1.43), "chest"),
        (f"upper_arm.{s}", (sx * 0.18, 0, 1.43), (sx * 0.33, 0.01, 1.17), f"shoulder.{s}"),
        (f"forearm.{s}", (sx * 0.33, 0.01, 1.17), (sx * 0.44, -0.02, 0.93), f"upper_arm.{s}"),
        (f"hand.{s}", (sx * 0.44, -0.02, 0.93), (sx * 0.48, -0.035, 0.84), f"forearm.{s}"),
        (f"thigh.{s}", (sx * 0.10, 0, 0.95), (sx * 0.11, -0.01, 0.52), "hips"),
        (f"shin.{s}", (sx * 0.11, -0.01, 0.52), (sx * 0.11, 0.02, 0.10), f"thigh.{s}"),
        (f"foot.{s}", (sx * 0.11, 0.02, 0.10), (sx * 0.11, -0.12, 0.03), f"shin.{s}"),
    ]

# skin graph: vertex -> (pos, (rx, ry))
SK = {
    "pelvis": ((0, 0.01, 0.97), (0.175, 0.125)),
    "waist": ((0, 0.0, 1.10), (0.16, 0.115)),
    "chest": ((0, -0.005, 1.28), (0.18, 0.12)),
    "upchest": ((0, 0, 1.40), (0.17, 0.11)),
    "neck": ((0, 0.01, 1.50), (0.058, 0.06)),
    "head1": ((0, 0.0, 1.59), (0.08, 0.092)),
    "head2": ((0, 0.0, 1.68), (0.088, 0.1)),
    "headtop": ((0, 0.01, 1.765), (0.05, 0.055)),
}
EDGES = [("pelvis", "waist"), ("waist", "chest"), ("chest", "upchest"), ("upchest", "neck"),
         ("neck", "head1"), ("head1", "head2"), ("head2", "headtop")]
for s, sx in (("L", 1), ("R", -1)):
    SK.update({
        f"sh{s}": ((sx * 0.19, 0, 1.42), (0.075, 0.075)),
        f"el{s}": ((sx * 0.33, 0.01, 1.17), (0.058, 0.058)),
        f"wr{s}": ((sx * 0.44, -0.02, 0.93), (0.04, 0.035)),
        f"ha{s}": ((sx * 0.485, -0.035, 0.83), (0.032, 0.05)),
        f"hp{s}": ((sx * 0.10, 0.0, 0.92), (0.11, 0.11)),
        f"kn{s}": ((sx * 0.11, -0.01, 0.52), (0.072, 0.072)),
        f"an{s}": ((sx * 0.11, 0.02, 0.12), (0.058, 0.058)),
        f"to{s}": ((sx * 0.11, -0.12, 0.05), (0.045, 0.04)),
    })
    EDGES += [("upchest", f"sh{s}"), (f"sh{s}", f"el{s}"), (f"el{s}", f"wr{s}"), (f"wr{s}", f"ha{s}"),
              ("pelvis", f"hp{s}"), (f"hp{s}", f"kn{s}"), (f"kn{s}", f"an{s}"), (f"an{s}", f"to{s}")]


def make_body():
    names = list(SK)
    me = bpy.data.meshes.new("Body")
    me.from_pydata([SK[n][0] for n in names], [(names.index(a), names.index(b)) for a, b in EDGES], [])
    o = bpy.data.objects.new("Body", me)
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("skin", "SKIN")
    for i, n in enumerate(names):
        sv = me.skin_vertices[0].data[i]
        sv.radius = SK[n][1]
        sv.use_root = n == "pelvis"
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = 2
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def make_armature():
    ad = bpy.data.armatures.new("SoldierRig")
    arm = bpy.data.objects.new("SoldierRig", ad)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, h, t, p in BONES:
        b = ad.edit_bones.new(n)
        b.head, b.tail = h, t
        if p:
            b.parent = ad.edit_bones[p]
            b.use_connect = (V(ad.edit_bones[p].tail) - V(h)).length < 1e-4
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def capsphere(name, r, loc, scale, cut, mat, seg=24, rings=14):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < cut * r], context="VERTS")
    # thicken rim by extruding boundary inward slightly
    edges = [e for e in bm.edges if e.is_boundary]
    ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
    for v in [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.z -= r * 0.04
        v.co.x *= 0.97
        v.co.y *= 0.97
    for v in bm.verts:
        v.co = V((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    me.materials.append(mat)
    return o


def ring(name, rx, ry, h, z, mat, thick=0.012, seg=24, yoff=0.0):
    bm = bmesh.new()
    rings = []
    for zz, k in ((z - h / 2, 1), (z + h / 2, 1), (z + h / 2, 0), (z - h / 2, 0)):
        rr = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            f = 1 + thick / rx * k
            rr.append(bm.verts.new((math.cos(a) * rx * f, math.sin(a) * ry * f + yoff, zz)))
        rings.append(rr)
    for a, b in zip(rings, rings[1:] + rings[:1]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def build(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camo = material("Uniform_Camo", (0.4, 0.37, 0.27), 0.85, image=camo_image(os.path.join(out, "Camo.png")))
    gear = material("Gear_Coyote", (0.36, 0.28, 0.18), 0.8)
    gear2 = material("Gear_Ranger", (0.22, 0.24, 0.16), 0.8)
    glove = material("Gloves_Black", (0.03, 0.03, 0.03), 0.7)
    bala = material("Balaclava", (0.05, 0.05, 0.045), 0.9)
    boot = material("Boots_Tan", (0.5, 0.4, 0.27), 0.75)
    sole = material("Boot_Sole", (0.04, 0.035, 0.03), 0.9)
    helm = material("Helmet_Coyote", (0.33, 0.27, 0.18), 0.65)
    blk = material("Gear_Black", (0.02, 0.02, 0.02), 0.5, 0.3)
    lens = material("Lens_Amber", (0.6, 0.35, 0.05), 0.1, 0.2)

    body = make_body()
    body.data.materials.append(camo)
    arm = make_armature()

    # weights
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    print("SOLDIER_VGROUPS", len(body.vertex_groups))

    # gloves / balaclava by dominant bone weight
    for m in (glove, bala):
        body.data.materials.append(m)
    gi = {g.index: g.name for g in body.vertex_groups}
    dom = []
    for v in body.data.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        dom.append(gi.get(best.group, "") if best else "")
    for p in body.data.polygons:
        names = [dom[i] for i in p.vertices]
        if all(n.startswith("hand") for n in names):
            p.material_index = 1
        elif all(n in ("head", "neck") for n in names) and p.center.z > 1.5:
            p.material_index = 2

    G = []  # (obj, bone)

    def g(o, bone):
        G.append((o, bone))
        return o

    # --- helmet & head gear
    g(capsphere("helmet", 0.118, (0, 0.008, 1.672), (1.0, 1.1, 0.95), -0.05, helm), "head")
    for sx in (1, -1):
        g(box("helm_rail", (0.012, 0.11, 0.022), (sx * 0.112, 0.01, 1.675), (0, 0, 0), mat=blk, bev=0.002), "head")
        g(cyl("earcup", 0.045, 0.04, (sx * 0.095, 0.005, 1.6), (0, 90, 0), mat=blk, seg=16, bev=0.004), "head")
        g(box("headband", (0.01, 0.03, 0.08), (sx * 0.1, 0.005, 1.66), mat=blk), "head")
    g(box("nvg_shroud", (0.045, 0.02, 0.04), (0, -0.124, 1.70), (12, 0, 0), mat=blk), "head")
    g(box("nvg_mount", (0.05, 0.05, 0.03), (0, -0.155, 1.715), (40, 0, 0), mat=blk), "head")
    for sx in (1, -1):  # binocular NVG flipped up
        g(cyl("nvg_tube", 0.019, 0.075, (sx * 0.032, -0.165, 1.75), (-55, 0, 0), mat=blk, seg=14, bev=0.002), "head")
    g(box("counterweight", (0.09, 0.04, 0.05), (0, 0.13, 1.64), (-15, 0, 0), mat=gear2), "head")
    g(box("strobe", (0.02, 0.02, 0.03), (0, 0.06, 1.79), mat=blk), "head")
    g(box("glasses", (0.15, 0.02, 0.034), (0, -0.096, 1.645), mat=lens, bev=0.006), "head")
    g(cyl("mic_boom", 0.004, 0.09, (-0.07, -0.06, 1.57), (90, 0, -40), mat=blk, seg=6), "head")

    # --- plate carrier
    g(box("plate_front", (0.29, 0.055, 0.33), (0, -0.115, 1.27), (-4, 0, 0), mat=gear, bev=0.01, seg=2), "chest")
    g(box("plate_back", (0.29, 0.05, 0.34), (0, 0.11, 1.28), (4, 0, 0), mat=gear, bev=0.01, seg=2), "chest")
    g(ring("cummerbund", 0.168, 0.12, 0.15, 1.17, gear, thick=0.018), "spine")
    for sx in (1, -1):
        g(box("strap", (0.06, 0.25, 0.025), (sx * 0.1, 0.0, 1.455), (0, sx * 10, 0), mat=gear, bev=0.004), "chest")
    for i, x in enumerate((-0.085, 0, 0.085)):
        g(box("mag_pouch", (0.075, 0.05, 0.13), (x, -0.165, 1.185), mat=gear, bev=0.006, seg=2), "chest")
        g(box("pouch_flap", (0.06, 0.012, 0.03), (x, -0.193, 1.23), mat=gear2, bev=0.003), "chest")
        g(box("mag_top", (0.062, 0.022, 0.03), (x, -0.165, 1.262), mat=blk, bev=0.003), "chest")
    g(box("admin_pouch", (0.2, 0.035, 0.08), (0, -0.155, 1.34), mat=gear, bev=0.006), "chest")
    g(box("patch", (0.06, 0.004, 0.035), (0.05, -0.175, 1.36), mat=gear2, bev=0), "chest")
    g(box("radio_pouch", (0.07, 0.055, 0.16), (0.175, 0.07, 1.22), mat=gear, bev=0.006), "chest")
    g(cyl("antenna", 0.0045, 0.36, (0.18, 0.08, 1.48), (-6, 0, 0), mat=blk, seg=6), "chest")
    g(box("tq_pouch", (0.05, 0.04, 0.11), (-0.17, -0.06, 1.2), mat=gear2, bev=0.005), "chest")
    g(box("hydration", (0.24, 0.06, 0.3), (0, 0.17, 1.26), (4, 0, 0), mat=gear2, bev=0.015, seg=2), "chest")

    # --- belt & lower body
    g(ring("belt", 0.17, 0.125, 0.055, 0.985, gear2, thick=0.016, yoff=0.005), "hips")
    g(box("buckle", (0.05, 0.012, 0.04), (0, -0.135, 0.985), mat=blk, bev=0.002), "hips")
    g(box("dump_pouch", (0.17, 0.06, 0.08), (0.02, -0.165, 0.935), mat=gear, bev=0.012, seg=2), "hips")
    g(box("belt_pouch_L", (0.06, 0.05, 0.09), (0.17, -0.04, 0.97), mat=gear, bev=0.006), "hips")
    g(box("belt_pouch_back", (0.12, 0.05, 0.08), (0, 0.15, 0.97), mat=gear, bev=0.006), "hips")
    g(box("holster", (0.05, 0.1, 0.17), (-0.19, 0.0, 0.79), (0, 6, 0), mat=gear2, bev=0.008), "thigh.R")
    g(box("pistol_grip", (0.03, 0.035, 0.07), (-0.19, 0.04, 0.89), (-15, 0, 0), mat=blk, bev=0.004), "thigh.R")
    g(box("leg_strap", (0.18, 0.2, 0.02), (-0.13, 0.0, 0.72), mat=blk, bev=0.004), "thigh.R")
    g(box("thigh_pouch", (0.05, 0.11, 0.13), (0.19, -0.005, 0.74), mat=gear, bev=0.008), "thigh.L")
    for s, sx in (("L", 1), ("R", -1)):
        g(box("cargo", (0.035, 0.12, 0.15), (sx * 0.175, -0.01, 0.62), mat=camo, bev=0.008), f"thigh.{s}")
        g(sph("kneepad", 0.06, (sx * 0.11, -0.065, 0.5), (1.15, 0.6, 1.35), mat=gear2, seg=14, rings=8), f"shin.{s}")
        g(box("boot", (0.115, 0.27, 0.1), (sx * 0.11, -0.045, 0.055), mat=boot, bev=0.025, seg=2), f"foot.{s}")
        g(box("sole", (0.12, 0.28, 0.025), (sx * 0.11, -0.045, 0.0125), mat=sole, bev=0.006), f"foot.{s}")
        g(cyl("boot_shaft", 0.064, 0.17, (sx * 0.11, 0.02, 0.17), mat=boot, seg=16, bev=0.006), f"shin.{s}")
        g(box("laces", (0.05, 0.1, 0.02), (sx * 0.11, -0.11, 0.1), (25, 0, 0), mat=sole, bev=0.003), f"foot.{s}")
        g(sph("elbowpad", 0.045, (sx * 0.335, 0.035, 1.17), (1, 0.8, 1.2), mat=gear2, seg=12, rings=8), f"forearm.{s}")
        g(box("shoulder_flag", (0.004, 0.07, 0.05), (sx * 0.235, 0, 1.33), (0, sx * 30, 0), mat=gear2, bev=0), f"upper_arm.{s}")

    # apply gear modifiers, weight 100% to its bone, join into body
    for o, bone in G:
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        vg = o.vertex_groups.new(name=bone)
        vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    for o, _ in G:
        o.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = "Soldier"
    body.data.name = "Soldier"
    if hasattr(body.data, "use_auto_smooth"):
        body.data.use_auto_smooth = True
        body.data.auto_smooth_angle = R(45)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=R(66), island_margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")

    # --- rifle placement (ready position: stock in right shoulder pocket, muzzle depressed)
    rifle = build_ar15.build()
    pitch, yaw = R(-30), R(24)
    d = V((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    up = V((0, 0, 1))
    yax = up.cross(d).normalized()
    zax = d.cross(yax).normalized()
    rot = mathutils.Matrix((d, yax, zax)).transposed().to_4x4()
    butt = V((-0.12, -0.2, 1.36))
    rot.translation = butt - (rot.to_3x3() @ V((-0.31, 0, -0.04)))
    rifle.matrix_world = rot
    M = rifle.matrix_world
    grip_pt = M @ V((-0.05, -0.012, -0.095))
    fore_pt = M @ V((0.24, 0.022, -0.032))

    # --- pose: analytic two-bone IK so hands land on grip and handguard
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm.pose.bones
    for b in pb:
        b.rotation_mode = "QUATERNION"
    def rot(name, ex, ey, ez):
        pb[name].rotation_quaternion = mathutils.Euler((R(ex), R(ey), R(ez))).to_quaternion()
    rot("spine", -3, 0, -14)
    rot("neck", -5, 0, 0)
    rot("head", -12, 0, 6)
    rot("thigh.L", -6, 0, 3)
    rot("thigh.R", 8, 0, -4)
    rot("shin.L", 6, 0, 0)
    bpy.context.view_layer.update()

    def aim(name, target):
        b = pb[name]
        cur = b.matrix.copy()
        d0 = cur.to_3x3() @ V((0, 1, 0))
        q = d0.rotation_difference((target - cur.translation).normalized())
        m = (q.to_matrix() @ cur.to_3x3()).to_4x4()
        m.translation = cur.translation
        b.matrix = m
        bpy.context.view_layer.update()

    def solve(s, T, P):
        L1 = pb[f"upper_arm.{s}"].length
        L2 = pb[f"forearm.{s}"].length + pb[f"hand.{s}"].length * 0.9
        S = pb[f"upper_arm.{s}"].matrix.translation.copy()
        D = min((T - S).length, (L1 + L2) * 0.995)
        u = (T - S).normalized()
        a_ = (L1 * L1 - L2 * L2 + D * D) / (2 * D)
        h = math.sqrt(max(L1 * L1 - a_ * a_, 0))
        pv = (P - S) - u * (P - S).dot(u)
        E = S + u * a_ + pv.normalized() * h
        aim(f"upper_arm.{s}", E)
        aim(f"forearm.{s}", T)
        aim(f"hand.{s}", T + (T - E).normalized() * 0.05)
        return D, (T - S).length

    # shoulders roll forward slightly toward the rifle
    rot("shoulder.R", 0, 0, 6)
    rot("shoulder.L", 0, 0, -22)
    bpy.context.view_layer.update()
    print("REACH R", solve("R", grip_pt, V((-0.6, 0.2, 1.0))))
    print("REACH L", solve("L", fore_pt, V((0.35, -0.2, 0.75))))
    act = bpy.data.actions.new("HoldRifle_Ready")
    arm.animation_data_create().action = act
    for b in pb:
        b.keyframe_insert("rotation_quaternion", frame=1)
        b.keyframe_insert("location", frame=1)
    bpy.ops.object.mode_set(mode="OBJECT")

    # parent rifle to right hand, keep transform
    bpy.context.view_layer.update()
    mw = rifle.matrix_world.copy()
    rifle.parent = arm
    rifle.parent_type = "BONE"
    rifle.parent_bone = "hand.R"
    bpy.context.view_layer.update()
    rifle.matrix_world = mw

    print("SOLDIER_TRIS", tris(body), "RIFLE_TRIS", tris(rifle))
    hR = arm.matrix_world @ arm.pose.bones["hand.R"].tail
    hL = arm.matrix_world @ arm.pose.bones["hand.L"].tail
    print("HAND_ERR R %.3f L %.3f" % ((hR - grip_pt).length, (hL - fore_pt).length))
    return body, arm, rifle


if __name__ == "__main__":
    out = os.path.abspath(sys.argv[-1])
    os.makedirs(out, exist_ok=True)
    body, arm, rifle = build(out)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "Soldier_AR15.blend"))
