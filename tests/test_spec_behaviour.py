"""Behaviour through the public render() API and the CLI."""
import re
import subprocess
import sys

import yaml
from azure_arch import api, geom as G, icons

from conftest import SKILL

ARCH = SKILL / "scripts" / "arch.py"


def cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(ARCH), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", cwd=cwd)


def write(tmp_path, spec, name="s.yaml"):
    p = tmp_path / name
    p.write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")
    return p


def icon_file_words(key: str) -> list[str]:
    """Words of the icon's FILE name, read straight from the icon pack (independent of icons.service_name)."""
    root = icons.paths.azure_icon_dir()
    f = next(p for p in root.rglob("*.svg") if icons._norm(p.stem) == key)
    return re.sub(r"^\d+-icon-service-", "", f.stem).replace("(", "").replace(")", "").split("-")


def stem(w):
    w = w.lower()
    return w[:-1] if w.endswith("s") else w


def test_icon_node_without_label_shows_official_service_name(tmp_path):
    spec = {"nodes": [{"id": "a", "icon": "azure:stream-analytics-jobs"},
                      {"id": "b", "icon": "azure:kubernetes-services"}]}
    r = api.render(spec, tmp_path / "t")
    texts = [e.text for e in r.elements if e.role == "node-label"]
    words_a = " ".join(icon_file_words("stream-analytics-jobs"))
    assert any(t.split("\n")[0] == words_a for t in texts), (words_a, texts)
    first_b = [t for t in texts if "Kubernetes" in t][0].split("\n")[0]
    assert {stem(w) for w in icon_file_words("kubernetes-services")} <= {stem(w) for w in first_b.split()}
    assert r.warnings == []


def test_label_not_naming_service_is_linted(tmp_path):
    r = api.render({"nodes": [{"id": "a", "icon": "azure:key-vaults", "label": "Secrets"}]}, tmp_path / "t")
    assert any(i["rule"] == "icon-label" for i in r.issues)


def test_line_without_flow_text_is_linted(tmp_path):
    spec = {"nodes": [{"id": "a", "icon": "azure:app-services", "pos": [1, 1]},
                      {"id": "b", "icon": "azure:sql-database", "pos": [2, 1]},
                      {"id": "c", "icon": "azure:key-vaults", "pos": [3, 1]}],
            "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c", "label": "Secret read"}]}
    flagged = [i["ids"] for i in api.render(spec, tmp_path / "t").issues if i["rule"] == "edge-no-label"]
    assert flagged == [["a->b"]]


def two_node_back(tmp_path):
    spec = {"nodes": [{"id": "a", "icon": "azure:app-services", "pos": [1, 1]},
                      {"id": "b", "icon": "azure:sql-database", "pos": [2, 1]}],
            "edges": [{"from": "a", "to": "b", "label": "SQL query", "back": "Result rows"}]}
    return api.render(spec, tmp_path / "t")


def test_back_draws_two_arrowheads_and_two_labels_on_opposite_sides(tmp_path):
    r = two_node_back(tmp_path)
    assert len(re.findall(r'class="arrowhead"', r.svg_text)) == 2
    labels = {e.extra["which"]: e for e in r.elements if e.role == "edge-label"}
    assert set(labels) == {"label", "back"}
    line = next(e for e in r.elements if e.kind == "line")
    assert line.arrow and line.head
    y_line = line.pts[0][1]
    ys = {k: v.box[1] + v.box[3] / 2 for k, v in labels.items()}
    assert (ys["label"] - y_line) * (ys["back"] - y_line) < 0, ys


def test_one_way_edge_has_one_arrowhead(tmp_path):
    spec = {"nodes": [{"id": "a", "icon": "azure:app-services", "pos": [1, 1]},
                      {"id": "b", "icon": "azure:sql-database", "pos": [2, 1]}],
            "edges": [{"from": "a", "to": "b", "label": "SQL"}]}
    r = api.render(spec, tmp_path / "t")
    assert len(re.findall(r'class="arrowhead"', r.svg_text)) == 1


