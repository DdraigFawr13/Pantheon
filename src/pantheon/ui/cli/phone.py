"""What the phone page (the Table page, D-069) adds to the screen doc: earlier turns, a roll moment and
the big moment that gets a card below the scene. Plain data from committed turns and events; the page decides
nothing."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pantheon.engine import offers, talents
from pantheon.engine.calendar import day_and_month
from pantheon.engine.checks import MINUS, NO_ROLL, STARTS_FIGHT, face
from pantheon.engine.leftoff import LeftOff, deadlines, left_off
from pantheon.engine.preview import Modifier, modifier, preview_text
from pantheon.engine.state import Action, GameState
from pantheon.engine.talent_days import toll_held
from pantheon.engine.timeline import Rejected
from pantheon.engine.tools import first_spell
from pantheon.narrator.notices import ODDS_MARK
from pantheon.storage.db import Summary
from pantheon.world.schemas import GameData

_FREE = (f"({NO_ROLL})", f"({STARTS_FIGHT})")  # The marks with no modifier.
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
    """The turn's first check that is no fight move, for the page's result card (D-069 (2)): the die, the
    modifier, what was needed and the outcome. Every such roll has one, or its card would mean "hard". A
    fight move's check is followed by its `exchange_ended`, or by the second move it leaves, before any other
    check, and gets no card: the move list already showed its modifier.
    A Fair Wager reroll's outcome is the one that binds (D-059). `in_fight` keeps the card above the scene;
    any other stands below it, also when the roll started a fight (D-237)."""
    rerolls = {p.get("check_id"): p for t, p in events if t == "check_rerolled"}
    for i, (type_, payload) in enumerate(events):
        if type_ != "check_resolved" or payload.get("automatic") or payload.get("modifier") is None:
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
            "label": f"{str(payload['stat']).capitalize()} check",
            "chance": _rolled(payload, final),
            "result": outcome,
            "rerolled": "yes" if final is not payload and final.get("roll") is not None else "",
            **({"paid": "yes"} if final.get("toll") else {}),
            "in_fight": _in_fight(events, i, fight_on),
        }
    return None


def toll_spent(state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]) -> str:
    """Why a failed roll outside a fight didn't ask about paying, for a character who can (MF11.S13)."""
    held = toll_held(state, data)
    used = held is not None and not talents.day_left(state, held)
    if held is None or not used or any(t == "check_rerolled" and p.get("toll") for t, p in events):
        return ""
    return f"{held.label} is used up for today. You can use it again tomorrow."


def _rolled(payload: dict[str, Any], final: dict[str, Any]) -> str:
    """The sum in words, from the roll that binds: "You rolled 14, plus your 3 = 17. You needed 13." A
    success bought with a Talent had no second roll, so the first one's sum stands."""
    p = final if final.get("roll") is not None and final.get("modifier") is not None else payload
    die, mine = face(int(p["roll"])), int(p["modifier"])
    how = f"minus {-mine}" if mine < 0 else f"plus your {mine}"
    total = die + mine
    return f"You rolled {die}, {how} = {MINUS if total < 0 else ''}{abs(total)}. You needed {p['needed']}."


OPENS = "The fight starts, with no roll first. Then you choose your first move from its menu."
CLOSED = "No longer open to you"


def _marked(narration: str, state: GameState) -> list[tuple[str, int, Action]]:
    """Each mark in the scene with the number and the approach it was printed for. Where the narrator wrote
    a "(no roll)" of its own, nobody can tell which are the engine's, so only the modifiers count."""
    marks = ODDS_MARK.findall(narration)
    ideas = [(n, state.suggested[n - 1]) for n in state.odds_shown]
    if [m in _FREE for m in marks] != [offers.unrolled(state, n) for n, _ in ideas]:
        marks = [m for m in marks if m not in _FREE]
        ideas = [(n, a) for n, a in ideas if not offers.unrolled(state, n)]
    return [(m, n, a) for m, (n, a) in zip(marks, ideas, strict=True)] if len(marks) == len(ideas) else []


def shown_odds(narration: str, state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The approaches marked in a scene, in order, each with the modifier it would roll with now and its parts
    (D-259). `n` is the number that `session begin --option` takes; one that is no longer open has none.

    Empty when the scene's marks are not the ones its `odds_shown` event recorded: an engine-written turn
    keeps the older suggestions, and an older save has no such event.
    """
    rows: list[dict[str, Any]] = []
    if state.fight is not None:  # Its menu has the moves (D-312).
        return rows
    for mark, n, action in _marked(narration, state):
        if action.check is None:
            text = OPENS if action.opens_fight else "No roll needed"
            free: dict[str, Any] = {"n": n, "mark": mark[1:-1], "label": action.label}
            if spell := first_spell(state, data, action):
                text = f"{text.rstrip('.')}. {spell}"
            elif spell is None:  # What it casts can't be cast now, as its path was swapped out (MF22.S17).
                del free["n"]
                text = CLOSED
            rows.append({**free, "text": text, "sum": "", "parts": [], "says": []})
            continue
        row: dict[str, Any] = {
            "mark": mark[1:-1],
            "label": action.label,
            "text": CLOSED,
            "sum": "",
            "parts": [],
            "says": [],
        }
        try:
            text = preview_text(state, data, action.check, asks=False)
            row |= {"n": n, "text": text, **modifier_rows(modifier(state, data, action.check))}
        except (Rejected, ValueError):
            pass  # Something since the scene closed it: a skill used up, or a person gone.
        rows.append(row)
    return rows


def modifier_rows(mine: Modifier) -> dict[str, Any]:
    """The modifier as every card of the page draws it: the sum, its parts, and what else decides."""
    return {"sum": mine.sum, "parts": [list(p) for p in mine.parts], "says": mine.says}


def deadline_rows(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The Journal's Deadlines card (MF21.S7c, D-309): each thing with its last day and the days left."""
    rows = []
    for due in deadlines(state, data):
        days = due.day - state.day
        left = "today" if days == 0 else "tomorrow" if days == 1 else f"in {days} days"
        rows.append({"text": due.text, "date": day_and_month(due.day), "left": left, "soon": days <= 2})
    return rows


def story_page(db_path: Path) -> str:
    """The page that tells this run's story, kept beside the save (`scripts/saves.sh`); empty without one."""
    kept = db_path.with_name("story.url")
    link = kept.read_text(encoding="utf-8").strip() if kept.exists() else ""
    return link if re.fullmatch(r"https://claude\.ai/(code/)?artifact/[A-Za-z0-9-]+", link) else ""


def undated(state: GameState, data: GameData) -> dict[str, Any]:
    """What waits without a last day, for the Journal: the rest stands in its Deadlines card."""
    listed = [d.hook for d in deadlines(state, data)]
    card = left_off_card(left_off(state, data, without=listed), "")
    return {"waiting": card["waiting"], "more": card["more"]}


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
