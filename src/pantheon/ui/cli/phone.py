"""What the phone page (the Table page, D-069) adds to the screen doc: earlier turns, a roll moment and
the big moment that opens the sheet. Plain data from committed turns and events; the page decides nothing."""

from __future__ import annotations

from typing import Any

from pantheon.engine.checks import odds_band, shown_chance

EARLIER_SHOWN = 3  # Turns shown folded above the current one (D-069 (2)).
MOMENTS = (("level_up", "level"), ("class_chosen", "class"), ("oath_sworn", "oath"))  # In this order.


def _lines(text: str) -> list[str]:
    return [line for line in text.split("\n") if line.strip()]


def earlier_turns(rows: list[tuple[int, str, str]]) -> list[dict[str, Any]]:
    """The turns before the newest, oldest first. `rows` holds up to 4 (turn, said, prose), newest last.
    A bracketed input is the narrator's direction, not the player's words, so it shows as nothing said."""
    return [
        {"turn": turn, "said": "" if said.startswith("[") else said, "prose": _lines(prose)}
        for turn, said, prose in rows[:-1][-EARLIER_SHOWN:]
    ]


def roll_moment(events: list[tuple[str, dict[str, Any]]]) -> dict[str, str] | None:
    """The turn's first check at Hard or harder outside a fight, for the page's short reveal (D-069 (2)).
    It shows the odds as a word and the outcome, never the roll (D-080 (18)). A fight move's check is
    followed by its `exchange_ended` before any other check, and gets no reveal: the move list already
    showed its odds. A Fair Wager reroll's outcome is the one that binds (D-059)."""
    rerolls = {p.get("check_id"): p for t, p in events if t == "check_rerolled"}
    for i, (type_, payload) in enumerate(events):
        if type_ != "check_resolved" or payload.get("difficulty") == "routine" or payload.get("automatic"):
            continue
        after = [t for t, _ in events[i + 1 :] if t in ("check_resolved", "exchange_ended")]
        if after and after[0] == "exchange_ended":
            continue
        final = rerolls.get(payload.get("check_id"), payload)
        outcome = str(final["outcome"]).replace("_", " ") + (
            " + complication" if final.get("complication") else ""
        )
        return {
            "label": f"{str(payload['difficulty']).capitalize()} {str(payload['stat']).capitalize()} check",
            "chance": odds_band(shown_chance(int(payload["chance"]))),
            "result": outcome,
            "rerolled": "yes" if final is not payload else "",
        }
    return None


def big_moment(events: list[tuple[str, dict[str, Any]]]) -> str | None:
    """`level`, `class` or `oath` when the turn holds a level-up, a class choice or a sworn Oath (in that
    order), so the page opens the Character tab once (D-069 (2), D-033)."""
    kinds = {t for t, _ in events}
    return next((name for event, name in MOMENTS if event in kinds), None)
