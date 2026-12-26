"""What the phone page (the Table page, D-069) adds to the screen doc: earlier turns, a roll moment and
the big moment that gets a card below the scene. Plain data from committed turns and events; the page decides
nothing."""

from __future__ import annotations

from typing import Any

from pantheon.engine.checks import odds_words, shown_chance
from pantheon.engine.leftoff import LeftOff
from pantheon.engine.preview import preview_text, reasons
from pantheon.engine.state import Action, GameState
from pantheon.engine.timeline import Rejected
from pantheon.narrator.notices import ODDS_MARK
from pantheon.storage.db import Summary
from pantheon.world.schemas import GameData

NO_ROLL = "(no roll)"
EARLIER_SHOWN = 3  # Turns shown folded above the current one (D-069 (2)).
# In this order.
MOMENTS = (("level_up", "level"), ("crossed", "tier"), ("class_chosen", "class"), ("oath_sworn", "oath"))


def _lines(text: str) -> list[str]:
    return [line for line in text.split("\n") if line.strip()]


def earlier_turns(rows: list[tuple[int, str, str]]) -> list[dict[str, Any]]:
    """The turns before the newest, oldest first. `rows` holds up to 4 (turn, said, prose), newest last.
    A bracketed input is the narrator's direction, not the player's words, so it shows as nothing said."""
    return [
        {"turn": turn, "said": "" if said.startswith("[") else said, "prose": _lines(prose)}
        for turn, said, prose in rows[:-1][-EARLIER_SHOWN:]
    ]


def _in_fight(events: list[tuple[str, dict[str, Any]]], at: int, fight_on: bool) -> bool:
    """Whether a fight was on at the event `at` of a turn that ends with one on or not (`fight_on`)."""
    turns = ("fight_started", "fight_ended")
    if before := [t for t, _ in events[:at] if t in turns]:
        return before[-1] == "fight_started"
    after = next((t for t, _ in events[at + 1 :] if t in turns), None)
    return fight_on if after is None else after == "fight_ended"


def roll_moment(events: list[tuple[str, dict[str, Any]]], fight_on: bool) -> dict[str, Any] | None:
    """The turn's first check at Hard or harder that is no fight move, for the page's result card (D-069 (2)).
    It shows the odds and the outcome, never the roll (D-080 (18)). A fight move's check is followed by its
    `exchange_ended`, or by the second move it leaves, before any other check, and gets no card: the move
    list already showed its odds.
    A Fair Wager reroll's outcome is the one that binds (D-059). `in_fight` keeps the card above the scene;
    any other stands below it, also when the roll started a fight (D-237)."""
    rerolls = {p.get("check_id"): p for t, p in events if t == "check_rerolled"}
    for i, (type_, payload) in enumerate(events):
        if type_ != "check_resolved" or payload.get("difficulty") == "routine" or payload.get("automatic"):
            continue
        ends = ("exchange_ended", "extra_move_granted")
        after = [t for t, _ in events[i + 1 :] if t in ("check_resolved", *ends)]
        if after and after[0] in ends:
            continue
        final = rerolls.get(payload.get("check_id"), payload)
        outcome = str(final["outcome"]).replace("_", " ") + (
            " + complication" if final.get("complication") else ""
        )
        return {
            "label": f"{str(payload['difficulty']).capitalize()} {str(payload['stat']).capitalize()} check",
            "chance": odds_words(shown_chance(int(payload["chance"]), int(payload.get("second_adds", 0)))),
            "result": outcome,
            "rerolled": "yes" if final is not payload else "",
            "in_fight": _in_fight(events, i, fight_on),
        }
    return None


def _marked(narration: str, state: GameState) -> list[tuple[str, int, Action]]:
    """Each mark in the scene with the number and the approach it was printed for. Where the narrator wrote
    a "(no roll)" of its own, nobody can tell which are the engine's, so only the odds count."""
    marks = ODDS_MARK.findall(narration)
    ideas = [(n, state.suggested[n - 1]) for n in state.odds_shown]
    if [m == NO_ROLL for m in marks] != [a.check is None for _, a in ideas]:
        marks = [m for m in marks if m != NO_ROLL]
        ideas = [(n, a) for n, a in ideas if a.check is not None]
    return [(m, n, a) for m, (n, a) in zip(marks, ideas, strict=True)] if len(marks) == len(ideas) else []


