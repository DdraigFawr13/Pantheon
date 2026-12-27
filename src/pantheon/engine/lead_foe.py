"""The one person a written story is about and may end up fighting (MF11.S8, D-263, W11 to W13).

He can be fought early for real: once a blow takes his last HP he is out of the story for good, however that
fight then ends. While the story is between two of its meetings he is not there to be fought. The story brings
him back by itself, so he never holds a grudge. How strong he is stands in `engine/story_foes.py`.
"""

from __future__ import annotations

from collections.abc import Iterable

from pantheon.engine.state import Fight, Foe, GameState, StoryPast, StoryRun
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import Arc, GameData, StoryFoes


def held(state: GameState, data: GameData) -> list[tuple[Arc, StoryRun | StoryPast]]:
    """The stories whose foes are the engine's to watch: the one running, or whose end is still to be told,
    and the one between two meetings."""
    runs: list[tuple[str, StoryRun | StoryPast]] = [
        (run.id, run) for run in (state.story, state.story_apart) if run is not None
    ]
    if state.story is None and (closing := state.story_closing) is not None:
        runs.insert(0, (closing, state.stories[closing]))
    return [(arc, run) for story, run in runs if (arc := data.arc_of(story)) is not None]


def _leads(state: GameState, data: GameData) -> list[tuple[Arc, StoryRun | StoryPast, StoryFoes]]:
    return [(arc, run, arc.lead_foe) for arc, run in held(state, data) if arc.lead_foe is not None]


def among(state: GameState, data: GameData, foes: Iterable[Foe]) -> bool:
    """Whether the lead foe of a story is one of these."""
    return any(named(state, data, foe.name) for foe in foes)


def named(state: GameState, data: GameData, name: str) -> bool:
    return any(lead.leads(name) for _, _, lead in _leads(state, data))


def check_there(state: GameState, data: GameData, names: Iterable[str]) -> None:
    """Refuse a fight with a lead foe who has fallen, or whose story is between two meetings."""
    called = list(names)
    for arc, run, lead in _leads(state, data):
        mine = [name for name in called if lead.leads(name)]
        if mine and lead.id in run.beaten:
            raise Rejected(f"{mine[0]} has fallen and is out of {arc.name} for good; leave them out")
        if mine and run is state.story_apart:
            raise Rejected(f"{mine[0]} is not here: {arc.name} goes on later, by itself. Leave them out")
        if len(mine) > 1:
            raise Rejected(f"{mine[0]} is one person; give the others with them names of their own")


def check_back(state: GameState, data: GameData) -> None:
    """Refuse the way back into a fight he was in, once he and those with him have gone (W11)."""
    left = state.left_fight.fight.foes if state.left_fight is not None else []
    for _, run, lead in _leads(state, data):
        if run is state.story_apart and any(lead.leads(foe.name) for foe in left):
            raise Rejected("those foes have gone; there is nobody left to go back to")


def fight_over(sim: Simulation, fight: Fight) -> None:
    """After `fight_ended`, however it ended: whether the lead foe fell in it. One who gave in, was spared or
    was swept away (which settles him) lives and stays in the story (W12)."""
    if fight.trial:
        return
    down = [f for f in fight.foes if f.hp <= 0 and not (f.settled or f.spared or f.extra)]
    for arc, run, lead in _leads(sim.state, sim.rules.data):
        if lead.id not in run.beaten and any(lead.leads(f.name) for f in down):
            sim.emit("story_foe_beaten", {"story": arc.id, "foe": lead.id})
