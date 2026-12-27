"""The moments of a unique Talent: what must happen in a turn for its change to come (D-261).

Each is asked at the end of a turn, with that turn and those before it as `kept.UniqueTurn` holds them. The
four that the player calls for themselves (Foreseen, Promised, Loud, Feigned) have their words in `WORDS`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN
from pantheon.engine.state import GameState, UniqueFight, UniqueMove, UniqueTurn
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.engine.unique import kept as keeps
from pantheon.world.schemas import GameData

HEAVY = "heavy"
_CLEAN = frozenset(o.value for o in CLEAN)
_PLANS = ("attack", "guard", "cast", "trick", "settle", "study")  # What Promised can name.


@dataclass(frozen=True)
class Turn:
    """The turn that has just ended, and what came before it."""

    state: GameState
    data: GameData
    kept: UniqueFight
    now: UniqueTurn
    before: Sequence[UniqueTurn]

    @property
    def moves(self) -> Sequence[UniqueMove]:
        return self.now.moves

    @property
    def attacks(self) -> list[UniqueMove]:
        return [m for m in self.now.moves if m.move == "attack"]

    @property
    def hits(self) -> list[UniqueMove]:
        """The attacks that got through."""
        return [m for m in self.attacks if worked(m)]

    @property
    def last(self) -> UniqueTurn | None:
        return self.before[-1] if self.before else None

    def skills(self, *, well: bool = False) -> list[str]:
        """The skills it used, or only those that worked."""
        return [m.skill for m in self.moves if m.skill is not None and (worked(m) or not well)]

    def had(self, fact: str) -> bool:
        """Whether it happened now, for the first time in the fight."""
        return fact in self.now.facts and not any(fact in t.facts for t in self.before)


def worked(move: UniqueMove) -> bool:
    return move.outcome is not None and move.outcome != Outcome.FAILURE.value


def _guarded(turn: UniqueTurn | None) -> bool:
    return turn is not None and any(m.move == "guard" for m in turn.moves)


def _blocked(turn: UniqueTurn) -> bool:
    return any(m.move == "guard" and worked(m) for m in turn.moves)


def _heavy(turn: UniqueTurn) -> bool:
    return any(turn.shown.get(foe) == HEAVY for foe in turn.came)


def _did(turn: UniqueTurn) -> list[tuple[str, str | None]]:
    return [(m.move, m.skill) for m in turn.moves]


def _uses(t: Turn, skill: str) -> int:
    """How often the skill has been used in the fight, this turn too."""
    return sum(m.skill == skill for turn in (*t.before, t.now) for m in turn.moves)


def _last_attack(t: Turn) -> UniqueMove | None:
    return next((m for turn in reversed(t.before) for m in reversed(turn.moves) if m.move == "attack"), None)


def _under_half(t: Turn, foe: str | None) -> bool:
    fight = t.state.fight
    return fight is not None and any(f.id == foe and f.hp * 2 < f.max_hp for f in fight.foes)


def dearest(state: GameState, data: GameData) -> set[str]:
    """The skill that costs the character the most mana, or those that share that price."""
    prices = {
        i: skill_cost(state, data, s)
        for i in state.usable_skills
        if (s := skill_data(state, data, i)) is not None and s.pool == "mana"
    }
    most = max(prices.values(), default=0)
    return {i for i, cost in prices.items() if most and cost == most}


def _row(t: Turn) -> int:
    """How many turns in a row have used a skill, up to this one."""
    count = 0
    for turn in (t.now, *reversed(t.before)):
        if not any(m.skill for m in turn.moves):
            break
        count += 1
    return count


def _varied(t: Turn) -> bool:
    """Three different things on three turns, none of which counted for it before."""
    three = (*t.before, t.now)[-3:]
    number = len(t.before) + 1
    apart = number - t.kept.nums.get("varied", 0) >= 3
    done = [_did(turn)[-1:] for turn in three]
    return apart and len(three) == 3 and all(done[i] != done[j] for i in range(3) for j in range(i))


def _promised(t: Turn) -> bool:
    """The promise made two turns ago, also when the next one was made in this turn (`last_plan`)."""
    number = len(t.before) - 1
    found = [t.kept.words.get(k, "") for k in ("plan", "last_plan") if t.kept.nums.get(f"{k}_made") == number]
    if number < 1 or not found:
        return False
    first, _, second = found[0].partition(":")
    return any(m.move == first for m in t.before[-1].moves) and any(m.move == second for m in t.moves)


def _came_times(t: Turn, foe: str) -> int:
    return sum(foe in turn.came for turn in (*t.before, t.now))


MOMENTS: dict[str, Callable[[Turn], bool]] = {
    "patient": lambda t: not t.skills(),
    "practised": lambda t: any(_uses(t, s) == 2 for s in t.skills()),
    "kind": lambda t: t.now.healed > 0,
    "merciful": lambda t: "gave_up" in t.now.facts,
    "coiled": lambda t: bool(t.attacks) and _guarded(t.last),
    "sudden": lambda t: not t.before and bool(t.hits),
    "untouched": lambda t: bool(t.now.came) and not t.now.lost,
    "empty": lambda t: t.had("low_mana"),
    "still": lambda t: _guarded(t.now) and _guarded(t.last),
    "layered": lambda t: "second_mark" in t.now.facts,
    "sly": lambda t: any(m.target in t.now.idle for m in t.attacks),
    "lying": lambda t: any(m.move == "trick" and m.target and worked(m) for m in t.moves),
    "grave": lambda t: "fell" in t.now.facts,
    "last": lambda t: t.had("half_hp"),
    "unbroken": lambda t: _blocked(t.now) and _heavy(t.now),
    "plain": lambda t: any(m.skill is None for m in t.hits),
    "fierce": lambda t: bool(t.hits) and t.now.lost > 0,
    "eager": lambda t: (
        len(t.before) == 1 and bool(t.attacks) and any(m.move == "attack" for m in t.before[0].moves)
    ),
    "restless": lambda t: (
        bool(t.attacks)
        and (was := _last_attack(t)) is not None
        and any(m.target != was.target for m in t.attacks)
    ),
    "wayward": lambda t: any(not worked(m) for m in t.attacks),
    "steadfast": lambda t: _heavy(t.now) and t.now.lost > 0,
    "unmoved": lambda t: (
        t.last is not None and _did(t.last) == _did(t.now) and any(worked(m) for m in t.moves)
    ),
    "hunting": lambda t: any(_under_half(t, m.target) for m in t.hits),
    "bristling": lambda t: t.now.lost > 0 and not any(turn.lost for turn in t.before),
    "radiant": lambda t: any(m.outcome == Outcome.TRIUMPH.value for m in t.moves),
    "spotless": lambda t: bool(t.hits) and t.now.hp >= t.state.max_hp,
    "foreseen": lambda t: "guessed" in t.now.facts,
    "focused": lambda t: (
        (was := _last_attack(t)) is not None and worked(was) and any(m.target == was.target for m in t.hits)
    ),
    "varied": _varied,
    "loud": lambda t: "dared" in t.now.facts,
    "promised": _promised,
    "firm": lambda t: "marked" in t.now.facts,
    "distant": lambda t: not t.now.came,
    "measured": lambda t: not t.before and not t.attacks,
    "daring": lambda t: bool(t.hits) and t.now.hp * 2 < t.state.max_hp,
    "vengeful": lambda t: (
        t.last is not None and t.last.lost > 0 and any(m.target in t.last.came for m in t.hits)
    ),
    "fading": lambda t: "mark_ended" in t.now.facts,
    "called": lambda t: (
        t.kept.words.get("named", "-") in t.skills(well=True) and not t.kept.nums.get("called")
    ),
    "headlong": lambda t: any(t.now.shown.get(m.target or "") == HEAVY for m in t.hits),
    "rebounding": lambda t: any(m.move == "guard" and not worked(m) for m in t.moves),
    "costly": lambda t: not dearest(t.state, t.data).isdisjoint(t.skills(well=True)),
    "flowing": lambda t: (row := _row(t)) > 0 and row % 3 == 0,
    "festering": lambda t: any(t.now.marks.get(m.target or "") for m in t.hits),
    "bitter": lambda t: any(m.outcome == Outcome.SUCCESS_AT_COST.value for m in t.moves),
    "sinking": lambda t: any(_came_times(t, foe) == 3 for foe in t.now.came),
    "wearing": lambda t: "worn" in t.now.facts,
    "feigned": lambda t: "feigned" in t.now.facts,
    "surprising": lambda t: any(
        not any(
            m.target == hit.target and m.move == "attack" and worked(m)
            for turn in t.before
            for m in turn.moves
        )
        for hit in t.hits
    ),
    "inventive": lambda t: any(_uses(t, s) == 1 for s in t.skills(well=True)),
    "prepared": lambda t: t.had("met"),
    "awaited": lambda t: (len(t.before) + 1) % 4 == 0,
    "outnumbered": lambda t: len(t.now.came) > 1,
    "renewed": lambda t: "rested" in t.now.facts,
    "late": lambda t: t.had("one_left"),
}


# The player's own words -------------------------------------------------------------------------------------


def words(state: GameState, data: GameData, moment: str) -> dict[str, str]:
    """What the player can say for a moment they call for themselves, each with what it does."""
    fight = state.fight
    if fight is None:
        return {}
    who = keeps.who(state)
    if moment == "foreseen":  # A foe on guard always makes a heavy attack next, so that is no guess.
        return {
            f"guess:{f.id}:{i.id}": f"{who[f.id]}: {i.label.partition(',')[0]} next turn"
            for f in fight.standing
            if not any(i.id == f.intent and i.then for i in data.combat.intents)
            for i in data.combat.intents
        }
    if moment == "promised" and not _plan_runs(state):
        return {f"plan:{a}:{b}": f"next turn {a}, the turn after {b}" for a in _PLANS for b in _PLANS}
    if moment == "loud":
        return {
            f"dare:{f.id}": f"dare {who[f.id]} to attack you next turn, for more damage"
            for f in fight.reachable
        }
    if moment == "feigned":
        found = {}
        for skill in state.usable_skills:
            row = skill_data(state, data, skill)
            if row is not None and row.pool is not None and (cost := skill_cost(state, data, row)):
                has = state.mana if row.pool == "mana" else state.stamina
                if has >= cost:
                    found[f"feign:{skill}"] = f"pretend to use {row.name}, and pay its price for nothing"
        return found
    return {}


def _plan_runs(state: GameState) -> bool:
    """Whether a promise is still being kept: it was made one turn ago."""
    fight = state.fight
    assert fight is not None
    made = keeps.num(state, "plan_made")
    return bool(made) and made >= fight.exchange - 1
