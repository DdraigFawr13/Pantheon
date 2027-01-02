"""Checks (ENG-04, ENG-05). Rules: `world/power_tiers.md` Checks; assumptions: D-028.

The dice are a d100, and the player reads the same roll as a d20 plus their modifier against a number needed
(D-259). Everything but the die counts in steps of 5, so the two always agree.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pantheon.engine.rng import RngStreams

MIN_TIER, MAX_TIER = 0, 8
MIN_SKILL_RANK, MAX_SKILL_RANK = 0, 5
AUTO_SUCCESS_GAP = 3
AUTO_FAIL_GAP = -3
OVERCOME_GAP = -2
DIVINE_FAVOR_STANDING = 60
ALWAYS_SUCCEEDS = 5
OUTSIDE_MOST = 30  # The most a high stat adds outside a fight (D-239).
PLAN_ADDS = 10  # What a clever plan adds to a Routine check it did not already make easier (D-242).
PLAN_MOST = 85  # The most it can lift a chance to, so that an ordinary task can still fail.
STEP = 5  # One point on the d20, in hundredths (D-259).
TIER_STEPS = 4  # What each Tier adds: the character's to the modifier, the thing's to what is needed.


class Difficulty(StrEnum):
    ROUTINE = "routine"
    HARD = "hard"
    SEVERE = "severe"
    HEROIC = "heroic"


DIFFICULTY_VALUES = {
    Difficulty.ROUTINE: 60,
    Difficulty.HARD: 40,
    Difficulty.SEVERE: 20,
    Difficulty.HEROIC: 0,
}


class Approach(StrEnum):
    FORCE = "force"
    OTHER = "other"


class Outcome(StrEnum):
    FAILURE = "failure"
    SUCCESS_AT_COST = "success_at_cost"
    SUCCESS = "success"
    TRIUMPH = "triumph"


class OvercomeKind(StrEnum):
    OATH = "oath"
    ARTIFACT = "artifact"
    TERRAIN = "terrain"
    ALLY = "ally"
    DIVINE_FAVOR = "divine_favor"


@dataclass(frozen=True, slots=True)
class OvercomeClaim:
    """`tier` and `standing` come from engine state, never from the narrator."""

    kind: OvercomeKind
    tier: int | None = None
    standing: int | None = None

    def satisfied(self, challenge_tier: int) -> bool:
        match self.kind:
            case OvercomeKind.ARTIFACT | OvercomeKind.ALLY:
                return self.tier is not None and self.tier >= challenge_tier
            case OvercomeKind.DIVINE_FAVOR:
                return self.standing is not None and self.standing >= DIVINE_FAVOR_STANDING
            case OvercomeKind.OATH | OvercomeKind.TERRAIN:
                return True  # Whether these apply is the narrator's judgement (architecture section 6).


@dataclass(frozen=True, slots=True)
class CheckRequest:
    difficulty: Difficulty
    stat: int
    skill_rank: int
    actor_tier: int
    challenge_tier: int
    approach: Approach
    overcome: OvercomeClaim | None = None
    bonus: int = 0  # Class traits and the like, added after the formula (D-045).
    outside: bool = False  # Outside fights and Trials a high stat counts for more (D-239).
    sure: bool = False  # A basic task for someone good at it: it succeeds with no roll (D-239).
    no_failure: bool = False  # A basic task for anyone else: something it costs, at worst (D-239).
    planned: bool = False  # The player's plan helps with something already Routine (D-242).
    without: Difficulty | None = None  # How hard it was before the player's plan made it easier (D-224).

    @property
    def edge(self) -> int:
        """What the stat adds to the chance."""
        return (outside_edge if self.outside else stat_edge)(self.stat, self.actor_tier)


@dataclass(frozen=True, slots=True)
class CheckResult:
    """`chance` and `roll` are None when the tier gap settled the check without a roll."""

    outcome: Outcome
    automatic: bool
    tier_gap: int
    overcome_applied: bool
    chance: int | None
    roll: int | None
    complication: bool
    modifier: int | None = None  # As the player reads it, with `needed` (D-259).
    needed: int | None = None


def par(tier: int) -> int:
    return 20 + 15 * tier


def stat_edge(stat: int, actor_tier: int) -> int:
    return (stat - par(actor_tier)) // 5


def outside_edge(stat: int, actor_tier: int) -> int:
    """The edge outside fights and Trials (D-239): above par every 2 points count, up to a most; below it, as
    in a fight."""
    above = stat - par(actor_tier)
    return max(stat_edge(stat, actor_tier), min(OUTSIDE_MOST, above // 2)) if above > 0 else above // 5


def base_chance(
    difficulty: Difficulty, stat: int, skill_rank: int, actor_tier: int, tier_gap: int, outside: bool = False
) -> int:
    edge = (outside_edge if outside else stat_edge)(stat, actor_tier)
    return DIFFICULTY_VALUES[difficulty] + edge + 5 * skill_rank + 20 * tier_gap


def plan_adds(chance: int) -> int:
    """What a plan adds to a chance: less close to the most, and nothing at it or above (D-242)."""
    return max(0, min(PLAN_ADDS, PLAN_MOST - chance))


def outcome_for(chance: int, roll: int) -> Outcome:
    if roll <= ALWAYS_SUCCEEDS:
        return Outcome.TRIUMPH  # Always succeeds, then upgrades one step (D-028).
    if chance - roll >= 30:
        return Outcome.TRIUMPH
    if roll <= chance:
        return Outcome.SUCCESS
    if roll - chance <= 10:
        return Outcome.SUCCESS_AT_COST
    return Outcome.FAILURE


def _validate(request: CheckRequest) -> None:
    for name, tier in (("actor_tier", request.actor_tier), ("challenge_tier", request.challenge_tier)):
        if not MIN_TIER <= tier <= MAX_TIER:
            raise ValueError(f"{name} must be {MIN_TIER} to {MAX_TIER}, got {tier}")
    if not MIN_SKILL_RANK <= request.skill_rank <= MAX_SKILL_RANK:
        raise ValueError(f"skill_rank must be {MIN_SKILL_RANK} to {MAX_SKILL_RANK}, got {request.skill_rank}")
    if request.stat < 0:
        raise ValueError(f"stat must not be negative, got {request.stat}")


def whole(amount: int) -> int:
    """An amount in hundredths as the nearest whole steps on the d20 (D-259)."""
    return (amount + STEP // 2) // STEP


def face(roll: int) -> int:
    """A d100 roll as the d20 the player reads: 1 to 5 is a 20, 96 to 100 a 1 (D-259)."""
    return 21 - (roll + STEP - 1) // STEP


MINUS = "\u2212"


def signed(n: int) -> str:
    """A modifier or a part of one, as the player reads it: "+3", or with a true minus sign."""
    return f"{MINUS}{-n}" if n < 0 else f"+{n}"


def adds(amount: int) -> str:
    """What a bonus or a penalty in hundredths adds to a roll, as the player reads it: "+2" (D-259). One that
    is no whole number of steps shows the nearest."""
    return signed(whole(amount))


def sum_words(roll: int, modifier: int, needed: int) -> str:
    """A roll once it has been made: "14 + 3 = 17, needed 13" (D-259)."""
    die = face(roll)
    return f"{die} {MINUS if modifier < 0 else '+'} {abs(modifier)} = {die + modifier}, needed {needed}"


def in_steps(found: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """The parts in whole steps that add up to their rounded sum: the largest remainders are rounded up, and
    a part that comes to nothing is left out."""
    steps = [n // STEP for _, n in found]
    short = whole(sum(n for _, n in found)) - sum(steps)
    for i in sorted(range(len(found)), key=lambda i: -(found[i][1] % STEP))[:short]:
        steps[i] += 1
    return [(label, n) for (label, _), n in zip(found, steps, strict=True) if n]


def shown_chance(chance: int) -> int:
    """A raw chance as it plays: low rolls always succeed, and the d100 stops at 100. Never shown (D-259)."""
    return min(100, max(ALWAYS_SUCCEEDS, chance))


NO_ROLL, FAR_BEYOND = "no roll", "far beyond you"
STARTS_FIGHT = "starts a fight"  # The mark of an approach that goes straight at a foe (D-312).
# The words odds had before D-259. Old scenes hold them, and a risk of something bad still has one.
ODDS_BANDS = ((95, "certain"), (65, "likely"), (50, "fair"), (35, "possible"), (0, "unlikely"))
_RISK_BANDS = tuple(band for band in ODDS_BANDS if band[1] != "fair")  # "Fair" would read as good news.


def risk_band(percent: int) -> str:
    """The chance of something bad, as a word: a backlash or an Injury."""
    return next(word for floor, word in _RISK_BANDS if percent >= floor)


@dataclass(frozen=True, slots=True)
class CheckOdds:
    """What a check will do before it rolls. `outcome` is set when the tier gap settles it (D-036)."""

    outcome: Outcome | None
    tier_gap: int
    overcome_applied: bool
    chance: int | None
    plan: int = 0  # What the player's plan added to `chance` (D-242).
    modifier: int | None = None  # What the player adds to a d20, and what the total must reach (D-259).
    needed: int | None = None

    @property
    def percent(self) -> int:
        """The chance as one number to compare, also where the tier gap settles it: 0 or 100 there. For the
        engine and its tests: no player reads it (D-259)."""
        if self.chance is not None:
            return shown_chance(self.chance)
        return 0 if self.outcome is Outcome.FAILURE else 100

    @property
    def words(self) -> str:
        """What the player reads beside a choice, after its stat: their modifier (D-259)."""
        if self.modifier is not None:
            return signed(self.modifier)
        return FAR_BEYOND if self.outcome is Outcome.FAILURE else NO_ROLL


def plan_steps(request: CheckRequest, odds: CheckOdds) -> int:
    """What the player's plan adds to the modifier: the steps of difficulty it saved, or its bonus (D-259)."""
    saved = DIFFICULTY_VALUES[request.difficulty] - DIFFICULTY_VALUES[request.without or request.difficulty]
    return (odds.plan + saved) // STEP


