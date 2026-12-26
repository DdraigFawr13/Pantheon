"""What a file of this folder may hold: rows for the tables the cards are written from.

`path_cards`, `own_lines`, `story_text` and `skill_cards` take these in as they load, so a file here imports
those only inside a function or for type checking.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.engine.state import Foe, GameState
    from pantheon.engine.timeline import Simulation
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
    # `fight_cards.py`: what an order given with a move does, with the copy of the fight changed so that the
    # rest of the card knows of it (None: not an order of this affinity). `marks`: what `own.foe_marks` puts
    # on a foe.
    chosen: Callable[[Simulation, str], Sequence[str] | None] | None = None
    asked: Callable[[GameState, Foe, str], str | None] | None = (
        None  # The same for what is chosen after a roll.
    )
    marks: dict[str, tuple[str, str]] = field(default_factory=dict)
