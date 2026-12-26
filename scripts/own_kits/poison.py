"""Poison's two paths, doses that add up and the poison in you (MF15.S4, D-247), and its other skills."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit, plain

from pantheon.engine import answers, effects
from pantheon.engine.own.poison import COATED, DOSES, NEXT, VENOM
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation

Policy = Callable[[Simulation, str, str], list[Move]]


def _doses(foe: Foe) -> int:
    return int(foe.own.get(DOSES, 0))


def _carried(sim: Simulation) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get(VENOM, 0)


def _hurt(sim: Simulation, percent: int) -> bool:
    return sim.state.hp * 100 < sim.state.max_hp * percent


def _stop(sim: Simulation, stat: str) -> list[Move]:
    """Paralyse the first foe, if it has the doses and is not just blocking."""
    foe = first(sim)
    can = _doses(foe) >= 2 and foe.intent != "guard"
    return [{**guard(stat, "paralyse"), "target": foe.id}] if can else []


def _dose(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Doses in a foe, and Paralyse for a heavy blow."""
    safe = [*_stop(sim, stat), guard(stat, "toxic_skin")]
    if mode == "defend":
        return safe
    big = [hit(sim, stat, "heavy_dose")] if first(sim).hits_left > 1 else []
    return [*(safe if mode == "fight" and heavy(sim) else []), *big, hit(sim, stat, "poison_dart")]


