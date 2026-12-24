"""What a slice writes for a skill with a rule of its own."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pantheon.ui.cli.skill_cards import Use

type Params = Mapping[str, Any]


@dataclass(frozen=True)
class Hand:
    """The words for one skill. With `when`, they are the whole card. Without it they join the card of the
    skill's form, which says the hits, the blocking and the roll. `also` is a use outside a fight."""

    lead: str
    does: Callable[[Use, Params], list[str]]
    when: str = ""
    rolls: tuple[str, Mapping[str, str]] | None = None
    also: str = ""
