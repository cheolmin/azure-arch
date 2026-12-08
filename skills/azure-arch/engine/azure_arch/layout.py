"""Layout: nodes, nested group frames, routed edges and side labels, drawn through the Canvas.

layout=grid   -> node.pos = [col,row]; cell sizes come from the nodes; groups = bounding box of members
layout=auto   -> ELK layered (elkjs via node) with orthogonal routing; falls back to a simple layered layout
layout=manual -> node.pos = [x,y] px; groups = bounding box of members (or group.box)
The layout runs once; svg.py and drawio.py replay the recorded elements.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from collections import defaultdict

from . import geom as G
from . import icons as I
from . import paths
from . import theme as T
from .canvas import Canvas, P
from .check import ink_box
from .route import best_route, default_route, trim_icon_ends
from .spec import Diagram
from .text import LINE_FACTOR, Para, measure_paras, text_width, wrap_lines

GROUP_LABEL_H = 34   # title band above the first row of a group
GROUP_PAD = 16
BADGE = 24           # badge icon size at the frame's top-left corner
TITLE_H = 44
DEFAULT_BADGE = {"region": "azure:region-management", "vnet": "azure:virtual-networks", "subnet": "azure:subnet",
                 "onprem": "fluent:building"}
LABEL_WRAP = 150     # edge labels wrap at this width (px)


# ------------------------------------------------------------------ sizes
class M:
    """Font and icon sizes for one scale: text shrinks less than geometry and never below 85 %."""

    def __init__(self, d: Diagram, scale: float):
        self.scale = scale
        f = max(0.85, min(scale, 1.2))
        self.ls = d.label_size * f
        self.sub = max(10.0, self.ls - 1.5)
        self.ept = d.edge_label_size * f
        self.gpt = max(11.0, min(14.0, 13 * f))
        self.isz = d.icon_size * scale


def text_lines(n, m: M, bold_label: bool):
    """Lines of a node's text: (text, px, bold, kind) for label, sub and step number."""
    out = [(n.label or n.id, m.ls, bold_label, "label")]
    if n.sub:
        out.append((n.sub, m.sub, False, "sub"))
    if n.step:
        out.append((str(n.step), m.ls, True, "step"))
    return out


def _paras(lines):
    return [Para(tx, px, bd, 0 if k == "label" else 2) for tx, px, bd, k in lines]


def group_badge(g) -> str | None:
    return g.icon or DEFAULT_BADGE.get(g.style)


def group_title_w(g, gpt) -> float:
    w = text_width(g.label or g.id, gpt, True) * 1.04 + 28
    if group_badge(g):
        w += BADGE + 8
    if g.step:
        w += text_width(str(g.step), gpt, True) + 10
    return w


def node_dims(d, n, m: M):
    style = n.style or d.node_style
    ls, isz, sc = m.ls, m.isz, m.scale
    label = n.label or n.id
    if style == "icon":
        lines = text_lines(n, m, True)
        lw = max(text_width(tx, px, bd) for tx, px, bd, _ in lines)
        w = n.w or max(isz + 24, min(lw + 12, 150 * sc))
        lh, _, _ = measure_paras(_paras(lines), w + 12)
        return float(w), float(n.h or (isz + 6 + lh)), isz / 2
    if style == "step":
        lines = text_lines(n, m, True)
        tw = max(text_width(tx, px, bd) for tx, px, bd, _ in lines)
        w = n.w or max(110 * sc, min(tw + 32, 240 * sc))
        lh, _, _ = measure_paras(_paras(lines), max(20, w - 20))
        h = n.h or max(44 * sc, lh + 18)
        return float(w), float(h), h / 2
    if style in ("box", "pill"):
        w = n.w or (200 * sc if style == "box" else max(110, text_width(label, ls, True) + 36))
        h = n.h or ((60 if n.sub else 50) * sc if style == "box" else 36 * sc)
        if style == "box" and not n.h:
            tw = w - 20 - ((min(28 * sc, h - 14) + 8) if n.icon else 0)
            lh, _, _ = measure_paras(_paras(text_lines(n, m, True)), max(20, tw))
            h = max(h, lh + 16)
        return float(w), float(h), h / 2
    if style == "dot":
        return float(n.w or (text_width(label, ls, True) + 28)), float(n.h or 22), (n.h or 22) / 2
    if style == "decision":
        lw = text_width(label, ls, True)
        w = n.w or max(130 * sc, min(lw * 0.75 + 70, 240))
        h = n.h or max(70 * sc, 64)
        return float(w), float(h), h / 2
    return float(n.w or (text_width(label, ls, True) + 12)), float(n.h or 24), (n.h or 24) / 2


# ------------------------------------------------------------------ ELK
def _node_bin():
    return shutil.which("node") or shutil.which("node.exe")


def _elk(graph: dict):
    nb, nm = _node_bin(), paths.node_modules_dir()
    if not nb or not paths.ELK_JS.exists() or nm is None:
        return None
    env = dict(os.environ)
    env["NODE_PATH"] = str(nm) + os.pathsep + env.get("NODE_PATH", "")
    env["AZURE_ARCH_NODE_MODULES"] = str(nm)
    try:
        r = subprocess.run([nb, str(paths.ELK_JS)], input=json.dumps(graph).encode(), capture_output=True, env=env,
                           timeout=60)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    return json.loads(r.stdout.decode())


DIR = {"LR": ("RIGHT", "WEST", "EAST"), "RL": ("LEFT", "EAST", "WEST"), "TB": ("DOWN", "NORTH", "SOUTH"),
       "BT": ("UP", "SOUTH", "NORTH")}


def _label_wh(text, ept):
    lines = wrap_lines(text, LABEL_WRAP, ept)
    lw = max(text_width(ln, ept) for ln in lines) * 1.04 + 6
    return lw, ept * LINE_FACTOR * len(lines) + 2, lines


