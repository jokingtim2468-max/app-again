"""Shared mesh helpers for the procedural model scripts (run inside Blender)."""
import bpy, bmesh, math, mathutils

R = math.radians


def material(name, color, rough=0.6, metal=0.0, image=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*color, 1)
    if image:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = image
        m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
    return m


def _obj(name, bm, loc, rot, mat, coll, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(o)
    o.location = loc
    o.rotation_euler = [R(a) for a in rot]
    if mat:
        me.materials.append(mat)
    return o


def bevel(o, w=0.002, seg=1):
    if w > 0:
        m = o.modifiers.new("bev", "BEVEL")
        m.width = w
        m.segments = seg
        m.limit_method = "ANGLE"
    return o


def box(name, size, loc, rot=(0, 0, 0), mat=None, bev=0.0015, coll=None, seg=1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = mathutils.Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    return bevel(_obj(name, bm, loc, rot, mat, coll), bev, seg)


def cyl(name, r, depth, loc, rot=(0, 0, 0), mat=None, seg=16, r2=None, coll=None, bev=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=r, radius2=r if r2 is None else r2, depth=depth)
    return bevel(_obj(name, bm, loc, rot, mat, coll, smooth=True), bev)


def sph(name, r, loc, scale=(1, 1, 1), rot=(0, 0, 0), mat=None, seg=16, rings=10, coll=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co = mathutils.Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return _obj(name, bm, loc, rot, mat, coll, smooth=True)


def loft(name, sections, axis="z", mat=None, coll=None, bev=0.0015, loc=(0, 0, 0)):
    """Loft rectangles. axis='z': sections (z, cx, hx, hy) horizontal slices.
    axis='x': sections (x, cz, hz, hy) vertical slices."""
    bm = bmesh.new()
    rings = []
    for s in sections:
        a, c, h1, h2 = s
        ring = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            if axis == "z":
                co = (c + sx * h1, sy * h2, a)
            else:
                co = (a, sy * h2, c + sx * h1)
            ring.append(bm.verts.new(co))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bevel(_obj(name, bm, loc, (0, 0, 0), mat, coll), bev)


def finalize(objs, name, smooth_angle=40):
    """Apply modifiers, join into one mesh, UV-unwrap. Returns the joined object."""
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.modifiers:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            o.modifiers.clear()
            o.data = me
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    o.data.name = name
    me = o.data
    if hasattr(me, "use_auto_smooth"):
        me.use_auto_smooth = True
        me.auto_smooth_angle = R(smooth_angle)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.00005)
    bpy.ops.uv.smart_project(angle_limit=R(66), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    return o


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)
