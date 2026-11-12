"""Procedural motion library for the legless monkeys.

Two layers:

1. Sample generators (pure Python, testable without Blender). Each action takes
   the character's current state and returns Samples: per-frame root position,
   yaw, hand targets with lock flags, chest lean and head angles. Hands are
   pinned (identical position every frame) while locked, so they never slide.
   Torso and head secondary motion comes from springs in springs.py.

2. Blender keyframing (apply_samples). Samples become keyframes on the root
   object, the hand IK empties and the spine/head pose bones. Keys are Bezier
   with AUTO_CLAMPED handles, so there is no linear interpolation.

Coordinates are Blender world units: metres, Z up. The chest faces -Y at yaw 0.
Left is +X and right is -X for a character facing -Y, matching Unity's Left/Right.
"""
import math
from dataclasses import dataclass, field

from gait import Clip, GaitParams, plan_arm_swing, plan_climb, smoothstep
from springs import Spring1D, accelerations, lean_from_acceleration, simulate, simulate_vec

try:  # bpy is only present inside Blender
    import bpy  # type: ignore
except ImportError:  # pragma: no cover - exercised in plain Python
    bpy = None


ACTIONS = {
    "idle": {"required": [], "optional": ["duration"]},
    "arm_swing_locomotion": {"required": ["to"], "optional": ["duration", "speed", "max_swing_deg", "lift"]},
    "climb": {"required": [], "optional": ["points", "target", "height", "frames_per_grab", "standoff"]},
    "jump_fling": {"required": ["to"], "optional": ["duration", "height"]},
    "look_around": {"required": [], "optional": ["duration", "yaws_deg"]},
    "wave": {"required": [], "optional": ["duration", "hand", "count"]},
    "scared_recoil": {"required": [], "optional": ["duration", "distance"]},
    "celebrate": {"required": [], "optional": ["duration", "cycles"]},
    "aim": {"required": [], "optional": ["target_character", "target", "hold"]},
    "shoot": {"required": ["target_character"], "optional": ["hold"]},
    "hit_fall": {"required": ["from"], "optional": ["duration"]},
    "lower_arm": {"required": [], "optional": ["duration"]},
}


def validate_action(name, params):
    """Raise ValueError when an action name or its params are wrong."""
    if name not in ACTIONS:
        raise ValueError(f"unknown action '{name}'. Known: {', '.join(sorted(ACTIONS))}")
    spec = ACTIONS[name]
    params = params or {}
    for key in spec["required"]:
        if key not in params:
            raise ValueError(f"action '{name}' needs params.{key}")
    allowed = set(spec["required"]) | set(spec["optional"])
    for key in params:
        if key not in allowed:
            raise ValueError(f"action '{name}' has no param '{key}' (allowed: {sorted(allowed)})")
    if "duration" in params and not (0.1 <= float(params["duration"]) <= 120):
        raise ValueError(f"action '{name}' duration must be 0.1 to 120 seconds")
    for key in ("to",):
        if key in params and len(params[key]) != 3:
            raise ValueError(f"action '{name}' params.{key} must be [x, y, z]")
    if name == "climb":
        has_points, has_target = "points" in params, "target" in params
        if has_points == has_target:
            raise ValueError("climb needs exactly one of params.points or params.target (+ params.height)")
        if has_points:
            if not params["points"] or any(len(p) != 3 for p in params["points"]):
                raise ValueError("climb params.points must be a non-empty list of [x, y, z]")
        else:
            if len(params["target"]) != 3:
                raise ValueError("climb params.target must be [x, y, z]")
            if "height" not in params or float(params["height"]) <= 0:
                raise ValueError("climb with params.target needs a positive params.height (metres)")
    if "hand" in params and params["hand"] not in ("L", "R"):
        raise ValueError("wave params.hand must be 'L' or 'R'")
    if "hold" in params and not (0.0 <= float(params["hold"]) <= 30.0):
        raise ValueError(f"action '{name}' hold must be 0 to 30 seconds")
    if name == "aim":
        has_char, has_point = "target_character" in params, "target" in params
        if has_char == has_point:
            raise ValueError("aim needs exactly one of params.target_character or params.target [x, y, z]")
        if has_point and len(params["target"]) != 3:
            raise ValueError("aim params.target must be [x, y, z]")
    if name == "shoot" and not isinstance(params["target_character"], str):
        raise ValueError("shoot params.target_character must be a character id")
    if name == "hit_fall" and len(params["from"]) != 3:
        raise ValueError("hit_fall params.from must be [x, y, z], the shooter's position")
    return True


@dataclass
class Dims:
    """Measured from the rig. reach = root-to-hand distance at rest."""
    reach: float = 0.7
    lateral: float = 0.2          # shoulder offset used for hand rest points
    clearance: float = 0.02       # hands sit this far above the surface
    shoulder_up: float = 0.28     # shoulder height above the hips (root)
    arm_len: float = 0.5          # shoulder to wrist with the arm straight

    @property
    def drop(self):
        return math.sqrt(max(0.0, self.reach ** 2 - self.lateral ** 2))


