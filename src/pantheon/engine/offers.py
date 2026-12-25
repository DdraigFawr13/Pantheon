"""What a scene offered with no roll, and what a check says beyond its odds (MF8.S4, D-224): the credit for
the player's plan, what they added to such an offer, and that something grave is at stake."""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine.checks import Difficulty
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected

MAX_SAID_WORDS = 12  # For `plan` and `added`, as for a suggested action.
_ORDER = [*Difficulty]  # Easiest first.
_FIXED = ("trial_hook", "trial", "vow", "job", "grudge", "find_companion")  # These set how hard it is.
SEEN = "seen"  # On a check that waits because its odds are worse: the chance the scene showed (D-240).
_SAME_TRY = "same_try"  # On a check whose difficulty the turn's first preview fixed (D-050).


def plain(text: str) -> str:
    """The words alone, so capitals and punctuation never decide whether a move is the one offered."""
    return " ".join(re.sub(r"[^\w\s]", " ", re.sub("['\u2019]", "", text.casefold())).split())


def free(state: GameState) -> list[tuple[int, str]]:
    """The approaches the last scene printed "(no roll)" beside, by number. A fight's moves have their own
    rules."""
    if state.fight is not None:
        return []
    marked = [n for n in state.odds_shown if n <= len(state.suggested)]
    return [(n, state.suggested[n - 1].label) for n in marked if state.suggested[n - 1].check is None]


def picked(state: GameState, said: str) -> str | None:
    """The no-roll offer the player's move is, with nothing added, or None."""
    words = plain(said)
    for n, label in free(state):
        tag = state.suggested[n - 1].tag
        if words in (plain(label), plain(f"{label} {tag or ''}")):
            return label
    return None


def says(label: str, said: str) -> bool:
    """Whether the player's move is this approach, as it was offered or with something added."""
    return f"{plain(said)} ".startswith(f"{plain(label)} ")


def built_on(state: GameState, said: str) -> str | None:
    """The no-roll offer the player's move starts with and then adds to, or None."""
    words = plain(said)
    return next((label for _, label in free(state) if words.startswith(plain(label) + " ")), None)


def refuse_roll(state: GameState, said: str) -> None:
    """The word "(no roll)" is kept: nothing rolls for a move picked as it was offered."""
    if label := picked(state, said):
        raise Rejected(f'the last scene offered "{label}" with no roll, so nothing rolls: tell it as done')


def check_added(state: GameState, said: str, added: str) -> None:
    """A roll on top of a no-roll offer names what the player added, so that they are asked first."""
    if added:
        if not free(state):
            raise Rejected("the last scene offered nothing with no roll, so leave added out")
    elif label := built_on(state, said):
        raise Rejected(
            f'the last scene offered "{label}" with no roll: say in added what the player added '
            "that needs one"
        )


def check_plan(args: Any) -> None:
    """The credit a plan gets is true: it names the plan and the harder check this would have been."""
    if not args.plan and args.without_plan is None:
        return
    if not args.plan or args.without_plan is None:
        raise Rejected("plan and without_plan go together: what helped, and how hard this was without it")
    if any(getattr(args, name) not in (None, False) for name in _FIXED):
        raise Rejected("this check's difficulty is fixed, so no plan makes it easier; leave plan out")
    if _ORDER.index(args.without_plan) <= _ORDER.index(args.difficulty):
        raise Rejected("without_plan must be harder than difficulty; leave out a plan that changes nothing")


def keep_terms(check: dict[str, Any], terms: dict[str, Any]) -> dict[str, Any]:
    """The check on its stat's first terms this turn. The card says so when they changed it, and a plan that
    no longer makes it easier gets no credit."""
    kept = {**check, **terms}
    if kept.get("difficulty") != check.get("difficulty"):
        kept[_SAME_TRY] = True
        if kept.get("without_plan") and (
            _ORDER.index(Difficulty(kept["without_plan"])) <= _ORDER.index(Difficulty(kept["difficulty"]))
        ):
            kept = {k: v for k, v in kept.items() if k not in ("plan", "without_plan")}
    return kept


def by_purpose(check: dict[str, Any], difficulty: str) -> dict[str, Any]:
    """A cast's difficulty is its purpose's, so no first try ever changed it."""
    return {**{k: v for k, v in check.items() if k != _SAME_TRY}, "difficulty": difficulty}


def asks_first(check: dict[str, Any]) -> bool:
    """Whether the player is asked before this check rolls, however easy it is."""
    return bool(check.get("grave") or check.get("added"))


def _line(text: Any) -> str:
    return str(text).strip().rstrip(" .")


def stakes(check: dict[str, Any]) -> str:
    """What is at stake, without the full stop the card adds itself."""
    return _line(check.get("stakes") or "")


def card_words(check: dict[str, Any]) -> str:
    """Why the card shows before the odds, a sentence each, or nothing."""
    said = []
    if check.get("added"):
        said.append(f"You were offered this with no roll. What you added needs one: {_line(check['added'])}.")
    if check.get("grave"):
        said.append("If this fails, it can't be undone.")
    if check.get(SEEN):
        said.append(f"Worse odds than the {check[SEEN]}% the scene showed.")
    return " ".join(said)


def same_try(check: dict[str, Any]) -> str:
    """Why a new plan did not change the difficulty: the turn's first preview fixed it (D-050)."""
    return "Same difficulty as your first try this turn." if check.get(_SAME_TRY) else ""


def plan_words(plan: str, difficulty: str, without: str) -> str:
    return f"{plan} (this is {difficulty} instead of {without})"
