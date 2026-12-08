"""The draw.io output: structure, ids, labels, geometry parity with the SVG, and the editable PNG / SVG."""
import html
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from urllib.parse import unquote

import pytest
from azure_arch import api
from azure_arch.spec import load

from conftest import EXAMPLES, ROOT
from helpers import abs_box, drawio_cells, plain_text, squash

NAMES = [p.stem for p in EXAMPLES]


def png_text_chunks(data: bytes) -> dict:
    out, pos = {}, 8
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]
        assert zlib.crc32(kind + body) & 0xFFFFFFFF == struct.unpack(">I", data[pos + 8 + n:pos + 12 + n])[0]
        if kind == b"tEXt":
            k, v = body.split(b"\x00", 1)
            out[k.decode("latin-1")] = v.decode("latin-1")
        pos += 12 + n
    return out


@pytest.mark.parametrize("name", NAMES)
def test_cells_cover_the_spec(rendered, name):
    path, r = rendered[name]
    d = load(path)
    cells = drawio_cells(r.drawio_text)
    for g in d.groups:
        c = cells[g.id]
        assert c.get("vertex") == "1" and "container=1" in c.get("style")
        assert c.get("parent") == (g.parent or "1")
        assert plain_text(c.get("value")).startswith(g.label)
    for n in d.nodes:
        c = cells[n.id]
        assert c.get("vertex") == "1"
        assert c.get("parent") == (n.group or "1")
        v = squash(plain_text(c.get("value")))
        if n.label:
            assert squash(n.label) in v
        if n.sub:
            assert squash(n.sub) in v
        if (n.style or d.node_style) == "icon" and n.icon:
            assert "shape=image" in c.get("style") and "image=data:image/svg+xml,PHN2Zy" in c.get("style")
            assert "verticalLabelPosition=bottom" in c.get("style")
    seen = {}
    for e in d.edges:
        base = f"{e.src}->{e.dst}"
        seen[base] = seen.get(base, 0) + 1
        eid = base if seen[base] == 1 else f"{base}#{seen[base]}"
        c = cells[eid]
        assert c.get("edge") == "1" and c.get("source") == e.src and c.get("target") == e.dst
        assert "edgeStyle=orthogonalEdgeStyle" in c.get("style") and "endArrow=block" in c.get("style")
        assert ("startArrow=block" in c.get("style")) == bool(e.back)
        for which, t in (("label", e.label), ("back", e.back)):
            if t:
                lc = cells[f"{eid}:{which}"]
                assert lc.get("parent") == eid and lc.get("connectable") == "0"
                assert squash(t) in squash(plain_text(lc.get("value")))
                assert lc.find("mxGeometry").get("relative") == "1"
            else:
                assert f"{eid}:{which}" not in cells


@pytest.mark.parametrize("name", NAMES)
def test_geometry_matches_svg_elements(rendered, name):
    path, r = rendered[name]
    d = load(path)
    cells = drawio_cells(r.drawio_text)
    for g in d.groups:
        mk = next(e for e in r.elements if e.role == "diagram-group" and e.ref == g.id)
        got = abs_box(cells, g.id)
        assert all(abs(a - b) <= 1 for a, b in zip(got, mk.box)), (g.id, got, mk.box)
    for n in d.nodes:
        if (n.style or d.node_style) == "icon" and n.icon:
            ic = next(e for e in r.elements if e.kind == "icon" and e.role == "icon" and e.ref == n.id)
            got = abs_box(cells, n.id)
            assert all(abs(a - b) <= 1 for a, b in zip(got, ic.box)), (n.id, got, ic.box)


@pytest.mark.parametrize("name", NAMES)
def test_png_and_svg_carry_the_same_drawio(tmp_path, name):
    r = api.render(EXAMPLES[NAMES.index(name)], tmp_path / name, svg=True)
    drawio = r.drawio_text
    assert unquote(png_text_chunks(r.png.read_bytes())["mxfile"]) == drawio
    svg_text = r.svg.read_text(encoding="utf-8")
    m = re.search(r'<svg[^>]*\scontent="([^"]*)"', svg_text)
    assert html.unescape(m.group(1)) == drawio
    ET.fromstring(svg_text)  # still valid XML with the content attribute


def test_default_render_writes_exactly_one_png(tmp_path):
    r = api.render(EXAMPLES[0], tmp_path / "o" / "p")
    assert sorted(f.name for f in (tmp_path / "o").iterdir()) == ["p.drawio.png"]
    assert r.svg is None and r.png.name == "p.drawio.png"
    assert unquote(png_text_chunks(r.png.read_bytes())["mxfile"]) == r.drawio_text


def test_svg_flag_adds_only_the_svg(tmp_path):
    api.render(EXAMPLES[0], tmp_path / "p", svg=True)
    assert sorted(f.name for f in tmp_path.iterdir()) == ["p.drawio.png", "p.drawio.svg"]


@pytest.mark.parametrize("out", ["x.png", "x.drawio.png", "x.drawio", "x.svg", "x.drawio.svg", "x"])
def test_out_endings_all_give_plain_png_name(tmp_path, out):
    r = api.render(EXAMPLES[0], tmp_path / out)
    assert r.png.name == "x.drawio.png"
    assert [f.name for f in tmp_path.iterdir()] == ["x.drawio.png"]


def test_every_readme_image_opens_in_drawio():
    imgs = sorted((ROOT / "imgs").glob("*.png"))
    assert len(imgs) == 10
    for p in imgs:
        assert "mxfile" in png_text_chunks(p.read_bytes()), p.name


def test_edge_waypoints_match_the_drawn_route(rendered):
    _, r = rendered["web-3tier"]
    cells = drawio_cells(r.drawio_text)
    line = next(e for e in r.elements if e.kind == "line" and e.ref == "agw>vmss-web1")
    pts = [(float(p.get("x")), float(p.get("y"))) for p in cells["agw->vmss-web1"].iter("mxPoint")
           if p.get("as") is None]
    assert pts == [tuple(p) for p in line.pts][1:-1]
