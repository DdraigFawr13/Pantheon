"""Ledger lines placed in the story at the moment they happen (D-036)."""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine.checks import shown_chance
from pantheon.engine.state import EventRecord

CHECK_MARKER = "<<CHECK>>"
_LEFTOVER = re.compile(r"[ \t]*" + re.escape(CHECK_MARKER) + r"[ \t]*\n*")


def check_notice(payload: dict[str, Any]) -> str:
    outcome = str(payload["outcome"]).replace("_", " ") + (
        " + complication" if payload.get("complication") else ""
    )
    stat = str(payload["stat"]).capitalize()
    if payload.get("automatic"):
        return f"***{stat} check: {outcome}, decided by the tier gap***"
    chance = shown_chance(int(payload["chance"]))
    extra = "".join(f", {name} {amount:+d}" for name, amount in payload.get("bonuses", []))
    return f"***{stat} check{extra}: {chance}% chance, rolled {payload['roll']}: {outcome}***"


def reroll_notice(payload: dict[str, Any]) -> str:
    """A Fair Wager reroll (D-059): the second roll, whose outcome binds."""
    outcome = str(payload["outcome"]).replace("_", " ") + (
        " + complication" if payload.get("complication") else ""
    )
    return f"***Rerolled {payload['roll']}: {outcome}***"


def place_notices(text: str, events: list[EventRecord]) -> str:
    """The engine prints the dice where the narrator marked them. The narrator never writes them itself."""
    rerolls = {p["check_id"]: p for t, p in events if t == "check_rerolled"}
    for type_, payload in events:
        if type_ == "check_resolved" and CHECK_MARKER in text:
            notice = check_notice(payload)
            if payload["check_id"] in rerolls:
                notice += " " + reroll_notice(rerolls[payload["check_id"]])
            text = text.replace(CHECK_MARKER, notice, 1)
    return _LEFTOVER.sub("", text).strip()
