#!/usr/bin/env python3
"""Orthographic blueprint reference sheets for a stylised Glock-style pistol
with a 50-round drum magazine (reference v1).

Pure standard library. All geometry is data at the top of this file, in mm,
so the Blender modeller can reuse the numbers.

Every view is written as an SVG file (the record) and rasterised to PNG with
ImageMagick. This machine's ImageMagick has no SVG coder and rsvg-convert is
not installed, so the PNG is drawn by ImageMagick's own MVG drawing language
from the same primitive list the SVG is built from.

Run from the repo root:  python3 tools/blueprints/make_blueprints.py
"""
import math
import os
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(ROOT, "assets", "glock_drum", "references", "blueprints")

# ------------------------------------------------------------------ palette
BG = "#0F151D"
LINE = "#7FD4FF"
HIDDEN = "#3E6A85"
DIM = "#FFB347"
TITLE = "#E8EEF4"
FONT = "DejaVu Sans Mono"
FOOTER = "Glock-style pistol + 50-rd drum — stylized faceted prop — reference blueprint v1"
SHADE_TOP = "#5B6670"
SHADE_FRONT = "#465260"
SHADE_SIDE = "#353F49"
SHADE_BOTTOM = "#262E37"

# ============================================================ GEOMETRY (mm)
# Side profiles are (x, y): x along the barrel (muzzle +x), y up, origin at the
# rear-bottom corner of the slide. Front/rear profiles are (z, y): z lateral,
# gun-left = -z. Top/bottom outlines are (x, z).

# --- slide (186 long, 28 high, 25.5 wide, 17 flat top, 4 mm top chamfers)
SLIDE_SIDE = [(0, 0), (183, 0), (186, 3), (186, 22), (180, 28), (3, 28), (0, 25)]
SLIDE_FRONT = [(-12.75, 0), (12.75, 0), (12.75, 23.75), (8.5, 28), (-8.5, 28), (-12.75, 23.75)]
SLIDE_REAR = [(-12.75, 0), (12.75, 0), (12.75, 25), (9.75, 28), (-9.75, 28), (-12.75, 25)]
SLIDE_LOWER_ISO = [(0, 0), (183, 0), (186, 3), (186, 23.75), (0, 23.75)]
SLIDE_UPPER_ISO = [(0, 23.75), (184.25, 23.75), (180, 28), (3, 28), (0, 25)]
SLIDE_HALF_W = 12.75
SLIDE_FLAT_HALF_W = 8.5
SERR_REAR_X = [6.0 + i * (34.0 / 8.0) for i in range(9)]    # 9 slots, x 6..40
SERR_FRONT_X = [140.0 + i * (28.0 / 6.0) for i in range(7)]  # 7 slots, x 140..168
EJECT_PORT_SIDE = [(73, 15), (113, 15), (114, 16), (114, 22), (113, 23), (73, 23), (72, 22), (72, 16)]

# --- sights
REAR_SIGHT_SIDE = [(8, 28), (8, 33), (9, 34), (19, 34), (20, 33), (20, 28)]
FRONT_SIGHT_SIDE = [(172, 28), (172, 33), (173, 34), (177, 34), (178, 33), (178, 28)]
REAR_SIGHT_REAR = [(-10, 28), (-10, 34), (-1.75, 34), (-1.75, 31), (1.75, 31), (1.75, 34), (10, 34), (10, 28)]
REAR_SIGHT_FRONT = [(-10, 28), (-10, 34), (10, 34), (10, 28)]
FRONT_SIGHT_FRONT = [(-2, 28), (-2, 33), (-1, 34), (1, 34), (2, 33), (2, 28)]

# --- muzzle (front view, (z, y)); octagons from polygon regular()
MUZZLE_Y = 15.0
MUZZLE_FACE_R = 7.0   # 14 mm across corners
BORE_R = 4.5          # 9 mm across corners

# --- frame / dust cover (29 wide, 16 deep, rail notches underneath)
FRAME_HALF_W = 14.5
RAIL_NOTCH_X = (135.0, 148.0, 161.0)  # left edge of each 4 mm wide notch
RAIL_NOTCH_W = 4.0
RAIL_NOTCH_D = 2.0
FRAME_FRONT = [(-14.5, 0), (14.5, 0), (14.5, -14), (12.5, -16), (-12.5, -16), (-14.5, -14)]

# --- trigger guard (outer chamfered polygon, inner opening inset ~10 mm)
TG_OUTER = [(72, -16), (128, -16), (123.59, -41), (121, -44), (74, -44), (70, -40)]
TG_INNER = [(75, -18), (117.6, -18), (114.8, -34), (75, -34)]
TG_FRONT = [(-4, -16), (4, -16), (4, -41), (3, -44), (-3, -44), (-4, -41)]
TG_HALF_W = 4.0

