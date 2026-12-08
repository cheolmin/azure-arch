"""Colours. Light is white like the AWS reference pictures; dark is navy."""
from __future__ import annotations

from dataclasses import dataclass, field

BRAND = {"blue": "0078D4", "dark_blue": "2A446F", "light_blue": "8EC8E8", "purple": "8661C5", "orange": "E8590C",
         "tangerine": "FC9843", "yellow": "FFB900", "green": "2F8F2F", "red": "D13438", "black": "000000",
         "white": "FFFFFF", "gray": "767676", "grey": "767676"}


@dataclass
class Theme:
    name: str
    bg: str
    text: str
    muted: str           # secondary text, edge labels
    line: str            # hairlines
    card: str            # box fill
    border: str          # box border
    accent: str          # step accent, fluent icon colour
    edge: str            # arrow lines
    group_line: dict[str, str] = field(default_factory=dict)   # frame stroke and title colour
    group_fill: dict[str, str] = field(default_factory=dict)   # frame fill (missing = transparent)
    group_dash: set[str] = field(default_factory=set)          # styles drawn dashed
    group_noline: set[str] = field(default_factory=set)        # styles with fill only


LIGHT = Theme(
    name="light", bg="FFFFFF", text="1B1B1B", muted="404B5A", line="C8CDD4", card="F4F6F9", border="B8C0CA",
    accent="0067B8", edge="3F4D5E",
    group_line={"region": "1F4E8C", "vnet": "2F8F2F", "subnet": "2B6CB0", "zone": "3A8DDE", "onprem": "5F6B7A",
                "boundary": "5F6B7A", "edge": "5F6B7A", "highlight": "0067B8", "step": "C2570C"},
    group_fill={"region": "FFFFFF", "vnet": "F6FBF4", "subnet": "E4EFF9", "highlight": "EAF3FC"},
    group_dash={"zone", "onprem", "boundary", "edge", "step"},
    group_noline={"subnet", "highlight"},
)

DARK = Theme(
    name="dark", bg="091F2C", text="FFFFFF", muted="C5D1DB", line="2C4656", card="10303F", border="3A5F73",
    accent="8EC8E8", edge="B4C5D1",
    group_line={"region": "6CB8F6", "vnet": "7CCB6F", "subnet": "8EC8E8", "zone": "6CB8F6", "onprem": "A9B7C2",
                "boundary": "A9B7C2", "edge": "A9B7C2", "highlight": "6CB8F6", "step": "FDB27A"},
    group_fill={"region": "0A2535", "vnet": "0E2F40", "subnet": "143B4E", "highlight": "0E3550"},
    group_dash={"zone", "onprem", "boundary", "edge", "step"},
    group_noline={"subnet", "highlight"},
)

THEMES = {"light": LIGHT, "dark": DARK}


def theme(name: str | None) -> Theme:
    return THEMES.get((name or "light").lower(), LIGHT)


def resolve_color(value: str | None, th: Theme, default: str | None = None) -> str | None:
    """Hex (`#RRGGBB` / `RRGGBB`), a brand name, or a theme role (`accent`, `muted`, ...)."""
    if value is None:
        return default
    v = str(value).strip()
    if not v or v.lower() == "none":
        return None
    lv = v.lower().replace("-", "_")
    if lv.startswith("#"):
        return lv[1:].upper()
    if len(v) == 6 and all(c in "0123456789abcdefABCDEF" for c in v):
        return v.upper()
    if lv in BRAND:
        return BRAND[lv]
    if hasattr(th, lv) and isinstance(getattr(th, lv), str):
        return getattr(th, lv)
    return default


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lum(h: str) -> float:
    def ch(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)
