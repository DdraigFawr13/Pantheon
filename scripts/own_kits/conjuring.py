"""Conjuring's paths: things that stand and work by themselves, and a new weapon for each attack (MF15.S7,
D-247)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.magic import guarding
from pantheon.engine.own import foe_marks
from pantheon.engine.own.conjuring import SHAPE, SHAPES, SWORD, blades, things
from pantheon.engine.own.parts import may_stop
from pantheon.engine.state import Fight, Foe
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _count(sim: Simulation, kind: str) -> int:
    return sum(t.kind == kind for t in things(sim.state))


def _stopped(sim: Simulation) -> bool:
    """What stands will meet this turn's heavy blow by itself: a chain, or the net."""
    loud = [f for f in _fight(sim).reachable if f.intent == "heavy" and "chained" not in _marks(sim, f)]
    return not loud or (
        len(loud) == 1 and _count(sim, "net") > 0 and may_stop(sim.state, sim.rules.data, loud[0])
    )


def _marks(sim: Simulation, foe: Foe) -> dict[str, int]:
    return foe_marks(sim.state, sim.rules.data, foe)


def _weapon(sim: Simulation, stat: str) -> Move:
    """The hammer through a block, the axe when nothing is in its way, and the spear to change hands."""
    last, shut = _fight(sim).own_words.get(SHAPE), guarding(sim.rules.data, first(sim))
    order = ("hammer", "spear", "axe") if shut else ("axe", "spear", "hammer")
    choice = next(s for s in order if s != last)
    assert choice in SHAPES
    return {**hit(sim, stat, "conjure_weapon"), "choice": choice}


def _play(paths: str, rare: bool = True, swords: int = 2, net: bool = True) -> Policy:
    """`t` for Things That Stand, `w` for The Right Weapon; `rare`: with their Uncommon skills too."""

    def wards(sim: Simulation, stat: str) -> list[Move]:
        if "t" not in paths:
            return [guard(stat, "scatter_spikes")]
        made = ["conjure_sword"] if _count(sim, SWORD) < swords else []
        nets = ["conjure_net"] if net else []
        return [guard(stat, s) for s in (*nets, *made, "conjure_shield", "scatter_spikes")]

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        if mode == "defend":
            return wards(sim, stat)
        foe = first(sim)
        found = wards(sim, stat) if mode == "fight" and heavy(sim) and not _stopped(sim) else []
        early = mode == "fight" and "t" in paths and foe.hits_left > 3
        if early and _count(sim, SWORD) < swords:
            found.append(guard(stat, "conjure_sword"))
        open_ = not guarding(sim.rules.data, foe) and foe.hits_left > 1
        if "t" in paths and rare and blades(sim.state) and open_:
            found.append(hit(sim, stat, "all_swords_strike"))
        if "w" in paths:
            found += [hit(sim, stat, "every_weapon")] if rare and foe.hits_left > 1 else []
            found.append(_weapon(sim, stat))
        return [*found, hit(sim, stat, "falling_anvil")]

    return moves


def _today(sim: Simulation, stat: str, mode: str) -> list[Move]:
    spikes = guard(stat, "scatter_spikes")
    if mode == "defend":
        return [spikes]
    return [*([spikes] if mode == "fight" and heavy(sim) else []), hit(sim, stat, "falling_anvil")]


def _loudest(sim: Simulation) -> Foe:
    return next((f for f in _fight(sim).reachable if f.intent == "heavy"), first(sim))


def _on(sim: Simulation, stat: str, skill: str, foe: Foe | None) -> Move:
    return {**guard(stat, skill), "choice": f"on {foe.id}" if foe is not None else "on me"}


def _ward_with(sim: Simulation, stat: str, skill: str) -> list[Move]:
    """The skill on the foe with the heavy blow, or else on the character."""
    loud = _loudest(sim)
    if skill == "wall_from_nothing":  # Behind it: all but the foe with the least left.
        near = min(_fight(sim).reachable, key=lambda f: f.hits_left, default=first(sim))
        return [{**guard(stat, skill), "target": near.id}]
    if skill in ("lead_armour", "drop_a_cage"):
        free = may_stop(sim.state, sim.rules.data, loud) or skill == "lead_armour"
        return [_on(sim, stat, skill, loud if free else None)]
    return [guard(stat, skill)]


def _with(skill: str) -> Policy:
    """One more skill whenever it is ready and has something to do, then as Conjuring today."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe, fight = _today(sim, stat, mode), first(sim), _fight(sim)
        if skill == "standing_ballista":
            made = fight.own.get(skill)
            if made is None:
                return [guard(stat, skill), *found]
            wound = fight.own.get("ballista_wound", 0)
            ready = wound >= 2 or 0 < foe.hits_left <= wound
            return [{**m, "choice": f"fire {foe.id}"} for m in found] if ready else found
        if skill in ("rain_of_swords",):
            many = len(fight.reachable) > 1 and mode != "defend"
            return [*found[:-1], hit(sim, stat, skill), found[-1]] if many else found
        if skill == "spare_heart" and mode == "fight" and not fight.own.get(skill):
            return [guard(stat, skill), *found]
        if skill == "wall_from_nothing" and len(fight.reachable) < 2:
            return found
        ward = _ward_with(sim, stat, skill)
        return [*ward, *found] if mode == "defend" or heavy(sim) else found

    return moves


def _me(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Lead Armour worn, never put on a foe."""
    found = _today(sim, stat, mode)
    return [_on(sim, stat, "lead_armour", None), *found] if mode == "defend" or heavy(sim) else found


