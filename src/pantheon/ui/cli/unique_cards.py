"""The unique Talent on the Table page (D-261): its card, and what the holder can say about it in a fight."""

from __future__ import annotations

from typing import Any

from pantheon.engine import talent_ways
from pantheon.engine.state import GameState
from pantheon.engine.unique import hints, kept, parts
from pantheon.ui.cli.cards import Card, card
from pantheon.ui.cli.talent_cards import LIMIT, Held
from pantheon.world.schemas import GameData, UniqueTalents

# What a word is about, for the ones that use something a change has left; a change's own words say it.
_LEFT = {
    "guess": "Guess a foe's next move",
    "plan": "Promise your next two moves",
    "dare": "Dare a foe",
    "feign": "Pretend to use a skill",
    "ember": "Throw an ember",
    "pocket": "Let the caught attack out",
    "door": "Stand in the door",
    "refrain": "Use your last roll again",
    "thorns": "Whom your next healing hurts",
    "visitor": "What your visitor does",
    "current": "Move marks",
    "reflection": "The affinity of your next skill",
    "blaze": "Burn a skill away",
    "memory": "Use the skill you remember",
    "tool": "Use the thing that was made",
    "bargain": "Pay with HP",
    "formula": "Add a second skill",
}


def _said(text: str) -> str:
    return f"{text[0].upper()}{text[1:]}"


def _card(t: Held) -> Card:
    table = t.data.unique_talents
    assert table is not None
    when, then = (str(t.p[part]) for part in ("moment", "change"))
    if t.talent.inventive_formula:
        return card(
            "Cast two different spells together.",
            ["Pay both costs and roll once if needed. Both effects resolve together and can interact."],
            facts=[
                ("Combat", "Once per fight, starting on your first move."),
                ("Outside a fight", "Once every hour, tracked separately."),
            ],
        )
    text = f"When {table.moments[when][1].text}, {table.changes[then][1].text}"
    lead, _, rest = text.partition(". ")
    once = [(LIMIT, "Once in each fight.")] if t.p["once"] else []
    return card(
        f"{lead.rstrip('.')}.",
        [rest] if rest else [],
        facts=[
            *once,
            ("Outside a fight", f"Once a day, you can {table.gift(str(t.p['gift']))}."),
            ("Yours alone", "No other character ever has this Talent."),
        ],
    )


UNIQUE = {kept.KIND: _card}


def _title(table: UniqueTalents, kind: str) -> str:
    if kind in _LEFT:
        return _LEFT[kind]
    row = table.changes[kind][1]
    return f"{row.name}: {row.text}"


def fight_row(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The small button beside the moves, for a holder with something to say: each thing they can choose, with
    the words of every choice. It goes along with the next move and takes no turn."""
    held, table = parts.held(state, data), data.unique_talents
    if held is None or table is None or state.fight is None:
        return None
    able = talent_ways.options(state, data, held)
    if not able:
        return None
    groups: dict[str, list[list[str]]] = {}
    for word, does in able.items():
        groups.setdefault(word.partition(":")[0], []).append([word, _said(does)])
    standing = kept.of(state)
    waits = {*standing.ready} if standing is not None else set()
    return {
        "name": held.label,
        "groups": [
            {"title": _title(table, kind), "waits": kind in waits, "rows": rows}
            for kind, rows in groups.items()
        ],
    }


def now_row(state: GameState, data: GameData) -> dict[str, str] | None:
    """The line for a Talent whose chance is this very turn (D-266)."""
    found = hints.this_turn(state, data)
    return None if found is None else {"name": found[0], "says": found[1]}


def pick(state: GameState, data: GameData, words: str) -> dict[str, str] | None:
    """What the page sent, as `fight_move` takes it; None when it can't be said now."""
    held = parts.held(state, data)
    if (
        held is None
        or state.fight is None
        or not {*words.split()} <= {*talent_ways.options(state, data, held)}
    ):
        return None
    return {held.id: words}
