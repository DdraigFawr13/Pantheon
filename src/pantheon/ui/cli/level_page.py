"""The Ledger page a level opens (MF18.S6b, D-256 "S6a"): what went up, what is still to choose, the better
gear on its way and the road to the Trial. The card below the scene opens it, and it stays for as long as a
choice of it waits. The options themselves are the screen's own `choice_groups`; this module only says which
of them belong to the page, and every number is one the engine kept on the level's event (GAME-02)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import affinity, gear, talent_growth, trials
from pantheon.engine.paths import PATH_LEVEL, class_paths
from pantheon.engine.progression import class_skill_levels
from pantheon.engine.state import STATS, GameState, tier_at
from pantheon.engine.talents_held import every
from pantheon.ui.cli import tier_cards
from pantheon.ui.cli.cards import listed
from pantheon.world.schemas import GameData, TalentLevels

type Event = dict[str, Any]

KINDS = ("talent", "talent_growth", "skill", "point")  # In the page's order.
_EACH_POINT = {
    "vigor": "+2 HP",
    "agility": "+2 stamina",
    "intellect": "+2 mana",
    "resolve": "Nerve",
    "presence": "People",
}
_MANY = {2: "two", 3: "three", 4: "four", 5: "five"}
_LISTED = 3  # More XP lines than this are summed up, not listed.
# Reasons that are written as what the player did ("brought down Old Tusk"), so a "You" goes before them.
_YOU_DID = ("brought down ", "settled ", "beat and spared ", "cleared ", "closed ")
_GEAR = {
    "find": (
        "Better gear is on its way",
        "You find it with the next elite you beat or talk down, the next rift floor you clear or the next "
        "bounty you are paid for.",
    ),
    "part": (
        "A rare part is on its way",
        "It comes with the next elite you beat or talk down, the next rift floor you clear or the next "
        "bounty you are paid for. Your trade makes better gear with it.",
    ),
}


def page(
    state: GameState, data: GameData, logged: Sequence[Event], groups: Sequence[dict[str, Any]], now: int
) -> dict[str, Any] | None:
    """The page's data, or None when the character has no level to show. `logged` is the run's whole log and
    `now` the turn on the page: a level of that turn has a page even when nothing is left to choose."""
    if state.level < 2 or state.dead or state.retired:
        return None
    kinds = _open(state, groups)
    ups = _last_levels(logged)
    if not kinds and not (ups and ups[-1]["turn"] >= now):
        return None
    rows = _rows([e["payload"] for e in ups])
    levels = [e["payload"]["level"] for e in ups] if rows else [state.level]
    coming = gear.coming(state, data)
    return {
        "levels": levels,
        "line": _earned(logged, ups) if rows else "Your levels have brought you more to choose.",
        "ups": rows,
        "same": _strike([e["payload"] for e in ups]) if rows else "",
        "gear": list(_GEAR[coming]) if coming else None,
        "kinds": kinds,
        "heads": {k: _head(k, state, data, levels) for k in kinds},
        "cannot_grow": _cannot_grow(state, data, kinds),
        "gives": _EACH_POINT,
        "road": {"title": road_title(state), "rows": road(state, data)},
        "say": tier_cards.last_bar(state),
    }


# The choices ------------------------------------------------------------------------------------------------


def _open(state: GameState, groups: Sequence[dict[str, Any]]) -> list[str]:
    """The kinds of choice that wait and belong to a level. A skill does only for a character with a class: on
    the affinity rules skills come from elsewhere, and their offer keeps its own line."""
    waiting = {g["kind"] for g in groups if g.get("waits")}
    if affinity.on(state):
        waiting.discard("skill")
    if state.talent_first:  # The unique Talent of a character in play (D-261).
        waiting.discard("talent")
    return [k for k in KINDS if k in waiting]


def _when(state: GameState, data: GameData) -> TalentLevels | None:
    table = data.talent_growth
    return talent_growth.levels_of(state, table) if table is not None else None


def _head(kind: str, state: GameState, data: GameData, levels: Sequence[int]) -> list[str]:
    """A choice's heading and the line under it. When several levels came at once it names its own."""
    when = _when(state, data)
    held = [t.label for t in every(state, data)]
    match kind:
        case "talent":
            title, own = "Choose a feat", when.offers if when else ()
            say = f"It stays with you, beside {listed(held)}." if held else "It stays with you."
            more = talent_growth.talents_owed(state, data)
        case "talent_growth":
            title, own = "One feat grows", when.grows if when else ()
            say = "Tap one way, for one of your feats."
            more = talent_growth.growths_owed(state, data)
        case "skill":
            title, own = "Choose a skill", tuple(class_skill_levels(state, 1, state.level))
            say, more = "It stays with you.", len(state.skill_offers)
        case _:
            return ["", ""]  # The page counts the points itself.
    if more > 1:
        say += " Another choice like this comes after it."
    mine = [n for n in levels if n in own]
    if len(levels) > 1 and len(mine) == 1:
        title = f"Level {mine[0]}: {title[0].lower()}{title[1:]}"
    return [title, say]


