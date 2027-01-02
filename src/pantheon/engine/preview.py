"""What the player sees before a roll (D-050, D-259): one home for both play paths (GAME-02).

Which checks wait for the player, how a stat's first preview fixes its terms for the turn, the character's
modifier and its parts, and how the closing thought's `<<ODDS n>>` markers become that modifier. The player
never reads a chance or a grade of difficulty here: the scene says how hard a thing is.
Session play and `pantheon play` both call these, so the rule cannot drift between them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any

from pantheon.engine import affinity, fight_tricks, jobs, offers
from pantheon.engine.checks import (
    FAR_BEYOND,
    NO_ROLL,
    ODDS_BANDS,
    STARTS_FIGHT,
    TIER_STEPS,
    CheckRequest,
    Outcome,
    in_steps,
    par,
    plan_steps,
    signed,
)
from pantheon.engine.own.parts import TWICE
from pantheon.engine.state import STATS, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import (
    CheckTerms,
    apply_tool,
    check_preview,
    check_terms,
    named_parts,
    outside_price,
    own_stat,
    plain_sign,
    weave_text,
)
from pantheon.engine.traits import skill_data
from pantheon.engine.wasted import WARNS
from pantheon.world.schemas import GameData

ODDS_MARKER = re.compile(r"<<ODDS (\d+)>>")  # Where the engine prints an approach's modifier (D-050).
_MARKER_AND_SPACE = re.compile(r"(\s*)<<ODDS (\d+)>>")
_LOCKED = ("difficulty", "challenge_tier")
# The mark is the engine's to print, so what a narrator writes of its own goes: "(no roll)", "(Agility +3)"
# and the brackets round a marker, which would print twice (D-242).
_STAT = "(?:" + "|".join(STATS) + ")"
_BAND = "(?:" + "|".join(word for _, word in ODDS_BANDS) + ")"
_VALUE = rf"(?:{_BAND}(?: \d+ ?%)?|no chance|{FAR_BEYOND}|\d+ ?%|[+\-\u2212] ?\d+)"
_ODDS = rf"(?:no roll|{STARTS_FIGHT}|{_STAT}(?: check)?,?:? {_VALUE})"
_OWN_ODDS = re.compile(rf"\s*(?:\({_ODDS}\)|\[{_ODDS}\])", re.IGNORECASE)
_BRACKETED = re.compile(rf"[(\[]\s*(?:(?:{_ODDS}|{_STAT}),?:?\s*)?(<<ODDS \d+>>)\s*[)\]]", re.IGNORECASE)


def ask_first(
    state: GameState, data: GameData, check: dict[str, Any], said: str, scene: str = ""
) -> dict[str, Any] | None:
    """The check as its card shows it when it waits for the player's go, or None when it rolls at once.

    Every move waits (D-259) when something grave is at stake, a price is new (a weave not cast before,
    MA.S4), a job would be lost, it adds to an offer with no roll (MF8.S4), or its modifier fell since the
    scene offered it.
    One the player worded, `said`, waits too when it is a step of a Trial, when the character is bad at it,
    when it cannot work at all, and when it is harder than Routine and `scene`, the last one told, never
    showed why. A bad chance alone never stops the game: the player would read it off the card.
    A move that can't fail waits only for its price, or as a step of a Trial (D-263)."""
    if cannot_fail(state, data, check):
        return check if new_weave(check, state) or check.get("trial") else None
    if (less := lower_than(state, data, check, said)) is not None:
        check = {**check, offers.SEEN: less}
    waits = less is not None or offers.asks_first(check) or new_weave(check, state)
    waits = waits or jobs.last_chance(state, data, check)
    idea = offers.idea_of(state, check, said)
    if idea is not None and not check.get("sign") and idea.check.get("sign"):
        check = {**check, "sign": idea.check["sign"]}  # What the scene showed of it stands.
    if offers.as_offered(state, idea, said):
        return check if waits else None
    odds = check_preview(state, data, check)
    if odds.modifier is None:
        waits = waits or odds.outcome is Outcome.FAILURE
    else:
        if odds.modifier < TIER_STEPS * state.tier:
            check, waits = {**check, offers.WEAK: True}, True
        if idea is not None and _harder(state, data, check, idea):
            check, waits = {**check, offers.CHANGED: idea.check.get("sign") or True}, True
        waits = waits or (check.get("difficulty") != "routine" and not sign_shown(check, scene))
    return check if waits or check.get("trial") else None


