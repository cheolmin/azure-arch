"""Replay the recorded canvas elements as an SVG document (text measured with the same fonts the SVG names)."""
from __future__ import annotations

import math
from xml.sax.saxutils import escape, quoteattr

from . import theme as T
from .canvas import Canvas, Elem
from .text import LINE_FACTOR, char_width, cjk_family_css, font_family_css, metrics, script_runs, wrap_lines

ARROW_L, ARROW_W = 8.0, 3.6


def _c(h):
    return "none" if not h else "#" + h.lstrip("#")


def _f(v) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _dash(style, width) -> str:
    if style == "dotted":
        return f' stroke-dasharray="{_f(width * 1.2)} {_f(width * 2.4)}" stroke-linecap="round"'
    if style:
        return f' stroke-dasharray="{_f(width * 5)} {_f(width * 3)}"'
    return ""


def _arrow(tip, frm, color) -> str:
    dx, dy = tip[0] - frm[0], tip[1] - frm[1]
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    bx, by = tip[0] - ux * ARROW_L, tip[1] - uy * ARROW_L
    p1 = (bx - uy * ARROW_W, by + ux * ARROW_W)
    p2 = (bx + uy * ARROW_W, by - ux * ARROW_W)
    return (f'<polygon class="arrowhead" points="{_f(tip[0])},{_f(tip[1])} {_f(p1[0])},{_f(p1[1])} '
            f'{_f(p2[0])},{_f(p2[1])}" fill="{_c(color)}"/>')


def _shape(e: Elem) -> str:
    x, y, w, h = e.box
    dash = f' stroke-dasharray="{_f(e.line_w * 5)} {_f(e.line_w * 3)}"' if e.dash else ""
    stroke = f' stroke="{_c(e.line)}" stroke-width="{_f(e.line_w)}"' if e.line else ""
    fill = _c(e.fill)
    if e.shape == "ellipse":
        return f'<ellipse cx="{_f(x + w / 2)}" cy="{_f(y + h / 2)}" rx="{_f(w / 2)}" ry="{_f(h / 2)}" fill="{fill}"{stroke}{dash}/>'
    if e.shape == "diamond":
        pts = f"{_f(x + w / 2)},{_f(y)} {_f(x + w)},{_f(y + h / 2)} {_f(x + w / 2)},{_f(y + h)} {_f(x)},{_f(y + h / 2)}"
        return f'<polygon points="{pts}" fill="{fill}"{stroke}{dash}/>'
    r = f' rx="{_f(e.radius)}" ry="{_f(e.radius)}"' if e.radius else ""
    return f'<rect x="{_f(x)}" y="{_f(y)}" width="{_f(w)}" height="{_f(h)}"{r} fill="{fill}"{stroke}{dash}/>'


def text_lines(e: Elem) -> list[tuple[str, float, bool, str, str, float]]:
    """Wrapped lines of a text element: (text, px, bold, colour, align, top_y); top_y is the line's top edge."""
    x, y, w, h = e.box
    ins = e.inset or 0
    inner_w = w - 2 * ins
    rows = []
    for k, p in enumerate(e.paras):
        lines = wrap_lines(p["text"], inner_w, p["px"], p["bold"])
        for j, ln in enumerate(lines):
            gap = p["space_before"] if (k and j == 0) else 0
            rows.append([ln, p["px"], p["bold"], p["color"], p["align"], gap])
    total = sum(r[1] * LINE_FACTOR + r[5] for r in rows)
    va = e.valign or "top"
    top = y + ins + {"top": 0, "middle": (h - 2 * ins - total) / 2, "bottom": h - 2 * ins - total}[va]
    out, cur = [], top
    for ln, px, bd, col, al, gap in rows:
        cur += gap
        out.append((ln, px, bd, col, al, cur))
        cur += px * LINE_FACTOR
    return out


def _text(e: Elem) -> str:
    x, y, w, h = e.box
    ins = e.inset or 0
    parts = []
    for ln, px, bd, col, al, top in text_lines(e):
        if not ln:
            continue
        asc, desc = metrics(px, bd)
        base = top + (px * LINE_FACTOR - (asc + desc)) / 2 + asc
        line_w = char_width(ln, px, bd)
        if al == "center":
            cx = x + (w - line_w) / 2
        elif al == "right":
            cx = x + w - ins - line_w
        else:
            cx = x + ins
        wt = ' font-weight="700"' if bd else ""
        # one <text> per script run, placed by the measured widths: in a single <text>, resvg drops the bold
        # weight of every run once one run falls back to another font family
        for run, cjk in script_runs(ln):
            fam = f' font-family="{cjk_family_css()}"' if cjk else ""
            parts.append(f'<text x="{_f(cx)}" y="{_f(base)}" font-size="{_f(px)}"{wt}{fam} fill="{_c(col)}" '
                         f'xml:space="preserve">{escape(run)}</text>')
            cx += char_width(run, px, bd)
    if not parts:
        return ""
    ref = f' data-ref={quoteattr(e.ref)}' if e.ref else ""
    return f'<g class="{e.role}"{ref}>' + "".join(parts) + "</g>"


def _icon(e: Elem) -> str:
    x, y, w, h = e.box
    vb = e.extra["viewbox"]
    ref = f' data-ref={quoteattr(e.ref)}' if e.ref else ""
    return (f'<svg class="{e.role}"{ref} x="{_f(x)}" y="{_f(y)}" width="{_f(w)}" height="{_f(h)}" '
            f'viewBox="{_f(vb[0])} {_f(vb[1])} {_f(vb[2])} {_f(vb[3])}">{e.extra["inner"]}</svg>')


def _line(e: Elem) -> str:
    pts = [tuple(p) for p in e.pts]
    ds = _dash(e.extra.get("dash_style"), e.line_w)
    poly = " ".join(f"{_f(p[0])},{_f(p[1])}" for p in pts)
    body = (f'<polyline points="{poly}" fill="none" stroke="{_c(e.line)}" stroke-width="{_f(e.line_w)}" '
            f'stroke-linejoin="round"{ds}/>')
    if e.arrow:
        body += _arrow(pts[-1], pts[-2], e.line)
    if e.head:
        body += _arrow(pts[0], pts[1], e.line)
    return f'<g class="edge" data-ref={quoteattr(e.ref or "")}>{body}</g>'


def to_svg(cv: Canvas, content: str | None = None) -> str:
    th = cv.th
    W, H = cv.width, cv.height
    attr = f' content={quoteattr(content)}' if content else ""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" '
           f'width="{_f(W)}" height="{_f(H)}" viewBox="0 0 {_f(W)} {_f(H)}"{attr} '
           f"font-family=\"{font_family_css()}\">",
           f'<rect class="canvas-bg" x="0" y="0" width="{_f(W)}" height="{_f(H)}" fill="{_c(th.bg)}"/>']
    # frames first (their group order is already outer-first), then lines, then icons and text on top
    for e in cv.elems:
        if e.kind == "shape" and e.role == "group":
            out.append(_shape(e))
    for e in cv.elems:
        if e.kind == "line":
            out.append(_line(e))
    for e in cv.elems:
        if e.kind == "shape" and e.role != "group":
            out.append(_shape(e))
        elif e.kind == "icon":
            out.append(_icon(e))
        elif e.kind == "text":
            out.append(_text(e))
    out.append("</svg>")
    return "\n".join(out)
