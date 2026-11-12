"""Build the starter monkeys and the placeholder test map, then export them.

Run from the repo root:
    blender --background --python video/blender/make_starter_monkey.py
or import it with bpy and call build_all(repo_root).

Outputs:
    video/assets/characters/monkey_brown.glb / .fbx
    video/assets/characters/monkey_mystery.glb / .fbx
    video/assets/maps/test_map.glb

FBX is exported Unity-ready: scale 1.0, axis_forward -Z, axis_up Y.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy  # type: ignore

import faceted
import starter_parts as sp

PALETTE_ENV = {}


def _hex_to_rgba(hex_str):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (r, g, b, 1.0)


def _material(name, hex_str, roughness=0.75):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = _hex_to_rgba(hex_str)
        bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = _hex_to_rgba(hex_str)
    return mat


def _reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _mesh_from_parts(name, parts, mats):
    """parts: [(name, points, material_index)]. mats: list of bpy materials by index."""
    verts, faces, face_mat, _ = faceted.merge(parts)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.update()
    for m in mats:
        mesh.materials.append(m)
    for poly, idx in zip(mesh.polygons, face_mat):
        poly.material_index = idx
        poly.use_smooth = False          # flat facets
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj, len(faces)


def _select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def export_glb(obj, path):
    _select_only(obj)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True)


def export_fbx(obj, path):
    _select_only(obj)
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=False,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        path_mode="COPY",
        embed_textures=True,
    )


def build_monkey(variant):
    _reset_scene()
    pal = sp.VARIANTS[variant]
    mats = [_material(f"{variant}_fur", pal["fur"]),
            _material(f"{variant}_face", pal["face"]),
            _material(f"{variant}_accent", pal["accent"], roughness=0.4)]
    obj, tris = _mesh_from_parts(f"monkey_{variant}", sp.monkey_parts(variant), mats)
    s = float(pal.get("scale", 1.0))
    if s != 1.0:
        obj.scale = (s, s, s)
    _select_only(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj, tris


def build_map():
    _reset_scene()
    mats = [_material("ground", "#4B5D3A"), _material("rock", "#6B7078"), _material("bark", "#5A3E28")]
    obj, tris = _mesh_from_parts("test_map", sp.map_parts(), mats)
    return obj, tris


def build_all(repo_root):
    chars = os.path.join(repo_root, "video", "assets", "characters")
    maps = os.path.join(repo_root, "video", "assets", "maps")
    os.makedirs(chars, exist_ok=True)
    os.makedirs(maps, exist_ok=True)
    report = {}
    for variant in ("brown", "mystery"):
        obj, tris = build_monkey(variant)
        base = os.path.join(chars, f"monkey_{variant}")
        export_glb(obj, base + ".glb")
        export_fbx(obj, base + ".fbx")
        report[f"monkey_{variant}"] = {"tris": tris, "glb": base + ".glb", "fbx": base + ".fbx"}
    obj, tris = build_map()
    path = os.path.join(maps, "test_map.glb")
    export_glb(obj, path)
    report["test_map"] = {"tris": tris, "glb": path}
    return report


def build_mother(repo_root):
    """Export the mother monkey (a scaled brown variant) as a GLB only."""
    obj, tris = build_monkey("mother")
    chars = os.path.join(repo_root, "video", "assets", "characters")
    os.makedirs(chars, exist_ok=True)
    path = os.path.join(chars, "monkey_mother.glb")
    export_glb(obj, path)
    return {"tris": tris, "glb": path}


def main():
    """Rebuild everything. Pass --mother-only to rebuild just monkey_mother.glb."""
    repo = os.path.abspath(os.path.join(HERE, "..", ".."))
    if "--mother-only" in sys.argv:
        report = {"monkey_mother": build_mother(repo)}
    else:
        report = build_all(repo)
        report["monkey_mother"] = build_mother(repo)
    for k, v in report.items():
        print(f"{k}: {v['tris']} tris -> {v.get('glb')}")
    return report


if __name__ == "__main__":
    main()