def _coat(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The weapon first, against a foe that will stand a while."""
    fight = sim.state.fight
    assert fight is not None
    safe = [*_stop(sim, stat), guard(stat, "toxic_skin")]
    if mode == "defend":
        return safe
    coat = not fight.own.get(COATED) and first(sim).hits_left >= 3
    return [
        *(safe if mode == "fight" and heavy(sim) else []),
        *([guard(stat, "poison_your_weapon")] if coat else []),
        hit(sim, stat, "heavy_dose"),
        hit(sim, stat, "poison_dart"),
    ]


def _venom(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Drink for a heavy blow, give it to a foe, and heal with it when hurt."""
    held, need = _carried(sim), first(sim).hits_left
    heal = [guard(stat, "bitter_medicine")] if held >= 2 and _hurt(sim, 60) else []
    if mode == "defend":
        return [*heal, guard(stat, "drink_poison" if held < 2 else "toxic_skin")]
    if mode == "fight" and heavy(sim):
        return [*heal, guard(stat, "drink_poison" if held < 3 else "toxic_skin")]
    if held and need > 1:
        return [hit(sim, stat, "pass_it_on"), hit(sim, stat, "poison_dart")]
    return [guard(stat, "drink_poison") if not held and need > 2 else hit(sim, stat, "poison_dart")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Poison in you while they attack, so that they take doses; then Paralyse and Pass It On."""
    held, need = _carried(sim), first(sim).hits_left
    if mode == "defend" or (mode == "fight" and heavy(sim)):
        return [
            *([guard(stat, "bitter_medicine")] if held >= 2 and _hurt(sim, 60) else []),
            *([guard(stat, "drink_poison")] if held < 2 else []),
            *_stop(sim, stat),
            guard(stat, "toxic_skin"),
        ]
    if held and need > 1:
        return [hit(sim, stat, "pass_it_on"), hit(sim, stat, "poison_dart")]
    big = [hit(sim, stat, "heavy_dose")] if need > 1 else []
    return [*big, hit(sim, stat, "poison_dart")]


def _with(then: Policy, more: Callable[[Simulation, str, str], Move | None]) -> Policy:
    """A path's own policy, and one more skill whenever `more` says so."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        move = more(sim, stat, "fight" if mode == "fight" and not heavy(sim) else mode)
        return [*([move] if move else []), *then(sim, stat, mode)]

    return moves


def _danger(sim: Simulation, mode: str) -> bool:
    return mode == "defend" or (mode == "fight" and heavy(sim))


def _crowd(sim: Simulation) -> bool:
    assert sim.state.fight is not None
    return len(sim.state.fight.reachable) > 1


def _bite(sim: Simulation, stat: str, mode: str) -> Move | None:
    return None if _danger(sim, mode) else hit(sim, stat, "venomous_bite")


def _thorns(sim: Simulation, stat: str, mode: str) -> Move | None:
    return guard(stat, "poison_thorns") if mode == "defend" or heavy(sim) or _crowd(sim) else None


def _wind(sim: Simulation, stat: str, mode: str) -> Move | None:
    use = not _danger(sim, mode) and _crowd(sim) and _doses(first(sim))
    return hit(sim, stat, "toxic_wind") if use else None


def _cure(sim: Simulation, stat: str, mode: str) -> Move | None:
    use = (mode == "defend" or heavy(sim)) and _doses(first(sim)) and _hurt(sim, 80)
    return guard(stat, "kill_or_cure") if use else None


def _blood(sim: Simulation, stat: str, mode: str) -> Move | None:
    use = not _danger(sim, mode) and _carried(sim) < 2 and not _hurt(sim, 40)
    return hit(sim, stat, "bad_blood") if use else None


def _late(sim: Simulation, stat: str, mode: str) -> Move | None:
    if (held := answers.asked(sim.state)) is not None:
        return {**hit(sim, stat, held.skill), "target": held.target, "choice": NEXT}
    use = mode != "defend" and first(sim).intent == "guard"
    return hit(sim, stat, "delayed_poison") if use else None


def _burning(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Burn it first, then Bad Reaction."""
    if _danger(sim, mode):
        return [guard(stat, "toxic_skin"), hit(sim, stat, "tinderline")]
    react = [hit(sim, stat, "bad_reaction")] if first(sim).conditions.get("burning") else []
    return [*react, hit(sim, stat, "tinderline")]


def _fog(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Fog for a heavy blow, and Flame to burn it."""
    fight = sim.state.fight
    assert fight is not None
    safe = [guard(stat, "poison_fog"), guard(stat, "toxic_skin")]
    if effects.fields(fight):
        safe = safe[1:]
    if mode == "defend":
        return safe[-1:]
    return [*(safe if heavy(sim) else []), hit(sim, stat, "tinderline")]


def _sleep(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Sleep Dart for a heavy blow."""
    if mode == "defend":
        return [guard(stat, "toxic_skin")]
    stop = [hit(sim, stat, "sleep_dart"), guard(stat, "toxic_skin")] if heavy(sim) else []
    return [*(stop if mode == "fight" else []), hit(sim, stat, "poison_dart")]


_DOSE = ("poison_dart", "toxic_skin", "heavy_dose", "paralyse")
_IN_YOU = ("poison_dart", "toxic_skin", "drink_poison", "pass_it_on", "bitter_medicine")
_BOTH = (*_DOSE, "drink_poison", "pass_it_on", "bitter_medicine")
_SAYS = (
    "Drink Poison for a heavy blow, then Paralyse; Pass It On and Heavy Dose on a foe that needs more than a "
    "hit, Bitter Medicine when hurt, Poison Dart otherwise"
)
DOSED, CARRIED = "Doses that add up", "The poison in you"


def _joined(name: str, skill: str, than: str, more: Callable[..., Move | None], says: str) -> Kit:
    skills, then = (_DOSE, _dose) if than == DOSED else (_IN_YOU, _venom)
    return Kit(name, "poison", (*skills, skill), _with(then, more), f"{says}, then as {than}",
               stat="agility", without=than, path=True)  # fmt: skip


def _aside(name: str, skills: tuple[str, ...], policy: Policy, says: str) -> Kit:
    return Kit(name, "poison", skills, policy, says, stat="agility", aside=True)


KITS: tuple[Kit, ...] = (
    Kit("Poison today", "poison", ("poison_dart", "toxic_skin"), plain("poison_dart", "toxic_skin"),
        "Poison Dart, and Toxic Skin for a heavy blow", stat="agility", today=True),
    Kit(DOSED, "poison", _DOSE, _dose,
        "Heavy Dose on a foe that needs more than a hit, Poison Dart otherwise, Paralyse for a heavy blow",
        stat="agility", path=True, point=("control",)),
    Kit("A poisoned weapon", "poison", (*_DOSE, "poison_your_weapon"), _coat,
        "Poison Your Weapon first, then Heavy Dose and Poison Dart, and Paralyse for a heavy blow",
        stat="agility", path=True, point=("control",)),
    Kit(CARRIED, "poison", _IN_YOU, _venom,
        "Drink Poison for a heavy blow, Pass It On whenever it carries some, Bitter Medicine when hurt, "
        "Poison Dart otherwise", stat="agility", path=True, point=("sustain",)),
    Kit("Doses and poison in you", "poison", _BOTH, _both, _SAYS, stat="agility", path=True,
        point=("control", "sustain")),
    Kit("Doses and poison in you, apart", "poison", _BOTH, _both, _SAYS + "; the paths never meet",
        stat="agility", aside=True, apart="Doses and poison in you"),
    _joined("Venomous Bite", "venomous_bite", DOSED, _bite, "Venomous Bite whenever it is ready"),
    _joined("Poison Thorns", "poison_thorns", DOSED, _thorns,
            "Poison Thorns in a crowd or for a heavy blow"),
    _joined("Toxic Wind", "toxic_wind", DOSED, _wind, "Toxic Wind in a crowd once one foe has a dose"),
    _joined("Kill or Cure", "kill_or_cure", DOSED, _cure, "Kill or Cure for a heavy blow when hurt"),
    _joined("Bad Blood", "bad_blood", CARRIED, _blood, "Bad Blood whenever it carries little"),
    _aside("Delayed Poison", (*_DOSE, "delayed_poison"), _with(_dose, _late),
           "Delayed Poison on a foe that blocks, then as Doses that add up"),
    _aside("Burnt and poisoned skin", ("tinderline", "toxic_skin"), plain("tinderline", "toxic_skin"),
           "Tinderline, and Toxic Skin for a heavy blow"),
    _aside("Bad Reaction", ("tinderline", "toxic_skin", "bad_reaction"), _burning,
           "Tinderline, Bad Reaction while it burns, and Toxic Skin for a heavy blow"),
    _aside("Poison Fog, burnt", ("tinderline", "toxic_skin", "poison_fog"), _fog,
           "Poison Fog for a heavy blow, Tinderline to burn it"),
    _aside("Sleep Dart", ("poison_dart", "toxic_skin", "sleep_dart"), _sleep,
           "Poison Dart, and Sleep Dart for a heavy blow"),
    _aside("Acid", ("acid", "toxic_skin"), plain("acid", "toxic_skin"),
           "Acid, and Toxic Skin for a heavy blow"),
)  # fmt: skip
