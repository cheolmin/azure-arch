"""Orthogonal edge routing for grid / manual / fallback layouts: candidate right-angle routes between two boxes,
scored against obstacles (other nodes, frames, group titles, lines already drawn)."""
from __future__ import annotations

from .geom import clean, collinear, cross, grow, length, seg_hits_box, sides


def default_route(sb, db, s_icy, d_icy, s_icon: bool, d_icon: bool):
    """Straight or one-jog route between the facing sides of two boxes."""
    sx, sy, sw, sh = sb
    dx, dy, dw, dh = db
    scx, dcx = sx + sw / 2, dx + dw / 2
    scy = sy + (s_icy if s_icon else sh / 2)
    dcy = dy + (d_icy if d_icon else dh / 2)
    ddx, ddy = dcx - scx, dcy - scy
    if abs(ddx) >= abs(ddy) * 0.9:
        x1 = sx + sw if ddx > 0 else sx
        x2 = dx if ddx > 0 else dx + dw
        if abs(ddy) < 2:
            return [(x1, scy), (x2, scy)]
        mx = (x1 + x2) / 2
        return [(x1, scy), (mx, scy), (mx, dcy), (x2, dcy)]
    y1 = sy + sh if ddy > 0 else sy
    y2 = dy if ddy > 0 else dy + dh
    if abs(ddx) < 2:
        return [(scx, y1), (scx, y2)]
    my = (y1 + y2) / 2
    return [(scx, y1), (scx, my), (dcx, my), (dcx, y2)]


def route_candidates(sb, db, s_icy, d_icy, s_icon: bool, d_icon: bool):
    sx, sy, sw, sh = sb
    dx, dy, dw, dh = db
    scx, dcx = sx + sw / 2, dx + dw / 2
    scy = sy + (s_icy if s_icon else sh / 2)
    dcy = dy + (d_icy if d_icon else dh / 2)
    c = []
    x1, x2 = (sx + sw, dx) if dcx >= scx else (sx, dx + dw)
    for f in (0.5, 0.25, 0.75):
        mx = x1 + (x2 - x1) * f
        c.append([(x1, scy), (mx, scy), (mx, dcy), (x2, dcy)])
    y1, y2 = (sy + sh, dy) if dcy >= scy else (sy, dy + dh)
    for f in (0.5, 0.25, 0.75):
        my = y1 + (y2 - y1) * f
        c.append([(scx, y1), (scx, my), (dcx, my), (dcx, y2)])
    # L-shapes: leave sideways and enter from the top/bottom, or the other way round
    c.append([(sx + sw if dcx > scx else sx, scy), (dcx, scy), (dcx, dy if scy < dcy else dy + dh)])
    c.append([(scx, sy + sh if dcy > scy else sy), (scx, dcy), (dx if scx < dcx else dx + dw, dcy)])
    # U-shapes around both boxes (just outside, and beyond a group frame's padding)
    for m in (18, 36):
        X = max(sx + sw, dx + dw) + m
        c.append([(sx + sw, scy), (X, scy), (X, dcy), (dx + dw, dcy)])
        X = min(sx, dx) - m
        c.append([(sx, scy), (X, scy), (X, dcy), (dx, dcy)])
        Y = max(sy + sh, dy + dh) + m
        c.append([(scx, sy + sh), (scx, Y), (dcx, Y), (dcx, dy + dh)])
        Y = min(sy, dy) - m
        c.append([(scx, sy), (scx, Y), (dcx, Y), (dcx, dy)])
    # straight lines where the boxes share an x (or y) range: no jog for small centre offsets
    lo, hi = max(sx, dx) + 10, min(sx + sw, dx + dw) - 10
    if lo <= hi and (dy >= sy + sh or sy >= dy + dh):
        x = min(max(scx if s_icon else (scx + dcx) / 2, lo), hi)
        c.append([(x, sy + sh), (x, dy)] if dy >= sy + sh else [(x, sy), (x, dy + dh)])
    lo, hi = max(sy, dy) + 8, min(sy + sh, dy + dh) - 8
    if lo <= hi and (dx >= sx + sw or sx >= dx + dw):
        y = min(max(scy if s_icon else (scy + dcy) / 2, lo), hi)
        c.append([(sx + sw, y), (dx, y)] if dx >= sx + sw else [(sx, y), (dx + dw, y)])
    return [clean(p) for p in c]


