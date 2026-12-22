"""The one YAML reader for `world/`: PyYAML's C parser where it is installed, else the pure-Python one.

Every session step is its own process and reads the whole of `world/`, so the parser's speed is a wait the
player sits through on each step. Both parsers build the same safe types.
"""

from __future__ import annotations

from typing import Any

import yaml

_LOADER: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def read_yaml(text: str) -> Any:
    return yaml.load(text, Loader=_LOADER)  # A safe loader either way.