def _cannot_grow(state: GameState, data: GameData, kinds: Sequence[str]) -> str:
    """Why a level that lets a feat grow shows no way to."""
    if "talent_growth" in kinds or state.fight is not None or not talent_growth.growths_owed(state, data):
        return ""
    whose = "none you have can grow yet" if len(state.talents) > 1 else "you have none yet"
    return f"A feat may grow, but {whose}. The choice waits until one can."


# What went up -----------------------------------------------------------------------------------------------


def _last_levels(logged: Sequence[Event]) -> list[Event]:
    """The level-ups of the last turn that had any."""
    ups = [e for e in logged if e["type"] == "level_up"]
    return [e for e in ups if e["turn"] == ups[-1]["turn"]]


def _rows(ups: Sequence[dict[str, Any]]) -> list[list[Any]]:
    """Each number from before the first level to after the last: its name, both values and its bar's colour.
    None when a level is from before the game kept them all."""
    if not ups or any("max_stamina" not in p for p in ups):
        return []
    first, last = ups[0], ups[-1]
    rows: list[list[Any]] = [
        ["Max HP", first["max_hp"][0], last["max_hp"][1], "blood"],
        ["Max mana", first["max_mana"][0], last["max_mana"][1], "mana"],
        ["Max stamina", first["max_stamina"][0], last["max_stamina"][1], "stam"],
        ["Your attack's damage", first["attack"][0], last["attack"][1], ""],
    ]
    for stat in STATS:
        seen = [p["stats"][stat] for p in ups if stat in p["stats"]]
        if seen:
            rows.append([stat.capitalize(), seen[0][0], seen[-1][1], ""])
    return rows


def _strike(ups: Sequence[dict[str, Any]]) -> str:
    """What a plain strike takes. It changes with the Tier alone, so inside one it says "still"."""
    strike = ups[-1]["strike"]
    still = "still " if tier_at(max(1, ups[0]["level"] - 1)) == strike["tier"] else "now "
    worn = " through your armour" if strike.get("armour") else ""
    return f"A plain strike from a Tier {strike['tier']} foe {still}takes {strike['hp']} HP{worn}."


def _earned(logged: Sequence[Event], ups: Sequence[Event]) -> str:
    """What brought the XP of these levels: the turn's own, and for a fight that ended in it all the fight
    paid, because a level waits for a fight's end."""
    at = max(i for i, e in enumerate(logged) if e is ups[-1])
    turn = ups[-1]["turn"]
    start = next(i for i, e in enumerate(logged) if e["turn"] == turn)
    if any(e["type"] == "fight_ended" for e in logged[start:at]):
        fights = [i for i, e in enumerate(logged[:at]) if e["type"] == "fight_started"]
        start = min(start, fights[-1]) if fights else start
    paid = [e["payload"] for e in logged[start:at] if e["type"] == "xp_gained"]
    total = sum(int(p["amount"]) for p in paid)
    many = f" That is {_MANY.get(len(ups), len(ups))} levels at once." if len(ups) > 1 else ""
    if not paid:
        return many.strip()
    if len(paid) > _LISTED:
        return f"{len(paid)} deeds brought you +{total} XP.{many}"
    return " ".join(f"{_deed(p['reason'])}: +{p['amount']} XP." for p in paid) + many


def _deed(reason: str) -> str:
    said = reason.strip().rstrip(".")
    if said.startswith(_YOU_DID):
        return f"You {said}"
    return said[:1].upper() + said[1:]


# The road ---------------------------------------------------------------------------------------------------


def road_title(state: GameState) -> str:
    return (
        f"The road to your {trials.long_name(state).split()[-1]}"
        if tier_cards.starts(state)
        else "The road ahead"
    )


def road(state: GameState, data: GameData) -> list[list[Any]]:
    """What each level of this Tier brings, from the first that a character rises to. Every level also gives
    HP and a free point, so one with nothing else says so."""
    last = state.tier * tier_cards.LEVELS_A_TIER
    first = max(2, last - tier_cards.LEVELS_A_TIER + 1)
    when, geared = _when(state, data), gear.levels(state, data, last)
    skills = class_skill_levels(state, first, last)
    better = "a rare part for your trade" if gear.by_part(state, data) else "better gear"
    rows: list[list[Any]] = []
    for n in range(first, last + 1):
        gives = [
            *([f"Tier {state.tier}"] if n > 2 and n % tier_cards.LEVELS_A_TIER == 1 else []),
            *(["a new feat"] if when and n in when.offers else []),
            *(["a feat grows"] if when and n in when.grows else []),
            *(["your path"] if n == PATH_LEVEL and class_paths(data, state.class_id) else []),
            *(["a new skill"] if n in skills else []),
            *([better] if n in geared else []),
            *([f"your {trials.long_name(state)}"] if n == last and tier_cards.starts(state) else []),
        ]
        said = ", ".join(gives) or "a free point"
        rows.append([n, said[0].upper() + said[1:]])
    return rows
