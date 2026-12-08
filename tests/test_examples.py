"""Every example renders to PNG + SVG + draw.io without warnings and without error-level lint issues."""
import re

import pytest
from azure_arch import api, geom as G, icons
from azure_arch.check import ink_box
from azure_arch.spec import load

from conftest import EXAMPLES
from helpers import squash

NAMES = [p.stem for p in EXAMPLES]


def test_expected_examples_exist():
    assert {"web-3tier", "hub-spoke", "aks-microservices", "data-pipeline", "foundry-mlops"} <= set(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_renders_all_files_clean(rendered, name):
    _, r = rendered[name]
    assert r.png and r.png.exists() and r.png.stat().st_size > 5000
    assert r.svg and r.svg.exists()
    assert r.drawio and r.drawio.exists()
    assert r.png.name == f"{name}.drawio.png" and r.svg.name == f"{name}.drawio.svg"
    assert r.warnings == []
    assert r.errors == [], r.errors
    assert [i for i in r.issues if i["severity"] == "warning"] == []
    assert r.png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("name", NAMES)
def test_svg_holds_every_name_and_flow_text(rendered, name):
    path, r = rendered[name]
    d = load(path)
    svg = squash(" ".join(re.findall(r">([^<>]+)<", r.svg_text)))
    for n in d.nodes:
        label = n.label or (icons.service_name(n.icon) if n.icon else n.id)
        assert squash(label) in svg, f"{n.id}: {label}"
        if n.sub:
            assert squash(n.sub) in svg
    for e in d.edges:
        for t in (e.label, e.back):
            if t:
                assert squash(t) in svg, f"{e.src}->{e.dst}: {t}"


@pytest.mark.parametrize("name", NAMES)
def test_text_inside_canvas_and_no_text_or_icon_overlap(rendered, name):
    _, r = rendered[name]
    cv = r.canvas
    texts = [(e, ink_box(e)) for e in r.elements if e.kind == "text" and e.text.strip()]
    assert texts
    for e, b in texts:
        assert b[0] >= -0.5 and b[1] >= -0.5 and b[0] + b[2] <= cv.width + 0.5 and b[1] + b[3] <= cv.height + 0.5, e.text
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            assert not G.overlaps(texts[i][1], texts[j][1], 1.0), (texts[i][0].text, texts[j][0].text)
    icon_boxes = [e.box for e in r.elements if e.kind == "icon" and e.role == "icon"]
    for e, b in texts:
        for ib in icon_boxes:
            assert not G.overlaps(b, ib, 1.0), (e.text, ib)
    for i in range(len(icon_boxes)):
        for j in range(i + 1, len(icon_boxes)):
            assert not G.overlaps(icon_boxes[i], icon_boxes[j], 1.0)


def test_dark_theme_renders(tmp_path):
    r = api.render(EXAMPLES[0], tmp_path / "d", theme="dark")
    assert r.errors == [] and r.png.exists()
    assert "#091F2C" in r.svg_text
