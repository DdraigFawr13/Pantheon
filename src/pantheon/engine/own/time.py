"""Time (MF15.S9, D-247; docs/specs/affinity-time.md). Its rows are in `world/data/affinities/time.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own (D-251;
docs/specs/varied-skills/s5.md). The number of turns owed lasts from one fight to the next, so it is in
`GameState.skill_notes`; the turn that is lost if none is paid is on the fight. A foe in a loop shows the
same move again, set as any rule sets one (`shared.set_next`). Hits on a foe outside time are kept by
`foe_hp`, which every hit goes through. What lasts is kept as the last exchange it works in.
"""

from __future__ import annotations

from pantheon.engine import foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend, put_off
from pantheon.engine.magic import CLEAN, HELD, apply_condition
from pantheon.engine.own.death import HOUR
from pantheon.engine.own.joined import Mine
from pantheon.engine.own.parts import (
    AGAIN,
    Act,
    Blow,
    Check,
    Found,
    Later,
    Path,
    Turn,
    can_heal,
    doing,
    fight_of,
    heal,
    lose,
    mark,
    marked,
    met,
    note,
    remember,
    running,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import astray, set_next
from pantheon.engine.state import UNHEALED, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

TIME, BORROWED, LOOP = "time", "borrowed_turns", "time_loop"
OWED = "owed"  # In `GameState.skill_notes`, under the path: how many turns.
LOST_ON = "owed_lost_on"  # On the fight: the turn that is lost if none is paid before it.
PAY = "pay"
GONE = "turn_gone"  # The turn the character paid or lost.
FROM, TO, REPEATS = "loop_from", "loop_to", "loop_repeats"  # On a foe: its turns in a loop, and which move.
SLOWED, LATE = "slow_motion", "late_attack"  # On a foe: the turn it was slowed in; the points still to come.
STOPPED_LATE = "late_stopped"  # On a foe: the turn a clean hit stopped its attack in.
DAYS, TAKE = "days_of_healing", "take"
SLOW_AIR, NOT_YET, TRY, STRIKES_TWICE = "slow_air", "not_yet", "try_again", "lightning_twice"
SEEN, THERE = "seen_it_before", "already_there"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _part(percent: int, off: int) -> int:
    return percent * (100 - off) // 100


def points_of(state: GameState, data: GameData, foe: Foe) -> int:
    """What this foe's attack does now, once every rule has had its say; 0 if it doesn't attack."""
    from pantheon.engine import combat  # It is built on this package.

    return combat.blow_percent(state, data, foe)


# Borrowed Turns ---------------------------------------------------------------------------------------------


def owed(state: GameState) -> int:
    """The turns the character owes."""
    return int(state.skill_notes.get(BORROWED, {}).get(OWED, 0))


def _owe(sim: Simulation, row: OwnThing, turns: int) -> None:
    said = f"you owe {turns_word(turns)}" if turns else "you owe nothing"
    remember(sim, row, tag=f"{row.name}: {said}", **{OWED: turns or None})


class BorrowedTurns(Path):
    """Act twice now, and lose a turn later: when the player chooses, or when time takes it."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        owes = owed(state)
        if skill.id == "buy_time" and not owes:
            return "you owe no turn"
        if skill.id == "borrow_a_turn":
            if fight_of(state).extra_move:
                return "a second move can't borrow a turn"
            if owes >= row.params["most"]:
                return f"you owe {turns_word(owes)}, and nobody lends you more"
        return None

    def started(self, sim: Simulation, row: OwnThing) -> None:
        self._starts(sim, row.params["turns"] - 1)  # This turn is the first of them.

    def _starts(self, sim: Simulation, turns: int) -> None:
        """The turns in which the oldest one owed can be paid, before one is lost."""
        note(sim, LOST_ON, _now(sim.state) + turns if owed(sim.state) else None)

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        borrows = act.skill is not None and act.skill.id == "borrow_a_turn" and act.kind == "attack"
        if not borrows or owed(state) >= row.params["most"]:
            return None
        return "You borrow a turn: you make another move now, and you owe one"

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.again == row.id:
            had = owed(sim.state)
            _owe(sim, row, had + 1)
            if not had:
                self._starts(sim, row.params["turns"])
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
        if (buys := doing(acts, "buy")) is None:
            return []
        note(sim, LOST_ON, fight_of(sim.state).own.get(LOST_ON, 0) + int(buys.params["turns"]))
        return [f"The turn the character owes can wait {turns_word(int(buys.params['turns']))} longer."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        steals = doing(acts, "steal")
        return [Spend(steals.effect.name, "", 0, owed(state))] if steals is not None and owed(state) else []

    def brought_down(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        if sim.by != "steal_time" or not owed(sim.state):
            return []
        self._settle(sim, row, 0)
        return ["The character takes its time from it, and owes nothing."]

    def _settle(self, sim: Simulation, row: OwnThing, left: int) -> None:
        _owe(sim, row, left)
        self._starts(sim, row.params["turns"])

    # A turn goes by.

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (PAY,) if owed(state) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        fight = fight_of(state)
        if move != "guard" or skill is not None:
            return "a turn you owe is paid by doing nothing: move guard with no skill"
        if fight.extra_move or fight.free_move or fight.rare.get("stop_time"):
            return "a turn you owe is paid with a whole turn, not with one of two moves"
        return None

    def idles(self, state: GameState, row: OwnThing, choice: str) -> str:
        return "The character pays a turn they owed, and does nothing."

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice == PAY:
            self._gone(sim, row)
        return []

    def takes_turn(self, sim: Simulation, row: OwnThing) -> str:
        lost_on = fight_of(sim.state).own.get(LOST_ON)
        if not owed(sim.state) or lost_on is None or _now(sim.state) < lost_on:
            return ""
        self._gone(sim, row)
        return "Time takes the turn you owed"

    def _gone(self, sim: Simulation, row: OwnThing) -> None:
        mark(sim, GONE)
        self._settle(sim, row, owed(sim.state) - 1)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """A path taken up in the middle of things still knows when."""
        if owed(sim.state) and fight_of(sim.state).own.get(LOST_ON) is None:
            self._starts(sim, row.params["turns"])

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if owed(sim.state):
            _owe(sim, row, 0)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        left = owed(state) - 1
        after = f"You still owe {turns_word(left)}." if left else "Then you owe nothing."
        return [f"You do nothing this turn: no attack and no block. {after}"]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not (owes := owed(state)):
            return []
        left = fight_of(state).own.get(LOST_ON, _now(state) + 1) - _now(state)
        when = f"pay one within {turns_word(left)}, or lose the turn after" if left > 0 else "one is lost now"
        return [f"You owe {turns_word(owes)}: {when}"]

    def lasts(self, state: GameState, row: OwnThing) -> str:
        owes = owed(state)
        return f"You owe {turns_word(owes)}, until you pay in a fight or take a full rest." if owes else ""


# Time Loop --------------------------------------------------------------------------------------------------


def repeating(state: GameState, data: GameData, foe: Foe) -> int:
    """How many turns in a row this foe has repeated itself, this one counted; 0 if it does something else."""
    since, to = foe.own.get(FROM), foe.own.get(TO, 0)
    now = _now(state)
    if since is None or not since <= now <= to or _which(data, foe) != foe.own.get(REPEATS):
        return 0
    return now - since + 1


def _which(data: GameData, foe: Foe) -> int:
    """The move this foe shows, as a number."""
    return next(n for n, i in enumerate(data.combat.intents) if i.id == foe.intent)


class TimeLoop(Path):
    """The foe does the same thing again: at half its damage, or behind a block that no longer helps."""

    def aims(self, skill: Skill) -> bool:
        return skill.id == "once_more"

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
        if doing(acts, "repeat") is None:
            return []
        return self._loop(sim, row, next(f for f in fight_of(sim.state).foes if f.id == target))

    def _loop(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        data, now = sim.rules.data, _now(sim.state)
        if foe.own.get(TO) == now + 1:
            return []  # It is to do so already, by the first of two moves.
        done = repeating(sim.state, data, foe)
        intent = next(i for i in data.combat.intents if i.id == foe.intent)
        if done >= row.params["blocks" if intent.guards else "most"]:
            return [f"{foe.name} can't be made to repeat itself again."]
        if not set_next(sim, foe, foe.intent, row.name, first=True):
            return []
        since = foe.own[FROM] if done else now + 1
        for key, to in ((FROM, since), (TO, now + 1), (REPEATS, _which(data, foe))):
            note(sim, key, to, foe)
        return [f"{foe.name} will do the same thing again."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled or not blow.feeds(row):
            return []
        if doing(blow.acts, "break") is None:
            return self._loop(sim, row, blow.foe)
        if not repeating(sim.state, sim.rules.data, blow.foe):
            return []
        for key in (FROM, TO, REPEATS):
            note(sim, key, None, blow.foe)
        return [f"The loop around {blow.foe.name} breaks."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        breaks, done = doing(acts, "break"), repeating(state, data, foe)
        return [Spend(breaks.effect.name, "", 0, done)] if breaks is not None and done else []

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return repeating(state, data, foe) > 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if not repeating(state, data, foe):
            return percent
        if marked(state, GONE) and met(state, data, row.affinity):
            return 0  # The turn that the character lost is lost to it too.
        return _part(percent, row.params["cut"])

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Those that lose the turn with the character were stopped in it."""
        state, data = sim.state, sim.rules.data
        if not marked(state, GONE) or not met(state, data, row.affinity):
            return []
        with_you = [f for f in fight_of(state).standing if repeating(state, data, f)]
        for foe in with_you:
            note(sim, "stopped", _now(state), foe)
        return [f"{foe.name} loses the turn too." for foe in with_you]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        since, now = foe.own.get(FROM), _now(state)
        return {"loop": now - since + 1} if since is not None and since <= now <= foe.own.get(TO, 0) else {}


# Skills with a rule of their own ----------------------------------------------------------------------------


class SlowMotion(Mine):
    """The foe's next attack hangs in the air. It comes with the one after it, and one stop stops both."""

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, now = blow.foe, _now(sim.state)
        if foe.own.get(SLOWED) or foe.own.get(LATE):
            note(sim, STOPPED_LATE, now, foe)
        if not self.is_mine(blow.skill, row) or not foe.hp:
            return []
        note(sim, SLOWED, now, foe)
        return [f"{foe.name} moves as if under water."]

    def _hangs(self, state: GameState, foe: Foe) -> bool:
        return 0 < foe.own.get(SLOWED, 0) < _now(state)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if self._hangs(state, foe):
            return 0
        return percent + foe.own.get(LATE, 0) if percent else 0

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        state, data = sim.state, sim.rules.data
        for foe in fight_of(state).standing:
            late, stopped = foe.own.get(LATE), foe.own.get(STOPPED_LATE) == _now(state)
            if self._hangs(state, foe):
                since = foe.own[SLOWED]
                note(sim, SLOWED, None, foe)
                points = points_of(state, data, foe)
                if not points:  # It blocked, or could not attack: the next one hangs.
                    note(sim, SLOWED, since, foe)
                    continue
                left = points * row.params["late"] // 100
                note(sim, LATE, None if stopped else left or None, foe)
            elif late and (stopped or points_of(state, data, foe)):
                note(sim, LATE, None, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        found = {"slowed attack": 1} if foe.own.get(SLOWED) else {}
        return found | ({"late attack": 1} if foe.own.get(LATE) else {})


class TooLate(Mine):
    """One hit more, for letting the foe go first (`lets_strike`)."""

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self.is_mine(skill, row) else []


class SkipAhead(Mine):
    """The turn goes by without the character, and so do the waits of their other skills."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if not [s for s in sim.state.cooldowns if s != row.id]:
            return []
        tag = f"{row.name}: your other skills are ready {turns_word(row.params['sooner'])} sooner"
        sim.emit("waits_shortened", {"turns": row.params["sooner"], "but": row.id, "tag": tag})
        return []


class _Unrolled(Mine):
    """A skill that always works."""

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return skill is not None and skill.lower() == row.id


class DaysOfHealing(_Unrolled):
    """The days gather while the character fights, until they are taken with any move."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "the days are gathering already" if fight_of(state).own.get(DAYS) else None

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return self.is_mine(skill, row)

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return self.is_mine(skill, row)

    def mend_percent(self, state: GameState, row: OwnThing, percent: int) -> int:
        return 0

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, DAYS)
        return ["The days begin to gather."]

    def _worth(self, state: GameState, row: OwnThing) -> int:
        """The percent of full HP they heal if taken now."""
        since = fight_of(state).own.get(DAYS, _now(state))
        return min(row.params["most"], _now(state) - since) * row.params["percent"]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (TAKE,) if self._worth(state, row) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        return None if can_heal(state) else "nothing can heal you now"

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != TAKE:
            return []
        healed = heal(sim, self._worth(sim.state, row), row.name, skill=True)
        note(sim, DAYS, None)
        return [f"{row.name} heals {healed} HP."]

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"You heal {self._worth(state, row)}% of your full HP, and the days are gone."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not fight_of(state).own.get(DAYS):
            return []
        now, most = self._worth(state, row), row.params["most"] * row.params["percent"]
        full = "as much as they ever will" if now == most else f"more each turn, {most}% at most"
        return [f"{row.name}: worth {now}% of your full HP now, {full}"]


class SlowAir(Mine):
    """Everything that comes at the character comes slower."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, SLOW_AIR, _now(sim.state) + row.params["turns"] - 1)
        return ["The air turns thick and slow."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        up = turns_left(state, fight_of(state).own.get(SLOW_AIR))
        return _part(percent, row.params["less"]) if up else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(SLOW_AIR))
        less = row.params["less"]
        return [f"{row.name}: attacks on you do {less}% less damage, {turns_word(left)}"] if left else []


class NotYet(Mine):
    """What gets through the block comes a turn late, and not at all from a foe that is down by then."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, NOT_YET)
        return []

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if marked(sim.state, NOT_YET):
            note(sim, NOT_YET, _now(sim.state), foe)
        return None

    def pays_hp(self, sim: Simulation, row: OwnThing, amount: int) -> tuple[int, str]:
        state = sim.state
        if not marked(state, NOT_YET):
            return 0, ""
        by = [f for f in fight_of(state).standing if f.own.get(NOT_YET) == _now(state)]
        points = {f.id: n for f in by if (n := points_of(state, sim.rules.data, f))}
        whole, left, shares = sum(points.values()), amount, dict[str, int]()
        for foe, n in points.items():
            shares[foe] = min(left, -(-amount * n // whole))
            left -= shares[foe]
        said = f"{row.name}: {amount} HP of damage comes at the end of next turn"
        put_off(sim, row.id, shares or {"": amount}, row.params["turns"], said)
        return amount, f"{said}."


class StandStill(Mine):
    """A foe outside time: what hits it waits, and lands all at once with one hit more."""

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
        if not self.is_mine(skill, row) or outcome not in CLEAN:
            return []
        foe = next(f for f in fight_of(sim.state).foes if f.id == target)
        return self._holds(sim, row, foe, row.params["exchanges"])

    def landed(
        self, sim: Simulation, row: OwnThing, skill: Skill, target: str | None, short: int
    ) -> list[str]:
        """The two-turn spell holds it longer (D-210)."""
        foe = next((f for f in fight_of(sim.state).standing if f.id == target), None)
        if foe is None or not self.is_mine(skill, row):
            return []
        return self._holds(sim, row, foe, row.params["exchanges"] + row.params["longer"] - short)

    def _holds(self, sim: Simulation, row: OwnThing, foe: Foe, turns: int) -> list[str]:
        if not foe.conditions.get(HELD):
            return []  # It shook the hold off.
        apply_condition(sim, foe, HELD, turns, tag=f"{row.name}: {HELD} ({turns})")
        note(sim, foe_hp.OUTSIDE, _now(sim.state) + foe.conditions[HELD] - 1, foe)
        return [f"{foe.name} stands outside time."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not foe_hp.outside(blow.foe):
            return []
        return [f"The hits on {blow.foe.name} wait until time comes back to it."]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        for foe in fight_of(sim.state).standing:
            if foe.own.get(foe_hp.OUTSIDE, _now(sim.state) + 1) <= _now(sim.state):
                foe_hp.lets_land(sim, foe, row.params["hits"], source="own", tag=row.name)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(foe_hp.OUTSIDE))
        found = {"outside time": left} if left else {}
        return found | ({"hits to come": n} if (n := foe.own.get(foe_hp.WAITING_HITS, 0)) else {})


class TryAgain(Mine):
    """The next attack that misses rolls once more."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, TRY, 1)
        return []

    def luck(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> str:
        up = state.fight is not None and state.fight.own.get(TRY)
        return AGAIN if up and check.move == "attack" else ""

    def lucky(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        note(sim, TRY, None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up = fight_of(state).own.get(TRY)
        return [f"{row.name}: the next attack of yours that misses rolls once more"] if up else []


# Joined skills ----------------------------------------------------------------------------------------------


class AlreadyThere(Mine):
    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self.is_mine(skill, row)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self.is_mine(act.skill, row):
            foe = next(f for f in fight_of(sim.state).foes if f.id == act.target)
            note(sim, THERE, _now(sim.state), foe)
        return []

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if foe.own.get(THERE) != _now(sim.state):
            return None
        return astray(sim, foe, f"{foe.name} strikes where the character no longer is")


class LightningTwice(Mine):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, STRIKES_TWICE, _now(sim.state) + row.params["turns"], blow.foe)
        return [f"The air around {blow.foe.name} still smells of lightning."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).standing:
            if foe.own.get(STRIKES_TWICE) == _now(sim.state):
                lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(STRIKES_TWICE))
        return {"lightning to come": left} if left else {}


class HealAhead(Mine):
    """All the healing of the next turns, now."""

    def mend_percent(self, state: GameState, row: OwnThing, percent: int) -> int:
        return row.params["heal"]

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if can_heal(state) else "nothing can heal you now"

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
        if not self.is_mine(skill, row) or outcome is Outcome.FAILURE:
            return []
        note(sim, UNHEALED, _now(sim.state) + row.params["turns"])
        return [f"For {turns_word(row.params['turns'])}, nothing can heal the character."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(UNHEALED))
        return [f"{row.name}: nothing can heal you, {turns_word(left)}"] if left else []


class EarlyGrave(Mine):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """The hour is Death's path's, so it moves only while that one is carried."""
        left = blow.foe.own.get(HOUR)
        if left is None or blow.felled or not blow.hits or HOUR not in running(sim.state, sim.rules.data):
            return []
        to = max(1, left - row.params["sooner"])
        said = f"{blow.foe.name}'s hour is {turns_word(to)} away"
        note(sim, HOUR, to, blow.foe, tag=said)
        return [f"{said}."] if to != left else []


class SeenItBefore(Mine):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        from pantheon.engine import combat  # It draws the foes' moves, and is built on this package.

        note(sim, SEEN, _now(sim.state) + 1)
        up = fight_of(sim.state).standing
        return [w for foe in up for w in combat.show_moves(sim, foe, row.params["moves"], row.name)]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _part(percent, row.params["cut"]) if marked(state, SEEN) else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        at, now = fight_of(state).own.get(SEEN, 0), _now(state)
        when = "this turn" if at == now else "next turn"
        return [f"{row.name}: attacks on you do half damage {when}"] if at >= now else []


RULES: dict[str, Path] = {BORROWED: BorrowedTurns(), LOOP: TimeLoop()}
SKILLS: dict[str, Path] = {
    SLOWED: SlowMotion(),
    "too_late": TooLate(),
    "skip_ahead": SkipAhead(),
    DAYS: DaysOfHealing(),
    SLOW_AIR: SlowAir(),
    NOT_YET: NotYet(),
    "stand_still": StandStill(),
    TRY: TryAgain(),
    THERE: AlreadyThere(),
    STRIKES_TWICE: LightningTwice(),
    "heal_ahead": HealAhead(),
    "early_grave": EarlyGrave(),
    SEEN: SeenItBefore(),
}