# --- trigger: 3-segment faceted blade, 6 mm thick
TRIGGER_CL = [(84.0, -14.0), (83.0, -22.0), (81.5, -30.0), (80.0, -36.0)]
TRIGGER_HALF_T = 3.0
TRIGGER_HALF_W = 3.0

# --- grip (22 degree rake), beavertail, mag-well lip, mag release, slide stop
GRIP_SIDE = [(13, -6), (-26, -104), (30, -104), (54, -44), (54, 0), (13, 0)]
GRIP_FRONT = [(-16, -6), (16, -6), (16, -102), (14, -104), (-14, -104), (-16, -102)]
GRIP_REAR = GRIP_FRONT
GRIP_HALF_W = 16.0
BEAVERTAIL = [(0, 0), (-10, -3), (13, -6), (13, 0)]
BEAVERTAIL_REAR = [(-13, -6), (13, -6), (13, 0), (-13, 0)]
GRIP_LIP = [(-26, -104), (30, -104), (33, -107), (-29, -107)]
MAG_RELEASE = [(54.5, -47), (55.5, -47.5), (56.5, -47.5), (57.5, -47), (57.5, -45),
               (56.5, -44.5), (55.5, -44.5), (54.5, -45)]
SLIDE_STOP = [(60, -1), (80, -1), (80, -3), (60, -3)]  # left side only
RAKE_DEG = 22.0

# --- feed tower: 40 long, 30 deep, 24 wide, 4 mm wider chamfered collar at drum top
TOWER_TOP = (2.0, -104.0)     # centre of grip bottom
TOWER_LEN = 40.0
TOWER_DEPTH = 30.0
TOWER_HALF_W = 12.0
COLLAR_START = 30.0
COLLAR_HALF_W = 14.0

# --- drum: 16-sided, 120 mm dia, 70 mm thick (z), centre (-14, -206) in side view
DRUM_C = (-14.0, -206.0)
DRUM_SIDES = 16
DRUM_R = 60.0
DRUM_INNER_R = 54.0          # 6 mm rim inset
DRUM_HALF_T = 35.0           # 70 mm thickness, z = -35..35
DRUM_TOP_Y = DRUM_C[1] + DRUM_R
DRUM_BOT_Y = DRUM_C[1] - DRUM_R

# --- four trapezoid lugs on the rim (corner ears)
LUG_ANGLES = (45.0, 135.0, 225.0, 315.0)
LUG_HALF_T = 31.0            # full drum thickness minus 8 mm
LUG_BASE_HALF = 11.0         # 22 mm at the rim
LUG_TIP_HALF = 7.0           # 14 mm at the tip
LUG_PROUD = 7.0

# --- ribs (left face only, 2 mm wide) and window slot (left face, rear-upper)
RIB_ANGLES = (45.0, 135.0, 225.0, 315.0)
RIB_HALF_W = 1.0
RIB_R1 = 10.0
WINDOW_ANGLE = 110.0
WINDOW_R0, WINDOW_R1 = 20.0, 50.0    # 30 mm long along the radius
WINDOW_HALF_W = 4.0                  # 8 mm wide
WINDOW_DEPTH = 1.5

# --- winding key: hexagon, 20 mm across corners, 6 mm proud of left face (-z)
KEY_R = 10.0
KEY_Z0, KEY_Z1 = -41.0, -35.0

OVERALL_X0 = -26.0            # grip back at bottom
MUZZLE_X = 186.0

# --- sheet/view bounds (mm). Margin M holds dimension lines.
M = 50.0
SIDE_U = (-74.0 - M, MUZZLE_X + M)     # shared by side, top and bottom views
SIDE_V = (-306.0, 84.0)
TB_V = (-90.0, 90.0)
FR_U = (-178.0, 178.0)                 # front and rear views, centred on z=0
ISO_HALF_W = 178.0
ISO_HALF_H = 195.0
S_STANDALONE = 5.6    # px per mm, ~2000 px wide
S_SHEET = 3.0         # px per mm for the sheet
HEAD_PX = 110
FOOT_PX = 60


