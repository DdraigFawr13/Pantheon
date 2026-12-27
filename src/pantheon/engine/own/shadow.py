"""Shadow's two paths (MP3.S2, D-199).

Hidden: a Shadow skill that is no attack hides you; blows find you less, and your next clean hit does more.
Your shadow follows: it does this turn what you did in the last one.
"""

from __future__ import annotations

from pantheon.engine import skill_growth
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import Blow, Path, Turn, doing, fight_of, lose, mark, marked, note
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

HIDDEN = "hidden"
AMBUSH = "From hiding"
HIDING = "hiding"  # Marked by what hides you: you are hidden from the exchange's end.
SEEN = "seen"  # Marked by the hit that gives you away: that exchange still has the defence.
HIDES = ("ward", "guard", "wall", "move")  # The forms that do.

FOLLOWS = "follows"
COPIES = "copies"  # What it does next, in `Fight.own_words`: `strike` or `guard`.
STRUCK = "struck"  # Marked by a clean hit, for it to copy.
SWAPPED = "swapped"  # Marked by Shadow Swap.


class Hidden(Path):
    gives = AMBUSH

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        up = fight_of(state).own.get(HIDDEN) or marked(state, SEEN)
        return row.params["defence"] if up else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        if not fight_of(state).own.get(HIDDEN) or skill_growth.quiet(state, data, skill):
            return []
        better = doing(acts, "from_hiding")
        hits = int(better.params["hits"]) if better is not None else row.params["hits"]
        return [Spend(AMBUSH, "", 0, hits)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if doing(blow.acts, "hide") is not None:  # A joined skill hides you again, whatever it gave away.
            mark(sim, HIDING)
        if not fight_of(sim.state).own.get(HIDDEN) or skill_growth.quiet(
            sim.state, sim.rules.data, blow.skill
        ):
            return []
        shown = doing(blow.acts, "nightmare") is not None  # Waking Nightmare shows you to every foe.
        if not shown and (not blow.hits or blow.felled):
            return []
        mark(sim, SEEN)
        note(sim, HIDDEN, None, tag="You are seen")
        return ["The character is seen."]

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
        if row.affinity in skill.affinities and skill.form in HIDES:
            mark(sim, HIDING)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, HIDING):
            note(sim, HIDDEN, 1, tag="You are hidden")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [row.name] if fight_of(state).own.get(HIDDEN) else []

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """Hidden at once as a fight starts, else from the exchange's end, as by any other means."""
        if fight_of(sim.state).own.get(HIDDEN):
            return []
        if start:
            note(sim, HIDDEN, 1, tag="You are hidden")
        else:
            mark(sim, HIDING)
        return []

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return bool(fight_of(state).own.get(HIDDEN))


class ShadowSelf(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "wake_your_shadow" and fight_of(state).own.get(FOLLOWS):
            return "your shadow is awake already"
        return None

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and fight_of(sim.state).own.get(FOLLOWS):
            mark(sim, STRUCK)
        return []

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
        if doing(acts, "wake") is not None:
            note(sim, FOLLOWS, 1, tag="Your shadow stands up")
            return ["The character's shadow stands up and follows."]
        if doing(acts, "swap") is not None:
            mark(sim, SWAPPED)
        return []

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        if fight_of(sim.state).own_words.get(COPIES) != "guard":
            return 0, ""
        return row.params["block"], f"The character's shadow guards too: {row.params['block']} percent more."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """It does what it copied, then takes in the turn just played. It has nothing to do with hiding, so
        its strike gives nobody away."""
        fight = fight_of(sim.state)
        if not fight.own.get(FOLLOWS):
            return
        foe = next(iter(fight.reachable), None)
        if fight.own_words.get(COPIES) == "strike" and foe is not None:
            lose(sim, foe, row.params["swapped" if marked(sim.state, SWAPPED) else "hits"], "your shadow")
        did = "strike" if marked(sim.state, STRUCK) else "guard" if "guard" in turn.acts else None
        note(sim, COPIES, did)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        fight = fight_of(state)
        if not fight.own.get(FOLLOWS):
            return []
        does = {"strike": "strikes next", "guard": "guards next"}
        return [f"Your shadow: {does.get(fight.own_words.get(COPIES, ''), 'has nothing to copy')}"]


RULES: dict[str, Path] = {"hidden": Hidden(), "shadow_self": ShadowSelf()}