def cannot_fail(state: GameState, data: GameData, check: dict[str, Any]) -> bool:
    """Whether no die can make this check fail as things stand: it rolls nothing, or is sure to succeed."""
    return check_preview(state, data, check).percent == 100


def _harder(state: GameState, data: GameData, check: dict[str, Any], idea: offers.Idea) -> bool:
    """Whether the check needs more than the approach the scene offered did."""
    now, then = (check_preview(state, data, c).needed for c in (check, idea.check))
    return now is not None and then is not None and now > then


def sign_shown(check: dict[str, Any], scene: str) -> bool:
    """Whether the scene shows, in these words, why the thing is easy or hard (D-259)."""
    sign = offers.plain(str(check.get("sign") or ""))
    return bool(sign) and f" {sign} " in f" {offers.plain(strip_markers(scene))} "


def lower_than(state: GameState, data: GameData, check: dict[str, Any], said: str) -> str | None:
    """What the card says when this move's modifier is lower than the one the player last read for it (D-240,
    D-259). Only the approach the move is counts (`offers.idea_of`): any other one says nothing about it."""
    idea = offers.idea_of(state, check, said)
    if idea is None or idea.modifier is None:
        return None
    now = modifier(state, data, check)
    return offers.fell(idea.parts, now.parts) if now.total is not None and now.total < idea.modifier else None


def shown_event(state: GameState, data: GameData, shown: list[int], scene: str = "") -> dict[str, Any]:
    """What `odds_shown` records: the approaches a scene marked, in the order they stand, and for each that
    rolls its chance and the parts of its modifier. `unsigned` lists the ones whose `sign` is not in the
    `scene`: the turn goes on, and the log says that the player got less to go on (D-259)."""
    rolls = {n: check for n in shown if (check := state.suggested[n - 1].check) is not None}
    judged = state.fight is None and not state.in_trial
    unsigned = [n for n, check in rolls.items() if judged and not sign_shown(check, scene)]
    return {
        "actions": shown,
        "seen": [[n, check_preview(state, data, check).percent] for n, check in rolls.items()],
        "mods": [[n, [list(p) for p in modifier(state, data, check).parts]] for n, check in rolls.items()],
        **({"unsigned": unsigned} if unsigned else {}),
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
    offered = offers.as_offered(state, idea, said)
    return _true_plan(state, data, settle(data, lock(seen, check, idea, offered)), idea, own)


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
    seen: dict[str, dict[str, Any]],
    check: dict[str, Any],
    idea: offers.Idea | None = None,
    offered: bool = False,
) -> dict[str, Any]:
    """A stat's first preview this turn fixes its difficulty and tier, so rewording cannot reshop them.

    An `idea`, an approach the scene marked, is judged by itself: its own first preview fixes it, and once
    another move was tried on its stat it keeps the terms the scene showed (D-242). One done just as it was
    offered (`offered`) always keeps them, since the player cannot see them change (D-259).

    `seen` is the turn's record and gains the stat when it is new. Validate the check first: a refused
    check must not fix anything.
    """
    stat = str(check.get("stat", ""))
    if idea is not None and idea.check["stat"] == stat:
        own = _own(idea)
        if offered:
            check = offers.keep_terms(check, {k: idea.check[k] for k in _LOCKED if k in idea.check})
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
    """What the player reads after the stat: their modifier, by the sum the roll uses (D-036, D-259)."""
    return check_preview(state, data, check).words


def offer_trick(
    sim: Simulation, seen: dict[str, dict[str, Any]], args: dict[str, Any], *, first: bool
) -> dict[str, Any]:
    """The check of a trick that the player typed, as it waits for their go (D-254). Rejected when the call
    can't be, says that the player has confirmed it, or comes after the turn's `first` move. `seen` is the
    turn's record: one result on one target never gets a better fit than it had at first."""
    if args.get("confirmed"):
        raise Rejected("the player confirms a trick: send it without confirmed, and its card is shown first")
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


