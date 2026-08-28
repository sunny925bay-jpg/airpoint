from __future__ import annotations

import copy

from airpoint.bindings.model import Binding, Profile
from airpoint.bindings.presets import ALL_PRESETS, fresh_copy
from airpoint.config import Config


class BindingStore:
    """CRUD for profiles; delegates persistence to Config.save()."""

    def __init__(self, config: Config) -> None:
        self._config = config
        # Seed with presets on first run (empty profiles list)
        if not self._config.profiles and not self._config.default_profile.bindings:
            from airpoint.bindings.presets import DEFAULT
            self._config.default_profile = fresh_copy(DEFAULT)
            for p in ALL_PRESETS[1:]:  # skip Default, it's the default_profile
                self._config.profiles.append(fresh_copy(p))

    # ------------------------------------------------------------------ read

    @property
    def all_profiles(self) -> list[Profile]:
        """Default profile first, then extra profiles."""
        return [self._config.default_profile] + self._config.profiles

    def profile_by_name(self, name: str) -> Profile | None:
        return next((p for p in self.all_profiles if p.name == name), None)

    # ------------------------------------------------------------------ write

    def add_profile(self, name: str = "New Profile") -> Profile:
        p = Profile(name=name)
        self._config.profiles.append(p)
        return p

    def duplicate_profile(self, profile: Profile) -> Profile:
        p = copy.deepcopy(profile)
        p.name = f"{profile.name} Copy"
        self._config.profiles.append(p)
        return p

    def delete_profile(self, profile: Profile) -> None:
        if profile is self._config.default_profile:
            return  # default profile is permanent
        try:
            self._config.profiles.remove(profile)
        except ValueError:
            pass

    def reset_to_preset(self, profile: Profile) -> Profile:
        from airpoint.bindings.presets import preset_for
        preset = preset_for(profile.name)
        if preset is None:
            profile.bindings.clear()
            return profile
        fresh = fresh_copy(preset)
        if profile is self._config.default_profile:
            self._config.default_profile.bindings = fresh.bindings
        else:
            profile.bindings = fresh.bindings
        return profile

    # ------------------------------------------------------------------ validation

    def conflicts(self, profile: Profile) -> set[str]:
        """Gesture names bound more than once in this profile."""
        seen: set[str] = set()
        dupes: set[str] = set()
        for b in profile.bindings:
            if b.gesture in seen:
                dupes.add(b.gesture)
            seen.add(b.gesture)
        return dupes

    def save(self) -> None:
        self._config.save()
