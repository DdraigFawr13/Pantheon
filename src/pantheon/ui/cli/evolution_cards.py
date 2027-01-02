"""The Level 10 evolutions of a character with affinities, as the player reads them (MF23.S6, D-327): the two
picks, the choice of one of four, its stat, and the card on the Character page. The words of each one are
canon data (`world/data/skill_evolutions.yaml`); this module only says them (GAME-02)."""

from __future__ import annotations

from typing import Any

from pantheon.engine import evolutions, quiet
from pantheon.engine.state import EvolvedSkill, GameState
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import Card, card, count, listed, plain
from pantheon.ui.cli.words import STAT_WORDS
from pantheon.world.schemas import GameData, SkillEvolution

PICK, CHOOSE, STAT = KINDS = ("evolution_pick", "skill_evolution", "evolution_stat")
COMMANDS = {PICK: evolutions.pick, CHOOSE: evolutions.choose, STAT: evolutions.choose_stat}
NUMBER = {1: "one", 2: "two", 3: "three", 4: "four"}


def _named(state: GameState, data: GameData, skills: tuple[str, ...] | list[str]) -> str:
    rows = [(i, skill_data(state, data, i)) for i in skills]
    return listed([s.name if s is not None else i for i, s in rows])


def _trial(data: GameData) -> str:
    assert data.skill_evolutions is not None
    return f"Level {10 * (data.skill_evolutions.from_tier - 1)} Trial"


def _pick_group(state: GameState, data: GameData) -> dict[str, Any] | None:
    if not (able := evolutions.to_pick(state, data)):
        return None
    first = not state.evolution_picks
    gives = (
        "Two of the evolutions you can choose from are for it, and one joins it to the second skill you pick."
        if first
        else "One of the evolutions you can choose from is for it, and one joins it to the first skill."
    )
    options = []
    for skill in able:
        uses = count(state.skill_clean_uses.get(skill, 0), "successful use")
        about = card(gives, ["You can't change this pick later."])
        options.append({"id": skill, "name": _named(state, data, [skill]), "detail": uses, "about": about})
    place = "first" if first else "second"
    title = f"After the {_trial(data)} one of your skills evolves: pick the {place} skill it may be"
    return {"kind": PICK, "title": title, "options": options}


def _choose_group(state: GameState, data: GameData) -> dict[str, Any] | None:
    if not evolutions.is_open(state, data):
        return None
    options = [
        {
            "id": p.row.id,
            "name": p.row.name,
            "detail": _named(state, data, p.skills),
            "about": _card(p.row, _bonus(state, data, p.row)),
        }
        for p in evolutions.places(state, data)
        if p.row is not None
    ]
    title = f"Choose how your skills evolve: one of {NUMBER[len(options)]}, yours for good"
    return {"kind": CHOOSE, "title": title, "options": options}


def _card(row: SkillEvolution, *more: str) -> Card:
    lead, *does = evolutions.sentences(row)
    return card(lead, [*does, *more])


def _bonus(state: GameState, data: GameData, row: SkillEvolution) -> str:
    assert data.skill_evolutions is not None
    able = [s.capitalize() for s in evolutions.stats(state, data, row.skills)]
    return f"{listed(able, 'or')} goes up by {data.skill_evolutions.bonus}."


def _stat_group(state: GameState, data: GameData) -> dict[str, Any] | None:
    waits, able = evolutions.unplaced(state), evolutions.stat_options(state, data)
    if waits is None or not able or data.skill_evolutions is None:
        return None
    name, bonus = _name(data, waits), data.skill_evolutions.bonus
    options = [
        {"id": s, "name": s.capitalize(), "detail": f"now {state.stats[s]}", "blurb": STAT_WORDS[s]}
        for s in able
    ]
    return {"kind": STAT, "title": f"{name}: choose the stat that goes up by {bonus}", "options": options}


def groups(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """What can be chosen now, for the page. None of it holds up a move."""
    found = (_pick_group(state, data), _stat_group(state, data), _choose_group(state, data))
    return [{"count": 1, **g, "waits": True} for g in found if g is not None]


def waiting_lines(state: GameState, data: GameData) -> list[str]:
    """The same in a line each, for a terminal."""
    found = []
    for g in groups(state, data):
        able = []
        for o in g["options"]:
            told = (
                f": {plain(' '.join([o['about']['lead'], *o['about']['does']]))}"
                if g["kind"] == CHOOSE
                else ""
            )
            able.append(f"{o['id']} ({o['name']}{told})")
        named = "; ".join(able)
        found.append(f"{g['title']}: {named} (`session choose {g['kind']} <id>`, between any two turns)")
    return found


# The card on the Character page -----------------------------------------------------------------------------


def _name(data: GameData, evolved: EvolvedSkill) -> str:
    row = evolutions.row_of(data, evolved.id)
    return row.name if row is not None else evolved.id


def page(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The picks and what they may become, as soon as each is written, and the line that says what it waits
    for; then the one that was chosen. None before the picks."""
    if state.skill_evolutions:
        rows = [(e, evolutions.row_of(data, e.id)) for e in state.skill_evolutions]
        return {
            "title": "Evolution" if len(rows) == 1 else "Evolutions",
            "line": "",
            "rows": [
                {"name": r.name, "of": _named(state, data, e.skills), "about": _card(r)}
                for e, r in rows
                if r is not None
            ],
        }
    found = evolutions.places(state, data)
    if not found:
        return None
    return {
        "title": "What your skills may become",
        "line": _line(state, data, found),
        "rows": [
            {"name": p.row.name, "of": _named(state, data, p.skills), "about": _card(p.row)}
            if p.row is not None
            else {"name": "Still being written", "of": _named(state, data, p.skills)}
            for p in found
        ],
    }


def _line(state: GameState, data: GameData, found: list[evolutions.Place]) -> str:
    assert data.skill_evolutions is not None
    passed = state.tier >= data.skill_evolutions.from_tier
    if evolutions.to_pick(state, data):
        return "Pick the second skill too."
    if left := len(evolutions.missing(state, data)):
        are = "is" if left == 1 else "are"
        when = "You choose once all of them are written" + ("." if passed else f", after the {_trial(data)}.")
        return f"{NUMBER[left].capitalize()} of these {are} still being written. {when}"
    if not passed:
        return f"You choose one of these {NUMBER[len(found)]} after the {_trial(data)}, for good."
    if quiet.danger(state):
        return "You can choose one of these once the danger is over."
    return "You can choose one of these now, for good."


def names(state: GameState, data: GameData, skill_id: str) -> list[str]:
    """What stands beside a skill's name in a list: the evolutions it has."""
    return [e.name for e in evolutions.of_skill(state, data, skill_id)]


def lines(state: GameState, data: GameData, skill_id: str) -> list[str]:
    """One line for each, on the skill's own card. A joined one says whom it joins."""
    found = []
    for row in evolutions.of_skill(state, data, skill_id):
        others = [s for s in row.skills if s != skill_id]
        joins = f", with {_named(state, data, others)}" if others else ""
        found.append(f"{row.name} (evolution{joins}): {evolutions.text(row)}")
    return found
