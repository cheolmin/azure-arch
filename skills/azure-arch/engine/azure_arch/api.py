"""Public API: render(spec, out) -> Result. One layout pass; SVG, PNG and draw.io replay it."""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union
from urllib.parse import quote

from . import check as check_mod
from . import layout, spec as spec_mod, svg as svg_mod, text as text_mod
from .canvas import Canvas
from .spec import Diagram, SpecError


@dataclass
class Result:
    warnings: list[str] = field(default_factory=list)
    issues: list[dict] = field(default_factory=list)
    png: Optional[Path] = None
    svg: Optional[Path] = None
    canvas: Optional[Canvas] = None
    svg_text: str = ""
    drawio_text: str = ""

    @property
    def errors(self) -> list[dict]:
        return [i for i in self.issues if i["severity"] == "error"]

    @property
    def elements(self):
        """The element registry: every drawn element with its box in canvas px."""
        return self.canvas.elems if self.canvas else []


MAX_ASPECT = 3.5  # leaves room for fonts wider than Segoe UI (DejaVu draws hub-spoke at 3.2:1)


def lint(d: Diagram, cv: Canvas) -> list[dict]:
    """Geometry lint, plus the spec rules: every icon exists, every line says what flows on it, and the picture is not
    wider or taller than 3.5:1."""
    issues = check_mod.check_elems(cv.elems, (cv.width, cv.height))
    for el in cv.elems:
        if el.role == "icon-missing":
            owner = (el.ref or "").removeprefix("badge-")
            issues.append(check_mod._issue("error", "icon-missing", f"icon {el.icon} on '{owner}' does not exist",
                                           [owner], "find the name with: arch.py icons <words>"))
    for e in d.edges:
        if not e.label:
            issues.append(check_mod._issue("warning", "edge-no-label", f"line {e.src}->{e.dst} does not say what flows on it",
                                           [f"{e.src}->{e.dst}"], "label: what goes from `from` to `to`; back: what returns"))
    ratio = cv.width / cv.height if cv.width > 0 and cv.height > 0 else None
    if ratio is not None and not 1 / MAX_ASPECT <= ratio <= MAX_ASPECT:
        issues.append(check_mod._issue("warning", "canvas-aspect",
                                       f"the picture is {cv.width:.0f} x {cv.height:.0f} px (ratio {ratio:.1f}:1); "
                                       f"it gets tiny text in a document or slide",
                                       fix="use layout: grid and wrap the flow into more rows or columns with `pos`; drop `w`, shorten `sub` to one short line, and remove old `exit`/`enter` on moved lines"))
    return issues


def analyze(spec: Union[Diagram, dict, str, Path]) -> tuple[Canvas, list[dict]]:
    """Lay the diagram out and lint it. No files written."""
    d = spec_mod.load(spec)
    cv = layout.build(d)
    return cv, lint(d, cv)


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def embed_png_text(png: bytes, keyword: str, value: str) -> bytes:
    """Insert a tEXt chunk after IHDR (draw.io's editable PNG keeps the diagram in a `mxfile` chunk)."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8 + 8 + struct.unpack(">I", png[8:12])[0] + 4  # signature + IHDR chunk
    chunk = _png_chunk(b"tEXt", keyword.encode("latin-1") + b"\x00" + value.encode("latin-1"))
    return png[:pos] + chunk + png[pos:]


def svg_to_png(svg_text: str, scale: float = 2.0) -> bytes:
    import resvg_py
    files = text_mod.font_files()
    # only the measured fonts: with system fonts loaded resvg falls back to a serif face (Batang) for Hangul
    return bytes(resvg_py.svg_to_bytes(svg_string=svg_text, zoom=float(scale), font_files=files,
                                       skip_system_fonts=bool(files), font_family="Segoe UI"))


_OUT_SUFFIXES = (".drawio.png", ".drawio.svg", ".png", ".svg", ".drawio")


def out_base(out: Union[str, Path]) -> Path:
    """`out` without a trailing .png, .svg, .drawio, .drawio.png or .drawio.svg."""
    base = Path(out)
    low = base.name.lower()
    for suf in _OUT_SUFFIXES:
        if low.endswith(suf) and len(low) > len(suf):
            return base.with_name(base.name[:-len(suf)])
    return base


def render(spec: Union[Diagram, dict, str, Path], out: Union[str, Path, None] = None, scale: float = 2.0,
           theme: Optional[str] = None, svg: bool = False) -> Result:
    """Render a spec. `out` is a path; a trailing .png/.svg/.drawio/.drawio.png/.drawio.svg is dropped. Writes
    `<out>.drawio.png` with the draw.io diagram embedded (it opens as an editable diagram in draw.io), plus `<out>.drawio.svg`
    with the same diagram when svg=True. `out=None` renders in memory only."""
    d = spec_mod.load(spec)
    if theme:
        d = d.model_copy(update={"theme": theme})
    cv = layout.build(d)
    res = Result(canvas=cv)
    res.warnings = list(cv.warnings)
    res.issues = lint(d, cv)
    from . import drawio as drawio_mod
    res.drawio_text = drawio_mod.to_drawio(cv)
    res.svg_text = svg_mod.to_svg(cv, res.drawio_text)
    if out is not None:
        base = out_base(out)
        side = max(cv.width, cv.height) * scale
        if side > spec_mod.MAX_SIZE:
            raise SpecError(f"the PNG would be {side:.0f} px wide (canvas x scale {scale:g}); the limit is "
                            f"{spec_mod.MAX_SIZE} px: lower --scale or size")
        base.parent.mkdir(parents=True, exist_ok=True)
        res.png = base.with_name(base.name + ".drawio.png")
        res.png.write_bytes(embed_png_text(svg_to_png(res.svg_text, scale), "mxfile", quote(res.drawio_text, safe="")))
        if svg:
            res.svg = base.with_name(base.name + ".drawio.svg")
            res.svg.write_text(res.svg_text, encoding="utf-8")
    return res
