"""How a fight with a loop story's own foes ends (MF11.S9b, D-264). Who may be fought there, and who is paid
for, is in `engine/story_loop.py`."""

from __future__ import annotations

from pantheon.engine import arcs, lead_foe, story_foes
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation

STRONGEST = "0"  # After the key in `Foe.own_foe`: the one whose death the story's steps ask for.


def fight_over(sim: Simulation, fight: Fight) -> None:
    """After `fight_ended`, however it ended: which of a story's own foes fell in it. A step whose way asks
    for that death closes at once, by whoever's hand it came, so nobody has to remember to record it."""
    lead_foe.fight_over(sim, fight)
    result = next(p["result"] for type_, p in reversed(sim.events) if type_ == "fight_ended")
    story_foes.fight_over(sim, fight, result)
    state, now = sim.state, sim.state.loop_now
    if now is None or fight.trial:
        return
    story, loop = now
    down = [f for f in fight.foes if f.own_foe and f.hp <= 0]
    fallen = [f.own_foe for f in down if f.own_foe not in loop.fallen]
    died = [f for f in down if not (f.settled or f.spared or f.swept or f.extra)]
    names = [f.own_foe.split(":") for f in died]
    felled = [key for key, n in names if n == STRONGEST and key not in loop.felled]
    if not felled and not fallen:
        return
    sim.emit("story_foes_fell", {"story": story, "felled": felled, "fallen": fallen})
    for arc, beat in arcs.due_beats(state, sim.rules.data):
        way = next((w for w in beat.ways if w.fell in felled and loop.at(w.at)), None)
        if way is not None:
            arcs.close(sim, arc, beat, "done", "that foe has fallen", way.id)
