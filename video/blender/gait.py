"""Arm-swing and climb planners in pure Python (no bpy).

Model
-----
A legless monkey moves hand over hand. One hand is the *pivot*: it is planted
on the ground ahead of the body and the body swings over it on an arc whose
radius is the arm reach R (root-to-hand distance). The other hand is free and
flies to the next plant point during that step. Hands alternate L, R, L, ...

With a per-step swing half-angle a, the body advances stride = 2*R*sin(a)
per step, and plant k sits at arc-length  k*stride + R*sin(a)  from the start.
The swing angle is derived from the distance, so short hops use a small angle
and long travel uses the maximum angle. Step duration comes from the distance
and speed (or a total duration), so gait timing follows the distance.

Everything here returns plain lists of per-frame samples. motion.py turns them
into Blender keyframes. A planted hand is returned at exactly the same world
position for every frame of its contact, which is the no-slide rule.
"""
import math
from dataclasses import dataclass, field


def smoothstep(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def _lerp3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


@dataclass
class Pivot:
    hand: str          # "L" or "R"
    start: int         # first locked frame (inclusive)
    end: int           # last locked frame (inclusive)
    pos: tuple         # world position, constant while locked


@dataclass
class Clip:
    fps: int
    root: list                       # per-frame (x, y, z) of the root (hips)
    hands: dict                      # {"L": [(x,y,z)...], "R": [...]}
    locked: dict                     # {"L": [bool...], "R": [bool...]}
    facing: tuple = (0.0, -1.0)      # horizontal unit vector the chest faces
    pivots: list = field(default_factory=list)
    info: dict = field(default_factory=dict)

    @property
    def frames(self):
        return len(self.root)


@dataclass
class GaitParams:
    arm_reach: float = 0.7          # R: root-to-hand distance at full stretch
    max_swing_deg: float = 35.0     # largest half-angle of the body arc
    speed: float = 1.2              # m/s, used when no duration is given
    min_step_s: float = 0.30
    max_step_s: float = 1.10
    lift: float = 0.7               # free-hand arc height as a fraction of R
    hand_clearance: float = 0.02    # hands sit this far above the surface
    standoff: float = 0.2           # climb: the body hangs this far in front of the surface

    def validate(self):
        if self.arm_reach <= 0:
            raise ValueError("arm_reach must be > 0")
        if not (0 < self.max_swing_deg < 89):
            raise ValueError("max_swing_deg must be in (0, 89)")
        if self.speed <= 0:
            raise ValueError("speed must be > 0")
        return self


def _ground(ground_fn, x, y, fallback_z):
    if ground_fn is None:
        return fallback_z
    z = ground_fn(x, y)
    return fallback_z if z is None else float(z)


def _lock_segments(pivots):
    """Per-hand ordered list of locked pivots."""
    per = {"L": [], "R": []}
    for p in sorted(pivots, key=lambda p: p.start):
        per[p.hand].append(p)
    return per


def _hand_track(segments, rest, total, lift_height, clearance_fn):
    """Build per-frame positions for one hand.

    segments: ordered Pivots for this hand. Between two locked segments the
    hand flies along a smoothstep path with a sine arc. Before the first lock
    it flies from `rest`.
    """
    pos = [None] * total
    locked = [False] * total
    prev_pos = rest
    prev_end = -1
    for seg in segments:
        gap_start = prev_end + 1
        gap_len = seg.start - gap_start
        for t in range(max(0, gap_start), min(total, seg.start)):
            u = (t - gap_start + 1) / float(gap_len + 1) if gap_len > 0 else 1.0
            s = smoothstep(u)
            x, y, z = _lerp3(prev_pos, seg.pos, s)
            arc = lift_height * math.sin(math.pi * u)
            pos[t] = (x, y, max(z, clearance_fn(x, y)) + arc)
        for t in range(max(0, seg.start), min(total, seg.end + 1)):
            pos[t] = seg.pos
            locked[t] = True
        prev_pos = seg.pos
        prev_end = seg.end
    # after the last lock the hand keeps gripping its last plant
    for t in range(max(0, prev_end + 1), total):
        pos[t] = prev_pos
        locked[t] = True if segments else False
    for t in range(total):
        if pos[t] is None:
            pos[t] = rest
    return pos, locked


def _finish(clip_fps, root, pivots, facing, total, params, rest, info, ground_fn):
    per = _lock_segments(pivots)
    hands, locked = {}, {}
    for h in ("L", "R"):
        track, lk = _hand_track(
            per[h], rest[h], total,
            lift_height=params.lift * params.arm_reach,
            clearance_fn=lambda x, y: _ground(ground_fn, x, y, 0.0) + params.hand_clearance,
        )
        hands[h] = track
        locked[h] = lk
    return Clip(fps=clip_fps, root=root, hands=hands, locked=locked,
                facing=facing, pivots=pivots, info=info)


def plan_arm_swing(start, goal, rest_hands, fps, params, ground_fn=None,
                   duration_s=None):
    """Plan a hand-over-hand swing from `start` to `goal`.

    start, goal:  (x, y, z) root positions on the ground. z is ignored for the
                  path and taken from ground_fn when given.
    rest_hands:   {"L": (x,y,z), "R": (x,y,z)} hand positions before the move.
    ground_fn:    optional f(x, y) -> z or None (raycast against the map).
    duration_s:   optional total time for the locomotion (overrides speed).
    """
    params.validate()
    R = params.arm_reach
    z0 = start[2]
    dx, dy = goal[0] - start[0], goal[1] - start[1]
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        facing = (0.0, -1.0)
        return _stationary(start, rest_hands, fps, params, ground_fn, facing, z0)
    ux, uy = dx / dist, dy / dist
    facing = (ux, uy)

    a_max = math.radians(params.max_swing_deg)
    stride_max = 2.0 * R * math.sin(a_max)
    n = max(1, int(math.ceil(dist / stride_max - 1e-9)))
    stride = dist / n
    a = math.asin(min(1.0, stride / (2.0 * R)))
    h = R * math.sin(a)                       # pivot offset ahead of the body

    if duration_s is not None:
        step_s = float(duration_s) / n
    else:
        step_s = min(params.max_step_s, max(params.min_step_s, stride / params.speed))
    F = max(4, int(round(step_s * fps)))
    lead = max(4, F // 2)
    settle = max(4, F // 2)
    total = lead + n * F + settle

    def world(s):
        return (start[0] + ux * s, start[1] + uy * s)

    # pivot k: arc-length k*stride + h from the start
    pivots = []
    for k in range(n + 1):
        px, py = world(k * stride + h)
        pz = _ground(ground_fn, px, py, z0) + params.hand_clearance
        hand = "L" if k % 2 == 0 else "R"
        start_f = lead + k * F
        if k == n - 1:
            end_f = total - 1
        elif k == n:
            end_f = total - 1
        else:
            end_f = lead + (k + 1) * F - 1
        pivots.append(Pivot(hand, start_f, end_f, (px, py, pz)))
    pivots[-1] = Pivot(pivots[-1].hand, pivots[-1].start, total - 1, pivots[-1].pos)

    # root: pendulum arc over the current pivot, z from R*cos(theta)
    root = []
    for t in range(total):
        if t < lead:
            s_body = 0.0
            theta = a
            k = 0
        elif t >= lead + n * F:
            s_body = stride * n
            theta = -a
            k = n
        else:
            k = (t - lead) // F
            u = (t - lead - k * F) / float(F)
            theta = a - 2.0 * a * u
            s_body = k * stride + h - R * math.sin(theta)
        bx, by = world(s_body)
        bz = _ground(ground_fn, bx, by, z0) + R * math.cos(theta)
        root.append((bx, by, bz))

    info = {"steps": n, "stride": stride, "swing_half_angle_deg": math.degrees(a),
            "frames_per_step": F, "lead": lead, "settle": settle,
            "distance": dist}
    return _finish(fps, root, pivots, facing, total, params, rest_hands, info, ground_fn)


def _stationary(start, rest_hands, fps, params, ground_fn, facing, z0):
    total = max(4, int(round(0.5 * fps)))
    # arms straight down: the root sits one arm reach above the ground
    root = [(start[0], start[1], _ground(ground_fn, start[0], start[1], z0)
             + params.arm_reach)] * total
    pivots = []
    for hand in ("L", "R"):
        p = rest_hands[hand]
        pivots.append(Pivot(hand, 0, total - 1, (p[0], p[1], _ground(ground_fn, p[0], p[1], z0)
                                                   + params.hand_clearance)))
    return _finish(fps, root, pivots, facing, total, params, rest_hands,
                   {"steps": 0}, ground_fn)


def _largest_drop(h, standoff, R):
    """Largest hang below the midpoint of two grabs at +/- h, with the body standoff in front.

    Both locked hands stay within R of the anchor: |+/-h + (0, s, drop)| <= R.
    """
    best = 0.0
    steps = 200
    for i in range(steps + 1):
        drop = R * i / steps
        worst = 0.0
        for sign in (1.0, -1.0):
            v = (sign * h[0], sign * h[1] + standoff, sign * h[2] + drop)
            worst = max(worst, math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2))
        if worst <= R:
            best = drop
    return best


def plan_climb(start_root, grab_points, rest_hands, fps, params, frames_per_grab=None):
    """Climb by grabbing successive points, alternating hands.

    grab_points: ordered list of (x, y, z) world points on the surface.

    The root never leaves the reach sphere of the hand that is locked. Each
    anchor a_k is the midpoint of grabs k and k+1, dropped so both are within
    R. The root moves from a_{k-1} to a_k while grab k is held. Both anchors
    lie within R of grab k, and a ball is convex, so the straight path stays
    within R too.
    """
    params.validate()
    if not grab_points:
        raise ValueError("climb needs at least one grab point")
    R = params.arm_reach
    F = max(4, int(frames_per_grab or round(0.6 * fps)))
    lead = max(4, F // 2)
    settle = max(4, F // 2)
    m = len(grab_points)
    total = lead + m * F + settle

    pivots = []
    for k, p in enumerate(grab_points):
        hand = "L" if k % 2 == 0 else "R"
        start_f = lead + k * F
        end_f = lead + (k + 1) * F - 1 if k < m - 1 else total - 1
        pivots.append(Pivot(hand, start_f, end_f, tuple(p)))

    standoff = float(params.standoff)

    def anchor(k):
        if k >= m - 1:
            # last grab: hang straight down from it at the arm's length
            p = grab_points[m - 1]
            drop = 0.98 * math.sqrt(max(0.0, R * R - standoff * standoff))
            return (p[0], p[1] - standoff, p[2] - drop)
        a, b = grab_points[k], grab_points[k + 1]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
        h = ((b[0] - a[0]) / 2, (b[1] - a[1]) / 2, (b[2] - a[2]) / 2)
        if math.dist(a, b) / 2.0 + standoff > R * 1.9:
            raise ValueError(f"grab points {k} and {k + 1} are too far apart for the arm reach")
        drop = _largest_drop(h, standoff, R)
        return (mid[0], mid[1] - standoff, mid[2] - drop)

    first = anchor(0)
    root = []
    for t in range(total):
        if t < lead:
            s = smoothstep(t / float(lead))
            root.append(_lerp3(start_root, first, s))
            continue
        k = min(m - 1, (t - lead) // F)
        u = (t - lead - k * F) / float(F)
        prev_anchor = anchor(k - 1) if k >= 1 else first
        root.append(_lerp3(prev_anchor, anchor(k), smoothstep(u)))
    info = {"grabs": m, "frames_per_grab": F}
    return _finish(fps, root, pivots, (0.0, -1.0), total, params, rest_hands, info, None)