# ------------------------------------------------------------- helpers
def regular(n, r, cx, cy, start=0.0):
    """Regular n-gon (flat faceted stand-in for a round feature)."""
    pts = []
    for k in range(n):
        a = math.radians(start + 360.0 * k / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rect(x0, x1, y0, y1, c=0.0):
    """Rectangle, optionally with all four corners cut by c (45 degrees)."""
    if c <= 0:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
            (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def frame_side():
    pts = [(96, 0), (180, 0), (180, -11), (175, -16)]
    for x0 in reversed(RAIL_NOTCH_X):
        x1 = x0 + RAIL_NOTCH_W
        pts += [(x1, -16), (x1, -16 + RAIL_NOTCH_D), (x0, -16 + RAIL_NOTCH_D), (x0, -16)]
    pts.append((96, -16))
    return pts


def trigger_pts():
    front = [(x + TRIGGER_HALF_T, y) for x, y in TRIGGER_CL]
    back = [(x - TRIGGER_HALF_T, y) for x, y in reversed(TRIGGER_CL)]
    return front + back


_RAKE = math.radians(RAKE_DEG)
RAKE_N = (math.cos(_RAKE), -math.sin(_RAKE))    # across the rake, toward muzzle
RAKE_D = (-math.sin(_RAKE), -math.cos(_RAKE))   # down the rake


def _tower_at(l, s):
    return (TOWER_TOP[0] + l * RAKE_D[0] + s * RAKE_N[0],
            TOWER_TOP[1] + l * RAKE_D[1] + s * RAKE_N[1])


TOWER_SIDE = [_tower_at(0, TOWER_DEPTH / 2), _tower_at(TOWER_LEN, TOWER_DEPTH / 2),
              _tower_at(TOWER_LEN, -TOWER_DEPTH / 2), _tower_at(0, -TOWER_DEPTH / 2)]
COLLAR_SIDE = [_tower_at(COLLAR_START, 17), _tower_at(TOWER_LEN - 2, 17),
               _tower_at(TOWER_LEN, 15), _tower_at(TOWER_LEN, -15),
               _tower_at(TOWER_LEN - 2, -17), _tower_at(COLLAR_START, -17)]


def drum_pts(r=DRUM_R):
    return regular(DRUM_SIDES, r, DRUM_C[0], DRUM_C[1], 0.0)


def _polar(r, s, deg):
    t = math.radians(deg)
    d = (math.cos(t), math.sin(t))
    n = (-d[1], d[0])
    cx, cy = DRUM_C
    return (cx + r * d[0] + s * n[0], cy + r * d[1] + s * n[1])


def lug_pts(deg):
    out = []
    for r, s in ((DRUM_R - 2, -LUG_BASE_HALF), (DRUM_R, -LUG_BASE_HALF),
                 (DRUM_R + LUG_PROUD, -LUG_TIP_HALF), (DRUM_R + LUG_PROUD, LUG_TIP_HALF),
                 (DRUM_R, LUG_BASE_HALF), (DRUM_R - 2, LUG_BASE_HALF)):
        out.append(_polar(r, s, deg))
    return out


def rib_pts(deg):
    return [_polar(RIB_R1, -RIB_HALF_W, deg), _polar(DRUM_INNER_R, -RIB_HALF_W, deg),
            _polar(DRUM_INNER_R, RIB_HALF_W, deg), _polar(RIB_R1, RIB_HALF_W, deg)]


def window_pts():
    return [_polar(WINDOW_R0, -WINDOW_HALF_W, WINDOW_ANGLE),
            _polar(WINDOW_R1, -WINDOW_HALF_W, WINDOW_ANGLE),
            _polar(WINDOW_R1, WINDOW_HALF_W, WINDOW_ANGLE),
            _polar(WINDOW_R0, WINDOW_HALF_W, WINDOW_ANGLE)]


KEY_HEX = regular(6, KEY_R, DRUM_C[0], DRUM_C[1], 0.0)
KEY_FRONT = [(KEY_Z0, DRUM_C[1] - KEY_R * math.sin(math.radians(60))),
             (KEY_Z1, DRUM_C[1] - KEY_R * math.sin(math.radians(60))),
             (KEY_Z1, DRUM_C[1] + KEY_R * math.sin(math.radians(60))),
             (KEY_Z0, DRUM_C[1] + KEY_R * math.sin(math.radians(60)))]
EJECT_PORT_TOP = rect(72, 114, -1.25, 12.75, 2.0)   # (x, z), right side
REAR_SERR_NOTCHES = SERR_REAR_X + SERR_FRONT_X


def _xrange(pts):
    xs = [p[0] for p in pts]
    return min(xs), max(xs)


# ---------------------------------------------------------- primitives
class Canvas:
    """Collects primitives in pixel space; emits SVG and ImageMagick MVG."""

    def __init__(self, W, H):
        self.W, self.H = W, H
        self.items = []

    def poly(self, pts, fill="none", stroke=LINE, w=2.0, dash=None):
        if len(pts) == 2:   # a two-point "polygon" is just a line
            self.items.append(("line", pts[0], pts[1], stroke, w, dash))
        else:
            self.items.append(("poly", pts, fill, stroke, w, dash))

    def line(self, a, b, color=LINE, w=1.5, dash=None):
        self.items.append(("line", a, b, color, w, dash))

    def text(self, x, y, s, size=22, color=DIM, anchor="middle"):
        self.items.append(("text", x, y, s, size, color, anchor))

    def svg(self):
        o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
             % (self.W, self.H, self.W, self.H),
             '<rect width="%d" height="%d" fill="%s"/>' % (self.W, self.H, BG)]
        for it in self.items:
            if it[0] == "poly":
                _, pts, fill, stroke, w, dash = it
                d = ' stroke-dasharray="%s"' % dash if dash else ""
                o.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="%.2f" '
                         'stroke-linejoin="round"%s/>'
                         % (" ".join("%.2f,%.2f" % p for p in pts), fill, stroke, w, d))
            elif it[0] == "line":
                _, a, b, color, w, dash = it
                d = ' stroke-dasharray="%s"' % dash if dash else ""
                o.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" '
                         'stroke-width="%.2f"%s/>' % (a[0], a[1], b[0], b[1], color, w, d))
            else:
                _, x, y, s, size, color, anchor = it
                s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                o.append('<text x="%.1f" y="%.1f" font-family="%s" font-size="%d" fill="%s" '
                         'text-anchor="%s">%s</text>' % (x, y, FONT, size, color, anchor, s))
        o.append("</svg>")
        return "\n".join(o)

    def mvg(self):
        o = []
        for it in self.items:
            if it[0] == "poly":
                _, pts, fill, stroke, w, dash = it
                o.append('fill "%s" stroke "%s" stroke-width %.2f stroke-dasharray %s'
                         % (fill, stroke, w, dash or "none"))
                o.append("polygon " + " ".join("%.2f,%.2f" % p for p in pts))
            elif it[0] == "line":
                _, a, b, color, w, dash = it
                o.append('fill none stroke "%s" stroke-width %.2f stroke-dasharray %s'
                         % (color, w, dash or "none"))
                o.append("line %.2f,%.2f %.2f,%.2f" % (a[0], a[1], b[0], b[1]))
            else:
                _, x, y, s, size, color, anchor = it
                s = s.replace('"', "'")
                o.append('fill "%s" stroke none font "%s" font-size %d text-anchor %s'
                         % (color, FONT.replace(" ", "-"), size, anchor))
                o.append('text %.1f,%.1f "%s"' % (x, y, s))
        return " ".join(o)


