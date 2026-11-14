#!/usr/bin/env python3
"""Generate the Strecher icon set (maintainer tool, needs Pillow).

The outputs are committed to the repo, so CI and the packaging scripts do not
run this. Re-run it only when the logo changes.

Outputs (in assets/):
  icon.png   512x512 (embedded by the Rust app with include_bytes!)
  icon.ico   16, 24, 32, 48, 64, 128, 256 (embedded by build.rs on Windows)
  icon.icns  macOS

Design: pure black square, thin white outline of a wide monitor (no stand),
centered on the canvas, with one white arrow pointing left on the left half of
the screen and one white arrow pointing right on the right half. Straight edges only (no circles,
arcs or rounded corners). Drawn at 1024 px and downscaled with LANCZOS.
"""
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")

BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)

CANVAS = 1024          # master canvas, downscaled for every output
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

# Monitor: 80% of the canvas width, 50% of its height.
MON_W = int(CANVAS * 0.80)          # 819
MON_H = int(CANVAS * 0.50)          # 512
MON_X0 = (CANVAS - MON_W) // 2
MON_Y0 = (CANVAS - MON_H) // 2
MON_X1 = MON_X0 + MON_W
MON_Y1 = MON_Y0 + MON_H

# Stroke width of every outline, scaled to the master canvas (about 6% of the
# monitor height); thin, but still one visible pixel at 32 px.
STROKE = 32

# Arrows inside the screen (screen = monitor interior, bezel removed).
SCR_X0 = MON_X0 + STROKE
SCR_X1 = MON_X1 - STROKE
SCR_Y0 = MON_Y0 + STROKE
SCR_Y1 = MON_Y1 - STROKE
SCR_MID_X = (SCR_X0 + SCR_X1) / 2
SCR_CY = (SCR_Y0 + SCR_Y1) / 2

ARROW_LEN = 128
ARROW_HEAD_LEN = 62
ARROW_HEAD_HALF = 76
ARROW_SHAFT_HALF = 26


def arrow_polygon(tip_x, direction):
    """Single straight-edged polygon for one arrow. direction is -1 (left) or +1 (right)."""
    tail_x = tip_x - direction * ARROW_LEN
    base_x = tip_x - direction * ARROW_HEAD_LEN
    cy = SCR_CY
    return [
        (tip_x, cy),
        (base_x, cy - ARROW_HEAD_HALF),
        (base_x, cy - ARROW_SHAFT_HALF),
        (tail_x, cy - ARROW_SHAFT_HALF),
        (tail_x, cy + ARROW_SHAFT_HALF),
        (base_x, cy + ARROW_SHAFT_HALF),
        (base_x, cy + ARROW_HEAD_HALF),
    ]


def render(size):
    img = Image.new("RGBA", (size, size), BLACK)
    draw = ImageDraw.Draw(img)
    f = size / CANVAS

    def s(v):
        return v * f

    def rect_outline(x0, y0, x1, y1, width):
        draw.rectangle([s(x0), s(y0), s(x1), s(y1)], outline=WHITE, width=max(1, round(s(width))))

    def poly(points):
        draw.polygon([(s(x), s(y)) for x, y in points], fill=WHITE)

    # Monitor: outline only, screen interior left black.
    rect_outline(MON_X0, MON_Y0, MON_X1, MON_Y1, STROKE)

    # One arrow pointing left, its box centred in the left half of the screen.
    # For a left arrow the tip is the left end: tip = centre - LEN / 2.
    left_half_center = (SCR_X0 + SCR_MID_X) / 2
    poly(arrow_polygon(left_half_center - ARROW_LEN / 2, -1))

    # One arrow pointing right, centred in the right half (mirror of the left one).
    right_half_center = (SCR_MID_X + SCR_X1) / 2
    poly(arrow_polygon(right_half_center + ARROW_LEN / 2, +1))

    return img


def main():
    os.makedirs(ASSETS, exist_ok=True)

    big = render(CANVAS)
    icon512 = big.resize((512, 512), Image.Resampling.LANCZOS)

    png_path = os.path.join(ASSETS, "icon.png")
    icon512.save(png_path, format="PNG")
    print("wrote", png_path)

    # Pillow downscales the 1024 master to each ICO size with LANCZOS.
    ico_path = os.path.join(ASSETS, "icon.ico")
    big.save(ico_path, format="ICO", sizes=ICO_SIZES)
    print("wrote", ico_path)

    icns_path = os.path.join(ASSETS, "icon.icns")
    try:
        big.save(icns_path, format="ICNS")
        print("wrote", icns_path)
    except Exception as exc:  # Pillow may not support ICNS writing on every platform
        if os.path.exists(icns_path):
            os.remove(icns_path)
        print("warning: skipped icon.icns (%s)" % exc, file=sys.stderr)


if __name__ == "__main__":
    main()