def test_unknown_edge_endpoint_fails_clearly(tmp_path):
    p = write(tmp_path, {"nodes": [{"id": "a", "icon": "azure:app-services"}], "edges": [{"from": "a", "to": "ghost"}]},
              "bad.yaml")
    res = cli("render", p, "-o", tmp_path / "x")
    assert res.returncode != 0
    assert "ghost" in res.stderr
    assert not (tmp_path / "x.drawio.png").exists()
    res = cli("check", p)
    assert res.returncode != 0 and "ghost" in res.stderr


def test_unknown_icon_warns_and_draws_placeholder(tmp_path):
    spec = {"nodes": [{"id": "a", "icon": "azure:no-such-service-xyz", "label": "Mystery"}]}
    r = api.render(spec, tmp_path / "t")
    assert any("no-such-service-xyz" in w for w in r.warnings)
    assert any(e.role == "icon-missing" for e in r.elements)
    assert r.png.exists()
    res = cli("render", write(tmp_path, spec), "-o", tmp_path / "cli")
    assert res.returncode == 0 and "no-such-service-xyz" in res.stdout
    assert (tmp_path / "cli.drawio.png").exists()


def test_korean_labels_render(tmp_path):
    from PIL import Image
    spec = {"title": "한글 제목",
            "nodes": [{"id": "a", "icon": "azure:app-services", "label": "웹 앱", "sub": "고객 포털", "pos": [1, 1]},
                      {"id": "b", "icon": "azure:sql-database", "label": "데이터베이스", "pos": [2, 1]}],
            "edges": [{"from": "a", "to": "b", "label": "주문 조회"}]}
    r = api.render(spec, tmp_path / "t", scale=2)
    im = Image.open(r.png).convert("L")
    assert im.width == round(r.canvas.width * 2)
    checked = 0
    for e in r.elements:
        if e.kind == "text" and re.search("[가-힣]", e.text):
            x, y, w, h = [v * 2 for v in e.box]
            crop = im.crop((int(x), int(y), int(x + w) + 1, int(y + h) + 1))
            dark = sum(1 for px in crop.getdata() if px < 140)
            assert dark > 30, f"blank region for {e.text!r}"
            checked += 1
    assert checked >= 4
    assert "한글 제목" in r.svg_text and "웹 앱" in r.svg_text


def test_korean_text_uses_the_measured_font(tmp_path):
    """Hangul must render in the font the layout measured (Malgun Gothic), not a serif fallback: rendered with
    only that font file and rendered by the engine, the PNG pixels match."""
    import io
    import resvg_py
    from PIL import Image, ImageChops
    from azure_arch import text
    malgun = text.font_file("cjk", False)
    if not malgun:
        import pytest
        pytest.skip("no CJK font on this machine")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="240" height="40"><rect width="240" height="40" fill="#fff"/>'
           f'<text x="4" y="28" font-size="22" font-family="{text.font_family_css()}">데이터 준비</text></svg>')
    ref = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg, font_files=[malgun],
                                                             skip_system_fonts=True)))).convert("L")
    got = Image.open(io.BytesIO(api.svg_to_png(svg, scale=1))).convert("L")
    assert ImageChops.difference(ref, got).getbbox() is None


def test_korean_service_name_renders_bold(tmp_path):
    """A Korean service name under an icon renders in the bold face. Reference: the same label laid out in the
    SVG, re-rendered with only the regular CJK font; the real PNG must carry clearly more ink."""
    import io
    import resvg_py
    from PIL import Image
    from azure_arch import text
    regular = text.font_file("cjk", False)
    if not (regular and text.font_file("cjk", True)):
        import pytest
        pytest.skip("no CJK regular + bold fonts on this machine")
    r = api.render({"nodes": [{"id": "a", "icon": "azure:app-services", "label": "업무 앱 사용자"}]},
                   tmp_path / "t", scale=2)
    lab = next(e for e in r.elements if e.role == "node-label")
    box = tuple(int(v * 2) for v in (lab.box[0], lab.box[1], lab.box[0] + lab.box[2], lab.box[1] + lab.box[3]))

    def ink(png):
        im = Image.open(io.BytesIO(png)).convert("L").crop(box)
        return sum(1 for px in im.get_flattened_data() if px < 128)
    only_regular = bytes(resvg_py.svg_to_bytes(svg_string=r.svg_text, zoom=2.0, skip_system_fonts=True,
                                               font_files=[f for f in text.font_files() if f != text.font_file("cjk", True)]))
    assert ink(r.png.read_bytes()) > ink(only_regular) * 1.2


