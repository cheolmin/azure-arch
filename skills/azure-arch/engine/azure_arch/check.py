"""Geometry lint on the rendered elements: boxes and lines that make a diagram look broken.

Finds: boxes on top of each other, boxes cut by a group frame, group frames cutting each other, lines through boxes or
text, lines on a frame or on another line, line crossings, arrows too short to see, arrowheads hidden under a box,
detours, text that overlaps other text or leaves the canvas.
Works on the Canvas elements (`canvas.elems`), so the lint reads what the picture contains.
"""
from __future__ import annotations

from typing import Optional

from . import geom as G
from .text import LINE_FACTOR, Para, measure_paras

FILLED = {"box", "pill", "diamond", "decision", "rect", "round", "ellipse", "card", "step"}


def _get(e, k, default=None):
    return e.get(k, default) if isinstance(e, dict) else getattr(e, k, default)


def ink_box(e) -> list[float]:
    """Extent of the rendered text inside a text element."""
    paras = _get(e, "paras")
    x, y, w, h = _get(e, "box")
    if not paras:
        return [x, y, w, h]
    ins = _get(e, "inset", 0) or 0
    ps = [Para(p["text"], p["px"], p.get("bold", False), p.get("space_before", 0)) for p in paras]
    th, _, mw = measure_paras(ps, w - 2 * ins)
    mw = min(mw, w - 2 * ins)
    al, va = _get(e, "align") or "left", _get(e, "valign") or "top"
    ix = x + ins + {"left": 0, "center": (w - 2 * ins - mw) / 2, "right": w - 2 * ins - mw}.get(al, 0)
    iy = y + ins + {"top": 0, "middle": (h - 2 * ins - th) / 2, "bottom": h - 2 * ins - th}.get(va, 0)
    return [ix, iy, mw, th]


def _issue(sev, rule, msg, ids=None, fix=None):
    return {"severity": sev, "rule": rule, "message": msg, "ids": ids or [], "fix": fix}


def to_dict(elems, canvas_size=None) -> dict:
    """Canvas elements -> {nodes, groups, edges, texts} for `check`."""
    d = {"nodes": [], "groups": [], "edges": [], "texts": [], "canvas": canvas_size}
    for e in elems:
        role = e.role
        if role == "diagram-node":
            d["nodes"].append({"id": e.id, "ref": e.ref, "box": e.box, "geom": e.geom, "label": e.text, "core": e.core,
                               "naming": e.extra.get("naming"), "icon": e.icon})
        elif role == "diagram-group":
            d["groups"].append({"id": e.id, "ref": e.ref, "box": e.box, "label": e.text})
        elif e.kind == "line" and e.pts and len(e.pts) >= 2:
            d["edges"].append({"id": e.id, "ref": e.ref, "pts": [tuple(p) for p in e.pts], "dash": e.dash,
                               "arrow": e.arrow, "head": e.head})
        elif e.kind == "text" and (e.text or "").strip():
            d["texts"].append({"id": e.id, "box": ink_box(e), "text": e.text, "owner": e.ref, "kind": role,
                               "raw_box": e.box})
    return d


def check_elems(elems, canvas_size=None) -> list[dict]:
    return check(to_dict(elems, canvas_size))