class View:
    """Maps view mm coordinates (u, v) to pixels. v is screen-up."""

    def __init__(self, cv, ox, oy, S, u0, u1, v0, v1):
        self.cv, self.ox, self.oy, self.S = cv, ox, oy, S
        self.u0, self.u1, self.v0, self.v1 = u0, u1, v0, v1

    def P(self, u, v):
        return (self.ox + (u - self.u0) * self.S, self.oy + (self.v1 - v) * self.S)

    def poly(self, pts, fill=BG, stroke=LINE, w=2.0, dash=None):
        self.cv.poly([self.P(u, v) for u, v in pts], fill, stroke, w, dash)

    def solid(self, pts, w=2.0):
        self.poly(pts, BG, LINE, w)

    def thin(self, pts):
        self.poly(pts, "none", LINE, 1.3)

    def hidden(self, pts):
        self.poly(pts, "none", HIDDEN, 1.6, "10 7")

    def seg(self, a, b, color=LINE, w=1.5, dash=None):
        self.cv.line(self.P(*a), self.P(*b), color, w, dash)

    def label(self, u, v, s, size=22, color=DIM, anchor="middle", dx=0.0, dy=0.0):
        px, py = self.P(u, v)
        self.cv.text(px + dx, py + dy, s, size, color, anchor)

    def dim_h(self, u1, u2, v, text, ext=()):
        for uo, vo in ext:
            self.seg((uo, vo), (uo, v), DIM, 1.1)
        self.seg((u1, v), (u2, v), DIM, 1.5)
        for u in (u1, u2):
            self.seg((u - 1.5, v - 1.5), (u + 1.5, v + 1.5), DIM, 2)
        self.label((u1 + u2) / 2, v, text, dy=-10)

    def dim_v(self, v1, v2, u, text, ext=()):
        for uo, vo in ext:
            self.seg((uo, vo), (u, vo), DIM, 1.1)
        self.seg((u, v1), (u, v2), DIM, 1.5)
        for v in (v1, v2):
            self.seg((u - 1.5, v - 1.5), (u + 1.5, v + 1.5), DIM, 2)
        # labels sit on the inside of the dimension line so they stay on canvas
        self.label(u, (v1 + v2) / 2, text, anchor="start", dx=8)


