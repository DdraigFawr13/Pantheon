"""Summoning's paths: a creature that obeys, and one that is on its way (MF15.S8, D-247)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine import answers
from pantheon.engine.own.summoning import (
    ARMOUR,
    ATTACK,
    DUE,
    FOE,
    LIFT_FOE,
    LIFT_YOU,
    PROTECT,
    SINCE,
    TO_IT,
    TO_YOU,
    USES,
    WEAPON,
    YOU,
    creature,
    on_way,
)
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]

_EVERY = {"summon_giant": 5, "summon_hunter": 2}


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _worm(sim: Simulation, stat: str, under: str) -> Move:
    at = {"target": first(sim).id} if under == FOE else {}
    return {**guard(stat, "burrowing_worm"), "choice": under, **at}


def _today(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if mode == "defend":
        return [_worm(sim, stat, YOU), {"move": "guard", "stat": stat}]
    worm = [_worm(sim, stat, FOE)] if mode == "fight" and heavy(sim) else []
    return [*worm, hit(sim, stat, "bat_swarm")]


def _left(sim: Simulation) -> int:
    return sum(f.hits_left for f in _fight(sim).reachable)


def _told(sim: Simulation, mode: str) -> str:
    """It attacks in the turn it can, and protects in the others."""
    called = creature(sim.state)
    if mode == "defend" or called is None or (mode == "fight" and heavy(sim)):
        return PROTECT
    fight = _fight(sim)
    ready = fight.exchange - fight.own[SINCE] >= _EVERY[called]
    return ATTACK if ready or mode == "offense" else PROTECT


def _with_order(moves: list[Move], order: str) -> list[Move]:
    return [m if "choice" in m else {**m, "choice": order} for m in moves]


def _yours(call: str, everything: bool, way: str = "") -> Policy:
    """A creature up as soon as one can be; then orders with every move."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        rest = _today(sim, stat, mode)
        if way and on_way(sim.state) is None and (mode == "defend" or _left(sim) > 2):
            rest = [guard(stat, way), *rest]
        if creature(sim.state) is None:
            up = [guard(stat, call)] if mode == "defend" or _left(sim) > 1 else []
            return [*up, *rest]
        order, found = _told(sim, mode), list[Move]()
        if everything and (mode == "defend" or (mode == "fight" and heavy(sim))):
            found.append({"move": "flee", "stat": stat, "skill": "send_it_forward", "target": first(sim).id})
        if everything and mode != "defend" and first(sim).hits_left > 1:
            found.append({**hit(sim, stat, "fight_as_one"), "choice": ATTACK})
        return _with_order([*found, *rest], order)

    return moves


def _coming(big: str, closer: bool) -> Policy:
    """Something on its way for a heavy blow, or while the foes have more than 2 hits left."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        rest, coming = _today(sim, stat, mode), on_way(sim.state)
        if coming is None:
            wanted = mode == "defend" or _left(sim) > 2 or (mode == "fight" and heavy(sim))
            return [*([guard(stat, big)] if wanted else []), *rest]
        if closer and mode != "defend" and _fight(sim).own.get(DUE, 0) > 1:
            return [*rest[:-1], hit(sim, stat, "call_it_closer"), rest[-1]]
        return rest

    return moves


def _with(skill: str, base: Policy = _today, choice: str = "") -> Policy:
    """One more skill whenever it is ready and has something to do, then as the kit without it."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe = base(sim, stat, mode), first(sim)
        many, tough = len(_fight(sim).reachable) > 1, foe.hits_left > 1
        if skill in ("open_call", "distant_roar", "winged_guardian", "signed_contract"):
            more = {"choice": choice} if choice else {}
            more |= {"target": foe.id} if choice == LIFT_FOE else {}
            now = mode == "defend" or heavy(sim) or (skill == "open_call" and _left(sim) > 1)
            return [{**guard(stat, skill), **more}, *found] if now else found
        if skill == "trade_wounds":
            state = sim.state
            hurt = state.wounds * 100 > 40 * state.max_hp
            fresh = _fight(sim).own.get(USES, 0) < 2 and not hurt
            now = mode == "defend" or heavy(sim)
            trade = [{**guard(stat, skill), "choice": TO_IT if fresh else TO_YOU}] if now else []
            return [*trade, *found]
        far = _fight(sim).own.get(DUE, 0) > 1
        when = {"trampling_herd": many or tough, "arrive_now": far}.get(skill, tough or many)
        return [*([hit(sim, stat, skill)] if when and mode != "defend" else []), *found]

    return moves


