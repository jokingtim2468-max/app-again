"""Original AR-15 style carbine v2 - profile-based hard-surface build with boolean cuts.
Units meters, muzzle +X, bore axis z=0, rifle right side = -Y.
Run: blender -b --python build_ar15.py -- <out_dir>
"""
import bpy, bmesh, sys, os, math, mathutils
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mlib import R, tris

V = mathutils.Vector
COLL = None


# ---------------------------------------------------------------- helpers
def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def mesh_obj(name, bm, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    return link(bpy.data.objects.new(name, me))


def profile(name, pts, width, y=0.0, mat=None, bev=0.0012, seg=2):
    """Extrude a side profile (list of (x,z)) along Y."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y - width / 2, z)) for x, z in pts]
    f = bm.faces.new(vs)
    bmesh.ops.recalc_face_normals(bm, faces=[f])
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y += width
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(name, bm)
    if mat:
        o.data.materials.append(mat)
    if bev:
        add_bevel(o, bev, seg)
    return o


def section(name, pts, length, x=0.0, mat=None, bev=0.0006, seg=1):
    """Extrude a cross-section (list of (y,z)) along X."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for y, z in pts]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.x += length
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(name, bm)
    if mat:
        o.data.materials.append(mat)
    if bev:
        add_bevel(o, bev, seg)
    return o


def lathe(name, pts, seg=32, mat=None, loc=(0, 0, 0), axis="X", inner=False):
    """Revolve (x, r) points around the X axis (closed with end caps)."""
    bm = bmesh.new()
    rings = []
    for x, r in pts:
        ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring.append(bm.verts.new((x, math.cos(a) * r, math.sin(a) * r)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(name, bm, smooth=True)
    o.location = loc
    if mat:
        o.data.materials.append(mat)
    return o


def boxo(name, size, loc, rot=(0, 0, 0), mat=None, bev=0.0008, seg=1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = V((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    o = mesh_obj(name, bm)
    o.location = loc
    o.rotation_euler = [R(a) for a in rot]
    if mat:
        o.data.materials.append(mat)
    if bev:
        add_bevel(o, bev, seg)
    return o


def cylo(name, r, depth, loc, rot=(0, 0, 0), mat=None, seg=24, bev=0.0004):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=depth)
    o = mesh_obj(name, bm, smooth=True)
    o.location = loc
    o.rotation_euler = [R(a) for a in rot]
    if mat:
        o.data.materials.append(mat)
    if bev:
        add_bevel(o, bev, 1)
    return o


def add_bevel(o, w, seg):
    m = o.modifiers.new("bev", "BEVEL")
    m.width = w
    m.segments = seg
    m.limit_method = "ANGLE"
    m.angle_limit = R(35)
    m.harden_normals = False
    return m


def cut(target, cutter, apply_now=True):
    """Boolean difference; cutter removed."""
    # apply existing modifiers first so the cut happens on final shape order: cut, then bevel
    m = target.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = cutter
    m.solver = "EXACT"
    # move boolean before bevel
    while target.modifiers.find("cut") > 0:
        with bpy.context.temp_override(object=target):
            bpy.ops.object.modifier_move_up(modifier="cut")
    with bpy.context.temp_override(object=target):
        bpy.ops.object.modifier_apply(modifier="cut")
    for p in target.data.polygons:
        p.material_index = 0
    bpy.data.objects.remove(cutter)


def array_cutter(name, size, loc, count, step, rot=(0, 0, 0)):
    c = boxo(name, size, loc, rot, bev=0)
    a = c.modifiers.new("arr", "ARRAY")
    a.count = count
    a.use_relative_offset = False
    a.use_constant_offset = True
    a.constant_offset_displace = step
    with bpy.context.temp_override(object=c):
        bpy.ops.object.modifier_apply(modifier="arr")
    return c


def smooth_shade(o, angle=35):
    for p in o.data.polygons:
        p.use_smooth = True
    if hasattr(o.data, "use_auto_smooth"):
        o.data.use_auto_smooth = True
        o.data.auto_smooth_angle = R(angle)
    wn = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    wn.keep_sharp = True


# ---------------------------------------------------------------- materials
def mat_anodized():
    m = bpy.data.materials.new("AR_Anodized")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    b.inputs["Metallic"].default_value = 0.35
    # edge wear: pointiness -> bare aluminium on sharp edges
    geo = N.new("ShaderNodeNewGeometry")
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.53
    ramp.color_ramp.elements[1].position = 0.58
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 900
    noise.inputs["Detail"].default_value = 8
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    L.new(geo.outputs["Pointiness"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], mul.inputs[0])
    L.new(noise.outputs["Fac"], mul.inputs[1])
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.018, 0.018, 0.02, 1)
    mix.inputs["B"].default_value = (0.35, 0.35, 0.36, 1)
    mix.inputs["Factor"].default_value = 0.0
    L.new(mix.outputs["Result"], b.inputs["Base Color"])
    # roughness variation (handling marks)
    n2 = N.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 60
    r2 = N.new("ShaderNodeMapRange")
    r2.inputs["To Min"].default_value = 0.32
    r2.inputs["To Max"].default_value = 0.6
    L.new(n2.outputs["Fac"], r2.inputs["Value"])
    L.new(r2.outputs["Result"], b.inputs["Roughness"])
    # micro bump
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    L.new(noise.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (0.03, 0.03, 0.033, 1)
    return m


def mat_simple(name, col, rough, metal=0.0, bump_scale=0, bump_str=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if bump_scale:
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = bump_scale
        n.inputs["Detail"].default_value = 10
        bp = N.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump_str
        L.new(n.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*[c * 1.5 for c in col], 1)
    return m


# ---------------------------------------------------------------- build
def build():
    AN = mat_anodized()
    POLY = mat_simple("AR_Polymer", (0.022, 0.022, 0.023), 0.62, 0, 2500, 0.15)
    STEEL = mat_simple("AR_Phosphate", (0.025, 0.025, 0.026), 0.55, 0.7, 1800, 0.12)
    RUB = mat_simple("AR_Rubber", (0.012, 0.012, 0.012), 0.9, 0, 3000, 0.2)
    LENS = mat_simple("AR_Lens", (0.02, 0.05, 0.06), 0.03, 0.9)
    BRIGHT = mat_simple("AR_BareSteel", (0.5, 0.5, 0.5), 0.3, 1.0)
    P = []
    add = lambda o: P.append(o) or o

    # ---- lower receiver
    lower = add(profile("lower", [
        (-0.098, 0.010), (-0.078, 0.010), (-0.078, -0.0165), (0.131, -0.0165), (0.139, -0.021),
        (0.139, -0.035), (0.129, -0.040), (0.125, -0.050), (0.125, -0.097), (0.129, -0.103),
        (0.051, -0.103), (0.049, -0.060), (0.044, -0.054), (0.040, -0.048), (-0.028, -0.048),
        (-0.032, -0.052), (-0.056, -0.052), (-0.070, -0.042), (-0.090, -0.037), (-0.101, -0.026)],
        0.0235, mat=AN, bev=0.0012, seg=2))
    # magwell flare (wider bottom lip)
    add(profile("magwell_lip", [(0.049, -0.093), (0.129, -0.093), (0.131, -0.103), (0.049, -0.103)], 0.029, mat=AN, bev=0.0015, seg=2))
    cut(lower, boxo("c_magwell", (0.064, 0.0205, 0.09), (0.088, 0, -0.07), bev=0))
    # pocket detail on mag well sides (shallow fence recess)
    for s in (-1, 1):
        cut(lower, boxo("c_pocket", (0.05, 0.002, 0.03), (0.088, s * 0.0118, -0.073), bev=0))
    # trigger guard ring
    tg = add(profile("trigger_guard", [(-0.030, -0.048), (0.042, -0.048), (0.046, -0.06), (0.040, -0.082),
                                        (-0.026, -0.082), (-0.032, -0.072)], 0.011, mat=AN, bev=0.0015, seg=2))
    cut(tg, profile("c_tg", [(-0.022, -0.047), (0.036, -0.047), (0.037, -0.06), (0.033, -0.076),
                              (-0.02, -0.076), (-0.024, -0.068)], 0.03, bev=0))
    # trigger (curved blade)
    add(profile("trigger", [(0.010, -0.046), (0.016, -0.046), (0.013, -0.058), (0.006, -0.07),
                             (0.001, -0.072), (0.003, -0.066), (0.008, -0.058)], 0.005, mat=STEEL, bev=0.0006))
    # pins, controls
    for x, z in ((-0.062, -0.026), (0.124, -0.03), (0.006, -0.035), (-0.012, -0.035)):
        add(cylo("pin", 0.0035 if x > 0 else 0.004, 0.0255, (x, 0, z), (90, 0, 0), mat=STEEL, seg=16))
    add(profile("selector", [(-0.044, -0.034), (-0.020, -0.031), (-0.019, -0.036), (-0.044, -0.039)], 0.003, y=0.0135, mat=STEEL))
    add(cylo("selector_hub", 0.006, 0.003, (-0.03, 0.0135, -0.035), (90, 0, 0), mat=STEEL, seg=20))
    add(profile("bolt_catch", [(0.034, -0.018), (0.048, -0.018), (0.046, -0.042), (0.040, -0.044)], 0.004, y=0.0135, mat=STEEL))
    add(cylo("mag_release", 0.0055, 0.004, (0.06, -0.0135, -0.046), (90, 0, 0), mat=STEEL, seg=20))
    add(profile("mag_release_fence", [(0.05, -0.040), (0.072, -0.040), (0.072, -0.054), (0.05, -0.054)], 0.003, y=-0.0125, mat=AN))

    # ---- upper receiver
    up = add(section("upper", [(-0.013, -0.0165), (0.013, -0.0165), (0.013, 0.007), (0.0085, 0.0205),
                               (-0.0085, 0.0205), (-0.013, 0.007)], 0.246, x=-0.078, mat=AN, bev=0.0015, seg=2))
    cut(up, boxo("c_eject", (0.066, 0.01, 0.017), (0.072, -0.013, 0.0), bev=0))  # ejection port (right side)
    add(boxo("bolt_visible", (0.064, 0.004, 0.015), (0.072, -0.0095, 0.0), mat=STEEL, bev=0.0005))  # bolt face in port
    add(profile("dust_cover", [(0.035, 0.0105), (0.112, 0.0105), (0.112, 0.0085), (0.035, 0.0085)], 0.01, y=-0.017, mat=AN))  # opened
    add(profile("brass_deflector", [(0.018, -0.002), (0.034, -0.002), (0.034, 0.018), (0.024, 0.018)], 0.012, y=-0.018, mat=AN, bev=0.002))
    fa = add(lathe("forward_assist", [(0, 0.0065), (0.026, 0.0065), (0.026, 0.0085), (0.034, 0.0085), (0.035, 0.0)], 20, mat=AN))
    fa.location = (-0.028, -0.009, 0.006)
    fa.rotation_euler = (0, 0, R(145))
    add(profile("fa_housing", [(-0.06, -0.012), (-0.028, -0.012), (-0.022, 0.016), (-0.06, 0.016)], 0.012, y=-0.012, mat=AN, bev=0.003))
    # charging handle
    add(profile("charging_handle", [(-0.105, 0.017), (-0.078, 0.017), (-0.078, 0.024), (-0.105, 0.024)], 0.016, mat=AN))
    add(profile("ch_latch", [(-0.106, 0.016), (-0.094, 0.016), (-0.094, 0.025), (-0.106, 0.025)], 0.05, mat=AN, bev=0.002))

    # ---- picatinny rail (upper + handguard continuous)
    pic = [(-0.0085, 0.0205), (0.0085, 0.0205), (0.0106, 0.0235), (0.0106, 0.0255), (0.009, 0.0275),
           (-0.009, 0.0275), (-0.0106, 0.0255), (-0.0106, 0.0235)]
    rail = add(section("rail", pic, 0.535, x=-0.076, mat=AN))
    cut(rail, array_cutter("c_rail", (0.0053, 0.03, 0.006), (-0.069, 0, 0.0285), 52, (0.01, 0, 0)))

    # ---- buffer tube + castle nut + end plate
    add(lathe("buffer_tube", [(-0.262, 0.0), (-0.262, 0.0148), (-0.258, 0.0155), (-0.098, 0.0155), (-0.098, 0.0)], 28, mat=AN, loc=(0, 0, -0.006)))
    cn = add(lathe("castle_nut", [(-0.104, 0), (-0.104, 0.0185), (-0.095, 0.0185), (-0.095, 0)], 24, mat=STEEL, loc=(0, 0, -0.006)))
    cut(cn, array_cutter("c_cn", (0.004, 0.005, 0.044), (-0.1, 0, -0.006), 1, (0, 0, 0)))
    add(profile("end_plate", [(-0.098, 0.01), (-0.095, 0.01), (-0.095, -0.032), (-0.098, -0.032)], 0.026, mat=STEEL))

    # ---- stock (open-frame carbine stock)
    stock = add(profile("stock", [
        (-0.128, 0.017), (-0.300, 0.025), (-0.307, 0.022), (-0.311, -0.11), (-0.296, -0.118),
        (-0.270, -0.104), (-0.200, -0.052), (-0.160, -0.036), (-0.128, -0.030)], 0.040, mat=POLY, bev=0.004, seg=3))
    cut(stock, profile("c_stock_win", [(-0.265, -0.028), (-0.215, -0.028), (-0.272, -0.078)], 0.06, bev=0))
    cut(stock, profile("c_stock_win2", [(-0.29, -0.03), (-0.275, -0.03), (-0.285, -0.075), (-0.293, -0.08)], 0.06, bev=0))
    add(profile("stock_latch", [(-0.215, -0.056), (-0.150, -0.039), (-0.150, -0.045), (-0.215, -0.062)], 0.014, mat=POLY, bev=0.002))
    add(profile("buttpad", [(-0.311, 0.026), (-0.32, 0.024), (-0.322, -0.114), (-0.312, -0.12)], 0.046, mat=RUB, bev=0.003, seg=2))
    add(cylo("sling_qd", 0.007, 0.004, (-0.16, 0.0205, -0.012), (90, 0, 0), mat=STEEL, seg=16))

    # ---- pistol grip (raked, rounded)
    g = add(profile("grip", [(-0.031, -0.051), (-0.058, -0.051), (-0.070, -0.045), (-0.080, -0.054),
                             (-0.076, -0.064), (-0.107, -0.150), (-0.101, -0.158), (-0.066, -0.158),
                             (-0.062, -0.150), (-0.050, -0.11), (-0.046, -0.098), (-0.047, -0.088), (-0.038, -0.07)],
                     0.031, mat=POLY, bev=0.007, seg=4))
    cut(g, array_cutter("c_grip_tex", (0.03, 0.04, 0.0012), (-0.068, 0, -0.08), 8, (-0.0035, 0, -0.008), rot=(0, 20, 0)))

    # ---- magazine (curved polymer 30rd) via curved profile
    front, rear = [], []
    for i in range(13):
        t = i / 12
        z = -0.036 - t * 0.196
        dx = 0.052 * t ** 1.6
        front.append((0.123 + dx, z))
        rear.append((0.055 + dx - 0.004 * t, z))
    mag = add(profile("magazine", rear[::-1] + front, 0.0215, mat=POLY, bev=0.0025, seg=2))
    for i in range(4):  # grip ribs
        t = 0.62 + i * 0.07
        z = -0.036 - t * 0.196
        dx = 0.052 * t ** 1.6
        add(profile("mag_rib", [(0.057 + dx, z), (0.122 + dx, z), (0.122 + dx, z - 0.004), (0.057 + dx, z - 0.004)], 0.024, mat=POLY, bev=0.0012))
    add(profile("mag_floor", [(0.098, -0.229), (0.180, -0.229), (0.184, -0.244), (0.096, -0.244)], 0.027, mat=POLY, bev=0.003, seg=2))

    # ---- handguard: round M-LOK tube with real slots
    hg = add(lathe("handguard", [(0.17, 0.0), (0.17, 0.0285), (0.468, 0.0285), (0.471, 0.026), (0.471, 0)], 32, mat=AN))
    cut(hg, lathe("c_hg_bore", [(0.165, 0), (0.165, 0.0255), (0.48, 0.0255), (0.48, 0)], 24))
    for ang in (90, 135, 180, 225, 270):
        c = array_cutter("c_mlok", (0.032, 0.0075, 0.02), (0, 0, 0), 6, (0.047, 0, 0))
        c.data.transform(mathutils.Matrix.Translation((0.205, 0, -0.028)))
        c.rotation_euler = (R(ang), 0, 0)
        cut(hg, c)
    add(lathe("barrel_nut", [(0.166, 0), (0.166, 0.022), (0.176, 0.022), (0.176, 0)], 24, mat=AN))
    add(boxo("hand_stop", (0.026, 0.016, 0.018), (0.43, 0, -0.035), mat=POLY, bev=0.003, seg=2))

    # ---- barrel + muzzle brake
    add(lathe("gas_block", [(0.355, 0), (0.355, 0.0125), (0.383, 0.0125), (0.383, 0)], 24, mat=STEEL))
    add(cylo("gas_tube", 0.0024, 0.2, (0.27, 0, 0.0135), (0, 90, 0), mat=BRIGHT, seg=10, bev=0))
    add(lathe("barrel", [(0.17, 0), (0.17, 0.0098), (0.505, 0.0098), (0.507, 0.0085), (0.53, 0.0085), (0.53, 0)], 28, mat=STEEL))
    brake = add(lathe("brake", [(0.528, 0), (0.528, 0.0112), (0.582, 0.0112), (0.584, 0.0098), (0.584, 0)], 28, mat=STEEL))
    cut(brake, lathe("c_bore", [(0.52, 0), (0.52, 0.0035), (0.59, 0.0035), (0.59, 0)], 16))
    for ang in (0, 45, -45, 90, -90):
        c = array_cutter("c_port", (0.0055, 0.006, 0.03), (0.545, 0, 0.0), 3, (0.0125, 0, 0))
        c.rotation_euler = (R(ang), 0, 0)
        cut(brake, c)

    # ---- folding back-up sights
    add(profile("front_sight", [(0.43, 0.0275), (0.462, 0.0275), (0.458, 0.035), (0.452, 0.07), (0.444, 0.07), (0.438, 0.035)], 0.012, mat=POLY, bev=0.0015))
    add(cylo("fs_post", 0.0018, 0.012, (0.448, 0, 0.076), mat=STEEL, seg=8))
    rs = add(profile("rear_sight", [(-0.074, 0.0275), (-0.042, 0.0275), (-0.046, 0.034), (-0.055, 0.064), (-0.064, 0.064), (-0.07, 0.034)], 0.024, mat=POLY, bev=0.0015))
    cut(rs, cylo("c_aperture", 0.0025, 0.03, (-0.06, 0, 0.055), (0, 90, 0), seg=12, bev=0))

    # ---- red-dot optic (tube style) on cantilever mount
    add(profile("optic_mount", [(0.02, 0.0275), (0.085, 0.0275), (0.08, 0.045), (0.026, 0.045)], 0.026, mat=AN, bev=0.002))
    add(lathe("optic_body", [(0.02, 0.0), (0.02, 0.0185), (0.026, 0.0205), (0.082, 0.0205), (0.089, 0.0225), (0.096, 0.0225), (0.096, 0.0)], 32, mat=AN, loc=(0, 0, 0.0645)))
    oc = bpy.data.objects["optic_body"]
    cut(oc, lathe("c_optic_front", [(0.085, 0), (0.085, 0.0175), (0.1, 0.0175), (0.1, 0)], 24))
    add(lathe("lens", [(0.0855, 0), (0.0855, 0.0178), (0.0865, 0.0178), (0.0865, 0)], 24, mat=LENS, loc=(0, 0, 0.0645)))
    add(lathe("lens_r", [(0.0185, 0), (0.0185, 0.0175), (0.0205, 0.0175), (0.0205, 0)], 24, mat=LENS, loc=(0, 0, 0.0645)))
    add(lathe("turret_top", [(0, 0), (0, 0.009), (0.012, 0.009), (0.012, 0)], 20, mat=AN, loc=(0.052, 0, 0.082)))
    bpy.data.objects["turret_top"].rotation_euler = (0, R(-90), 0)
    add(lathe("turret_side", [(0, 0), (0, 0.009), (0.012, 0.009), (0.012, 0)], 20, mat=AN, loc=(0.052, -0.018, 0.0645)))
    bpy.data.objects["turret_side"].rotation_euler = (0, 0, R(-90))
    add(boxo("optic_lever", (0.008, 0.008, 0.02), (0.038, 0.017, 0.035), mat=STEEL))

    # ---- apply modifiers + join
    dg = bpy.context.evaluated_depsgraph_get()
    for o in P:
        smooth_shade(o)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in P:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        o.modifiers.clear()
        mw = o.matrix_world.copy()
        o.data = me
    bpy.ops.object.select_all(action="DESELECT")
    for o in P:
        o.select_set(True)
    bpy.context.view_layer.objects.active = P[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = "AR15_Carbine"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=R(60), island_margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")
    return o


if __name__ == "__main__":
    out = sys.argv[-1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = build()
    print("AR15_TRIS", tris(o), [round(d, 3) for d in o.dimensions])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "AR15_Carbine.blend"))
