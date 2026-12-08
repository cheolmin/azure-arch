"""Setup repairs a broken runtime in AZURE_ARCH_HOME: no network, the icon download is stubbed."""
import shutil
import subprocess
import sys
import zipfile

import pytest
from azure_arch import paths, runtime

from test_spec_behaviour import ARCH


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    req = tmp_path / "requirements.txt"
    req.write_text("# nothing to install\n", encoding="utf-8")
    monkeypatch.setattr(paths, "HOME", h)
    monkeypatch.setattr(paths, "VENV", h / "venv")
    monkeypatch.setattr(paths, "SHARED_HOMES", [h])
    monkeypatch.setattr(paths, "REQUIREMENTS", req)
    return h


def fake_pack(names):
    def fetch(url, zp):
        with zipfile.ZipFile(zp, "w") as z:
            for n in names:
                z.writestr(f"Icons/general/{n}.svg", '<svg xmlns="http://www.w3.org/2000/svg"/>')
    return fetch


def svgs(d):
    return sorted(p.stem for p in d.rglob("*.svg"))


def test_setup_force_replaces_an_existing_icon_pack(home, monkeypatch):
    icons = home / "assets" / "azure-icons"
    (icons / "old").mkdir(parents=True)
    for p in sorted((paths.BUNDLED_FLUENT).glob("*.svg"))[:3]:
        (icons / "old" / p.name).write_bytes(p.read_bytes())
    stale = home / "assets" / "azure-icons.tmp" / "Icons"  # left by an earlier crash
    stale.mkdir(parents=True)
    (stale / "stale.svg").write_text("<svg/>", encoding="utf-8")
    monkeypatch.setattr(runtime, "_fetch_zip", fake_pack(["one", "two"]))
    runtime._icons(True)
    assert svgs(icons) == ["one", "two"]
    runtime._icons(True)  # twice: same end state
    assert svgs(icons) == ["one", "two"]
    assert sorted(p.name for p in (home / "assets").iterdir()) == ["azure-icons"]


def test_failed_icon_download_keeps_the_old_pack(home, monkeypatch):
    icons = home / "assets" / "azure-icons"
    monkeypatch.setattr(runtime, "_fetch_zip", fake_pack(["one"]))
    runtime._icons(True)

    def offline(url, zp):
        zp.write_bytes(b"partial")
        raise OSError("network down")
    monkeypatch.setattr(runtime, "_fetch_zip", offline)
    runtime._icons(True)
    assert svgs(icons) == ["one"]
    assert sorted(p.name for p in (home / "assets").iterdir()) == ["azure-icons"]


def venv_without_pip(home):
    base = getattr(sys, "_base_executable", sys.executable)
    subprocess.run([base, "-m", "venv", "--clear", "--without-pip", str(paths.VENV)], check=True)
    assert not runtime._has_pip(runtime._venv_py())


def test_venv_without_pip_is_rebuilt(home):
    venv_without_pip(home)
    runtime._venv(False)
    assert runtime._has_pip(runtime._venv_py())
    venv_without_pip(home)
    (home / "requirements.sha").write_text(
        __import__("hashlib").sha256(paths.REQUIREMENTS.read_bytes()).hexdigest())
    runtime._venv(True)  # --force on a venv that looks installed
    assert runtime._has_pip(runtime._venv_py())


def test_python_without_ensurepip_gets_one_actionable_line(tmp_path):
    code = ("import runpy, sys; sys.modules['ensurepip'] = None; sys.argv = [sys.argv[1], 'setup', '--force'];"
            "runpy.run_path(sys.argv[0], run_name='__main__')")
    env = {**__import__("os").environ, "AZURE_ARCH_HOME": str(tmp_path / "home")}
    res = subprocess.run([sys.executable, "-c", code, str(ARCH)], capture_output=True, text=True, encoding="utf-8",
                         errors="replace", env=env)
    assert res.returncode != 0
    assert "Traceback" not in res.stderr
    lines = res.stderr.strip().splitlines()
    assert len(lines) == 1 and lines[0].startswith("error: ") and "python3-venv" in lines[0], res.stderr


def test_locked_venv_is_retried_then_reported_as_in_use(home, monkeypatch):
    venv_without_pip(home)
    real, calls = shutil.rmtree, []

    def flaky(p, *a, **k):
        calls.append(p)
        if len(calls) < 3:
            raise PermissionError(5, "locked")
        return real(p, *a, **k)

    monkeypatch.setattr(shutil, "rmtree", flaky)
    runtime._venv(False)
    assert len(calls) >= 3 and runtime._has_pip(runtime._venv_py())
    monkeypatch.setattr(runtime.time, "sleep", lambda s: None)
    monkeypatch.setattr(shutil, "rmtree", lambda *a, **k: (_ for _ in ()).throw(PermissionError(5, "locked")))
    with pytest.raises(RuntimeError) as e:
        runtime._make_venv()
    assert "still in use" in str(e.value) and "python3-venv" not in str(e.value)
