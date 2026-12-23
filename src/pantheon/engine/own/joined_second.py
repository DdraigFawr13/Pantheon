"""The second 20 joined skills (MP3.S12, D-199; docs/specs/affinity-own.md, "Joined skills").

Those that only put a condition on a foe use the shared words of `joined.py`. What a skill does for a path is
in that path's own module: Water the Seed in `growth.py` and `tide.py`, Draw the Lightning and Storm Song in
`storm.py`, War Howl and Overgrown Beast in `beast.py`, Iron Mountain in `iron.py` and `stone.py`, Iron in
the Blood in `iron.py`. The rest have their rule here.
"""

from __future__ import annotations

from pantheon.engine.effects import FIGHT, Active
from pantheon.engine.own.binding import PULLED, knot_row, tethered_to, tie_to_you, tied_before, tied_foes
from pantheon.engine.own.frost import is_cold
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.light import LIT
from pantheon.engine.own.parts import (
    Blow,
    Found,
    Later,
    Turn,
    burn,
    doing,
    fight_of,
    heal,
    lose,
    mark,
    mend,
    note,
    put,
    running,
)
from pantheon.engine.own.shadow import HIDDEN
from pantheon.engine.own.space import come_nearer, far_marks, open_portal, put_far
from pantheon.engine.own.spirit import ASKS, BRIGHT
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

UP = "fallen_up"  # A fallen foe stands in front of the character, by Wake the Fallen.
ASHES = "ashes"  # Rise from the Ashes: `WAITING` once cast, `RISEN` once it has brought the character back.
WAITING, RISEN = 1, 2
WALKS = "walks"  # On a foe in the Endless Hallway, until it is near again.
BLOOD = "blood_sworn"  # The last exchange that Swear in Blood covers.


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


class SwornTruth(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """On a foe that was tied before the hit, every tied foe; on any other Light's own rule is enough."""
        data = sim.rules.data
        if blow.hits:
            ids = tied_before(sim.state, data, knot_row(data), blow)
            _light_up(sim, [f for f in fight_of(sim.state).reachable if f.id in ids])
        return []


class SwearInBlood(Joined):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "you have no HP left to pay with" if state.hp <= 1 else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        state, data, words = sim.state, sim.rules.data, []
        fight = fight_of(state)
        paid = burn(sim, row.params["pay"], row.name)
        if fight.reachable and not tied_foes(state, data):
            words = tie_to_you(sim, next(s for s in data.skills if s.id == row.id), fight.reachable[0])
        note(sim, BLOOD, fight.exchange + row.params["exchanges"] - 1)
        return [f"{row.name} costs the character {paid} HP.", *words]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """A foe tied to the character has lost its hit already, by Shared Pain's own rule."""
        state, data = sim.state, sim.rules.data
        if not turn.damage or fight_of(state).own.get(BLOOD, 0) < fight_of(state).exchange:
            return
        paid = tethered_to(state, data)
        for foe in [f for f in tied_foes(state, data) if not f.far and f.id not in paid]:
            lose(sim, foe, row.params["hits"], row.name)
            mark(sim, PULLED)  # A tie cost a foe a hit, so the knot tightens.

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = fight_of(state).own.get(BLOOD, 0) - fight_of(state).exchange + 1
        return [f"{row.name}: {left} turn{'s' if left > 1 else ''}"] if left > 0 else []


class EverywhereAtOnce(Joined):
    """The second move is a plain `extra_move`; the portal opens where the character was."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "you are already on your second move" if fight_of(state).extra_move else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        portal = running(sim.state, sim.rules.data).get("portal")
        return open_portal(sim, portal, at_once=True) if portal is not None else []


class BrightSpirits(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        """Spirits that ask then has all three help (`spirit.Wishes`), if they stand."""
        fight = fight_of(sim.state)
        if "wishes" not in running(sim.state, sim.rules.data) or ASKS not in fight.own_words:
            return []
        turns = row.params["exchanges"]
        note(sim, BRIGHT, fight.exchange + turns - 1, tag=f"{row.name}: all three help, {turns} turns")
        return ["All three spirits shine, and help whatever the character does."]


class EndlessHallway(Joined):
    """It works without Near and far, so while that path does not run it brings its foe back itself."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        far = next((f for f in fight_of(state).standing if f.far), None)
        return f"{far.name} is far off already" if far is not None else None

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hits_left:
            return []
        words = put_far(sim, blow.foe, row.params["turns"])
        if blow.foe.far:
            note(sim, WALKS, 1, blow.foe)
        return words

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if "far" not in running(sim.state, sim.rules.data):
            come_nearer(sim)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """Whoever walked it and is near again, however that came, is confused."""
        back = [f for f in fight_of(sim.state).standing if f.own.get(WALKS) and not f.far]
        for foe in back:
            note(sim, WALKS, None, foe)
        turns = row.params["exchanges"]
        return [Later(f, "confused", turns, f"{row.name}: confused ({turns})") for f in back]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return far_marks(foe)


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
    "sworn_truth": SwornTruth(),
    "swear_in_blood": SwearInBlood(),
    "everywhere_at_once": EverywhereAtOnce(),
    "bright_spirits": BrightSpirits(),
    "endless_hallway": EndlessHallway(),
    "life_for_life": LifeForLife(),
    "waking_nightmare": WakingNightmare(),
    "wake_the_fallen": WakeTheFallen(),
    "rise_from_the_ashes": RiseFromTheAshes(),
}
