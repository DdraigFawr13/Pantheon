"""Illusion's paths: doubles that foes strike at, and attacks that aren't there (MF15.S6, D-247)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine import answers
from pantheon.engine.magic import guarding
from pantheon.engine.own.illusion import BACK, FOOLED, TOWARD, WAITS
from pantheon.engine.state import Fight, Foe
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]

_LASTING = ("shimmer", "nothing_is_real", "false_crowd")


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _plain(stat: str) -> Move:
    return {"move": "guard", "stat": stat}


def _doubles(sim: Simulation) -> int:
    return _fight(sim).counts.get("double", 0)


def _runs(sim: Simulation, skill: str) -> bool:
    """Whether a block that lasts still works next turn."""
    return _fight(sim).own.get(skill, 0) > _fight(sim).exchange


def _at(sim: Simulation, stat: str, skill: str, foe: Foe) -> Move:
    return {**hit(sim, stat, skill), "target": foe.id}


def _shut(sim: Simulation) -> bool:
    """The only foe there is hides behind its guard, so that an attack is wasted."""
    foe = first(sim)
    fooled = foe.own.get(WAITS) == _fight(sim).exchange  # It guards against False Blade's second one.
    return len(_fight(sim).reachable) == 1 and guarding(sim.rules.data, foe) and not fooled


def _today(sim: Simulation, stat: str, mode: str) -> list[Move]:
    blur, blade = guard(stat, "shimmer"), hit(sim, stat, "false_blade")
    if mode == "defend":
        return [blur]
    idle = _shut(sim) and not _runs(sim, "shimmer")
    return [*([blur] if mode == "fight" and (heavy(sim) or idle) else []), blade]


def _pit(back: bool) -> Policy:
    """False Pit instead of False Blade. `back`: away with it while others are about."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        held = answers.asked(sim.state)
        if held is not None:
            choice = BACK if back else TOWARD
            return [
                {"move": "attack", "stat": stat, "target": held.target, "skill": held.skill, "choice": choice}
            ]
        found = _today(sim, stat, mode)
        return [*found[:-1], hit(sim, stat, "false_pit")] if mode != "defend" else found

    return moves


def _double(together: bool, false: bool = False) -> Policy:
    """Doubles up for a heavy blow, when there are none, and while a foe hides behind its guard."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        make, blur = guard(stat, "make_doubles"), guard(stat, "shimmer")
        if mode == "defend":
            return [make, blur]
        foe, held, found = first(sim), _doubles(sim), []
        if mode == "fight" and (heavy(sim) or (not held and (foe.hits_left > 1 or _shut(sim)))):
            found.append(make)
            found += [blur] if heavy(sim) else []
        if together and held and 1 < foe.hits_left <= held + 1 and not _shut(sim):
            found.append(hit(sim, stat, "strike_together"))
        if false:
            found += _fooling(sim, stat, mode, most=1)
        return [*found, hit(sim, stat, "false_blade")]

    return moves


def _fooling(sim: Simulation, stat: str, mode: str, most: int = 2, everyone: bool = True) -> list[Move]:
    """Fool a foe about to hit hard, and one with more hits left than a real hit takes; the others with it."""
    up, foe = _fight(sim).reachable, first(sim)
    big = next((f for f in up if f.intent == "heavy" and f.own.get(FOOLED, 0) < 2 and f.hits_left > 1), None)
    if big is not None and mode == "fight":
        return [_at(sim, stat, "false_attack", big)]
    fooled = foe.own.get(FOOLED, 0)
    if fooled >= most or foe.hits_left <= max(2, 1 + fooled):
        return []
    bare = [f for f in up if not f.own.get(FOOLED) and f.hits_left > 1]
    wide = [hit(sim, stat, "fool_them_all")] if everyone and len(bare) > 1 else []
    return [*wide, hit(sim, stat, "false_attack")]


def _fool(everyone: bool) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        blur, foe = guard(stat, "shimmer"), first(sim)
        if mode == "defend":
            return [*([hit(sim, stat, "false_attack")] if foe.own.get(FOOLED, 0) < 2 else []), blur]
        found = _fooling(sim, stat, mode, everyone=everyone)
        return [*found, *_today(sim, stat, mode)]

    return moves


def _with(skill: str) -> Policy:
    """One more skill whenever it is ready and has something to do, then as Illusion today."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe = _today(sim, stat, mode), first(sim)
        many, tough = len(_fight(sim).reachable) > 1, foe.hits_left > 1
        if skill == "play_dead":
            dead: Move = {"move": "flee", "stat": stat, "skill": skill}
            return [dead, *found] if mode == "defend" or heavy(sim) else found
        if skill in (*_LASTING, "bend_the_light"):
            return [guard(stat, skill), *found] if mode == "defend" or heavy(sim) else found
        others = [f for f in _fight(sim).reachable if f is not foe and f.intent != "guard"]
        when = {"see_and_believe": tough, "wrong_face": bool(others)}.get(skill, many)
        attack = [hit(sim, stat, skill)] if when and mode != "defend" else []
        return [*attack, *found]

    return moves


