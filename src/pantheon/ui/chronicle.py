"""`pantheon chronicle`: a timeline's story so far, read from the save, as Markdown or a page.

The chronicle is a reading of the save, never a source of numbers (GAME-03): every Ledger line
comes from a recorded event through the same `ledger_lines` the game shows, and the prose is the
narration the engine accepted. The Markdown form matches the `docs/playtests/` write-ups; the phone page,
which opens with the novel, is `chronicle_page.py`.
"""

from __future__ import annotations

import html
import io
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from rich.console import Console
from rich.text import Text

from pantheon.engine import own_story, written
from pantheon.engine.calendar import date_of, format_date
from pantheon.engine.checks import face, signed
from pantheon.engine.leftoff import dated
from pantheon.engine.loot import format_cp
from pantheon.engine.state import WON, GameState
from pantheon.storage.db import Database
from pantheon.ui.cli.app import ledger_lines, sheet
from pantheon.world.loader import World

_NOTICE = "***"


@dataclass(frozen=True)
class Entry:
    """One committed turn: what the player said, what the narrator wrote, what the engine decided."""

    turn: int
    player_input: str
    narration: str
    ledger: list[str] = field(default_factory=list)
    is_fallback: bool = False
    taken_back: bool = False  # Undone by the player's Talent (D-207).


@dataclass(frozen=True)
class Chronicle:
    timeline: str
    name: str
    subtitle: str
    prologue: list[str]
    entries: list[Entry]
    open_threads: list[str]
    settled_threads: list[str]
    sheet: str
    tally: list[tuple[str, str]] = field(default_factory=list)


def plain(markup: str) -> str:
    """A Ledger line without its Rich markup."""
    return Text.from_markup(markup).plain


def sheet_text(state: GameState, world: World) -> str:
    """The character sheet as plain text."""
    console = Console(file=io.StringIO(), width=72, record=True, force_terminal=False)
    console.print(sheet(state, world))
    return console.export_text().rstrip()


def build(db: Database, world: World, timeline_id: str) -> Chronicle:
    """Read one timeline's turns, events and final state into a chronicle."""
    assert world.data is not None
    state = db.load_state(timeline_id)
    by_turn: dict[int, list[str]] = defaultdict(list)
    events = db.events(timeline_id)
    for event in events:
        by_turn[event["turn"]].extend(
            plain(line)
            for line in ledger_lines([(event["type"], event["payload"])], world.data, explain=False)
        )
    entries = [
        Entry(t.turn, t.player_input, t.narration, by_turn.get(t.turn, []), t.is_fallback, t.taken_back)
        for t in db.turns(timeline_id)
    ]
    return Chronicle(
        timeline=timeline_id[:8],
        name=state.name or "An unwritten character",
        subtitle=_subtitle(state, world),
        prologue=by_turn.get(0, []),
        entries=entries,
        open_threads=[dated(h) for h in state.hooks if h.shown and not h.resolved],
        settled_threads=[
            h.shown
            for h in state.hooks
            if h.shown and h.resolved and not (own_story.unfinished(state, h) or written.heard_only(state, h))
        ],
        sheet=sheet_text(state, world),
        tally=tally(events, len(entries)),
    )


def _best(check: dict[str, Any]) -> str:
    """A roll as the player reads it; one from before D-259 has no modifier."""
    stat = str(check["stat"]).capitalize()
    mine = f"{stat} {signed(int(check['modifier']))}" if check.get("modifier") is not None else stat
    return f"{face(int(check['roll']))} on the die, {mine}"


