"""Spirit's two paths (MP3.S10, D-199).

Spirits that ask: three stand with you, and one at a time wants something. The turn that grants it brings
its help.
Out of your body: your spirit steps out and strikes through any guard, but guarding calls it back.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    Found,
    Path,
    Turn,
    doing,
    fight_of,
    heal,
    lose,
    mark,
    marked,
    met,
    note,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

ASKS = "asks"  # Which spirit asks, in `Fight.own_words`: one of `WISHES`.
SOLDIER, AUNT, MIDWIFE = WISHES = ("soldier", "aunt", "midwife")
NAMES = {SOLDIER: "The Soldier", AUNT: "The Aunt", MIDWIFE: "The Midwife"}
WANTS = {SOLDIER: "attack", AUNT: "guard", MIDWIFE: "use no skill"}
SKILLED = "skilled"  # Marked by a skill in the first of two moves.
CIRCLED = "circled"  # Marked by Spirit Circle: the Soldier asks from the next turn.
EVERY = "every_wish"  # Marked by Grant Every Wish.
BRIGHT = "bright_spirits"  # The last exchange in which Bright Spirits has all three help.

OUT = "out"  # The whole turns the spirit has been out, in `Fight.own`; 0 on the turn it steps out.
LEAVING = "leaving"  # Marked by Leave Your Body: it is out from the exchange's end.


def _asks(state: GameState) -> str | None:
    return fight_of(state).own_words.get(ASKS)


def _all_help(state: GameState) -> bool:
    fight = fight_of(state)
    return marked(state, EVERY) or fight.own.get(BRIGHT, 0) >= fight.exchange


def _is_out(state: GameState) -> bool:
    return OUT in fight_of(state).own


class Wishes(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "spirit_circle" and _asks(state):
            return "the spirits stand with you already"
        return None

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        if doing(acts, "circle") is not None:
            mark(sim, CIRCLED)
            return ["Three spirits stand with the character."]
        if doing(acts, "every_wish") is not None and _asks(sim.state):
            mark(sim, EVERY)
            return ["All three spirits help."]
        return []

    def _any(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> bool:
        """With both paths, an attack while out of the body grants whatever is asked."""
        return "attack" in acts and _is_out(sim.state) and met(sim.state, sim.rules.data, row.affinity)

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        guards = "guard" in acts and "attack" not in acts
        asked = _asks(sim.state) == AUNT and (guards or self._any(sim, row, acts))
        if not (asked or (_asks(sim.state) and _all_help(sim.state))):
            return 0, ""
        return row.params["block"], f"{NAMES[AUNT]} blocks too: {row.params['block']} percent more."

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        if found.used:
            mark(sim, SKILLED)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """The spirit who asks helps if the turn granted it, and the next one asks. Grant Every Wish brings
        all three and changes nobody's turn. The circle stands from the end of the turn that made it."""
        asks, every = _asks(sim.state), _all_help(sim.state)
        if asks is None:
            if marked(sim.state, CIRCLED):
                self._ask(sim, SOLDIER)
            return
        granted = every or self._any(sim, row, turn.acts) or self._granted(sim, asks, turn)
        if not granted:
            return
        if every or asks == SOLDIER:
            foe = next(iter(fight_of(sim.state).reachable), None)
            if foe is not None:
                lose(sim, foe, row.params["hits"], NAMES[SOLDIER])
        if every or asks == MIDWIFE:
            heal(sim, row.params["heal"], NAMES[MIDWIFE], skill=every)
        if not every:
            self._ask(sim, WISHES[(WISHES.index(asks) + 1) % len(WISHES)])

    def _granted(self, sim: Simulation, asks: str, turn: Turn) -> bool:
        if asks == SOLDIER:
            return "attack" in turn.acts
        if asks == AUNT:
            return turn.guarded
        return not turn.found.used and not marked(sim.state, SKILLED)

    def _ask(self, sim: Simulation, who: str) -> None:
        note(sim, ASKS, who, tag=f"{NAMES[who]} asks next: {WANTS[who]}")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        asks = _asks(state)
        return [f"{NAMES[asks]} asks: {WANTS[asks]}"] if asks else []


class OutOfBody(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "leave_your_body" and _is_out(state):
            return "you are out of your body already"
        if skill.id == "snap_back" and not _is_out(state):
            return "you are in your body"
        return None

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return _is_out(state)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if _is_out(state) else []

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        if doing(acts, "leave") is not None:
            mark(sim, LEAVING)
        snap, turns = doing(acts, "snap_back"), fight_of(sim.state).own.get(OUT)
        if snap is None or turns is None:
            return []
        note(sim, OUT, None, tag="You are back in your body")
        healed = heal(sim, int(snap.params["heal"]) * min(turns, int(snap.params["most"])), skill.name, True)
        said = ["The character is back in their body."]
        return [*said, f"{skill.name} heals {healed} HP."] if healed else said

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        turns = fight_of(sim.state).own.get(OUT)
        if marked(sim.state, LEAVING):
            note(sim, OUT, 0, tag="You are out of your body")
        elif turns is not None and turn.guarded:
            note(sim, OUT, None, tag="Your guard calls you back to your body")
        elif turns is not None:
            note(sim, OUT, turns + 1)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [row.name] if _is_out(state) else []


RULES: dict[str, Path] = {"wishes": Wishes(), "out_of_body": OutOfBody()}