def _rust(choice: str) -> Policy:
    """Rust Eater instead of Bat Swarm."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        held = answers.asked(sim.state)
        if held is not None:
            at = {"target": held.target, "skill": held.skill, "choice": choice}
            return [{"move": "attack", "stat": stat, **at}]
        found = _today(sim, stat, mode)
        return [*found[:-1], hit(sim, stat, "rust_eater")] if mode != "defend" else found

    return moves


_PLAIN = ("bat_swarm", "burrowing_worm")
_CREATURE = ("send_it_forward", "fight_as_one")
_LEFT = "While the foes have more than 2 hits left"
_ORDERS = "it attacks in each turn it can and protects in the others"


def _path(name: str, skills: tuple[str, ...], moves: Policy, says: str, **more: str) -> Kit:
    return Kit(name, "summoning", (*_PLAIN, *skills), moves, says, stat="presence", path=True, **more)


def _one(name: str, skill: str, says: str, moves: Policy | None = None) -> Kit:
    return Kit(name, "summoning", tuple(dict.fromkeys((*_PLAIN, skill))), moves or _with(skill),
               f"{says}, then as Summoning today", stat="presence", aside=True)  # fmt: skip


_GIANT = _yours("summon_giant", everything=False)
_BOTH = _yours("summon_giant", everything=True, way="horned_charger")
KITS: tuple[Kit, ...] = (
    Kit("Summoning today", "summoning", _PLAIN, _today,
        "Bat Swarm over and over, and Burrowing Worm under a foe for a heavy blow", stat="presence",
        today=True),
    _path("Your Creature, giant", ("summon_giant", *_CREATURE), _yours("summon_giant", everything=True),
          f"Summon Giant whenever none is there; {_ORDERS}; Send It Forward for a heavy blow, Fight as One"),
    _path("Your Creature, giant, Common", ("summon_giant",), _GIANT, f"Summon Giant; {_ORDERS}"),
    _path("Your Creature, hunter", ("summon_hunter", *_CREATURE), _yours("summon_hunter", everything=True),
          "The same with Summon Hunter"),
    _path("Your Creature, hunter, Common", ("summon_hunter",), _yours("summon_hunter", everything=False),
          f"Summon Hunter; {_ORDERS}"),
    _path("On Its Way, dragon", ("distant_dragon", "call_it_closer"), _coming("distant_dragon", closer=True),
          f"{_LEFT}, Distant Dragon, then Call It Closer"),
    _path("On Its Way, charger", ("horned_charger",), _coming("horned_charger", closer=False),
          f"{_LEFT}, Horned Charger"),
    _path("On Its Way, imp", ("quick_imp",), _coming("quick_imp", closer=False), f"{_LEFT}, Quick Imp"),
    _path("Your Creature and On Its Way", ("summon_giant", *_CREATURE, "horned_charger"), _BOTH,
          "The giant's kit, with Horned Charger on its way"),
    Kit("Your Creature and On Its Way, apart", "summoning",
        (*_PLAIN, "summon_giant", *_CREATURE, "horned_charger"), _BOTH, "The same; the paths never meet",
        stat="presence", aside=True, apart="Your Creature and On Its Way"),
    _one("Burrowing Worm, under you", "burrowing_worm", "Burrowing Worm under you whenever it is ready",
         lambda sim, stat, mode: [_worm(sim, stat, YOU), *_today(sim, stat, mode)]),
    _one("Rust Eater, weapon", "rust_eater", "Rust Eater, not Bat Swarm, on the weapon", _rust(WEAPON)),
    _one("Rust Eater, armour", "rust_eater", "The same, on the armour", _rust(ARMOUR)),
    _one("Open Call", "open_call", "Open Call whenever it is ready"),
    _one("Distant Roar", "distant_roar", "Distant Roar for a heavy blow"),
    _one("Trampling Herd", "trampling_herd", "Trampling Herd on a crowd or a foe with hits left"),
    _one("Winged Guardian, you", "winged_guardian", "Winged Guardian on you for the first heavy blow",
         _with("winged_guardian", choice=LIFT_YOU)),
    _one("Winged Guardian, a foe", "winged_guardian", "Winged Guardian on a foe for the first heavy blow",
         _with("winged_guardian", choice=LIFT_FOE)),
    _path("Burning Creature", ("summon_giant", "burning_creature"), _with("burning_creature", _GIANT),
          "Burning Creature whenever it is ready, then as the giant", without="Your Creature, giant, Common"),
    _path("Trade Wounds", ("summon_giant", "trade_wounds"), _with("trade_wounds", _GIANT),
          "Trade Wounds for a heavy blow, then as the giant", without="Your Creature, giant, Common"),
    _path("Signed Contract", ("summon_giant", "signed_contract"), _with("signed_contract", _GIANT),
          "Signed Contract for a heavy blow, then as the giant", without="Your Creature, giant, Common"),
    _path("Arrive Now", ("distant_dragon", "call_it_closer", "arrive_now"),
          _with("arrive_now", _coming("distant_dragon", closer=True)),
          "Arrive Now while the dragon is 2 turns away or more, then as the dragon",
          without="On Its Way, dragon"),
)  # fmt: skip
