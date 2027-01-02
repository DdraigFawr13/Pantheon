"""What the prose of a fight's turn must keep to, once its result is known (D-281, D-299; MF21.S5).

The numbers say who is out of the fight and how it ended. These notes say what that means for the scene, so
that nobody who yielded is found dead, a flight is not run twice, and the player decides what comes next.
"""

from __future__ import annotations

from pantheon.engine.timeline import Simulation

YIELDED = "[{names} gave in and is alive and out of this fight. Show how, and what made them.{more}]"
RESISTS = "[{names} wavers and still fights. Show what gave them pause, and agree to nothing.]"
ENDINGS = {
    "fled": "The character got away, and it takes no more rolls. Show where the foes lose them and what is "
    "within reach there.",
    "settled": "The fight is over, and those who gave in live. What is done with them, and any terms or "
    "payment, is for the player to say.",
    "victory": "The fight is over. Show what is left, and what can be done now that could not before.",
}
OPEN = "[{said} Leave what comes next to the player: no rest and no journey by itself.]"
STORY_LOST = (
    "[The character lost this fight, and the story goes on from it. Show one thing that it costs, in the "
    "scene, and a way that is still open. Do not tell how the story ends.]"
)


def notes(sim: Simulation) -> str:
    """Empty for a turn in which nobody yielded and no fight ended. A Trial's fight has notes of its own."""
    state = sim.state
    if state.in_trial or any(type_ == "trial_resolved" for type_, _ in sim.events):
        return ""
    found: list[str] = []
    standing = {f.id for f in state.fight.standing} if state.fight is not None else set()
    last = {p["foe"]: p for type_, p in sim.events if type_ == "foe_settled"}
    for foe, payload in last.items():
        if not payload["left"]:
            more = " The fight goes on with the others: show the nearest." if standing else ""
            found.append(YIELDED.format(names=payload["name"], more=more))
        elif foe in standing:
            found.append(RESISTS.format(names=payload["name"]))
    if state.fight is None and not state.downed and not state.dead:
        ended = next((p["result"] for type_, p in reversed(sim.events) if type_ == "fight_ended"), None)
        if ended in ENDINGS:
            found.append(OPEN.format(said=ENDINGS[ended]))
    if any(type_ == "story_fought" and not p["won"] for type_, p in sim.events):
        found.append(STORY_LOST)
    return "\n".join(found)