def _hidden(joined: bool) -> Policy:
    """Which One Is You beside Shadow's Hidden, without and with the skill that joins them."""
    base = _double(together=True)

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = base(sim, stat, mode)
        hide: Move = {"move": "flee", "stat": stat, "skill": "hide_among_doubles"}
        return [hide, *found] if joined and (mode == "defend" or heavy(sim)) else found

    return moves


_PLAIN = ("false_blade", "shimmer")
_DOUBLES, _FALSE = ("make_doubles", "strike_together"), ("false_attack", "fool_them_all")


def _path(name: str, skills: tuple[str, ...], moves: Policy, says: str) -> Kit:
    return Kit(name, "illusion", (*_PLAIN, *skills), moves, says, stat="presence", path=True)


def _one(name: str, skill: str, says: str, moves: Policy | None = None) -> Kit:
    return Kit(name, "illusion", (*_PLAIN, skill), moves or _with(skill), f"{says}, then as Illusion today",
               stat="presence", aside=True)  # fmt: skip


def _joined(name: str, skill: str, says: str) -> Kit:
    return Kit(name, "illusion", (*_PLAIN, skill), _with(skill), f"{says}, then as Illusion today",
               without="Illusion today", stat="presence", path=True)  # fmt: skip


_MAKE = "Make Doubles for a heavy blow, or when there are none"
_TOGETHER = "Strike Together when that fells a foe"
_TWICE = "False Attack on a foe about to hit hard, and twice on one with many hits left"
_BOTH = f"{_MAKE}, {_TOGETHER}, and False Attack once on a foe with many hits left"
KITS: tuple[Kit, ...] = (
    Kit("Illusion today", "illusion", _PLAIN, _today,
        "False Blade over and over, and Shimmer for a heavy blow or while the only foe blocks",
        stat="presence", today=True),
    _one("False Pit", "false_pit", "False Pit in place of False Blade, always toward you", _pit(back=False)),
    _one("False Pit, back", "false_pit", "The same, and back while another foe is about", _pit(back=True)),
    _path("Which One Is You", _DOUBLES, _double(together=True), f"{_MAKE}, and {_TOGETHER}"),
    _path("Which One Is You, Common", _DOUBLES[:1], _double(together=False), _MAKE),
    _path("Real or False", _FALSE, _fool(everyone=True), f"{_TWICE}, and Fool Them All into a crowd"),
    _path("Real or False, Common", _FALSE[:1], _fool(everyone=False), _TWICE),
    _path("Which One Is You and Real or False", (*_DOUBLES, *_FALSE), _double(True, false=True), _BOTH),
    Kit("Which One Is You and Real or False, apart", "illusion", (*_PLAIN, *_DOUBLES, *_FALSE),
        _double(True, false=True), "The same; the paths never meet", stat="presence", aside=True,
        apart="Which One Is You and Real or False"),
    _one("Play Dead", "play_dead", "Play Dead for the first heavy blow"),
    _one("False Arrows", "false_arrows", "False Arrows into a crowd"),
    _one("Wrong Face", "wrong_face", "Wrong Face whenever another foe is about to attack"),
    _one("False Crowd", "false_crowd", "False Crowd for the first heavy blow"),
    _one("Nothing Is Real", "nothing_is_real", "Nothing Is Real for the first heavy blow"),
    _joined("See and Believe", "see_and_believe", "See and Believe on a foe with more than 1 hit left"),
    _joined("Bend the Light", "bend_the_light", "Bend the Light for a heavy blow"),
    _joined("False Fire", "false_fire", "False Fire into a crowd"),
    Kit("Hide Among Doubles", "illusion", (*_PLAIN, *_DOUBLES, "hide_among_doubles"), _hidden(joined=True),
        "Hide Among Doubles for a heavy blow, then as Which One Is You", without="Which One Is You",
        stat="presence", path=True),
)  # fmt: skip
