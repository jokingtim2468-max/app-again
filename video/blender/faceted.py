"""Faceted low-poly geometry in pure Python (no bpy).

Every solid is the convex hull of a small point set, so it is made of flat
planar facets with chamfered edges and no curves or spheres. Planar hull
faces are fan-triangulated, then each part is a closed shell.
"""
import math

EPS = 1e-7


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    length = math.sqrt(_dot(a, a))
    return (a[0] / length, a[1] / length, a[2] / length) if length > 0 else (0.0, 0.0, 0.0)


def dedupe(points, tol=1e-6):
    out = []
    for p in points:
        p = (float(p[0]), float(p[1]), float(p[2]))
        if not any(abs(p[0] - q[0]) < tol and abs(p[1] - q[1]) < tol and abs(p[2] - q[2]) < tol
                   for q in out):
            out.append(p)
    return out


def convex_hull(points):
    """Return (vertices, triangles) of the convex hull, outward winding (CCW from outside).

    Brute force over point triples, which is fast for the 8-60 point sets used here.
    """
    pts = dedupe(points)
    n = len(pts)
    if n < 4:
        raise ValueError("convex hull needs at least 4 non-coplanar points")
    centroid = (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)
    planes = {}
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                nrm = _cross(_sub(pts[j], pts[i]), _sub(pts[k], pts[i]))
                if math.sqrt(_dot(nrm, nrm)) < EPS:
                    continue
                nrm = _norm(nrm)
                off = _dot(nrm, pts[i])
                dists = [_dot(nrm, p) - off for p in pts]
                if all(d <= EPS for d in dists):
                    pass
                elif all(d >= -EPS for d in dists):
                    nrm = (-nrm[0], -nrm[1], -nrm[2])
                    off = -off
                else:
                    continue
                key = (round(nrm[0], 5), round(nrm[1], 5), round(nrm[2], 5), round(off, 5))
                if key not in planes:
                    on_plane = [m for m in range(n) if abs(_dot(nrm, pts[m]) - off) < 1e-5]
                    planes[key] = (nrm, on_plane)
    tris = []
    for nrm, on_plane in planes.values():
        face = [pts[m] for m in on_plane]
        c = (sum(p[0] for p in face) / len(face), sum(p[1] for p in face) / len(face),
             sum(p[2] for p in face) / len(face))
        # basis in the plane for angular ordering
        ref = _norm(_cross(nrm, (1.0, 0.0, 0.0)))
        if _dot(ref, ref) < 1e-9:
            ref = _norm(_cross(nrm, (0.0, 1.0, 0.0)))
        other = _cross(nrm, ref)
        order = sorted(on_plane, key=lambda m: math.atan2(
            _dot(_sub(pts[m], c), other), _dot(_sub(pts[m], c), ref)))
        for t in range(1, len(order) - 1):
            a, b, cc = order[0], order[t], order[t + 1]
            # orient outward: normal must point away from the hull centroid
            tri_n = _cross(_sub(pts[b], pts[a]), _sub(pts[cc], pts[a]))
            if _dot(tri_n, _sub(pts[a], centroid)) < 0:
                a, b = b, a
            tris.append((a, b, cc))
    return pts, tris


def is_closed(triangles):
    """True when every directed edge has exactly one reverse partner (a closed, consistently wound shell)."""
    directed = {}
    for a, b, c in triangles:
        for u, v in ((a, b), (b, c), (c, a)):
            directed[(u, v)] = directed.get((u, v), 0) + 1
    for (u, v), count in directed.items():
        if count != 1 or directed.get((v, u), 0) != 1:
            return False
    return True


def oct_ring(cx, cy, z, rx, ry, chamfer=0.35):
    """Eight-point chamfered outline in the XY plane at height z."""
    k = 1.0 - chamfer
    return [
        (cx + rx, cy + ry * k, z), (cx + rx, cy - ry * k, z),
        (cx + rx * k, cy + ry, z), (cx + rx * k, cy - ry, z),
        (cx - rx * k, cy + ry, z), (cx - rx * k, cy - ry, z),
        (cx - rx, cy + ry * k, z), (cx - rx, cy - ry * k, z),
    ]


def chamfered_box(center, size, chamfer=0.3):
    """Points of a box with chamfered edges and corners (hull it to get the solid)."""
    cx, cy, cz = center
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    k = 1.0 - chamfer
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                for a, b, c in ((1, k, k), (k, 1, k), (k, k, 1)):
                    pts.append((cx + sx * a * hx, cy + sy * b * hy, cz + sz * c * hz))
    return dedupe(pts)


def tube(a, b, radius, sides=6, end_scale=0.55):
    """Faceted tube from point a to b with chamfered ends (no flat caps)."""
    axis = _sub(b, a)
    length = math.sqrt(_dot(axis, axis))
    d = _norm(axis)
    ref = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = _norm(_cross(d, ref))
    v = _cross(d, u)
    rings = [(0.0, radius * end_scale), (min(0.08, 0.2 * length) / length, radius),
             (1.0 - min(0.08, 0.2 * length) / length, radius), (1.0, radius * end_scale)]
    pts = []
    for t, r in rings:
        center = (a[0] + axis[0] * t, a[1] + axis[1] * t, a[2] + axis[2] * t)
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides + math.pi / sides
            pts.append((center[0] + r * (math.cos(ang) * u[0] + math.sin(ang) * v[0]),
                        center[1] + r * (math.cos(ang) * u[1] + math.sin(ang) * v[1]),
                        center[2] + r * (math.cos(ang) * u[2] + math.sin(ang) * v[2])))
    return pts


def solid(points):
    """Convenience: hull a point list to (vertices, triangles)."""
    return convex_hull(points)


def merge(parts):
    """Combine solids into one vertex/face list.

    parts: iterable of (name, points, material_index). Returns
    (vertices, faces, face_material, part_ranges). Parts that overlap are kept
    as separate closed shells, not boolean-unioned.
    """
    verts, faces, mats, ranges = [], [], [], {}
    for name, points, mat in parts:
        vs, ts = convex_hull(points)
        base = len(verts)
        verts.extend(vs)
        start = len(faces)
        for t in ts:
            faces.append((t[0] + base, t[1] + base, t[2] + base))
            mats.append(mat)
        ranges.setdefault(name, []).append((start, len(faces)))
    return verts, faces, mats, ranges