def _elk_graph(d, dims, m: M, layer_sp, node_sp):
    elk_dir, in_side, out_side = DIR[d.direction]
    groups = {g.id: g for g in d.groups}
    kids = defaultdict(list)
    for g in d.groups:
        kids[g.parent].append(("g", g.id))
    for n in d.nodes:
        kids[n.group if n.group in groups else None].append(("n", n.id))
    horiz = d.direction in ("LR", "RL")

    def node_json(nid):
        w, h, icy = dims[nid]
        if horiz:
            pin = {"x": 0 if in_side == "WEST" else w, "y": icy}
            pout = {"x": w if out_side == "EAST" else 0, "y": icy}
        else:
            pin = {"x": w / 2, "y": 0 if in_side == "NORTH" else h}
            pout = {"x": w / 2, "y": h if out_side == "SOUTH" else 0}
        return {"id": nid, "width": w, "height": h, "layoutOptions": {"elk.portConstraints": "FIXED_POS"},
                "ports": [{"id": nid + "__in", "width": 0, "height": 0, "x": pin["x"], "y": pin["y"],
                           "layoutOptions": {"elk.port.side": in_side}},
                          {"id": nid + "__out", "width": 0, "height": 0, "x": pout["x"], "y": pout["y"],
                           "layoutOptions": {"elk.port.side": out_side}}]}

    spacing = {"elk.layered.spacing.nodeNodeBetweenLayers": str(layer_sp), "elk.spacing.nodeNode": str(node_sp),
               "elk.spacing.edgeNode": "16", "elk.spacing.edgeEdge": "10",
               "elk.layered.spacing.edgeNodeBetweenLayers": "16", "elk.direction": elk_dir}

    def build(parent):
        out = []
        for kind, i in kids[parent]:
            if kind == "n":
                out.append(node_json(i))
            else:
                g = groups[i]
                opts = {"elk.padding": f"[top={GROUP_LABEL_H + 6},left={GROUP_PAD},bottom={GROUP_PAD},right={GROUP_PAD}]",
                        "elk.nodeSize.constraints": "MINIMUM_SIZE",
                        "elk.nodeSize.minimum": f"({group_title_w(g, m.gpt):.0f}, {GROUP_LABEL_H + 40})"}
                opts.update(spacing)
                out.append({"id": "grp__" + i, "children": build(i), "layoutOptions": opts})
        return out

    edges = []
    for k, e in enumerate(d.edges):
        src = ("grp__" + e.src) if e.src in groups else e.src + "__out"
        dst = ("grp__" + e.dst) if e.dst in groups else e.dst + "__in"
        ed = {"id": f"e{k}", "sources": [src], "targets": [dst]}
        txt = " / ".join(t for t in (e.label, e.back) if t)
        if txt:
            lw, lh, _ = _label_wh(txt, m.ept)
            ed["labels"] = [{"id": f"e{k}_l", "text": txt, "width": lw + 12, "height": lh + 4}]
        edges.append(ed)
    return {"id": "root", "layoutOptions": {
        "elk.algorithm": "layered", "elk.direction": elk_dir, "elk.hierarchyHandling": "INCLUDE_CHILDREN",
        "elk.edgeRouting": "ORTHOGONAL", "elk.layered.spacing.nodeNodeBetweenLayers": str(layer_sp),
        "elk.spacing.nodeNode": str(node_sp), "elk.spacing.edgeNode": "16", "elk.spacing.edgeEdge": "10",
        "elk.spacing.edgeLabel": "4", "elk.edgeLabels.placement": "CENTER",
        "elk.layered.spacing.edgeNodeBetweenLayers": "16", "elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX",
        "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES", "elk.separateConnectedComponents": "false",
        "elk.json.shapeCoords": "ROOT", "elk.json.edgeCoords": "ROOT", "elk.padding": "[top=4,left=4,bottom=4,right=4]"},
        "children": build(None), "edges": edges}


def _collect(res):
    nodes, groups = {}, {}

    def walk(n):
        for c in n.get("children", []):
            box = [c["x"], c["y"], c["width"], c["height"]]
            if c["id"].startswith("grp__"):
                groups[c["id"][5:]] = box
                walk(c)
            else:
                nodes[c["id"]] = box
    walk(res)
    routes = {}
    for e in res.get("edges", []):
        pts = []
        for s in e.get("sections", []):
            pts.append((s["startPoint"]["x"], s["startPoint"]["y"]))
            for bp in s.get("bendPoints", []):
                pts.append((bp["x"], bp["y"]))
            pts.append((s["endPoint"]["x"], s["endPoint"]["y"]))
        routes[e["id"]] = pts
    xs, ys = [0.0], [0.0]
    for bx_ in list(nodes.values()) + list(groups.values()):
        xs.append(bx_[0]); ys.append(bx_[1])
    for pts in routes.values():
        for px_, py_ in pts:
            xs.append(px_); ys.append(py_)
    dx, dy = -min(xs), -min(ys)
    if dx > 0.5 or dy > 0.5:  # ELK may place nested content at negative coordinates
        for dd in (nodes, groups):
            for k in dd:
                dd[k] = [dd[k][0] + dx, dd[k][1] + dy, dd[k][2], dd[k][3]]
        routes = {k: [(px_ + dx, py_ + dy) for px_, py_ in v] for k, v in routes.items()}
    return nodes, groups, routes


