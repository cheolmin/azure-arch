"""azure-arch: draw Azure architecture diagrams (PNG, SVG, draw.io) from a YAML spec."""
__version__ = "0.1.0"


def __getattr__(name):  # lazy: runtime.py (setup) must import without the third-party packages
    if name in ("render", "Result", "analyze"):
        from . import api
        return getattr(api, name)
    raise AttributeError(name)
