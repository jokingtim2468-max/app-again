"""Render design previews of the starter monkeys (front, side, 3/4, back).

    /root/bpy-venv/bin/python video/blender/render_previews.py
    blender --background --python video/blender/render_previews.py

Writes video/assets/previews/<variant>_<view>.png at 540x960 (9:16 at half size).
Uses the same lights and backdrop as the real renders.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

import make_starter_monkey as msm
import scene
import starter_parts as sp

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(REPO, "video", "assets", "previews")

VIEWS = {"front": -90.0, "side": 0.0, "three_quarter": -45.0, "back": 90.0}


def render_view(obj, variant, view, azimuth_deg):
    sc = scene.setup_render("9:16", "eevee", scale=0.5, samples=16)
    # the monkey faces -Y, so azimuth -90 puts the camera in front of it
    dist = 2.6
    a = math.radians(azimuth_deg)
    centre = Vector((0.0, 0.0, 0.05))
    cam = scene.make_camera(f"cam_{view}", 50.0)
    cam.location = centre + Vector((dist * math.cos(a), dist * math.sin(a), 0.25))
    direction = centre - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.frame_set(1)
    sc.render.filepath = os.path.join(OUT, f"{variant}_{view}.png")
    bpy.ops.render.render(write_still=True)
    print("wrote", sc.render.filepath, flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    for variant in sp.VARIANTS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj, tris = msm.build_monkey(variant)
        scene.add_three_point_lighting((0.0, 0.0, 0.05))
        for view, az in VIEWS.items():
            render_view(obj, variant, view, az)
    return 0


if __name__ == "__main__":
    main()