NOT_SEEN = "The scene hasn't shown you how this would go."  # When nobody said why it is hard (D-259).


def preview_text(state: GameState, data: GameData, check: dict[str, Any], *, asks: bool = True) -> str:
    """The sentences on a check's card, without the modifier, which has lines of its own (`modifier`). `asks`:
    the card waits for the player's go, so it says what their character sees (D-259)."""
    check = own_stat(state, data, check)
    if check.get("trick"):  # Its fit and its price stand in its card's own lines (D-254).
        return f"Trick: {_trick_name(state, data, check)}."
    if warns := check.get(WARNS):  # A typed spell at a blocking foe: its price is in the warning.
        return str(warns)
    said = [offers.card_words(check), LAST_CHANCE if jobs.last_chance(state, data, check) else ""]
    if any(said) and cannot_fail(state, data, check):
        said = []  # Nothing is at stake where nothing can fail (D-263).
    if asks and state.fight is None:
        sign = plain_sign(str(check.get("sign") or ""))  # A waiting move holds the narrator's own spelling.
        unseen = not check.get("trial") and check.get("difficulty") not in (None, "routine")
        stop = "" if sign.endswith(("!", "?", "\u2026")) else "."
        was = check.get(offers.CHANGED)
        # What the scene showed is why the easier thing was easy, so it is no reason for the harder (MF20.S5).
        if not was or (sign and sign != plain_sign(str(was))):
            said.append(f"{sign[0].upper()}{sign[1:]}{stop}" if sign else NOT_SEEN * unseen)
    said.append(offers.same_try(check))
    if check.get("weave"):  # Its price and the backlash risk, as words (MA.S4).
        said.append(weave_text(state, data, check))
    elif price := outside_price(state, data, check):
        said.append(f"It costs {price}.")
    return " ".join(filter(None, said))