def check_odds(request: CheckRequest) -> CheckOdds:
    """The one calculation behind both the modifier on screen and the roll (GAME-02): `chance` is always what
    d20 + `modifier` against `needed` gives."""
    _validate(request)
    tier_gap = request.actor_tier - request.challenge_tier
    overcome_applied = False

    if tier_gap >= AUTO_SUCCESS_GAP or request.sure:
        return CheckOdds(Outcome.SUCCESS, tier_gap, False, None)
    if tier_gap <= AUTO_FAIL_GAP:
        met = request.overcome is not None and request.overcome.satisfied(request.challenge_tier)
        if met:  # Any approach, not only force (G-24, D-063).
            tier_gap = OVERCOME_GAP
            overcome_applied = True
        elif request.approach is Approach.FORCE:
            return CheckOdds(Outcome.FAILURE, tier_gap, False, None)

    base = DIFFICULTY_VALUES[request.difficulty]
    steps = whole(request.edge + 5 * request.skill_rank + request.bonus)  # Rounded once, on the total.
    chance = base + STEP * steps + 20 * tier_gap
    plan = plan_adds(chance) if request.planned else 0  # Last, since its most is for the whole chance.
    # A plan never changes what is needed: what it saved is a part of the modifier, so it counts once.
    bare = DIFFICULTY_VALUES[request.without or request.difficulty]
    return CheckOdds(
        None,
        tier_gap,
        overcome_applied,
        chance + plan,
        plan=plan,
        modifier=steps + (plan + base - bare) // STEP + TIER_STEPS * request.actor_tier,
        needed=21 - bare // STEP + TIER_STEPS * (request.actor_tier - tier_gap),
    )


