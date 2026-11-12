"""Hand props for the monkeys: a faceted low-poly revolver.

make_revolver() is pure Python (no bpy): a list of (name, points, material) parts,
each a convex hull of faceted.py points. Octagonal barrel and cylinder, chamfered
plates, no spheres and no round curves. Materials: 0 = gunmetal, 1 = wood grip.

Prop space: the barrel points along -Y (the chest direction of a monkey facing -Y),
Z is up, and the origin is where the frame meets the hand. MUZZLE is the barrel tip,
where the muzzle flash sits.

build_revolver_glb(repo_root) needs bpy. Run it from the repo root:
    /root/bin/blender --background --python video/blender/props.py
or with the bpy module: python video/blender/props.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from faceted import chamfered_box, oct_ring  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAT_GUNMETAL, MAT_GRIP = 0, 1
MATERIALS = {
    MAT_GUNMETAL: ("revolver_gunmetal", "#3A3F47", 0.4),
    MAT_GRIP: ("revolver_grip", "#5A3A22", 0.7),
}
MUZZLE = (0.0, -0.30, 0.045)            # barrel tip centre, prop space (metres)
PROP_FILES = {                          # prop id -> glb path, relative to the repo root
    "revolver": "video/assets/props/revolver.glb",
}
MAX_TRIS = 400


def oct_prism_y(x, y0, y1, z, rx, rz, chamfer=0.3):
    """Chamfered octagonal prism along Y from y0 to y1, centred on (x, z).

    The octagon lies in the XZ plane. Its eight corners are cut by the chamfer,
    so the solid has only flat facets.
    """
    k = 1.0 - chamfer
    ring = [(1, k), (1, -k), (k, 1), (k, -1), (-k, 1), (-k, -1), (-1, k), (-1, -k)]
    pts = []
    for y in (y0, y1):
        for a, b in ring:
            pts.append((x + rx * a, y, z + rz * b))
    return pts


def make_revolver():
    """Return the revolver as [(name, points, material_index)]."""
    return [
        ("barrel", oct_prism_y(0.0, -0.02, -0.30, 0.045, 0.016, 0.016, 0.3), MAT_GUNMETAL),
        ("cylinder", oct_prism_y(0.0, -0.05, -0.17, 0.0, 0.03, 0.03, 0.3), MAT_GUNMETAL),
        ("frame", chamfered_box((0.0, -0.10, 0.02), (0.04, 0.22, 0.05), 0.35), MAT_GUNMETAL),
        ("hammer", chamfered_box((0.0, 0.0, 0.05), (0.014, 0.03, 0.03), 0.35), MAT_GUNMETAL),
        ("trigger_guard", chamfered_box((0.0, -0.12, -0.058), (0.02, 0.14, 0.014), 0.3), MAT_GUNMETAL),
        ("guard_front", chamfered_box((0.0, -0.185, -0.04), (0.02, 0.012, 0.04), 0.3), MAT_GUNMETAL),
        ("grip_frame", chamfered_box((0.0, 0.0, -0.02), (0.03, 0.05, 0.05), 0.3), MAT_GUNMETAL),
        ("grip", oct_ring(0.0, 0.035, -0.05, 0.03, 0.028, 0.3)
                 + oct_ring(0.0, 0.06, -0.17, 0.027, 0.025, 0.35), MAT_GRIP),
        ("grip_butt", chamfered_box((0.0, 0.065, -0.18), (0.05, 0.05, 0.03), 0.35), MAT_GRIP),
    ]


def revolver_tris():
    """Triangle count of the revolver, from the convex hulls (pure Python)."""
    import faceted
    total = 0
    for _name, pts, _mat in make_revolver():
        _, tris = faceted.convex_hull(pts)
        total += len(tris)
    return total


def build_revolver_glb(repo_root=REPO_ROOT):
    """Export the revolver to video/assets/props/revolver.glb. Needs bpy."""
    import make_starter_monkey as msm  # imports bpy; only valid inside Blender
    msm._reset_scene()
    mats = []
    for idx in sorted(MATERIALS):
        name, hex_str, rough = MATERIALS[idx]
        mats.append(msm._material(name, hex_str, roughness=rough))
    obj, tris = msm._mesh_from_parts("revolver", make_revolver(), mats)
    path = os.path.join(repo_root, PROP_FILES["revolver"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    msm.export_glb(obj, path)
    return path, tris


if __name__ == "__main__":
    path, tris = build_revolver_glb()
    print(f"revolver: {tris} tris -> {path}")
