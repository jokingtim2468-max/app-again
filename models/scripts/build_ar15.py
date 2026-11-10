"""Original procedural AR-15 style carbine. Units: meters. Muzzle points +X, bore axis at z=0.
Run: blender -b --python build_ar15.py -- <out_dir>
"""
import bpy, sys, os, math
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mlib import material, box, cyl, sph, loft, finalize, tris

# Real-world reference dims: 14.5in barrel + pinned muzzle device, total ~0.88 m stock extended.


def build(coll=None):
    blk = material("Rifle_Anodized", (0.035, 0.036, 0.04), 0.45, 0.6)
    poly = material("Rifle_Polymer", (0.025, 0.025, 0.027), 0.75)
    steel = material("Rifle_Steel", (0.02, 0.02, 0.022), 0.35, 0.9)
    dark = material("Rifle_Dark", (0.006, 0.006, 0.007), 0.8)
    glass = material("Rifle_Lens", (0.05, 0.15, 0.12), 0.05, 0.3)
    rub = material("Rifle_Rubber", (0.012, 0.012, 0.012), 0.95)
    P = []
    a = lambda o: P.append(o) or o
    k = dict(coll=coll)

    # --- receivers
    a(box("upper", (0.245, 0.030, 0.048), (0.045, 0, 0.0), mat=blk, **k))
    a(box("upper_ridge", (0.20, 0.034, 0.012), (0.06, 0, 0.012), mat=blk, **k))  # fence profile
    a(box("lower", (0.20, 0.029, 0.036), (0.03, 0, -0.042), mat=blk, **k))
    a(loft("magwell", [(-0.025, 0.095, 0.042, 0.016), (-0.085, 0.098, 0.043, 0.018), (-0.095, 0.099, 0.045, 0.019)], mat=blk, **k))
    a(box("lower_rear", (0.03, 0.029, 0.05), (-0.072, 0, -0.03), mat=blk, **k))
    a(box("dust_cover", (0.07, 0.003, 0.022), (0.065, -0.0165, -0.002), mat=blk, **k))
    a(box("brass_defl", (0.018, 0.012, 0.02), (0.02, -0.018, 0.008), mat=blk, **k))
    a(cyl("fwd_assist", 0.0075, 0.03, (-0.035, -0.02, 0.006), (0, 90, 25), mat=blk, seg=12, **k))
    a(box("charging_handle", (0.03, 0.05, 0.008), (-0.09, 0, 0.02), mat=blk, **k))
    a(box("selector", (0.022, 0.004, 0.007), (-0.03, 0.017, -0.038), (0, -20, 0), mat=steel, **k))
    a(box("bolt_catch", (0.012, 0.004, 0.02), (-0.005, 0.017, -0.03), mat=steel, **k))
    a(cyl("mag_release", 0.005, 0.006, (0.06, -0.017, -0.045), (90, 0, 0), mat=steel, seg=10, **k))
    a(cyl("takedown_pin", 0.004, 0.034, (-0.06, 0, -0.03), (90, 0, 0), mat=steel, seg=8, **k))
    a(cyl("pivot_pin", 0.004, 0.034, (0.12, 0, -0.03), (90, 0, 0), mat=steel, seg=8, **k))

    # --- fire control
    a(box("tg_bottom", (0.075, 0.020, 0.006), (0.01, 0, -0.086), mat=blk, **k))
    a(box("tg_front", (0.008, 0.012, 0.028), (0.046, 0, -0.072), mat=blk, **k))
    a(box("trigger", (0.005, 0.006, 0.024), (0.008, 0, -0.07), (0, 12, 0), mat=steel, **k))

    # --- pistol grip (raked back)
    a(loft("grip", [(-0.056, -0.034, 0.019, 0.0145), (-0.09, -0.047, 0.021, 0.016),
                    (-0.13, -0.061, 0.022, 0.0165), (-0.16, -0.071, 0.021, 0.0155), (-0.165, -0.072, 0.019, 0.015)],
            mat=poly, bev=0.004, **k))

    # --- magazine (curved 30-rd)
    secs = []
    for i in range(9):
        t = i / 8
        z = -0.03 - t * 0.19
        secs.append((z, 0.099 + 0.045 * t * t, 0.031 + 0.002 * t, 0.0115))
    a(loft("magazine", secs, mat=poly, bev=0.002, **k))
    a(box("mag_floor", (0.072, 0.027, 0.01), (0.146, 0, -0.223), mat=poly, **k))

    # --- buffer tube + stock
    a(cyl("buffer_tube", 0.0155, 0.19, (-0.165, 0, -0.006), (0, 90, 0), mat=blk, seg=16, **k))
    a(cyl("castle_nut", 0.019, 0.012, (-0.082, 0, -0.006), (0, 90, 0), mat=blk, seg=12, **k))
    a(loft("stock", [(-0.13, -0.005, 0.023, 0.018), (-0.17, -0.015, 0.035, 0.02), (-0.235, -0.0315, 0.0535, 0.021), (-0.292, -0.044, 0.068, 0.022), (-0.298, -0.044, 0.068, 0.022)],
            axis="x", mat=poly, bev=0.004, **k))
    a(box("stock_latch", (0.05, 0.012, 0.01), (-0.2, 0, -0.06), (0, 20, 0), mat=poly, **k))
    a(box("buttpad", (0.012, 0.046, 0.138), (-0.304, 0, -0.044), mat=rub, bev=0.003, **k))

    # --- top rail (receiver + handguard), with ribs
    a(box("rail_base", (0.60, 0.021, 0.008), (0.175, 0, 0.0285), mat=blk, **k))
    x = -0.07
    while x < 0.455:
        a(box("rail_rib", (0.0052, 0.022, 0.005), (x, 0, 0.034), mat=blk, bev=0.0006, **k))
        x += 0.01

    # --- M-LOK handguard (octagonal tube)
    hg = a(cyl("handguard", 0.0285, 0.29, (0.315, 0, 0.0), mat=blk, seg=8, bev=0.0015, **k))
    hg.rotation_mode = "ZYX"
    hg.rotation_euler = (0, math.radians(90), math.radians(22.5))
    a(cyl("hg_nut", 0.024, 0.012, (0.172, 0, 0), (0, 90, 0), mat=blk, seg=16, **k))
    import math as _m
    for i in range(6):
        sx = 0.2 + i * 0.048
        for ang in (-90, 90, 180, -135, 135):  # sides + bottom faces
            r = 0.0262
            yy = r * _m.sin(_m.radians(ang))
            zz = r * _m.cos(_m.radians(ang))
            a(box("mlok", (0.032, 0.0025, 0.0075), (sx, yy, zz), (ang, 0, 0), mat=dark, bev=0, **k))
    a(box("hg_stop", (0.03, 0.016, 0.022), (0.43, 0, -0.035), mat=poly, **k))  # hand stop

    # --- barrel + muzzle device
    a(cyl("barrel", 0.0095, 0.08, (0.49, 0, 0), (0, 90, 0), mat=steel, seg=16, **k))
    a(cyl("muzzle", 0.0115, 0.055, (0.555, 0, 0), (0, 90, 0), mat=steel, seg=16, **k))
    for i in range(3):
        for ang in (0, 60, -60):
            a(box("port", (0.007, 0.004, 0.003), (0.541 + i * 0.012, 0.0, 0.0), (ang, 0, 0), mat=dark, bev=0, **k))
    # port boxes sit on the surface: push outward
    for o in P[-9:]:
        import mathutils
        n = mathutils.Euler(o.rotation_euler).to_matrix() @ mathutils.Vector((0, 0, 1))
        o.location += n * 0.0105

    # --- sights
    a(box("front_sight_base", (0.022, 0.02, 0.012), (0.44, 0, 0.042), mat=blk, **k))
    a(box("front_sight_post", (0.008, 0.012, 0.03), (0.44, 0, 0.062), mat=blk, **k))
    a(box("rear_sight_base", (0.03, 0.022, 0.012), (-0.055, 0, 0.042), mat=blk, **k))
    a(box("rear_sight_ap", (0.008, 0.024, 0.028), (-0.06, 0, 0.06), mat=blk, **k))

    # --- red dot optic on riser
    a(box("optic_mount", (0.045, 0.03, 0.024), (0.06, 0, 0.048), mat=blk, **k))
    a(cyl("optic_tube", 0.0205, 0.055, (0.06, 0, 0.078), (0, 90, 0), mat=blk, seg=20, bev=0.001, **k))
    a(cyl("optic_hood", 0.022, 0.012, (0.092, 0, 0.078), (0, 90, 0), mat=blk, seg=20, **k))
    a(cyl("optic_lens_f", 0.0175, 0.003, (0.098, 0, 0.078), (0, 90, 0), mat=glass, seg=20, **k))
    a(cyl("optic_lens_r", 0.0175, 0.003, (0.0335, 0, 0.078), (0, 90, 0), mat=glass, seg=20, **k))
    a(cyl("optic_turret_t", 0.008, 0.012, (0.06, 0, 0.102), mat=blk, seg=12, **k))
    a(cyl("optic_turret_s", 0.008, 0.012, (0.06, -0.026, 0.078), (90, 0, 0), mat=blk, seg=12, **k))

    # --- sling mounts
    a(cyl("qd_rear", 0.007, 0.01, (-0.085, 0.022, -0.006), (90, 0, 0), mat=steel, seg=10, **k))
    a(box("qd_front", (0.02, 0.008, 0.012), (0.41, 0.03, 0.0), mat=blk, **k))

    o = finalize(P, "AR15_Carbine")
    o["model_info"] = "Original procedural AR-15 style carbine; real-world scale (m); muzzle +X"
    return o


if __name__ == "__main__":
    out = sys.argv[-1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = build()
    print("AR15_TRIS", tris(o), [round(d, 3) for d in o.dimensions])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "AR15_Carbine.blend"))