def test_mixed_script_bold_keeps_latin_bold(tmp_path):
    """In a bold line that mixes Latin and Hangul, the Latin part stays bold. Reference: the same diagram title
    with only Latin text. The Latin word must carry the same ink in both."""
    import io
    from PIL import Image
    from azure_arch import text
    if not text.font_file("cjk", True):
        import pytest
        pytest.skip("no CJK bold font on this machine")

    def latin_ink(title):
        r = api.render({"title": title, "nodes": [{"id": "a", "icon": "azure:app-services"}]}, tmp_path / "t", scale=2)
        t = next(e for e in r.elements if e.role == "title")
        w = text.char_width("Microsoft", t.paras[0]["px"], True)
        x, y, _, h = [v * 2 for v in t.box]
        im = Image.open(io.BytesIO(r.png.read_bytes())).convert("L").crop((int(x), int(y), int(x + w * 2), int(y + h)))
        return sum(1 for px in im.get_flattened_data() if px < 128)
    assert latin_ink("Microsoft 연계") >= latin_ink("Microsoft only") * 0.95


def test_kana_is_measured_as_cjk(tmp_path):
    """Japanese kana is drawn by the CJK font, so it is measured by it too; otherwise the run after it is placed
    too early and overlaps. The split into script runs keeps kana with the CJK run."""
    from azure_arch import text
    assert text.script_runs("カナ text 가나") == [("カナ", True), (" text ", False), ("가나", True)]
    r = api.render({"nodes": [{"id": "a", "style": "pill", "label": "カナ text 가나"}]}, tmp_path / "t")
    assert not [i for i in r.issues if i["rule"] in ("text-overlap", "text-outside")]


def test_cli_render_check_icons_doctor(tmp_path):
    ex = SKILL / "examples" / "foundry-mlops.yaml"
    res = cli("render", ex, "-o", tmp_path / "o" / "f.png", "--svg", "--scale", "1", cwd=tmp_path)
    assert res.returncode == 0, res.stderr
    assert sorted(f.name for f in (tmp_path / "o").iterdir()) == ["f.drawio.png", "f.drawio.svg"]
    assert res.stdout.count("wrote ") == 2 and "f.drawio.png" in res.stdout
    res = cli("render", ex, "-o", tmp_path / "p" / "g", "--scale", "1", cwd=tmp_path)
    assert [f.name for f in (tmp_path / "p").iterdir()] == ["g.drawio.png"]
    res = cli("check", ex, cwd=tmp_path)
    assert res.returncode == 0 and "0 error" in res.stdout
    res = cli("icons", "front door", cwd=tmp_path)
    assert res.returncode == 0 and "azure:front-door-and-cdn-profiles" in res.stdout
    res = cli("doctor", cwd=tmp_path)
    assert res.returncode == 0 and "ready" in res.stdout


def test_check_exits_1_on_error_severity(tmp_path):
    spec = {"nodes": [{"id": "a", "icon": "azure:app-services", "pos": [1, 1]},
                      {"id": "b", "icon": "azure:sql-database", "pos": [1, 1]}]}
    res = cli("check", write(tmp_path, spec))
    assert res.returncode == 1
    assert "node-overlap" in res.stdout or "text-overlap" in res.stdout


def test_groups_never_overlap_and_nest(tmp_path):
    spec = yaml.safe_load((SKILL / "examples" / "web-3tier.yaml").read_text(encoding="utf-8"))
    r = api.render(spec, tmp_path / "t")
    gs = {e.ref: e.box for e in r.elements if e.role == "diagram-group"}
    ids = list(gs)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = ids[i], ids[j]
            if G.overlaps(gs[a], gs[b], 2):
                assert G.inside(gs[a], gs[b]) or G.inside(gs[b], gs[a]), (a, b)
    for g in spec["groups"]:
        if g.get("parent"):
            assert G.inside(gs[g["id"]], gs[g["parent"]], 1), g