# ------------------------------------------------------------- views
def draw_side(v, right):
    v.solid(SLIDE_SIDE)
    for x in REAR_SERR_NOTCHES:
        v.thin([(x, 28), (x + 0.6, 26.5), (x + 1.2, 28)])
    if right:
        v.thin(EJECT_PORT_SIDE)
    v.solid(REAR_SIGHT_SIDE)
    v.solid(FRONT_SIGHT_SIDE)
    v.solid(frame_side())
    v.solid(GRIP_SIDE)
    v.solid(BEAVERTAIL)
    v.solid(GRIP_LIP)
    v.solid(TOWER_SIDE)
    v.solid(COLLAR_SIDE)
    v.solid(TG_OUTER)
    v.solid(TG_INNER)
    v.solid(trigger_pts())
    v.thin(MAG_RELEASE)
    if not right:
        v.solid(SLIDE_STOP)
    v.solid(drum_pts(DRUM_R))
    for deg in LUG_ANGLES:
        v.solid(lug_pts(deg))
    v.thin(drum_pts(DRUM_INNER_R))
    if right:
        v.hidden(KEY_HEX)
    else:
        for deg in RIB_ANGLES:
            v.thin(rib_pts(deg))
        v.thin(window_pts())
        v.solid(KEY_HEX)
    v.dim_h(0, MUZZLE_X, 46, "SLIDE 186", ext=[(0, 28), (MUZZLE_X, 28)])
    v.dim_h(OVERALL_X0, MUZZLE_X, 62, "OVERALL 212")
    v.dim_v(34, DRUM_BOT_Y, -104, "TOTAL H 300", ext=[(8, 34), (DRUM_C[0], DRUM_BOT_Y)])
    v.dim_h(DRUM_C[0] - DRUM_R, DRUM_C[0] + DRUM_R, -282, "DRUM D 120",
            ext=[(DRUM_C[0] - DRUM_R, DRUM_C[1]), (DRUM_C[0] + DRUM_R, DRUM_C[1])])


def draw_top(v):
    T = lambda pts: [(x, -z) for x, z in pts]          # top view: screen up = gun-left
    v.hidden(T(rect(DRUM_C[0] - DRUM_R, DRUM_C[0] + DRUM_R, -DRUM_HALF_T, DRUM_HALF_T)))
    tx0, tx1 = _xrange(TOWER_SIDE + COLLAR_SIDE)
    v.hidden(T(rect(tx0, tx1, -COLLAR_HALF_W, COLLAR_HALF_W)))
    v.hidden(T(rect(70, 128, -TG_HALF_W, TG_HALF_W, 1.0)))
    v.hidden(T(rect(77, 87, -TRIGGER_HALF_W, TRIGGER_HALF_W)))
    v.solid(T(rect(-26, 54, -GRIP_HALF_W, GRIP_HALF_W, 2.0)))
    v.solid(T(rect(-10, 13, -13, 13, 1.0)))
    v.solid(T(rect(96, 180, -FRAME_HALF_W, FRAME_HALF_W, 2.0)))
    v.solid(T(rect(0, MUZZLE_X, -SLIDE_HALF_W, SLIDE_HALF_W, 1.5)))
    v.thin(T([(6, SLIDE_FLAT_HALF_W), (180, SLIDE_FLAT_HALF_W)]))
    v.thin(T([(6, -SLIDE_FLAT_HALF_W), (180, -SLIDE_FLAT_HALF_W)]))
    for x in SERR_REAR_X + SERR_FRONT_X:
        v.thin(T([(x, -SLIDE_FLAT_HALF_W), (x + 1.2, SLIDE_FLAT_HALF_W)]))
    v.thin(T(EJECT_PORT_TOP))
    v.solid(T(rect(8, 20, -10, 10, 1.0)))
    v.solid(T(rect(172, 178, -2, 2, 0.5)))
    v.solid(T(rect(-24, -4, KEY_Z0, KEY_Z1)))
    v.dim_v(-SLIDE_HALF_W, SLIDE_HALF_W, 200, "SLIDE W 25.5",
            ext=[(MUZZLE_X, -SLIDE_HALF_W), (MUZZLE_X, SLIDE_HALF_W)])
    v.dim_v(-DRUM_HALF_T, DRUM_HALF_T, -100, "DRUM T 70",
            ext=[(DRUM_C[0] - DRUM_R, -DRUM_HALF_T), (DRUM_C[0] - DRUM_R, DRUM_HALF_T)])


