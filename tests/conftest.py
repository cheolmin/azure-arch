import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "azure-arch"
sys.path.insert(0, str(SKILL / "engine"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from azure_arch import api  # noqa: E402

EXAMPLES = sorted((SKILL / "examples").glob("*.yaml"))


@pytest.fixture(scope="session")
def rendered(tmp_path_factory):
    """name -> (spec path, Result) for every example, rendered once."""
    out = tmp_path_factory.mktemp("out")
    return {p.stem: (p, api.render(p, out / p.stem)) for p in EXAMPLES}
