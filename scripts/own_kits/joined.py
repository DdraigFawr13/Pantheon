"""The joined skills (MP3.S11, D-199), each beside a kit that is here already and read against it.

The kit plays as it does without the skill, which only comes first when its moment is there; a move the
engine refuses, as while it rests, falls to the next one."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from kit_base import Kit, Move, first, heavy, hit, plain, step

from pantheon.engine.timeline import Simulation

from . import binding, blood, frost, shadow

When = Callable[[Simulation], bool]


def _foes(sim: Simulation) -> int:
    assert sim.state.fight is not None
    return len(sim.state.fight.reachable)


def _always(sim: Simulation) -> bool:
    return True


def _crowd(sim: Simulation) -> bool:
    return _foes(sim) > 1


def _tough(sim: Simulation) -> bool:
    """A foe that a clean hit would not fell."""
    return first(sim).hits_left > 1


def _crowd_or_tough(sim: Simulation) -> bool:
    return _crowd(sim) or _tough(sim)


def _bleeding(sim: Simulation) -> bool:
    return first(sim).conditions.get("bleeding", 0) > 0 or sim.state.hp * 10 < sim.state.max_hp * 9


def _ripe(sim: Simulation) -> bool:
    """The foe bleeds or withers, or the hit fells it."""
    return not _tough(sim) or any(first(sim).conditions.get(c, 0) > 0 for c in ("bleeding", "withered"))


def _cold(sim: Simulation) -> bool:
    assert sim.state.fight is not None
    cold = [
        f
        for f in sim.state.fight.reachable
        if f.own.get("cold") or any(f.conditions.get(c, 0) for c in ("chilled", "held"))
    ]
    return first(sim) in cold


def _under(percent: int) -> When:
    return lambda sim: sim.state.hp * 100 < sim.state.max_hp * percent


def _with(
    base: Kit, skill: str, says: str, when: When = _always, wards: bool = False, point: tuple[str, ...] = ()
) -> Kit:
    """The kit with a joined skill. An attack comes first when `when` holds; a ward, guard or move (`wards`)
    also for a heavy blow and through the defense fight."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        rest = base.policy(sim, stat, mode)
        if wards:
            due = mode == "defend" or when(sim) or (mode == "fight" and heavy(sim))
            return [step(sim, stat, skill), *rest] if due else rest
        blow = mode == "fight" and heavy(sim)  # The kit's own ward comes first then.
        return [hit(sim, stat, skill), *rest] if mode != "defend" and not blow and when(sim) else rest

    name = " ".join(w if w in ("in", "of", "the") else w.capitalize() for w in skill.split("_"))
    return replace(
        base, name=name, skills=(*base.skills, skill), policy=moves, says=f"{says}; else as {base.name}",
        today=False, path=True, against=base.name, point=point,
    )  # fmt: skip


def _today(name: str, affinity: str, attack: str, ward: str | None, stat: str = "intellect") -> Kit:
    """An affinity's row of `balance_kits.KITS`, for a joined skill to stand beside."""
    skills = (attack, ward) if ward else (attack,)
    return Kit(f"{name} today", affinity, skills, plain(attack, ward), "", stat=stat)


_HIDDEN = next(k for k in shadow.KITS if k.name == "Hidden")
_DEEP_COLD = next(k for k in frost.KITS if k.name == "Deep cold")
_FROST = _today("Frost", "frost", "rime_dart", "frost_shell")
_SPIRIT = _today("Spirit", "spirit", "y_ghost_touch", None, "resolve")
_KNOT = next(k for k in binding.KITS if k.name == "A knot that tightens")
_CUTS = blood.KITS[0]  # Bleeding Cuts with Thick Blood: its foes bleed.
_STORM = _today("Storm", "storm", "spark_bolt", "static_skin", "agility")
_GROWTH = _today("Growth", "growth", "thorn_spray", "barkskin", "presence")
_LIFE = _today("Life", "life", "lifesear", "hearthward", "resolve")
_STONE = _today("Stone", "stone", "rock_fist", "granite_hide", "vigor")
_IRON = _today("Iron", "iron", "tempered_edge", "iron_skin", "vigor")
_LIGHT = _today("Light", "light", "glare", "bright_ward", "resolve")
_SPACE = _today("Space", "space", "rend", "bent_path", "agility")
_MIND = _today("Mind", "mind", "dread_word", "foreseen_blow")
_SONG = _today("Song", "song", "cracking_note", "steady_note", "presence")

KITS = (
    _with(_HIDDEN, "blinding_gust", "Blinding Gust for a heavy blow or a crowd", _crowd, wards=True,
          point=("control",)),
    _with(_GROWTH, "scatter_seeds", "Scatter Seeds on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_FROST, "frozen_lightning", "Frozen Lightning on a cold foe", _cold),
    _with(_STORM, "electrify_water", "Electrify Water on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_IRON, "molten_blade", "Molten Blade on a foe that needs more than a hit", _tough),
    _with(_STONE, "molten_floor", "Molten Floor for a heavy blow or a crowd", _crowd, wards=True),
    _with(_DEEP_COLD, "deadly_frost", "Deadly Frost on a foe that needs more than a hit", _tough),
    _with(_LIFE, "healing_rain", "Healing Rain under half HP and for a heavy blow", _under(50), wards=True,
          point=("sustain",)),
    _with(_STONE, "wall_of_roots", "Wall of Roots for a heavy blow or a crowd", _crowd, wards=True),
    _with(_CUTS, "blood_hunt", "Blood Hunt on a bleeding foe, or when wounded", _bleeding),
    _with(_SPIRIT, "ghost_pack", "Ghost Pack whenever it is ready", wards=True),
    _with(_LIGHT, "cruel_mirror", "Cruel Mirror on a foe that needs more than a hit", _tough),
    _with(_LIFE, "second_dawn", "Second Dawn under 30 % HP and for a heavy blow", _under(30), wards=True,
          point=("sustain",)),
    _with(_HIDDEN, "shadow_ambush", "Shadow Ambush whenever it is ready"),
    _with(_SPACE, "pin_in_place", "Pin in Place on a foe that needs more than a hit", _tough),
    _with(_MIND, "haunting_tune", "Haunting Tune on several foes, or one that needs more than a hit",
          _crowd_or_tough),
    _with(_SONG, "spirit_choir", "Spirit Choir whenever it is ready", wards=True),
    _with(_CUTS, "life_harvest", "Life Harvest on a bleeding foe, or one that a hit fells", _ripe),
    _with(_KNOT, "chain_two_foes", "Chain Two Foes on several foes", _crowd),
)  # fmt: skip