def draw_bottom(v):
    v.solid(rect(0, MUZZLE_X, -SLIDE_HALF_W, SLIDE_HALF_W, 1.5))
    v.solid(rect(-26, 54, -GRIP_HALF_W, GRIP_HALF_W, 2.0))
    tx0, tx1 = _xrange(TOWER_SIDE + COLLAR_SIDE)
    v.hidden(rect(tx0, tx1, -COLLAR_HALF_W, COLLAR_HALF_W))
    v.solid(rect(96, 180, -FRAME_HALF_W, FRAME_HALF_W, 2.0))
    for x0 in RAIL_NOTCH_X:
        v.thin([(x0, -FRAME_HALF_W), (x0, FRAME_HALF_W)])
        v.thin([(x0 + RAIL_NOTCH_W, -FRAME_HALF_W), (x0 + RAIL_NOTCH_W, FRAME_HALF_W)])
    v.solid(rect(70, 128, -TG_HALF_W, TG_HALF_W, 1.0))
    v.solid(rect(DRUM_C[0] - DRUM_R, DRUM_C[0] + DRUM_R, -DRUM_HALF_T, DRUM_HALF_T))
    for k in range(DRUM_SIDES // 2 + 1):
        x = DRUM_C[0] + DRUM_R * math.cos(math.radians(360.0 * k / DRUM_SIDES))
        v.thin([(x, -DRUM_HALF_T), (x, DRUM_HALF_T)])
    v.solid(rect(-24, -4, KEY_Z0, KEY_Z1))
    v.dim_v(-DRUM_HALF_T, DRUM_HALF_T, -100, "DRUM T 70",
            ext=[(DRUM_C[0] - DRUM_R, -DRUM_HALF_T), (DRUM_C[0] - DRUM_R, DRUM_HALF_T)])
    v.dim_h(DRUM_C[0] - DRUM_R, DRUM_C[0] + DRUM_R, -62, "DRUM D 120",
            ext=[(DRUM_C[0] - DRUM_R, -DRUM_HALF_T), (DRUM_C[0] + DRUM_R, -DRUM_HALF_T)])


def _tower_frontal(v, F=lambda pts: pts):
    """Feed tower + collar as seen from front/rear (joins grip bottom to drum)."""
    ys = [q[1] for q in TOWER_SIDE]
    cys = [q[1] for q in COLLAR_SIDE]
    v.solid(F(rect(-TOWER_HALF_W, TOWER_HALF_W, min(ys), max(ys), 2.0)))
    v.solid(F(rect(-TOWER_HALF_W - 4, TOWER_HALF_W + 4, min(cys), max(cys), 2.0)))


def draw_front(v):
    F = lambda pts: [(-z, y) for z, y in pts]          # front view: screen right = gun-left
    v.solid(F(GRIP_FRONT))
    v.solid(F(TG_FRONT))
    v.solid(F(FRAME_FRONT))
    v.solid(F(REAR_SIGHT_FRONT))
    v.solid(F(SLIDE_FRONT))
    v.solid(F(FRONT_SIGHT_FRONT))
    v.thin(F(regular(8, MUZZLE_FACE_R, 0, MUZZLE_Y, 22.5)))
    v.thin(F(regular(8, BORE_R, 0, MUZZLE_Y, 22.5)))
    v.solid(F(rect(-DRUM_HALF_T, DRUM_HALF_T, DRUM_BOT_Y, DRUM_TOP_Y, 3.0)))
    ys = sorted({round(DRUM_C[1] + DRUM_R * math.sin(math.radians(360.0 * k / DRUM_SIDES)), 3)
                 for k in range(DRUM_SIDES)})
    for y in ys:
        v.thin(F([(-DRUM_HALF_T, y), (DRUM_HALF_T, y)]))
    v.solid(F(KEY_FRONT))
    _tower_frontal(v, F)
    v.dim_h(-SLIDE_HALF_W, SLIDE_HALF_W, 44, "SLIDE W 25.5",
            ext=[(-SLIDE_HALF_W, 23.75), (SLIDE_HALF_W, 23.75)])
    v.dim_h(-GRIP_HALF_W, GRIP_HALF_W, -70, "GRIP W 32")
    v.dim_h(-DRUM_HALF_T, DRUM_HALF_T, -282, "DRUM T 70",
            ext=[(-DRUM_HALF_T, DRUM_BOT_Y), (DRUM_HALF_T, DRUM_BOT_Y)])
    v.dim_v(DRUM_BOT_Y, DRUM_TOP_Y, 62, "DRUM D 120",
            ext=[(DRUM_HALF_T, DRUM_TOP_Y), (DRUM_HALF_T, DRUM_BOT_Y)])


def draw_rear(v):
    v.solid(rect(-DRUM_HALF_T, DRUM_HALF_T, DRUM_BOT_Y, DRUM_TOP_Y, 3.0))
    ys = sorted({round(DRUM_C[1] + DRUM_R * math.sin(math.radians(360.0 * k / DRUM_SIDES)), 3)
                 for k in range(DRUM_SIDES)})
    for y in ys:
        v.thin([(-DRUM_HALF_T, y), (DRUM_HALF_T, y)])
    v.solid(KEY_FRONT)
    _tower_frontal(v)
    v.solid(GRIP_REAR)
    v.solid(BEAVERTAIL_REAR)
    v.solid(SLIDE_REAR)
    v.solid(REAR_SIGHT_REAR)
    v.solid(FRONT_SIGHT_FRONT)
    v.dim_h(-10, 10, 44, "SIGHT W 20", ext=[(-10, 34), (10, 34)])
    v.dim_h(-GRIP_HALF_W, GRIP_HALF_W, -70, "GRIP W 32")
    v.dim_h(-DRUM_HALF_T, DRUM_HALF_T, -282, "DRUM T 70",
            ext=[(-DRUM_HALF_T, DRUM_BOT_Y), (DRUM_HALF_T, DRUM_BOT_Y)])


# ------------------------------------------------------------- isometric
def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    l = math.sqrt(_dot(a, a))
    return (a[0] / l, a[1] / l, a[2] / l)


IV_FRONT_LEFT = _unit((0.85, 0.5, -0.6))
IV_REAR_RIGHT = _unit((-0.85, 0.5, 0.6))


def iso_prisms():
    """(profile (x, y), z0, z1) prisms for the iso views."""
    prisms = [
        (SLIDE_LOWER_ISO, -SLIDE_HALF_W, SLIDE_HALF_W),
        (SLIDE_UPPER_ISO, -SLIDE_FLAT_HALF_W, SLIDE_FLAT_HALF_W),
        (REAR_SIGHT_SIDE, -10, 10),
        (FRONT_SIGHT_SIDE, -2, 2),
        (frame_side(), -FRAME_HALF_W, FRAME_HALF_W),
        (TG_OUTER, -TG_HALF_W, TG_HALF_W),
        (trigger_pts(), -TRIGGER_HALF_W, TRIGGER_HALF_W),
        (GRIP_SIDE, -GRIP_HALF_W, GRIP_HALF_W),
        (BEAVERTAIL, -12, 12),
        (GRIP_LIP, -GRIP_HALF_W, GRIP_HALF_W),
        (TOWER_SIDE, -TOWER_HALF_W, TOWER_HALF_W),
        (COLLAR_SIDE, -COLLAR_HALF_W, COLLAR_HALF_W),
        (drum_pts(DRUM_R), -DRUM_HALF_T, DRUM_HALF_T),
        (KEY_HEX, KEY_Z0, KEY_Z1),
    ]
    for deg in LUG_ANGLES:
        prisms.append((lug_pts(deg), -LUG_HALF_T, LUG_HALF_T))
    return prisms


def _shade(n):
    if n[1] > 0.7:
        return SHADE_TOP
    if n[1] < -0.7:
        return SHADE_BOTTOM
    if abs(n[0]) >= abs(n[2]):
        return SHADE_FRONT
    return SHADE_SIDE


def iso_faces(V):
    """Visible prism faces, far to near, projected to (right, up) mm."""
    R = _unit(_cross((0.0, 1.0, 0.0), V))
    U = _cross(V, R)
    faces = []
    for prof, z0, z1 in iso_prisms():
        n = len(prof)
        area = sum(prof[i][0] * prof[(i + 1) % n][1] - prof[(i + 1) % n][0] * prof[i][1]
                   for i in range(n)) / 2.0
        sgn = 1.0 if area > 0 else -1.0
        faces.append(([(x, y, z1) for x, y in prof], (0.0, 0.0, 1.0)))
        faces.append(([(x, y, z0) for x, y in prof], (0.0, 0.0, -1.0)))
        for i in range(n):
            x1, y1 = prof[i]
            x2, y2 = prof[(i + 1) % n]
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy)
            if L < 1e-9:
                continue
            nrm = (sgn * dy / L, -sgn * dx / L, 0.0)
            faces.append(([(x1, y1, z0), (x2, y2, z0), (x2, y2, z1), (x1, y1, z1)], nrm))
    vis = []
    for pts, nrm in faces:
        if _dot(nrm, V) <= 1e-9:
            continue
        depth = sum(_dot(p, V) for p in pts) / len(pts)
        proj = [(_dot(p, R), _dot(p, U)) for p in pts]
        vis.append((depth, proj, _shade(nrm)))
    vis.sort(key=lambda t: t[0])
    return vis


