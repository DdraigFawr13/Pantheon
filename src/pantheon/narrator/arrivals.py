"""What a scene comes upon and the brief could not describe yet (D-260): the look of a rift floor or of the
foes in a fight that this very turn's calls reach. It is told only for calls the engine accepts, so nobody
hears of a floor the character isn't on yet.
"""

from __future__ import annotations

from pantheon.engine import rifts
from pantheon.engine.timeline import Simulation
from pantheon.narrator.lengths import LONG

TOOLS = frozenset({"enter_rift", "descend", "start_fight"})
GROUP = "looks"  # What a narrator has read of these, in a sitting.


def reached(sim: Simulation) -> dict[str, str]:
    """Each floor and kind of foe this turn's calls reached that has a description, by a key of its own."""
    state, data = sim.state, sim.rules.data
    found: dict[str, str] = {}
    for type_, payload in sim.events:
        if type_ in ("rift_entered", "rift_descended"):
            floor = rifts.floor_of(state, data, payload["rift"], payload["floor"])
            if floor is not None and (look := " ".join(filter(None, [floor.text, floor.feature]))):
                found[f"floor:{payload['rift']}:{floor.n}"] = f"{floor.name}: {look}"
        elif type_ == "fight_started":
            for foe in payload["foes"]:
                kind = data.foe_of(foe.get("kind"))
                if kind is not None and kind.codex:
                    found[f"foe:{kind.id}"] = f"{kind.name}: {kind.codex}"
    return found


def words(looks: dict[str, str]) -> str:
    """The descriptions for the scene that reaches them."""
    listed = "\n".join(f"- {look}" for look in looks.values())
    return (
        "[What the character comes upon in this scene. Show what can be seen, in your own words, and only "
        f"once they are there:\n{listed}\nTell this scene longer: {LONG.words}, aim for about {LONG.aim}.]"
    )
