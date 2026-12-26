"""Light's two paths (MP3.S7, D-199).

What the light shows: a clean Light hit shows a foe's weak spot, and guarding shows the next blow coming.
Coloured light: Light takes on the affinity of the skill used just before it, and leaves that one's mark.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    Blow,
    Found,
    Path,
    Turn,
    doing,
    fight_of,
    heal,
    met,
    note,
    on_foes,
    put,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

SPOT = "weak_spot"  # On a foe, in its `own`.
SHOWN = "Weak spot"
LIT = "lit"  # On a foe: the exchange in which a joined skill shows its weak spot.
FORESEEN = "blows_foreseen"  # The exchange in which no blow lands, after Reveal Attack.

COLOURS = "colours"  # The other affinities used this fight, the last one last, in `Fight.own_words`.
AFTER = "last_skill"  # The affinity of the last skill used, or `NONE`.
NONE = "none"
LEAVES: dict[str, tuple[str, int]] = {  # What each affinity's colour leaves on a foe, and for how long.
    "flame": ("burning", 1),
    "frost": ("chilled", 2),
    "tide": ("prone", 2),
    "storm": ("held", 2),
    "wind": ("winded", 2),
    "stone": ("prone", 2),
    "iron": ("bleeding", 1),
    "growth": ("bleeding", 1),
    "beast": ("bleeding", 1),
    "shadow": ("frightened", 2),
    "death": ("withered", 2),
    "mind": ("shaken", 2),
    "song": ("dismayed", 2),
    "blood": ("bleeding", 1),
    "binding": ("cursed", 2),
    "spirit": ("frightened", 2),
    "space": ("sundered", 2),
}
HEALS = "life"  # Its colour leaves no mark: it heals the character.


class WeakSpot(Path):
    fed = True
    gives = SHOWN

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(SHOWN, "", 0, row.params["hits"])] if foe.own.get(SPOT) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """The hit that uses a weak spot shows no new one, unless it is Reveal Weakness or a joined skill lit
        that foe."""
        if not blow.hits:
            return []
        used, every = _uses_spot(blow), doing(blow.acts, "reveal") is not None
        if used:
            note(sim, SPOT, None, blow.foe)
        if every:
            seen = [f for f in fight_of(sim.state).reachable if not f.own.get(SPOT)]
        else:
            fight = fight_of(sim.state)
            lit = [f for f in fight.reachable if f.own.get(LIT) == fight.exchange and not f.own.get(SPOT)]
            first = blow.feeds(row) and not used and blow.foe.hp and blow.foe not in lit
            seen = [blow.foe, *lit] if first else lit
        for foe in seen:
            note(sim, SPOT, 1, foe, tag=f"{foe.name}'s weak spot shows")
        return [f"{f.name}'s weak spot shows." for f in seen]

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
        if doing(acts, "see_blow") is None:
            return []
        note(sim, FORESEEN, fight_of(sim.state).exchange + 1, tag="The next blow is seen coming")
        return ["The character sees the next blow coming: next turn none lands."]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        fight = fight_of(state)
        return "Seen coming" if fight.own.get(FORESEEN) == fight.exchange else None

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return ["Seen coming: no blow lands this turn"] if self.slips(state, row) else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"weak spot": 1} if foe.own.get(SPOT) else {}

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        if foe is None or not foe.hp or foe.own.get(SPOT):
            return []
        note(sim, SPOT, 1, foe, tag=f"{foe.name}'s weak spot shows")
        return [f"{foe.name}'s weak spot shows."]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, SPOT)


def _uses_spot(blow: Blow) -> bool:
    return blow.hits > 0 and any(s.by == SHOWN for s in blow.spends)


def _colours(state: GameState) -> list[str]:
    return fight_of(state).own_words.get(COLOURS, "").split()


def _colour_of(state: GameState, row: OwnThing, skill: Skill | None) -> str | None:
    """The affinity whose colour this hit takes: a Light skill's, right after a skill of another one."""
    last = fight_of(state).own_words.get(AFTER, NONE)
    ours = skill is not None and row.affinity in skill.affinities
    return last if ours and last not in (NONE, row.affinity) else None


class Colours(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "every_colour" and not _colours(state):
            return "you have used no other affinity in this fight"
        return None

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        found, every = [], doing(acts, "every_colour")
        if (colour := _colour_of(state, row, skill)) is not None:
            found.append(Spend(f"{data.affinities.label(colour)}-coloured light", "", 0, row.params["hits"]))
        if every is not None:
            found.append(Spend(every.effect.name, "", 0, len(_colours(state))))
        return found

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """The colour goes on the foe that was hit, or, when both paths run and this hit used a weak spot, on
        every foe: then it is the last colour there was, this hit's own if it has one."""
        if not blow.hits:
            return []
        state, foes = sim.state, [blow.foe]
        colour = _colour_of(state, row, blow.skill)
        if _uses_spot(blow) and met(state, sim.rules.data, row.affinity):
            foes = fight_of(state).reachable
            own = blow.skill.affinities if blow.skill is not None else ()
            before = [*_colours(state), *(a for a in own if a != row.affinity)]
            colour = colour or next(reversed(before), None)
        if colour is None:
            return []
        name = f"{sim.rules.data.affinities.label(colour)}-coloured light"
        if colour == HEALS:
            healed = heal(sim, row.params["heal"], name)
            return [f"{name} heals {healed} HP."] if healed else []
        condition, turns = LEAVES.get(colour) or sim.rules.data.affinities.colours[colour]
        said = f"{name}: {condition} ({turns})"
        return [put(sim, f, condition, turns, said) for f in foes if f.hp]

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
        white = doing(acts, "white")
        if white is None:
            return []
        each = int(white.params["heal"])
        healed = heal(sim, each * (1 + len(_colours(sim.state))), skill.name, skill=True)
        return [f"{skill.name} heals {healed} HP."] if healed else []

    def _remember(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        """Take in the skills just used, hit or miss. A plain move is no skill, and a skill of no affinity
        has no colour. A joined skill has those of both its affinities, the second one last; one that joins
        Light has the other's."""
        known, most = {s.id: s.affinities for s in sim.rules.data.skills}, row.params["most"]
        for skill in found.used:
            both = known.get(skill, ())
            colours = [a for a in both if a != row.affinity]
            note(sim, AFTER, next(reversed(colours or both), NONE))
            for colour in colours:
                kept = [c for c in _colours(sim.state) if c != colour]
                note(sim, COLOURS, " ".join([*kept, colour][-most:]))

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._remember(sim, row, found)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._remember(sim, row, turn.found)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        held = [data.affinities.label(c) for c in _colours(state)]
        if not held:
            return []
        ready = fight_of(state).own_words.get(AFTER) not in (NONE, row.affinity)
        return [f"Colours: {', '.join(held)}{f' ({held[-1]} in your next Light hit)' if ready else ''}"]


RULES: dict[str, Path] = {"weak_spot": WeakSpot(), "colours": Colours()}
