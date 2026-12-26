"""Time's paths: turns borrowed and paid back, and a foe that repeats itself (MF15.S9, D-247)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit, step

from pantheon.engine.combat import blow_percent
from pantheon.engine.own.time import DAYS, PAY, TAKE, TRY, owed, repeating
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]

_PLAIN = ("slow_motion", "slow_air")
_BORROW = ("borrow_a_turn", "buy_time", "steal_time")
_LOOP = ("once_more", "break_the_loop")
_ATTACKS = ("too_late", "already_there", "lightning_twice", "early_grave")


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _quiet(sim: Simulation) -> bool:
    """No foe can hurt the character this turn."""
    return not any(blow_percent(sim.state, sim.rules.data, f) for f in _fight(sim).reachable)


def _tough(sim: Simulation) -> bool:
    return first(sim).hits_left > 1


def _left(sim: Simulation) -> int:
    return sum(f.hits_left for f in _fight(sim).reachable)


def _today(sim: Simulation, stat: str, mode: str) -> list[Move]:
    slow = guard(stat, "slow_air")
    if mode == "defend":
        return [slow, {"move": "guard", "stat": stat}]
    warding = [slow, {"move": "guard", "stat": stat}] if mode == "fight" and heavy(sim) else []
    return [*warding, hit(sim, stat, "slow_motion")]


def _borrow(*, everything: bool, loops: bool = False) -> Policy:
    """Borrow while there is more to do than one move does, and pay on a turn in which nothing comes."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        usual, state = _today(sim, stat, mode), sim.state
        if mode == "defend":
            return usual
        second, owes = _fight(sim).extra_move, owed(state)
        looped = loops and all(repeating(state, sim.rules.data, f) for f in _fight(sim).reachable)
        if owes and not second and (_quiet(sim) or looped):
            return [{"move": "guard", "stat": stat, "choice": PAY}]
        blow = usual
        if loops and repeating(state, sim.rules.data, first(sim)):
            blow = [hit(sim, stat, "break_the_loop"), *usual]
        elif everything and _tough(sim) and owes:
            blow = [hit(sim, stat, "steal_time"), *usual]
        if mode == "fight" and heavy(sim) and (second or owes):
            return [*([guard(stat, "buy_time")] if everything else []), *usual]
        if second or owes or _left(sim) < 2:
            return blow
        return [hit(sim, stat, "borrow_a_turn"), *blow]

    return moves


def _loop(*, everything: bool) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        usual, foe = _today(sim, stat, mode), first(sim)
        again = {**guard(stat, "once_more"), "target": foe.id}
        if mode == "defend":
            return [again, *usual] if foe.intent != "heavy" else usual
        done = repeating(sim.state, sim.rules.data, foe)
        if everything and done and _tough(sim):
            return [hit(sim, stat, "break_the_loop"), *usual]
        if mode == "fight" and heavy(sim) and not done:
            return usual
        return [hit(sim, stat, "slow_motion")]

    return moves


def _with(skill: str, then: Policy = _today, *, warding: bool = False) -> Policy:
    """Uses one skill whenever it is ready, or for a heavy blow, and goes on as before."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        usual = then(sim, stat, mode)
        if skill in _ATTACKS:
            fits = mode != "defend" and _tough(sim)
            return [hit(sim, stat, skill), *usual] if fits else usual
        if warding and mode == "fight" and not heavy(sim):
            return usual
        return [step(sim, stat, skill), *usual]

    return moves


def _again(sim: Simulation, stat: str, mode: str) -> list[Move]:
    usual = _today(sim, stat, mode)
    up = _fight(sim).own.get(TRY)
    return usual if up or not (mode == "defend" or heavy(sim)) else [guard(stat, "try_again"), *usual]


def _days(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Lets the days gather from the first turn, and takes them at their full worth, or when it is close."""
    usual, since = _today(sim, stat, mode), _fight(sim).own.get(DAYS)
    if since is None:
        return [{"move": "cast", "stat": stat, "skill": "days_of_healing"}, *usual]
    waited, share = _fight(sim).exchange - since, sim.state.hp / sim.state.max_hp
    due = share < (0.85 if waited >= 4 else 0.3 if waited else 0)
    return [m for move in usual for m in (*([{**move, "choice": TAKE}] if due else []), move)]


def _heal(sim: Simulation, stat: str, mode: str) -> list[Move]:
    usual = _today(sim, stat, mode)
    low = sim.state.hp / sim.state.max_hp < 0.75
    return [{"move": "cast", "stat": stat, "skill": "heal_ahead"}, *usual] if low else usual