@dataclass
class CharState:
    root: tuple
    yaw: float
    hands: dict                    # {"L": (x,y,z), "R": (x,y,z)} locked positions

    @classmethod
    def at_start(cls, ground_point, yaw_deg, dims, ground_fn=None):
        gx, gy, gz = ground_point
        root = (gx, gy, gz + dims.reach)
        yaw = math.radians(yaw_deg)
        st = cls(root=root, yaw=yaw, hands={})
        st.hands = rest_hands(root, yaw, dims, ground_fn)
        return st


@dataclass
class Samples:
    root: list = field(default_factory=list)     # (x, y, z) per frame
    yaw: list = field(default_factory=list)      # radians
    hands: dict = field(default_factory=lambda: {"L": [], "R": []})
    locked: dict = field(default_factory=lambda: {"L": [], "R": []})
    lean: list = field(default_factory=list)     # chest pitch, +forward
    head: list = field(default_factory=list)     # (pitch, yaw) radians
    events: list = field(default_factory=list)   # {"kind", "frame"} with frame local to these samples
    look: list = field(default_factory=list)     # world look-target point per frame, or None (not keyed)

    @property
    def n(self):
        return len(self.root)

    def extend(self, other):
        base = self.n
        for e in other.events:
            self.events.append(dict(e, frame=e["frame"] + base))
        other_look = other.look if len(other.look) == other.n else [None] * other.n
        self.look = self.look[:base] + [None] * (base - len(self.look)) + list(other_look)
        self.root.extend(other.root)
        self.yaw.extend(other.yaw)
        self.lean.extend(other.lean)
        self.head.extend(other.head)
        for h in ("L", "R"):
            self.hands[h].extend(other.hands[h])
            self.locked[h].extend(other.locked[h])
        return self

    def truncate(self, n):
        self.events = [e for e in self.events if e["frame"] < n]
        self.look = self.look[:n]
        self.root = self.root[:n]
        self.yaw = self.yaw[:n]
        self.lean = self.lean[:n]
        self.head = self.head[:n]
        for h in ("L", "R"):
            self.hands[h] = self.hands[h][:n]
            self.locked[h] = self.locked[h][:n]
        return self

    def last_state(self, dims):
        st = CharState(root=self.root[-1], yaw=self.yaw[-1], hands={})
        st.hands = {h: self.hands[h][-1] for h in ("L", "R")}
        return st


def forward_of(yaw):
    """Horizontal forward vector for a yaw (0 faces -Y)."""
    return (math.sin(yaw), -math.cos(yaw))


def left_of(yaw):
    """Character's left in world XY (0 faces -Y gives +X)."""
    fx, fy = forward_of(yaw)
    return (-fy, fx)


def yaw_towards(dx, dy):
    return math.atan2(dx, -dy)


def rest_hands(root, yaw, dims, ground_fn=None):
    lx, ly = left_of(yaw)
    out = {}
    for side, s in (("L", 1.0), ("R", -1.0)):
        x = root[0] + lx * dims.lateral * s
        y = root[1] + ly * dims.lateral * s
        gz = _ground(ground_fn, x, y, root[2] - dims.reach)
        out[side] = (x, y, gz + dims.clearance)
    return out


def _ground(ground_fn, x, y, fallback):
    if ground_fn is None:
        return fallback
    z = ground_fn(x, y)
    return fallback if z is None else float(z)


def _breath_samples(n, fps, t0=0.0):
    lean, head = [], []
    for i in range(n):
        t = (t0 + i) / fps
        lean.append(0.03 * math.sin(2 * math.pi * t / 2.6))
        head.append((0.0, 0.05 * math.sin(2 * math.pi * t / 5.3)))
    return lean, head


def _hold_hands(state):
    return {h: [state.hands[h]] for h in ("L", "R")}


def _pinned(state, n):
    s = Samples()
    for h in ("L", "R"):
        s.hands[h] = [state.hands[h]] * n
        s.locked[h] = [True] * n
    return s


def _frames(seconds, fps):
    return max(2, int(round(float(seconds) * fps)))


def _key_path(keys, n):
    """Smooth path through (frame, pos) keys. Returns list of positions per frame 0..n-1."""
    out = []
    for i in range(n):
        for (f0, p0), (f1, p1) in zip(keys, keys[1:]):
            if f0 <= i <= f1:
                u = 0.0 if f1 == f0 else (i - f0) / float(f1 - f0)
                if u <= 0.0:
                    out.append(tuple(p0))
                elif u >= 1.0:
                    out.append(tuple(p1))   # exact at keys, so locks stay bit-identical
                else:
                    s = smoothstep(u)
                    out.append(tuple(a + (b - a) * s for a, b in zip(p0, p1)))
                break
        else:
            out.append(keys[-1][1] if i >= keys[-1][0] else keys[0][1])
    return out


# ---------------------------------------------------------------------------
# actions (pure sample generators)
# ---------------------------------------------------------------------------

def idle(state, dims, fps, duration, ground_fn=None):
    n = _frames(duration, fps)
    s = _pinned(state, n)
    s.root = []
    for i in range(n):
        bob = 0.006 * math.sin(2 * math.pi * (i / fps) / 2.6)
        s.root.append((state.root[0], state.root[1], state.root[2] + bob))
    s.yaw = [state.yaw] * n
    s.lean, s.head = _breath_samples(n, fps)
    return s


