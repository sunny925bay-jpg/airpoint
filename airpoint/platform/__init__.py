from __future__ import annotations

import os
import sys


def get_foreground_exe() -> str:
    """Return the basename of the foreground window's executable, or '' on error."""
    if sys.platform == "win32":
        return _foreground_exe_win()
    if sys.platform == "darwin":
        return _foreground_exe_mac()
    return _foreground_exe_linux()


# ------------------------------------------------------------------ Windows

def _foreground_exe_win() -> str:
    import ctypes
    import ctypes.wintypes

    user32  = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""

    pid = ctypes.wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h:
        return ""

    try:
        buf  = ctypes.create_unicode_buffer(1024)
        size = ctypes.wintypes.DWORD(1024)
        kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        return os.path.basename(buf.value)
    finally:
        kernel32.CloseHandle(h)


# ------------------------------------------------------------------ macOS

def _foreground_exe_mac() -> str:
    import subprocess
    try:
        r = subprocess.run(
            [
                "osascript", "-e",
                'tell application "System Events" to get name of first process whose frontmost is true',
            ],
            capture_output=True, text=True, timeout=1,
        )
        return r.stdout.strip()
    except Exception:
        return ""


# ------------------------------------------------------------------ Linux

def _foreground_exe_linux() -> str:
    import subprocess
    try:
        pid_str = subprocess.run(
            ["xdotool", "getactivewindow", "getwindowpid"],
            capture_output=True, text=True, timeout=1,
        ).stdout.strip()
        if not pid_str:
            return ""
        with open(f"/proc/{pid_str}/comm") as f:
            return f.read().strip()
    except Exception:
        return ""
