"""Song's two paths (MP3.S9, D-199).

Verses that must differ: a Song skill other than the last one adds a verse, for a chorus.
A note you hold: it grows each turn you use no skill, and any skill ends it.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    Act,
    Blow,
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
    move_stock,
    note,
    running,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, OwnThing, Skill

SUNG = "last_song"  # The last Song skill used, in `Fight.own_words`.
VARIED = "varied"  # Marked by a Song skill that was not the last one.
HOLDING = "holding"  # A note is held, however small.


def _held(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


class Verse(Path):
    fed = True

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        """Resounding Chorus spends every verse and adds no hit to its target."""
        chorus, held = doing(acts, "resound"), _held(state, row)
        if chorus is None or held < int(chorus.params["least"]):
            return []
        return [Spend(chorus.effect.name, row.stock or "", held, 0)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        chorus = doing(blow.acts, "resound")
        if chorus is not None and any(s.kind == row.stock and s.spent for s in blow.spends):
            for foe in [f for f in fight_of(sim.state).reachable if f is not blow.foe]:
                lose(sim, foe, int(chorus.params["others"]), chorus.effect.name)
        return []

    def _listen(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        """Take in the Song skills used, hit or miss, in order. The path's own add no verse by this."""
        for name in found.used:
            skill = skill_data(sim.state, sim.rules.data, name)
            if skill is None or row.affinity not in skill.affinities:
                continue
            if skill.id not in (fight_of(sim.state).own_words.get(SUNG), *row.skills):
                mark(sim, VARIED)
            note(sim, SUNG, skill.id)

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._listen(sim, row, found)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._listen(sim, row, turn.found)
        if marked(sim.state, VARIED):
            move_stock(sim, row, _held(sim.state, row) + row.params["gain"])


class Note(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        holding = skill.id == "hold_the_note" and fight_of(state).own.get(HOLDING)
        return "you are holding a note already" if holding else None

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] * _held(state, row)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        ring, held = doing(acts, "ring"), _held(state, row)
        return [Spend(ring.effect.name, row.stock or "", held, held, as_needed=True)] if ring and held else []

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
        if doing(acts, "hold_note") is None:
            return []
        note(sim, HOLDING, 1, tag="You hold a note")
        return ["The character holds a note."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Any skill but the one that starts it ends the note, hit or miss."""
        fight, skill = fight_of(sim.state), act.skill
        if skill is None or not fight.own.get(HOLDING) or skill.id == "hold_the_note":
            return []
        move_stock(sim, row, 0)
        note(sim, HOLDING, None, tag="Your note ends")
        return ["The held note ends."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """It grows in a turn without a skill, and heals for all it is; with both paths it adds a verse."""
        state, data, held = sim.state, sim.rules.data, _held(sim.state, row)
        if not fight_of(state).own.get(HOLDING):
            return
        if not turn.found.used:
            move_stock(sim, row, held + row.params["gain"])
        grown = _held(state, row)
        verse = running(state, data).get("verse")
        if grown > held and verse is not None and met(state, data, row.affinity):
            move_stock(sim, verse, _held(state, verse) + verse.params["gain"])
        if grown:
            heal(sim, row.params["heal"] * grown, row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return ["Holding a note"] if fight_of(state).own.get(HOLDING) else []


RULES: dict[str, Path] = {"verse": Verse(), "note": Note()}
