"""MF7.S5 (D-216; docs/specs/pathfinder.md) has Talents alone: their rules are in
`engine/adapted_talents.py`, and no skill needs one of its own."""

from __future__ import annotations

from pantheon.engine.own.joined import Joined

RULES: dict[str, Joined] = {}  # By skill id.
