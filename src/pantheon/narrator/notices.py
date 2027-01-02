"""Ledger lines placed in the story at the moment they happen (D-036)."""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine.checks import FAR_BEYOND, MINUS, NO_ROLL, ODDS_BANDS, STARTS_FIGHT, signed, sum_words
from pantheon.engine.offers import plan_part
from pantheon.engine.own.parts import TWICE
from pantheon.engine.state import STATS, EventRecord

CHECK_MARKER = "<<CHECK>>"
_LEFTOVER = re.compile(r"[ \t]*" + re.escape(CHECK_MARKER) + r"[ \t]*\n*")
_STAT = "(?:" + "|".join(stat.capitalize() for stat in STATS) + ")"
_WORD = "(?:" + "|".join(word for _, word in ODDS_BANDS) + ")"
_BAND = rf"(?:{_WORD}(?: \d+%)?|no chance|\d+%)"
# What the engine prints into the prose: a dice line, and the modifier on an approach ("Vigor +3").
# Scenes saved before D-259 hold odds there: "fair 59%", the word alone (before D-237) or the number alone
# (before D-080). The novel cuts them all (MEM-05).
NOTICE = re.compile(rf"\*\*\*(?:{_STAT} check\b|Rerolled:)[^*\n]*\*\*\*")
ODDS_MARK = re.compile(rf"\((?:{NO_ROLL}|{STARTS_FIGHT}|{_STAT} (?:[+{MINUS}]\d+|{FAR_BEYOND}|{_BAND}))\)")


def scene_words(narration: str) -> int:
    """A turn's words without the engine's dice notices and marks."""
    return len(ODDS_MARK.sub(" ", NOTICE.sub(" ", narration)).split())


def check_notice(payload: dict[str, Any], trial: str | None = None, step: str = "") -> str:
    """The dice line: "Vigor check: 14 + 3 = 17, needed 13: success" (D-259). That of a
    Trial of one roll says how it ended: there a success at a cost failed it. That of a step says, after the
    roll, what it did (`step`)."""
    outcome = trial or str(payload["outcome"]).replace("_", " ") + (
        " + complication" if payload.get("complication") else ""
    )
    outcome += step
    stat = str(payload["stat"]).capitalize()
    if payload.get("automatic"):
        if payload["outcome"] == "failure":  # In words a player knows, never "the tier gap" (D-242).
            return f"***{stat} check: {FAR_BEYOND}, {outcome}***"
        return f"***{stat} check: {NO_ROLL}, {outcome}, you are far above this***"
    if payload.get("put_away") or payload.get("kept_used"):  # Saved Luck (D-207).
        kept = "the roll put away" if payload.get("put_away") else "the roll you kept"
        outcome += f", {kept} with {payload.get('put_away') or payload['kept_used']}"
    if second := payload.get("second"):  # A skill gave a second roll (MF7).
        how = "the better of two rolls" if second["kind"] == TWICE else "rolled again after a failure"
        outcome += f", {how} with {second['name']}"
    if payload.get("saved_by"):  # A failure by little (MF16).
        outcome += f", a failure that {payload['saved_by']} saved"
    adds = []
    if payload.get("plan") and payload.get("plan_steps"):  # What the player's plan did (MF8.S4).
        adds.append((plan_part(payload["plan"]), payload["plan_steps"]))
    adds += payload.get("bonus_steps", [])  # Every bonus of a fight's roll (D-266).
    if adds:
        outcome += f" ({', '.join(f'{name} {signed(int(n))}' for name, n in adds)})"
    return f"***{stat} check: {roll_sum(payload)}{outcome}***"


def roll_sum(payload: dict[str, Any]) -> str:
    """The roll as the player reads it, with a colon behind it; empty for one made before D-259."""
    if payload.get("modifier") is None or payload.get("roll") is None:
        return ""
    return sum_words(int(payload["roll"]), int(payload["modifier"]), int(payload["needed"])) + ": "


def trial_result(events: list[EventRecord]) -> str | None:
    """How a Trial of one roll ended (saves from before MF8.S10), or None: today a roll is one step of
    it, and says so itself (`step_result`), or a move of its fight, which has its own result."""
    if any(t == "trial_step" or (t == "trial_resolved" and p.get("fought")) for t, p in events):
        return None
    return next((str(p["result"]).capitalize() for t, p in events if t == "trial_resolved"), None)


def step_result(events: list[EventRecord], check_id: str) -> str:
    """What a step of a Trial came to, and the Trial if it was the last; empty for any other check."""
    step = next((p for t, p in events if t == "trial_step" and p["check_id"] == check_id), None)
    if step is None:
        return ""
    end = next((str(p["result"]).capitalize() for t, p in events if t == "trial_resolved"), None)
    return f", step {'passed' if step['passed'] else 'failed'}" + (f", {end}" if end else "")


def reroll_notice(payload: dict[str, Any]) -> str:
    """A Fair Wager reroll (D-059): the second roll and its outcome, which binds.
    A `toll` Talent's bought success says the Talent's name instead (D-197), as does another way's (D-207)."""
    outcome = str(payload["outcome"]).replace("_", " ") + (
        " + complication" if payload.get("complication") else ""
    )
    out = f"; it comes out {payload['comes_out']}" if payload.get("comes_out") else ""
    rolled = "" if payload.get("toll") else roll_sum(payload)
    by = next((payload[k] for k in ("toll", "way", "late") if payload.get(k)), "Rerolled")
    return f"***{by}: {rolled}{outcome}{out}***"


def place_notices(text: str, events: list[EventRecord]) -> str:
    """The engine prints the dice where the narrator marked them. The narrator never writes them itself."""
    rerolls = {p["check_id"]: p for t, p in events if t == "check_rerolled"}
    trial = trial_result(events)
    for type_, payload in events:
        if type_ == "check_resolved" and CHECK_MARKER in text:
            notice = check_notice(payload, trial, step_result(events, payload["check_id"]))
            if payload["check_id"] in rerolls:
                again = reroll_notice(rerolls[payload["check_id"]])
                notice = f"{notice.removesuffix('***')}. {again.removeprefix('***')}"  # One notice, one pair.
            text = text.replace(CHECK_MARKER, notice, 1)
    return _LEFTOVER.sub("", text).strip()
