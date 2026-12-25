"""Odds without an option menu (D-050, D-051): one home for both play paths (GAME-02).

Which checks wait for the player, how a stat's first preview fixes its terms for the turn, the reasons
beside the odds (D-188), and how the closing thought's `<<ODDS n>>` markers become the engine's odds.
Session play and `pantheon play` both call these, so the rule cannot drift between them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from pantheon.engine import affinity, jobs, offers, trust
from pantheon.engine.checks import reason_words
from pantheon.engine.magic import CLEAN
from pantheon.engine.state import GameState
from pantheon.engine.tools import CheckTerms, check_preview, check_terms, weave_text
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData

ODDS_MARKER = re.compile(r"<<ODDS (\d+)>>")  # Where the engine prints an approach's odds (D-050).
_MARKER_AND_SPACE = re.compile(r"(\s*)<<ODDS (\d+)>>")
_LOCKED = ("difficulty", "challenge_tier")


def needs_preview(check: dict[str, Any], state: GameState | None = None) -> bool:
    """Only Hard checks or harder wait for the player to go ahead; Routine ones roll at once (D-051).
    A weave the character in `state` has not cast before waits too: its price is shown first (MA.S4, D-232).
    So does a check with something grave at stake, and one on top of a move offered with no roll (MF8.S4), and
    a step of a Trial, however easy (MF8.S10): an approach picked at the odds beside it skips this."""
    asked = offers.asks_first(check) or bool(check.get("trial"))
    return new_weave(check, state) or asked or check.get("difficulty") != "routine"


def ask_first(state: GameState, data: GameData, check: dict[str, Any], said: str) -> dict[str, Any] | None:
    """The check as its card shows it when it waits for the player's go, or None when it rolls at once: what
    `needs_preview` names, one that could lose a job, and one at worse odds than the last scene showed
    (D-240). `said` is the player's move."""
    if (seen := worse_than(state, data, check, said)) is not None:
        return {**check, offers.SEEN: seen}
    waits = needs_preview(check, state) or jobs.last_chance(state, data, check)
    return check if waits else None


def worse_than(state: GameState, data: GameData, check: dict[str, Any], said: str) -> int | None:
    """The chance the player last read for this move, when it now rolls at a lower one (D-240). Which approach
    of the scene the move is: the one it names, or else those on the same stat, or else any of them. Of
    several the lowest counts, so a card never complains of odds the player did read."""
    if state.fight is not None:
        return None
    seen = {n: (state.suggested[n - 1], c) for n, c in state.odds_seen.items() if n <= len(state.suggested)}
    named = [c for action, c in seen.values() if offers.says(action.label, said)]
    on_stat = [c for action, c in seen.values() if action.check and action.check["stat"] == check["stat"]]
    shown = named or on_stat or [c for _, c in seen.values()]
    if not shown or check_preview(state, data, check).percent >= min(shown):
        return None
    return min(shown)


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


def lock(seen: dict[str, dict[str, Any]], check: dict[str, Any]) -> dict[str, Any]:
    """A stat's first preview this turn fixes its difficulty and tier, so rewording cannot reshop them.

    `seen` is the turn's record and gains the stat when it is new. Validate the check first: a refused
    check must not fix anything.
    """
    stat = str(check.get("stat", ""))
    if stat in seen:
        return offers.keep_terms(check, {k: seen[stat][k] for k in _LOCKED if k in seen[stat]})
    seen[stat] = check
    return check


def chance(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """The odds as the player sees them, a word and its number from the same calculation as the roll (D-036,
    D-237)."""
    return check_preview(state, data, check).words


LAST_CHANCE = "If this fails, you lose this job."  # Said before the failed check that would (D-240).


def preview_text(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    if check.get("weave"):  # Price, odds and the backlash risk, as words (MA.S4).
        odds = weave_text(state, data, check)
    else:
        odds = f"{str(check['stat']).capitalize()} check, {check['difficulty']}: {chance(state, data, check)}"
    if kept := offers.same_try(check):
        odds = f"{odds}. {kept}"
    warned = LAST_CHANCE if jobs.last_chance(state, data, check) else ""
    return " ".join(part for part in (offers.card_words(check), warned, odds) if part)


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
    found = parts(state, data, terms)
    if terms.odds.outcome is not None:  # The tier gap settled it, so nothing else had a say.
        gap = [(label, amount) for label, amount in found if label in _TIER_WORDS]
        if terms.odds.outcome in CLEAN:
            return Reasons(reason_words(gap, helps=True), "")
        return Reasons("", f"{reason_words(gap, helps=False)}, too much to force")
    helps = [reason_words(found, helps=True)]
    args = terms.args
    if args is not None and args.plan and args.without_plan is not None:  # The plan's credit (MF8.S4).
        helps.insert(0, offers.plan_words(args.plan, args.difficulty.value, args.without_plan.value))
    return Reasons(", ".join(h for h in helps if h) or NOTHING_YET, reason_words(found, helps=False))


def reason_lines(state: GameState, data: GameData, check: dict[str, Any], *, bare: bool = True) -> list[str]:
    return reasons(state, data, check).lines(bare=bare)


def strip_markers(narration: str) -> str:
    """Remove every marker and the space before it, for a turn with no actions to give odds for."""
    return _MARKER_AND_SPACE.sub("", narration)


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
        return f"{lead}({str(check['stat']).capitalize()} {chance(state, data, check)})"

    return _MARKER_AND_SPACE.sub(odds, narration), shown, sorted(set(missing))
