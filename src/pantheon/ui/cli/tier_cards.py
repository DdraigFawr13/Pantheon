"""The road to the next Tier, for the player: where it starts, what is left, and what it changes (D-223).

Every number is the engine's own, read for this character as they are and as they would be one Tier on, so a
line can't drift from the rule it tells of.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import affinity, preview, progression, rare, talents
from pantheon.engine.branches import BRANCH_LEVEL
from pantheon.engine.checks import Difficulty, base_chance, par
from pantheon.engine.combat import INJURY_AMOUNT
from pantheon.engine.state import GameState, renown_cost, xp_to_next
from pantheon.ui.cli.cards import Card, card, chances
from pantheon.world.schemas import GameData

LEVELS_A_TIER = 10
TOP = 7  # The highest Tier a person reaches; Tier 8 is the gods' (`world/power_tiers.md`).


def _trial(state: GameState) -> str:
    return "Crossing" if state.unwritten else "Ascension Trial"


def _gate(state: GameState) -> int:
    """The Level, or for the Unwritten the Renown, at which the Trial to the next Tier waits."""
    if state.unwritten:
        return state.renown_cap if state.tier else 1
    return state.tier * LEVELS_A_TIER


def starts(state: GameState) -> str:
    """Where the next Tier starts, in a few words; empty at the top."""
    if state.tier >= TOP:
        return ""
    to = f"Tier {state.tier + 1} starts"
    if state.unwritten:
        return f"{to} after a Crossing at Renown {_gate(state)}"
    return f"{to} at Level {_gate(state) + 1}"


def row(state: GameState) -> str:
    """The Tier row of the Character tab: one button that opens the whole road."""
    said = f"{state.tier} · {where}" if (where := starts(state)) else str(state.tier)
    return f"[[tier|{said}]]"


def xp_left(state: GameState) -> int:
    """XP still to earn before the Trial to the next Tier can be faced."""
    if state.unwritten:
        if not state.tier:
            return sum(renown_cost(r) for r in range(state.renown, _gate(state))) - state.xp
        return max(0, sum(renown_cost(r) for r in range(state.renown, _gate(state) + 1)) - state.xp)
    return max(0, sum(xp_to_next(n) for n in range(state.level, _gate(state) + 1)) - state.xp)


def road(state: GameState) -> list[str]:
    """The lines behind the word Tier."""
    lines = [f"Your character's rank. You are Tier {state.tier}."]
    if not state.level and not state.unwritten:
        return [*lines, f"{starts(state)}."]
    if not (where := starts(state)):
        return [*lines, "No person can rise higher."]
    name = _trial(state)
    if state.unwritten:
        lines.append(f"{where}. A [[trial|Crossing]] is a test that you must pass.")
    else:
        lines.append(f"{where}. First you must pass an [[trial|{name}]] at Level {_gate(state)}.")
    if state.trial_ready:
        lines.append(
            f"You can try the {name} again after a full rest."
            if state.trial_recovery
            else f"Your {name} is ready. You choose when to face it, on the Story tab."
        )
    else:
        lines.append(f"You need {xp_left(state):,} more XP before you can face it.")
    return [*lines, f"[[next_tier|What Tier {state.tier + 1} changes]]"]


def last_bar(state: GameState) -> str:
    """What the Level 10 card adds: one bar is left, and then the Trial (Level 20 and so on alike)."""
    if not state.level or state.level % LEVELS_A_TIER or not starts(state):
        return ""
    then = "It is full already: your" if state.trial_ready else "Fill it, and your"
    return f"This is your last bar at Tier {state.tier}. {then} Ascension Trial is ready. {starts(state)}."


def past_full(state: GameState) -> str:
    """What the page says under a full XP bar: the XP past it is not lost (D-232). A Level-up takes only its
    own XP (`level_up`), so the rest waits for the Level after the Trial."""
    if not state.level or not state.trial_ready or not starts(state):
        return ""
    over, up = state.xp - xp_to_next(state.level), state.level + 1
    more = f"The {over:,} XP past it is kept" if over else "Any XP you earn now is kept"
    return f"Your XP bar is full. {more}, and counts once you pass your {_trial(state)} and reach Level {up}."


def trial(state: GameState, data: GameData) -> list[str]:
    """The lines behind the words Ascension Trial or Crossing, as `tools.attempt_trial` runs it."""
    return [
        "The test between two Tiers. You face it when the bar of Level 10, 20 and so on is full. Someone "
        "with no Level faces a Crossing instead.",
        "You choose when to face it, but not during a fight.",
        "If you pass, you rise to the next Tier. If you fail, you lose the XP in your bar or get an "
        "[[injury|Injury]], and you need a full rest before you try again.",
        *_odds_now(state, data),
    ]


def _odds_now(state: GameState, data: GameData) -> list[str]:
    seen = preview.trial(state, data) if state.tier < TOP and (state.level or state.unwritten) else None
    if seen is None:
        return []
    stat, odds, _ = seen
    return [f"It is one [[roll|roll]] with {stat}. Your odds today: {odds}."]


def before_trial(state: GameState, data: GameData) -> dict[str, Any]:
    """The card before a Trial: its odds, why, and what each result does (D-223)."""
    seen = preview.trial(state, data)
    assert seen is not None  # `check_trial` has refused anyone with no stat to roll.
    stat, odds, why = seen
    to = f"Tier {state.tier + 1}" if state.unwritten else f"Level {state.level + 1} and Tier {state.tier + 1}"
    return {
        "text": f"{_trial(state)}. One {stat} roll against Tier {state.tier + 1}: {odds}.",
        "for": why.for_you,
        "against": why.against,
        "why": why.lines(),
        "stakes": "the XP in your bar, or an Injury",
        "about": card(
            "What can happen.",
            [
                f"If you pass, you rise to {to}.",
                f"If you only just miss, you lose the {state.xp:,} XP in your bar.",
                f"If you fail, you get an [[injury|Injury]]: you lose up to {INJURY_AMOUNT} from one of your "
                "stats, and the dice pick which.",
                "After a miss or a failure you need a [[full_rest|full rest]] before you try again.",
                "Once you go, the result stands. You can also wait and come back stronger.",
            ],
        ),
    }


def after_trial(
    state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]
) -> dict[str, Any] | None:
    """The card below a Trial's scene: how it ended (D-223). None when these events hold no Trial."""
    ended = next((p for t, p in events if t == "trial_resolved"), None)
    if ended is None:
        return None
    label = f"{_trial(state)}: {str(ended['result']).capitalize()}"
    if ended["result"] == "ascend":
        level = "" if ended.get("crossing") else f" You are Level {state.level}."
        return {"label": label, "say": f"You passed.{level}", **moment(state, data, events)}
    lost = next((p["amount"] for t, p in events if t == "xp_lost"), None)
    hurt = next((p for t, p in events if t == "injury_gained"), None)
    cost = f"You lost {lost:,} XP." if lost is not None else ""
    if hurt is not None:
        cost = f"You have an Injury: -{hurt['amount']} {str(hurt['stat']).capitalize()}."
    return {
        "label": label,
        "title": f"You are still Tier {state.tier}",
        "say": f"{'You only just missed.' if lost is not None else 'You failed.'} {cost} "
        "You can try again after a full rest.",
    }