def check(d: dict) -> list[dict]:
    nodes, groups, edges, texts = d.get("nodes", []), d.get("groups", []), d.get("edges", []), d.get("texts", [])
    out: list[dict] = []
    byref = {n["ref"]: n for n in nodes if n.get("ref")}
    gref = {g["ref"]: g for g in groups if g.get("ref")}
    owned: dict[str, list] = {}
    for t in texts:
        if t.get("owner") and t.get("box") and t["kind"] == "node-label":
            owned.setdefault(t["owner"], []).append(t["box"])

    def solids(n, labels=True):
        """Visible parts: icon + label text for icon nodes (their bounding box is mostly empty), else the box."""
        if n.get("core"):
            return [(n["core"], False)] + ([(b_, True) for b_ in owned.get(n.get("ref"), [])] if labels else [])
        return [(n["box"], False)]

    def nm(x):
        return x.get("label") or x.get("ref") or x.get("id") or "?"

    # boxes on top of each other
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a, b = nodes[i], nodes[j]
            hit = None
            for sa, la in solids(a):
                for sb, lb in solids(b):
                    if la and lb:
                        continue  # two labels: text-overlap reports it
                    ix, iy = G.ixy(sa, sb)
                    if ix > 3 and iy > 3:
                        hit = (ix, iy)
                        break
                if hit:
                    break
            if hit:
                out.append(_issue("error", "node-overlap",
                                  f"boxes '{nm(a)}' and '{nm(b)}' overlap ({hit[0]:.0f}x{hit[1]:.0f}px)",
                                  [a["id"], b["id"]], "move one node (pos) so every box has its own space"))
    # boxes cut by a group frame
    for n in nodes:
        for g in groups:
            if any(G.ixy(s_, g["box"])[0] > 2 and G.ixy(s_, g["box"])[1] > 2 and not G.inside(s_, g["box"])
                   for s_, _ in solids(n)):
                out.append(_issue("error", "node-on-border", f"box '{nm(n)}' crosses the frame of group '{nm(g)}'",
                                  [n["id"], g["id"]], "put the node fully inside the group (pos / group:) or fully outside"))
    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            a, b = groups[i], groups[j]
            ix, iy = G.ixy(a["box"], b["box"])
            if ix > 4 and iy > 4 and not G.inside(a["box"], b["box"]) and not G.inside(b["box"], a["box"]):
                out.append(_issue("error", "group-overlap", f"group frames '{nm(a)}' and '{nm(b)}' cut each other",
                                  [a["id"], b["id"]], "nest the groups (parent:) or move their members apart"))

    def ends(e):
        r = e.get("ref") or ""
        src, dst = (r.split(">", 1) + [""])[:2] if ">" in r else (None, None)
        return [src, dst]

    eends = {e["id"]: ends(e) for e in edges}
    label_of = {x.get("ref"): (x.get("label") or x.get("ref")) for x in nodes + groups if x.get("ref")}

    def ename(e):
        a, b = eends.get(e["id"], (None, None))
        return f"{label_of.get(a, a or '?')}->{label_of.get(b, b or '?')}"

    for e in edges:
        pts = e["pts"]
        if len(pts) < 2:
            continue
        name = ename(e)
        src, dst = eends[e["id"]]
        own = {x for x in (src, dst) if x}
        sg = G.segs(pts)
        total = sum(G.length(p, q) for p, q in sg)
        hit = []
        for n in nodes:
            if n.get("ref") in own:
                continue
            if G.dist_box(pts[0], n["box"]) <= 1 or G.dist_box(pts[-1], n["box"]) <= 1:
                continue
            cores = [G.grow(s_, -3) for s_, _ in solids(n, labels=False)]
            if any(G.seg_hits_box(p, q, c_) for p, q in sg for c_ in cores):
                hit.append(nm(n))
        if hit:
            out.append(_issue("error", "edge-through-node",
                              f"line {name} runs through box '{hit[0]}'" + (f" (+{len(hit) - 1})" if len(hit) > 1 else ""),
                              [e["id"]], "give the line a clear path: move nodes (pos), or set exit / enter"))
        along = None
        for g in groups:
            if g.get("ref") in own:
                continue
            for sd in G.sides(g["box"]):
                if any(G.collinear(s_, sd, 10) >= 14 for s_ in sg):
                    along = f"the frame of group '{nm(g)}'"
                    break
            if along:
                break
        if not along:
            for n in nodes:
                if n.get("ref") in own:
                    continue
                if any(G.collinear(s_, sd, 4) >= 12 for c_, _ in solids(n, labels=False) for sd in G.sides(c_) for s_ in sg):
                    along = f"the border of box '{nm(n)}'"
                    break
        if along:
            out.append(_issue("warning", "edge-on-border", f"line {name} runs on {along}", [e["id"]],
                              "keep lines 12 px away from frames: other pos, or set exit / enter"))
        last = G.length(*sg[-1])
        if total < 20 or (e.get("arrow") and last < 10):
            out.append(_issue("warning", "edge-short",
                              f"line {name} is only {total:.0f}px long (last piece {last:.0f}px): the arrow is hard to see",
                              [e["id"]], "leave 32 px between the two boxes, or drop the line"))
        for k, pt, is_head in ((src, pts[0], bool(e.get("head"))), (dst, pts[-1], bool(e.get("arrow")))):
            n = byref.get(k) or gref.get(k)
            if not n:
                continue
            geom = n.get("geom") or "box"
            if geom in ("diamond", "decision"):
                v = G.diamond_val(pt, n["box"])
                gap = (v - 1) * min(n["box"][2], n["box"][3]) / 2
                depth = (1 - v) * min(n["box"][2], n["box"][3]) / 2
            else:
                gap, depth = G.dist_box(pt, n["box"]), G.depth_in(pt, n["box"])
            if gap > 8:
                out.append(_issue("warning", "edge-gap", f"line {name} stops {gap:.0f}px before '{nm(n)}'", [e["id"]],
                                  "connect the line to the box border"))
            elif depth > 6 and geom in FILLED:
                out.append(_issue("warning", "edge-hidden",
                                  f"{'arrowhead' if is_head else 'line end'} of {name} is hidden under box '{nm(n)}' "
                                  f"({depth:.0f}px inside)", [e["id"]], "end the line on the box border"))
        bends = len(pts) - 2
        if bends > 4:
            out.append(_issue("warning", "edge-detour", f"line {name} bends {bends} times", [e["id"]],
                              "put the two boxes in line (same row / column) or use layout: auto"))
        if len(pts) >= 3 and any(G.axis(p, q) is None and G.length(p, q) > 6 for p, q in sg):
            out.append(_issue("warning", "edge-diagonal", f"line {name} mixes diagonal and right-angle pieces", [e["id"]],
                              "use right angles only (route: orthogonal) or one straight line"))
        jog = [G.length(p, q) for p, q in sg[1:-1] if G.length(p, q) < 10]
        if jog:
            out.append(_issue("warning", "edge-jog", f"line {name} has a {jog[0]:.0f}px jog: looks like a drawing slip",
                              [e["id"]], "line the two boxes up (same x / y) so the line runs straight"))
        for t in texts:
            tb = t.get("box")
            if not tb or t["kind"] == "title" or (t.get("owner") and (t["owner"] in own or t["owner"] == e.get("ref"))):
                continue
            if any(G.seg_hits_box(p, q, G.grow(tb, -2)) for p, q in sg):
                out.append(_issue("warning", "edge-over-text", f"line {name} runs through the text '{(t.get('text') or '')[:24]}'",
                                  [e["id"], t["id"]], "route the line beside the text (exit / enter) or move the label"))
                break
    # lines on top of each other, and crossings
    crossings = []
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            a, b = edges[i], edges[j]
            (sa_, da_), (sb_, db_) = eends[a["id"]], eends[b["id"]]
            fan = (sa_ and sa_ == sb_) or (da_ and da_ == db_)
            shared = {x for x in (sa_, da_) if x} & {x for x in (sb_, db_) if x}
            s1, s2 = G.segs(a["pts"]), G.segs(b["pts"])
            if not fan and any(G.collinear(p, q, 3) >= 14 for p in s1 for q in s2):
                out.append(_issue("warning", "edge-overlap", f"lines {ename(a)} and {ename(b)} run on top of each other",
                                  [a["id"], b["id"]], "separate the routes (set exit / enter, or use another row)"))
            elif not shared and any(G.cross(p, q) for p in s1 for q in s2):
                crossings.append((a, b))
    if crossings:
        a, b = crossings[0]
        out.append(_issue("warning" if len(crossings) >= 2 else "info", "edge-crossing",
                          f"{len(crossings)} line crossing(s), e.g. {ename(a)} x {ename(b)}",
                          [a["id"], b["id"]], "reorder nodes (pos) so lines do not cross"))
    # edge labels on boxes or frame lines
    for t in texts:
        if t["kind"] != "edge-label":
            continue
        for g in groups:
            if any(G.seg_hits_box(sd[0], sd[1], G.grow(t["box"], 2)) for sd in G.sides(g["box"])):
                out.append(_issue("warning", "label-on-frame",
                                  f"line label '{(t.get('text') or '')[:20]}' sits on the frame of group '{nm(g)}'",
                                  [t["id"], g["id"]], "shorten the label or move it into the node sub"))
                break
        for n in nodes:
            if any(G.ixy(t["box"], s_)[0] > 3 and G.ixy(t["box"], s_)[1] > 3 for s_, _ in solids(n, labels=True)):
                out.append(_issue("warning", "label-over-node", f"line label '{(t.get('text') or '')[:20]}' sits on box '{nm(n)}'",
                                  [t["id"], n["id"]], "shorten the label or give the line a longer straight piece"))
                break
    # text on text, text outside the canvas, service name under an icon
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            ix, iy = G.ixy(a["box"], b["box"])
            if ix > 2 and iy > 2:
                out.append(_issue("error", "text-overlap",
                                  f"text '{(a.get('text') or '')[:20]}' overlaps text '{(b.get('text') or '')[:20]}'",
                                  [a["id"], b["id"]], "move a node (pos), shorten a label, or give the line more room"))
    cs = d.get("canvas")
    if cs:
        for t in texts:
            x, y, w, h = t["box"]
            if x < -0.5 or y < -0.5 or x + w > cs[0] + 0.5 or y + h > cs[1] + 0.5:
                out.append(_issue("error", "text-outside", f"text '{(t.get('text') or '')[:20]}' leaves the canvas",
                                  [t["id"]], "enlarge the canvas (size) or shorten the text"))
    for n in nodes:
        if n.get("naming"):
            out.append(_issue("warning", "icon-label",
                              f"label '{(n.get('label') or '')[:40]}' under {n.get('icon')} does not name the service",
                              [n["id"]], f"label: {n['naming']}; put the role in sub:"))
    return out
