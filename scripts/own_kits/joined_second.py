"""The second 20 joined skills (MP3.S12, D-199), each added to a kit that already stands: it is held to
the band of its affinity's `today` row, and beats the kit it was added to (`without`) in something."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from kit_base import Kit, Move, first, heavy, hit, plain, step

from own_kits import beast, flame, growth, iron, shadow, space, spirit, storm
from pantheon.engine.own.binding import tied_foes
from pantheon.engine.own.frost import is_cold
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation

Policy = Callable[[Simulation, str, str], list[Move]]
When = Callable[[Simulation, str], bool]  # (sim, mode): whether the joined skill comes first now.


def _use(sim: Simulation, stat: str, skill: str) -> Move:
    form = next(s.form for s in sim.rules.data.skills if s.id == skill)
    return hit(sim, stat, skill) if form in ("bolt", "strike") else step(sim, stat, skill)


def _adding(policy: Policy, skill: str, when: When) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        return [*([_use(sim, stat, skill)] if when(sim, mode) else []), *policy(sim, stat, mode)]

    return moves


def _behind(policy: Policy, skill: str, when: When) -> Policy:
    """The joined skill as one more guard, for a heavy blow that comes while the kit's own ones wait."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = policy(sim, stat, mode)
        if not when(sim, mode):
            return found
        wards = [m for m in found if m["move"] != "attack"]
        return [*wards, _use(sim, stat, skill), *(m for m in found if m["move"] == "attack")]

    return moves


def _to(
    base: Kit,
    name: str,
    skill: str,
    when: When,
    says: str,
    add: Callable[..., Policy] = _adding,
    point: tuple[str, ...] = (),
) -> Kit:
    """This kit with a joined skill added."""
    return replace(
        base, name=name, skills=(*base.skills, skill), policy=add(base.policy, skill, when),
        says=f"{says}, then as {base.name}", without=base.name, aside=False, path=True,
        point=point,
    )  # fmt: skip


def _named(kits: tuple[Kit, ...], name: str) -> Kit:
    return next(k for k in kits if k.name == name)


# When each is used ------------------------------------------------------------------------------------------


def _count(sim: Simulation, count: str) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get(count, 0)


def _attack(sim: Simulation, mode: str) -> bool:
    """Whenever it is ready and no blow has to be guarded against."""
    return mode != "defend" and not (mode == "fight" and heavy(sim))


def _tough(sim: Simulation, mode: str) -> bool:
    """The same, on a foe that needs more than a hit."""
    return _attack(sim, mode) and first(sim).hits_left > 1


def _danger(sim: Simulation, mode: str) -> bool:
    """In place of the ward, for a heavy blow."""
    return mode == "defend" or (mode == "fight" and heavy(sim))


def _from_sight(sim: Simulation, mode: str) -> bool:
    assert sim.state.fight is not None
    return _tough(sim, mode) and not sim.state.fight.own.get("hidden")


def _frightening(sim: Simulation, mode: str) -> bool:
    """For a heavy blow too: whoever is frightened does not land it."""
    return mode != "defend" and (first(sim).hits_left > 1 or (mode == "fight" and heavy(sim)))


