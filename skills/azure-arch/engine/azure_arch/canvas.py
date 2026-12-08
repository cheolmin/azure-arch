"""The drawing surface. Layout draws through six calls (rect, text, polyline, icon, mark, color) into a recording
canvas; nothing is serialised here. `svg.py` and `drawio.py` replay the recorded elements, so layout runs once.

Every drawn thing is also an `Elem` in `canvas.elems` (role, box, text, ...) that the geometry lint and the tests read.
All sizes are px; font sizes are px.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from . import icons as icons_mod
from . import theme as T
from .text import LINE_FACTOR


@dataclass
class P:
    """One paragraph of text."""
    text: str
    px: float = 13
    color: Optional[str] = None
    bold: bool = False
    align: str = "left"
    space_before: float = 0


@dataclass
class Elem:
    id: str
    kind: str                       # shape | text | line | icon | meta
    role: str
    box: list[float]
    block: Optional[str] = None
    text: Optional[str] = None
    pt: Optional[float] = None      # largest font px of a text element
    color: Optional[str] = None
    fill: Optional[str] = None
    bg: Optional[str] = None
    paras: Optional[list[dict]] = None
    inset: float = 0
    align: Optional[str] = None
    valign: Optional[str] = None
    pts: Optional[list] = None      # lines: polyline points
    ref: Optional[str] = None       # node / group id, or "src>dst" for edges and their labels
    geom: Optional[str] = None      # node shape (icon, box, pill, diamond, ...) / "group"
    dash: Optional[bool] = None     # lines and frames: dashed
    arrow: Optional[bool] = None    # lines: arrowhead at the end
    head: Optional[bool] = None     # lines: arrowhead at the start
    core: Optional[list] = None     # icon nodes: the icon box (the visible part besides the label)
    line: Optional[str] = None      # stroke colour
    line_w: float = 1.0
    radius: float = 0
    shape: str = "rect"             # rect | round | ellipse | diamond
    icon: Optional[str] = None      # icon ref
    extra: dict[str, Any] = field(default_factory=dict)


class Canvas:
    def __init__(self, th: T.Theme, block_id: str = "diagram"):
        self.th = th
        self.elems: list[Elem] = []
        self.warnings: list[str] = []
        self.block_id = block_id
        self.meta: dict[str, Any] = {}
        self.width = 0.0
        self.height = 0.0
        self._n = 0

    # ------------------------------------------------------------ registry
    def _reg(self, kind: str, role: str, box, **kw) -> Elem:
        self._n += 1
        el = Elem(f"{self.block_id}.{role}{self._n}", kind, role, [round(float(v), 1) for v in box], self.block_id, **kw)
        self.elems.append(el)
        return el

    # ------------------------------------------------------------ the six calls
    def color(self, v, default=None):
        return T.resolve_color(v, self.th, default)

    def rect(self, x, y, w, h, fill=None, line=None, line_w=1.0, radius=0, dash=False, kind="rect", role="shape") -> Elem:
        return self._reg("shape", role, [x, y, w, h], fill=fill, line=line, line_w=line_w, radius=radius,
                         dash=bool(dash), shape=kind)

    def text(self, x, y, w, h, paras, align=None, valign="top", role="text", bg=None, inset=0) -> Elem:
        if isinstance(paras, P):
            paras = [paras]
        for p in paras:
            if align:
                p.align = align
        el = self._reg("text", role, [x, y, w, h], text="\n".join(p.text for p in paras), pt=max(p.px for p in paras),
                       color=paras[0].color or self.th.text, bg=bg or self.th.bg, inset=inset,
                       paras=[{"text": p.text, "px": p.px, "bold": p.bold, "color": p.color or self.th.text,
                               "align": p.align, "space_before": p.space_before} for p in paras])
        el.align, el.valign = paras[0].align, valign
        return el

    def polyline(self, pts, color=None, width=1.25, dash=None, head=False, tail=True, role="edge", ref=None) -> Elem:
        pts = [(float(a), float(b)) for a, b in pts]
        keep = [pts[0]]
        for p in pts[1:]:
            if abs(p[0] - keep[-1][0]) > 0.01 or abs(p[1] - keep[-1][1]) > 0.01:
                keep.append(p)
        xs, ys = [p[0] for p in keep], [p[1] for p in keep]
        el = self._reg("line", role, [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)],
                       line=color or self.th.edge, line_w=width)
        el.pts = [[round(a, 1), round(b, 1)] for a, b in keep]
        el.ref, el.dash, el.arrow, el.head = ref, dash or None, bool(tail), bool(head)
        el.extra["dash_style"] = dash
        return el

    def icon(self, ref: str, x, y, size, color=None, role="icon") -> Elem:
        """Draw an icon in a size x size box (aspect kept, centred). Unknown icons draw a placeholder + warning."""
        ic = icons_mod.load(ref, color or self.th.accent, "i%d_" % (self._n + 1))
        if ic is None:
            self.warnings.append(f"icon not found: {ref}")
            el = self.rect(x, y, size, size, fill=None, line=self.th.border, line_w=1.0, radius=6, kind="round",
                           role="icon-missing")
            el.icon = ref
            return el
        w, h = (size, size / ic.aspect) if ic.aspect >= 1 else (size * ic.aspect, size)
        el = self._reg("icon", role, [x + (size - w) / 2, y + (size - h) / 2, w, h], text=ref)
        el.icon = ref
        el.extra.update(inner=ic.inner, viewbox=ic.viewbox, raw=ic.raw, size=[x, y, size, size])
        return el

    def mark(self, role: str, box, ref: str, geom: str) -> Elem:
        """Bookkeeping element (nothing drawn): node / group geometry for lint and draw.io."""
        el = self._reg("meta", role, box)
        el.ref, el.geom = ref, geom
        return el

    # ------------------------------------------------------------ finishing
    def content_bbox(self) -> tuple[float, float, float, float]:
        xs0, ys0, xs1, ys1 = [], [], [], []
        for e in self.elems:
            if e.role in ("bg",):
                continue
            if e.kind == "text" and e.paras:
                from .check import ink_box
                b = ink_box(e)
            else:
                b = e.box
            xs0.append(b[0]); ys0.append(b[1]); xs1.append(b[0] + b[2]); ys1.append(b[1] + b[3])
            for p in (e.pts or []):
                xs0.append(p[0]); ys0.append(p[1]); xs1.append(p[0]); ys1.append(p[1])
        if not xs0:
            return 0.0, 0.0, 0.0, 0.0
        return min(xs0), min(ys0), max(xs1), max(ys1)

    def shift(self, dx: float, dy: float) -> None:
        for e in self.elems:
            e.box = [round(e.box[0] + dx, 1), round(e.box[1] + dy, 1), e.box[2], e.box[3]]
            if e.pts:
                e.pts = [[round(p[0] + dx, 1), round(p[1] + dy, 1)] for p in e.pts]
            if e.core:
                e.core = [round(e.core[0] + dx, 1), round(e.core[1] + dy, 1), e.core[2], e.core[3]]
            if "size" in e.extra:
                s = e.extra["size"]
                e.extra["size"] = [s[0] + dx, s[1] + dy, s[2], s[3]]
