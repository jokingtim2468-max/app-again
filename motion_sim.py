"""
motion_sim.py — Human motion simulation layer.

Transforms raw "snap to target" vectors into realistic cursor paths
that mimic organic human hand movement.  Layered noise model:

  1. Hand Tremor         — continuous micro-oscillation (Perlin-ish noise)
  2. Breathing Sway      — slow sinusoidal drift (~0.25 Hz)
  3. Overshoot + Correct — flick past the target, then settle
  4. Speed Curve          — Bezier ease-in-out acceleration profile
  5. Reaction Jitter     — variable start delay (50-180 ms range)
  6. Fatigue Drift        — accuracy degrades slightly over time

All intensities are 0..1 floats driven from the config so the menu
sliders control how "human" the motion looks.
"""

import math
import random
import time
import threading
from dataclasses import dataclass, field


# ------------------------------------------------------------------ noise
class PerlinNoise1D:
    """
    Simple 1D gradient noise for smooth, continuous tremor.
    Not true Perlin — just interpolated random gradients, which is
    all we need for sub-pixel hand shake at 240 Hz.
    """

    def __init__(self, seed: int | None = None):
        self._rng = random.Random(seed)
        self._grads: dict[int, float] = {}

    def _grad(self, ix: int) -> float:
        if ix not in self._grads:
            self._grads[ix] = self._rng.uniform(-1.0, 1.0)
        return self._grads[ix]

    def __call__(self, t: float) -> float:
        i = int(math.floor(t))
        f = t - i
        # Smoothstep
        u = f * f * (3.0 - 2.0 * f)
        return self._grad(i) * (1.0 - u) + self._grad(i + 1) * u


# -------------------------------------------------------------- ease curves
def ease_in_out_cubic(t: float) -> float:
    """Standard cubic ease-in-out, t in [0,1]."""
    if t < 0.5:
        return 4.0 * t * t * t
    p = -2.0 * t + 2.0
    return 1.0 - p * p * p / 2.0


def ease_out_elastic(t: float, overshoot: float = 0.12) -> float:
    """
    Ease-out with a small elastic overshoot — mimics the flick-past
    that happens when a human snaps to a target and micro-corrects.
    `overshoot` controls the bounce amplitude (0 = none, 0.3 = heavy).
    """
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    # Damped sine
    p = 0.4
    s = p / 4.0
    amp = 1.0 + overshoot
    return amp * (2.0 ** (-10.0 * t)) * math.sin((t - s) * (2.0 * math.pi) / p) + 1.0


# ---------------------------------------------------------- motion planner
@dataclass
class MotionState:
    """Internal state for one in-flight cursor move."""
    start_x: float = 0.0
    start_y: float = 0.0
    target_x: float = 0.0
    target_y: float = 0.0
    t0: float = 0.0            # perf_counter when move started
    duration: float = 0.0      # seconds to complete the move
    delay: float = 0.0         # reaction delay before move starts
    active: bool = False
    completed: bool = False


