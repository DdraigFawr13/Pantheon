"""Force's paths: the force of attacks kept and given back, and hitting too hard (MF15.S2, D-247)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine import answers
from pantheon.engine.own.force import INTO, OFF_BALANCE, RIDE
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]

_THREAT = {"guard": 0, "heavy": 2}  # How hard a shown move hits; any other counts 1.


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _stored(sim: Simulation) -> int:
    return _fight(sim).counts.get("force", 0)


def _plain(stat: str) -> Move:
    return {"move": "guard", "stat": stat}


def _answered(moves: Policy) -> Policy:
    """Force Bolt's question first: into the other foe that is about to hit hardest."""

    def policy(sim: Simulation, stat: str, mode: str) -> list[Move]:
        held = answers.asked(sim.state)
        if held is None:
            return moves(sim, stat, mode)
        others = [f for f in _fight(sim).reachable if f.id != held.target and f.intent != "guard"]
        worst = max(others, key=lambda f: _THREAT.get(f.intent, 1), default=None)
        choice = f"{INTO} {worst.id}" if worst is not None else OFF_BALANCE
        return [
            {"move": "attack", "stat": stat, "target": held.target, "skill": held.skill, "choice": choice}
        ]

    return policy


def _let_go(sim: Simulation, stat: str) -> list[Move]:
    """What lets stored force out: the wave into a crowd, the release into one foe."""
    wave = [hit(sim, stat, "shockwave")] if len(_fight(sim).reachable) > 1 and _stored(sim) >= 2 else []
    big = _stored(sim) and first(sim).hits_left > 1
    return [*wave, *([hit(sim, stat, "release_force")] if big else [])]


def _keep(wall: bool) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        shut = [guard(stat, "force_wall")] if wall and (_stored(sim) >= 2 or mode == "defend") else []
        block = [*shut, guard(stat, "soften_the_blow"), _plain(stat)]
        if mode == "defend":
            return block
        return [
            *(block if mode == "fight" and heavy(sim) else []),
            *_let_go(sim, stat),
            hit(sim, stat, "force_bolt"),
        ]

    return _answered(moves)


def _swing(when: str, stored: bool = False) -> Policy:
    """All out `always`, `never`, only when it is `free`, or also to `finish` a foe."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        ride: Move = {"move": "flee", "stat": stat, "skill": "ride_the_recoil"}
        wall = [guard(stat, "force_wall")] if stored and _stored(sim) >= 2 else []
        block = [guard(stat, "soften_the_blow"), _plain(stat)]
        if mode == "defend":
            return [*wall, *([] if stored else [ride]), *block]
        shut = [*wall, ride, *block] if mode == "fight" and heavy(sim) else []
        danger = sum(_THREAT.get(f.intent, 1) for f in _fight(sim).reachable if not f.conditions.get("held"))
        free = mode == "offense" or not danger or _fight(sim).own.get(RIDE, -1) == _fight(sim).exchange - 1
        left, bolt = first(sim).hits_left, hit(sim, stat, "force_bolt")
        go = {"always": True, "never": False, "free": free, "finish": free or (danger <= 1 and left == 2)}[
            when
        ]
        out = _let_go(sim, stat) if stored else []
        if go and left > 1:
            out = [*([hit(sim, stat, "full_swing")] if left > 2 else []), *out, {**bolt, "choice": "all_out"}]
        return [*shut, *out, bolt]

    return _answered(moves)


def _today(sim: Simulation, stat: str, mode: str) -> list[Move]:
    block, bolt = guard(stat, "soften_the_blow"), hit(sim, stat, "force_bolt")
    if mode == "defend":
        return [block]
    return [*([block] if mode == "fight" and heavy(sim) else []), bolt]


def _with(skill: str) -> Policy:
    """A joined skill whenever it is ready and has something to do, then as Force today."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, tough = _today(sim, stat, mode), first(sim).hits_left > 1
        if skill in ("healing_force", "blow_them_away"):
            return [guard(stat, skill), *found] if mode == "defend" or heavy(sim) else found
        when = tough if skill == "thunder_punch" else len(_fight(sim).reachable) > 1
        return [*([hit(sim, stat, skill)] if when and mode != "defend" else []), *found]

    return _answered(moves)


