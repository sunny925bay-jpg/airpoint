from __future__ import annotations

import sys
from pathlib import Path


def resource_path(rel: str) -> Path:
    """Return an absolute path that works both in development and in a PyInstaller bundle.

    In development: relative to the airpoint/ package directory.
    When frozen:    relative to sys._MEIPASS/airpoint/ (where PyInstaller extracts data).
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS) / "airpoint"
    else:
        base = Path(__file__).parent
    return base / rel