def _trick_name(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """What a trick is done with, as its card is headed: the thing, or the skill when that is all."""
    thing = fight_tricks.called(fight_tricks.FightTrick.model_validate(check["trick"]))
    skill = skill_data(state, data, check.get("skill"))
    return f"the {thing}" if thing else skill.name if skill is not None else str(check.get("skill"))


_OVERCOMES = {"oath": "Your Oath", "terrain": "The ground", "divine_favor": "A god's favour"}


@dataclass(frozen=True, slots=True)
class Modifier:
    """What the character brings to a roll, as the player reads it (D-259)."""

    stat: str  # Capitalised, or empty for an Odd Gift, which has none.
    total: int | None  # None when nothing rolls.
    parts: list[tuple[str, int]]  # Whole steps that add up to `total`.
    says: list[str]  # What else decides it: why nothing rolls, or a second roll.
    beyond: bool = False  # Nothing rolls because it cannot work.

    @property
    def sum(self) -> str:
        """The line above the parts: "Vigor +3"."""
        if self.total is not None:
            return f"{self.stat} {signed(self.total)}"
        return f"{self.stat} {FAR_BEYOND}".strip() if self.beyond else NO_ROLL.capitalize()

    @property
    def mark(self) -> str:
        """The same in the scene's brackets and beside a choice."""
        return self.sum if self.total is not None or self.beyond else NO_ROLL

    @property
    def parts_line(self) -> str:
        return ", ".join(f"{name} {signed(n)}" for name, n in self.parts)

    def lines(self) -> list[str]:
        """The parts and the rest as lines of text, for a terminal."""
        return [*([self.parts_line] if self.parts else []), *self.says]


def parts(state: GameState, data: GameData, terms: CheckTerms) -> list[tuple[str, int]]:
    """What the character brings to a check, by name and in hundredths, before it is rounded and without the
    Tier and the plan. They sum to what `check_odds` rounds (GAME-02)."""
    args, request = terms.args, terms.request
    if args is None or request is None:
        return []
    return named_parts(state, data, args, request, terms.found)


def modifier(state: GameState, data: GameData, check: dict[str, Any]) -> Modifier:
    """The character's modifier on a check and its parts, from the sum it rolls with (GAME-02, D-259)."""
    terms = check_terms(state, data, check)
    odds, args, request = terms.odds, terms.args, terms.request
    stat = args.stat.capitalize() if args is not None else ""
    if terms.sure:
        return Modifier(stat, None, [], [f"{terms.sure[0].upper()}{terms.sure[1:]}."])
    if odds.modifier is None or args is None or request is None:  # The gap between the Tiers settled it.
        if beyond := odds.outcome is Outcome.FAILURE:
            why = "This is far beyond you, too much to force."
        else:
            why = (
                "You are good at this." if request is not None and request.sure else "This is far below you."
            )
        return Modifier(stat, None, [], [why], beyond)
    found = [(f"You are Tier {request.actor_tier}", TIER_STEPS * request.actor_tier)]
    if (steps := plan_steps(request, odds)) and args.plan:
        found.append((offers.plan_part(args.plan), steps))
    found += in_steps(parts(state, data, terms))
    says = _low_stat(stat, request) if dict(found).get(f"{stat} {request.stat}", 0) < 0 else []
    if odds.overcome_applied:
        says.append(f"{_OVERCOMES[str(args.overcome)]} makes this possible at all.")
    if terms.second is not None:
        kind, name = terms.second
        how = (
            "You roll twice and the better one counts" if kind == TWICE else "If you fail, you roll once more"
        )
        says.append(f"{how} ({name}).")
    return Modifier(stat, odds.modifier, [(label, n) for label, n in found if n], says)


def _low_stat(stat: str, request: CheckRequest) -> list[str]:
    """Why a stat takes away: 19 looks like a good number (MF20.S5)."""
    tier = request.actor_tier
    return [
        f"{stat} takes some away because {request.stat} is under {par(tier)}, which is usual at Tier {tier}."
    ]


# A sentence and the space after it. It ends at . ! or ?, with any closing quotes or asterisks.
_SENTENCE = re.compile(r".*?[.!?][\"\u201d\u2019*]*(?:\s+|$)|.+$", re.DOTALL)
_BLANK_LINES = re.compile(r"\n\s*\n")


def without_marked(text: str, mark: re.Pattern[str]) -> list[str]:
    """The paragraphs of a scene without the sentences that hold a mark; no other word changes."""
    kept = []
    for block in _BLANK_LINES.split(text):
        if mark.search(block):
            block = "".join(s for s in _SENTENCE.findall(block) if not mark.search(s))
        if block := block.strip():
            kept.append(block)
    return kept


def in_fight(narration: str, mark: re.Pattern[str] = ODDS_MARKER) -> str:
    """A scene that ends in a fight, without the sentences that weigh its moves: the fight's menu has them,
    and it is the one place for them (D-312). Whole when it holds nothing else."""
    return "\n\n".join(without_marked(narration, mark)) or mark.sub("", narration).strip()


def strip_markers(narration: str) -> str:
    """Remove every marker and the space before it, for a turn with no actions to give odds for."""
    return _MARKER_AND_SPACE.sub("", engine_odds_only(narration))


def engine_odds_only(narration: str) -> str:
    """The prose without marks or brackets of the narrator's own, so that each marker prints once (D-242)."""
    found = 1
    while found:  # One pair at a time, so that brackets of the story's own round it stay.
        narration, found = _BRACKETED.subn(r"\1", narration)
    return _OWN_ODDS.sub("", narration)


def stamp_odds(narration: str, state: GameState, data: GameData) -> tuple[str, list[int], list[int]]:
    """Print the character's modifier on each marked approach where the narrator put it.

    Returns the text, the action numbers shown in the order they stand, and the numbers with no such action,
    which are removed. In a fight nothing is marked (`in_fight`).
    """
    if state.fight is not None:
        return engine_odds_only(in_fight(narration)), [], []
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
            return f"{lead}({STARTS_FIGHT if suggested[number - 1].opens_fight else NO_ROLL})"
        return f"{lead}({modifier(state, data, check).mark})"

    return _MARKER_AND_SPACE.sub(odds, engine_odds_only(narration)), shown, sorted(set(missing))