def tally(events: list[dict[str, Any]], turns: int) -> list[tuple[str, str]]:
    """The run in numbers, each one counted from recorded events (GAME-04)."""
    checks = [e["payload"] for e in events if e["type"] == "check_resolved"]
    rerolled = {e["payload"]["check_id"]: e["payload"] for e in events if e["type"] == "check_rerolled"}
    outcomes = Counter(  # A Fair Wager reroll's outcome replaces its check's (D-059).
        str(rerolled.get(c.get("check_id"), c)["outcome"]).replace("_", " ") for c in checks
    )
    xp = sum(int(e["payload"]["amount"]) for e in events if e["type"] == "xp_gained")
    hurt = sum(
        int(e["payload"]["amount"])
        for e in events
        if e["type"] == "effect_applied" and e["payload"]["kind"] == "damage"
    )
    fights = sum(1 for e in events if e["type"] == "fight_ended")
    won = sum(1 for e in events if e["type"] == "fight_ended" and e["payload"]["result"] in (*WON, "trial"))
    coin = sum(int(e["payload"]["delta_cp"]) for e in events if e["type"] == "currency_changed")
    rows = [("Turns", str(turns))]
    if checks:
        rolled = ", ".join(f"{n} {o}" for o, n in outcomes.most_common())
        rows.append(("Checks", f"{len(checks)} ({rolled})"))
        luckiest = min((c for c in checks if not c.get("automatic")), key=lambda c: c["roll"], default=None)
        if luckiest is not None:
            rows.append(("Best roll", _best(luckiest)))
    rows.append(("XP earned", str(xp)))
    if hurt:
        rows.append(("HP lost", str(hurt)))
    if fights:
        rows.append(("Fights", f"{fights}, {won} won"))
    if coin:
        rows.append(("Coin", f"{'+' if coin > 0 else '-'}{format_cp(abs(coin))}"))
    return rows


def _subtitle(state: GameState, world: World) -> str:
    assert world.data is not None
    parts: list[str] = []
    if state.class_id:
        current = world.data.class_of(state.class_id)
        parts.append(current.name if current else state.class_id)
    if state.profession:
        parts.append(state.profession.replace("_", " ").capitalize())
    oaths = {o.id: f"sworn to {o.god.replace('_', ' ').title()}" for o in world.data.oaths}
    parts.extend(oaths[o] for o in state.oaths if o in oaths)
    if state.level:
        parts.append(f"Tier {state.tier}, Level {state.level}")
    elif state.unwritten:
        parts.append(f"Unwritten, Tier {state.tier}, Renown {state.renown}")
    parts.append(format_date(date_of(state.day)))
    return " · ".join(parts)


def render_markdown(chronicle: Chronicle) -> str:
    """The `docs/playtests/` shape: a heading, the turns, then the threads and the sheet."""
    out = [
        f"# The chronicle of {chronicle.name}",
        "",
        f"{chronicle.subtitle} · timeline `{chronicle.timeline}`",
        "",
    ]
    if chronicle.prologue:
        out += ["## Before the first turn", ""] + [f"- {line}" for line in chronicle.prologue] + [""]
    out += ["## Turns", ""]
    for entry in chronicle.entries:
        marks = (" (fallback)" if entry.is_fallback else "") + (" (taken back)" if entry.taken_back else "")
        out += [f"### Turn {entry.turn}{marks}", ""]
        out += [f"**Player:** {entry.player_input}", "", entry.narration.strip(), ""]
        if entry.ledger:
            out += [f"- `▸ {line}`" for line in entry.ledger] + [""]
    out += ["## Threads", ""]
    out += [f"- Open: {t}" for t in chronicle.open_threads] + [
        f"- Settled: {t}" for t in chronicle.settled_threads
    ]
    out += ["", "## The tally", ""] + [f"- {k}: {v}" for k, v in chronicle.tally]
    out += ["", "## The Ledger now", "", "```", chronicle.sheet, "```", ""]
    return "\n".join(out)


def _paragraphs(narration: str) -> str:
    blocks = []
    for block in narration.strip().split("\n\n"):
        text = block.strip()
        if not text:
            continue
        if text.startswith(_NOTICE) and text.endswith(_NOTICE):
            blocks.append(f'<p class="notice">{html.escape(text.strip("*"))}</p>')
        else:
            blocks.append(f"<p>{html.escape(text).replace(chr(10), '<br>')}</p>")
    return "\n".join(blocks)
