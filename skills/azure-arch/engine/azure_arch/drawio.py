"""Replay the recorded canvas elements as an uncompressed draw.io (mxfile) document, so the diagram can be edited.

Ids are the YAML ids (nodes, groups) and `<from>-><to>` (edges; a repeated pair gets `#2`, `#3`...). Icon nodes are one
image vertex whose label sits under it, groups are containers that own their members (coordinates relative to the
group), edges are connected to their source and target and carry their flow text as child label cells.
"""
from __future__ import annotations

import base64
import html
import math
from xml.sax.saxutils import quoteattr

from . import geom as G
from .canvas import Canvas, Elem
from .check import ink_box
from .text import font_families, wrap_lines

FONT = "Segoe UI"


def _hex(c):
    return "none" if not c else "#" + c.lstrip("#")


def _f(v) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v - round(v)) > 1e-6 else str(int(round(v)))


def _esc(t: str) -> str:
    return html.escape(t, quote=False)


def _style(**kv) -> str:
    return "".join(f"{k}={v};" if v is not None else f"{k};" for k, v in kv.items())


def _image(raw_svg: str) -> str:
    raw = raw_svg.lstrip("﻿").strip()
    return "data:image/svg+xml," + base64.b64encode(raw.encode("utf-8")).decode("ascii")


class _Doc:
    def __init__(self):
        self.cells: list[str] = []

    def vertex(self, id_, value, style, box, parent="1"):
        x, y, w, h = box
        self.cells.append(
            f'<mxCell id={quoteattr(id_)} value={quoteattr(value)} style={quoteattr(style)} vertex="1" '
            f'parent={quoteattr(parent)}><mxGeometry x="{_f(x)}" y="{_f(y)}" width="{_f(w)}" height="{_f(h)}" '
            f'as="geometry"/></mxCell>')

    def edge(self, id_, style, source, target, points, parent="1"):
        pts = "".join(f'<mxPoint x="{_f(p[0])}" y="{_f(p[1])}"/>' for p in points)
        arr = f'<Array as="points">{pts}</Array>' if pts else ""
        self.cells.append(
            f'<mxCell id={quoteattr(id_)} value="" style={quoteattr(style)} edge="1" parent={quoteattr(parent)} '
            f'source={quoteattr(source)} target={quoteattr(target)}><mxGeometry relative="1" as="geometry">{arr}'
            f'</mxGeometry></mxCell>')

    def edge_label(self, id_, value, style, edge_id, t, offset):
        self.cells.append(
            f'<mxCell id={quoteattr(id_)} value={quoteattr(value)} style={quoteattr(style)} vertex="1" '
            f'connectable="0" parent={quoteattr(edge_id)}><mxGeometry x="{t:.4f}" relative="1" as="geometry">'
            f'<mxPoint x="{_f(offset[0])}" y="{_f(offset[1])}" as="offset"/></mxGeometry></mxCell>')


def _text_value(paras, inner_w, with_color=True) -> str:
    """HTML label: one block per paragraph, lines wrapped exactly like the picture."""
    rows = []
    for k, p in enumerate(paras):
        lines = wrap_lines(p["text"], inner_w, p["px"], p["bold"])
        body = "<br>".join(_esc(ln) for ln in lines)
        css = f"font-size:{_f(p['px'])}px;" + (f"color:{_hex(p['color'])};" if with_color else "")
        body = f'<span style="{css}">{body}</span>'
        if p["bold"]:
            body = f"<b>{body}</b>"
        rows.append(body)
    return "<br>".join(rows)


def _attach(pt, box):
    """draw.io port for a route end: fraction of the box clamped to its edge, plus the px offset past the edge
    (an icon vertex is the icon only; the engine starts lines below its label)."""
    x, y, w, h = box
    rx = min(1.0, max(0.0, (pt[0] - x) / w)) if w else 0.5
    ry = min(1.0, max(0.0, (pt[1] - y) / h)) if h else 0.5
    return rx, ry, pt[0] - (x + rx * w), pt[1] - (y + ry * h)


def _path_point(pts, t):
    """Point at fraction t (0..1) of the polyline length."""
    segs = G.segs(pts)
    lens = [G.length(a, b) for a, b in segs]
    total = sum(lens) or 1.0
    target, acc = t * total, 0.0
    for (a, b), L in zip(segs, lens):
        if acc + L >= target or (a, b) == segs[-1]:
            f = (target - acc) / L if L else 0.0
            return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        acc += L
    return pts[-1]


def _nearest_t(pts, c):
    """Fraction along the polyline whose point is nearest to c."""
    segs = G.segs(pts)
    lens = [G.length(a, b) for a, b in segs]
    total = sum(lens) or 1.0
    best, bt, acc = 1e18, 0.0, 0.0
    for (a, b), L in zip(segs, lens):
        dx, dy = b[0] - a[0], b[1] - a[1]
        f = 0.0 if L < 1e-9 else max(0.0, min(1.0, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (L * L)))
        d = math.hypot(c[0] - (a[0] + dx * f), c[1] - (a[1] + dy * f))
        if d < best:
            best, bt = d, (acc + L * f) / total
        acc += L
    return bt