def _gait_params(dims, params):
    return GaitParams(arm_reach=dims.reach,
                      max_swing_deg=float(params.get("max_swing_deg", 35.0)),
                      speed=float(params.get("speed", 1.2)),
                      lift=float(params.get("lift", 0.7)),
                      hand_clearance=dims.clearance).validate()


def arm_swing_locomotion(state, dims, fps, params, ground_fn=None):
    """Hand-over-hand swing to params.to. Returns (Samples, planner info)."""
    to = params["to"]
    gp = _gait_params(dims, params)
    ground_z = state.root[2] - dims.reach
    start = (state.root[0], state.root[1], ground_z)
    goal = (float(to[0]), float(to[1]), ground_z)
    duration = float(params["duration"]) if "duration" in params else None
    clip = plan_arm_swing(start, goal, state.hands, fps, gp, ground_fn=ground_fn,
                          duration_s=duration)
    s = _from_clip(clip)
    s.yaw = _turn_yaw(state.yaw, yaw_towards(*clip.facing), s.n, fps)
    s.lean, s.head = _torso_from_motion(s, fps)
    return s, clip.info


def climb_points_from_target(target, height, reach):
    """Grab points (Z up) for a climb that ends at target and starts `height` metres below it.

    The wall sits at the target's x and y. Hands alternate, spread +/- 0.22 m sideways,
    and each grab is 0.55 x reach above the previous one, so neighbouring grabs stay in reach.
    """
    tx, ty, tz = (float(c) for c in target)
    height = float(height)
    if height <= 0:
        raise ValueError("climb height must be > 0")
    step = 0.55 * reach
    n = max(2, int(math.ceil(height / step)) + 1)
    z0 = tz - height
    pts = []
    for k in range(n):
        z = z0 + (tz - z0) * k / float(n - 1)
        side = 0.22 if k % 2 == 0 else -0.22
        pts.append((tx + side, ty, z))
    return pts


def climb(state, dims, fps, params, ground_fn=None):
    """Grab successive points on a surface, alternating hands. Returns (Samples, info).

    Give either params.points (a list of [x, y, z] grabs) or params.target + params.height.
    """
    if "points" in params:
        points = [tuple(float(c) for c in p) for p in params["points"]]
    else:
        points = climb_points_from_target(params["target"], params["height"], dims.reach)
    gp = GaitParams(arm_reach=dims.reach, hand_clearance=dims.clearance,
                    standoff=float(params.get("standoff", 0.2))).validate()
    fpg = params.get("frames_per_grab")
    clip = plan_climb(state.root, points, state.hands, fps, gp,
                      frames_per_grab=int(fpg) if fpg else None)
    s = _from_clip(clip)
    # the chest turns to face the wall (the centre of the grabs), from the current heading
    gx = sum(p[0] for p in points) / len(points) - state.root[0]
    gy = sum(p[1] for p in points) / len(points) - state.root[1]
    face = yaw_towards(gx, gy) if math.hypot(gx, gy) > 1e-6 else state.yaw
    s.yaw = _turn_yaw(state.yaw, face, s.n, fps)
    s.lean, s.head = _breath_samples(s.n, fps)
    return s, clip.info


def _from_clip(clip: Clip):
    s = Samples()
    s.root = list(clip.root)
    s.hands = {h: list(clip.hands[h]) for h in ("L", "R")}
    s.locked = {h: list(clip.locked[h]) for h in ("L", "R")}
    s.yaw = [yaw_towards(*clip.facing)] * clip.frames
    return s


def _turn_yaw(prev, new, n, fps, turn_s=0.35):
    """Ease yaw from prev to new over turn_s seconds, taking the shorter way round."""
    d = (new - prev + math.pi) % (2 * math.pi) - math.pi
    frames = max(1, int(turn_s * fps))
    return [prev + d * smoothstep(min(1.0, i / float(frames))) for i in range(n)]


def _torso_from_motion(s: Samples, fps):
    """Chest lean springs against forward acceleration, and a lagging head yaw."""
    if s.n < 3:
        return [0.0] * s.n, [(0.0, 0.0)] * s.n
    ax = accelerations([p[0] for p in s.root], fps)
    ay = accelerations([p[1] for p in s.root], fps)
    fwd, side = [], []
    for i in range(s.n):
        fx, fy = forward_of(s.yaw[i])
        lx, ly = left_of(s.yaw[i])
        fwd.append(ax[i] * fx + ay[i] * fy)
        side.append(ax[i] * lx + ay[i] * ly)
    lean = lean_from_acceleration(fwd, gain=0.012, max_angle=0.22, fps=fps,
                                  stiffness=70.0, damping_ratio=1.0)
    yaw = simulate([-0.02 * a for a in side], fps, stiffness=50.0, damping_ratio=1.0)
    return lean, [(0.0, max(-0.25, min(0.25, y))) for y in yaw]


