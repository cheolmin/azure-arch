"""Filesystem locations: the per-user runtime home and where icon packs and node packages live."""
from __future__ import annotations

import os
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
ENGINE_DIR = PKG_DIR.parent
SKILL_DIR = ENGINE_DIR.parent
ELK_JS = ENGINE_DIR / "elk_layout.js"
BUNDLED_FLUENT = ENGINE_DIR / "assets" / "fluent"
REQUIREMENTS = ENGINE_DIR / "requirements.txt"

HOME = Path(os.environ.get("AZURE_ARCH_HOME") or Path.home() / ".azure-arch")
# A machine that already ran msdeck has the same icon packs and node packages: reuse them, never download twice.
SHARED_HOMES = [HOME] + ([] if os.environ.get("AZURE_ARCH_HOME") else [Path.home() / ".msdeck"])
VENV = HOME / "venv"


def _first(paths: list[Path]) -> Path | None:
    return next((p for p in paths if p.exists()), None)


def azure_icon_dir() -> Path | None:
    return _first([h / "assets" / "azure-icons" for h in SHARED_HOMES])


def fluent_dirs() -> list[Path]:
    cands = [h / "node" / "node_modules" / "@fluentui" / "svg-icons" / "icons" for h in SHARED_HOMES]
    return [p for p in cands if p.exists()] + [BUNDLED_FLUENT]


def node_modules_dir() -> Path | None:
    return _first([h / "node" / "node_modules" for h in SHARED_HOMES if (h / "node" / "node_modules" / "elkjs").exists()])
