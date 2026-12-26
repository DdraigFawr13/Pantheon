"""Storm's two paths (MP3.S3, D-199).

Charge: clean Storm hits build it, a turn on guard loses some, and a full one overloads the next hit.
Thunder follows: a turn after a clean Storm hit it rolls, and stops a foe, or claps, if Storm struck again.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend, spend
from pantheon.engine.own.parts import (
    Blow,
    Path,
    Turn,
    doing,
    fight_of,
    lose,
    mark,
    marked,
    met,
    move_stock,
    note,
    put,
    running,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

OVERLOAD = "Overload"
DRAWING = "drawing"  # The last exchange that Draw the Lightning covers.
TUNED = "tuned"  # Marked by Storm Song: this guard loses no charge.
OVERLOADED = "overloaded"  # Marked by a hit that overloads, for the thunder after it.

DODGE, DODGES = "spark_dodge", "dodges"  # The skill, marked when it is used; how many attacks miss.

DUE = "thunder"  # The exchange at whose end it sounds.
STORMED = "stormed"  # Marked by a clean Storm hit.
STRUCK = "stormed_foe"  # The foe last hit so, in `Fight.own_words`.
CALLED = "called"  # Marked by Call Thunder.
ROLLING = "rolling"  # The last exchange that Rolling Thunder makes it sound in.
HEARD = "heard"  # The exchange it last sounded in; its tag says how.


def _releases(row: OwnThing, acts: list[Active]) -> bool:
    """Release Charge: it spends the charges itself, so it neither adds one nor overloads."""
    return any(a.kind == "release" and a.params["count"] == row.stock for a in acts)


def _dodge(data: GameData, skill: Skill) -> dict[str, int]:
    """The numbers of Spark Dodge's own effect (MF16.S6b); none for another skill."""
    rows = [data.effect_of(e) for e in skill.effects] if skill.id == DODGE else []
    return {k: n for row in rows if row is not None for k, n in row.params.items() if isinstance(n, int)}


class Charge(Path):
    fed = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        """Spark Dodge spends as many charges as the player says."""
        most = min(_dodge(data, skill).get("most", 0), fight_of(state).counts.get(row.stock or "", 0))
        return tuple(str(n) for n in range(1, most + 1))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id != DODGE:
            return None
        if fight_of(state).extra_move:
            return f"{skill.name} can't be a second move"
        return None if fight_of(state).counts.get(row.stock or "", 0) else "you hold no charge to spend"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == "1":
            return ["You use up 1 charge, and the worst attack on you this turn misses."]
        return [f"You use up {choice} charges, and the {choice} worst attacks on you this turn miss."]

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == DODGE

    def dodges(self, sim: Simulation, row: OwnThing, coming: list[Foe]) -> list[Foe]:
        if not marked(sim.state, DODGE):
            return []
        from pantheon.engine import combat  # It is built on this package.

        worst = sorted(coming, key=lambda f: -combat.blow_percent(sim.state, sim.rules.data, f))
        return worst[: fight_of(sim.state).own.get(DODGES, 0)]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        assert row.stock is not None
        held = fight_of(state).counts.get(row.stock, 0)
        ours = skill is not None and row.affinity in skill.affinities and not _releases(row, acts)
        if not ours or held < data.counts[row.stock].max:
            return []
        return [Spend(OVERLOAD, row.stock, held, row.params["hits"])]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.feeds(row) or _releases(row, blow.acts):
            return []
        fight = fight_of(sim.state)
        assert row.stock is not None
        if not any(s.by == OVERLOAD and s.spent for s in blow.spends):
            move_stock(sim, row, fight.counts.get(row.stock, 0) + row.params["gain"])
            rule = sim.rules.data.counts[row.stock]
            return [f"{rule.name}: {fight.counts[row.stock]} of {rule.max}."]
        mark(sim, OVERLOADED)
        for foe in [f for f in fight.reachable if f is not blow.foe]:
            lose(sim, foe, row.params["others"], OVERLOAD)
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
        if row.stock is None:
            return []
        if (draw := doing(acts, "draw")) is not None:
            note(sim, DRAWING, fight_of(sim.state).exchange + int(draw.params["exchanges"]) - 1)
        if doing(acts, "tune") is not None:
            return self._tune(sim, row)
        if skill.id != DODGE:
            return []
        mark(sim, DODGE)
        note(sim, DODGES, int(choice or 1))
        return [spend(sim, skill.name, row.stock, int(choice or 1))]

    def _tune(self, sim: Simulation, row: OwnThing) -> list[str]:
        """Storm Song: a charge for each verse held, which stay; 1 while no verses are counted."""
        mark(sim, TUNED)
        counts, verse = fight_of(sim.state).counts, running(sim.state, sim.rules.data).get("verse")
        more = counts.get(verse.stock or "", 0) if verse is not None else 1
        move_stock(sim, row, counts.get(row.stock or "", 0) + more)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """A turn on guard loses one, but for one that Storm Song or Draw the Lightning makes. The latter adds
        one for each foe whose blow was aimed at the character, landed or not."""
        fight = fight_of(sim.state)
        if row.stock is None:
            return
        held = fight.counts.get(row.stock, 0)
        if fight.own.get(DRAWING, 0) >= fight.exchange:
            move_stock(sim, row, held + len(turn.hitters), "The blows draw lightning. ")
        elif turn.guarded and not marked(sim.state, TUNED):
            move_stock(sim, row, held - row.params["drop"], "Your guard lets a charge go. ")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = fight_of(state).own.get(DRAWING, 0) - fight_of(state).exchange + 1
        return [f"Drawing the lightning: {left} turn{'s' if left > 1 else ''}"] if left > 0 else []


