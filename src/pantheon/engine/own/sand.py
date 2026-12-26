"""Sand (MF15.S5, D-247; docs/specs/affinity-sand.md). Its rows are in `world/data/affinities/sand.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own (D-251;
docs/specs/varied-skills/s5.md). What lasts is kept as the last exchange it works in, the one now played too.
What is worn away is kept as the exchange from which it counts: always the next one, so that a card can say
what this one does before the move is made.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import guarding
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Found,
    Later,
    Path,
    Turn,
    can_stop,
    doing,
    fight_of,
    lose,
    mark,
    marked,
    met,
    note,
    on_foes,
    remember,
    running,
    stops,
    turns_left,
    turns_word,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

SAND, SINKING, WORN = "sand", "sinking", "worn"
HEAVY, BLOCKS, BURIED = "heavy", "guard", "buried"
SUNK, QUICK = "sunk", "quicksand"  # The steps, on a foe; the turn Quicksand was used in.
GUARD, ARM, FEET = PARTS = (
    "worn_guard",
    "worn_arm",
    "worn_feet",
)  # On a foe, as a burial takes them.
CHOICES = {"block": GUARD, "weapon": ARM, "footing": FEET}  # What Scour asks.
NAMES = {GUARD: "block", ARM: "weapon", FEET: "footing"}
SCOURED = "scoured"  # On a foe: the turn Scour hit it in.
WARDED, STEPPED = "sand_ward", "sand_move"  # The turn a Sand block, or a Sand move, was used in.
EYES = "sand_in_eyes"  # On a foe: the turn it got there.
GRIT = "grit"  # On a foe: the turn it got there.
DUST, KICKED = "dust_cloak", "dust_kicked"  # The turn it was used in; how many attacked in it.
SHIFTED, BETWEEN = "shifting_step", "in_between"  # The turn of the step; on a foe, the turn it is the wall.
WHIRL, WHIRL_LAST = "whirl", "whirl_last"  # The turn it was made in, and the last one it hits in.
WHIRLED = "whirl_at"  # On the foe it is at.
STORM, FLOOR, BODY, WET = "storm_of_grit", "desert_floor", "body_of_sand", "wet_sand"
BLAST, BITE, HALF = "sandblast", "bite_from_below", "bite_half_way"
TAKEN = "weapon_taken"  # On a foe, for the fight.


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _of_sand(skill: Skill | None) -> bool:
    return skill is not None and SAND in skill.affinities


def _row(data: GameData, path_id: str) -> OwnThing:
    return next(t for t in data.own_things if t.id == path_id)


# Sinking ----------------------------------------------------------------------------------------------------


def sunk(foe: Foe) -> int:
    return foe.own.get(SUNK, 0)


def _sink(sim: Simulation, foe: Foe, steps: int) -> None:
    """A foe sinks, never past the most. One that is buried, or down, does not."""
    if foe.hp and foe.conditions.get(BURIED, 0) <= 0:
        most = _row(sim.rules.data, SINKING).params["most"]
        note(sim, SUNK, min(most, sunk(foe) + steps), foe)


def _bury(sim: Simulation) -> list[Later]:
    """Who is in as deep as it goes is buried, if it may be stopped; else it waits there until it may."""
    row, found = _row(sim.rules.data, SINKING), []
    for foe in fight_of(sim.state).standing:
        if sunk(foe) < row.params["most"] or not can_stop(sim, foe):
            continue
        note(sim, SUNK, None, foe)
        if met(sim.state, sim.rules.data, SAND):
            _wear(sim, foe, next((p for p in PARTS if not foe.own.get(p)), None))
        turns = row.params["buried"]
        found.append(Later(foe, BURIED, turns, f"{row.name}: buried in sand ({turns})"))
    return found


class Sinking(Path):
    """Foes sink a step each turn they attack you, until they are buried."""

    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        return row.params["cut"] * sunk(foe)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        drag = doing(acts, "drag")
        return [Spend(drag.effect.name, "", 0, sunk(foe))] if drag is not None and sunk(foe) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        if doing(blow.acts, "drag") is not None:
            note(sim, SUNK, None, blow.foe)
        if (hole := doing(blow.acts, "sinkhole")) is not None:
            for foe in fight_of(sim.state).reachable:
                _sink(sim, foe, int(hole.params["sinks"]))
            return ["The ground gives way under every foe."]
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
        if (quick := doing(acts, "quicksand")) is None:
            return []
        note(sim, QUICK, _now(sim.state) * 10 + int(quick.params["sinks"]))
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        turn_of, steps = divmod(fight_of(sim.state).own.get(QUICK, 0), 10)
        for foe in turn.hitters:
            _sink(sim, foe, steps if turn_of == _now(sim.state) else 1)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        return _bury(sim)

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        if foe is None:
            return []
        _sink(sim, foe, 1)
        return [f"{foe.name} sinks a step."]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, SUNK)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"sunk": sunk(foe)} if sunk(foe) else {}


# Worn Away --------------------------------------------------------------------------------------------------


def worn(state: GameState, foe: Foe, part: str) -> bool:
    """Whether this part of the foe is worn away and counts by now."""
    return 0 < foe.own.get(part, 0) <= _now(state)


def _wear(sim: Simulation, foe: Foe, part: str | None) -> None:
    if part is not None and foe.hp and not foe.own.get(part):
        note(sim, part, _now(sim.state) + 1, foe)


class WornAway(Path):
    """What a Sand skill does wears the foe's guard, weapon or footing away for the fight."""

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return tuple(CHOICES) if skill.id == "scour" else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        words = {
            "block": "blocking doesn't help it",
            "weapon": f"its attacks do {row.params['dull']} % less damage",
            "footing": f"your attacks on it have {row.params['slip']} more chances in 100 to succeed",
        }
        if choice not in words:
            return []
        return [f"If you hit, you wear away its {choice}: from next turn on, {words[choice]}."]

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return worn(state, foe, GUARD)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["dull"]) // 100 if worn(state, foe, ARM) else percent

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if check.move != "attack" or state.fight is None:
            return 0
        foe = next((f for f in state.fight.foes if f.id == check.target), None)
        return row.params["slip"] if foe is not None and worn(state, foe, FEET) else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        gone = sum(worn(state, foe, p) for p in PARTS)
        found = [Spend(row.name, "", 0, row.params["hits"])] if gone == len(PARTS) else []
        grind = doing(acts, "grind")
        return [*found, Spend(grind.effect.name, "", 0, gone)] if grind is not None and gone else found

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and blow.foe.hp and _of_sand(blow.skill):
            if doing(blow.acts, "scour") is not None:
                note(sim, SCOURED, _now(sim.state), blow.foe)  # What it wears: `acted`.
            else:
                _wear(sim, blow.foe, GUARD)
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
        if _of_sand(skill) and skill.form in ("ward", "move"):
            mark(sim, STEPPED if skill.form == "move" else WARDED)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        part = CHOICES.get(act.choice or "") if act.skill is not None and act.skill.id == "scour" else None
        if part is None:
            return []
        hit = [f for f in fight_of(sim.state).standing if f.own.get(SCOURED) == _now(sim.state)]
        for foe in hit:
            _wear(sim, foe, part)
        return [f"The sand wears away the {NAMES[part]} of {f.name}." for f in hit]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for key, part in ((WARDED, ARM), (STEPPED, FEET)):
            for foe in turn.hitters if marked(sim.state, key) else ():
                _wear(sim, foe, part)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {f"{NAMES[p]} worn away": 1 for p in PARTS if foe.own.get(p)}


