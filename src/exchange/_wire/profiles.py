# EDWall contributors, Apache-2.0. Adapted for in-package exchange.
"""Exact lookup of the EDWall route vocabulary."""
import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType


@dataclass(frozen=True)
class Profile:
    kind: str
    producer: str
    profile_version: str
    purpose: str
    recipient: str
    description: str
    state: str

    @property
    def key(self):
        return (self.kind, self.producer, self.profile_version, self.purpose)


def load_registry():
    source = Path(__file__).with_name("profiles-0.1.6.json")
    data = json.loads(source.read_bytes())
    profiles = {}
    for row in data["profiles"]:
        profile = Profile(row["kind"], row["producer"], row["profileVersion"],
                          row["purpose"], row["recipient"], row["description"], row["state"])
        if profile.key in profiles:
            raise ValueError("Duplicate profile key in bundled EDWall registry")
        profiles[profile.key] = profile
    for filename in ("e04-0.2.0.json", "e04-0.3.0.json"):
        versioned_e04 = json.loads(source.with_name(filename).read_bytes())
        e04 = Profile("standard", "edwall-standard", versioned_e04["profileVersion"], "E04",
                      versioned_e04["recipient"], "Addressed handover requirements", versioned_e04["state"])
        if e04.key in profiles:
            raise ValueError("Duplicate profile key in bundled EDWall registry")
        profiles[e04.key] = e04
    return data["registryVersion"], MappingProxyType(profiles)


REGISTRY_VERSION, PROFILES = load_registry()


def resolve_profile(kind, producer, profile_version, purpose):
    """Look up exactly one registered route. Return None for an unknown route."""
    return PROFILES.get((kind, producer, profile_version, purpose))
