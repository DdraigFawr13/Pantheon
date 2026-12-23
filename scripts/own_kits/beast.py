"""Beast's two paths: frenzy, and hunger (MP3.S6, D-199)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation

Policy = Callable[[Simulation, str, str], list[Move]]


def _strikes(sim: Simulation, stat: str) -> list[Move]:
    """Release Frenzy on a foe that needs more than a hit, else Build Frenzy."""
    fight = sim.state.fight
    assert fight is not None
    ready = fight.counts.get("frenzy", 0) >= 2 and first(sim).hits_left > 1
    release = [hit(sim, stat, "release_frenzy")] if ready else []
    return [*release, hit(sim, stat, "build_frenzy"), hit(sim, stat, "rending_claws")]


def _bites(sim: Simulation, stat: str) -> list[Move]:
    """Savage Bite on a foe one hit from falling or while hurt, else Rending Claws."""
    bite = first(sim).hits_left == 1 or sim.state.hp * 10 < sim.state.max_hp * 7
    return [*([hit(sim, stat, "savage_bite")] if bite else []), hit(sim, stat, "rending_claws")]


def _path(strikes: Callable[[Simulation, str], list[Move]], eats: bool) -> Policy:
    """The strikes; for a heavy blow Devour while a foe lies uneaten (it is refused otherwise), else Hide."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        wards = [*([guard(stat, "devour")] if eats else []), guard(stat, "thick_hide")]
        if mode == "defend":
            return wards
        return [*(wards if mode == "fight" and heavy(sim) else []), *strikes(sim, stat)]

    return moves


def _with_wolf(policy: Policy) -> Policy:
    """The wolf whenever none stands, then the policy."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        return [*([] if sim.state.fight.body else [guard(stat, "call_a_wolf")]), *policy(sim, stat, mode)]

    return moves


def _plain(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Beast as it was: Rending Claws, and Thick Hide for a heavy blow."""
    hide = guard(stat, "thick_hide")
    if mode == "defend":
        return [hide]
    return [*([hide] if mode == "fight" and heavy(sim) else []), hit(sim, stat, "rending_claws")]


def _meal(sim: Simulation, stat: str) -> list[Move]:
    """Both paths: as Frenzy, so that Devour has foes to eat, and Savage Bite to heal under half HP."""
    hurt = sim.state.hp * 2 < sim.state.max_hp
    bite = [hit(sim, stat, "savage_bite")] if hurt and first(sim).hits_left == 1 else []
    return [*bite, *_strikes(sim, stat)]


_FRENZY = ("rending_claws", "thick_hide", "build_frenzy", "release_frenzy")
_HUNGER = ("rending_claws", "thick_hide", "devour", "savage_bite")
_ALL = (*_FRENZY, "devour", "savage_bite")
_WOLF = "Wolf with Thick Hide"
_SAYS = (
    "Savage Bite on a foe one hit from falling while under half HP, Release Frenzy with 2 frenzy or more, "
    "Build Frenzy; for a heavy blow Devour while a foe lies uneaten, else Thick Hide"
)
KITS = (
    Kit("Frenzy", "beast", _FRENZY, _path(_strikes, eats=False),
        "Release Frenzy with 2 frenzy or more on a foe that needs more than a hit, else Build Frenzy; Thick "
        "Hide for a heavy blow", stat="vigor", path=True),
    Kit("Hunger", "beast", _HUNGER, _path(_bites, eats=True),
        "Savage Bite on a foe one hit from falling or under 70 % HP, Rending Claws on the rest; for a heavy "
        "blow Devour while a foe lies uneaten, else Thick Hide", stat="vigor", path=True),
    Kit("Hunger, 3 meals", "beast", _HUNGER, _path(_bites, eats=True),
        "as Hunger, with 3 meals held from the start", stat="vigor", path=True, meals=3),
    Kit("Frenzy and hunger", "beast", _ALL, _path(_meal, eats=True), _SAYS, stat="vigor", path=True),
    Kit("Frenzy and hunger, apart", "beast", _ALL, _path(_meal, eats=True), _SAYS + "; the paths never meet",
        stat="vigor", aside=True, apart="Frenzy and hunger"),
    # Against MP2.S11's wolf: it wins every fight by itself, so what a path adds is read against it.
    Kit(_WOLF, "beast", ("rending_claws", "thick_hide", "call_a_wolf"), _with_wolf(_plain),
        "Call a Wolf whenever none stands, then as Beast today; no path", stat="vigor", aside=True),
    Kit("Frenzy with a wolf", "beast", (*_FRENZY, "call_a_wolf"), _with_wolf(_path(_strikes, eats=False)),
        "Call a Wolf whenever none stands, then as Frenzy", stat="vigor", path=True, against=_WOLF),
    Kit("Hunger with a wolf", "beast", (*_HUNGER, "call_a_wolf"), _with_wolf(_path(_bites, eats=True)),
        "Call a Wolf whenever none stands, then as Hunger", stat="vigor", path=True, against=_WOLF),
    Kit("Hunger with a wolf, 3 meals", "beast", (*_HUNGER, "call_a_wolf"),
        _with_wolf(_path(_bites, eats=True)), "as Hunger with a wolf, with 3 meals held from the start",
        stat="vigor", path=True, against=_WOLF, meals=3),
)  # fmt: skip