def route_score(pts, own, obstacles, frames, drawn, area, labels=(), ends=(None, None)):
    segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    if not segs:
        return 1e9
    for b in own:  # never run back through the own boxes
        if any(seg_hits_box(p, q, grow(b, -2)) for p, q in segs):
            return 1e9
    sc = 0.0
    for ob in obstacles:
        if any(seg_hits_box(p, q, grow(ob, 4)) for p, q in segs):
            sc += 1000
        if any(collinear(sg, sd, 6) >= 10 for sd in sides(ob) for sg in segs):
            sc += 300
    for lb in labels:
        if any(seg_hits_box(p, q, grow(lb, 2)) for p, q in segs):
            sc += 600
    for fb in frames:
        if any(collinear(sg, sd, 12) >= 10 for sd in sides(fb) for sg in segs):
            sc += 600  # a line on a frame reads as badly as a line through a title
    for p, q in segs[1:-1]:  # a bend inside a frame (zone, subnet) reads worse than one in open space
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        sc += 25 * sum(1 for fb in frames if fb[0] < mid[0] < fb[0] + fb[2] and fb[1] < mid[1] < fb[1] + fb[3])
    for d_pts, d_src, d_dst in drawn:
        ds = [(d_pts[i], d_pts[i + 1]) for i in range(len(d_pts) - 1)]
        fan = (ends[0] and ends[0] == d_src) or (ends[1] and ends[1] == d_dst)  # shared trunk is fine
        if not fan and any(collinear(a, b, 6) >= 10 for a in segs for b in ds):
            sc += 400
        if not ({ends[0], ends[1]} & {d_src, d_dst}):
            sc += 40 * sum(1 for a in segs for b in ds if cross(a, b))
    ax0, ay0, ax1, ay1 = area
    if any(not (ax0 - 1 <= p[0] <= ax1 + 1 and ay0 - 1 <= p[1] <= ay1 + 1) for p in pts):
        sc += 500
    total = sum(length(p, q) for p, q in segs)
    if length(*segs[-1]) < 12 or total < 20:
        sc += 150
    sc += 120 * sum(1 for p, q in segs[1:-1] if length(p, q) < 10)  # tiny jogs look like drawing slips
    return sc + 8 * (len(pts) - 2) + total / 50


def _port(b, side, icy, icon):
    x, y, w, h = b
    cy = y + (icy if icon else h / 2)
    return {"left": (x, cy), "right": (x + w, cy), "top": (x + w / 2, y), "bottom": (x + w / 2, y + h)}[side]


def side_candidates(sb, db, s_icy, d_icy, s_icon, d_icon, exit_, enter_):
    """Right-angle routes that leave / enter on the requested sides (missing side: try all four)."""
    out = []
    norm = {"left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1)}
    for s0 in ([exit_] if exit_ else list(norm)):
        for s1 in ([enter_] if enter_ else list(norm)):
            p0, p1 = _port(sb, s0, s_icy, s_icon), _port(db, s1, d_icy, d_icon)
            o0 = (p0[0] + norm[s0][0] * 18, p0[1] + norm[s0][1] * 18)
            o1 = (p1[0] + norm[s1][0] * 18, p1[1] + norm[s1][1] * 18)
            h0, h1 = s0 in ("left", "right"), s1 in ("left", "right")
            c = [[p0, o0, (o0[0], o1[1]), o1, p1], [p0, o0, (o1[0], o0[1]), o1, p1]]
            if h0 and h1:
                mx = (p0[0] + p1[0]) / 2
                c.append([p0, (mx, p0[1]), (mx, p1[1]), p1])
            elif not h0 and not h1:
                my = (p0[1] + p1[1]) / 2
                c.append([p0, (p0[0], my), (p1[0], my), p1])
            elif h0:
                c.append([p0, (p1[0], p0[1]), p1])
            else:
                c.append([p0, (p0[0], p1[1]), p1])
            out += [clean(p) for p in c]
    return out


def best_route(sb, db, s_icy, d_icy, s_icon, d_icon, obstacles, frames, drawn, area, labels=(),
               ends=(None, None), exit_=None, enter_=None, own=None, vis=None):
    args = (own or [sb, db], obstacles, frames, drawn, area, labels, ends)
    pairs = [(sb, db)] + ([vis] if vis and (list(vis[0]) != list(sb) or list(vis[1]) != list(db)) else [])
    if exit_ or enter_:
        cands = [c_ for s_, d_ in pairs for c_ in side_candidates(s_, d_, s_icy, d_icy, s_icon, d_icon, exit_, enter_)]
        return min(cands, key=lambda c_: route_score(c_, *args))
    base = clean(default_route(sb, db, s_icy, d_icy, s_icon, d_icon))
    best, bs = base, route_score(base, *args) - 1  # keep the default on ties
    if bs < 8 * (len(base) - 2) + 60:  # default route is already clean
        return best
    for s_, d_ in pairs:
        for cand in route_candidates(s_, d_, s_icy, d_icy, s_icon, d_icon):
            s = route_score(cand, *args)
            if s < bs:
                best, bs = cand, s
    return best


def trim_icon_ends(pts, sbox, dbox, icon_w, s_icon, d_icon):
    """Pull horizontal end segments in from the node box border to the icon edge."""
    pts = [list(p) for p in pts]
    if len(pts) < 2:
        return [tuple(p) for p in pts]
    for (i, j, box, is_icon) in ((0, 1, sbox, s_icon), (-1, -2, dbox, d_icon)):
        if not is_icon:
            continue
        a, bpt = pts[i], pts[j]
        x, y, w, h = box
        cx = x + w / 2
        if abs(a[1] - bpt[1]) < 0.5:  # horizontal end segment
            a[0] = cx + icon_w / 2 + 4 if a[0] >= cx else cx - icon_w / 2 - 4
    return [tuple(p) for p in pts]