class HumanMotionSim:
    """
    Sits between the raw tracking vector and SendInput.

    Usage::

        sim = HumanMotionSim()
        # each tick:
        dx, dy = sim.process(raw_dx, raw_dy, cursor_x, cursor_y, cfg)
        move_relative(dx, dy)

    Config keys consumed (all 0..1 floats unless noted):
        humanize_intensity — master blend (0 = robot, 1 = full human)
        tremor_amount      — hand shake amplitude
        overshoot_amount   — flick-past intensity
        breathing_amount   — slow sway amplitude
        reaction_jitter    — start-delay variance
        fatigue_level      — accuracy decay over time (0 = fresh, 1 = tired)
        smoothing          — path interpolation smoothness
    """

    def __init__(self):
        self._tremor_x = PerlinNoise1D(seed=42)
        self._tremor_y = PerlinNoise1D(seed=137)
        self._t = 0.0                   # running clock for noise sampling
        self._boot = time.perf_counter()
        self._motion = MotionState()
        self._lock = threading.Lock()
        self._last_dx = 0.0
        self._last_dy = 0.0

    # -------------------------------------------------------- main API
    def process(
        self,
        raw_dx: float,
        raw_dy: float,
        cursor_x: float,
        cursor_y: float,
        cfg: dict,
    ) -> tuple[int, int]:
        """
        Transform a raw tracking delta into a humanized delta.

        Parameters
        ----------
        raw_dx, raw_dy : float
            Desired pixel displacement from the input engine (after pull
            strength scaling).
        cursor_x, cursor_y : float
            Current cursor position in screen space.
        cfg : dict
            Active profile dict with humanize_* keys.

        Returns
        -------
        (dx, dy) : tuple[int, int]
            Pixel delta to actually send via SendInput this tick.
        """
        intensity = float(cfg.get("humanize_intensity", 0.6))
        if intensity <= 0.0:
            # Full robot — pass through raw
            return int(raw_dx), int(raw_dy)

        now = time.perf_counter()
        dt = 1.0 / 240.0   # nominal tick
        self._t += dt * 60.0  # noise clock (scaled for pleasant frequency)

        tremor   = float(cfg.get("tremor_amount", 0.4))
        breathe  = float(cfg.get("breathing_amount", 0.3))
        over     = float(cfg.get("overshoot_amount", 0.15))
        jitter   = float(cfg.get("reaction_jitter", 0.3))
        fatigue  = float(cfg.get("fatigue_level", 0.0))
        smooth   = float(cfg.get("smoothing", 0.7))

        dist = math.hypot(raw_dx, raw_dy)

        # ----- 1. Reaction jitter (delay before starting a new move) -----
        with self._lock:
            if dist > 2.0 and not self._motion.active:
                delay = jitter * random.uniform(0.03, 0.12) * intensity
                duration = self._calc_duration(dist, smooth, intensity)
                self._motion = MotionState(
                    start_x=cursor_x,
                    start_y=cursor_y,
                    target_x=cursor_x + raw_dx,
                    target_y=cursor_y + raw_dy,
                    t0=now,
                    delay=delay,
                    duration=duration,
                    active=True,
                    completed=False,
                )
            elif self._motion.active:
                # Update target (tracking is continuous)
                self._motion.target_x = cursor_x + raw_dx
                self._motion.target_y = cursor_y + raw_dy

        motion = self._motion

        # Still in delay window
        if motion.active and (now - motion.t0) < motion.delay:
            return self._add_idle_noise(intensity, tremor, breathe)

        # ----- 2. Speed curve interpolation -----
        if motion.active and motion.duration > 0:
            elapsed = now - motion.t0 - motion.delay
            progress = min(elapsed / motion.duration, 1.0)

            # Choose curve based on overshoot setting
            if over > 0.05:
                curve_val = ease_out_elastic(progress, overshoot=over * intensity)
            else:
                curve_val = ease_in_out_cubic(progress)

            # Interpolated position
            ix = motion.start_x + (motion.target_x - motion.start_x) * curve_val
            iy = motion.start_y + (motion.target_y - motion.start_y) * curve_val

            base_dx = ix - cursor_x
            base_dy = iy - cursor_y

            if progress >= 1.0:
                motion.active = False
                motion.completed = True
        else:
            base_dx = raw_dx * (1.0 - smooth * intensity * 0.5)
            base_dy = raw_dy * (1.0 - smooth * intensity * 0.5)

        # ----- 3. Hand tremor (continuous noise) -----
        tremor_px = tremor * intensity * 3.0  # max ~3 px amplitude
        tx = self._tremor_x(self._t * 2.5) * tremor_px
        ty = self._tremor_y(self._t * 2.5 + 100.0) * tremor_px

        # ----- 4. Breathing sway (slow sine) -----
        breath_px = breathe * intensity * 2.0
        bx = math.sin(now * 1.6) * breath_px  # ~0.25 Hz
        by = math.cos(now * 1.1) * breath_px * 0.6

        # ----- 5. Fatigue drift (accuracy degrades) -----
        session_min = (now - self._boot) / 60.0
        fatigue_scale = fatigue * min(session_min / 20.0, 1.0) * intensity
        fx = random.gauss(0, fatigue_scale * 1.5)
        fy = random.gauss(0, fatigue_scale * 1.5)

        # ----- Compose -----
        final_dx = base_dx + tx + bx + fx
        final_dy = base_dy + ty + by + fy

        # Momentum smoothing (low-pass)
        alpha = 0.3 + (1.0 - smooth * intensity) * 0.7
        final_dx = self._last_dx * (1.0 - alpha) + final_dx * alpha
        final_dy = self._last_dy * (1.0 - alpha) + final_dy * alpha
        self._last_dx = final_dx
        self._last_dy = final_dy

        return int(round(final_dx)), int(round(final_dy))

    # -------------------------------------------------------- helpers
    def _calc_duration(self, dist: float, smooth: float, intensity: float) -> float:
        """
        Fitts's-law-inspired movement duration.
        Larger distances take longer; smoothing stretches the curve.
        """
        base = 0.04 + math.log2(max(dist, 1.0) + 1.0) * 0.015
        return base * (0.5 + smooth * intensity * 0.8)

    def _add_idle_noise(
        self, intensity: float, tremor: float, breathe: float
    ) -> tuple[int, int]:
        """Small jitter even when waiting (humans are never perfectly still)."""
        now = time.perf_counter()
        tremor_px = tremor * intensity * 1.5
        tx = self._tremor_x(self._t * 2.5) * tremor_px
        ty = self._tremor_y(self._t * 2.5 + 100.0) * tremor_px
        bx = math.sin(now * 1.6) * breathe * intensity
        by = math.cos(now * 1.1) * breathe * intensity * 0.5
        dx = tx + bx
        dy = ty + by
        return int(round(dx)), int(round(dy))

    def reset(self):
        """Reset motion state (e.g. on profile switch)."""
        with self._lock:
            self._motion = MotionState()
            self._last_dx = 0.0
            self._last_dy = 0.0
            self._boot = time.perf_counter()