def iso_bounds(V):
    """Centre of the projected model, so the iso view sits in its cell."""
    R = _unit(_cross((0.0, 1.0, 0.0), V))
    U = _cross(V, R)
    us, vs = [], []
    for prof, z0, z1 in iso_prisms():
        for x, y in prof:
            for z in (z0, z1):
                us.append(_dot((x, y, z), R))
                vs.append(_dot((x, y, z), U))
    return (min(us) + max(us)) / 2.0, (min(vs) + max(vs)) / 2.0


def draw_iso(v, V):
    for _, proj, col in iso_faces(V):
        v.poly(proj, col, LINE, 1.2)


# ------------------------------------------------------------- layout
def view_spec(name):
    """Returns (drawer, u-range, v-range) for a named view."""
    if name == "left_side":
        return (lambda v: draw_side(v, False)), SIDE_U, SIDE_V
    if name == "right_side":
        return (lambda v: draw_side(v, True)), SIDE_U, SIDE_V
    if name == "top":
        return draw_top, SIDE_U, TB_V
    if name == "bottom":
        return draw_bottom, SIDE_U, TB_V
    if name == "front":
        return draw_front, FR_U, SIDE_V
    if name == "rear":
        return draw_rear, FR_U, SIDE_V
    V = IV_FRONT_LEFT if name == "three_quarter_front_left" else IV_REAR_RIGHT
    cu, cv = iso_bounds(V)
    return (lambda v: draw_iso(v, V)), (cu - ISO_HALF_W, cu + ISO_HALF_W), \
        (cv - ISO_HALF_H, cv + ISO_HALF_H)


