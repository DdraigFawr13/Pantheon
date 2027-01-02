"""What a scene offered with no roll, and what a check says beyond its modifier (MF8.S4, D-224): the credit
for the player's plan, what they added to such an offer, and that something grave is at stake."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from pantheon.engine.checks import Difficulty, signed
from pantheon.engine.state import Action, EventRecord, GameState
from pantheon.engine.timeline import Rejected

MAX_SAID_WORDS = 12  # For `plan` and `added`, as for a suggested action.
_ORDER = [*Difficulty]  # Easiest first.
_FIXED = ("trial_hook", "trial", "vow", "job", "grudge", "find_companion")  # These set how hard it is.
SEEN = "seen"  # On a check that waits because the modifier fell: the parts the scene showed (D-240, D-259).
CHANGED = "changed"  # On one that is harder than the scene offered, after what the player added (D-259):
# the `sign` the scene showed for the easier one, or True.
WEAK = "weak"  # On one that waits because the character is bad at it (D-259).
_SAME_TRY = "same_try"  # On a check whose difficulty the turn's first preview fixed (D-050).
_AS_SHOWN = "as_shown"  # On one that kept the difficulty the last scene showed for it (D-242).
_LATE_PLAN = "late_plan"  # On a cast whose plan came after its card was shown (MF11.S5b).
_CREDIT = ("plan", "without_plan")
OTHER = "other"  # The `purpose` of an offered skill that does nothing `cast` takes it for (D-242).


def plain(text: str) -> str:
    """The words alone, so capitals and punctuation never decide whether a move is the one offered."""
    return " ".join(re.sub(r"[^\w\s]", " ", re.sub("['\u2019]", "", text.casefold())).split())


# A cost that says the character could slip or be grabbed. Kept to what was wrong each time in real menus:
# words such as "risk" or "hurt" also stand for a price that is sure to be paid (D-311).
_COULD_FAIL = re.compile(
    r"\b(?:with)?in (?:\w+ ){0,2}reach\b|\bslip(?:s|pery|ping)?\b|\bslick\b|\bslimy\b", re.IGNORECASE
)

# A blow, in a label marked violent. Drawing a knife is violent too, and nothing there could fail.
_BLOW = re.compile(
    r"\b(?:attack|strike|hit|thrust|stab|slash|cut|punch|kick|shoot|grab|tackle|charge|fight|shove|throw)\b",
    re.IGNORECASE,
)

# Work for the body, which could go wrong again in a scene where it just has. Talk of it, or a rest before
# it, could not.
_BODY = re.compile(
    r"^(?!(?:ask|tell|say|talk|rest|wait)\b).*\b(?:climb|crawl|creep|edge|wade|swim|jump|leap|lift|heave|haul|"
    r"pull|pry|drag|squeeze|scramble|cross)\b",
    re.IGNORECASE,
)


def strained(events: Iterable[EventRecord]) -> bool:
    """Whether the body failed at something in these events, or paid for managing it."""
    return any(
        type_ == "check_resolved"
        and payload["stat"] in ("agility", "vigor")
        and payload["outcome"] not in ("success", "triumph")
        for type_, payload in events
    )


def check_risks(actions: Iterable[Action], strained: bool = False) -> None:
    """Refuse a menu that would print "(no roll)" beside a blow, beside a cost that says it could fail, or
    beside a climb, a haul and the like in a scene where the body has just failed (`strained`): the word is a
    promise that the game keeps (D-224, D-311)."""
    for action in actions:
        if action.check is not None or action.opens_fight:
            continue
        if found := _COULD_FAIL.search(action.cost or ""):
            why = f'its cost says "{found[0]}"'
        elif action.violent and _BLOW.search(action.label):
            why = "somebody could fight back"
        elif strained and _BODY.search(action.label):
            why = "a roll for such work has just gone wrong in this scene"
        else:
            continue
        raise Rejected(
            f'"{action.label}" would be shown with no roll, but {why}: give it a check, or offer something '
            "that can't go wrong"
        )


def free(state: GameState) -> list[tuple[int, str]]:
    """The approaches the last scene printed "(no roll)" beside, by number. A fight's moves have their own
    rules."""
    if state.fight is not None:
        return []
    marked = [n for n in state.odds_shown if n <= len(state.suggested)]
    offered = [(n, state.suggested[n - 1]) for n in marked]
    return [(n, action.label) for n, action in offered if action.check is None and not action.opens_fight]


def unrolled(state: GameState, n: int) -> bool:
    """Whether the last scene printed words and no modifier beside this approach: it has no check, or one that
    could not fail then, which has a sure chance and no modifier (D-263)."""
    if state.suggested[n - 1].check is None:
        return True
    return state.odds_seen.get(n) == 100 and state.mods_seen.get(n) == []


def picked(state: GameState, said: str) -> str | None:
    """The no-roll offer the player's move is, with nothing added, or None."""
    words = plain(said)
    for n, label in free(state):
        tag = state.suggested[n - 1].tag
        if words in (plain(label), plain(f"{label} {tag or ''}")):
            return label
    return None


