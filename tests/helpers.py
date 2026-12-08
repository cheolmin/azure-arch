import html
import re
import xml.etree.ElementTree as ET


def plain_text(value: str) -> str:
    """HTML label of a draw.io cell -> plain text with single spaces."""
    t = re.sub(r"<br\s*/?>", " ", html.unescape(value))
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s)


def drawio_cells(xml_text: str) -> dict:
    root = ET.fromstring(xml_text)
    return {c.get("id"): c for c in root.iter("mxCell")}


def cell_box(cell):
    g = cell.find("mxGeometry")
    return [float(g.get(k, 0)) for k in ("x", "y", "width", "height")]


def abs_box(cells: dict, cid: str):
    c = cells[cid]
    x, y, w, h = cell_box(c)
    p = c.get("parent")
    while p not in (None, "0", "1"):
        px, py, _, _ = cell_box(cells[p])
        x, y = x + px, y + py
        p = cells[p].get("parent")
    return [x, y, w, h]
