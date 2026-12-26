"""What a file of this folder may hold: rows for the tables the cards are written from.

`path_cards`, `own_lines`, `story_text` and `skill_cards` take these in as they load, so a file here imports
those only inside a function or for type checking.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.ui.cli.cards import Card
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use


@dataclass(frozen=True)
class Words:
    # `path_cards.py`, by path; `both` by affinity.
    paths: dict[str, Callable[[Of], list[str]]] = field(default_factory=dict)
    leads: dict[str, str] = field(default_factory=dict)
    both: dict[str, Callable[[Of], str]] = field(default_factory=dict)
    # `own_lines.py`, by what an `own` effect does; `by_skill` by skill.
    own: dict[str, Callable[[Use, Active], list[str]]] = field(default_factory=dict)
    purpose: dict[str, str] = field(default_factory=dict)  # `FOR`.
    more_when: dict[str, str] = field(default_factory=dict)
    by_skill: dict[str, list[str]] = field(default_factory=dict)
    stops: frozenset[str] = frozenset()
    without_a_hit: frozenset[str] = frozenset()
    # `story_text.py`, by skill.
    says: dict[str, tuple[str, ...]] = field(default_factory=dict)
    helps: dict[str, str] = field(default_factory=dict)
    # `skill_cards.whole_cards`, by skill.
    written: dict[str, Callable[[Use], Card]] = field(default_factory=dict)
    # `adapted_cards_s9.answer_words`: what an attack that asks after its roll offers, by the choice.
    answers: dict[str, str] = field(default_factory=dict)