def _joined(name: str, skill: str, says: str, point: tuple[str, ...] = ()) -> Kit:
    return Kit(name, "force", (*_PLAIN, skill), _with(skill), f"{says}, then as Force today",
               without="Force today", stat="vigor", path=True, point=point)  # fmt: skip


_PLAIN = ("force_bolt", "soften_the_blow")
_KEEPS, _SWINGS = ("release_force", "force_wall", "shockwave"), ("ride_the_recoil", "full_swing")
_WALL = "Force Wall from 2 stored force or else Soften the Blow for a heavy blow"
_LETS_GO = "Shockwave into a crowd, Release Force into a foe with more than 1 hit left"
_FREE = "all out when nobody attacks or after Ride the Recoil"
KITS: tuple[Kit, ...] = (
    Kit("Force today", "force", _PLAIN, _answered(_today),
        "Force Bolt over and over, and Soften the Blow for a heavy blow", stat="vigor", today=True),
    Kit("Stored force", "force", (*_PLAIN, *_KEEPS), _keep(True), f"{_LETS_GO}, and {_WALL}",
        stat="vigor", path=True),
    Kit("Stored force, Common", "force", (*_PLAIN, "release_force", "force_wall"), _keep(True),
        f"Release Force into a foe with more than 1 hit left, and {_WALL}", stat="vigor", path=True),
    Kit("Stored force, no wall", "force", (*_PLAIN, *_KEEPS), _keep(False),
        f"{_LETS_GO}, and Soften the Blow for a heavy blow", stat="vigor", path=True),
    Kit("Recoil", "force", (*_PLAIN, *_SWINGS), _swing("free"),
        f"Full Swing or Force Bolt, {_FREE}, and Ride the Recoil or else Soften the Blow for a heavy blow",
        stat="vigor", path=True),
    Kit("Recoil, Common", "force", (*_PLAIN, "ride_the_recoil"), _swing("free"),
        f"Force Bolt, {_FREE}, and Ride the Recoil or else Soften the Blow for a heavy blow",
        stat="vigor", path=True),
    Kit("Recoil, also to finish a foe", "force", (*_PLAIN, *_SWINGS), _swing("finish"),
        "All out also to finish a foe while one plain attack comes", stat="vigor", aside=True),
    Kit("Recoil, always all out", "force", (*_PLAIN, *_SWINGS), _swing("always"),
        "All out every time the foe has more than 1 hit left", stat="vigor", aside=True),
    Kit("Recoil, never all out", "force", (*_PLAIN, *_SWINGS), _swing("never"),
        "Never all out", stat="vigor", aside=True),
    Kit("Stored force and recoil", "force", (*_PLAIN, *_KEEPS, *_SWINGS), _swing("free", True),
        f"{_LETS_GO}, {_FREE}, and Force Wall, Ride the Recoil or else Soften the Blow for a heavy blow",
        stat="vigor", path=True),
    Kit("Stored force and recoil, apart", "force", (*_PLAIN, *_KEEPS, *_SWINGS), _swing("free", True),
        "The same; the paths never meet", stat="vigor", aside=True, apart="Stored force and recoil"),
    _joined("Throw a Boulder", "throw_a_boulder", "Throw a Boulder into a crowd"),
    _joined("Healing Force", "healing_force", "Healing Force for a heavy blow", ("sustain",)),
    _joined("Thunder Punch", "thunder_punch", "Thunder Punch on a foe with more than 1 hit left"),
    _joined("Blow Them Away", "blow_them_away", "Blow Them Away for a heavy blow"),
)  # fmt: skip
