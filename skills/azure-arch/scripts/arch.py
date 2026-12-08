#!/usr/bin/env python3
"""azure-arch CLI: render | check | icons | setup | doctor.

Runs from any folder. It finds the engine next to this script and re-runs itself inside ~/.azure-arch/venv when the
Python packages (pillow, pydantic, PyYAML, resvg_py) are missing; `setup` creates that venv and the icon packs.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
ENGINE = SKILL / "engine"
HOME = Path(os.environ.get("AZURE_ARCH_HOME") or Path.home() / ".azure-arch")
VENV_PY = HOME / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
NEEDED = ("PIL", "pydantic", "yaml", "resvg_py")


def _have_deps() -> bool:
    import importlib.util
    return all(importlib.util.find_spec(m) is not None for m in NEEDED)


def _reexec(argv: list[str]) -> None:
    if os.environ.get("AZURE_ARCH_REEXEC"):
        sys.exit("azure-arch: the Python packages are missing even inside the venv; run: python arch.py setup --force")
    if not VENV_PY.exists():
        print("azure-arch: first run, installing the runtime (a few minutes, once)...", file=sys.stderr, flush=True)
        _run_setup(False)
    env = dict(os.environ, AZURE_ARCH_REEXEC="1")
    sys.exit(subprocess.call([str(VENV_PY), str(Path(__file__).resolve()), *argv], env=env))


def _run_setup(force: bool) -> None:
    sys.path.insert(0, str(ENGINE))
    from azure_arch import runtime  # stdlib only
    try:
        runtime.ensure(force)
    except RuntimeError as e:
        sys.exit(f"error: {e}")


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd in ("", "-h", "--help", "help"):
        print(__doc__)
        print("usage:\n  arch.py render <spec.yaml> -o out/name [--theme light|dark] [--scale 2] [--no-drawio] [--svg-only]\n"
              "  arch.py check <spec.yaml>\n  arch.py icons <query>\n  arch.py setup [--force]\n  arch.py doctor")
        return 0
    if cmd == "setup":
        _run_setup("--force" in argv)
        return 0
    if not _have_deps():
        _reexec(argv)
    sys.path.insert(0, str(ENGINE))
    from azure_arch import runtime
    runtime.ensure_icons_quiet()
    from azure_arch import cli
    return cli.run(argv)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Korean paths and labels must not break on a legacy console code page
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main(sys.argv[1:]))
