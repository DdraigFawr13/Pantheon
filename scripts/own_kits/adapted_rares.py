"""The 26 new Rares of MF7 (S8 and S9, D-216), each added to the kit its affinity plays today.

They are for `balance_adapted.py` and not in the every-day report: a Rare needs an affinity of 50, which no
level-2 character has, so each row says what the skill adds and not what a player meets at that level. Call
Them Back needs a companion, and has no kit."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from kit_base import Kit, Move, first, guard, heavy, hit, title

from pantheon.engine import answers
from pantheon.engine.state import Fight, Foe
from pantheon.engine.timeline import Simulation

from .joined import _FROST, _GROWTH, _IRON, _LIGHT, _MIND, _SONG, _SPACE, _SPIRIT, _STONE, _STORM, _today

New = Callable[[Simulation, str], list[Move]]

_FLAME = _today("Flame", "flame", "cinder_shot", "ember_mantle")
_TIDE = _today("Water", "tide", "water_lash", None)
_WIND = _today("Wind", "wind", "hard_gust", None, "agility")
_BEAST = _today("Beast", "beast", "rending_claws", "thick_hide", "vigor")
_SHADOW = _today("Shadow", "shadow", "pinch_of_night", "veil_of_soot", "agility")
_DEATH = _today("Death", "death", "grave_chill", "grave_shroud", "resolve")
_BIND = _today("Binding", "binding", "knotted_spite", "debt_ward")
_BLOOD = _today("Blood", "blood", "blood_lash", "thick_blood", "vigor")


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _up(sim: Simulation, key: str) -> bool:
    return (_fight(sim).own.get(key) or -1) >= _fight(sim).exchange


def _toughest(sim: Simulation) -> Foe:
    return max(_fight(sim).reachable, key=lambda f: (f.threat == "elite", f.hits_left), default=first(sim))


def _many(sim: Simulation) -> bool:
    return len(_fight(sim).reachable) > 1


def _worth(sim: Simulation) -> bool:
    """Several foes, or one that a clean hit would not fell."""
    return _many(sim) or _toughest(sim).hits_left > 1


def _on(skill: str, when: Callable[[Simulation], bool]) -> New:
    """The skill at the toughest foe."""
    return lambda sim, stat: [{**hit(sim, stat, skill), "target": _toughest(sim).id}] if when(sim) else []


def _ward(skill: str, when: Callable[[Simulation], bool], **more: str) -> New:
    return lambda sim, stat: [{**guard(stat, skill), **more}] if when(sim) else []


def _spent(skill: str, key: str, when: Callable[[Simulation], bool]) -> New:
    """As `_on`, and then the foe that is seen to is left alone while another stands."""

    def moves(sim: Simulation, stat: str) -> list[Move]:
        return _on(skill, when)(sim, stat) if not any(key in f.own for f in _fight(sim).reachable) else []

    return moves


def _threatened(sim: Simulation) -> bool:
    return heavy(sim) or _many(sim)


def _air(sim: Simulation, stat: str) -> list[Move]:
    """A lone foe that can't breathe is waited out: a hit on a turn with no guard would end it."""
    held = next((f for f in _fight(sim).reachable if "take_the_air" in f.own), None)
    if held is None:
        return _on("take_the_air", lambda s: _toughest(s).hits_left > 1)(sim, stat)
    return [{"move": "guard", "stat": stat}] if held.intent != "guard" and not _many(sim) else []


def _ride(sim: Simulation, stat: str) -> list[Move]:
    return [{"move": "flee", "stat": stat, "skill": "ride_the_lightning"}] if _threatened(sim) else []


def _blades(sim: Simulation, stat: str) -> list[Move]:
    if _up(sim, "wall_of_blades"):
        return [guard(stat, "iron_skin")] if heavy(sim) else []
    due = _threatened(sim) and any(f.intent != "guard" for f in _fight(sim).reachable)
    return [guard(stat, "wall_of_blades")] if due else []


def _trees(sim: Simulation, stat: str) -> list[Move]:
    due = not _up(sim, "wake_the_trees") and _worth(sim)
    return [{**guard(stat, "wake_the_trees"), "choice": f"hit {first(sim).id}"}] if due else []


def _shape(sim: Simulation, stat: str) -> list[Move]:
    """The first creature it has beaten, on the first turn: `balance_adapted.py` gives it the best one."""
    shape = next(iter(sim.state.creatures), None)
    due = shape is not None and _fight(sim).exchange == 1
    return [{**guard(stat, "take_its_shape"), "choice": shape}] if due else []


def _see(sim: Simulation, stat: str) -> list[Move]:
    look = {"move": "cast", "stat": stat, "skill": "see_all", "target": first(sim).id}
    return [look] if _fight(sim).exchange == 1 else []


def _curses(sim: Simulation, stat: str) -> list[Move]:
    hurt = sim.state.wounds * 100 >= 45 * sim.state.max_hp
    return [{"move": "cast", "stat": stat, "skill": "end_all_curses"}] if hurt else []


