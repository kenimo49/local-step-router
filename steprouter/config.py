"""Load the routing config (examples/routing.yaml)."""
from __future__ import annotations

from pathlib import Path

import yaml


def load(path: str | Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)
