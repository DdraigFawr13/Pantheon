"""The way back into a fight the character ran from (Back Way, MF16.S10c, D-251).

A flight with Back Way that works keeps the fight (`GameState.left_fight`) as it is when they are gone: each
foe's HP, what it carries and what a rule left on it, what the character has used up, and the waits of
their skills. `LeftFight.again` says what does not wait for them. They may come back once: the skill works
once a fight, and it is the same fight. A full rest, a whole day or leaving the place shuts the way
(`state.py`).

Each foe still pays once: XP, hunts and the bestiary mark it on the foe, `Foe.before` tells vows, and only a
won fight is searched. A grudge taken over the flight goes with the foe (`Foe.sore`), and ends with the fight.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine import companion, grudges
from pantheon.engine.state import Fight, GameState
from pantheon.engine.timeline import Rejected, Simulation

WAY = "back_way"  # In `Fight.own`: the turn the character got away in by a way that leads back.


def keep(sim: Simulation, result: str) -> None:
    """Just before `fight_ended`: the fight waits if the character got out of it by such a way."""
    fight = sim.state.fight
    if result != "fled" or fight is None or not fight.standing:
        return
    if fight.own.get(WAY) == fight.exchange - 1:  # This turn, which is closed already.
        sim.emit("fight_kept", {"foes": [f.id for f in fight.standing]})


def _names(fight: Fight) -> str:
    names = [f.name for f in fight.standing]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def says(state: GameState) -> str:
    """For the player, while the way is open."""
    left = state.left_fight
    if left is None or state.fight is not None:
        return ""
    return (
        f"You can go back into the fight with {_names(left.fight)}, once. The HP they lost stays lost, and "
        "none attacks you on the first turn. A full rest, a day gone by or leaving this place ends it."
    )


def lines(state: GameState) -> list[str]:
    """The narrator's brief: how the fight goes on."""
    left = state.left_fight
    if left is None or state.fight is not None:
        return []
    return [
        f"The character left a fight with {_names(left.fight)} and knows a way back in. If they go back, or "
        "those foes find them here, call start_fight with back: true and no foes. One suggested action may "
        "offer the way back."
    ]


def start(sim: Simulation, draw: Callable[[str | None], str]) -> None:
    """The character is back in the fight they left. `draw`: what a foe of this kind means to do next."""
    state, left = sim.state, sim.state.left_fight
    if left is None:
        raise Rejected("there is no fight to come back into")
    if state.fight is not None:
        raise Rejected("a fight is already on")
    ally = left.fight.ally
    beside = companion.fighter(state, sim.rules.data) if ally is not None and ally.hits_left else None
    if beside is None and ally is not None and ally.guest and ally.hits_left:  # No companion (MF22.S14).
        beside = ally.model_dump(mode="json")
    same = beside is not None and ally is not None and beside["name"] == ally.name
    foes = []
    for foe in left.fight.standing:
        held = grudges.held_by(state, foe.name)
        sore = held.id if held is not None and held.id > left.grudges_made and not foe.grudge else None
        kept = foe.model_dump(mode="json", exclude={"own", "left_by", "conditions", "intent_queue"})
        foes.append({**kept, "intent": draw(foe.kind), "sore": sore})
    sim.emit("fight_started", {"foes": foes, "back": True, **({"ally": beside} if same else {})})