# Skills with a rule of their own ----------------------------------------------------------------------------


class _Mine(Joined):
    def is_mine(self, skill: Skill | None, row: OwnThing) -> bool:
        return skill is not None and skill.id == row.id


class _Lasts(_Mine):
    """A block whose rule works for some turns, this one too. The last one is kept under its id."""

    said = ""

    def left(self, state: GameState, row: OwnThing) -> int:
        return turns_left(state, fight_of(state).own.get(row.id))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"] - 1)
        return [self.said]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.left(state, row)
        return [f"{row.name}: {turns_word(left)}"] if left else []


class SandSpray(_Mine):
    """Sand stays in the eyes until the foe gives its next block up to wipe them."""

    def _in(self, foe: Foe) -> bool:
        return bool(foe.own.get(EYES))

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp or self._in(blow.foe):
            return []
        note(sim, EYES, _now(sim.state), blow.foe)
        return [f"Sand is in the eyes of {blow.foe.name}."]

    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        return row.params["less"] if self._in(foe) else 0

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = next((f for f in state.fight.foes if f.id == check.target), None) if state.fight else None
        return row.params["surer"] if foe is not None and self._in(foe) else 0

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._in(foe)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """A block of the very turn it got there in was up already, so it wipes nothing."""
        for foe in fight_of(sim.state).standing:
            if self._in(foe) and foe.own[EYES] < _now(sim.state) and guarding(sim.rules.data, foe):
                note(sim, EYES, None, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"sand in its eyes": 1} if self._in(foe) else {}


