"""Geometry helpers on boxes `[x, y, w, h]`, points `(x, y)` and segments `(p, q)`. Used by routing, label placement
and the lint, so they all measure the same way."""
from __future__ import annotations

import math
from typing import Optional


def ixy(a, b):
    """Overlap extent (ix, iy) of two boxes; negative when apart."""
    ix = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    iy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return ix, iy


def overlaps(a, b, tol: float = 0.0) -> bool:
    ix, iy = ixy(a, b)
    return ix > tol and iy > tol


def inside(inner, outer, tol=2.0) -> bool:
    return (inner[0] >= outer[0] - tol and inner[1] >= outer[1] - tol and
            inner[0] + inner[2] <= outer[0] + outer[2] + tol and inner[1] + inner[3] <= outer[1] + outer[3] + tol)


def grow(b, d):
    return [b[0] - d, b[1] - d, b[2] + 2 * d, b[3] + 2 * d]


def bbox(boxes):
    xs = [b[0] for b in boxes] + [b[0] + b[2] for b in boxes]
    ys = [b[1] for b in boxes] + [b[1] + b[3] for b in boxes]
    return min(xs), min(ys), max(xs), max(ys)


def segs(pts):
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]


def length(p, q) -> float:
    return math.hypot(q[0] - p[0], q[1] - p[1])


def axis(p, q, tol=1.5) -> Optional[str]:
    if abs(p[1] - q[1]) <= tol:
        return "h"
    if abs(p[0] - q[0]) <= tol:
        return "v"
    return None


def seg_hits_box(p, q, box) -> bool:
    """Liang-Barsky: does segment p->q pass through the (open) box?"""
    x0, y0, x1, y1 = box[0], box[1], box[0] + box[2], box[1] + box[3]
    if box[2] <= 0 or box[3] <= 0:
        return False
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-9:
            if qq <= 0:
                return False
            continue
        t = qq / pp
        if pp < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return False
    return (t1 - t0) * math.hypot(dx, dy) > 2.0


def sides(b):
    x0, y0, x1, y1 = b[0], b[1], b[0] + b[2], b[1] + b[3]
    return [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))]


def collinear(a, b, tol) -> float:
    """Length two axis-parallel segments run on top of each other (0 if not parallel / not close)."""
    (p, q), (r, s) = a, b
    ka, kb = axis(p, q), axis(r, s)
    if not ka or ka != kb:
        return 0.0
    if ka == "h":
        if abs(p[1] - r[1]) > tol:
            return 0.0
        lo, hi = max(min(p[0], q[0]), min(r[0], s[0])), min(max(p[0], q[0]), max(r[0], s[0]))
    else:
        if abs(p[0] - r[0]) > tol:
            return 0.0
        lo, hi = max(min(p[1], q[1]), min(r[1], s[1])), min(max(p[1], q[1]), max(r[1], s[1]))
    return max(0.0, hi - lo)


def cross(a, b, margin=4.0) -> bool:
    """Proper crossing of two segments, away from their ends."""
    (p, q), (r, s) = a, b
    d = (q[0] - p[0]) * (s[1] - r[1]) - (q[1] - p[1]) * (s[0] - r[0])
    if abs(d) < 1e-9:
        return False
    t = ((r[0] - p[0]) * (s[1] - r[1]) - (r[1] - p[1]) * (s[0] - r[0])) / d
    u = ((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / d
    la, lb = length(p, q), length(r, s)
    if la < 1 or lb < 1:
        return False
    ma, mb = margin / la, margin / lb
    return ma < t < 1 - ma and mb < u < 1 - mb


def dist_seg(pt, p, q) -> float:
    dx, dy = q[0] - p[0], q[1] - p[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((pt[0] - p[0]) * dx + (pt[1] - p[1]) * dy) / L2))
    return math.hypot(pt[0] - (p[0] + t * dx), pt[1] - (p[1] + t * dy))


def dist_box(pt, b) -> float:
    dx = max(b[0] - pt[0], 0, pt[0] - (b[0] + b[2]))
    dy = max(b[1] - pt[1], 0, pt[1] - (b[1] + b[3]))
    return math.hypot(dx, dy)


def depth_in(pt, b) -> float:
    if not (b[0] < pt[0] < b[0] + b[2] and b[1] < pt[1] < b[1] + b[3]):
        return 0.0
    return min(pt[0] - b[0], b[0] + b[2] - pt[0], pt[1] - b[1], b[1] + b[3] - pt[1])


def diamond_val(pt, b) -> float:
    """< 1 inside the diamond inscribed in box b, 1 on the outline."""
    cx, cy, hw, hh = b[0] + b[2] / 2, b[1] + b[3] / 2, max(1.0, b[2] / 2), max(1.0, b[3] / 2)
    return abs(pt[0] - cx) / hw + abs(pt[1] - cy) / hh


def clean(pts):
    """Drop duplicate points and the middle points of straight runs."""
    out = []
    for p in pts:
        if out and abs(p[0] - out[-1][0]) < 0.5 and abs(p[1] - out[-1][1]) < 0.5:
            continue
        out.append(p)
    k = 1
    while k < len(out) - 1:
        a, b, c = out[k - 1], out[k], out[k + 1]
        if (abs(a[0] - b[0]) < 0.5 and abs(b[0] - c[0]) < 0.5) or (abs(a[1] - b[1]) < 0.5 and abs(b[1] - c[1]) < 0.5):
            out.pop(k)
        else:
            k += 1
    return out