def _simple_layers(d, dims, layer_sp, node_sp):
    ids = [n.id for n in d.nodes]
    layer = {i: 0 for i in ids}
    for _ in range(len(ids)):
        changed = False
        for e in d.edges:
            if e.src in layer and e.dst in layer and layer[e.dst] < layer[e.src] + 1 and layer[e.src] + 1 < len(ids):
                layer[e.dst] = layer[e.src] + 1
                changed = True
        if not changed:
            break
    by = defaultdict(list)
    for i in ids:
        by[layer[i]].append(i)
    horiz = d.direction in ("LR", "RL")
    nodes, pos = {}, 0.0
    for L in sorted(by):
        thick = max((dims[i][0] if horiz else dims[i][1]) for i in by[L])
        off = 0.0
        for i in by[L]:
            w, h, _ = dims[i]
            nodes[i] = [pos, off, w, h] if horiz else [off, pos, w, h]
            off += (h if horiz else w) + node_sp
        pos += thick + layer_sp
    return nodes


# ------------------------------------------------------------------ grid
def _interp(centres: dict, v) -> float:
    """Centre of grid cell v; fractional positions (e.g. 1.5) interpolate between neighbouring cells."""
    v = float(v)
    keys = sorted(centres)
    if v <= keys[0]:
        return centres[keys[0]]
    if v >= keys[-1]:
        return centres[keys[-1]]
    lo = int(v)
    return centres[lo] + (v - lo) * (centres[lo + 1] - centres[lo])


def _descendants(d):
    """group id -> ids of all groups below it."""
    kids = defaultdict(list)
    for g in d.groups:
        if g.parent:
            kids[g.parent].append(g.id)
    out = {}

    def rec(gid):
        r = []
        for c in kids[gid]:
            r += [c] + rec(c)
        return r
    for g in d.groups:
        out[g.id] = rec(g.id)
    return out, kids


def _label_need(d, m, pos):
    """Gap each column / row boundary needs so the flow text beside a line fits."""
    need_x: dict[int, float] = {}
    need_y: dict[int, float] = {}
    for e in d.edges:
        if e.src not in pos or e.dst not in pos or not (e.label or e.back):
            continue
        lw = max(_label_wh(t, m.ept)[0] for t in (e.label, e.back) if t)
        lh = max(_label_wh(t, m.ept)[1] for t in (e.label, e.back) if t)
        (c1, r1), (c2, r2) = pos[e.src], pos[e.dst]
        if float(c1).is_integer() and float(c2).is_integer() and float(r1).is_integer() and float(r2).is_integer():
            c1, c2, r1, r2 = int(c1), int(c2), int(r1), int(r2)
            if abs(c1 - c2) == 1:
                k = min(c1, c2)
                need_x[k] = max(need_x.get(k, 0), lw + 28 if r1 == r2 else lw * 0.6 + 24)
            if abs(r1 - r2) == 1:
                k = min(r1, r2)
                need_y[k] = max(need_y.get(k, 0), lh + 28)
    return need_x, need_y