class Thunder(Path):
    fed = True

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.feeds(row):
            return []
        mark(sim, STORMED)
        note(sim, STRUCK, blow.foe.id)
        if (roll := doing(blow.acts, "roll")) is not None:
            note(sim, ROLLING, fight_of(sim.state).exchange + int(roll.params["exchanges"]))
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
        if doing(acts, "call") is not None:
            mark(sim, CALLED)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """It sounds if it is due or called, then it is set for the next exchange if there is cause. The
        thunder after an overload claps whatever this turn was, when both paths run."""
        fight = fight_of(sim.state)
        now, again, called = fight.exchange, marked(sim.state, STORMED), marked(sim.state, CALLED)
        overloaded = fight.own.get(OVERLOADED) == now - 1 and met(sim.state, sim.rules.data, row.affinity)
        if fight.own.get(DUE) == now or called:
            if overloaded or (again and not called):
                note(sim, HEARD, now, tag="Thunder claps over every foe")
                for foe in fight.reachable:
                    lose(sim, foe, row.params["clap"], "the thunder")
            else:
                self._roll(sim, row)
        note(sim, DUE, now + 1 if again or fight.own.get(ROLLING, 0) > now else None)

    def _roll(self, sim: Simulation, row: OwnThing) -> None:
        """It stops the foe Storm struck last, or the first within reach."""
        fight = fight_of(sim.state)
        last = [f for f in fight.reachable if f.id == fight.own_words.get(STRUCK)]
        foe = next(iter([*last, *fight.reachable]), None)
        if foe is None:
            return
        said = put(sim, foe, "held", row.params["hold"], "Thunder: held")
        note(sim, HEARD, fight.exchange, tag=f"Thunder rolls. {said.rstrip('.')}")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        fight = fight_of(state)
        if fight.own.get(DUE) != fight.exchange:
            return []
        left = fight.own.get(ROLLING, 0) - fight.exchange + 1
        return [f"Thunder: due this turn{f' and {left - 1} more' if left > 1 else ''}"]

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """It is due at the end of this exchange."""
        now = fight_of(sim.state).exchange
        if fight_of(sim.state).own.get(DUE) == now:
            return []
        note(sim, DUE, now, tag="Thunder is due this turn")
        return ["Thunder is due this turn."]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        """Due in the exchange that has just closed, or to be due by a Storm hit in it."""
        fight = fight_of(state)
        return any(fight.own.get(k, -1) >= fight.exchange - 1 for k in (DUE, STORMED))


RULES: dict[str, Path] = {"charge": Charge(), "thunder": Thunder()}