def opens(state: GameState, said: str) -> str | None:
    """The approach the last scene offered as the start of a fight that the player's move is, with nothing
    added, or None. Also once that fight is on, until the turn ends (D-312)."""
    words = plain(said)
    return next(
        (
            a.label
            for a in state.suggested
            if a.opens_fight and words in (plain(a.label), plain(f"{a.label} {a.tag or ''}"))
        ),
        None,
    )


def says(label: str, said: str) -> bool:
    """Whether the player's move is this approach, as it was offered or with something added."""
    return f"{plain(said)} ".startswith(f"{plain(label)} ")


@dataclass(frozen=True, slots=True)
class Idea:
    """An approach the last scene printed the modifier of (D-242)."""

    n: int
    label: str
    check: dict[str, Any]
    percent: int  # The chance it had then, for the engine alone.
    parts: tuple[tuple[str, int], ...] = ()  # Of the modifier the player read; empty in an older scene.

    @property
    def modifier(self) -> int | None:
        return sum(n for _, n in self.parts) if self.parts else None


def weighed(state: GameState) -> list[Idea]:
    """The approaches that roll and that the last scene marked, in the order they stand. A fight's moves
    have their own rules."""
    if state.fight is not None:
        return []
    found = []
    for n, percent in sorted(state.odds_seen.items()):
        if n <= len(state.suggested) and (check := (action := state.suggested[n - 1]).check) is not None:
            found.append(Idea(n, action.label, check, percent, tuple(state.mods_seen.get(n, ()))))
    return found


def as_offered(state: GameState, idea: Idea | None, said: str) -> bool:
    """Whether the player's move is that approach in the scene's own words, with nothing added."""
    if idea is None:
        return False
    tag = state.suggested[idea.n - 1].tag
    return plain(said) in (plain(idea.label), plain(f"{idea.label} {tag or ''}"))


def idea_of(state: GameState, check: dict[str, Any], said: str) -> Idea | None:
    """The approach of the last scene this move is: the one the player's words start with, or else the one the
    narrator names in the check's `idea`. None when it is neither, so nothing is compared with it (D-242)."""
    shown = weighed(state)
    if named := [i for i in shown if says(i.label, said)]:
        return max(named, key=lambda i: len(plain(i.label)))  # "Climb the wall" before "Climb".
    words = plain(str(check.get("idea") or ""))
    return next((i for i in shown if words and plain(i.label) == words), None)


def check_idea(state: GameState, check: dict[str, Any], said: str) -> None:
    """The approach a check names is one that rolls and that the last scene marked."""
    if check.get("idea") and idea_of(state, check, said) is None:
        listed = "; ".join(i.label for i in weighed(state))
        raise Rejected(
            f"idea must be one of these, word for word: {listed}; or leave it out"
            if listed
            else "the last scene marked nothing that rolls, so leave idea out"
        )


def built_on(state: GameState, said: str) -> str | None:
    """The no-roll offer the player's move starts with and then adds to, or None."""
    words = plain(said)
    return next((label for _, label in free(state) if words.startswith(plain(label) + " ")), None)


def refuse_roll(state: GameState, said: str) -> None:
    """The word "(no roll)" is kept: nothing rolls for a move picked as it was offered."""
    if label := picked(state, said):
        raise Rejected(f'the last scene offered "{label}" with no roll, so nothing rolls: tell it as done')
    if label := opens(state, said):
        raise Rejected(f'the last scene offered "{label}" as the start of a fight: call start_fight')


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
    if adds(args.model_dump(include={"plan", "without_plan", "difficulty"})):
        return
    if _ORDER.index(args.without_plan) <= _ORDER.index(args.difficulty):
        raise Rejected(
            "without_plan must be harder than difficulty, or routine when this was routine already; leave "
            "out a plan that helps with nothing"
        )


def adds(check: dict[str, Any]) -> bool:
    """Whether the check's plan adds to the chance and moves no difficulty: one for something that was Routine
    without it (D-242), and any for a cast, whose purpose sets how hard it is (MF11.S5b)."""
    if "purpose" in check:
        return bool(check.get("plan"))
    return bool(check.get("plan")) and check.get("difficulty") == check.get("without_plan") == "routine"