def _grid_layout(d, dims, m: M, extra):
    gm = {g.id: g for g in d.groups}
    n_auto = len(d.nodes)
    placed = [n for n in d.nodes if n.pos]
    cols = d.grid_cols or (max(math.ceil(n.pos[0]) for n in placed) if placed else max(1, math.ceil(math.sqrt(n_auto))))
    pos = {}
    k_auto = 0
    for n in d.nodes:
        if n.pos:
            pos[n.id] = (float(n.pos[0]), float(n.pos[1]))
        else:
            pos[n.id] = (float(k_auto % cols + 1), float(k_auto // cols + 1))
            k_auto += 1
    rows = d.grid_rows or int(max(math.ceil(p[1]) for p in pos.values()))
    cols = max(cols, int(max(math.ceil(p[0]) for p in pos.values())))
    rows = max(rows, int(max(math.ceil(p[1]) for p in pos.values())))
    desc, children = _descendants(d)
    members: dict[str, list] = {g.id: [] for g in d.groups}
    for n in d.nodes:
        g, seen = n.group, 0
        while g and g in gm and seen < 12:
            members[g].append(pos[n.id])
            g, seen = gm[g].parent, seen + 1
    span = {}
    for gid, ps in members.items():
        if ps:
            span[gid] = (int(math.floor(min(p[0] for p in ps))), int(math.ceil(max(p[0] for p in ps))),
                         int(math.floor(min(p[1] for p in ps))), int(math.ceil(max(p[1] for p in ps))))

    def need(gid, edge, base):
        best = 0.0
        for ch in children[gid]:
            if ch in span and span[ch][edge] == span[gid][edge]:
                best = max(best, need(ch, edge, base))
        return base + best
    lft = {c: 0.0 for c in range(1, cols + 1)}
    rgt = dict(lft)
    top = {r: 0.0 for r in range(1, rows + 1)}
    bot = dict(top)
    for gid, (c0, c1, r0, r1) in span.items():
        lft[c0] = max(lft.get(c0, 0), need(gid, 0, GROUP_PAD))
        rgt[c1] = max(rgt.get(c1, 0), need(gid, 1, GROUP_PAD))
        top[r0] = max(top.get(r0, 0), need(gid, 2, GROUP_LABEL_H + 4))
        bot[r1] = max(bot.get(r1, 0), need(gid, 3, GROUP_PAD))
    cw = {c: 20.0 for c in range(1, cols + 1)}
    rh = {r: 20.0 for r in range(1, rows + 1)}
    row_h = {r: 0.0 for r in range(1, rows + 1)}
    for n in d.nodes:
        c, r = pos[n.id]
        w, h, _ = dims[n.id]
        if float(c).is_integer():
            cw[int(c)] = max(cw[int(c)], w)
        if float(r).is_integer():
            rh[int(r)] = max(rh[int(r)], h)
            if (n.style or d.node_style) == "icon":
                row_h[int(r)] = max(row_h[int(r)], h)
    direct = {n.group for n in d.nodes if n.group}
    for gid, (c0, c1, r0, r1) in span.items():
        if c0 == c1:
            cw[c0] = max(cw[c0], group_title_w(gm[gid], m.gpt) - 2 * GROUP_PAD)
            if gid in direct:  # title row ends before the icon centre: lines into the first node miss the title
                cw[c0] = max(cw[c0], 2 * group_title_w(gm[gid], m.gpt) - 2 * GROUP_PAD)
    nx, ny = _label_need(d, m, pos)
    gap_x = max(d.node_spacing * m.scale + 14, 48.0)
    gap_y = max(d.layer_spacing * m.scale * 0.6, 36.0)
    col_c, acc = {}, 0.0
    for c in range(1, cols + 1):
        acc += lft[c]
        col_c[c] = acc + cw[c] / 2
        acc += cw[c] + rgt[c] + max(gap_x, nx.get(c, 0)) + extra[0]
    row_c, row_top, acc = {}, {}, 0.0
    for r in range(1, rows + 1):
        acc += top[r]
        row_c[r], row_top[r] = acc + rh[r] / 2, acc
        acc += rh[r] + bot[r] + max(gap_y, ny.get(r, 0)) + extra[1]
    nodes = {}
    for n in d.nodes:
        c, r = pos[n.id]
        w, h, _ = dims[n.id]
        cx_, cy_ = _interp(col_c, c), _interp(row_c, r)
        if (n.style or d.node_style) == "icon" and row_h.get(int(round(r)), 0) > 0:
            topy = cy_ - rh[min(max(int(round(r)), 1), rows)] / 2 + (rh[min(max(int(round(r)), 1), rows)] - row_h[int(round(r))]) / 2
        else:
            topy = cy_ - h / 2
        nodes[n.id] = [cx_ - w / 2, topy, w, h]
    return nodes, cols, rows


# ------------------------------------------------------------------ groups
def _groups_from_members(d, nodes, m: M):
    gmap = {g.id: g for g in d.groups}
    depth: dict[str, int] = {}

    def dep(gid):
        if gid not in depth:
            p = gmap[gid].parent
            depth[gid] = 0 if not p or p not in gmap else dep(p) + 1
        return depth[gid]
    for g in d.groups:
        dep(g.id)
    groups: dict[str, list] = {}
    for level in sorted({v for v in depth.values()}, reverse=True):
        for g in [g for g in d.groups if depth[g.id] == level]:
            if g.box:
                groups[g.id] = [float(v) for v in g.box]
                continue
            mem = [nodes[n.id] for n in d.nodes if n.group == g.id and n.id in nodes]
            mem += [groups[c.id] for c in d.groups if c.parent == g.id and c.id in groups]
            if not mem:
                continue
            x0, y0, x1, y1 = G.bbox(mem)
            lw = group_title_w(g, m.gpt)
            if any(n.group == g.id for n in d.nodes):  # lines enter a member at the frame centre: keep the title left of it
                lw = max(lw, 2 * lw - 2 * GROUP_PAD)
            if x1 - x0 + 2 * GROUP_PAD < lw:  # wide enough for the title, centred on the members
                ex = (lw - (x1 - x0 + 2 * GROUP_PAD)) / 2
                x0, x1 = x0 - ex, x1 + ex
            groups[g.id] = [x0 - GROUP_PAD, y0 - GROUP_LABEL_H - 4, x1 - x0 + 2 * GROUP_PAD,
                            y1 - y0 + GROUP_LABEL_H + 4 + GROUP_PAD]
        # frames of siblings stacked in the same columns get the same width (AWS look)
        by_parent = defaultdict(list)
        for g in [g for g in d.groups if depth[g.id] == level and g.id in groups and not g.box]:
            by_parent[g.parent].append(g.id)
        for ids in by_parent.values():
            used = set()
            for a in ids:
                if a in used:
                    continue
                cluster = [a]
                grew = True
                while grew:
                    grew = False
                    for b in ids:
                        if b in cluster:
                            continue
                        if any(G.ixy([groups[c][0], 0, groups[c][2], 1], [groups[b][0], 0, groups[b][2], 1])[0] > 4
                               for c in cluster):
                            cluster.append(b)
                            grew = True
                used |= set(cluster)
                if len(cluster) > 1:
                    x0 = min(groups[c][0] for c in cluster)
                    x1 = max(groups[c][0] + groups[c][2] for c in cluster)
                    for c in cluster:
                        groups[c][0], groups[c][2] = x0, x1 - x0
    return groups


# ------------------------------------------------------------------ build
class Layout:
    def __init__(self, d: Diagram, th: T.Theme, scale: float = 1.0, extra=(0.0, 0.0)):
        self.d, self.th, self.scale, self.extra = d, th, scale, extra
        self.m = M(d, scale)
        self.cv = Canvas(th)
        self.nodes: dict[str, list] = {}
        self.groups: dict[str, list] = {}
        self.routes: dict[str, list] = {}
        self.nmap = {n.id: n for n in d.nodes}
        self.gmap = {g.id: g for g in d.groups}
        self.bg = th.bg

    # ---- helpers
    def style(self, n):
        return n.style or self.d.node_style

    def _gfill(self, gid):
        seen = 0
        while gid and gid in self.gmap and seen < 12:
            g = self.gmap[gid]
            f = (None if g.style in () else self.th.group_fill.get(g.style))
            if f:
                return f
            gid, seen = g.parent, seen + 1
        return None

    def _gdepth(self, gid):
        dd = 0
        while self.gmap.get(gid) and self.gmap[gid].parent:
            gid = self.gmap[gid].parent
            dd += 1
        return dd

    def _in_step(self, n):
        gid, seen = n.group, 0
        while gid and gid in self.gmap and seen < 12:
            if self.gmap[gid].style == "step":
                return True
            gid, seen = self.gmap[gid].parent, seen + 1
        return False

    def label_block(self, n, box):
        """Paragraphs and ink box of an icon node's text under the icon."""
        m = self.m
        x, y, w, h = box
        lines = text_lines(n, m, True)
        paras = _paras(lines)
        lh, _, mw = measure_paras(paras, w + 12)
        mw = min(mw, w + 12)
        return lines, [x + (w - mw) / 2, y + m.isz + 6, mw, lh]

    def solids(self, nid):
        """Visible parts of a node: icon + label ink box for icon nodes (their bounding box is mostly empty)."""
        n, v = self.nmap[nid], self.abs_nodes[nid]
        if self.style(n) != "icon":
            return [v]
        x, y, w, h = v
        _, ink = self.label_block(n, v)
        return [[x + (w - self.m.isz) / 2, y, self.m.isz, self.m.isz], ink]

    def vis(self, nid, box):
        if nid not in self.nmap:
            return box
        ps = self.solids(nid)
        x0, y0 = min(p[0] for p in ps), min(p[1] for p in ps)
        return [x0, y0, max(p[0] + p[2] for p in ps) - x0, max(p[1] + p[3] for p in ps) - y0]

    # ---- layout geometry
    def place(self):
        d, m = self.d, self.m
        dims = {n.id: node_dims(d, n, m) for n in d.nodes}
        self.dims = dims
        if d.layout == "auto":
            if self._auto(dims):
                return
            self.nodes = _simple_layers(d, dims, d.layer_spacing * m.scale, d.node_spacing * m.scale)
        elif d.layout == "grid":
            self.nodes, _, _ = _grid_layout(d, dims, m, self.extra)
        else:
            self.nodes = {}
            for n in d.nodes:
                w, h, _ = dims[n.id]
                self.nodes[n.id] = [float(n.pos[0]) * m.scale, float(n.pos[1]) * m.scale, w, h]
        self.groups = _groups_from_members(d, self.nodes, m)

    def _auto(self, dims) -> bool:
        d, m = self.d, self.m
        res = _elk(_elk_graph(d, dims, m, d.layer_spacing * m.scale + self.extra[0], d.node_spacing * m.scale + self.extra[1]))
        if res is None:
            return False
        self.nodes, self.groups, self.routes = _collect(res)
        return True

    # ---- drawing
    def draw(self):
        d, th, m, cv = self.d, self.th, self.m, self.cv
        self.place()
        self.abs_nodes = self.nodes
        self.abs_groups = self.groups
        self._draw_groups()
        self._draw_edges()
        self._draw_nodes()
        return cv

    def _draw_groups(self):
        d, th, m, cv = self.d, self.th, self.m, self.cv
        for gid in sorted(self.groups, key=self._gdepth):
            g = self.gmap[gid]
            x, y, w, h = self.groups[gid]
            lc = T.resolve_color(g.color, th) or th.group_line.get(g.style, th.line)
            fc = th.group_fill.get(g.style)
            noline = g.style in th.group_noline and not g.color
            dashed = g.dashed if g.dashed is not None else g.style in th.group_dash
            el = cv.rect(x, y, w, h, fill=fc, line=None if noline else lc, line_w=1.25, radius=3, kind="round",
                         dash=dashed, role="group")
            el.ref = gid
            gbg = self._gfill(gid) or self.bg
            gcol = lc if T.contrast(lc, gbg) >= 3.0 else (th.accent if T.contrast(th.accent, gbg) >= 4.5 else th.text)
            gpt = m.gpt
            title_w = text_width(g.label or g.id, gpt, True) * 1.04 + 6
            step_w = (text_width(str(g.step), gpt, True) * 1.04 + 6) if g.step else 0.0
            badge = group_badge(g)
            centred = (g.align or ("center" if g.style == "step" else "left")) == "center"
            row_w = ((BADGE + 8) if badge else 0) + title_w + (step_w + 2 if g.step else 0)
            tx = x + max(8.0, (w - row_w) / 2) if centred else x + 8
            if badge:
                b = cv.icon(badge, tx, y + (GROUP_LABEL_H - BADGE) / 2, BADGE, color=lc, role="badge")
                b.ref = "badge-" + gid
                tx += BADGE + 8
            gtw = min(x + w - 8 - tx - (step_w + 2 if g.step else 0), title_w)
            t = cv.text(tx, y + 2, gtw, GROUP_LABEL_H - 4, P(g.label or g.id, gpt, color=gcol, bold=True),
                        valign="middle", role="group-label", bg=gbg)
            t.ref = gid
            if g.step:
                scol = th.accent if T.contrast(th.accent, gbg) >= 4.5 else gcol
                t2 = cv.text(tx + gtw + 2, y + 2, step_w, GROUP_LABEL_H - 4,
                             P(str(g.step), gpt, color=scol, bold=True), valign="middle", role="group-label", bg=gbg)
                t2.ref = gid
            mk = cv.mark("diagram-group", [x, y, w, h], gid, "group")
            mk.text = g.label or gid
            mk.extra.update(fill=fc, line=None if noline else lc, dashed=dashed, badge=badge, title_color=gcol,
                            parent=g.parent, step=g.step)

    def _ebox(self, i):
        return list(self.nodes.get(i) or self.groups.get(i))

    def _draw_edges(self):
        d, th, m, cv = self.d, self.th, self.m, self.cv
        self.drawn: list = []
        self.side_labels: list = []
        pool = [v for v in self.groups.values()] + list(self.nodes.values())
        x0, y0, x1, y1 = G.bbox(pool)
        area = (x0 - 40, y0 - 40, x1 + 40, y1 + 40)
        self.area = area
        for k, e in enumerate(d.edges):
            sn, dn = self.nmap.get(e.src), self.nmap.get(e.dst)
            sbox, dbox = self._ebox(e.src), self._ebox(e.dst)
            s_icon = bool(sn and self.style(sn) == "icon")
            d_icon = bool(dn and self.style(dn) == "icon")
            pts = self.routes.get(f"e{k}")
            if pts and e.route != "straight" and not (e.exit or e.enter):
                pass
            else:
                s_icy = node_dims(d, sn, m)[2] if sn else sbox[3] / 2
                d_icy = node_dims(d, dn, m)[2] if dn else dbox[3] / 2
                if e.route == "straight":
                    p_ = default_route(sbox, dbox, s_icy, d_icy, s_icon, d_icon)
                    pts = [p_[0], p_[-1]]
                else:
                    obst = [s_ for nid in self.nodes if nid not in (e.src, e.dst) for s_ in self.solids(nid)]
                    obst += [list(el.box) for el in cv.elems if el.role == "badge"]
                    frames = [v for gid, v in self.groups.items() if gid not in (e.src, e.dst)]
                    labels = [ink_box(el) for el in cv.elems if el.role in ("group-label", "edge-label")]
                    own = (self.solids(e.src) if e.src in self.nmap else [sbox]) + \
                          (self.solids(e.dst) if e.dst in self.nmap else [dbox])
                    pts = best_route(sbox, dbox, s_icy, d_icy, s_icon, d_icon, obst, frames, self.drawn, area, labels,
                                     (e.src, e.dst), e.exit, e.enter, own,
                                     (self.vis(e.src, sbox), self.vis(e.dst, dbox)))
            pts = trim_icon_ends(pts, sbox, dbox, m.isz, s_icon, d_icon)
            self.drawn.append((pts, e.src, e.dst))
            col = cv.color(e.color) or th.edge
            has_back = bool(e.back)
            el = cv.polyline(pts, color=col, width=1.25, dash=None if e.style == "solid" else e.style,
                             head=has_back, tail=True, role="edge", ref=f"{e.src}>{e.dst}")
            el.extra["edge_index"] = k
            if e.label or e.back:
                self.side_labels.append((k, e, el.pts))
        self._place_labels()

    # ---- side labels
    def _place_labels(self):
        d, th, m, cv = self.d, self.th, self.m, self.cv
        solids_ = [s_ for nid in self.nodes for s_ in self.solids(nid)] + [list(el.box) for el in cv.elems if el.role == "badge"]
        all_segs = [(p[i], p[i + 1]) for p, _, _ in self.drawn for i in range(len(p) - 1)]
        gdepth_ = {gid: self._gdepth(gid) for gid in self.groups}
        ax0, ay0, ax1, ay1 = self.area

        def conf(bx_, taken):
            c_ = 100 * sum(1 for g_ in self.groups.values() for sd in G.sides(g_) if G.seg_hits_box(sd[0], sd[1], G.grow(bx_, 2)))
            c_ += 30 * sum(1 for g_ in self.groups.values() for sd in G.sides(g_) if G.seg_hits_box(sd[0], sd[1], G.grow(bx_, 9)))
            c_ += 300 * sum(1 for s_ in solids_ if G.overlaps(G.grow(bx_, 2), s_, 0))
            c_ += 300 * sum(1 for t_ in taken if G.overlaps(G.grow(bx_, 2), t_, 0))
            c_ += 150 * sum(1 for a_, c2 in all_segs if G.seg_hits_box(a_, c2, G.grow(bx_, 1)))
            if bx_[0] < ax0 or bx_[1] < ay0 or bx_[0] + bx_[2] > ax1 or bx_[1] + bx_[3] > ay1:
                c_ += 400
            return c_

        for k, e, pts in self.side_labels:
            pts_t = [tuple(p) for p in pts]
            segs = G.segs(pts_t)
            lens = [G.length(a, c) for a, c in segs]
            total = sum(lens) or 1.0
            longest = max(lens)
            others = [(p[i], p[i + 1]) for p, _, _ in self.drawn if p is not pts_t and p != pts_t for i in range(len(p) - 1)]

            def shared(a_, c_):
                for o1, o2 in others:
                    if abs(a_[1] - c_[1]) < 1 and abs(o1[1] - o2[1]) < 1 and abs(a_[1] - o1[1]) < 1:
                        lo, hi = max(min(a_[0], c_[0]), min(o1[0], o2[0])), min(max(a_[0], c_[0]), max(o1[0], o2[0]))
                    elif abs(a_[0] - c_[0]) < 1 and abs(o1[0] - o2[0]) < 1 and abs(a_[0] - o1[0]) < 1:
                        lo, hi = max(min(a_[1], c_[1]), min(o1[1], o2[1])), min(max(a_[1], c_[1]), max(o1[1], o2[1]))
                    else:
                        continue
                    if hi - lo > 4:
                        return True
                return False
            shared_ = [8.0 if shared(a, c) else 0.0 for a, c in segs]

            def candidates(lw, lh, only_seg=None, only_side=None):
                gap = 4.0
                acc = 0.0
                for si, (a, c) in enumerate(segs):
                    L = lens[si]
                    start = acc
                    acc += L
                    if L < 1 or (only_seg is not None and si != only_seg):
                        continue
                    horiz = abs(a[1] - c[1]) < 1
                    need = (lw if horiz else lh) + 10
                    n_ = max(2, min(60, int(L / 4)))
                    for q in range(n_ + 1):
                        f = q / n_
                        px_, py_ = a[0] + (c[0] - a[0]) * f, a[1] + (c[1] - a[1]) * f
                        over = max(0.0, need / 2 - min(L * f, L - L * f))
                        if horiz:
                            opts = [(0, "center", [px_ - lw / 2, py_ - gap - lh, lw, lh], 0.0),
                                    (1, "center", [px_ - lw / 2, py_ + gap, lw, lh], 3.0)]
                        else:
                            opts = [(0, "left", [px_ + gap + 2, py_ - lh / 2, lw, lh], 0.0),
                                    (1, "right", [px_ - gap - 2 - lw, py_ - lh / 2, lw, lh], 2.0)]
                        for side, al, bx_, pref in opts:
                            if only_side is not None and side != only_side:
                                continue
                            base = pref + shared_[si] + (longest - L) / 40 + abs(f - 0.5) * 4 + over * 0.6
                            yield dict(seg=si, f=f, side=side, align=al, box=bx_, base=base, t=(start + L * f) / total)

            def draw_label(text, which, c):
                lw_, lh_, lines = _label_wh(text, m.ept)
                cx_, cy_ = c["box"][0] + c["box"][2] / 2, c["box"][1] + c["box"][3] / 2
                inside = [gid for gid, gv in self.groups.items() if gv[0] <= cx_ <= gv[0] + gv[2] and gv[1] <= cy_ <= gv[1] + gv[3]]
                lbg = (self._gfill(max(inside, key=lambda g_: gdepth_[g_])) if inside else None) or self.bg
                lcol = th.muted if T.contrast(th.muted, lbg) >= 4.5 else th.text
                paras = [P(ln, m.ept, color=lcol, align=c["align"]) for ln in lines]
                el = cv.text(c["box"][0], c["box"][1], c["box"][2], c["box"][3], paras, valign="middle",
                             role="edge-label", bg=lbg)
                el.ref = f"{e.src}>{e.dst}"
                el.extra.update(which=which, edge_index=k, seg=c["seg"], side=c["side"], f=c["f"])
                return el

            def best(lw, lh, **kw):
                taken = [ink_box(el) for el in cv.elems if el.role in ("edge-label", "group-label")]
                bestc, bs = None, None
                for c in candidates(lw, lh, **kw):
                    sc = c["base"] + conf(c["box"], taken)
                    if bs is None or sc < bs:
                        bestc, bs = c, sc
                return bestc, bs

            placed = None
            if e.label:
                lw, lh, _ = _label_wh(e.label, m.ept)
                taken = [ink_box(el) for el in cv.elems if el.role in ("edge-label", "group-label")]
                bestc, bs = None, None
                for c in candidates(lw, lh):
                    sc = c["base"] + conf(c["box"], taken) + 5 * (c["t"] - 0.3) ** 2
                    if bs is None or sc < bs:
                        bestc, bs = c, sc
                if bestc is None:
                    cv.warnings.append(f"no room for the label of {e.src}->{e.dst} (line too short); move the nodes "
                                       f"apart (pos) or drop the label")
                else:
                    placed = bestc
                    draw_label(e.label, "label", bestc)
            if e.back:
                lw, lh, _ = _label_wh(e.back, m.ept)
                bestc = None
                if placed is not None:
                    taken = [ink_box(el) for el in cv.elems if el.role in ("edge-label", "group-label")]
                    bs = None
                    for c in candidates(lw, lh, only_seg=placed["seg"], only_side=1 - placed["side"]):
                        sc = c["base"] + conf(c["box"], taken) + 6 * abs(c["f"] - placed["f"])
                        if bs is None or sc < bs:
                            bestc, bs = c, sc
                    if bestc is not None and bs >= 300:
                        bestc = None
                if bestc is None:
                    bestc, _ = best(lw, lh)
                if bestc is None:
                    cv.warnings.append(f"no room for the return label of {e.src}->{e.dst}")
                else:
                    draw_label(e.back, "back", bestc)

    # ---- nodes
    def _draw_nodes(self):
        d, th, m, cv = self.d, self.th, self.m, self.cv
        from .icons import label_names_service, service_name
        for n in d.nodes:
            x, y, w, h = self.nodes[n.id]
            style = self.style(n)
            acc = cv.color(n.color) or th.accent
            label = n.label or n.id
            nbg = (self._gfill(n.group) if n.group else None) or self.bg
            core = None
            if style == "icon":
                isz = m.isz
                ix = x + (w - isz) / 2
                if n.icon:
                    ic = cv.icon(n.icon, ix, y, isz, color=acc)
                    ic.ref = n.id
                else:
                    cv.rect(ix, y, isz, isz, fill=th.card, line=acc, radius=8, kind="round", role="node-ph")
                lines, _ = self.label_block(n, [x, y, w, h])
                ps = []
                for tx_, px_, bd_, kind_ in lines:
                    col_ = {"label": th.text, "sub": th.muted, "step": th.accent}[kind_]
                    ps.append(P(tx_, px_, color=col_, bold=bd_, align="center", space_before=0 if kind_ == "label" else 2))
                cv.text(x - 6, y + isz + 6, w + 12, h - isz - 4, ps, role="node-label", bg=nbg)
                core = [round(ix, 1), round(y, 1), round(isz, 1), round(isz, 1)]
            elif style == "step":
                sline = th.group_line.get("step", th.muted)
                cv.rect(x, y, w, h, fill=None, line=acc if n.color else sline, line_w=1.25, radius=8, kind="round",
                        dash=True, role="node")
                ps = [P(tx_, px_, color={"label": th.text, "sub": th.muted, "step": th.accent}[k_], bold=bd_,
                        align="center", space_before=0 if k_ == "label" else 2) for tx_, px_, bd_, k_ in text_lines(n, m, True)]
                cv.text(x + 8, y + 2, w - 16, h - 4, ps, valign="middle", role="node-label", bg=nbg)
            elif style in ("box", "pill"):
                cv.rect(x, y, w, h, fill=th.card, line=acc if n.color else th.border, line_w=1.25 if n.color else 1,
                        radius=h / 2 if style == "pill" else 8, kind="round", role="node")
                tx = x + 12
                if n.icon:
                    s = min(28 * m.scale, h - 14)
                    ic = cv.icon(n.icon, x + 10, y + (h - s) / 2, s, color=acc)
                    ic.ref = n.id
                    tx += s + 8
                ps = [P(label, m.ls, color=th.text, bold=True, align="center" if style == "pill" and not n.icon else "left")]
                if n.sub and style == "box":
                    ps.append(P(n.sub, m.sub, color=th.muted, space_before=2))
                if n.step and style == "box":
                    ps.append(P(str(n.step), m.ls, color=th.accent, bold=True, space_before=2))
                cv.text(tx, y + 2, x + w - 8 - tx, h - 4, ps, valign="middle", role="node-label", bg=th.card)
            elif style == "dot":
                cv.rect(x, y + h / 2 - 6, 12, 12, fill=acc, kind="ellipse", role="node-dot")
                cv.text(x + 18, y, w - 18, h, P(label, m.ls, color=th.text, bold=True), valign="middle",
                        role="node-label", bg=nbg)
            elif style == "decision":
                cv.rect(x, y, w, h, fill=th.card, line=acc, line_w=1.25, kind="diamond", role="node-decision")
                cv.text(x + w * 0.19, y + h * 0.2, w * 0.62, h * 0.6,
                        P(label, m.ls, color=th.text, bold=True, align="center"), valign="middle",
                        role="node-label", bg=th.card)
            else:
                cv.text(x, y, w, h, P(label, m.ls, color=th.text, bold=True, align="center"), valign="middle",
                        role="node-label", bg=nbg)
            cv.elems[-1].ref = n.id
            mk = cv.mark("diagram-node", [x, y, w, h], n.id, style)
            mk.text = label
            mk.icon = n.icon
            mk.extra.update(sub=n.sub, step=n.step)
            ic_ = str(n.icon or "").lower()
            if style == "icon" and ic_.startswith("azure:") and not self._in_step(n) and not label_names_service(label, n.icon):
                mk.extra["naming"] = service_name(n.icon)
            if core:
                mk.core = core


# ------------------------------------------------------------------ entry
def _finish(d: Diagram, th: T.Theme, lay: Layout):
    """Shift the layout into the canvas (padding, title band) and set the canvas size."""
    cv = lay.cv
    pad = float(d.padding)
    x0, y0, x1, y1 = cv.content_bbox()
    gw, gh = x1 - x0, y1 - y0
    title_h, title_w = 0.0, 0.0
    if d.title:
        title_h = TITLE_H
        title_w = text_width(d.title, 20, True) * 1.04
    if d.size:
        W, H = float(d.size[0]), float(d.size[1])
        offx = (W - gw) / 2 - x0
        offy = pad + title_h + max(0.0, (H - 2 * pad - title_h - gh) / 2) - y0
        title_x = pad
    else:
        inner_w = max(gw, title_w)
        W, H = inner_w + 2 * pad, gh + 2 * pad + title_h
        offx = pad + (inner_w - gw) / 2 - x0
        offy = pad + title_h - y0
        title_x = pad
    cv.shift(offx, offy)
    cv.width, cv.height = float(math.ceil(W)), float(math.ceil(H))  # whole px: PNG size = canvas x scale exactly
    if d.title:
        t = cv.text(title_x, pad, max(title_w + 8, 40), 30, P(d.title, 20, color=th.text, bold=True), valign="middle",
                    role="title", bg=th.bg)
        t.ref = "__title"
    return cv


def build(d: Diagram) -> Canvas:
    """Lay the diagram out once and return the recording canvas (all elements in final canvas coordinates)."""
    th = T.theme(d.theme)
    d = d.model_copy(deep=True)
    for n in d.nodes:  # an icon node without a label shows its service name
        if not n.label and n.icon and str(n.icon).lower().startswith("azure:"):
            n.label = I.service_name(n.icon) or None
    pad = float(d.padding)
    avail = None
    if d.size:
        avail = (float(d.size[0]) - 2 * pad, float(d.size[1]) - 2 * pad - (TITLE_H if d.title else 0))
    scale, extra = 1.0, (0.0, 0.0)
    lay = Layout(d, th, scale, extra)
    lay.draw()
    if avail:
        for _ in range(5):
            x0, y0, x1, y1 = lay.cv.content_bbox()
            w, h = x1 - x0, y1 - y0
            if w <= avail[0] + 1 and h <= avail[1] + 1:
                break
            scale = max(0.55, scale * min(avail[0] / w, avail[1] / h) * 0.97)
            lay = Layout(d, th, scale, extra)
            lay.draw()
        x0, y0, x1, y1 = lay.cv.content_bbox()
        w, h = x1 - x0, y1 - y0
        gaps_x = max(1, len({round(v[0]) for v in lay.nodes.values()}) - 1)
        gaps_y = max(1, len({round(v[1]) for v in lay.nodes.values()}) - 1)
        ex = min(120.0, max(0.0, (avail[0] - w) / gaps_x))
        ey = min(120.0, max(0.0, (avail[1] - h) / gaps_y))
        if (ex > 8 or ey > 8) and d.layout != "manual":
            tried = Layout(d, th, scale, (ex, ey))
            tried.draw()
            tx0, ty0, tx1, ty1 = tried.cv.content_bbox()
            if tx1 - tx0 <= avail[0] + 1 and ty1 - ty0 <= avail[1] + 1:
                lay = tried
    cv = _finish(d, th, lay)
    cv.meta["layout"] = lay
    cv.meta["diagram"] = d
    return cv
