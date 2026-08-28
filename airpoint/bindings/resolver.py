from __future__ import annotations

from airpoint.bindings.model import Profile
from airpoint.config import Config
from airpoint.platform import get_foreground_exe


class ProfileResolver:
    """Maps the foreground application to the best-matching profile.

    Call resolve() on the main thread; it caches the last exe so repeated
    calls are cheap when the foreground app hasn't changed.
    An override profile (set via set_override) bypasses auto-detection.
    """

    def __init__(self, config: Config) -> None:
        self._config = config
        self._last_exe: str = ""
        self._cached: Profile = config.default_profile
        self._override: Profile | None = None

    # ------------------------------------------------------------------ API

    def set_override(self, profile: Profile | None) -> None:
        """Force a specific profile (None re-enables auto-detect)."""
        self._override = profile

    def resolve(self) -> Profile:
        if self._override is not None:
            return self._override
        try:
            exe = get_foreground_exe()
        except Exception:
            exe = ""
        if exe and exe == self._last_exe:
            return self._cached
        self._last_exe = exe
        self._cached = self._match(exe)
        return self._cached

    # ------------------------------------------------------------------ internals

    def _match(self, exe: str) -> Profile:
        exe_lower = exe.lower()
        for profile in self._config.profiles:
            for pattern in profile.match:
                if pattern.lower() in exe_lower:
                    return profile
        return self._config.default_profile