def test_auto_and_manual_layouts_render(tmp_path):
    nodes = [{"id": "a", "icon": "azure:app-services"}, {"id": "b", "icon": "azure:sql-database"},
             {"id": "c", "icon": "azure:key-vaults"}]
    edges = [{"from": "a", "to": "b", "label": "SQL"}, {"from": "a", "to": "c", "label": "secret"}]
    r = api.render({"layout": "auto", "nodes": nodes, "edges": edges}, tmp_path / "auto")
    assert r.errors == [] and r.png.exists()
    man = [dict(n, pos=[40 + 220 * i, 60 + (i % 2) * 150]) for i, n in enumerate(nodes)]
    r = api.render({"layout": "manual", "nodes": man, "edges": edges}, tmp_path / "man")
    assert r.errors == [] and r.png.exists()
    xs = sorted(e.box[0] for e in r.elements if e.role == "diagram-node")
    assert xs[1] - xs[0] > 150


def test_explicit_size_is_respected(tmp_path):
    spec = {"size": [900, 500], "nodes": [{"id": "a", "icon": "azure:app-services", "pos": [1, 1]},
                                         {"id": "b", "icon": "azure:sql-database", "pos": [2, 1]}],
            "edges": [{"from": "a", "to": "b", "label": "SQL"}]}
    r = api.render(spec, tmp_path / "t")
    assert (r.canvas.width, r.canvas.height) == (900, 500)
    assert r.errors == []


WIDE = SKILL.parent.parent / "tests" / "fixtures" / "copilot-wide-mlops.yaml"


def test_very_wide_picture_is_linted_with_ratio_and_fix(tmp_path):
    """A model-written spec drew 7 columns of two-line `sub` text: 5.4:1, tiny text on a slide."""
    r = api.render(WIDE, tmp_path / "t")
    hits = [i for i in r.issues if i["rule"] == "canvas-aspect"]
    assert len(hits) == 1 and hits[0]["severity"] == "warning"
    ratio = float(re.search(r"ratio ([0-9.]+):1", hits[0]["message"]).group(1))
    assert 5.0 <= ratio <= 6.0 and "rows" in hits[0]["fix"] and "sub" in hits[0]["fix"]
    out = cli("check", WIDE)
    assert "[canvas-aspect]" in out.stdout and out.returncode == 0, out.stdout + out.stderr


def test_tall_picture_is_linted_and_a_balanced_one_is_not(tmp_path):
    def column(n):
        return {"nodes": [{"id": f"n{i}", "icon": "azure:app-services", "pos": [1, i + 1]} for i in range(n)],
                "edges": [{"from": f"n{i}", "to": f"n{i + 1}", "label": "call"} for i in range(n - 1)]}
    def rules(spec):
        return [i["rule"] for i in api.analyze(spec)[1]]

    assert "canvas-aspect" in rules(column(8))
    assert "canvas-aspect" not in rules(column(3))


def test_aspect_limit_is_three_and_a_half_to_one():
    def rules(w, h):
        spec = {"size": [w, h], "nodes": [{"id": "a", "icon": "azure:app-services", "pos": [1, 1]}]}
        return [i["rule"] for i in api.analyze(spec)[1]]

    assert "canvas-aspect" not in rules(3500, 1000)
    assert "canvas-aspect" in rules(3501, 1000)
    assert "canvas-aspect" not in rules(1000, 3500)
    assert "canvas-aspect" in rules(1000, 3501)


def test_aspect_rule_survives_a_zero_height_canvas():
    _, issues = api.analyze({"padding": -11, "nodes": [{"id": "a", "style": "dot"}]})
    assert "canvas-aspect" not in [i["rule"] for i in issues]


def test_examples_are_not_flagged_for_aspect(rendered):
    for name, (_, r) in rendered.items():
        assert [i for i in r.issues if i["rule"] == "canvas-aspect"] == [], name


def test_yaml_samples_in_the_docs_pass_check():
    """The spec samples in the docs are what a model copies first; each must render with no issue."""
    docs = [SKILL / "references" / "spec.md", SKILL.parent.parent / "README.md", SKILL.parent.parent / "README_en.md"]
    blocks = [(d.name, b) for d in docs for b in re.findall(r"```yaml\n(.*?)```", d.read_text(encoding="utf-8"), re.S)]
    assert blocks
    for name, b in blocks:
        _, issues = api.analyze(yaml.safe_load(b))
        assert issues == [], (name, b[:40], [i["rule"] for i in issues])