def jump_fling(state, dims, fps, params, ground_fn=None):
    """Ballistic hop to params.to. Arms fling out, then both hands plant at the landing."""
    to = params["to"]
    N = _frames(params.get("duration", 1.2), fps)
    height = float(params.get("height", 0.6))
    gx, gy = float(to[0]), float(to[1])
    gz = _ground(ground_fn, gx, gy, float(to[2]))
    target_root = (gx, gy, gz + dims.reach)
    t_land = int(round(0.72 * N))
    fx, fy = forward_of(state.yaw)
    lx, ly = left_of(state.yaw)
    s = Samples()
    for h, side in (("L", 1.0), ("R", -1.0)):
        launch = (state.root[0] + lx * 0.5 * side + fx * 0.45,
                  state.root[1] + ly * 0.5 * side + fy * 0.45,
                  state.root[2] + 0.2)
        px, py = gx + lx * dims.lateral * side, gy + ly * dims.lateral * side
        plant = (px, py, _ground(ground_fn, px, py, gz) + dims.clearance)
        keys = [(0, state.hands[h]), (int(0.3 * N), launch), (int(0.6 * N), launch), (t_land, plant)]
        track = _key_path(keys, N)
        s.hands[h] = [track[i] if i < t_land else plant for i in range(N)]
        s.locked[h] = [i >= t_land for i in range(N)]
    s.root = []
    for i in range(N):
        # the body reaches the landing spot by t_land, then holds there while the hands plant
        u = min(1.0, i / float(max(1, t_land)))
        x = state.root[0] + (target_root[0] - state.root[0]) * u
        y = state.root[1] + (target_root[1] - state.root[1]) * u
        z = state.root[2] + (target_root[2] - state.root[2]) * u + 4.0 * height * u * (1.0 - u)
        s.root.append((x, y, z))
    dx, dy = target_root[0] - state.root[0], target_root[1] - state.root[1]
    new_yaw = yaw_towards(dx, dy) if math.hypot(dx, dy) > 1e-6 else state.yaw
    s.yaw = _turn_yaw(state.yaw, new_yaw, N, fps)
    s.lean = []
    for i in range(N):
        u = i / float(max(1, N - 1))
        # chest pitches up on take-off, forward on landing
        s.lean.append(0.15 * math.sin(math.pi * u) * (1.0 - 2.0 * u))
    s.head = [(-0.15 * math.sin(math.pi * i / float(max(1, N - 1))), 0.0) for i in range(N)]
    return s


