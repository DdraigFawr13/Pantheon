"""Summoning (MF15.S8, D-247). Its rows are in `world/data/affinities/summoning.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own.
"""

from __future__ import annotations

from pantheon.engine.own.parts import Path

RULES: dict[str, Path] = {}
SKILLS: dict[str, Path] = {}
