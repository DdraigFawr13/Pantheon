"""The other 21 joined skills of MF7 (S7, D-216), each beside a kit that is here already, as in `joined.py`.

A skill that works on something another one leaves (bleeding, cold) stands beside a kit that leaves it."""

from __future__ import annotations

from dataclasses import replace

from kit_base import Kit, Move, first, heavy, hit, step

from pantheon.engine.own.adapted_s7 import FLOWERED, WHOLE
from pantheon.engine.timeline import Simulation

from .joined import (
    _CUTS,
    _FROST,
    _HIDDEN,
    _IRON,
    _LIFE,
    _MIND,
    _SONG,
    _SPIRIT,
    _STONE,
    _STORM,
    When,
    _cold,
    _crowd,
    _crowd_or_tough,
    _today,
    _tough,
    _with,
)

_BEAST = _today("Beast", "beast", "rending_claws", "thick_hide", "vigor")
_BLOOD = _today("Blood", "blood", "blood_lash", "thick_blood", "vigor")
_FLAME = _today("Flame", "flame", "cinder_shot", "ember_mantle")
_DEATH = _today("Death", "death", "grave_chill", "grave_shroud", "resolve")
_WIND = _today("Wind", "wind", "hard_gust", None, "agility")


def _bleeds(sim: Simulation) -> bool:
    return first(sim).conditions.get("bleeding", 0) > 0


def _bleeds_on(sim: Simulation) -> bool:
    """The foe bleeds and more than one hit is still to do, or another stands."""
    return _bleeds(sim) and _crowd_or_tough(sim)


def _fallen(sim: Simulation) -> bool:
    assert sim.state.fight is not None
    return any(f.hits_left <= 0 and not f.own.get(FLOWERED) for f in sim.state.fight.foes)


def _whole_crowd(sim: Simulation) -> bool:
    """Two foes or more that have lost no hit."""
    assert sim.state.fight is not None
    whole = [f for f in sim.state.fight.reachable if f.hits_left >= f.own.get(WHOLE, 9)]
    return len(whole) > 1


def _rooting(base: Kit, skill: str, name: str) -> Kit:
    """A skill that pays when its foe attacks, so on the last foe, while the kit attacks the first; in the
    defense fight it comes before the ward."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        rest, foes = base.policy(sim, stat, mode), sim.state.fight.reachable
        due = foes and not foes[-1].own.get(skill) and (mode == "defend" or (_crowd(sim) and not heavy(sim)))
        return [hit(sim, stat, skill) | {"target": foes[-1].id}, *rest] if due else rest

    return replace(
        base, name=name, skills=(*base.skills, skill), policy=moves,
        says=f"{name} on the last of several foes, and before a ward; else as {base.name}",
        today=False, path=True, against=base.name,
    )  # fmt: skip


def _instead(base: Kit, skill: str, name: str, says: str, when: When, point: tuple[str, ...] = ()) -> Kit:
    """An attack skill that stops every foe, in place of a ward: for a crowd, and in the defense fight."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        rest = base.policy(sim, stat, mode)
        due = mode == "defend" or (mode == "fight" and when(sim))
        return [hit(sim, stat, skill), *rest] if due else rest

    return replace(
        base, name=name, skills=(*base.skills, skill), policy=moves, says=f"{says}; else as {base.name}",
        today=False, path=True, against=base.name, point=point,
    )  # fmt: skip


def _dancing(base: Kit) -> Kit:
    """Fire Dance on several foes, or one that needs more than a hit; then the kit's ward and its attack."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        rest, own = base.policy(sim, stat, mode), sim.state.fight.own
        if own.get("fire_dance", 0) >= sim.state.fight.exchange:
            done = own.get("dance_done", 0)
            ward, blow = step(sim, stat, base.skills[1]), hit(sim, stat, base.skills[0])
            if done & 2:
                return [ward, {"move": "guard", "stat": stat}, *rest]
            return [ward, *rest] if heavy(sim) else [blow, *rest]
        due = not heavy(sim) and (mode == "offense" or (mode == "fight" and _crowd_or_tough(sim)))
        return [step(sim, stat, "fire_dance"), *rest] if due else rest

    return replace(
        base, name="Fire Dance", skills=(*base.skills, "fire_dance"), policy=moves,
        says=f"Fire Dance, then an attack and a ward, on several foes or a tough one; else as {base.name}",
        today=False, path=True, against=base.name,
    )  # fmt: skip


KITS = (
    _with(_CUTS, "spread_the_bleeding", "Spread the Bleeding on a bleeding foe", _bleeds),
    _rooting(_HIDDEN, "tie_its_shadow", "Tie Its Shadow"),
    _with(_LIFE, "iron_heart", "Iron Heart for a heavy blow or a crowd", _crowd, wards=True,
          point=("sustain",)),
    _with(_IRON, "ringing_steel", "Ringing Steel on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_IRON, "returning_blade", "Returning Blade on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_STONE, "heavy_world", "Heavy World for a heavy blow or a crowd", _crowd, wards=True),
    _with(_STORM, "thunder_underground", "Thunder Underground on several foes, or one that needs more than a "
          "hit", _crowd_or_tough),
    _with(_DEATH, "grow_from_the_dead", "Grow from the Dead once a foe has fallen", _fallen, wards=True),
    _rooting(_BLOOD, "blood_rose", "Blood Rose"),
    _instead(_MIND, "dream_pollen", "Dream Pollen", "Dream Pollen for a crowd", _crowd),
    _with(_HIDDEN, "night_hunter", "Night Hunter whenever it is ready"),
    _with(_BEAST, "sun_lion", "Sun Lion for a heavy blow or a crowd", _crowd, wards=True),
    _with(_BEAST, "pack_from_everywhere", "Pack from Everywhere on several foes, or one that needs more than "
          "a hit", _crowd_or_tough, wards=True),
    _instead(_SONG, "siren_song", "Siren Song", "Siren Song for a crowd none of which is hurt",
             _whole_crowd, point=("control",)),
    _with(_CUTS, "frozen_blood", "Frozen Blood on a bleeding foe that needs more than a hit", _bleeds_on),
    _with(_FROST, "break_the_cold_blade", "Break the Cold Blade on a cold foe", _cold),
    _with(_STORM, "strike_twice", "Strike Twice on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_SPIRIT, "family_ghost", "Family Ghost for a heavy blow or a crowd", _crowd, wards=True),
    _with(_MIND, "haunt", "Haunt on a foe that needs more than a hit", _tough),
    _dancing(_FLAME),
    _with(_WIND, "voices_in_the_wind", "Voices in the Wind for a heavy blow or a crowd", _crowd, wards=True),
)  # fmt: skip
