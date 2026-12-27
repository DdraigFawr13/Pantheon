"""Odds without an option menu (D-050, D-051): one home for both play paths (GAME-02).

Which checks wait for the player, how a stat's first preview fixes its terms for the turn, the reasons
beside the odds (D-188), and how the closing thought's `<<ODDS n>>` markers become the engine's odds.
Session play and `pantheon play` both call these, so the rule cannot drift between them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any

from pantheon.engine import affinity, fight_tricks, jobs, offers, trust
from pantheon.engine.checks import ODDS_BANDS, reason_words
from pantheon.engine.magic import CLEAN
from pantheon.engine.state import STATS, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import (
    CheckTerms,
    apply_tool,
    check_preview,
    check_terms,
    outside_price,
    own_stat,
    weave_text,
)
from pantheon.engine.traits import skill_data
from pantheon.engine.wasted import WARNS
from pantheon.world.schemas import GameData

ODDS_MARKER = re.compile(r"<<ODDS (\d+)>>")  # Where the engine prints an approach's odds (D-050).
_MARKER_AND_SPACE = re.compile(r"(\s*)<<ODDS (\d+)>>")
_LOCKED = ("difficulty", "challenge_tier")
LOW_ODDS = 50  # Below this many in 100 a roll outside a fight always asks first (D-242).
# Odds are the engine's to print, so what a narrator writes of its own goes: "(no roll)", "(Agility 59%)" and
# the brackets round a marker, which would print twice (D-242).
_STAT = "(?:" + "|".join(STATS) + ")"
_BAND = "(?:" + "|".join(word for _, word in ODDS_BANDS) + ")"
_ODDS = rf"(?:no roll|{_STAT}(?: check)?,?:? (?:{_BAND}(?: \d+ ?%)?|no chance|\d+ ?%))"
_OWN_ODDS = re.compile(rf"\s*(?:\({_ODDS}\)|\[{_ODDS}\])", re.IGNORECASE)
_BRACKETED = re.compile(rf"[(\[]\s*(?:(?:{_ODDS}|{_STAT}),?:?\s*)?(<<ODDS \d+>>)\s*[)\]]", re.IGNORECASE)


def needs_preview(check: dict[str, Any], state: GameState | None = None) -> bool:
    """Only Hard checks or harder wait for the player to go ahead; Routine ones roll at once (D-051).
    A weave the character in `state` has not cast before waits too: its price is shown first (MA.S4, D-232).
    So does a check with something grave at stake, and one on top of a move offered with no roll (MF8.S4), and
    a step of a Trial, however easy (MF8.S10): an approach picked at the odds beside it skips this."""
    asked = offers.asks_first(check) or bool(check.get("trial"))
    return new_weave(check, state) or asked or check.get("difficulty") != "routine"


def ask_first(state: GameState, data: GameData, check: dict[str, Any], said: str) -> dict[str, Any] | None:
    """The check as its card shows it when it waits for the player's go, or None when it rolls at once: what
    `needs_preview` names, one that could lose a job, one at worse odds than the last scene showed for it
    (D-240), and one below `LOW_ODDS` (D-242). `said` is the player's move."""
    if (seen := worse_than(state, data, check, said)) is not None:
        return {**check, offers.SEEN: seen}
    waits = needs_preview(check, state) or jobs.last_chance(state, data, check) or low(state, data, check)
    return check if waits else None


def low(state: GameState, data: GameData, check: dict[str, Any]) -> bool:
    """Whether a check outside a fight is more likely to fail than not, so that the player is asked even at
    the odds they picked it at (D-242). A step of a Trial has its own rule."""
    if state.fight is not None or check.get("trial"):
        return False
    return check_preview(state, data, check).percent < LOW_ODDS


def worse_than(state: GameState, data: GameData, check: dict[str, Any], said: str) -> int | None:
    """The chance the player last read for this move, when it now rolls at a lower one (D-240). Only the
    approach the move is counts (`offers.idea_of`): any other one says nothing about it (D-242)."""
    idea = offers.idea_of(state, check, said)
    if idea is None or check_preview(state, data, check).percent >= idea.percent:
        return None
    return idea.percent


def shown_event(state: GameState, data: GameData, shown: list[int]) -> dict[str, Any]:
    """What `odds_shown` records: the approaches a scene printed odds for, in the order they stand, and the
    chance beside each that rolls."""
    rolls = {n: check for n in shown if (check := state.suggested[n - 1].check) is not None}
    return {
        "actions": shown,
        "seen": [[n, check_preview(state, data, check).percent] for n, check in rolls.items()],
    }