TITLES = {
    "left_side": "LEFT SIDE  (winding key, window, slide stop)",
    "right_side": "RIGHT SIDE  (ejection port, key hidden)",
    "top": "TOP  (gun-left at top of sheet)",
    "bottom": "BOTTOM",
    "front": "FRONT  (muzzle view)",
    "rear": "REAR",
    "three_quarter_front_left": "ISO  FRONT-LEFT",
    "three_quarter_rear_right": "ISO  REAR-RIGHT",
}


def scale_bar(cv, x, y, S, mm=50):
    L = mm * S
    half = L / 2.0
    h = 8.0
    cv.poly([(x, y), (x + half, y), (x + half, y + h), (x, y + h)], DIM, DIM, 1.0)
    cv.poly([(x + half, y), (x + L, y), (x + L, y + h), (x + half, y + h)], BG, DIM, 1.5)
    cv.text(x, y - 12, "0", 20, DIM, "middle")
    cv.text(x + L, y - 12, "50 mm", 20, DIM, "middle")


def write_out(name, cv):
    os.makedirs(OUT_DIR, exist_ok=True)
    svg_path = os.path.join(OUT_DIR, name + ".svg")
    png_path = os.path.join(OUT_DIR, name + ".png")
    with open(svg_path, "w", encoding="utf-8") as fh:
        fh.write(cv.svg())
    subprocess.run(["convert", "-size", "%dx%d" % (cv.W, cv.H), "xc:" + BG,
                    "-draw", cv.mvg(), png_path], check=True)
    return png_path


def build_standalone(name):
    drawer, (u0, u1), (v0, v1) = view_spec(name)
    W = int(round((u1 - u0) * S_STANDALONE))
    H = int(round((v1 - v0) * S_STANDALONE)) + HEAD_PX + FOOT_PX
    cv = Canvas(W, H)
    v = View(cv, 0, HEAD_PX, S_STANDALONE, u0, u1, v0, v1)
    drawer(v)
    cv.text(20, 50, TITLES[name], 26, TITLE, "start")
    scale_bar(cv, W - 50 * S_STANDALONE - 40, 70, S_STANDALONE)
    cv.text(20, H - 22, FOOTER, 20, TITLE, "start")
    return cv


def build_sheet():
    names = {
        "left_side": (0, 0), "right_side": (1, 0),
        "top": (0, 1), "bottom": (1, 1),
        "front": (0, 2), "rear": (1, 2), "three_quarter_front_left": (2, 2),
        "three_quarter_rear_right": (2, 2),
    }
    S = S_SHEET
    colW = (SIDE_U[1] - SIDE_U[0]) * S
    G = 60.0
    rowH1 = (SIDE_V[1] - SIDE_V[0]) * S
    rowH2 = (TB_V[1] - TB_V[0]) * S
    ROWGAP = 70.0
    col_x = [c * (colW + G) for c in range(3)]
    row_y = [HEAD_PX]
    row_y.append(row_y[0] + rowH1 + ROWGAP)
    row_y.append(row_y[1] + rowH2 + ROWGAP)
    W = int(round(3 * colW + 2 * G))
    H = int(round(row_y[2] + rowH1 + FOOT_PX))
    cv = Canvas(W, H)
    cv.text(30, 62, "GLOCK-STYLE PISTOL + 50-RD DRUM — ORTHOGRAPHIC REFERENCE SHEET", 30, TITLE, "start")
    scale_bar(cv, W - 50 * S - 40, 40, S)
    cv.text(30, H - 22, FOOTER, 20, TITLE, "start")
    # the rear-right iso shares the front-left iso's cell, so only one iso goes on the sheet
    for name in ("left_side", "right_side", "top", "bottom", "front", "rear",
                 "three_quarter_front_left"):
        col, row = names[name]
        drawer, (u0, u1), (v0, v1) = view_spec(name)
        ox = col_x[col]
        oy = row_y[row]
        if name.startswith("three_quarter"):
            ox = col_x[2]
            oy = row_y[2]
        v = View(cv, ox, oy, S, u0, u1, v0, v1)
        drawer(v)
        cv.text(ox + 14, oy + 34, TITLES[name], 24, TITLE, "start")
    return cv


def main():
    names = ["left_side", "right_side", "top", "bottom", "front", "rear",
             "three_quarter_front_left", "three_quarter_rear_right"]
    for name in names:
        print(write_out(name, build_standalone(name)))
    print(write_out("sheet_all", build_sheet()))


if __name__ == "__main__":
    main()
