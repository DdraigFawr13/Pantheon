"""The clever moves noted on a skill's card (MF19.S3b, D-265; mock-up `mockups/weapon-and-moves.html`). The
engine notes them in `engine/clever_moves.py`; here they get their words. A skill with none says nothing, as
that would hint that there is something to find."""

from __future__ import annotations

from typing import Any

from pantheon.engine import rare
from pantheon.engine.clever_moves import YOURS, Move, Pair, Trick
from pantheon.engine.state import GameState
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import count
from pantheon.ui.cli.weapon_cards import inside, spot_words
from pantheon.world.schemas import GameData

_ARTICLES = ("the ", "a ", "an ")


def _skill(state: GameState, data: GameData, skill_id: str) -> str:
    found = skill_data(state, data, skill_id) or rare.row(data, skill_id)
    return found.name if found is not None else skill_id.replace("_", " ").capitalize()


def _foe(name: str) -> str:
    """A foe inside a sentence: "Toll Hound", but "the mill robber"."""
    return f"the {name}" if name[:1].islower() and not name.startswith(_ARTICLES) else inside(name)


def _start(words: str) -> str:
    return words[:1].upper() + words[1:]


def _condition(data: GameData, condition: str) -> str:
    known = data.condition_of(condition)
    name = known.name if known is not None else condition.replace("_", " ")
    return name if " " in name else name.capitalize()


def _pair(state: GameState, data: GameData, first: str, pair: Pair) -> str:
    """ "Toll Hound was Held, so it lost 130 HP instead of 65." """
    on = _start(_foe(pair.on))
    if not pair.on:
        why = f"The ground was {pair.ground}"
    elif pair.mark:
        why = f"{on} was {_condition(data, pair.mark)}"
    else:
        why = f"{on} had the mark of {_skill(state, data, first)}"
    foe = "it" if pair.foe == pair.on else _foe(pair.foe)
    if pair.leaves:
        return f"{why}, so {foe} was left {_condition(data, pair.leaves)} too."
    if not pair.foe:
        return f"{why}, so you got back {pair.hp} HP instead of {pair.without or 'none'}."
    return f"{why}, so {foe} lost {pair.hp} HP instead of {pair.without or 'none'}."


def _with(trick: Trick) -> str:
    """What a trick was done with."""
    if trick.before:
        return "used before the fight"
    if not trick.thing:
        return "the skill alone"
    owner = "the" if not trick.whose else "your" if trick.whose == YOURS else f"{_foe(trick.whose)}'s"
    return f"{owner} {trick.thing}"


def _trick(data: GameData, trick: Trick) -> str:
    """ "Mud Boar was knocked down." """
    rows = data.fight_tricks.results if data.fight_tricks is not None else {}
    done = [rows[r] for r in (trick.result, trick.then) if r in rows]
    on_foe = " and ".join(r.was for r in done if r.on_foe)
    said = [f"{_start(_foe(trick.foe)) if trick.foe else 'A foe'} {on_foe}."] if on_foe else []
    said += [f"The ground turned {g}." for g in trick.grounds]
    said += [r.was for r in done if not r.on_foe and not (r.name == "the ground" and trick.grounds)]
    return " ".join(said)


def _when(state: GameState, data: GameData, move: Move) -> str:
    when = spot_words(state, data, move.spot)
    return when if move.times == 1 else f"Done {move.times} times, last on {when}"


def _note(state: GameState, data: GameData, move: Move, skill: str) -> list[str]:
    """What was done, what came of it, and when and where, as the card of this skill tells it."""
    if move.trick is not None:
        head, what = f"Trick: {_with(move.trick)}", _trick(data, move.trick)
    else:
        assert move.pair is not None
        first, then = move.skills
        other = (
            f"After {_skill(state, data, first)}" if skill == then else f"Then {_skill(state, data, then)}"
        )
        head, what = other, _pair(state, data, first, move.pair)
    return [head, what, _when(state, data, move)]


def noted(state: GameState, data: GameData, skill: str) -> dict[str, Any]:
    """The card's part "What you did with it", newest first; nothing for a skill without a note."""
    notes = [_note(state, data, m, skill) for m in state.moves if skill in m.skills]
    if not notes:
        return {}
    short = f"{count(len(notes), 'clever move')} noted"
    return {"past": {"id": skill, "title": "What you did with it", "short": short, "notes": notes}}


def loose(state: GameState, data: GameData) -> list[list[str]]:
    """The tricks that used no skill, so that no card has them."""
    return [_note(state, data, m, "") for m in state.moves if not m.skills]
