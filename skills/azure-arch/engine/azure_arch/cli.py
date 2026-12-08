"""Command line: render, check, icons, doctor."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import __version__, icons, paths, text
from . import api as render_mod
from .spec import SpecError


def _print_report(res, spec_name: str) -> None:
    for w in res.warnings:
        print(f"warning: {w}")
    for i in res.issues:
        fix = f"  fix: {i['fix']}" if i.get("fix") else ""
        print(f"{i['severity']} [{i['rule']}] {i['message']}{fix}")


def _spec_error(e: SpecError) -> int:
    print("error: " + " ".join(str(e).split()), file=sys.stderr)
    return 2


def cmd_render(a) -> int:
    base = Path(a.output) if a.output else Path(a.spec).with_suffix("")
    if a.output and base.suffix.lower() in (".png", ".svg", ".drawio"):
        base = base.with_suffix("")
        if base.suffix.lower() == ".drawio":
            base = base.with_suffix("")
    fmt = ("svg",) if a.svg_only else ("png", "svg")
    try:
        res = render_mod.render(a.spec, base, fmt=fmt, scale=a.scale, theme=a.theme, drawio=not a.no_drawio)
    except SpecError as e:
        return _spec_error(e)
    _print_report(res, a.spec)
    for p in (res.png, res.svg, res.drawio):
        if p:
            print(f"wrote {p}")
    return 0


def cmd_check(a) -> int:
    try:
        cv, issues = render_mod.analyze(a.spec)
    except SpecError as e:
        return _spec_error(e)
    for w in cv.warnings:
        print(f"warning: {w}")
    for i in issues:
        fix = f"  fix: {i['fix']}" if i.get("fix") else ""
        print(f"{i['severity']} [{i['rule']}] {i['message']}{fix}")
    errs = [i for i in issues if i["severity"] == "error"]
    print(f"{len(errs)} error(s), {len(issues) - len(errs)} other issue(s), {len(cv.warnings)} warning(s)")
    return 1 if errs else 0


def cmd_icons(a) -> int:
    if not icons.have_azure_icons():
        print("warning: the Azure icon pack is not installed; run: arch.py setup", file=sys.stderr)
    hits = icons.search(" ".join(a.query), a.limit)
    if not hits:
        print("no icon found")
        return 1
    for h in hits:
        name = icons.service_name(h) if h.startswith("azure:") else ""
        print(f"{h}\t{name}" if name else h)
    return 0


def cmd_doctor(a) -> int:
    import importlib.util
    ok = True

    def row(name, good, detail=""):
        nonlocal ok
        ok &= bool(good)
        print(f"{'ok  ' if good else 'FAIL'} {name}{': ' + detail if detail else ''}")
    row("azure-arch", True, __version__)
    for mod in ("PIL", "pydantic", "yaml", "resvg_py"):
        row(f"python package {mod}", importlib.util.find_spec(mod) is not None)
    d = paths.azure_icon_dir()
    row("Azure icon pack", d is not None, str(d) if d else "run: arch.py setup")
    row("Azure icons indexed", icons.have_azure_icons(), f"{len(icons._azure_index())} icons")
    nm = paths.node_modules_dir()
    row("elkjs (layout: auto)", nm is not None and shutil.which("node") is not None,
        str(nm) if nm else "optional; layout: grid does not need it")
    row("fluent icons", True, ", ".join(str(p) for p in paths.fluent_dirs() if p.exists()))
    for k, f in text.fonts_status().items():
        row(f"font {k}", f is not None, f or "fallback metrics")
    print("ready" if ok else "not ready")
    return 0 if ok else 1


def run(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arch.py", description="Draw Azure architecture diagrams from a YAML spec.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="spec.yaml -> png + svg + drawio")
    r.add_argument("spec")
    r.add_argument("-o", "--output", help="output path prefix, e.g. out/web (no extension)")
    r.add_argument("--theme", choices=["light", "dark"], help="override the spec's theme")
    r.add_argument("--scale", type=float, default=2.0, help="PNG scale (default 2)")
    r.add_argument("--no-drawio", action="store_true", help="plain png/svg without the embedded draw.io data")
    r.add_argument("--svg-only", action="store_true", help="skip the PNG")
    r.add_argument("--svg", action="store_true", help=argparse.SUPPRESS)  # svg is always written
    r.set_defaults(fn=cmd_render)
    c = sub.add_parser("check", help="lint the layout geometry")
    c.add_argument("spec")
    c.set_defaults(fn=cmd_check)
    i = sub.add_parser("icons", help="find icon names")
    i.add_argument("query", nargs="+")
    i.add_argument("--limit", type=int, default=15)
    i.set_defaults(fn=cmd_icons)
    dd = sub.add_parser("doctor", help="show what is installed")
    dd.set_defaults(fn=cmd_doctor)
    a = ap.parse_args(argv)
    return a.fn(a)
