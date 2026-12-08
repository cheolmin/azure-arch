"""Bad specs end in one `error:` line and exit code 2 from the CLI, and a SpecError from api.render."""
import pytest
import yaml
from azure_arch import api
from azure_arch.spec import SpecError

from test_spec_behaviour import cli, write

A, B = {"id": "a", "pos": [1, 1]}, {"id": "b", "pos": [2, 1]}

BAD = {
    "pos-zero": ({"nodes": [{"id": "a", "pos": [1, 0]}, B]}, ["'a'", "pos"]),
    "pos-origin": ({"nodes": [{"id": "a", "pos": [0, 0]}, B]}, ["'a'", "pos"]),
    "pos-negative": ({"nodes": [{"id": "a", "pos": [-1, 1]}]}, ["'a'", "pos"]),
    "pos-short": ({"nodes": [{"id": "a", "pos": [1]}]}, ["'a'", "pos"]),
    "no-nodes": ({"nodes": []}, ["nodes"]),
    "self-edge": ({"nodes": [A], "edges": [{"from": "a", "to": "a", "label": "x"}]}, ["a -> a"]),
    "empty-group-edge": ({"groups": [{"id": "g"}], "nodes": [A], "edges": [{"from": "a", "to": "g", "label": "x"}]},
                         ["'g'", "no nodes"]),
    "id-0": ({"nodes": [{"id": "0", "pos": [1, 1]}, B]}, ["id '0'"]),
    "id-1": ({"nodes": [{"id": "1", "pos": [1, 1]}, B]}, ["id '1'"]),
    "id-arrow": ({"nodes": [A, B, {"id": "a->b", "pos": [3, 1]}]}, ["id 'a->b'"]),
    "id-colon": ({"nodes": [A, {"id": "b:label", "pos": [2, 1]}]}, ["id 'b:label'"]),
    "group-id-1": ({"groups": [{"id": "1"}], "nodes": [{"id": "a", "group": "1"}]}, ["group id '1'"]),
    "size-huge": ({"size": [1e9, 1e9], "nodes": [A]}, ["size", "20000"]),
}


@pytest.mark.parametrize("case", sorted(BAD))
def test_bad_spec_is_one_line_error(tmp_path, case):
    spec, names = BAD[case]
    p = write(tmp_path, spec)
    for res in (cli("render", p, "-o", tmp_path / "x"), cli("check", p)):
        assert res.returncode == 2, (res.returncode, res.stderr)
        assert "Traceback" not in res.stderr
        line = res.stderr.strip()
        assert line.startswith("error: ") and "\n" not in line, line
        for n in names:
            assert n in line, (n, line)
    assert not (tmp_path / "x.drawio.png").exists()
    with pytest.raises(SpecError):
        api.render(spec, tmp_path / "api")


def test_png_larger_than_the_cap_is_refused(tmp_path):
    p = write(tmp_path, {"size": [15000, 400], "nodes": [A]})
    res = cli("render", p, "-o", tmp_path / "x", "--scale", "2")
    assert res.returncode == 2 and "Traceback" not in res.stderr
    assert "--scale" in res.stderr and "20000" in res.stderr


@pytest.mark.parametrize("bad", ["0", "-1", "nan", "inf", "abc"])
def test_non_positive_scale_is_a_one_line_error(tmp_path, bad):
    p = write(tmp_path, {"nodes": [A]})
    res = cli("render", p, "-o", tmp_path / "x", "--scale=" + bad)
    assert res.returncode == 2 and "Traceback" not in res.stderr
    assert res.stderr.strip().splitlines()[-1].startswith("arch.py render: error: argument --scale"), res.stderr
    assert not list(tmp_path.glob("x*"))


def test_good_ids_and_member_groups_still_render(tmp_path):
    spec = {"groups": [{"id": "outer"}, {"id": "inner", "parent": "outer"}],
            "nodes": [{"id": "web-1", "group": "inner", "pos": [1, 1]}, {"id": "db", "pos": [2.5, 1]}],
            "edges": [{"from": "outer", "to": "db", "label": "SQL"}]}
    assert cli("check", write(tmp_path, spec)).returncode == 0


def test_unknown_icon_is_a_check_error_but_still_renders(tmp_path):
    p = write(tmp_path, {"nodes": [{"id": "mystery", "icon": "azure:nope-nothing"}]})
    res = cli("check", p)
    assert res.returncode == 1 and "Traceback" not in res.stderr
    assert "error [icon-missing]" in res.stdout and "'mystery'" in res.stdout and "nope-nothing" in res.stdout
    res = cli("render", p, "-o", tmp_path / "x")
    assert res.returncode == 0 and (tmp_path / "x.drawio.png").exists()
    assert "icon-missing" in res.stdout
    r = api.render(yaml.safe_load(p.read_text(encoding="utf-8")), tmp_path / "api")
    assert [i["ids"] for i in r.errors] == [["mystery"]]
