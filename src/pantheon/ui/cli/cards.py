"""The card that explains one rule of the game to the player (D-211, docs/specs/ability-text.md).

A card is plain data, drawn by the Table page: a lead, bullets, what the roll decides, and rows of facts. A
word the player may not know is written `[[id|words shown]]`; the page draws it as a button that opens its
meaning from `glossary.py`. Text is marked by whoever writes it, never searched for words afterwards.
Nothing here decides a rule (GAME-02): the writers read every number from the engine's data and state.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData

type Card = dict[str, Any]

LINK = re.compile(r"\[\[([a-z0-9_]+)\|([^\[\]|]+)\]\]")
_HOLDERS = (dict, list, tuple)  # What screen data may keep more data in; it is what becomes JSON.
OUTCOME_NAMES = {  # Best to worst.
    "triumph": "Triumph",
    "success": "Success",
    "success_at_cost": "Success at a cost",
    "failure": "Failure",
}
MOVE_COST = "In a fight. It uses your move for the [[turn|turn]]."


def plain(text: str) -> str:
    """The text without its marks: the words as they are read."""
    return LINK.sub(r"\2", text)


def chances(n: int) -> str:
    """A bonus or a penalty to a roll, as players read it."""
    return f"{abs(n)} {'more' if n >= 0 else 'fewer'} chances in 100 to succeed"


def hp(state: GameState, percent: int) -> int:
    """HP for a percent of the character's full HP, rounded up as the engine rounds it: what they heal, pay or
    are shielded by. For a foe's blow, or what cuts one, it is `blow_hp`."""
    return math.ceil(state.max_hp * percent / 100)


def blow_hp(state: GameState, data: GameData, points: int) -> int:
    """HP for the points of a foe's blow, or of what cuts one (D-222): the same at every level of a tier."""
    return data.combat.blow_cost(state.tier, points)


def count(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def listed(items: Sequence[str], word: str = "and") -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word} {items[-1]}"


def a(words: str) -> str:
    """The words with "a" or "an" in front."""
    return f"{'an' if plain(words)[0].lower() in 'aeiou' else 'a'} {words}"


def card(
    lead: str,
    does: Sequence[str] = (),
    rolls: tuple[str, Mapping[str, str]] | None = None,
    facts: Sequence[tuple[str, str]] = (),
) -> Card:
    """Build a card. `rolls` is a line and what each of the four results does. The lead is also shown alone,
    so it has no marks. A word is marked once on a card, the first time it is read."""
    seen: set[str] = set()

    def first(text: str) -> str:
        def mark(found: re.Match[str]) -> str:
            if found[1] in seen:
                return found[2]
            seen.add(found[1])
            return found[0]

        return LINK.sub(mark, text).replace(" %", "\u00a0%")

    made: Card = {"lead": plain(lead).replace(" %", "\u00a0%"), "does": [first(line) for line in does]}
    if rolls is not None:
        made["rolls"] = {"say": first(rolls[0]), "rows": [[k, first(v)] for k, v in _merged(rolls[1])]}
    if facts:
        made["facts"] = [[name, first(text)] for name, text in facts]
    return made


def also(made: Card, words: str) -> Card:
    """The card with one more use outside a fight."""
    facts = dict(made.get("facts", []))
    facts["Also"] = " ".join(w for w in (facts.get("Also", ""), words) if w)
    return {**made, "facts": [[name, text] for name, text in facts.items()]}


def _merged(results: Mapping[str, str]) -> list[tuple[str, str]]:
    """The four results from best to worst; neighbours that do the same share a row."""
    if set(results) != set(OUTCOME_NAMES):
        raise ValueError(f"a card that rolls says all of {', '.join(OUTCOME_NAMES)}")
    rows: list[tuple[list[str], str]] = []
    for outcome in OUTCOME_NAMES:
        if rows and rows[-1][1] == results[outcome]:
            rows[-1][0].append(OUTCOME_NAMES[outcome])
        else:
            rows.append(([OUTCOME_NAMES[outcome]], results[outcome]))
    return [(listed(names, "or"), text) for names, text in rows]


def marked(made: Any) -> list[str]:
    """The ids of the words marked in a card, or in any part of one, in the order they are met."""
    if isinstance(made, str):
        return [m[1] for m in LINK.finditer(made)]
    met: dict[str, None] = {}
    _mark_words(made, met)
    return list(met)


def _mark_words(made: Any, met: dict[str, None]) -> None:
    """Adds the ids of the words marked in some part of a card to `met`, each where it is first met."""
    for part in made.values() if isinstance(made, Mapping) else made:
        if not isinstance(part, str):
            _mark_words(part, met)
        elif "[" in part:  # Every mark has one, and most lines have none.
            met.update(dict.fromkeys(m[1] for m in LINK.finditer(part)))


def shown_in(screen: Any) -> list[Card]:
    """Every card in some screen data: what is kept under `about`, at any depth."""
    found: list[Card] = []
    _gather(screen, found)
    return found


def _gather(screen: Any, found: list[Card]) -> None:
    if isinstance(screen, dict):
        if isinstance(about := screen.get("about"), dict):
            found.append(about)
        for key, value in screen.items():
            if key != "about" and isinstance(value, _HOLDERS):
                _gather(value, found)
    elif isinstance(screen, list | tuple):
        for value in screen:
            if isinstance(value, _HOLDERS):
                _gather(value, found)


def as_text(made: Card) -> str:
    """The card as plain lines, for a terminal or a reader who has only the words."""
    lines = [made["lead"], *(f"- {line}" for line in made["does"])]
    if "rolls" in made:
        lines += [made["rolls"]["say"], *(f"    {k}: {v}" for k, v in made["rolls"]["rows"])]
    lines += [f"{k}: {v}" for k, v in made.get("facts", [])]
    return plain("\n".join(line for line in lines if line))
