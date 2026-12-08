"""Self-install of the azure-arch runtime into AZURE_ARCH_HOME (default ~/.azure-arch). Standard library only: it
runs before the venv exists. Reuses the icon packs and node packages of an existing ~/.msdeck instead of downloading.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import paths

AZURE_URL = "https://arch-center.azureedge.net/icons/Azure_Public_Service_Icons_V24.zip"
NODE_PKGS = ["elkjs", "@fluentui/svg-icons"]
WIN = os.name == "nt"


def log(msg: str) -> None:
    print(f"[azure-arch setup] {msg}", file=sys.stderr, flush=True)


def _run(cmd, **kw) -> int:
    sys.stderr.flush()
    try:
        out = sys.stderr.fileno()
    except (AttributeError, OSError, ValueError):
        out = subprocess.DEVNULL
    return subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=out, stderr=out, **kw).returncode


def _venv_py() -> Path:
    return paths.VENV / ("Scripts/python.exe" if WIN else "bin/python")


def _venv(force: bool) -> None:
    py = _venv_py()
    stamp = paths.HOME / "requirements.sha"
    import hashlib
    sha = hashlib.sha256(paths.REQUIREMENTS.read_bytes()).hexdigest()
    if py.exists() and not force and stamp.exists() and stamp.read_text() == sha:
        return
    if sys.version_info < (3, 10):
        raise RuntimeError("azure-arch needs Python 3.10+ (found %d.%d)" % sys.version_info[:2])
    if not py.exists():
        log(f"[1/3] Python venv -> {paths.VENV}")
        paths.HOME.mkdir(parents=True, exist_ok=True)
        if _run([sys.executable, "-m", "venv", paths.VENV]):
            raise RuntimeError("could not create the venv")
    log("[2/3] Python packages (pillow, pydantic, PyYAML, resvg_py)")
    if _run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", paths.REQUIREMENTS]):
        raise RuntimeError("pip install failed")
    stamp.write_text(sha)


def _node(force: bool) -> None:
    if paths.node_modules_dir() is not None and not force:
        return
    npm = shutil.which("npm")
    if not npm:
        log("npm not found: layout: auto uses the simple layout, fluent: icons use the small bundled set")
        return
    log("Node packages (elkjs, @fluentui/svg-icons)")
    d = paths.HOME / "node"
    d.mkdir(parents=True, exist_ok=True)
    pkg = d / "package.json"
    if not pkg.exists():
        pkg.write_text('{"name": "azure-arch-runtime", "private": true}\n', encoding="utf-8")
    if _run([npm, "install", "--no-fund", "--no-audit", "--loglevel=error", *NODE_PKGS], cwd=d):
        log("warning: npm install failed; layout: auto uses the simple layout")


def _download(url: str, dst: Path) -> None:
    import urllib.request
    import zipfile
    zp = dst.with_name(dst.name + ".zip")
    tmp = dst.with_name(dst.name + ".tmp")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 azure-arch-setup"})
    with urllib.request.urlopen(req, timeout=180) as r, open(zp, "wb") as f:
        shutil.copyfileobj(r, f)
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(zp) as z:
        z.extractall(tmp)
    zp.unlink()
    tmp.replace(dst)


def _icons(force: bool) -> None:
    if paths.azure_icon_dir() is not None and not force:
        return
    dst = paths.HOME / "assets" / "azure-icons"
    dst.parent.mkdir(parents=True, exist_ok=True)
    log("[3/3] Azure icon pack")
    try:
        _download(AZURE_URL, dst)
    except Exception as e:
        log(f"warning: icon download failed ({e}); retry with: arch.py setup --force")


def ensure(force: bool = False) -> None:
    t0 = time.time()
    _venv(force)
    _node(force)
    _icons(force)
    log(f"ready in {time.time() - t0:.0f}s (home: {paths.HOME})")


def ensure_icons_quiet() -> None:
    """Called on every start inside the venv: download the icon pack once when it is missing."""
    if paths.azure_icon_dir() is None and not os.environ.get("AZURE_ARCH_SKIP_SETUP"):
        try:
            _icons(False)
        except Exception as e:  # never block the engine; `doctor` shows what is missing
            log(f"warning: {e}")
        from . import icons
        icons.reset_caches()
