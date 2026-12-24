"""The first two rarer abilities: Pocket Embers and Tree Road (MF4.S1, D-208)."""

from __future__ import annotations

from typing import Any

from pantheon.engine import rare, travel
from pantheon.engine.rare import Handler, RareUse
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

EMBERS, ROAD = "pocket_embers", "tree_road"
MARK = "mark"


def _embers(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """One hit on every foe within reach; outside a fight, a small fire that waits for its moment."""
    state, data = sim.state, sim.rules.data
    skill = rare.row(data, EMBERS)
    assert skill is not None
    if state.fight is None:
        use = args.words.strip() or "a fuse, a signal or a trap"
        return {
            "summary": f"One ember is spent as {use}. It burns "
            "when the character means it to. Harm to a person or a foe still takes a check or a fight."
        }
    foes = state.fight.reachable
    if not foes:
        raise Rejected("no foe is within reach of an ember")
    told = [rare.taken(foe, rare.hit(sim, foe, int(skill.params["hits"]), skill)) for foe in foes]
    return {"summary": f"An ember bursts among the foes: {'; '.join(told)}."}


def _trees(state: GameState) -> list[str]:
    """The places whose tree is marked, the oldest mark first."""
    return list(rare.notes(state, ROAD).get("trees", []))


def _marks(state: GameState, args: RareUse) -> bool:
    return args.choice.strip().lower() == MARK


def _road(sim: Simulation, args: RareUse) -> dict[str, Any]:
    if _marks(sim.state, args):
        return _mark_tree(sim)
    state, data = sim.state, sim.rules.data
    if state.rift is not None:
        raise Rejected("no tree grows inside a rift")
    trees = _trees(state)
    if not trees:
        raise Rejected("no tree is marked yet; mark one with choice mark, where the character stands")
    wanted = args.target.strip()
    if not wanted and len(trees) > 1:
        raise Rejected(f"say which marked tree, as target: {', '.join(trees)}")
    place = travel.known_place(state, data, wanted or trees[0])
    if place.id not in trees:
        raise Rejected(f"no tree is marked at {place.name}; the marked ones are at: {', '.join(trees)}")
    if state.fight is not None:
        there = place.id == state.place

        def after(sim: Simulation) -> None:
            if not there:
                travel.arrive(sim, place, "Tree Road")

        return {
            "summary": f"The character steps into a tree and out of the marked one at {place.name}.",
            "ended": "fled",
            "block": 100,
            "after": after,
        }
    if place.id == state.place:
        raise Rejected(f"the character is already at {place.name}")
    travel.arrive(sim, place, "Tree Road")
    return {"summary": f"The character steps into a tree and out of the marked one at {place.name}, at once."}


def _mark_tree(sim: Simulation) -> dict[str, Any]:
    """Mark the tree the character stands by. With no mark left, the oldest is let go. It costs no use."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None or state.rift is not None:
        raise Rejected("a tree is marked in peace, under the open sky")
    if ROAD not in state.rare_ready:
        raise Rejected("Tree Road is not ready")
    if state.place is None:
        raise Rejected("the character is at no known place; travel_to or introduce_location it first")
    place = travel.known_place(state, data, state.place)
    trees = _trees(state)
    if place.id in trees:
        raise Rejected(f"a tree at {place.name} is marked already")
    most = int(rare.params(data, ROAD)["trees"])
    gone = trees[: max(0, len(trees) + 1 - most)]
    tag = f"Tree Road: a tree at {place.name} is marked"
    if gone:
        tag += f"; the mark at {travel.known_place(state, data, gone[0]).name} is gone"
    rare.note(sim, ROAD, {"trees": [*trees[len(gone) :], place.id]}, tag)
    return {"summary": f"{tag}."}


def lines(state: GameState, data: GameData) -> list[str]:
    """What the narrator needs beyond the rule."""
    if ROAD not in state.rare_ready:
        return []
    trees = [travel.known_place(state, data, t) for t in _trees(state)]
    marked = ", ".join(f"{t.id} ({t.name})" for t in trees) or "none yet"
    return [
        f"Tree Road's marked trees: {marked}. With choice mark it marks the tree the character stands by, "
        "at no cost. Use it only where a tree stands."
    ]


def rows(state: GameState, data: GameData) -> dict[str, str]:
    """What the page adds under an ability."""
    trees = [travel.known_place(state, data, t).name for t in _trees(state)]
    return {ROAD: f"Marked trees: {', '.join(trees)}"} if trees else {}


HANDLERS = {EMBERS: Handler(_embers), ROAD: Handler(_road, goes_on=_marks)}
