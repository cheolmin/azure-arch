"""Text measurement with the same font files the SVG names.

Latin glyphs use Segoe UI, Hangul/CJK glyphs use Malgun Gothic (Windows); other systems fall back to the first
font found in the candidate lists. The renderer hands the same files to resvg, so wrap widths match the picture.
All sizes are px.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

LINE_FACTOR = 1.25

_FONT_DIRS = [
    Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
    Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
    Path("/Library/Fonts"), Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"),
    Path.home() / "Library/Fonts",
    Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts",
]

_CANDIDATES = {
    ("latin", False): ["segoeui.ttf", "Segoe UI.ttf", "DejaVuSans.ttf", "Arial.ttf", "arial.ttf", "Helvetica.ttc",
                       "LiberationSans-Regular.ttf"],
    ("latin", True): ["segoeuib.ttf", "Segoe UI Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf",
                      "LiberationSans-Bold.ttf"],
    ("cjk", False): ["malgun.ttf", "AppleSDGothicNeo.ttc", "NotoSansCJK-Regular.ttc", "NotoSansCJKkr-Regular.otf",
                     "NanumGothic.ttf", "NanumGothic-Regular.ttf"],
    ("cjk", True): ["malgunbd.ttf", "AppleSDGothicNeo.ttc", "NotoSansCJK-Bold.ttc", "NotoSansCJKkr-Bold.otf",
                    "NanumGothicBold.ttf", "NanumGothic-Bold.ttf"],
}

_CJK = "\u1100-\u11ff\u3000-\u303f\u3040-\u30ff\u3130-\u318f\u3400-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef"
_CJK_RUN = re.compile(f"([{_CJK}]+)|([^{_CJK}]+)")
_SPACE = re.compile(r"(\s+)")


@lru_cache(maxsize=None)
def font_file(kind: str, bold: bool) -> str | None:
    for name in _CANDIDATES[(kind, bold)]:
        for d in _FONT_DIRS:
            if not d.exists():
                continue
            p = d / name
            if p.exists():
                return str(p)
            if d.name.lower() in ("fonts", ".fonts") or str(d).startswith("/usr/share"):
                hits = list(d.rglob(name))
                if hits:
                    return str(hits[0])
    return None


@lru_cache(maxsize=512)
def _font(kind: str, bold: bool, px10: int):
    f = font_file(kind, bold)
    if not f:
        return None
    try:
        return ImageFont.truetype(f, max(1, px10) / 10)
    except Exception:
        return None


def font_files() -> list[str]:
    """Every font file the measurer uses (handed to resvg so the PNG wraps like the measurement)."""
    seen: list[str] = []
    for key in _CANDIDATES:
        f = font_file(*key)
        if f and f not in seen:
            seen.append(f)
    return seen


@lru_cache(maxsize=None)
def font_families() -> list[str]:
    """Family names of the measured fonts (latin first, then CJK) for the SVG `font-family` list."""
    out: list[str] = []
    for kind in ("latin", "cjk"):
        f = font_file(kind, False)
        if not f:
            continue
        try:
            name = ImageFont.truetype(f, 12).getname()[0]
        except Exception:
            continue
        if name not in out:
            out.append(name)
    return out


def cjk_family_css() -> str:
    """font-family for Hangul/CJK runs: the CJK font first, so its own bold face is used (fallback drops the weight)."""
    f = font_file("cjk", False)
    first = [f"'{ImageFont.truetype(f, 12).getname()[0]}'"] if f else []
    return ", ".join(dict.fromkeys(first + ["'Malgun Gothic'", "sans-serif"]))


def script_runs(text: str) -> list[tuple[str, bool]]:
    """Split text into (run, is_cjk) pieces, the same way the measurer does."""
    return [(m.group(0), bool(m.group(1))) for m in _CJK_RUN.finditer(text)]


def font_family_css() -> str:
    names = [f"'{n}'" for n in font_families()] + ["'Segoe UI'", "'Malgun Gothic'", "sans-serif"]
    return ", ".join(dict.fromkeys(names))


def metrics(px: float, bold: bool = False) -> tuple[float, float]:
    """(ascent, descent) in px of the latin font at `px`."""
    f = _font("latin", bold, int(round(px * 10)))
    if f is None:
        return px * 0.93, px * 0.25
    a, d = f.getmetrics()
    return float(a), float(d)


_REF_PX10 = 1000  # 100 px


def char_width(text: str, px: float, bold: bool = False) -> float:
    """Width in px of one run of text at `px`."""
    if not text:
        return 0.0
    key = int(round(px * 10))
    total = 0.0
    for m in _CJK_RUN.finditer(text):
        seg = m.group(0)
        kind = "cjk" if m.group(1) else "latin"
        f = _font(kind, bold, _REF_PX10)
        if f is not None:
            # measure at a large size and scale: at small sizes Pillow rounds every advance to whole pixels,
            # while resvg lays out with the font's exact advances
            total += f.getlength(seg) * key / _REF_PX10
        else:
            total += len(seg) * px * (1.0 if kind == "cjk" else 0.55) * (1.06 if bold else 1)
    return total


def plain(s: str | None) -> str:
    return (s or "").replace("<br>", "\n").replace("<br/>", "\n").replace("\v", "\n")


def text_width(s: str, px: float, bold: bool = False) -> float:
    return max((char_width(ln, px, bold) for ln in plain(s).split("\n")), default=0.0)


def wrap_lines(text: str, width: float, px: float, bold: bool = False) -> list[str]:
    """Greedy word wrap; explicit newlines kept; a word wider than `width` breaks by character."""
    out: list[str] = []
    for para in plain(text).split("\n"):
        cur, cur_w = "", 0.0
        for tok in _SPACE.split(para):
            if not tok:
                continue
            if tok.isspace():
                if cur:
                    cur += " "
                    cur_w += char_width(" ", px, bold)
                continue
            w = char_width(tok, px, bold)
            if cur.strip() and cur_w + w > width:
                out.append(cur.rstrip())
                cur, cur_w = "", 0.0
            if w > width:
                for ch in tok:
                    cw = char_width(ch, px, bold)
                    if cur and cur_w + cw > width:
                        out.append(cur.rstrip())
                        cur, cur_w = "", 0.0
                    cur += ch
                    cur_w += cw
            else:
                cur += tok
                cur_w += w
        out.append(cur.rstrip())
    return out or [""]


@dataclass
class Para:
    text: str
    px: float
    bold: bool = False
    space_before: float = 0.0
    line_factor: float = LINE_FACTOR


def measure_paras(paras: list[Para], width: float) -> tuple[float, int, float]:
    """(height_px, line_count, max_line_width_px) after wrapping every paragraph at `width`."""
    h, n, mx = 0.0, 0, 0.0
    for i, p in enumerate(paras):
        lines = wrap_lines(p.text, max(10.0, width), p.px, p.bold)
        n += len(lines)
        mx = max(mx, max(char_width(ln, p.px, p.bold) for ln in lines))
        if i:
            h += p.space_before
        h += len(lines) * p.px * p.line_factor
    return h, n, mx


def fonts_status() -> dict:
    return {f"{k}{'-bold' if b else ''}": font_file(k, b) for (k, b) in _CANDIDATES}
