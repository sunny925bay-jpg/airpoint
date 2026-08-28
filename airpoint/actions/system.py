from __future__ import annotations

import os
import subprocess
import sys


def launch_app(path: str) -> None:
    path = path.strip()
    if not path:
        return
    try:
        if sys.platform == "win32":
            os.startfile(path)
        else:
            subprocess.Popen([path])
    except Exception:
        pass


def set_state(state_name: str, state_machine) -> None:
    if not state_machine or not state_name:
        return
    try:
        from airpoint.core.state import AppState
        state = AppState[state_name.upper()]
        state_machine.transition(state)
    except (KeyError, Exception):
        pass
