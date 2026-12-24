"""The kits of the skills whose promises have rules now (D-218), each added to a kit that is here already and
read against it.

Quiet Word, Mark of Judgement, High Noon, Second Wind and the ones for rests change nothing that these fights
show: their foes are not of Shadow or Death, and nobody talks or rests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation

from .adapted_s3 import _DEATH, _HIDDEN, _add
from .adapted_s6 import _FLAME
from .joined import _CUTS, _IRON, _KNOT, _MIND, _SPACE, _SPIRIT, _STORM, _today

type Policy = Callable[[Simulation, str, str], list[Move]]

_BEAST = _today("Beast", "beast", "rending_claws", "thick_hide", "vigor")


def _read(skill: str, wants: str = "") -> Policy:
    """The Sense once in a fight, on a foe that needs more than a hit; with `wants`, on one that has it."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        foe = first(sim)
        ready = foe.hits_left > 1 and not foe.sense_bonus and (not wants or foe.conditions.get(wants))
        return [{"move": "cast", "stat": stat, "skill": skill, "target": foe.id}] if ready else []

    return moves


def _heavy_read(skill: str) -> Policy:
    """The Sense for a heavy blow, in place of a ward."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        foe = next((f for f in [first(sim)] if f.intent == "heavy"), None)
        return [{"move": "cast", "stat": stat, "skill": skill, "target": foe.id}] if foe else []

    return moves


def _crowd(skill: str) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        return [hit(sim, stat, skill)] if len(sim.state.fight.reachable) > 1 else []

    return moves


def _always(skill: str) -> Policy:
    return lambda sim, stat, mode: [hit(sim, stat, skill)]


def _wards(skill: str) -> Policy:
    return lambda sim, stat, mode: [guard(stat, skill)] if mode == "defend" or heavy(sim) else []


def _none(sim: Simulation, stat: str, mode: str) -> list[Move]:
    return []


def _drawn(base: Kit, skill: str, says: str, point: tuple[str, ...] = ()) -> Kit:
    return replace(_add(base, skill, says, _none, point=point), drawn=(skill,))


_ONCE = "once, on a foe that needs more than a hit"
_RUNE = "drawn before the fight"

KITS = (
    _add(_HIDDEN, "case_the_mark", f"Case the Mark {_ONCE}", _read("case_the_mark")),
    _add(_IRON, "read_the_steel", f"Flawfinder {_ONCE}", _read("read_the_steel")),
    _add(_CUTS, "red_mist", "Bloodsense once a foe bleeds", _read("red_mist", "bleeding")),
    _add(_STORM, "feel_the_charge", "Feel the Charge for a heavy blow", _heavy_read("feel_the_charge")),
    _add(_SPACE, "measured_space", f"Measured Space {_ONCE}", _read("measured_space")),
    _add(_MIND, "read_the_omens", f"Read the Omens {_ONCE}", _read("read_the_omens")),
    _add(_MIND, "x_seer_glimpse_ahead", f"Glimpse Ahead {_ONCE}", _read("x_seer_glimpse_ahead")),
    _add(_FLAME, "searing_mark", f"Searing Mark {_ONCE}", _read("searing_mark")),
    _add(_FLAME, "read_the_embers", "Flare on several foes", _crowd("read_the_embers")),
    _add(_KNOT, "t2_hexer_true_name", f"True Name {_ONCE}", _read("t2_hexer_true_name")),
    _add(_DEATH, "hasten_rot", "Hasten Rot in place of Grave Chill", _always("hasten_rot")),
    _add(_SPIRIT, "x_fistsworn_iron_body", "Iron Body for a heavy blow", _wards("x_fistsworn_iron_body"),
         wards=True),
    _add(_FLAME, "x_gearwright_flash_powder", "Flash Powder on several foes",
         _crowd("x_gearwright_flash_powder")),
    _drawn(_IRON, "x_runesmith_rune_of_edge", _RUNE),
    _drawn(_IRON, "y_fire_rune", _RUNE),
    _drawn(_IRON, "y_frost_rune", _RUNE),
    _drawn(_IRON, "y_storm_rune", _RUNE),
    _drawn(_IRON, "x_runesmith_rune_of_ward", _RUNE),
    _drawn(_BEAST, "x_skinchanger_beast_shape", "an animal from the start"),
)  # fmt: skip
