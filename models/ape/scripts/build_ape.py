"""Procedural low-poly ape, T-pose, built from an empty Blender scene.

Run:  python3 models/ape/scripts/build_ape.py
Outputs (relative to repo root):
  models/ape/ape_tpose.blend / .glb / .fbx
  models/ape/renders/{front,side,back,top,three_quarter}.png

Units: metres. Up = +Z, character faces -Y, X is the character's left/right
(arms along +-X), feet on Z = 0.

Every part is a tapered prism made of planar faces: its cross-section is a
chamfered rectangle (8 sides, corners cut by a fraction f), bridged ring to
ring with triangles. Parts are closed shells that overlap at joints.
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "models", "ape")
RENDER_DIR = os.path.join(OUT, "renders")
RENDER_W, RENDER_H = 960, 720
ENGINE = os.environ.get("APE_ENGINE", "CYCLES")  # Workbench needs libEGL, absent here

# ---------------------------------------------------------------- materials
FUR, SKIN, EYE, DARK = 0, 1, 2, 3
MATERIAL_SPECS = [
    ("Ape_Fur", "#3B2A20"),
    ("Ape_Skin", "#8A6A52"),
    ("Ape_Eye", "#111111"),
    ("Ape_Dark", "#24170F"),
]


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


def make_materials():
    mats = []
    for name, hx in MATERIAL_SPECS:
        col = hex_to_linear_rgba(hx)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = 0.85
        m.diffuse_color = col  # used by Workbench / viewport
        mats.append(m)
    return mats


# ------------------------------------------------------------ geometry core
def ring_points(axis, ring):
    """ring = (x, y, z, a, b, f). The axial coordinate is the one named by axis.
    a/b are half-sizes in the two in-plane axes, f is the corner-chamfer fraction."""
    x, y, z, a, b, f = ring
    k = 1.0 - f
    pq = [(a, b * k), (a * k, b), (-a * k, b), (-a, b * k),
          (-a, -b * k), (-a * k, -b), (a * k, -b), (a, -b * k)]
    pts = []
    for p, q in pq:
        if axis == "z":
            pts.append((x + p, y + q, z))
        elif axis == "x":
            pts.append((x, y + p, z + q))
        else:  # "y"
            pts.append((x + p, y, z + q))
    return pts


def prism_bmesh(axis, rings, sign=1):
    bm = bmesh.new()
    ring_verts = []
    for r in rings:
        pts = ring_points(axis, r)
        if sign < 0:
            pts = [(-px, py, pz) for px, py, pz in pts]
        ring_verts.append([bm.verts.new(p) for p in pts])
    for i in range(len(ring_verts) - 1):
        A, B = ring_verts[i], ring_verts[i + 1]
        for k in range(8):
            k2 = (k + 1) % 8
            bm.faces.new((A[k], A[k2], B[k2]))  # triangles keep every face planar
            bm.faces.new((A[k], B[k2], B[k]))
    bm.faces.new(ring_verts[0])
    bm.faces.new(ring_verts[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


STORE = {"verts": [], "faces": [], "mat": []}
PART_LOG = []


def add_part(name, axis, rings, mat, mirror=False):
    signs = (1, -1) if mirror else (1,)
    for s in signs:
        bm = prism_bmesh(axis, rings, s)
        bm.verts.index_update()
        bm.faces.index_update()
        base = len(STORE["verts"])
        local = {v: i for i, v in enumerate(bm.verts)}
        for v in bm.verts:
            STORE["verts"].append(tuple(v.co))
        for f in bm.faces:
            STORE["faces"].append(tuple(base + local[v] for v in f.verts))
            STORE["mat"].append(mat)
        cos = [tuple(v.co) for v in bm.verts]
        lo = tuple(min(c[i] for c in cos) for i in range(3))
        hi = tuple(max(c[i] for c in cos) for i in range(3))
        side = "" if not mirror else ("_R" if s > 0 else "_L")
        PART_LOG.append((name + side, lo, hi))
        bm.free()


# ------------------------------------------------------------- body design
def build_ape():
    # Torso: barrel chest, waist ~0.44 wide, hips ~0.5 wide, shoulders ~0.75 wide
    add_part("hips_chest_torso", "z", [
        (0.0, 0.0, 0.45, 0.21, 0.15, 0.25),
        (0.0, 0.0, 0.62, 0.25, 0.17, 0.25),
        (0.0, 0.0, 0.80, 0.22, 0.155, 0.25),   # waist
        (0.0, 0.0, 0.98, 0.27, 0.19, 0.25),
        (0.0, 0.0, 1.12, 0.33, 0.215, 0.25),   # chest barrel
        (0.0, 0.0, 1.27, 0.375, 0.235, 0.25),  # shoulders
        (0.0, 0.0, 1.36, 0.33, 0.21, 0.25),    # shoulder top
    ], FUR)
    # Lighter chest plate on the front
    add_part("chest_plate", "y", [
        (0.0, -0.12, 1.13, 0.17, 0.14, 0.25),
        (0.0, -0.245, 1.13, 0.16, 0.125, 0.25),
    ], SKIN)

    # Head: low on the shoulders, wedge-like, back-leaning top
    add_part("head_skull", "z", [
        (0.0, 0.02, 1.30, 0.19, 0.19, 0.25),
        (0.0, 0.00, 1.40, 0.23, 0.22, 0.25),
        (0.0, -0.01, 1.50, 0.23, 0.22, 0.25),
        (0.0, 0.03, 1.58, 0.14, 0.15, 0.25),
    ], FUR)
    add_part("sagittal_crest", "y", [
        (0.0, -0.10, 1.56, 0.03, 0.05, 0.30),
        (0.0, 0.06, 1.57, 0.03, 0.05, 0.30),
        (0.0, 0.16, 1.52, 0.02, 0.03, 0.30),
    ], FUR)
    add_part("brow_ridge", "y", [
        (0.0, -0.15, 1.53, 0.22, 0.045, 0.25),
        (0.0, -0.27, 1.52, 0.20, 0.035, 0.30),
    ], FUR)
    add_part("face_plate", "y", [
        (0.0, -0.17, 1.42, 0.16, 0.13, 0.25),
        (0.0, -0.25, 1.42, 0.15, 0.12, 0.25),
    ], SKIN)
    add_part("muzzle", "y", [
        (0.0, -0.14, 1.37, 0.12, 0.09, 0.25),
        (0.0, -0.25, 1.36, 0.115, 0.085, 0.25),
        (0.0, -0.38, 1.35, 0.10, 0.07, 0.25),
    ], SKIN)
    add_part("nostrils", "y", [
        (0.04, -0.36, 1.40, 0.018, 0.014, 0.25),
        (0.04, -0.395, 1.40, 0.014, 0.011, 0.25),
    ], DARK, mirror=True)
    add_part("mouth_line", "x", [
        (-0.09, -0.37, 1.31, 0.025, 0.012, 0.20),
        (0.00, -0.37, 1.31, 0.028, 0.014, 0.20),
        (0.09, -0.37, 1.31, 0.025, 0.012, 0.20),
    ], DARK)
    add_part("eyes", "y", [
        (0.085, -0.20, 1.455, 0.035, 0.03, 0.25),
        (0.085, -0.265, 1.455, 0.028, 0.024, 0.25),
    ], EYE, mirror=True)
    add_part("ears", "x", [
        (0.20, 0.02, 1.44, 0.05, 0.06, 0.30),
        (0.25, 0.02, 1.44, 0.045, 0.05, 0.30),
        (0.29, 0.02, 1.44, 0.025, 0.032, 0.30),
    ], FUR, mirror=True)

    # Arms: arm span 2.10 m (tips at x = +-1.05), T-pose, palms down
    add_part("arm_upper", "x", [
        (0.20, 0.0, 1.26, 0.10, 0.12, 0.30),
        (0.40, 0.0, 1.26, 0.095, 0.105, 0.30),
        (0.62, 0.0, 1.26, 0.08, 0.085, 0.30),
    ], FUR, mirror=True)
    add_part("arm_forearm", "x", [
        (0.58, 0.0, 1.26, 0.085, 0.095, 0.30),
        (0.72, 0.0, 1.26, 0.095, 0.11, 0.30),
        (0.86, 0.0, 1.26, 0.085, 0.095, 0.30),
        (0.93, 0.0, 1.26, 0.07, 0.065, 0.30),
    ], FUR, mirror=True)
    # Mitten hand: palm, separate thumb block, three chunky fingers
    add_part("hand_palm", "x", [
        (0.90, 0.0, 1.25, 0.07, 0.05, 0.30),
        (0.97, 0.0, 1.25, 0.095, 0.058, 0.25),
    ], SKIN, mirror=True)
    add_part("hand_thumb", "x", [
        (0.92, -0.11, 1.24, 0.032, 0.036, 0.30),
        (0.99, -0.11, 1.24, 0.028, 0.03, 0.30),
    ], SKIN, mirror=True)
    for i, fy in enumerate((-0.06, 0.0, 0.06)):
        add_part("hand_finger%d" % (i + 1), "x", [
            (0.95, fy, 1.245, 0.028, 0.042, 0.30),
            (1.00, fy, 1.245, 0.026, 0.038, 0.30),
            (1.05, fy, 1.245, 0.02, 0.03, 0.30),
        ], SKIN, mirror=True)

    # Legs: short and stout (~0.5 m visible, ~31% of height), wide flat feet
    add_part("leg", "z", [
        (0.14, 0.0, 0.06, 0.09, 0.09, 0.20),
        (0.14, 0.0, 0.25, 0.105, 0.105, 0.25),
        (0.14, 0.0, 0.45, 0.11, 0.11, 0.25),
        (0.14, 0.0, 0.62, 0.12, 0.12, 0.30),
    ], FUR, mirror=True)
    add_part("foot", "y", [
        (0.14, 0.07, 0.05, 0.12, 0.05, 0.20),
        (0.14, -0.10, 0.045, 0.125, 0.045, 0.20),
        (0.14, -0.22, 0.035, 0.11, 0.035, 0.30),
    ], SKIN, mirror=True)


def build_object():
    me = bpy.data.meshes.new("Ape")
    me.from_pydata(STORE["verts"], [], STORE["faces"])
    me.update()
    mats = make_materials()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", STORE["mat"])
    me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
    me.update()
    obj = bpy.data.objects.new("Ape", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def validate(obj):
    me = obj.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    bm = bmesh.new()
    bm.from_mesh(me)
    nonman = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    dims = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    print("=== VALIDATION ===")
    print("triangles:", tris, "(budget 4000)")
    print("non-manifold edges:", nonman)
    print("bbox min:", round(min(xs), 4), round(min(ys), 4), round(min(zs), 4))
    print("bbox max:", round(max(xs), 4), round(max(ys), 4), round(max(zs), 4))
    print("dimensions X,Y,Z:", [round(d, 4) for d in dims])
    print("symmetry X max diff:", round(max(abs(a - b) for a, b in zip(
        sorted(xs), sorted(-x for x in xs))), 6))
    for name, lo, hi in PART_LOG:
        print("part %-18s min (%.3f %.3f %.3f) max (%.3f %.3f %.3f)" % (
            name, lo[0], lo[1], lo[2], hi[0], hi[1], hi[2]))
    return tris, nonman


# ------------------------------------------------------------------ export
def export_files():
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT, "ape_tpose.glb"),
        export_format="GLB",
        export_draco_mesh_compression_enable=False,
    )
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(OUT, "ape_tpose.fbx"),
        use_selection=False,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_ALL",
    )
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "ape_tpose.blend"))


# ------------------------------------------------------------------ renders
def add_camera(name, loc, target, ortho_scale=None, lens=50.0):
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.lens = lens
        cam_data.sensor_width = 36.0
    cam_data.clip_end = 100.0
    cam = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def add_lights():
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.0
    sun_obj = bpy.data.objects.new("Sun", sun)
    bpy.context.scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(50), 0.0, math.radians(35))
    fill = bpy.data.lights.new("Fill", "AREA")
    fill.energy = 120.0
    fill.size = 5.0
    fill_obj = bpy.data.objects.new("Fill", fill)
    bpy.context.scene.collection.objects.link(fill_obj)
    fill_obj.location = (-3.0, -4.0, 2.5)
    fill_obj.rotation_euler = (math.radians(60), 0.0, math.radians(-35))
    # Rear fill so the back view is not a black silhouette
    rear = bpy.data.lights.new("RearFill", "AREA")
    rear.energy = 90.0
    rear.size = 5.0
    rear_obj = bpy.data.objects.new("RearFill", rear)
    bpy.context.scene.collection.objects.link(rear_obj)
    rear_obj.location = (2.5, 4.0, 2.2)
    rear_obj.rotation_euler = (math.radians(60), 0.0, math.radians(145))


def render_all():
    sc = bpy.context.scene
    sc.render.engine = ENGINE
    sc.render.resolution_x = RENDER_W
    sc.render.resolution_y = RENDER_H
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    world = bpy.data.worlds.new("RenderWorld")
    sc.world = world
    bg = hex_to_linear_rgba("#5B6570")
    world.use_nodes = True  # noqa
    wb = world.node_tree.nodes.get("Background")
    if wb:
        wb.inputs["Color"].default_value = bg
        wb.inputs["Strength"].default_value = 1.0
    world.color = bg[:3]
    if ENGINE == "CYCLES":
        sc.cycles.device = "CPU"
        sc.cycles.samples = 32
        sc.cycles.use_denoising = False
    else:
        sc.display.shading.light = "STUDIO"
        sc.display.shading.color_type = "MATERIAL"
        sc.display.shading.background_type = "WORLD"
        sc.display.shading.show_object_outline = False
        sc.display.render_aa = "8"
    add_lights()
    c_mid = (0.0, -0.08, 0.81)
    views = {
        "front": add_camera("Cam_front", (0.0, -10.0, 0.81), (0.0, -0.08, 0.81), ortho_scale=2.8),
        "side": add_camera("Cam_side", (10.0, -0.08, 0.81), c_mid, ortho_scale=2.8),
        "back": add_camera("Cam_back", (0.0, 10.0, 0.81), c_mid, ortho_scale=2.8),
        "top": add_camera("Cam_top", (0.0, -0.08, 10.0), (0.0, -0.08, 0.0), ortho_scale=2.8),
        "three_quarter": add_camera("Cam_three_quarter", (2.6, -3.4, 1.7), (0.0, -0.08, 0.8), lens=50.0),
    }
    os.makedirs(RENDER_DIR, exist_ok=True)
    for name, cam in views.items():
        sc.camera = cam
        sc.render.filepath = os.path.join(RENDER_DIR, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("rendered", sc.render.filepath)


# -------------------------------------------------------------------- main
def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_ape()
    obj = build_object()
    validate(obj)
    export_files()  # before cameras/lights are added
    if "--no-render" not in sys.argv:
        render_all()


if __name__ == "__main__":
    main()
