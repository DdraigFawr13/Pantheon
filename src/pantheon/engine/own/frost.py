"""Frost's two paths (MP3.S3, D-199).

Cold that deepens: each clean Frost hit makes a foe colder and its blows weaker, until it freezes.
Kept on ice: a clean Frost hit makes what is already on a foe last longer.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import HELD
from pantheon.engine.own.parts import (
    Blow,
    Found,
    Later,
    Path,
    Turn,
    can_stop,
    doing,
    fight_of,
    lengthen,
    met,
    note,
    on_foes,
    put,
    running,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

COLD = "cold"  # On a foe.
SHATTERS = "The ice shatters"
FROZEN = "frozen"  # On a foe, for as long as the hold that came with it.
ICE = "ice"  # The last exchange that Keep on Ice covers.


def _frozen(foe: Foe) -> bool:
    return bool(foe.own.get(FROZEN)) and foe.conditions.get(HELD, 0) > 0


def is_cold(foe: Foe) -> bool:
    """Whether there is any cold on a foe: the path's, or being chilled or held."""
    return bool(foe.own.get(COLD)) or any(foe.conditions.get(c, 0) > 0 for c in (HELD, "chilled"))


def _iced(state: GameState) -> bool:
    fight = fight_of(state)
    return fight.own.get(ICE, 0) >= fight.exchange


class Cold(Path):
    fed = True
    gives = SHATTERS

    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        return row.params["cut"] * foe.own.get(COLD, 0)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(SHATTERS, "", 0, row.params["hits"])] if _frozen(foe) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Any clean hit shatters a frozen foe, and that one leaves no cold on it; Frost's own chill it."""
        foe, words = blow.foe, []
        shattered = blow.hits > 0 and bool(foe.own.get(FROZEN))
        if shattered:
            note(sim, FROZEN, None, foe)
            if not blow.felled and foe.conditions.get(HELD, 0) > 0:
                sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": HELD})
        if not blow.feeds(row):
            return []
        deeper, wave = doing(blow.acts, "deepen"), doing(blow.acts, "spread_cold")
        if not shattered:
            words.append(
                self._chill(sim, row, foe, int(deeper.params["cold"]) if deeper else row.params["gain"])
            )
        for other in [f for f in fight_of(sim.state).reachable if f is not foe] if wave else []:
            assert wave is not None
            words.append(self._chill(sim, row, other, int(wave.params["cold"])))
        return words

    def _chill(self, sim: Simulation, row: OwnThing, foe: Foe, cold: int) -> str:
        if foe.hits_left <= 0 or _frozen(foe):
            return ""
        most = row.params["most"]
        note(sim, COLD, min(most, foe.own.get(COLD, 0) + cold), foe)
        if self._freeze(sim, row, foe):
            return f"{foe.name} freezes."
        return f"{foe.name}'s cold: {foe.own[COLD]} of {most}."

    def _freeze(self, sim: Simulation, row: OwnThing, foe: Foe) -> bool:
        """At full cold, unless it was stopped too lately: then it stays as cold, and `end` tries again. With
        both paths, one that freezes while Keep on Ice runs stays so for longer."""
        if foe.own.get(COLD, 0) < row.params["most"] or not can_stop(sim, foe):
            return False
        ice = running(sim.state, sim.rules.data).get("on_ice")
        kept = ice is not None and met(sim.state, sim.rules.data, row.affinity) and _iced(sim.state)
        put(sim, foe, HELD, (ice if kept and ice is not None else row).params["hold"], "Frozen: held")
        if foe.conditions.get(HELD, 0) <= 0:  # It shook the hold off.
            return False
        note(sim, COLD, None, foe)
        note(sim, FROZEN, 1, foe, tag=f"{foe.name} freezes")
        return True

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).reachable:
            self._freeze(sim, row, foe)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        for foe in fight_of(sim.state).standing:
            if foe.own.get(FROZEN) and not _frozen(foe):
                note(sim, FROZEN, None, foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        if _frozen(foe):
            return {"frozen, extra hits": row.params["hits"]}
        return {COLD: foe.own[COLD]} if foe.own.get(COLD) else {}

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        return [w for w in [self._chill(sim, row, foe, 1)] if w] if foe is not None else []

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, COLD, FROZEN)


class OnIce(Path):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        thaw = doing(acts, "thaw")
        marks = sum(left > 0 for left in foe.conditions.values())
        return [Spend(thaw.effect.name, "", 0, min(int(thaw.params["most"]), marks))] if thaw else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """What it had before the hit lasts longer; what the hit itself put on it does not."""
        if not blow.feeds(row) or blow.felled:
            return []
        p = row.params
        kept = [
            c
            for c in sorted(blow.seen.conditions)
            if lengthen(sim, blow.foe, c, p["longer"], p["most"], row.name)
        ]
        named = [c.name if (c := sim.rules.data.condition_of(i)) else i for i in kept]
        return [f"The ice keeps {blow.foe.name} {' and '.join(named)} for longer."] if named else []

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
        keep = doing(acts, "keep")
        if keep is None:
            return []
        note(sim, ICE, fight_of(sim.state).exchange + int(keep.params["exchanges"]) - 1)
        return [f"Every mark on the foes is kept on ice for {keep.params['exchanges']} turns."]

    def counts_down(self, state: GameState, row: OwnThing, foe: Foe, condition: str) -> bool:
        return not _iced(state)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = fight_of(state).own.get(ICE, 0) - fight_of(state).exchange + 1
        return [f"{row.name}: {left} turn{'s' if left > 1 else ''}"] if left > 0 else []


RULES: dict[str, Path] = {"cold": Cold(), "on_ice": OnIce()}
