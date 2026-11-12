"""Blender scene setup: models, lights, cameras, render settings (bpy).

Presets: 9:16 is 1080x1920 and 16:9 is 1920x1080, both at 30 fps.
Units are metres, Z up. Unity FBX exports imported with the default FBX importer
arrive Z up with their transforms baked by import_model().
"""
import math
import os

import bpy  # type: ignore
from mathutils import Vector, Euler  # type: ignore

from motion import _write_keys  # keyframe writer shared with the motion library

PRESETS = {"9:16": (1080, 1920), "16:9": (1920, 1080)}
FPS = 30


def _engine_id(name):
    """Map the job's engine name to a Blender engine identifier present in this build."""
    enum = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    if name == "cycles":
        return "CYCLES"
    for cand in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if cand in enum:
            return cand
    raise RuntimeError(f"no EEVEE engine in this Blender build (engines: {list(enum)})")


def setup_render(fmt, engine="eevee", scale=1.0, samples=48):
    if fmt not in PRESETS:
        raise ValueError(f"format must be one of {list(PRESETS)}")
    sc = bpy.context.scene
    w, h = PRESETS[fmt]
    sc.render.resolution_x = max(16, int(round(w * scale)))
    sc.render.resolution_y = max(16, int(round(h * scale)))
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.render.fps_base = 1.0
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.film_transparent = False
    sc.render.engine = _engine_id(engine)
    # Standard keeps the authored colours; AgX washes fur and bark out to beige
    try:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
    except (AttributeError, TypeError):
        pass
    if engine == "cycles":
        sc.cycles.samples = samples
        sc.cycles.device = "CPU"
    else:
        for attr, val in (("taa_render_samples", samples), ("use_gtao", True)):
            try:
                setattr(sc.eevee, attr, val)
            except (AttributeError, TypeError):
                pass
    # motion blur: EEVEE uses the scene flag plus a shutter on the eevee settings
    try:
        sc.render.use_motion_blur = True
    except AttributeError:
        pass
    try:
        sc.render.motion_blur_shutter = 0.5
    except AttributeError:
        pass
    # dark backdrop matching the Marketing Master palette (#0B0F14)
    world = sc.world or bpy.data.worlds.new("World")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.0437, 0.0588, 0.0784, 1.0)
        bg.inputs["Strength"].default_value = 0.6
    return sc


def _snapshot_objects():
    return set(bpy.data.objects)


def import_model(path):
    """Import a .glb/.gltf/.fbx/.obj file and bake its transforms.

    Returns the list of mesh objects, in world space with rotation and scale applied.
    """
    ext = os.path.splitext(path)[1].lower()
    before = _snapshot_objects()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path, axis_forward="-Z", axis_up="Y",
                                 automatic_bone_orientation=True)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
    else:
        raise ValueError(f"unsupported model type '{ext}' for {path}")
    new = [o for o in _snapshot_objects() - before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"no mesh found in {path}")
    for m in meshes:
        mw = m.matrix_world.copy()
        m.parent = None
        m.matrix_world = mw
    # drop empties and armatures from the import, keeping mesh geometry only
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    for m in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        bpy.context.view_layer.objects.active = m
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")
    return meshes