def resolve_check(rng: RngStreams, request: CheckRequest, kept: int | None = None) -> CheckResult:
    """Validate, then roll on the `checks` stream. A rejected request consumes no randomness (D-022), nor does
    one a `kept` roll decides (Saved Luck, D-207)."""
    odds = check_odds(request)
    if odds.outcome is not None or odds.chance is None:
        assert odds.outcome is not None
        return CheckResult(odds.outcome, True, odds.tier_gap, False, None, None, False)
    roll = rng.roll("checks", 100) if kept is None else kept
    outcome = outcome_for(odds.chance, roll)
    if request.no_failure and outcome is Outcome.FAILURE:
        outcome = Outcome.SUCCESS_AT_COST
    return CheckResult(
        outcome,
        False,
        odds.tier_gap,
        odds.overcome_applied,
        odds.chance,
        roll,
        roll >= 96,
        odds.modifier,
        odds.needed,
    )


def final_outcome(events: Iterable[tuple[str, dict[str, Any]]], check_id: str) -> str | None:
    """A check's outcome as it stands: a Fair Wager reroll's when there is one (D-059), else the roll's."""
    found = None
    for type_, payload in events:
        if type_ in ("check_resolved", "check_rerolled") and payload.get("check_id") == check_id:
            found = str(payload["outcome"])
    return found
