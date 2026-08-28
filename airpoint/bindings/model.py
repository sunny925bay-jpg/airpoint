from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Binding:
    gesture: str
    action: str
    params: dict = field(default_factory=dict)
    enabled: bool = True


@dataclass
class Profile:
    name: str
    match: list[str] = field(default_factory=list)
    bindings: list[Binding] = field(default_factory=list)