class GritStrike(_Mine):
    """Each heavy attack it makes costs it a hit."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.hp or blow.foe.own.get(GRIT):
            return []
        note(sim, GRIT, _now(sim.state), blow.foe)
        return [f"Grit is in the joints of {blow.foe.name}."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters:
            if foe.hp and foe.intent == HEAVY and foe.own.get(GRIT):
                lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"grit in its joints": 1} if foe.own.get(GRIT) else {}


class DustCloak(_Mine):
    """The more foes attack you, the less next turn's attacks do."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, DUST)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, DUST):
            note(sim, KICKED, min(row.params["most"], len(turn.hitters)))

    def _less(self, state: GameState, row: OwnThing) -> int:
        own = fight_of(state).own
        hidden = own.get(DUST) == _now(state) - 1
        return own.get(KICKED, 0) * row.params["less"] if hidden else 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - self._less(state, row)) // 100

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        less = self._less(state, row)
        return [f"{row.name}: attacks on you do {less} % less this turn"] if less else []


class ShiftingStep(_Mine):
    """No attack lands this turn (its slip); next turn the foe you chose is a wall against the others."""

    def aims(self, skill: Skill) -> bool:
        return True

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        foe = next((f for f in fight_of(sim.state).reachable if f.id == target), None)
        if foe is None:
            return []
        note(sim, SHIFTED, _now(sim.state))
        note(sim, BETWEEN, _now(sim.state) + 1, foe)
        for other in fight_of(sim.state).others(foe.id):  # So that nothing else can stop them right after.
            note(sim, "stopped", _now(sim.state) + 1, other)
        return [f"The sand carries the character behind {foe.name}."]

    def _wall(self, state: GameState) -> Foe | None:
        """The foe that stands in the way this turn, if it still does."""
        return next((f for f in fight_of(state).reachable if f.own.get(BETWEEN) == _now(state)), None)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        wall = self._wall(state)
        return percent if wall is None or wall.id == foe.id else 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        wall = self._wall(state)
        return [f"{row.name}: only {wall.name} can attack you this turn"] if wall is not None else []


class WhirlingSand(_Mine):
    """It wanders from foe to foe, and hits once more at the end of each of the next turns."""

    def _left(self, state: GameState) -> int:
        """The turns it still hits in, the one now played too; 0 in the one it is made in."""
        since, last = fight_of(state).own.get(WHIRL, 0), fight_of(state).own.get(WHIRL_LAST)
        return turns_left(state, last) if since < _now(state) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        mark(sim, WHIRL)
        note(sim, WHIRL_LAST, _now(sim.state) + row.params["turns"])
        self._moves_to(sim, blow.foe)
        return ["The whirl of sand wanders on."]

    def _moves_to(self, sim: Simulation, foe: Foe) -> None:
        for other in fight_of(sim.state).foes:
            note(sim, WHIRLED, 1 if other.id == foe.id else None, other)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        up = fight_of(sim.state).reachable
        if not up or not self._left(sim.state):
            return
        at = next((i for i, f in enumerate(up) if f.own.get(WHIRLED)), -1)
        foe = up[(at + 1) % len(up)]
        self._moves_to(sim, foe)
        lose(sim, foe, row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: hits a foe at the end of the turn, {turns_word(left)}"] if left else []


class StormOfGrit(_Lasts):
    said = "A storm of grit blows around the character."

    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        return row.params["less"] if self.left(state, row) else 0

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.left(sim.state, row) == 1:
            for foe in list(fight_of(sim.state).reachable):
                lose(sim, foe, row.params["hits"], row.name)


class DesertFloor(_Lasts):
    """Sinking for everyone, whether that path is carried or not. The path does its own part if it is."""

    said = "The ground turns to deep sand."

    def _alone(self, state: GameState, data: GameData) -> bool:
        return SINKING not in running(state, data)

    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        return _row(data, SINKING).params["cut"] * sunk(foe) if self._alone(state, data) else 0

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.left(sim.state, row):
            for foe in fight_of(sim.state).reachable:
                _sink(sim, foe, 1)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        return _bury(sim) if self._alone(sim.state, sim.rules.data) else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"sunk": sunk(foe)} if sunk(foe) else {}