def _task(sim: Simulation, stat: str) -> list[Move]:
    foe = _toughest(sim)
    move = {"move": "cast", "stat": stat, "skill": "set_a_task", "target": foe.id}
    return [move] if foe.intent == "heavy" else []


def _strings(sim: Simulation, stat: str) -> list[Move]:
    bleeds = [f for f in _fight(sim).reachable if f.conditions.get("bleeding")]
    pulled = max(bleeds, key=lambda f: f.hits_left, default=None)
    return [{**hit(sim, stat, "pull_the_strings"), "target": pulled.id}] if pulled is not None else []


def _ancestor(sim: Simulation) -> bool:
    return "ancestor" not in _fight(sim).own_words and (_threatened(sim) or _fight(sim).exchange <= 2)


def answer_asked(sim: Simulation, stat: str) -> list[Move]:
    """What Breathe Fire does, or whom a foe that is led attacks, once the roll is in."""
    held = answers.asked(sim.state)
    if held is None:
        return []
    foes = _fight(sim).reachable
    aimed = max(foes, key=lambda f: (min(f.hits_left, 2), f.threat == "elite", f.id != held.target))
    choice = f"attack {aimed.id}"
    if held.skill == "breathe_fire":
        choice = "every" if len(foes) > 1 else "one"
    return [{**hit(sim, stat, held.skill), "target": held.target, "choice": choice}]


def _rare(base: Kit, skill: str, new: New, name: str = "", spared: str = "") -> Kit:
    """The base kit with this Rare's moves first, in the defense fight only if it wards. `spared` is the mark
    of a foe that needs no more hits."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        if answer := answer_asked(sim, stat):
            return answer
        foes = _fight(sim).reachable
        first_moves = [m for m in new(sim, stat) if mode != "defend" or m["move"] == "guard"]
        found = [*first_moves, *base.policy(sim, stat, mode)]
        rest = [f for f in foes if spared not in f.own] if spared else []
        if rest and len(rest) < len(foes):
            seen = {f.id for f in foes} - {f.id for f in rest}
            to = min(rest, key=lambda f: f.hits_left).id
            found = [{**m, "target": to} if m.get("target") in seen else m for m in found]
        return found

    return replace(
        base, name=name or title(skill), skills=(*base.skills, skill), policy=moves,
        says=f"{name or title(skill)} when it helps; else as {base.name}", today=False, path=True,
        against=base.name, without=base.name,
    )  # fmt: skip


KITS = (
    _rare(_FLAME, "breathe_fire", _on("breathe_fire", _worth)),
    _rare(_FLAME, "body_of_fire", _ward("body_of_fire", _worth)),
    _rare(_FROST, "whiteout", _ward("whiteout", _threatened)),
    _rare(_TIDE, "pull_them_under", _on("pull_them_under", _worth)),
    _rare(_STORM, "ride_the_lightning", _ride),
    _rare(_STORM, "wandering_lightning", _on("wandering_lightning", _worth)),
    _rare(_WIND, "take_the_air", _air, spared="take_the_air"),
    _rare(_STONE, "turn_to_stone", _spent("turn_to_stone", "turn_to_stone",
          lambda s: _toughest(s).hits_left > 1), spared="turn_to_stone"),
    _rare(_IRON, "arm_the_room", _ward("arm_the_room", _threatened)),
    _rare(_IRON, "wall_of_blades", _blades),
    _rare(_GROWTH, "wake_the_trees", _trees),
    _rare(_GROWTH, "cage_of_thorns", _spent("cage_of_thorns", "cage_of_thorns",
          lambda s: _toughest(s).hits_left > 1), spared="cage_of_thorns"),
    _rare(_BEAST, "trample", _on("trample", _threatened)),
    _rare(_BEAST, "take_its_shape", _shape),
    _rare(_LIGHT, "see_all", _see),
    _rare(_LIGHT, "end_all_curses", _curses),
    _rare(_SHADOW, "its_worst_fear", _on("its_worst_fear", _worth)),
    _rare(_DEATH, "touch_of_the_grave", _on("touch_of_the_grave", _worth)),
    _rare(_MIND, "take_control", _on("take_control", _worth)),
    _rare(_SONG, "turn_them_on_each_other", _on("turn_them_on_each_other", _threatened)),
    _rare(_BIND, "set_a_task", _task),
    _rare(_SPACE, "nothing_gets_through", _ward("nothing_gets_through", _threatened)),
    _rare(_BLOOD, "pull_the_strings", _strings),
    *(
        _rare(_SPIRIT, "call_an_ancestor", _ward("call_an_ancestor", _ancestor, choice=who),
              f"Call an Ancestor, {who}")
        for who in ("soldier", "healer", "liar")
    ),
    _rare(_SPIRIT, "send_it_home", _on("send_it_home", _threatened)),
)  # fmt: skip
