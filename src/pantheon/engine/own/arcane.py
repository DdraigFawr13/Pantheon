"""Arcane (MF15.S3, D-247). Its rows are in `world/data/affinities/arcane.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own.
"""

from __future__ import annotations

from pantheon.engine.own.parts import Path

RULES: dict[str, Path] = {}
SKILLS: dict[str, Path] = {}