def new_weave(check: dict[str, Any], state: GameState | None) -> bool:
    """Whether a check has a weave the character has not cast before, so its price is asked for (D-232)."""
    ids = check.get("weave") or []
    return bool(ids) and (state is None or not affinity.knows_weave(state, check.get("skill"), ids))


def never_rolls(data: GameData, check: Any) -> bool:
    """A cast for what is no check at all, `use` or `hold`: it has no difficulty and no odds, so nothing waits
    for the player and it runs as an ordinary call (MF7, D-227)."""
    return (
        isinstance(check, dict)
        and "purpose" in check
        and data.purpose_of(str(check["purpose"]).lower()) is None
    )


def settle(data: GameData, check: dict[str, Any]) -> dict[str, Any]:
    """A cast's difficulty is its purpose's, whatever the call said (magic S5), so the preview shows it."""
    purpose = data.purpose_of(str(check.get("purpose", "")).lower()) if "purpose" in check else None
    return offers.by_purpose(check, purpose.difficulty) if purpose is not None else check


def fix_terms(
    state: GameState, data: GameData, seen: dict[str, dict[str, Any]], check: dict[str, Any], said: str
) -> dict[str, Any]:
    """The check on the terms it will roll at: a cast's from its purpose, any other's from `lock`, and a plan
    named only if it helped. `said` is the player's move. Validate the check first, as for `lock`."""
    check, idea = own_stat(state, data, check), offers.idea_of(state, check, said)
    if idea is not None:
        idea = replace(idea, check=own_stat(state, data, idea.check))
    # An idea done on another stat is done another way, so its terms say nothing here.
    own = idea if idea is not None and idea.check["stat"] == check.get("stat") else None
    check = _first_plan(seen, settle(data, check), own)
    return _true_plan(state, data, settle(data, lock(seen, check, idea)), idea, own)


def _first_plan(
    seen: dict[str, dict[str, Any]], check: dict[str, Any], idea: offers.Idea | None
) -> dict[str, Any]:
    """The check with the plan it had when its terms were fixed this turn: a new one comes too late (D-050,
    D-242), and an idea that was offered with a plan keeps it, also when the narrator leaves it out."""
    stat = str(check.get("stat", ""))
    first = seen.get(stat) if idea is None else seen.get(_own(idea), idea.check if stat in seen else None)
    if check.get("plan"):
        if first is None or first.get("plan"):
            return check
        return offers.too_late(check, shown=idea is not None and first is idea.check)
    if idea is not None and offers.adds(idea.check) and _same_terms(check, idea.check):
        return {**check, **offers.credit(idea.check)}
    return check


def _true_plan(
    state: GameState,
    data: GameData,
    check: dict[str, Any],
    idea: offers.Idea | None,
    own: offers.Idea | None,
) -> dict[str, Any]:
    """The check with a plan that did something, or with none. One said to have made it Routine, when the
    scene had shown it as Routine already, adds to the chance instead (D-242)."""
    if not check.get("plan"):
        return check
    if not offers.adds(check):
        added = own is not None and offers.adds(own.check)  # Offered with the bonus, so it keeps that.
        if not added and _plan_helped(state, data, check, idea):
            return check
        if check.get("difficulty") != "routine":
            return offers.without_credit(check)
        check = offers.as_added(check)
    return check if check_preview(state, data, check).plan else offers.without_credit(check)


def _own(idea: offers.Idea) -> str:
    """Where a turn's record keeps the first preview of one idea."""
    return f"idea {idea.n}"


def _same_terms(check: dict[str, Any], other: dict[str, Any]) -> bool:
    return all(check.get(k) == other.get(k) for k in _LOCKED)


def _plan_helped(state: GameState, data: GameData, check: dict[str, Any], idea: offers.Idea | None) -> bool:
    """Whether the player's plan moved the odds: past what they would be without it, and past what the scene
    had already offered them for this approach, or for any on this stat when the move names none (D-242)."""
    now = check_preview(state, data, check).percent
    bare = {**offers.without_credit(check), "difficulty": check["without_plan"]}
    if check_preview(state, data, bare).percent >= now:
        return False
    if idea is not None:  # An approach offered with this credit keeps it.
        return now > idea.percent or bool(idea.check.get("plan"))
    return all(i.percent != now for i in offers.weighed(state) if i.check["stat"] == check["stat"])