def look_around(state, dims, fps, params, ground_fn=None):
    """Head turns through params.yaws_deg, held still by the hands, with a spring lag."""
    N = _frames(params.get("duration", 2.5), fps)
    yaws = [math.radians(a) for a in params.get("yaws_deg", [-45, 40, -20, 0])]
    seg = max(1, N // len(yaws))
    targets = [yaws[min(len(yaws) - 1, i // seg)] for i in range(N)]
    head_yaw = simulate(targets, fps, stiffness=40.0, damping_ratio=1.0)
    s = _pinned(state, N)
    s.root = [state.root] * N
    s.yaw = [state.yaw] * N
    s.lean, _ = _breath_samples(N, fps)
    s.head = [(0.0, max(-1.2, min(1.2, y))) for y in head_yaw]
    return s


def wave(state, dims, fps, params, ground_fn=None):
    """One hand rises to shoulder height and waves side to side. The other hand stays planted."""
    N = _frames(params.get("duration", 2.0), fps)
    hand = params.get("hand", "R")
    count = int(params.get("count", 3))
    other = "L" if hand == "R" else "R"
    side = 1.0 if hand == "L" else -1.0
    lx, ly = left_of(state.yaw)
    fx, fy = forward_of(state.yaw)
    raised = (state.root[0] + lx * side * dims.reach * 0.75 + fx * 0.15,
              state.root[1] + ly * side * dims.reach * 0.75 + fy * 0.15,
              state.root[2] + dims.reach * 0.55)
    t_up, t_down = int(0.25 * N), int(0.85 * N)
    track = _key_path([(0, state.hands[hand]), (t_up, raised), (t_down, raised),
                       (N - 1, state.hands[hand])], N)
    s = _pinned(state, N)
    s.hands[hand], s.locked[hand] = [], []
    for i in range(N):
        x, y, z = track[i]
        if t_up <= i <= t_down:
            ph = 2.0 * math.pi * count * (i - t_up) / float(max(1, t_down - t_up))
            x += lx * 0.10 * math.sin(ph)
            y += ly * 0.10 * math.sin(ph)
        s.hands[hand].append((x, y, z))
        s.locked[hand].append(False)
    s.root = [state.root] * N
    s.yaw = [state.yaw] * N
    s.lean, _ = _breath_samples(N, fps)
    s.head = [(0.0, -0.2 * side if t_up <= i <= t_down else 0.0) for i in range(N)]
    s.hands[other] = [state.hands[other]] * N
    s.locked[other] = [True] * N
    return s


def scared_recoil(state, dims, fps, params, ground_fn=None):
    """Snap back by `distance`, hands up in front, chest pulls back, then a small shiver."""
    N = _frames(params.get("duration", 1.0), fps)
    dist = float(params.get("distance", 0.5))
    fx, fy = forward_of(state.yaw)
    lx, ly = left_of(state.yaw)
    back = (state.root[0] - fx * dist, state.root[1] - fy * dist)
    t_back = max(2, int(0.3 * N))
    t_land = int(0.7 * N)
    s = Samples()
    for i in range(N):
        k = smoothstep(min(1.0, i / float(t_back)))
        x = state.root[0] + (back[0] - state.root[0]) * k
        y = state.root[1] + (back[1] - state.root[1]) * k
        z = state.root[2] + 0.08 * math.sin(math.pi * min(1.0, i / float(t_back)))
        s.root.append((x, y, z))
    # the hands step back with the body, so they re-plant inside reach of the new root
    step_x, step_y = back[0] - state.root[0], back[1] - state.root[1]
    for h, side in (("L", 1.0), ("R", -1.0)):
        ref = state.hands[h]
        plant = (ref[0] + step_x, ref[1] + step_y, ref[2])
        raised = (back[0] + fx * 0.25 + lx * 0.12 * side,
                  back[1] + fy * 0.25 + ly * 0.12 * side,
                  state.root[2] - dims.reach * 0.2)
        track = _key_path([(0, ref), (t_back, raised), (t_land, plant)], N)
        s.hands[h] = [track[i] if i < t_land else plant for i in range(N)]
        s.locked[h] = [i >= t_land for i in range(N)]
    s.yaw = [state.yaw] * N
    lean = []
    for i in range(N):
        if i < t_land:
            lean.append(-0.2 * smoothstep(min(1.0, i / float(t_back))))
        else:
            lean.append(-0.2 * (1.0 - smoothstep((i - t_land) / float(max(1, N - t_land)))))
    shiver = [0.02 * math.sin(2 * math.pi * 14.0 * i / fps) if i < t_land else 0.0 for i in range(N)]
    s.lean = [a + b for a, b in zip(lean, shiver)]
    s.head = [(-0.2, 0.0)] * N
    return s


def celebrate(state, dims, fps, params, ground_fn=None):
    """Both arms up in a V, the body hops, the head rocks side to side.

    Timeline: arms rise, hold up while the body hops, then lower to rest. A hand
    locks only once it is back on the rest point.
    """
    N = _frames(params.get("duration", 2.2), fps)
    cycles = int(params.get("cycles", 2))
    lx, ly = left_of(state.yaw)
    t_up = int(0.2 * N)
    t_hold_end = int(0.7 * N)
    t_land = int(0.85 * N)
    s = Samples()
    s.root = []
    for i in range(N):
        bounce = 0.0
        if t_up <= i <= t_hold_end:
            ph = math.pi * cycles * (i - t_up) / float(max(1, t_hold_end - t_up))
            bounce = 0.1 * abs(math.sin(ph))
        s.root.append((state.root[0], state.root[1], state.root[2] + bounce))
    for h, side in (("L", 1.0), ("R", -1.0)):
        up = (state.root[0] + lx * dims.reach * 0.7 * side,
              state.root[1] + ly * dims.reach * 0.7 * side,
              state.root[2] + dims.reach * 0.95)
        track = _key_path([(0, state.hands[h]), (t_up, up), (t_hold_end, up), (t_land, state.hands[h])], N)
        out = []
        for i in range(N):
            x, y, z = track[i]
            if t_up <= i <= t_hold_end:
                w = 0.03 * math.sin(2.0 * math.pi * cycles * (i - t_up) / float(max(1, t_hold_end - t_up)))
                x, y = x + lx * w, y + ly * w
            out.append((x, y, z))
        s.hands[h] = out
        s.locked[h] = [i >= t_land for i in range(N)]
    s.yaw = [state.yaw] * N
    lean = []
    for i in range(N):
        if i < t_hold_end:
            lean.append(0.12 * smoothstep(min(1.0, i / float(max(1, t_up)))))
        else:
            lean.append(0.12 * (1.0 - smoothstep((i - t_hold_end) / float(max(1, N - t_hold_end)))))
    s.lean = lean
    s.head = [(-0.25 if t_up <= i < t_hold_end else 0.0,
               0.2 * math.sin(2.0 * math.pi * cycles * i / float(max(1, N)))) for i in range(N)]
    return s


# ---------------------------------------------------------------------------
# gun actions: aim, shoot, hit_fall, lower_arm
# ---------------------------------------------------------------------------

AIM_RISE_S = 0.45          # seconds for the raised arm to reach the aim pose
AIM_LEAN = 0.06            # chest lean toward the target, radians
AIM_LOOK_STIFFNESS = 60.0  # the look target springs from straight ahead to the aim point
HEAD_HEIGHT = 0.8          # eye line above the hips, as a multiple of the reach
FIRE_POST_S = 0.2          # frames after the shot: a 3-frame kick, then the spring settles
KICK_UP = 0.07             # hand kick, metres
KICK_BACK = 0.03           # hand kick toward the shooter's back, metres
JOLT_LEAN = 0.12           # torso jolt on the fire frame, radians
RECOIL_S = 0.12            # the hit pushes the body away
RECOIL_DIST = 0.18         # metres
FALL_S = 0.8               # the torso tips and falls, ease-in
FALL_DIST = 0.22           # extra metres the body travels while falling
FALL_LEAN = 1.45           # torso angle when lying down, radians (negative tips backward)
RECOIL_LEAN = 0.25         # torso angle during the recoil, radians
LIE_HIP_HEIGHT = 0.14      # hips above the ground when lying
BOUNCE_SPEED = 0.6         # landing bounce: initial speed of the spring, m/s
LIMP_SIDE = 0.22           # hands land this far to each side of the body
LIMP_BACK = 0.12           # hands land this far behind the body


def _wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _shift(p, direction, dist):
    return (p[0] + direction[0] * dist, p[1] + direction[1] * dist, p[2] + direction[2] * dist)


def _shoulder(root, yaw, dims, side):
    """World position of a shoulder: lateral offset from the root, raised by shoulder_up."""
    lx, ly = left_of(yaw)
    s = 1.0 if side == "L" else -1.0
    return (root[0] + lx * dims.lateral * s, root[1] + ly * dims.lateral * s,
            root[2] + dims.shoulder_up)


def _head_point(state, dims):
    return (state.root[0], state.root[1], state.root[2] + HEAD_HEIGHT * dims.reach)


def resolve_target(params, ctx):
    """The aim point: params.target, or the head of params.target_character at shot start."""
    if "target" in params:
        return tuple(float(c) for c in params["target"])
    cid = params["target_character"]
    heads = (ctx or {}).get("head_points") or {}
    if cid not in heads:
        raise ValueError(f"no position is known for target_character '{cid}'")
    return tuple(heads[cid])


def aim(state, dims, fps, params, ground_fn=None, ctx=None):
    """Raise the right arm (IK) to point at the target, turn the head to it, lean a little.

    The hand moves to a point on the line from the shoulder to the target, at 80 per cent
    of the arm length, so the arm stays inside its reach. The left hand stays planted.
    """
    T = resolve_target(params, ctx)
    n_rise = _frames(AIM_RISE_S, fps)
    n_hold = max(0, int(round(float(params.get("hold", 0.6)) * fps)))
    N = n_rise + n_hold
    S = _shoulder(state.root, state.yaw, dims, "R")
    d = (T[0] - S[0], T[1] - S[1], T[2] - S[2])
    dist = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    if dist < 1e-6:
        fx, fy = forward_of(state.yaw)
        d, dist = (fx, fy, 0.0), 1.0
    u = (d[0] / dist, d[1] / dist, d[2] / dist)
    reach_len = min(0.8 * dims.arm_len, 0.9 * dist)
    H = [S[i] + u[i] * reach_len for i in range(3)]
    gz = _ground(ground_fn, H[0], H[1], state.root[2] - dims.reach)
    H[2] = max(H[2], gz + dims.clearance + 0.05)
    H = tuple(H)

    s = Samples()
    s.root = [state.root] * N
    s.yaw = [state.yaw] * N
    s.hands["L"] = [state.hands["L"]] * N
    s.locked["L"] = [True] * N
    s.hands["R"] = _key_path([(0, state.hands["R"]), (n_rise, H), (N - 1, H)], N)
    s.locked["R"] = [False] * N

    # the head looks at the target through the rig's look target (see scene/run). The look target
    # starts straight ahead of the head and springs to the aim point, so the head lags and settles.
    hp = _head_point(state, dims)
    fx, fy = forward_of(state.yaw)
    s.look = simulate_vec([T] * N, fps, stiffness=AIM_LOOK_STIFFNESS, damping_ratio=1.0,
                          initial=_shift(hp, (fx, fy, 0.0), 2.0))
    s.head = [(0.0, 0.0)] * N
    s.lean = simulate([AIM_LEAN] * N, fps, stiffness=70.0, damping_ratio=1.0, initial=0.0)
    info = {"aim_distance_m": round(dist, 3), "aim_frames": N}
    return s, info


def shoot(state, dims, fps, params, ground_fn=None, ctx=None):
    """Aim, then fire on the frame after the aim. The fire frame carries a muzzle-flash event.

    After the fire frame: the hand kicks up for three frames, the torso jolts back, and
    springs settle both over FIRE_POST_S.
    """
    hold = float(params.get("hold", 0.35))
    a, _ = aim(state, dims, fps, {"target_character": params["target_character"], "hold": hold},
               ground_fn, ctx)
    fire = a.n
    M = _frames(FIRE_POST_S, fps)
    kick = simulate([1.0 if i < 3 else 0.0 for i in range(M)], fps, stiffness=500.0,
                    damping_ratio=0.6, initial=0.0)
    jolt = simulate([-1.0 if i < 3 else 0.0 for i in range(M)], fps, stiffness=160.0,
                    damping_ratio=0.5, initial=0.0)
    fx, fy = forward_of(state.yaw)
    H = a.hands["R"][-1]
    s = Samples()
    s.extend(a)
    base_lean = a.lean[-1]
    for i in range(M):
        k, j = kick[i], jolt[i]
        s.root.append(state.root)
        s.yaw.append(state.yaw)
        s.hands["L"].append(a.hands["L"][-1])
        s.locked["L"].append(True)
        s.hands["R"].append((H[0] - fx * KICK_BACK * k, H[1] - fy * KICK_BACK * k, H[2] + KICK_UP * k))
        s.locked["R"].append(False)
        s.lean.append(base_lean + JOLT_LEAN * j)
        s.head.append((0.0, 0.0))
    s.look = list(s.look) + [a.look[-1]] * M
    s.events.append({"kind": "muzzle_flash", "frame": fire, "hand": "R"})
    return s, {"fire_frame": fire, "fire_s": round(fire / float(fps), 3)}


def hit_fall(state, dims, fps, params, ground_fn=None):
    """Recoil away from params.from, then the torso tips over and the body falls, no blood.

    Timeline: 0 to RECOIL_S the body is pushed back and the chest turns to face the shooter.
    Then the torso tips back over FALL_S with ease-in. The hips land on the ground and a
    spring bounce settles them. The arms go limp: the hands drop to the ground beside the body.
    """
    src = params["from"]
    N = _frames(params.get("duration", 2.0), fps)
    rx, ry = state.root[0] - float(src[0]), state.root[1] - float(src[1])
    dist = math.hypot(rx, ry)
    if dist > 1e-6:
        ax, ay = rx / dist, ry / dist            # away from the shooter
    else:
        fx, fy = forward_of(state.yaw)
        ax, ay = -fx, -fy                         # no shooter position: fall backward
    face = yaw_towards(-ax, -ay)                  # chest faces the shooter, so the back is to the fall

    n_rec = _frames(RECOIL_S, fps)
    n_fall = _frames(FALL_S, fps)
    t_fall0, t_fall1 = n_rec, n_rec + n_fall
    z0 = state.root[2]

    def ease_in(u):
        return u * u

    def fall_u(i):
        return _clamp((i - t_fall0) / float(n_fall), 0.0, 1.0)

    def recoil_u(i):
        return _clamp(i / float(n_rec), 0.0, 1.0)

    disp = [RECOIL_DIST * smoothstep(recoil_u(i)) + FALL_DIST * ease_in(fall_u(i)) for i in range(N)]
    end_xy = (state.root[0] + ax * (RECOIL_DIST + FALL_DIST), state.root[1] + ay * (RECOIL_DIST + FALL_DIST))
    lying_z = _ground(ground_fn, end_xy[0], end_xy[1], z0 - dims.reach) + LIE_HIP_HEIGHT

    # the hips drop onto the ground; a spring bounce after landing, never below the ground
    s = Samples()
    s.root = []
    bounce_spring = Spring1D(stiffness=180.0, damping_ratio=0.3, value=0.0, velocity=BOUNCE_SPEED)
    bounce = [0.0] * N
    for i in range(t_fall1, N):
        bounce[i] = max(0.0, bounce_spring.step(0.0, 1.0 / fps))
    for i in range(N):
        x = state.root[0] + ax * disp[i]
        y = state.root[1] + ay * disp[i]
        z = z0 + (lying_z - z0) * ease_in(fall_u(i)) + bounce[i]
        s.root.append((x, y, z))

    # torso: pushed back in the recoil, then tips with ease-in; a spring gives the settle
    targets = []
    for i in range(N):
        if i < t_fall0:
            targets.append(-RECOIL_LEAN * smoothstep(recoil_u(i)))
        else:
            targets.append(-RECOIL_LEAN - (FALL_LEAN - RECOIL_LEAN) * ease_in(fall_u(i)))
    s.lean = simulate(targets, fps, stiffness=120.0, damping_ratio=0.45, initial=0.0)
    s.yaw = _turn_yaw(state.yaw, face, N, fps, turn_s=RECOIL_S)
    s.head = [(0.0, 0.0)] * N

    # arms go limp: the hands are dragged with the recoil, then land beside the body
    new_lx, new_ly = left_of(face)
    end_root = (end_xy[0], end_xy[1])
    for h, side in (("L", 1.0), ("R", -1.0)):
        cur = state.hands[h]
        drag = (ax * RECOIL_DIST, ay * RECOIL_DIST, 0.0)
        mid = (cur[0] + drag[0], cur[1] + drag[1], cur[2])
        lx = end_root[0] + new_lx * LIMP_SIDE * side + ax * LIMP_BACK
        ly = end_root[1] + new_ly * LIMP_SIDE * side + ay * LIMP_BACK
        gz = _ground(ground_fn, lx, ly, cur[2])
        land = (lx, ly, gz + dims.clearance)
        track = _key_path([(0, cur), (t_fall0, mid), (t_fall1, land), (N - 1, land)], N)
        s.hands[h] = track
        s.locked[h] = [i >= t_fall1 for i in range(N)]
    return s, {"fall_away_deg": round(math.degrees(math.atan2(ay, ax)), 1)}


def lower_arm(state, dims, fps, params, ground_fn=None):
    """The right hand goes back to its rest point, on the ground beside the body."""
    N = _frames(params.get("duration", 0.8), fps)
    rest = rest_hands(state.root, state.yaw, dims, ground_fn)["R"]
    s = Samples()
    s.root = [state.root] * N
    s.yaw = [state.yaw] * N
    s.hands["L"] = [state.hands["L"]] * N
    s.locked["L"] = [True] * N
    s.hands["R"] = _key_path([(0, state.hands["R"]), (N - 1, rest)], N)
    s.locked["R"] = [i >= N - 1 for i in range(N)]
    s.lean = [0.0] * N
    s.head = [(0.0, 0.0)] * N
    return s, None


# actions that need the shot's context (the target positions) as a third argument
WITH_CONTEXT = {"aim", "shoot"}

DISPATCH = {
    "idle": lambda st, d, fps, p, g: idle(st, d, fps, p.get("duration", 2.0), g),
    "arm_swing_locomotion": arm_swing_locomotion,
    "climb": climb,
    "jump_fling": jump_fling,
    "look_around": look_around,
    "wave": wave,
    "scared_recoil": scared_recoil,
    "celebrate": celebrate,
    "aim": aim,
    "shoot": shoot,
    "hit_fall": hit_fall,
    "lower_arm": lower_arm,
}


def run_action(name, state, dims, fps, params, ground_fn=None, ctx=None):
    """Return (Samples, info). info is planner metadata, or None for non-planned actions.

    ctx is the shot context: {"head_points": {character_id: (x, y, z)}} at shot start.
    """
    validate_action(name, params)
    p = dict(params or {})
    if name in WITH_CONTEXT:
        out = DISPATCH[name](state, dims, fps, p, ground_fn, ctx)
    else:
        out = DISPATCH[name](state, dims, fps, p, ground_fn)
    if isinstance(out, tuple):
        return out
    return out, None


# ---------------------------------------------------------------------------
# Blender keyframing
# ---------------------------------------------------------------------------

def _ensure_slot_fcurves(obj, action_name):
    """Return the fcurve collection for obj, creating action, slot and layer if needed.

    Blender 4.x exposes action.fcurves directly. Blender 5.x uses layered actions:
    action -> layer -> strip -> channelbag(slot).fcurves. Both are handled.
    """
    ad = obj.animation_data or obj.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(name=f"{obj.name}_{action_name}")
    action = ad.action
    if hasattr(action, "fcurves") and not hasattr(action, "layers"):
        return action.fcurves
    if not action.layers:
        action.layers.new("Motion")
    layer = action.layers[0]
    if not layer.strips:
        layer.strips.new(type="KEYFRAME")
    strip = layer.strips[0]
    if getattr(ad, "action_slot", None) is None:
        id_type = "LIGHT" if isinstance(obj, bpy.types.Light) else "OBJECT"
        slot = action.slots.new(id_type=id_type, name=obj.name)
        ad.action_slot = slot
    slot = ad.action_slot
    return strip.channelbag(slot, ensure=True).fcurves


def _write_keys(obj, data_path, index, frames, values):
    """Write Bezier, auto-clamped keys, replacing any keys inside the same frame range."""
    fcurves = _ensure_slot_fcurves(obj, "motion")
    fc = fcurves.find(data_path, index=index)
    if fc is None:
        group = data_path.split('"')[1] if '"' in data_path else "Object Transforms"
        fc = fcurves.new(data_path, index=index, group_name=group)
    lo, hi = frames[0], frames[-1]
    for kp in [k for k in fc.keyframe_points if lo <= k.co[0] <= hi]:
        fc.keyframe_points.remove(kp)
    start = len(fc.keyframe_points)
    fc.keyframe_points.add(len(frames))
    for k, (f, v) in enumerate(zip(frames, values)):
        kp = fc.keyframe_points[start + k]
        kp.co = (float(f), float(v))
        kp.interpolation = "BEZIER"
        kp.handle_left_type = "AUTO_CLAMPED"
        kp.handle_right_type = "AUTO_CLAMPED"
    fc.update()


def apply_samples(samples: Samples, rig, start_frame):
    """Key samples onto a character rig, starting at scene frame start_frame.

    rig: a rig.CharacterRig. Root motion keys the armature object; hands key the
    world-space IK empties; lean and head key pose bones.
    """
    if bpy is None:
        raise RuntimeError("apply_samples needs Blender (bpy)")
    frames = [start_frame + i for i in range(samples.n)]
    arm = rig.armature
    for axis in range(3):
        _write_keys(arm, "location", axis, frames, [p[axis] for p in samples.root])
    _write_keys(arm, "rotation_euler", 2, frames, samples.yaw)
    for h in ("L", "R"):
        tgt = rig.hand_targets[h]
        for axis in range(3):
            _write_keys(tgt, "location", axis, frames, [p[axis] for p in samples.hands[h]])
    _write_keys(arm, f'pose.bones["{rig.bone_names["Spine"]}"].rotation_euler', 0, frames,
                [0.3 * v for v in samples.lean])
    _write_keys(arm, f'pose.bones["{rig.bone_names["Chest"]}"].rotation_euler', 0, frames,
                [0.7 * v for v in samples.lean])
    head = rig.bone_names["Head"]
    _write_keys(arm, f'pose.bones["{head}"].rotation_euler', 0, frames, [p for p, _ in samples.head])
    # the head bone points up, so its yaw (about world Z) is rotation about its local Y
    _write_keys(arm, f'pose.bones["{head}"].rotation_euler', 1, frames, [y for _, y in samples.head])
    _key_look(rig.look_target, samples, start_frame)


def _key_look(look_obj, samples, start_frame):
    """Key the look target where a gun action set one. Its parent is the armature, which moves with
    the root and turns with yaw, so the world point is converted to armature space each frame:
    local = Rz(-yaw) (world - root). Runs of frames without a point keep their last key.
    """
    from mathutils import Matrix, Vector  # type: ignore
    looks = samples.look
    if len(looks) != samples.n:
        return
    i, n = 0, samples.n
    while i < n:
        if looks[i] is None:
            i += 1
            continue
        j = i
        while j + 1 < n and looks[j + 1] is not None:
            j += 1
        idx = list(range(i, j + 1))
        local = []
        for k in idx:
            d = Vector(looks[k]) - Vector(samples.root[k])
            local.append(Matrix.Rotation(-samples.yaw[k], 3, "Z") @ d)
        frames = [start_frame + k for k in idx]
        for axis in range(3):
            _write_keys(look_obj, "location", axis, frames, [v[axis] for v in local])
        i = j + 1
