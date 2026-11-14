#!/usr/bin/env python3
"""Generate the StretchRes icon set (build-time only, needs Pillow).

Outputs (in assets/):
  icon.png   512x512
  icon.ico   16, 32, 48, 64, 128, 256
  icon.icns  macOS (skipped with a warning if Pillow cannot write it)

Design: dark chamfered-octagon tile (no curves), cyan faceted "<=>" arrow with a
darker lower half on each shape, thin emerald frame inset along the tile edge.
Everything is drawn with straight-edged polygons.
"""
import math
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")

BG = (0x0E, 0x11, 0x16, 255)
CYAN = (0x22, 0xD3, 0xEE, 255)
CYAN_DARK = (0x08, 0x91, 0xB2, 255)
EMERALD = (0x34, 0xD3, 0x99, 255)

BASE = 512.0          # design canvas size
SUPER = 4             # supersampling factor for anti-aliasing
SQ = math.sqrt(2) - 1 # chamfer growth per px of inset (keeps edges parallel)

TILE_MARGIN = 12.0
TILE_CUT = 112.0
FRAME_INSET = 24.0
FRAME_WIDTH = 10.0


def octagon(margin, cut):
    """Square with its four corners chamfered; edges sit `margin` from the canvas edge."""
    s = BASE
    m, c = margin, cut
    return [
        (m + c, m), (s - m - c, m), (s - m, m + c), (s - m, s - m - c),
        (s - m - c, s - m), (m + c, s - m), (m, s - m - c), (m, m + c),
    ]


def inset_octagon(margin, cut, d):
    """Same octagon shrunk by d px; returns (margin, cut) with parallel edges."""
    return margin + d, cut + d * SQ


def render(px):
    s = px * SUPER
    f = s / BASE
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    def poly(points, color):
        draw.polygon([(x * f, y * f) for x, y in points], fill=color)

    # Tile.
    poly(octagon(TILE_MARGIN, TILE_CUT), BG)

    # Emerald frame: outer edge inset from the tile, inner edge FRAME_WIDTH further in.
    m_out, c_out = inset_octagon(TILE_MARGIN, TILE_CUT, FRAME_INSET)
    m_in, c_in = inset_octagon(m_out, c_out, FRAME_WIDTH)
    poly(octagon(m_out, c_out), EMERALD)
    poly(octagon(m_in, c_in), BG)

    # Faceted double-headed arrow, centred on (256, 256).
    # Shaft: upper half cyan, lower half darker facet.
    poly([(180, 222), (332, 222), (332, 256), (180, 256)], CYAN)
    poly([(180, 256), (332, 256), (332, 290), (180, 290)], CYAN_DARK)

    # Left head: apex (118, 256), base at x=212 spanning y 172..340.
    poly([(118, 256), (212, 172), (212, 256)], CYAN)
    poly([(118, 256), (212, 256), (212, 340)], CYAN_DARK)

    # Right head: apex (394, 256), base at x=300 spanning y 172..340.
    poly([(394, 256), (300, 172), (300, 256)], CYAN)
    poly([(394, 256), (300, 256), (300, 340)], CYAN_DARK)

    return img.resize((px, px), Image.Resampling.LANCZOS)


def main():
    os.makedirs(ASSETS, exist_ok=True)

    big = render(1024)
    icon512 = big.resize((512, 512), Image.Resampling.LANCZOS)

    png_path = os.path.join(ASSETS, "icon.png")
    icon512.save(png_path, format="PNG")
    print("wrote", png_path)

    ico_path = os.path.join(ASSETS, "icon.ico")
    icon512.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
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