def _at(state: GameState, tier: int) -> GameState:
    """The character as they are, on the first step of a Tier: only for reading what the rules allow there."""
    if state.unwritten:
        return state.model_copy(update={"renown_tier": tier})
    return state.model_copy(update={"level": (tier - 1) * LEVELS_A_TIER + 1})


def changes(state: GameState, data: GameData, tier: int) -> list[str]:
    """What rising to this Tier changes for this character, a line each. Only what the engine does."""
    was, now = _at(state, tier - 1), _at(state, tier)
    stat, easy = par(tier), Difficulty.ROUTINE
    more = base_chance(easy, stat, 0, tier, 0) - base_chance(easy, stat, 0, tier - 1, -1)
    lines = [f"Your rolls against the same people and dangers get {chances(more)}."]
    if tier > 1:
        lines.append("Foes of a lower Tier than yours pay less XP.")
    rank_was, rank_now = (progression.skill_rank_cap(s, None) for s in (was, now))
    if rank_now > rank_was:
        lines.append(f"Your skills can reach rank {rank_now}, not {rank_was}.")
    if affinity.on(state):
        rules = data.affinity_rules
        cap_was, cap_now = (affinity.value_cap(s, rules) for s in (was, now))
        if cap_now > cap_was:
            lines.append(f"Your affinities can grow to {cap_now}, not {cap_was}.")
        awake_was, awake_now = (affinity.awake_cap(s, rules) for s in (was, now))
        if awake_now > awake_was:
            lines.append(f"You can have {awake_now} affinities awake, not {awake_was}.")
        epic_was, epic_now = (rare.slots(s, data, "epic") for s in (was, now))
        if epic_now > epic_was:
            lines.append(f"You can have {epic_now} Epic skills ready, not {epic_was}.")
    else:
        rank_was, rank_now = (progression.affinity_cap(s) for s in (was, now))
        if rank_now > rank_was:
            lines.append(f"Your affinities can reach rank {rank_now}, not {rank_was}.")
    if now.level == BRANCH_LEVEL:
        lines.append("You choose a branch of your main affinity. It makes one kind of its skills stronger.")
    if tier in state.talent_facets or (talents.next_facet(state, data) or "").startswith(f"At Tier {tier}:"):
        lines.append("Your Talent gets stronger.")
    return lines