def _chilling(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Light and Frost: Cold Wave on several foes, Deep Chill to open on one that will stand, then Glare."""
    fight = sim.state.fight
    assert fight is not None
    see = [step(sim, stat, "reveal_attack"), {"move": "guard", "stat": stat}]
    if mode == "defend":
        return see
    warm = [f for f in fight.reachable if not is_cold(f)]
    wave = [hit(sim, stat, "cold_wave")] if len(warm) > 1 else []
    chill = [hit(sim, stat, "deep_chill")] if first(sim) in warm and first(sim).hits_left > 2 else []
    return [*(see if mode == "fight" and heavy(sim) else []), *wave, *chill, hit(sim, stat, "glare")]


def _to_light(sim: Simulation, mode: str) -> bool:
    """Where Glare would show less: on a cold foe whose weak spot it uses, or with others cold."""
    fight, foe = sim.state.fight, first(sim)
    assert fight is not None
    again = foe.own.get("weak_spot") and is_cold(foe) and foe.hits_left > 2
    others = [f for f in fight.reachable if f is not foe and is_cold(f) and not f.own.get("weak_spot")]
    return _attack(sim, mode) and bool(again or others)


def _tying(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Light and Binding: tie two foes together, or the last one to you, then Glare."""
    see = [step(sim, stat, "reveal_attack"), {"move": "guard", "stat": stat}]
    if mode == "defend":
        return see
    crowd, tough = len(_foes(sim)) > 1, first(sim).hits_left > 1
    tie = [hit(sim, stat, "tie_together" if crowd else "shared_skin")] if tough and not _is_tied(sim) else []
    return [*(see if mode == "fight" and heavy(sim) else []), *tie, hit(sim, stat, "glare")]


def _foes(sim: Simulation) -> list[Foe]:
    assert sim.state.fight is not None
    return sim.state.fight.reachable


def _is_tied(sim: Simulation) -> bool:
    return first(sim) in tied_foes(sim.state, sim.rules.data)


def _telling(sim: Simulation, mode: str) -> bool:
    """On a tied foe: where its weak spot is used up by this hit, or another tied one does not show."""
    dark = [f for f in tied_foes(sim.state, sim.rules.data) if not f.own.get("weak_spot")]
    again = first(sim).own.get("weak_spot") and first(sim).hits_left > 2
    return _attack(sim, mode) and _is_tied(sim) and bool(again or [f for f in dark if f is not first(sim)])


def _singing(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Storm and Song: notes that differ once a charge is held, a chorus on a crowd, and else as Charge."""
    fight = sim.state.fight
    assert fight is not None
    found, verses = STATIC.policy(sim, stat, mode), _count(sim, "verse")
    if mode == "defend" or (mode == "fight" and heavy(sim)):
        return found
    chorus = [hit(sim, stat, "resounding_chorus")] if verses >= 2 and len(fight.reachable) > 1 else []
    note = "right_note" if fight.own_words.get("last_song") == "cracking_note" else "cracking_note"
    sings = verses < 3 and _count(sim, "static") > 0
    return [*chorus, *([hit(sim, stat, note)] if sings else []), *found]


def _twice(sim: Simulation, mode: str) -> bool:
    """Whenever it is ready, as the first of two moves."""
    assert sim.state.fight is not None
    return not sim.state.fight.extra_move and mode != "defend"


def _with_them(sim: Simulation, mode: str) -> bool:
    """For a heavy blow, once the spirits stand."""
    assert sim.state.fight is not None
    return _danger(sim, mode) and "asks" in sim.state.fight.own_words


def _walking(sim: Simulation, mode: str) -> bool:
    """As Waking Nightmare, while no foe is far."""
    assert sim.state.fight is not None
    return _frightening(sim, mode) and not any(f.far for f in sim.state.fight.standing)


def _metal_rooted(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Both paths Iron Mountain is for: Metal you forge, and Waiting Strike at once after a guard."""
    fight = sim.state.fight
    assert fight is not None
    found = METAL.policy(sim, stat, mode)
    waited = fight.own.get("guards", 0) and first(sim).hits_left > 1 and mode != "defend"
    wards = [m for m in found if m["move"] != "attack"]
    strike = [hit(sim, stat, "waiting_strike")] if waited else []
    return [*wards, *strike, *(m for m in found if m["move"] == "attack")]


def _once_down(sim: Simulation, mode: str) -> bool:
    assert sim.state.fight is not None
    return mode != "offense" and sim.state.fight.body is None


def _hurt(sim: Simulation, mode: str) -> bool:
    return mode == "defend" or (mode == "fight" and (heavy(sim) or sim.state.hp * 2 < sim.state.max_hp))


def _forged(sim: Simulation, mode: str) -> bool:
    return _attack(sim, mode) and _count(sim, "metal") >= 2


FIRE, SEED = _named(flame.KITS, "A fire you feed"), _named(growth.KITS, "A seed that doubles")
DARK, STATIC = _named(shadow.KITS, "Hidden"), _named(storm.KITS, "Charge")
DOORS, ASKING = _named(space.KITS, "Portals"), _named(spirit.KITS, "Spirits that ask")
WILD, METAL = _named(beast.KITS, "Frenzy"), _named(iron.KITS, "Metal you forge")
COLD = Kit("Light on the cold", "light", ("glare", "reveal_attack", "deep_chill", "cold_wave"), _chilling,
    "Cold Wave on several foes, Deep Chill to open on one with three hits or more, Glare on the rest, and "
    "Reveal Attack or a plain guard for a heavy blow", stat="resolve", aside=True)  # fmt: skip
FIRM = Kit("Metal, rooted", "iron", (*METAL.skills, "hold_firm", "waiting_strike"), _metal_rooted,
    "as Metal you forge, with Waiting Strike after any guard; Hold Firm is not used", stat="vigor",
    aside=True)  # fmt: skip
TIED = Kit("Light on the tied", "light", ("glare", "reveal_attack", "tie_together", "shared_skin"), _tying,
    "Tie Together on several foes or Shared Pain on one, then Glare, and Reveal Attack or a plain guard for "
    "a heavy blow", stat="resolve", aside=True)  # fmt: skip
SUNG = Kit("Charge and verses", "storm", (*STATIC.skills, "cracking_note", "right_note", "resounding_chorus"),
    _singing, "Shatter Note and Piercing Note by turns once a charge is held, up to 3 verses, Resounding "
    "Chorus on a crowd at 2, else as Charge", stat="agility", aside=True)  # fmt: skip
KITS = (
    _to(FIRE, "Burning Gale", "burning_gale", _attack, "Burning Gale whenever it is ready"),
    _to(SEED, "Water the Seed", "water_the_seed", _danger,
        "Water the Seed for a heavy blow while Healing Bark waits", _behind),
    _to(DARK, "Frozen Shadow", "frozen_shadow", _from_sight,
        "Frozen Shadow on a foe that needs more than a hit, when not hidden"),
    _to(STATIC, "Draw the Lightning", "draw_the_lightning", _danger,
        "Draw the Lightning for a heavy blow while Static Skin waits", _behind),
    SUNG,
    _to(SUNG, "Storm Song", "storm_song", _danger,
        "Storm Song for a heavy blow while Static Skin waits", _behind),
    Kit("Mudslide", "stone", ("rock_fist", "granite_hide", "mudslide"),
        _adding(plain("rock_fist", "granite_hide"), "mudslide", _attack),
        "Mudslide whenever it is ready, then as Stone today",
        without="Stone today", stat="vigor", path=True),
    COLD,
    _to(COLD, "Ice Lens", "ice_lens", _to_light,
        "Ice Lens on a cold foe whose weak spot it uses, or while others are cold"),
    TIED,
    _to(TIED, "Sworn Truth", "sworn_truth", _telling,
        "Sworn Truth on a tied foe whose weak spot it uses, or while another tied one shows none"),
    Kit("Swear in Blood", "blood", ("blood_lash", "thick_blood", "swear_in_blood"),
        _adding(plain("blood_lash", "thick_blood"), "swear_in_blood", _danger),
        "Swear in Blood for a heavy blow, then as Blood today",
        without="Blood today", stat="vigor", path=True),
    _to(DOORS, "Everywhere at Once", "everywhere_at_once", _twice, "Everywhere at Once whenever it is ready"),
    _to(ASKING, "Bright Spirits", "bright_spirits", _with_them,
        "Bright Spirits for a heavy blow", point=("sustain",)),
    Kit("Endless Hallway", "mind", ("dread_word", "foreseen_blow", "endless_hallway"),
        _adding(plain("dread_word", "foreseen_blow"), "endless_hallway", _walking),
        "Endless Hallway on a foe that needs more than a hit or shows a heavy blow, then as Mind today",
        without="Mind today", path=True, point=("control",)),
    Kit("Life for Life", "life", ("lifesear", "hearthward", "life_for_life"),
        _adding(plain("lifesear", "hearthward"), "life_for_life", _attack),
        "Life for Life whenever it is ready, then as Life today",
        without="Life today", stat="resolve", path=True,
        point=("sustain",)),
    Kit("Waking Nightmare", "mind", ("dread_word", "foreseen_blow", "waking_nightmare"),
        _adding(plain("dread_word", "foreseen_blow"), "waking_nightmare", _frightening),
        "Waking Nightmare on a foe that needs more than a hit or shows a heavy blow, then as Mind today",
        without="Mind today",
        path=True, point=("control",)),
    Kit("Wake the Fallen", "spirit", ("y_ghost_touch", "wake_the_fallen"),
        _adding(plain("y_ghost_touch"), "wake_the_fallen", _once_down),
        "Wake the Fallen once a foe has fallen, whenever it is ready, then as Spirit today",
        without="Spirit today", stat="resolve",
        path=True, crowd=True),
    _to(WILD, "Overgrown Beast", "overgrown_beast", _danger,
        "Overgrown Beast for a heavy blow"),
    _to(WILD, "War Howl", "war_howl", _danger,
        "War Howl for a heavy blow", point=("control",)),
    FIRM,
    _to(FIRM, "Iron Mountain", "iron_mountain", _danger, "Iron Mountain for a heavy blow"),
    Kit("Rise from the Ashes", "life", ("lifesear", "hearthward", "rise_from_the_ashes"),
        _adding(plain("lifesear", "hearthward"), "rise_from_the_ashes", _hurt),
        "Rise from the Ashes once, for a heavy blow or under half HP, then as Life today",
        without="Life today", stat="resolve", path=True, point=("sustain",)),
    _to(METAL, "Iron in the Blood", "iron_in_the_blood", _forged, "Iron in the Blood from 2 metal"),
)  # fmt: skip