def as_added(check: dict[str, Any]) -> dict[str, Any]:
    """The check with its plan as one that adds to the chance."""
    return {**check, "without_plan": Difficulty.ROUTINE.value}


def credit(check: dict[str, Any]) -> dict[str, Any]:
    """The plan a check names, and how hard it was without it."""
    return {k: check[k] for k in _CREDIT if k in check}


def too_late(check: dict[str, Any], *, shown: bool) -> dict[str, Any]:
    """The check without a plan first named after its terms were fixed, which the card says. `shown`: the
    scene fixed them, not the turn's first try. A cast's difficulty is fixed anyway, so its card says that the
    plan adds nothing."""
    said = _LATE_PLAN if "purpose" in check else _AS_SHOWN if shown else _SAME_TRY
    return {**without_credit(check), said: True}


def keep_terms(check: dict[str, Any], terms: dict[str, Any]) -> dict[str, Any]:
    """The check on its stat's first terms this turn. The card says so when they changed it, and a plan that
    no longer makes it easier gets no credit."""
    kept = {**check, **terms}
    if kept.get("difficulty") != check.get("difficulty"):
        kept[_SAME_TRY] = True
        if kept.get("without_plan") and (
            _ORDER.index(Difficulty(kept["without_plan"])) <= _ORDER.index(Difficulty(kept["difficulty"]))
        ):
            kept = without_credit(kept)
    return kept


def as_shown(check: dict[str, Any], idea: Idea, terms: tuple[str, ...]) -> dict[str, Any]:
    """The check on the terms the scene showed for this approach, whatever was tried before it (D-242)."""
    kept = keep_terms(check, {k: idea.check[k] for k in terms if k in idea.check})
    if kept.pop(_SAME_TRY, None):
        kept[_AS_SHOWN] = True
    return kept


def without_credit(check: dict[str, Any]) -> dict[str, Any]:
    """The check with no plan named: one that helped with nothing gets no credit."""
    return {k: v for k, v in check.items() if k not in _CREDIT}


def by_purpose(check: dict[str, Any], difficulty: str) -> dict[str, Any]:
    """A cast's difficulty is its purpose's, so no first try ever changed it."""
    return {**{k: v for k, v in check.items() if k not in (_SAME_TRY, _AS_SHOWN)}, "difficulty": difficulty}


def asks_first(check: dict[str, Any]) -> bool:
    """Whether the player is asked before this check rolls, however easy it is, unless it can't fail."""
    return bool(check.get("grave") or check.get("added"))


def _line(text: Any) -> str:
    return str(text).strip().rstrip(" .")


def stakes(check: dict[str, Any]) -> str:
    """What is at stake, without the full stop the card adds itself."""
    return _line(check.get("stakes") or "")


def card_words(check: dict[str, Any]) -> str:
    """Why the card shows before the roll, a sentence each, or nothing."""
    said = []
    if check.get("added"):
        said.append(f"You were offered this with no roll. What you added needs one: {_line(check['added'])}.")
    if check.get("grave"):
        said.append("If this fails, it can't be undone.")
    if check.get(SEEN):
        said.append(check[SEEN])
    if check.get(CHANGED):
        said.append("What you added makes this harder than what the scene offered: you need a higher total.")
    if check.get(WEAK):
        said.append("You are not good at this.")
    return " ".join(said)


def same_try(check: dict[str, Any]) -> str:
    """Why a new plan did not change the difficulty: the turn's first preview fixed it (D-050), or the scene
    had shown this approach's own (D-242). Or why a cast's new plan adds nothing."""
    if check.get(_LATE_PLAN):
        return "You have seen this card, so a new plan adds nothing this turn."
    return "Rewording it doesn't make it easier." if check.get(_AS_SHOWN) or check.get(_SAME_TRY) else ""


def fell(was: tuple[tuple[str, int], ...], now: list[tuple[str, int]]) -> str:
    """Why a modifier is lower than when the scene offered the move, with the parts that changed (D-259)."""
    old, new = dict(was), dict(now)
    less = [f"{name} {signed(n)}" for name, n in now if n < old.get(name, 0)]
    less += [f"no {name} {signed(n)}" for name, n in was if n > 0 and name not in new]
    what = f" ({', '.join(less)})" if less else ""
    return (
        f"Your modifier was {signed(sum(old.values()))} when the scene offered this. "
        f"It is {signed(sum(new.values()))} now{what}."
    )


def plan_part(plan: str) -> str:
    """The credit a plan gets, as a part of the modifier and on the dice line."""
    return f"Your plan: {plan}"