class BodyOfSand(_Lasts):
    said = "The character's body turns to sand."

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not percent or not self.left(state, row):
            return percent, ""
        return percent - percent * row.params["cut"] // 100, "Half of it passes through the sand."


class SwallowAWeapon(_Mine):
    """Its attacks are weaker for the fight, and what it held lies in the ground after it."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        if blow.foe.hp:
            note(sim, TAKEN, 1, blow.foe)
        remember(sim, row, whose=blow.foe.name)
        return [f"The sand swallows what {blow.foe.name} fights with."]

    def started(self, sim: Simulation, row: OwnThing) -> None:
        if sim.state.skill_notes.get(row.id, {}).get("whose"):  # Left behind where the last fight was.
            remember(sim, row, whose=None)

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        self.started(sim, row)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["cut"]) // 100 if foe.own.get(TAKEN) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"without its weapon": 1} if foe.own.get(TAKEN) else {}

    def lasts(self, state: GameState, row: OwnThing) -> str:
        whose = state.skill_notes.get(row.id, {}).get("whose")
        if not whose or state.fight is not None:
            return ""
        return f"The weapon of {whose}, if it had one, lies buried where you fought. You can dig it up."


# Joined skills ----------------------------------------------------------------------------------------------


class WetSand(_Lasts):
    """It leans on Sinking: without that path it is only a block."""

    said = "The sand turns heavy and wet."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.left(sim.state, row) and SINKING in running(sim.state, sim.rules.data):
            for foe in turn.hitters:
                _sink(sim, foe, row.params["sinks"])


class Sandblast(_Mine):
    """No guard stands against it for some turns (what is `SHARED`), and to raise one hurts."""

    def _left(self, state: GameState) -> int:
        return turns_left(state, fight_of(state).own.get(BLAST))

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, BLAST, _now(sim.state) + row.params["turns"] - 1)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self._left(sim.state):
            for foe in list(fight_of(sim.state).reachable):
                if foe.intent == BLOCKS:
                    lose(sim, foe, row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: a foe that blocks loses HP, {turns_word(left)}"] if left else []


class BiteFromBelow(_Mine):
    """Out of reach this turn, or half so if the roll fails; no guard is held against what is under it."""

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self.is_mine(skill, row)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self.is_mine(act.skill, row):
            mark(sim, HALF if act.outcome is Outcome.FAILURE else BITE)
        return []

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not percent or not marked(state, HALF):
            return percent, ""
        return percent - percent * row.params["cut"] // 100, "The ground takes a part of it."

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, BITE) else None


class ShallowGrave(_Mine):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        still = self.is_mine(skill, row) and any(n > 0 and stops(data, c) for c, n in foe.conditions.items())
        return [Spend(row.name, "", 0, row.params["hits"])] if still else []


RULES: dict[str, Path] = {SINKING: Sinking(), WORN: WornAway()}
SKILLS: dict[str, Path] = {
    "sand_spray": SandSpray(),
    "grit_strike": GritStrike(),
    "dust_cloak": DustCloak(),
    "shifting_step": ShiftingStep(),
    "whirling_sand": WhirlingSand(),
    STORM: StormOfGrit(),
    FLOOR: DesertFloor(),
    BODY: BodyOfSand(),
    "swallow_a_weapon": SwallowAWeapon(),
    WET: WetSand(),
    BLAST: Sandblast(),
    BITE: BiteFromBelow(),
    "shallow_grave": ShallowGrave(),
}
