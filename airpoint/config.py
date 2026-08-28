from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from airpoint.bindings.model import Binding, Profile

SCHEMA_VERSION = 2
APP_NAME = "AirPoint"


def _config_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA", str(Path.home()))
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


CONFIG_DIR = _config_dir()
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass
class Settings:
    engage_mode: str = "pose_gated"
    kill_hotkey: str = "ctrl+alt+shift+space"
    show_hud: bool = False
    start_on_login: bool = False
    camera_index: int = 0
    target_fps: int = 60
    smoothing_min_cutoff: float = 1.5
    smoothing_beta: float = 0.15
    active_region_x_min: float = 0.18
    active_region_x_max: float = 0.82
    active_region_y_min: float = 0.16
    active_region_y_max: float = 0.78
    pinch_engage_ratio: float = 0.34
    pinch_release_ratio: float = 0.45
    has_seen_onboarding: bool = False


def _default_profile() -> Profile:
    return Profile(name="Default", match=[], bindings=[])


@dataclass
class Config:
    settings: Settings = field(default_factory=Settings)
    profiles: list[Profile] = field(default_factory=list)
    default_profile: Profile = field(default_factory=_default_profile)

    def save(self, path: Path = CONFIG_FILE) -> None:
        data = {
            "schema_version": SCHEMA_VERSION,
            "settings": asdict(self.settings),
            "default_profile": asdict(self.default_profile),
            "profiles": [asdict(p) for p in self.profiles],
        }
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = CONFIG_FILE) -> Config:
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            data = _migrate(data)
            known = Settings.__dataclass_fields__
            settings = Settings(**{k: v for k, v in data.get("settings", {}).items() if k in known})
            raw_dp = data.get("default_profile", {})
            default_profile = Profile(
                name=raw_dp.get("name", "Default"),
                match=raw_dp.get("match", []),
                bindings=[Binding(**b) for b in raw_dp.get("bindings", [])],
            )
            profiles = [
                Profile(
                    name=p.get("name", ""),
                    match=p.get("match", []),
                    bindings=[Binding(**b) for b in p.get("bindings", [])],
                )
                for p in data.get("profiles", [])
            ]
            return cls(settings=settings, profiles=profiles, default_profile=default_profile)
        except Exception:
            return cls()


def _migrate(data: dict) -> dict:
    version = data.get("schema_version", 1)
    if version < 2:
        # Reset smoothing and fps to new responsive defaults
        s = data.setdefault("settings", {})
        s["target_fps"]            = 60
        s["smoothing_min_cutoff"]  = 1.5
        s["smoothing_beta"]        = 0.15
        # Migrate PEACE scroll_up → velocity scroll in default profile
        dp = data.get("default_profile", {})
        for b in dp.get("bindings", []):
            if b.get("gesture") == "PEACE" and b.get("action") == "scroll_up":
                b["action"] = "scroll"
        # Add THUMBS_UP → stop_scroll if not already bound
        existing = {b.get("gesture") for b in dp.get("bindings", [])}
        if "THUMBS_UP" not in existing:
            dp.setdefault("bindings", []).append(
                {"gesture": "THUMBS_UP", "action": "stop_scroll", "params": {}, "enabled": True}
            )
        data["schema_version"] = 2
    return data
