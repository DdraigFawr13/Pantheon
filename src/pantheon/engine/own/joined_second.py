"""The second 20 joined skills (MP3.S12, D-199; docs/specs/affinity-own.md, "Joined skills").

Those that only put a condition on a foe use the shared words of `joined.py`. What a skill does for a path is
in that path's own module: Water the Seed in `growth.py` and `tide.py`, Draw the Lightning and Storm Song in
`storm.py`, War Howl and Overgrown Beast in `beast.py`, Iron Mountain in `iron.py` and `stone.py`, Iron in
the Blood in `iron.py`. The rest have their rule here.
"""

from __future__ import annotations

from pantheon.engine.effects import FIGHT, Active
from pantheon.engine.own.frost import is_cold
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.light import LIT
from pantheon.engine.own.parts import Blow, Turn, doing, fight_of, heal, lose, mend, note, put, running
from pantheon.engine.own.shadow import HIDDEN
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

UP = "fallen_up"  # A fallen foe stands in front of the character, by Wake the Fallen.
ASHES = "ashes"  # Rise from the Ashes: `WAITING` once cast, `RISEN` once it has brought the character back.
WAITING, RISEN = 1, 2


def _light_up(sim: Simulation, foes: list[Foe]) -> None:
    """Mark the foes whose weak spots this hit shows; Light's own rule then shows them (`light.WeakSpot`)."""
    if "weak_spot" in running(sim.state, sim.rules.data):
        for foe in foes:
            note(sim, LIT, fight_of(sim.state).exchange, foe)


class IceLens(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Asked before Frost's own rule, so the cold this hit brings does not count."""
        if blow.hits:
            _light_up(sim, [f for f in fight_of(sim.state).reachable if is_cold(f)])
        return []


class LifeForLife(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """The heal, and as much again if the foe falls to this hit. Its withering is a plain condition."""
        trade = doing(blow.acts, "trade")
        if trade is None or not blow.hits:
            return []
        percent = int(trade.params["heal"]) + (int(trade.params["more"]) if blow.felled else 0)
        healed = heal(sim, percent, row.name, skill=True)
        return [f"{row.name} heals {healed} HP."] if healed else []


class WakingNightmare(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """It frightens the foe, or from hiding every foe. Hidden's own rule then shows the character."""
        dream, fight = doing(blow.acts, "nightmare"), fight_of(sim.state)
        if dream is None:
            return []
        turns = int(dream.params["exchanges"])
        foes = fight.reachable if fight.own.get(HIDDEN) else [f for f in [blow.foe] if f.hits_left]
        return [put(sim, f, "frightened", turns, f"{row.name}: frightened ({turns})") for f in foes]


class WakeTheFallen(Joined):
    """The body itself is a plain `body` (MP2.S11). Once it is gone, however it went, it strikes."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        body = fight_of(state).body
        return f"your {body.name} is standing beside you already" if body is not None else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, UP, 1)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        fight = fight_of(sim.state)
        mine = fight.body is not None and fight.body.effect == f"own_{row.id}"
        if mine or not fight.own.get(UP):
            return
        note(sim, UP, None)
        if fight.reachable:
            lose(sim, fight.reachable[0], row.params["hits"], "the fallen foe's last strike")


class RiseFromTheAshes(Joined):
    """What stops the blow is a `trigger` on being Downed (D-128), put up from here because the row is this
    skill's own; the rest comes at that exchange's end."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        held = fight_of(state).own.get(ASHES)
        if held is None:
            return None
        return f"{row.name} is {'waiting already' if held == WAITING else 'used once a fight'}"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, ASHES, WAITING)
        rise = doing(acts, "rise")
        assert rise is not None
        up = {"effect": rise.effect.id, "name": row.name, "kind": "trigger", "left": FIGHT, "skill": row.id}
        params = {**rise.params, "on": "downed", "heal_percent": row.params["percent"]}
        sim.emit("self_effect_applied", {**up, "params": params, "tag": rise.tag})
        return [f"{rise.tag}."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        state, fight = sim.state, fight_of(sim.state)
        waits = any(e.effect == f"own_{row.id}" for e in fight.self_effects)
        if fight.own.get(ASHES) != WAITING or waits:
            return
        note(sim, ASHES, RISEN, tag="The character rises from the ashes")
        short = -(-state.max_hp * row.params["percent"] // 100) - state.hp
        if short > 0:  # The blow came with less than this left.
            mend(sim, short, row.name)
        turns = row.params["exchanges"]
        for foe in fight.reachable:
            put(sim, foe, "burning", turns, f"{row.name}: burning ({turns})")


RULES: dict[str, Joined] = {
    "ice_lens": IceLens(),
    "life_for_life": LifeForLife(),
    "waking_nightmare": WakingNightmare(),
    "wake_the_fallen": WakeTheFallen(),
    "rise_from_the_ashes": RiseFromTheAshes(),
}
