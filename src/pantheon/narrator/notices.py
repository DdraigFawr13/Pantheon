"""Ledger lines placed in the story at the moment they happen (D-036)."""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine.checks import ODDS_BANDS, odds_band, reason_words, shown_chance
from pantheon.engine.offers import plan_words
from pantheon.engine.own.parts import TWICE
from pantheon.engine.state import STATS, EventRecord

CHECK_MARKER = "<<CHECK>>"
_LEFTOVER = re.compile(r"[ \t]*" + re.escape(CHECK_MARKER) + r"[ \t]*\n*")
_STAT = "(?:" + "|".join(stat.capitalize() for stat in STATS) + ")"
_BAND = "(?:" + "|".join([word for _, word in ODDS_BANDS] + ["no chance", r"\d+%"]) + ")"
# What the engine prints into the prose, in today's wording and the older one with numbers (before D-080):
# a dice line, and an approach's odds. The novel cuts both (MEM-05).
NOTICE = re.compile(rf"\*\*\*(?:{_STAT} check\b|Rerolled:)[^*\n]*\*\*\*")
ODDS_MARK = re.compile(rf"\((?:no roll|{_STAT} {_BAND})\)")


def scene_words(narration: str) -> int:
    """A turn's words without the engine's dice notices and odds marks."""
    return len(ODDS_MARK.sub(" ", NOTICE.sub(" ", narration)).split())


def check_notice(payload: dict[str, Any], trial: str | None = None) -> str:
    """The dice line. A Trial's says how it ended: a success at a cost is a failed Trial (D-223)."""
    outcome = trial or str(payload["outcome"]).replace("_", " ") + (
        " + complication" if payload.get("complication") else ""
    )
    stat = str(payload["stat"]).capitalize()
    if payload.get("automatic"):
        band = "certain" if payload["outcome"] != "failure" else "no chance"
        return f"***{stat} check: {band}, {outcome}, decided by the tier gap***"
    band = odds_band(shown_chance(int(payload["chance"])))  # The band and outcome, not the roll (D-080).
    if payload.get("put_away") or payload.get("kept_used"):  # Saved Luck (D-207).
        kept = "the roll put away" if payload.get("put_away") else "the roll you kept"
        outcome += f", {kept} with {payload.get('put_away') or payload['kept_used']}"
    if second := payload.get("second"):  # A skill gave a second roll (MF7).
        how = "the better of two rolls" if second["kind"] == TWICE else "rolled again after a failure"
        outcome += f", {how} with {second['name']}"
    named = [(name, amount) for name, amount in payload.get("bonuses", [])]
    helps = reason_words(named, helps=True)
    if payload.get("plan"):  # What the player's plan did, first (MF8.S4).
        credit = plan_words(payload["plan"], str(payload["difficulty"]), payload["without_plan"])
        helps = f"{credit}, {helps}" if helps else credit
    sides = (("for you", helps), ("against you", reason_words(named, helps=False)))
    why = "; ".join(f"{side}: {words}" for side, words in sides if words)  # In words, as on the card (D-188).
    return f"***{stat} check: {band}, {outcome}{f' ({why})' if why else ''}***"


def trial_result(events: list[EventRecord]) -> str | None:
    """How this turn's Trial ended, or None. A turn with a Trial rolls nothing else outside a fight."""
    return next((str(p["result"]).capitalize() for t, p in events if t == "trial_resolved"), None)


def reroll_notice(payload: dict[str, Any]) -> str:
    """A Fair Wager reroll (D-059): the second roll's outcome, which binds; the roll is not shown (D-080).
    A `toll` Talent's bought success says the Talent's name instead (D-197), as does another way's (D-207)."""
    outcome = str(payload["outcome"]).replace("_", " ") + (
        " + complication" if payload.get("complication") else ""
    )
    out = f"; it comes out {payload['comes_out']}" if payload.get("comes_out") else ""
    return f"***{payload.get('toll') or payload.get('way') or 'Rerolled'}: {outcome}{out}***"


def place_notices(text: str, events: list[EventRecord]) -> str:
    """The engine prints the dice where the narrator marked them. The narrator never writes them itself."""
    rerolls = {p["check_id"]: p for t, p in events if t == "check_rerolled"}
    trial = trial_result(events)
    for type_, payload in events:
        if type_ == "check_resolved" and CHECK_MARKER in text:
            notice = check_notice(payload, trial)
            if payload["check_id"] in rerolls:
                notice += " " + reroll_notice(rerolls[payload["check_id"]])
            text = text.replace(CHECK_MARKER, notice, 1)
    return _LEFTOVER.sub("", text).strip()
