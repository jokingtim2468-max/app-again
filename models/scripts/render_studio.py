"""Photo-style Cycles studio renders of the first mesh object in a .blend.
blender -b --python render_studio.py -- <file.blend> <out_prefix> [samples]
"""
import bpy, sys, math, mathutils
V = mathutils.Vector
args = sys.argv[sys.argv.index("--") + 1:]
blend, prefix = args[0], args[1]
samples = int(args[2]) if len(args) > 2 else 96
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
objs = [o for o in sc.objects if o.type == "MESH"]
pts = [o.matrix_world @ V(c) for o in objs for c in o.bound_box]
mn = V([min(p[i] for p in pts) for i in range(3)])
mx = V([max(p[i] for p in pts) for i in range(3)])
c = (mn + mx) / 2
size = max(mx - mn)

sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = samples
sc.cycles.use_denoising = False
try:
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
sc.view_settings.view_transform = "AgX" if "AgX" in [i.name for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    sc.view_settings.look = "None"

# world: soft grey studio
w = bpy.data.worlds.new("Studio")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.33, 0.35, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35

# seamless backdrop
bpy.ops.mesh.primitive_plane_add(size=size * 12, location=(c.x, c.y, mn.z - 0.002))
floor = bpy.context.object
fm = bpy.data.materials.new("Backdrop")
fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.43, 0.45, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
floor.data.materials.append(fm)


def area(name, loc, energy, sz, color=(1, 1, 1)):
    l = bpy.data.lights.new(name, "AREA")
    l.energy = energy
    l.size = sz
    l.color = color
    o = bpy.data.objects.new(name, l)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (c - V(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


k = size
area("key", c + V((-0.8 * k, -1.2 * k, 1.4 * k)), 24 * k * k, 1.2 * k, (1, 0.97, 0.92))
area("fill", c + V((1.3 * k, -0.6 * k, 0.5 * k)), 7 * k * k, 1.5 * k, (0.9, 0.95, 1))
area("rim", c + V((0.3 * k, 1.4 * k, 1.0 * k)), 22 * k * k, 0.8 * k)
area("top", c + V((0, 0, 2.0 * k)), 8 * k * k, 2 * k)

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 85
views = [v.split(":") for v in (args[3].split(",") if len(args) > 3 else
         ["front:0:6", "q34:35:12", "side:90:4", "back:180:8", "otherside:270:4", "q34back:215:15"])]
for name, az, el in views:
    az, el = math.radians(float(az)), math.radians(float(el))
    fov = 2 * math.atan(18 / cam.data.lens)
    d = size * 0.62 / math.tan(fov / 2)
    cam.location = c + V((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * d
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{prefix}_{name}.png"
    bpy.ops.render.render(write_still=True)