def to_drawio(cv: Canvas) -> str:
    d = cv.meta["diagram"]
    th = cv.th
    elems = cv.elems
    marks = {e.ref: e for e in elems if e.role == "diagram-node"}
    gmarks = {e.ref: e for e in elems if e.role == "diagram-group"}
    labels = {e.ref: e for e in elems if e.role == "node-label" and e.ref}
    icons = {e.ref: e for e in elems if e.kind == "icon" and e.role == "icon" and e.ref}
    badges = {e.ref[len("badge-"):]: e for e in elems if e.role == "badge" and e.ref}
    glabels = {}
    for e in elems:
        if e.role == "group-label" and e.ref:
            glabels.setdefault(e.ref, []).append(e)
    gm = {g.id: g for g in d.groups}
    nm = {n.id: n for n in d.nodes}
    doc = _Doc()
    abs_box: dict[str, list] = {}

    def origin(parent_id):
        return (0.0, 0.0) if parent_id in (None, "1") else abs_box[parent_id][:2]

    def depth(gid):
        n = 0
        while gm[gid].parent:
            gid, n = gm[gid].parent, n + 1
        return n

    font = f"fontFamily={FONT};"
    # title
    for e in elems:
        if e.role == "title":
            doc.vertex("__title", _text_value(e.paras, e.box[2] + 20),
                       "text;html=1;whiteSpace=nowrap;align=left;verticalAlign=middle;strokeColor=none;fillColor=none;" + font,
                       e.box)
    # groups (parents first)
    for gid in sorted(gm, key=depth):
        mk = gmarks.get(gid)
        if mk is None:
            continue
        g = gm[gid]
        box = mk.box
        abs_box[gid] = box
        parent = g.parent if g.parent in gmarks else "1"
        ox, oy = origin(parent)
        x = mk.extra
        lab = glabels.get(gid, [])
        title = next((t for t in lab), None)
        value = _esc(g.label or g.id)
        if g.step:
            value += f' <span style="color:{_hex(th.accent)};">{_esc(str(g.step))}</span>'
        gpt = title.paras[0]["px"] if title else 13
        centred = (g.align or ("center" if g.style == "step" else "left")) == "center"
        left = (title.box[0] - box[0]) if title else 8.0
        style = _style(**{
            "rounded": "1", "arcSize": "2", "whiteSpace": "wrap", "html": "1", "container": "1", "collapsible": "0",
            "recursiveResize": "0", "fillColor": _hex(x["fill"]), "strokeColor": _hex(x["line"]),
            "strokeWidth": "1.25", "dashed": "1" if x["dashed"] else "0", "dashPattern": "6 4",
            "verticalAlign": "top", "align": "center" if centred else "left",
            "spacingLeft": "0" if centred else _f(left), "spacingTop": _f(max(0.0, (34 - gpt * 1.25) / 2 - 2)),
            "fontStyle": "1", "fontSize": _f(gpt), "fontColor": _hex(x["title_color"]), "fontFamily": FONT,
            "pointerEvents": "0"})
        doc.vertex(gid, value, style, [box[0] - ox, box[1] - oy, box[2], box[3]], parent)
        b = badges.get(gid)
        if b is not None and "raw" in b.extra:
            bst = _style(shape="image", verticalLabelPosition="bottom", verticalAlign="top", imageAspect="0",
                         image=_image(b.extra["raw"]), html="1")
            doc.vertex(gid + ":badge", "", bst, [b.box[0] - box[0], b.box[1] - box[1], b.box[2], b.box[3]], gid)
    # nodes
    for n in d.nodes:
        mk = marks[n.id]
        style_n = mk.geom
        ic = icons.get(n.id)
        lab = labels.get(n.id)
        parent = n.group if n.group in gmarks else "1"
        ox, oy = origin(parent)
        acc = th.accent
        if style_n == "icon" and ic is not None:
            box = ic.box
            value = _text_value(lab.paras, max(lab.box[2], 40)) if lab else _esc(n.label or n.id)
            st = _style(shape="image", image=_image(ic.extra["raw"]), verticalLabelPosition="bottom",
                        verticalAlign="top", labelPosition="center", align="center", html="1", whiteSpace="nowrap",
                        spacingTop="2", fontColor=_hex(th.text), fontFamily=FONT)
            abs_box[n.id] = box
            doc.vertex(n.id, value, st, [box[0] - ox, box[1] - oy, box[2], box[3]], parent)
            continue
        box = mk.box
        abs_box[n.id] = box
        rel = [box[0] - ox, box[1] - oy, box[2], box[3]]
        value = _text_value(lab.paras, max(lab.box[2], 40)) if lab else _esc(n.label or n.id)
        base = dict(html="1", whiteSpace="wrap", fontColor=_hex(th.text), fontFamily=FONT)
        if style_n == "icon":  # placeholder for an icon node without an icon
            st = _style(rounded="1", fillColor=_hex(th.card), strokeColor=_hex(acc), verticalLabelPosition="bottom",
                        verticalAlign="top", **base)
            rel = [rel[0] + (box[2] - 48) / 2, rel[1], 48, 48]
        elif style_n == "step":
            st = _style(rounded="1", arcSize="10", dashed="1", fillColor="none", strokeColor=_hex(th.group_line["step"]),
                        **base)
        elif style_n == "pill":
            st = _style(rounded="1", arcSize="50", fillColor=_hex(th.card), strokeColor=_hex(th.border), **base)
        elif style_n == "dot":
            dot = [rel[0], rel[1] + rel[3] / 2 - 6, 12, 12]
            st = _style(shape="ellipse", fillColor=_hex(acc), strokeColor="none", labelPosition="right",
                        verticalLabelPosition="middle", align="left", verticalAlign="middle", spacingLeft="4", **base)
            rel = dot
        elif style_n == "decision":
            st = _style(shape="rhombus", fillColor=_hex(th.card), strokeColor=_hex(acc), **base)
        elif style_n == "text":
            st = _style(text="", strokeColor="none", fillColor="none", align="center", verticalAlign="middle", **base)
        else:
            st = _style(rounded="1", arcSize="12", fillColor=_hex(th.card), strokeColor=_hex(th.border),
                        align="left" if n.icon else "center", verticalAlign="middle",
                        spacingLeft="44" if n.icon else "0", **base)
        doc.vertex(n.id, value, st, rel, parent)
        if style_n in ("box", "pill") and ic is not None:
            ist = _style(shape="image", image=_image(ic.extra["raw"]), html="1")
            doc.vertex(n.id + ":icon", "", ist, [ic.box[0] - box[0], ic.box[1] - box[1], ic.box[2], ic.box[3]], n.id)
    # edges
    seen: dict[str, int] = {}
    edge_lines = {e.extra["edge_index"]: e for e in elems if e.kind == "line" and "edge_index" in e.extra}
    edge_labels: dict[int, dict[str, Elem]] = {}
    for e in elems:
        if e.role == "edge-label":
            edge_labels.setdefault(e.extra["edge_index"], {})[e.extra["which"]] = e
    for k, ed in enumerate(d.edges):
        ln = edge_lines[k]
        base_id = f"{ed.src}->{ed.dst}"
        seen[base_id] = seen.get(base_id, 0) + 1
        eid = base_id if seen[base_id] == 1 else f"{base_id}#{seen[base_id]}"
        pts = [tuple(p) for p in ln.pts]
        sbox, dbox = abs_box.get(ed.src), abs_box.get(ed.dst)
        kv = {"edgeStyle": "orthogonalEdgeStyle", "rounded": "0", "orthogonalLoop": "1", "jettySize": "auto", "html": "1",
              "endArrow": "block", "endFill": "1", "endSize": "5", "strokeColor": _hex(ln.line), "strokeWidth": "1.25"}
        if ed.back:
            kv.update(startArrow="block", startFill="1", startSize="5")
        if ed.style != "solid":
            kv.update(dashed="1", dashPattern="1 3" if ed.style == "dotted" else "6 4")
        if sbox:
            ex, ey, edx, edy = _attach(pts[0], sbox)
            kv.update(exitX=f"{ex:.3f}", exitY=f"{ey:.3f}", exitDx=_f(edx), exitDy=_f(edy))
        if dbox:
            nx, ny, ndx, ndy = _attach(pts[-1], dbox)
            kv.update(entryX=f"{nx:.3f}", entryY=f"{ny:.3f}", entryDx=_f(ndx), entryDy=_f(ndy))
        doc.edge(eid, _style(**kv), ed.src, ed.dst, pts[1:-1])
        for which in ("label", "back"):
            le = edge_labels.get(k, {}).get(which)
            if le is None:
                continue
            ib = ink_box(le)
            c = (ib[0] + ib[2] / 2, ib[1] + ib[3] / 2)
            t = _nearest_t(pts, c)
            p = _path_point(pts, t)
            value = _text_value(le.paras, le.box[2] + 20)
            lst = _style(edgeLabel="", html="1", whiteSpace="nowrap", align="center", verticalAlign="middle",
                         resizable="0", points="[]", connectable="0", labelBackgroundColor="none", fontSize=_f(le.paras[0]["px"]),
                         fontColor=_hex(le.paras[0]["color"]), fontFamily=FONT)
            doc.edge_label(f"{eid}:{which}", value, lst, eid, 2 * t - 1, (c[0] - p[0], c[1] - p[1]))
    W, H = cv.width, cv.height
    return (f'<mxfile host="azure-arch" version="1" type="device"><diagram id="page-1" name="{html.escape(d.title or "Architecture", quote=True)}">'
            f'<mxGraphModel dx="{int(W)}" dy="{int(H)}" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
            f'fold="1" page="1" pageScale="1" pageWidth="{int(W)}" pageHeight="{int(H)}" math="0" shadow="0" '
            f'background="{_hex(th.bg)}"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            + "".join(doc.cells) + "</root></mxGraphModel></diagram></mxfile>")
