"""Part layout for the starter monkeys and the placeholder test map (pure Python).

Units are metres. The origin is the hips, the chest faces -Y, Z is up and the
arms hang straight down to the ground at z = -0.61 (fingertips). Every part is
a faceted convex solid from faceted.py. Materials: 0 = fur, 1 = face, 2 = accent.
"""
import random

from faceted import chamfered_box, oct_ring, tube

MAT_FUR, MAT_FACE, MAT_ACCENT = 0, 1, 2

VARIANTS = {
    # brown monkey with tan face
    "brown": {
        "fur": "#6B4423",
        "face": "#D9B38C",
        "accent": "#2B2F3A",   # eyes only
        "sigil": False,
    },
    # mystery monkey: dark fur, emerald accents
    "mystery": {
        "fur": "#2B2F3A",
        "face": "#2B2F3A",
        "accent": "#10B981",
        "sigil": True,
    },
    # mother monkey: the brown monkey, a little larger, lighter face, a faceted bow and hair tuft
    "mother": {
        "fur": "#6B4423",
        "face": "#E3C49A",
        "accent": "#2B2F3A",
        "sigil": False,
        "tuft": True,
        "scale": 1.1,          # applied to the exported mesh; the origin stays at the hips
    },
}


def monkey_parts(variant="brown"):
    """Return the list of (name, points, material) for one monkey variant."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant '{variant}'")
    sigil = VARIANTS[variant]["sigil"]
    parts = []

    # torso: three octagonal rings, chamfered
    parts.append(("hips", chamfered_box((0.0, 0.0, -0.02), (0.30, 0.22, 0.14), 0.3), MAT_FUR))
    parts.append(("torso", oct_ring(0, 0, -0.02, 0.17, 0.12) + oct_ring(0, 0, 0.16, 0.20, 0.14)
                  + oct_ring(0, 0, 0.34, 0.16, 0.12), MAT_FUR))
    if sigil:
        parts.append(("sigil", chamfered_box((0.0, -0.14, 0.20), (0.10, 0.03, 0.12), 0.35), MAT_ACCENT))

    # neck and head: faceted rings, brow ridge and muzzle as chamfered plates
    parts.append(("neck", oct_ring(0, 0, 0.32, 0.08, 0.07) + oct_ring(0, 0, 0.44, 0.08, 0.07), MAT_FUR))
    parts.append(("head", oct_ring(0, 0.0, 0.44, 0.15, 0.14) + oct_ring(0, 0.0, 0.56, 0.20, 0.18)
                  + oct_ring(0, 0.0, 0.68, 0.14, 0.13), MAT_FUR))
    parts.append(("brow", chamfered_box((0.0, -0.21, 0.575), (0.26, 0.07, 0.05), 0.4), MAT_FUR))
    parts.append(("forehead_face", chamfered_box((0.0, -0.17, 0.52), (0.22, 0.05, 0.18), 0.35), MAT_FACE))
    parts.append(("muzzle", chamfered_box((0.0, -0.23, 0.46), (0.16, 0.14, 0.12), 0.3), MAT_FACE))
    parts.append(("nose", chamfered_box((0.0, -0.31, 0.49), (0.06, 0.03, 0.04), 0.4), MAT_ACCENT))
    for s, name in ((1, "ear_L"), (-1, "ear_R")):
        parts.append((name, chamfered_box((s * 0.19, 0.0, 0.56), (0.05, 0.07, 0.09), 0.35), MAT_FUR))
    for s, name in ((1, "eye_L"), (-1, "eye_R")):
        parts.append((name, chamfered_box((s * 0.07, -0.19, 0.56), (0.05, 0.03, 0.03), 0.3), MAT_ACCENT))
    if VARIANTS[variant].get("tuft"):
        # hair tuft and bow on the crown: planar chamfered plates only
        parts.append(("tuft_base", chamfered_box((0.0, 0.03, 0.69), (0.09, 0.07, 0.05), 0.35), MAT_FUR))
        parts.append(("tuft_tip", chamfered_box((0.0, 0.05, 0.75), (0.05, 0.06, 0.08), 0.4), MAT_FUR))
        for s, name in ((1, "bow_R"), (-1, "bow_L")):
            parts.append((name, chamfered_box((s * 0.09, -0.01, 0.71), (0.08, 0.03, 0.06), 0.4), MAT_ACCENT))
        parts.append(("bow_knot", chamfered_box((0.0, -0.01, 0.71), (0.035, 0.04, 0.04), 0.35), MAT_ACCENT))

    # arms: shoulder, upper arm, forearm, wrist, chunky hand, fingers and thumb
    for s, side in ((1, "L"), (-1, "R")):
        parts.append((f"shoulder_{side}", tube((s * 0.12, 0.0, 0.30), (s * 0.22, 0.0, 0.28), 0.075, sides=6), MAT_FUR))
        parts.append((f"upper_arm_{side}", tube((s * 0.22, 0.0, 0.28), (s * 0.26, -0.02, 0.02), 0.065, sides=6), MAT_FUR))
        parts.append((f"forearm_{side}", tube((s * 0.26, -0.02, 0.02), (s * 0.27, -0.02, -0.40), 0.055, sides=6), MAT_FUR))
        parts.append((f"wrist_{side}", chamfered_box((s * 0.27, -0.02, -0.42), (0.09, 0.08, 0.06), 0.3), MAT_FUR))
        parts.append((f"hand_{side}", chamfered_box((s * 0.27, -0.03, -0.50), (0.14, 0.12, 0.14), 0.3), MAT_FUR))
        for i, dx in enumerate((-0.04, 0.0, 0.04)):
            x = s * 0.27 + dx * s
            parts.append((f"finger_{side}{i}", tube((x, -0.07, -0.55), (x, -0.07, -0.61), 0.022, sides=5, end_scale=0.6), MAT_FACE))
        parts.append((f"thumb_{side}", tube((s * 0.21, -0.06, -0.49), (s * 0.20, -0.09, -0.56), 0.025, sides=5, end_scale=0.6), MAT_FACE))
    return parts


def map_parts(seed=7):
    """Placeholder test map: a faceted ground slab, rocks and a climbable tree trunk.

    The ground top is at z = 0. Units are metres.
    """
    rng = random.Random(seed)
    parts = []
    parts.append(("ground", chamfered_box((0.0, 0.0, -0.5), (30.0, 30.0, 1.0), 0.08), 0))
    for i in range(6):
        x = rng.uniform(-6.0, 6.0)
        y = rng.uniform(-6.0, 3.0)
        if abs(x) < 1.5 and abs(y) < 1.5:
            x += 3.0
        w = rng.uniform(0.5, 1.2)
        h = rng.uniform(0.3, 0.8)
        pts = chamfered_box((x, y, h / 2.0), (w, w * rng.uniform(0.7, 1.0), h), 0.3)
        parts.append((f"rock_{i}", pts, 1))
    # tree trunk to climb: octagonal, with faceted knots (stubs) as hand holds
    trunk_pts = oct_ring(0.0, 4.5, 0.0, 0.55, 0.5, 0.25) + oct_ring(0.0, 4.5, 3.0, 0.5, 0.45, 0.25) \
        + oct_ring(0.0, 4.5, 6.0, 0.4, 0.38, 0.25)
    parts.append(("trunk", trunk_pts, 2))
    for i, z in enumerate((1.0, 1.9, 2.8, 3.7, 4.6, 5.5)):
        side = 1 if i % 2 == 0 else -1
        parts.append((f"knot_{i}", tube((side * 0.45, 4.5, z), (side * 0.85, 4.5, z + 0.25), 0.09, sides=6), 2))
    return parts
