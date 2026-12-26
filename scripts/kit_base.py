"""What every kit of the affinity report is made of (`balance_kits.py`; docs/specs/play-types.md, D-180).

It is apart from the report so that a path's kits, one file for each affinity in `own_kits/`, can use it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pantheon.engine import answers
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation
from pantheon.world.lookup import row_of

Move = dict[str, Any]


@dataclass(frozen=True)
class Kit:
    name: str
    affinity: str
    skills: tuple[str, ...]
    policy: Callable[[Simulation, str, str], list[Move]]  # Its moves, best first: (sim, stat, mode).
    says: str
    stat: str = "intellect"
    today: bool = False  # The affinity before its play types: the row the others are held against.
    aside: bool = False  # Shown to compare; held to nothing.
    crowd: bool = False  # Works only with several foes, or once one has fallen: also held in `CROWD`.
    path: bool = False  # Plays a path of MP3 (D-199): also held to the band of docs/specs/affinity-own.md.
    point: tuple[str, ...] = ()  # The columns that are its path's whole point, so they may pass the bar.
    apart: str = ""  # The kit with both paths that this one is, with what happens when they meet left out.
    against: str = ""  # The kit it is held to in place of today: its own skills with no path.
    without: str = ""  # A joined skill's kit: the same one without it, which it beats in something.
    meals: int = 0  # Meals of Beast's hunger it starts each fight with, as if eaten in the fights before.
    rested: bool = False  # Holds what its skills grow at a full rest (MF7).
    drawn: tuple[str, ...] = ()  # The skills it used before the fight, with no roll, such as a rune (D-218).


def title(skill: str) -> str:
    """A skill's name from its id, close enough for a row's."""
    return " ".join(w if w in ("in", "of", "the") else w.capitalize() for w in skill.split("_"))


def first(sim: Simulation) -> Foe:
    """The first foe within reach; with every foe out of the world (MP2.S9), the first still standing."""
    assert sim.state.fight is not None
    return [*sim.state.fight.reachable, *sim.state.fight.standing][0]


def heavy(sim: Simulation) -> bool:
    assert sim.state.fight is not None
    return any(f.intent == "heavy" for f in sim.state.fight.reachable)


def guard(stat: str, skill: str) -> Move:
    return {"move": "guard", "stat": stat, "skill": skill}


def hit(sim: Simulation, stat: str, skill: str) -> Move:
    return {"move": "attack", "stat": stat, "target": first(sim).id, "skill": skill}


def step(sim: Simulation, stat: str, skill: str) -> Move:
    """A Move, a Ward or a Guard skill, as the move its form makes."""
    row = row_of(sim.rules.data.skills, skill)
    assert row is not None
    form = row.form
    return {"move": "flee" if form == "move" else "guard", "stat": stat, "skill": skill}


def once(sim: Simulation, moves: list[Move]) -> list[Move]:
    """The moves, with a plain guard for Iron Skin while it is on: used again it would end (MF16.S7b). And
    with what a skill of MF16.S11b or S13b asks for or allows."""
    fight = sim.state.fight
    if fight is None:
        return moves
    if "iron_skin" in fight.own:
        moves = [{**m, "skill": None} if m.get("skill") == "iron_skin" else m for m in moves]
    return _said(sim, moves)


def _said(sim: Simulation, moves: list[Move]) -> list[Move]:
    """Tear the Wound's answer; Ghost Form's foe and what it takes; an image sent along with an attack when no
    heavy one is coming, and a Clean Cut opened as soon as it can be (MF16.S13b). Burst Armour bursts the
    shell, and what Rebound holds is thrown at once (MF16.S11b)."""
    fight, waits = sim.state.fight, answers.asked(sim.state)
    assert fight is not None
    if waits is not None and waits.skill == "pull_the_thread":
        wide = {"move": "attack", "stat": waits.stat, "target": waits.target, "skill": waits.skill}
        return [{**wide, "choice": "tear it wide"}]
    moves = [
        {**m, "target": first(sim).id, "choice": "its strength"} if m.get("skill") == "thin" else m
        for m in moves
    ]
    moves = [{"choice": "your shell", **m} if m.get("skill") == "burst_the_buckles" else m for m in moves]
    order = None
    if any("one_clean_cut" in f.own for f in fight.reachable):
        order = "open the cut"
    elif fight.own.get("three_of_me") and not heavy(sim):
        order = "send an image"
    elif fight.own.get("return_post") and fight.reachable:
        order = f"throw back {first(sim).id}"
    if order is None:
        return moves
    return [
        m for move in moves for m in ([{**move, "choice": order}] if "choice" not in move else []) + [move]
    ]


def plain(attack: str, ward: str | None = None) -> Callable[[Simulation, str, str], list[Move]]:
    """One attack over and over, and the ward, if there is one, for a heavy blow."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        warding = [guard(stat, ward)] if ward else []
        if mode == "defend":
            return warding
        ward_first = warding if mode == "fight" and heavy(sim) else []
        return [*ward_first, hit(sim, stat, attack)]

    return moves