def _stands_with(skill: str) -> Policy:
    """The same for a joined skill that leans on what stands: as `Things That Stand, Common`."""
    base = _play("t", rare=False)

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe, up = base(sim, stat, mode), first(sim), things(sim.state)
        if skill == "burning_sword":
            hot = _count(sim, skill) < 1 and (mode == "defend" or foe.hits_left > 3 or heavy(sim))
            return [guard(stat, skill), *found] if hot else found
        if skill == "turn_to_statues":
            many = len(up) > 1 and (mode == "defend" or (heavy(sim) and not _stopped(sim)))
            return [guard(stat, skill), *found] if many else found
        tied = "chained" in _marks(sim, foe) or not up or guarding(sim.rules.data, foe)
        busy = tied or (heavy(sim) and not _stopped(sim))
        return found if busy else [hit(sim, stat, skill), *found]

    return moves


_PLAIN = ("falling_anvil", "scatter_spikes")
_THINGS = ("conjure_sword", "conjure_shield", "conjure_net", "all_swords_strike")
_WEAPONS = ("conjure_weapon", "every_weapon")


def _path(name: str, skills: tuple[str, ...], moves: Policy, says: str) -> Kit:
    return Kit(name, "conjuring", (*_PLAIN, *skills), moves, says, path=True)


def _one(name: str, skill: str, says: str, moves: Policy | None = None) -> Kit:
    return Kit(name, "conjuring", (*_PLAIN, skill), moves or _with(skill),
               f"{says}, then as Conjuring today", aside=True)  # fmt: skip


def _leans(name: str, skill: str, says: str) -> Kit:
    return Kit(name, "conjuring", (*_PLAIN, *_THINGS[:3], skill), _stands_with(skill),
               f"{says}, then as Things That Stand, Common", without="Things That Stand, Common",
               path=True)  # fmt: skip


_STAND = "two swords early, the net and the shield for heavy blows"
KITS: tuple[Kit, ...] = (
    Kit("Conjuring today", "conjuring", _PLAIN, _today,
        "Falling Anvil over and over, and Scatter Spikes for a heavy blow", today=True),
    _path("Things That Stand", _THINGS, _play("t"), f"{_STAND}, and All Swords Strike".capitalize()),
    _path("Things That Stand, Common", _THINGS[:3], _play("t", rare=False), _STAND.capitalize()),
    Kit("Things That Stand, three swords", "conjuring", (*_PLAIN, *_THINGS), _play("t", swords=3, net=False),
        "Three swords and never a net", aside=True),
    _path("The Right Weapon", _WEAPONS, _play("w"),
          "Every Weapon when it is ready, else the hammer through a block and the axe otherwise"),
    _path("The Right Weapon, Common", _WEAPONS[:1], _play("w", rare=False),
          "The hammer through a block, the axe otherwise, and the spear between them"),
    _path("Things That Stand and The Right Weapon", (*_THINGS, *_WEAPONS), _play("tw"),
          "One sword more than the weapons leave, and a new weapon each turn"),
    Kit("Things That Stand and The Right Weapon, apart", "conjuring", (*_PLAIN, *_THINGS, *_WEAPONS),
        _play("tw"), "The same; the paths never meet", aside=True,
        apart="Things That Stand and The Right Weapon"),
    _one("Lead Armour", "lead_armour", "Lead Armour on the foe with the heavy blow"),
    _one("Lead Armour, worn", "lead_armour", "Lead Armour on yourself for a heavy blow", _me),
    _one("Drop a Cage", "drop_a_cage", "Drop a Cage on the foe with the heavy blow"),
    _one("Wall From Nothing", "wall_from_nothing", "Wall From Nothing for a heavy blow in a crowd"),
    _one("Rain of Swords", "rain_of_swords", "Rain of Swords into a crowd"),
    _one("Standing Ballista", "standing_ballista", "Standing Ballista first, fired when wound twice"),
    Kit("Spare Heart", "conjuring", (*_PLAIN, "spare_heart"), _with("spare_heart"),
        "Spare Heart first, then as Conjuring today", without="Conjuring today", path=True),
    _leans("Burning Sword", "burning_sword", "One Burning Sword early"),
    _leans("Sudden Chains", "sudden_chains", "Sudden Chains on each foe that isn't chained"),
    _leans("Turn to Statues", "turn_to_statues", "Turn to Statues for a heavy blow, with two things up"),
)  # fmt: skip