def shown_odds(narration: str, state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The approaches marked in a scene, in order, each with what it would roll now and why (D-188). `n` is
    the number that `session begin --option` takes; one that is no longer open has none (D-240).

    Empty when the scene's marks are not the ones its `odds_shown` event recorded: an engine-written turn
    keeps the older suggestions, and an older save has no such event.
    """
    rows: list[dict[str, Any]] = []
    for mark, n, action in _marked(narration, state):
        if action.check is None:
            free = {"n": n, "mark": mark[1:-1], "label": action.label, "text": "No roll needed"}
            rows.append({**free, "for": "", "against": ""})
            continue
        row: dict[str, Any] = {
            "mark": mark[1:-1],
            "label": action.label,
            "text": "No longer open to you",
            "for": "",
            "against": "",
        }
        try:
            why = reasons(state, data, action.check)
            row |= {
                "n": n,
                "text": preview_text(state, data, action.check),
                "for": why.for_you,
                "against": why.against,
            }
        except (Rejected, ValueError):
            pass  # Something since the scene closed it: a skill used up, or a person gone.
        rows.append(row)
    return rows


def left_off_card(left: LeftOff, last_said: str) -> dict[str, Any]:
    """Where you left off (D-164): what was going on and who was there (D-242), the player's last move and who
    waits on them. A bracketed input is the narrator's direction, so it shows as no move; a thread's own
    choice is dropped when it is that move."""
    last = "" if last_said.startswith("[") else last_said.strip()
    return {
        "now": left.now,
        "here": [{"name": p.name, "role": p.role} for p in left.here],
        "last": last,
        "waiting": [
            {"who": w.who, "why": w.why, "when": w.when, "after": "" if w.after == last else w.after}
            for w in left.waiting
        ],
        "more": left.more,
    }


def big_moment(events: list[tuple[str, dict[str, Any]]], trial: bool = False) -> str | None:
    """`level`, `tier`, `class` or `oath` when the turn holds a level-up, a Crossing, a class choice or a
    sworn Oath (in that order), so the page shows its card below the scene, and below a story's end (D-240).
    With a `trial` that ended, its level or Tier gets no second card: the Trial's own says it (D-223)."""
    kinds = {t for t, _ in events} - ({"level_up", "crossed"} if trial else set())
    return next((name for event, name in MOMENTS if event in kinds), None)


def story_so_far(summaries: list[Summary], owed: list[tuple[int, int]]) -> dict[str, Any]:
    """The Journal's Story so far card (D-086 (5)): every chapter, then the scenes after the last chapter,
    in story order, read from the save with no cap (the narrator's own copy is capped, `budget.chronicle`).
    A chapter stands for the scenes it covers. `owed` is the closed scenes with no summary yet."""
    chapters = sorted((s for s in summaries if s.level == "chapter"), key=lambda s: s.span_start)
    done = chapters[-1].span_end if chapters else 0
    scenes = sorted(
        (s for s in summaries if s.level == "scene" and s.span_start > done), key=lambda s: s.span_start
    )
    entries = [
        {"label": f"Chapter {n} · {_turns(c).lower()}", "text": _untagged(c)}
        for n, c in enumerate(chapters, 1)
    ] + [{"label": _turns(s), "text": _untagged(s)} for s in scenes]
    waiting = ""
    if owed:
        start, end = owed[0][0], owed[-1][1]
        waiting = f"Turns {start} to {end} are not written up yet; the narrator does it in a coming turn."
    return {"entries": entries, "waiting": waiting}


def _turns(summary: Summary) -> str:
    if summary.span_start == summary.span_end:
        return f"Turn {summary.span_start}"
    return f"Turns {summary.span_start} to {summary.span_end}"


def _untagged(summary: Summary) -> str:
    """The engine's template starts "Turns A to B: "; the card's label already says it."""
    prefix = f"Turns {summary.span_start} to {summary.span_end}: "
    if not summary.text.startswith(prefix):
        return summary.text
    rest = summary.text.removeprefix(prefix)
    return rest[:1].upper() + rest[1:]