def _still(then: Policy = _today) -> Policy:
    """Stops a foe with hits left, then hits it as often as it can while it stands still."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        usual, foe = then(sim, stat, mode), first(sim)
        fits = not _fight(sim).extra_move and (mode == "defend" or foe.hits_left > 1)
        stop = {"move": "cast", "stat": stat, "skill": "stand_still", "target": foe.id}
        return [stop, *usual] if fits else usual

    return moves


def _joined(name: str, skill: str, says: str, moves: Policy) -> Kit:
    return Kit(name, "time", (*_PLAIN, skill), moves, f"{says}, then as Time today", stat="resolve",
               path=True, without="Time today")  # fmt: skip


def _path(name: str, skills: tuple[str, ...], moves: Policy, says: str, **more: str) -> Kit:
    return Kit(name, "time", (*_PLAIN, *skills), moves, says, stat="resolve", path=True, **more)


def _one(name: str, skill: str, says: str, moves: Policy) -> Kit:
    return Kit(name, "time", (*_PLAIN, skill), moves, f"{says}, then as Time today", stat="resolve",
               aside=True)  # fmt: skip


_HOUR = ("set_the_hour",)


def _hour(sim: Simulation, stat: str, mode: str) -> list[Move]:
    usual, foe = _today(sim, stat, mode), first(sim)
    sets = mode != "defend" and foe.hits_left > 2 and "hour" not in foe.own
    return [hit(sim, stat, "set_the_hour"), *usual] if sets else usual


_BOTH = _borrow(everything=True, loops=True)
_ALL = (*_BORROW, *_LOOP)
_PAYS = "pays on a turn in which nothing can hurt you"
KITS: tuple[Kit, ...] = (
    Kit("Time today", "time", _PLAIN, _today, "Slow Motion over and over, and Slow Air for a heavy blow",
        stat="resolve", today=True),
    _path("Borrowed Turns", _BORROW, _borrow(everything=True),
          f"Borrow a Turn, then Steal Time; {_PAYS}; Buy Time for a heavy blow"),
    _path("Borrowed Turns, Common", ("borrow_a_turn",), _borrow(everything=False),
          f"Borrow a Turn; {_PAYS}"),
    _path("Time Loop", _LOOP, _loop(everything=True), "Break the Loop on every foe that repeats itself"),
    _path("Time Loop, Common", ("once_more",), _loop(everything=False), "Lets each hit make it repeat"),
    _path("Borrowed Turns and Time Loop", _ALL, _BOTH,
          "The first kit, with Break the Loop, and pays while every foe repeats itself"),
    Kit("Borrowed Turns and Time Loop, apart", "time", (*_PLAIN, *_ALL), _BOTH,
        "The same; the paths never meet", stat="resolve", aside=True, apart="Borrowed Turns and Time Loop"),
    _path("Borrowed Turns and Stand Still", (*_BORROW, "stand_still"), _still(_borrow(everything=True)),
          "Stand Still on a foe with hits left, then the first kit"),
    _one("Too Late", "too_late", "Too Late on a foe with hits left", _with("too_late")),
    _one("Skip Ahead", "skip_ahead", "Skip Ahead for a heavy blow", _with("skip_ahead", warding=True)),
    _one("Days of Healing", "days_of_healing", "Takes the days at their full worth, or when low", _days),
    _one("Slow Air, always", "slow_air", "Slow Air whenever it is ready", _with("slow_air")),
    _one("Not Yet", "not_yet", "Not Yet for a heavy blow", _with("not_yet", warding=True)),
    _one("Stand Still", "stand_still", "Stand Still on a foe with hits left", _still()),
    _one("Try Again", "try_again", "Try Again for a heavy blow, while none waits", _again),
    _joined("Already There", "already_there", "Already There whenever it is ready", _with("already_there")),
    _joined("Lightning Twice", "lightning_twice", "Lightning Twice on a foe with hits left",
         _with("lightning_twice")),
    _joined("Heal Ahead", "heal_ahead", "Heal Ahead below 75 % HP", _heal),
    _path("Early Grave", (*_HOUR, "early_grave"), _with("early_grave", _hour),
          "Set the Hour on a foe with 3 hits or more, and Early Grave whenever it is ready",
          without="The Hour, with Time"),
    _path("The Hour, with Time", _HOUR, _hour, "Set the Hour on a foe with 3 hits or more, then as today"),
    _joined("Seen It Before", "seen_it_before", "Seen It Before for a heavy blow",
         _with("seen_it_before", warding=True)),
)  # fmt: skip