def add_three_point_lighting(centre):
    """Key, fill and rim area lights plus a soft sun, placed around the centre."""
    cx, cy, cz = centre
    specs = [
        ("key", (cx - 3.0, cy - 4.5, cz + 4.0), 500.0, 4.0),
        ("fill", (cx + 4.5, cy - 3.0, cz + 2.5), 160.0, 6.0),
        ("rim", (cx + 1.0, cy + 5.0, cz + 4.5), 380.0, 3.0),
    ]
    objs = []
    for name, loc, energy, size in specs:
        data = bpy.data.lights.new(name=f"{name}_light", type="AREA")
        data.energy = energy
        data.size = size
        ob = bpy.data.objects.new(f"{name}_light", data)
        ob.location = loc
        ob.rotation_euler = (Vector((cx, cy, cz)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(ob)
        objs.append(ob)
    sun_data = bpy.data.lights.new(name="sun", type="SUN")
    sun_data.energy = 1.0
    sun_data.angle = math.radians(6.0)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = Euler((math.radians(-55), 0.0, math.radians(35)), "XYZ")
    bpy.context.collection.objects.link(sun)
    objs.append(sun)
    return objs


def make_camera(name, lens):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.clip_start = 0.05
    data.clip_end = 400.0
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    return ob


def _unwrap(angles):
    """Make a list of Euler angles continuous (no 2 pi jumps between frames)."""
    out = []
    prev = None
    for a in angles:
        if prev is None:
            out.append(a)
        else:
            d = a - prev
            while d > math.pi:
                a -= 2 * math.pi
                d = a - prev
            while d < -math.pi:
                a += 2 * math.pi
                d = a - prev
            out.append(a)
        prev = out[-1]
    return out


def key_camera(cam, track, shot_frame0):
    """Key a CameraTrack starting at scene frame shot_frame0 (1-based scene frames)."""
    frames = [shot_frame0 + i for i in range(track.frames)]
    for axis in range(3):
        _write_keys(cam, "location", axis, frames, [p[axis] for p in track.positions])
    eulers = []
    for p, look in zip(track.positions, track.looks):
        d = Vector(look) - Vector(p)
        if d.length < 1e-6:
            d = Vector((0.0, 1.0, 0.0))
        e = d.to_track_quat("-Z", "Y").to_euler("XYZ")
        eulers.append((e.x, e.y, e.z))
    for axis in range(3):
        vals = _unwrap([e[axis] for e in eulers])
        _write_keys(cam, "rotation_euler", axis, frames, vals)
    cam.data.lens = track.lens


def make_ground_fn(map_meshes, exclude_objects, z_top=100.0):
    """Ground height under (x, y) by raycasting the map, ignoring characters.

    Returns f(x, y) -> z or None. Results are cached on a 1 cm grid.
    """
    depsgraph = bpy.context.evaluated_depsgraph_get()
    scene = bpy.context.scene
    excluded = set(exclude_objects)
    cache = {}

    def ground(x, y):
        key = (round(x, 2), round(y, 2))
        if key in cache:
            return cache[key]
        origin = Vector((x, y, z_top))
        direction = Vector((0.0, 0.0, -1.0))
        z = None
        for _ in range(8):
            hit, loc, _nrm, _idx, obj, _mtx = scene.ray_cast(depsgraph, origin, direction, distance=2 * z_top)
            if not hit:
                break
            if obj in excluded:
                origin = loc + direction * 0.005
                continue
            z = float(loc.z)
            break
        cache[key] = z
        return z

    return ground


# ---------------------------------------------------------------------------
# props and muzzle flashes
# ---------------------------------------------------------------------------

FLASH_COLOR_HEX = "#FFC857"
FLASH_STRENGTH = 30.0       # emission strength of the star plane
FLASH_LIGHT_W = 4.0         # point light power during the flash (watts); a small source, or it blows out the face
FLASH_FRAMES = 2            # the flash is visible for this many frames


def attach_prop(obj, armature, bone, offset, rotation_deg):
    """Child Of constraint to a bone. The inverse is identity, so offset and rotation are in the bone's frame."""
    from mathutils import Matrix  # type: ignore
    con = obj.constraints.new("CHILD_OF")
    con.target = armature
    con.subtarget = bone
    con.inverse_matrix = Matrix.Identity(4)
    obj.location = Vector(offset)
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rotation_deg), "XYZ")
    return obj


def _star_mesh(name, outer, inner, points=6):
    """A flat, faceted star in the XZ plane, facing -Y (toward the chest of a monkey facing -Y)."""
    verts = []
    for k in range(2 * points):
        r = outer if k % 2 == 0 else inner
        ang = math.pi * k / float(points)
        verts.append((r * math.cos(ang), 0.0, r * math.sin(ang)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], [tuple(range(len(verts)))])
    mesh.update()
    return mesh


def _emission_material(name, hex_str, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    h = hex_str.lstrip("#")
    rgb = tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) + (1.0,)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        bsdf.inputs["Emission Color"].default_value = rgb
        bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def add_muzzle_flash(gun, muzzle_local, scene_frame):
    """Muzzle flash at the barrel tip: an emissive star plane and a point light, both on the gun.

    Both are keyed on for FLASH_FRAMES frames from scene_frame and off before and after.
    """
    from mathutils import Matrix  # type: ignore
    frames = [scene_frame - 1 + i for i in range(FLASH_FRAMES + 2)]
    on = [0.0] + [1.0] * FLASH_FRAMES + [0.0]

    star_mesh = _star_mesh(f"{gun.name}_flash_mesh", outer=0.085, inner=0.035)
    star = bpy.data.objects.new(f"{gun.name}_flash", star_mesh)
    star.data.materials.append(_emission_material(f"{gun.name}_flash_mat", FLASH_COLOR_HEX, FLASH_STRENGTH))
    star.parent = gun
    star.location = Vector((muzzle_local[0], muzzle_local[1] - 0.01, muzzle_local[2]))
    bpy.context.collection.objects.link(star)
    for axis in range(3):
        _write_keys(star, "scale", axis, frames, on)

    ld = bpy.data.lights.new(name=f"{gun.name}_flash_light", type="POINT")
    ld.energy = 0.0
    ld.color = (1.0, 0.7843, 0.3412)
    ld.shadow_soft_size = 0.05
    lo = bpy.data.objects.new(f"{gun.name}_flash_light", ld)
    lo.parent = gun
    lo.location = Vector((muzzle_local[0], muzzle_local[1] - 0.03, muzzle_local[2]))
    bpy.context.collection.objects.link(lo)
    _write_keys(ld, "energy", 0, frames, [v * FLASH_LIGHT_W for v in on])
    return star, lo