def lock(
    seen: dict[str, dict[str, Any]], check: dict[str, Any], idea: offers.Idea | None = None
) -> dict[str, Any]:
    """A stat's first preview this turn fixes its difficulty and tier, so rewording cannot reshop them.

    An `idea`, an approach whose odds the scene showed, is judged by itself: its own first preview fixes it,
    and once another move was tried on its stat it keeps the terms the scene showed (D-242).

    `seen` is the turn's record and gains the stat when it is new. Validate the check first: a refused
    check must not fix anything.
    """
    stat = str(check.get("stat", ""))
    if idea is not None and idea.check["stat"] == stat:
        own = _own(idea)
        if own not in seen and _same_terms(check, idea.check):
            seen[own] = check
            seen.setdefault(stat, check)
            return check
        if own not in seen and stat in seen:
            return offers.as_shown(check, idea, _LOCKED)
        first = seen.setdefault(own, check)
        seen.setdefault(stat, check)
        return offers.keep_terms(check, {k: first[k] for k in _LOCKED if k in first})
    if stat in seen:
        return offers.keep_terms(check, {k: seen[stat][k] for k in _LOCKED if k in seen[stat]})
    seen[stat] = check
    return check


def chance(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """The odds as the player sees them, a word and its number from the same calculation as the roll (D-036,
    D-237)."""
    return check_preview(state, data, check).words


def offer_trick(
    sim: Simulation, seen: dict[str, dict[str, Any]], args: dict[str, Any], *, first: bool
) -> dict[str, Any]:
    """The check of a trick that the player typed, as it waits for their go (D-254). Rejected when the call
    can't be, says that the player has confirmed it, or comes after the turn's `first` move. `seen` is the
    turn's record: one result on one target never gets a better fit than it had at first."""
    if args.get("confirmed"):
        raise Rejected("the player confirms a trick: send it without confirmed, and its odds are shown first")
    if not first:
        raise Rejected(
            "a trick waits for the player's go, so it must be the turn's first move: write the prose, and "
            "let it be the player's next move"
        )
    result = apply_tool(sim, "fight_move", args)  # Unconfirmed: checked and graded, nothing emitted.
    if not result.accepted:
        raise Rejected(result.reason)
    check = result.data["check"]
    trick = fight_tricks.FightTrick.model_validate(check["trick"])
    assert trick.graded is not None
    key = f"trick:{trick.result}:{check['target'] or ''}"
    before = fight_tricks.Graded.model_validate(seen.setdefault(key, trick.graded.model_dump()))
    graded = fight_tricks.no_better(trick.graded, before)
    fit = fight_tricks.rules(sim.rules.data).fits[graded.fit]
    kept = {**check["trick"], "graded": graded.model_dump()}
    return {**check, "trick": kept, "difficulty": fit.difficulty, "confirmed": True}


LAST_CHANCE = "If this fails, you lose this job."  # Said before the failed check that would (D-240).


def preview_text(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    check = own_stat(state, data, check)
    if check.get("trick"):  # Its fit and its price stand in its card's own lines (D-254).
        name, stat = _trick_name(state, data, check), str(check["stat"]).capitalize()
        return f"Trick: {name}. {stat}, {chance(state, data, check)}."
    if check.get("weave"):  # Price, odds and the backlash risk, as words (MA.S4).
        odds = weave_text(state, data, check)
    else:
        hard = f", {check['difficulty']}" if "difficulty" in check else ""
        odds = f"{str(check['stat']).capitalize()} check{hard}: {chance(state, data, check)}"
    if warns := check.get(WARNS):  # A typed spell at a blocking foe: its price is in the warning.
        return f"{warns} {odds}."
    if kept := offers.same_try(check):
        odds = f"{odds}. {kept}"
    if price := outside_price(state, data, check):  # A changed spell's text has its own.
        odds = f"{odds.rstrip('.')}. It costs {price}."
    warned = LAST_CHANCE if jobs.last_chance(state, data, check) else ""
    return " ".join(part for part in (offers.card_words(check), warned, odds) if part)


def _trick_name(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """What a trick is done with, as its card is headed: the thing, or the skill when that is all."""
    thing = fight_tricks.called(fight_tricks.FightTrick.model_validate(check["trick"]))
    skill = skill_data(state, data, check.get("skill"))
    return f"the {thing}" if thing else skill.name if skill is not None else str(check.get("skill"))


_TIER_WORDS = ("below your tier", "above your tier", "easier than it looks", "harder than it looks")
_OVERCOMES = {"oath": "your Oath", "terrain": "the ground", "divine_favor": "a god's favour"}


@dataclass(frozen=True, slots=True)
class Reasons:
    """What is for and against the character on a check, in words the player may read (D-188)."""

    for_you: str
    against: str

    def lines(self, *, bare: bool = True) -> list[str]:
        """The lines to show. `bare` keeps "nothing yet", which a list of fight moves leaves out."""
        shown = [f"For you: {self.for_you}"] if self.for_you and (bare or self.for_you != NOTHING_YET) else []
        return [*shown, *([f"Against you: {self.against}"] if self.against else [])]


NOTHING_YET = "nothing yet"


def parts(state: GameState, data: GameData, terms: CheckTerms) -> list[tuple[str, int]]:
    """Every part of a check's chance beyond its difficulty, by name. They sum to the chance (GAME-02)."""
    args, plan = terms.args, terms.odds.plan
    return [*_beside_plan(state, data, terms), *([(args.plan, plan)] if args is not None and plan else [])]


def _beside_plan(state: GameState, data: GameData, terms: CheckTerms) -> list[tuple[str, int]]:
    """The parts without what the player's plan adds, which has a credit of its own."""
    args, request = terms.args, terms.request
    if args is None or request is None:
        return []
    found = [*terms.found]
    if request.skill_rank:
        used = skill_data(state, data, args.skill)
        name = used.name if used else str(args.skill).replace("_", " ").capitalize()
        found.append((f"{name} rank {request.skill_rank}", 5 * request.skill_rank))
    found.append((f"{'high' if request.edge > 0 else 'low'} {args.stat.capitalize()}", request.edge))
    gap = request.actor_tier - request.challenge_tier
    below, above = _TIER_WORDS[:2] if tier_in_sight(state, terms) else _TIER_WORDS[2:]
    found.append((below if gap > 0 else above, 20 * gap))
    if terms.odds.overcome_applied:
        found.append((_OVERCOMES[str(args.overcome)], 20 * (terms.odds.tier_gap - gap)))
    return [(label, amount) for label, amount in found if amount]


def tier_in_sight(state: GameState, terms: CheckTerms) -> bool:
    """Whether the player can already see the tier a check is against: a foe's in a fight, a Trial's, or that
    of the person asked, as the People list shows it. Any other tier stays unexplained (D-188)."""
    if terms.args is None or terms.in_fight or terms.open_tier or terms.args.trial_hook is not None:
        return True
    return terms.person is not None and trust.known(state, terms.person).tier == terms.args.challenge_tier


def reasons(state: GameState, data: GameData, check: dict[str, Any]) -> Reasons:
    """The reasons beside a check's odds, from the sum it rolls with, never from the narrator (D-188)."""
    return _why(state, data, check_terms(state, data, check))


def _why(state: GameState, data: GameData, terms: CheckTerms) -> Reasons:
    if terms.sure:
        return Reasons(terms.sure, "")
    found = _beside_plan(state, data, terms)
    if terms.odds.outcome is not None:  # The tier gap settled it, so nothing else had a say.
        gap = [(label, amount) for label, amount in found if label in _TIER_WORDS]
        if terms.odds.outcome in CLEAN:
            return Reasons(reason_words(gap, helps=True), "")
        return Reasons("", f"{reason_words(gap, helps=False)}, too much to force")
    helps = [reason_words(found, helps=True)]
    args = terms.args
    # The plan's credit (MF8.S4), unless it had nothing left to add (D-242).
    if args is not None and args.without_plan is not None and args.credited(terms.odds):
        helps.insert(0, offers.plan_words(args.plan, args.difficulty.value, args.without_plan.value))
    return Reasons(", ".join(h for h in helps if h) or NOTHING_YET, reason_words(found, helps=False))


def reason_lines(state: GameState, data: GameData, check: dict[str, Any], *, bare: bool = True) -> list[str]:
    return reasons(state, data, check).lines(bare=bare)


def strip_markers(narration: str) -> str:
    """Remove every marker and the space before it, for a turn with no actions to give odds for."""
    return _MARKER_AND_SPACE.sub("", engine_odds_only(narration))


def engine_odds_only(narration: str) -> str:
    """The prose without odds or brackets of the narrator's own, so that each marker prints once (D-242)."""
    found = 1
    while found:  # One pair at a time, so that brackets of the story's own round it stay.
        narration, found = _BRACKETED.subn(r"\1", narration)
    return _OWN_ODDS.sub("", narration)


def stamp_odds(narration: str, state: GameState, data: GameData) -> tuple[str, list[int], list[int]]:
    """Print each marked approach's odds where the narrator put it.

    Returns the text, the action numbers shown in the order they stand, and the numbers with no such action,
    which are removed.
    """
    suggested = state.suggested
    shown: list[int] = []
    missing: list[int] = []

    def odds(match: re.Match[str]) -> str:
        lead, number = match.group(1), int(match.group(2))
        if not 1 <= number <= len(suggested):
            missing.append(number)
            return ""
        shown.append(number)
        check = suggested[number - 1].check
        if check is None:
            return f"{lead}(no roll)"
        check = own_stat(state, data, check)
        return f"{lead}({str(check['stat']).capitalize()} {chance(state, data, check)})"

    return _MARKER_AND_SPACE.sub(odds, engine_odds_only(narration)), shown, sorted(set(missing))
