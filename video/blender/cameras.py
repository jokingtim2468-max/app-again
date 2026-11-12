"""Camera shot planning in pure Python (no bpy).

A shot's camera is planned as per-frame positions and look-at points, computed
from the character timelines. scene.py keys these onto a Blender camera and
turns the look-at points into rotations.

Shot types
----------
wide     static camera at a fixed offset from the target, looking at it.
follow   camera behind the character's facing. Its position is a spring that
         lags the desired spot, so it trails and settles when the character stops.
orbit    camera circles the target at a fixed distance. orbit_degrees is the
         total sweep, eased in and out.
closeup  camera a short distance in front of the character's face. A spring
         smooths the motion.
pov      handheld camera at the head, looking where the character faces. Low
         amplitude noise (sum of sines, deterministic) adds the handheld feel.
"""
import math
from dataclasses import dataclass, field

from motion import Samples, forward_of, left_of
from springs import Spring3D
from gait import smoothstep

DEFAULTS = {
    "wide": {"distance": 9.0, "height": 2.4, "lens": 35.0},
    "follow": {"distance": 3.2, "height": 1.2, "lag": 60.0, "lens": 35.0},
    "orbit": {"distance": 5.0, "height": 1.6, "lens": 40.0, "orbit_degrees": 90.0},
    "closeup": {"distance": 0.9, "height": 0.1, "lag": 90.0, "lens": 60.0},
    "pov": {"distance": 0.0, "height": 0.0, "lens": 28.0, "handheld": 0.5},
}


@dataclass
class CameraTrack:
    kind: str
    positions: list                # (x, y, z) per shot frame
    looks: list                    # (x, y, z) look-at point per shot frame
    lens: float = 35.0
    info: dict = field(default_factory=dict)

    @property
    def frames(self):
        return len(self.positions)


def _noise(t, seed):
    """Deterministic smooth noise in [-1, 1] built from three sines."""
    return (math.sin(1.7 * t + seed) * 0.5 + math.sin(2.9 * t + 2.0 * seed) * 0.3
            + math.sin(4.3 * t + 0.7 * seed) * 0.2)


def _head_point(root, yaw, dims_reach):
    fx, fy = forward_of(yaw)
    return (root[0] + fx * 0.12, root[1] + fy * 0.12, root[2] + 0.45 * dims_reach / 0.7)


def plan_camera(spec, timeline, shot_start, n, fps, dims_for, target_default):
    """Plan one shot.

    spec: the shot's camera dict from the job.
    timeline: {char_id: Samples} for the whole job (global frames, 0-based).
    shot_start: first global frame index of the shot (0-based).
    n: number of frames in the shot.
    dims_for: {char_id: Dims}.
    target_default: char id to aim at when the spec has no target.
    """
    kind = spec["type"]
    base = dict(DEFAULTS[kind])
    for key in base:
        if key in spec:
            base[key] = float(spec[key])
    if kind == "wide" and "distance" not in spec:
        base["distance"] = DEFAULTS["wide"]["distance"]

    target = spec.get("target", target_default)
    if isinstance(target, str):
        if target not in timeline:
            raise ValueError(f"camera target '{target}' is not a character")
        track_id = target
    else:
        track_id = None

    def sample(i):
        """Target root, yaw and reach at shot-local frame i (clamped to the timeline)."""
        if track_id is None:
            return tuple(target), 0.0, dims_for[target_default].reach
        s: Samples = timeline[track_id]
        g = min(s.n - 1, shot_start + i)
        return s.root[g], s.yaw[g], dims_for[track_id].reach

    reach = dims_for[track_id or target_default].reach
    if kind == "wide":
        p, _, _ = sample(0)
        pos = (p[0], p[1] - base["distance"], p[2] + base["height"])
        look = (p[0], p[1], p[2] + 0.6)
        return CameraTrack(kind, [pos] * n, [look] * n, base["lens"])

    if kind == "follow":
        desired, looks = [], []
        for i in range(n):
            p, yaw, _ = sample(i)
            fx, fy = forward_of(yaw)
            desired.append((p[0] - fx * base["distance"], p[1] - fy * base["distance"],
                            p[2] + base["height"]))
            looks.append((p[0], p[1], p[2] + 0.5))
        spring = Spring3D(stiffness=base["lag"], damping_ratio=1.0, value=desired[0])
        positions = [spring.step(d, 1.0 / fps) for d in desired]
        if base.get("handheld", 0.0):
            positions = _handheld(positions, base["handheld"] * 0.02, fps, seed=1.3)
        return CameraTrack(kind, positions, looks, base["lens"], info={"lag": base["lag"]})

    if kind == "orbit":
        p0, _, _ = sample(0)
        sweep = math.radians(float(spec.get("orbit_degrees", DEFAULTS["orbit"]["orbit_degrees"])))
        a0 = math.atan2(-1.0, 0.0)  # start the orbit from the camera's default side (-Y)
        positions, looks = [], []
        for i in range(n):
            p, _, _ = sample(i)
            u = smoothstep(i / float(max(1, n - 1)))
            a = a0 + sweep * u
            positions.append((p[0] + base["distance"] * math.cos(a),
                              p[1] + base["distance"] * math.sin(a),
                              p[2] + base["height"]))
            looks.append((p[0], p[1], p[2] + 0.6))
        return CameraTrack(kind, positions, looks, base["lens"], info={"sweep_deg": math.degrees(sweep)})

    if kind == "closeup":
        desired, looks = [], []
        for i in range(n):
            p, yaw, _ = sample(i)
            fx, fy = forward_of(yaw)
            face = (p[0] + fx * 0.25, p[1] + fy * 0.25, p[2] + 0.5)
            desired.append((face[0] + fx * base["distance"], face[1] + fy * base["distance"],
                            face[2] + base["height"]))
            looks.append(face)
        spring = Spring3D(stiffness=base["lag"], damping_ratio=1.0, value=desired[0])
        positions = [spring.step(d, 1.0 / fps) for d in desired]
        return CameraTrack(kind, positions, looks, base["lens"])

    if kind == "pov":
        positions, looks = [], []
        hh = float(base.get("handheld", 0.5))
        for i in range(n):
            p, yaw, _ = sample(i)
            head = _head_point(p, yaw, reach)
            fx, fy = forward_of(yaw)
            t = i / fps
            jitter = (0.012 * hh * _noise(t * 1.0, 0.3), 0.012 * hh * _noise(t * 1.1, 1.9),
                      0.010 * hh * _noise(t * 0.9, 4.1))
            pos = (head[0] + jitter[0], head[1] + jitter[1], head[2] + jitter[2])
            # the look target is far ahead, with a small yaw and pitch wobble
            wob = 0.03 * hh * _noise(t * 0.8, 2.2)
            wpitch = 0.02 * hh * _noise(t * 0.7, 5.5)
            ahead = 6.0
            lx, ly = left_of(yaw)
            look = (pos[0] + (fx + lx * wob) * ahead, pos[1] + (fy + ly * wob) * ahead,
                    pos[2] - 0.2 + wpitch * ahead)
            positions.append(pos)
            looks.append(look)
        return CameraTrack(kind, positions, looks, base["lens"], info={"handheld": hh})

    raise ValueError(f"unknown camera type '{kind}'")


def _handheld(positions, amp, fps, seed):
    out = []
    for i, p in enumerate(positions):
        t = i / fps
        out.append((p[0] + amp * _noise(t * 1.3, seed), p[1] + amp * _noise(t * 1.1, seed + 1.0),
                    p[2] + amp * 0.5 * _noise(t * 0.9, seed + 2.0)))
    return out