def next_tier(state: GameState, data: GameData) -> list[str]:
    """The lines behind "What Tier 2 changes"."""
    if state.tier >= TOP:
        return ["No person can rise higher."]
    return [f"When you reach Tier {state.tier + 1}:", *changes(state, data, state.tier + 1)]


def risen(events: list[tuple[str, dict[str, Any]]]) -> bool:
    """Whether these events took the character into a new Tier."""
    return any(
        t == "crossed" or (t == "level_up" and p["level"] > 1 and p["level"] % LEVELS_A_TIER == 1)
        for t, p in events
    )


def moment(state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """What the page's big card adds to a level-up: the skill to pick, the last bar, or on a new Tier what
    it changed."""
    if risen(events):
        about: Card = card("Here is what is different now.", changes(state, data, state.tier))
        return {"title": f"You are Tier {state.tier}", "about": about}
    if not any(t == "level_up" for t, _ in events):
        return {}
    said = " ".join(filter(None, (_new_skill(state, events), last_bar(state))))
    return {"say": said} if said else {}


def _new_skill(state: GameState, events: list[tuple[str, dict[str, Any]]]) -> str:
    """What the card says while a skill that came with a level is still to pick (D-223)."""
    came = sum(1 for t, p in events if t == "skill_offered" and p["level"] and not p.get("taught"))
    if not came or not state.skill_offers:
        return ""
    return "This level brings a new skill for you to pick." if came == 1 else "You have new skills to pick."


def _new_skills(state: GameState, data: GameData) -> str:
    """Where new skills come from on the affinity rules, for the Skills help."""
    if not state.level or not (levels := [str(n) for n in progression.skill_levels(state, data)]):
        return ""
    return (
        f" You pick a new Common skill at Levels {', '.join(levels[:-1])} and {levels[-1]}. Others come from "
        "lessons in towns, full rests and skill shards."
    )


def skills_help(state: GameState, data: GameData) -> str:
    """The Skills help: what a rank gives and how a skill gains one."""
    easy = Difficulty.ROUTINE
    more = base_chance(easy, 0, 1, 1, 0) - base_chance(easy, 0, 0, 1, 0)
    days, cap = data.rewards.training.points_per_rank * 2, progression.skill_rank_cap(state, None)
    top = f" At [[tier|Tier]] {state.tier}, the highest is rank {cap}." if state.level else ""
    return (
        "What you have learned to do. A spell is a skill that belongs to an affinity, such as Water. "
        f"Each rank gives {chances(more)}. To raise a rank, train the skill when you spend a week (rank 2 "
        f"takes {days} days), or use a skill shard of the same skill and rarity.{top} "
        f"A spell's rank can't be higher than its affinity's.{_new_skills(state, data)}"
    )
