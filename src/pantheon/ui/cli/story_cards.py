"""What the player reads of a written story: in the Journal, and on the card at its end (MF11.S3, D-236).

Only the keys R18 names (`docs/specs/written-stories.md`) reach these: a story's name and offer, a truth's
`shown`, a way's `after`, a foe's `won` and `lost`, an ending's `shown` and `place`. Nothing says how many
truths are left.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import stories, story_where
from pantheon.engine.state import GameState
from pantheon.world.schemas import Arc, GameData


def under_way(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The first row of the Journal's Threads: what was asked, and what the character has found out."""
    closing = state.story_closing  # Its last step has closed, and the next scene tells the end (MF11.S5a).
    held = state.story.id if state.story is not None else closing
    arc = data.arc_of(held) if held is not None else None
    if arc is None:
        return None
    return _row(arc, state.story.truths if state.story is not None else state.stories[arc.id].truths)


def apart(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The row after it: a story between two of its meetings (MF11.S8, D-263), and where it goes on."""
    run = state.story_apart
    arc = data.arc_of(run.id) if run is not None else None
    if arc is None or run is None:
        return None
    return {**_row(arc, run.truths), "offer": f"{arc.offer} {story_where.line(state, data)}"}


def _row(arc: Arc, truths: list[str]) -> dict[str, Any]:
    shown = {t.id: t.shown for t in arc.truths}
    return {"name": arc.name, "offer": arc.offer, "truths": [shown[t] for t in truths if t in shown]}


def past(state: GameState, data: GameData) -> list[dict[str, str]]:
    """The stories that are over, the newest first. One that an old save had lived out has no ending to
    tell, so it is left out, and one whose end no scene has told yet still stands under Threads."""
    rows = []
    for story, was in sorted(state.stories.items(), key=lambda s: -s[1].turn):
        arc, ending = data.arc_of(story), stories.ending_of(data, story, was.ending)
        if arc is not None and was.result == "left":
            rows.append({"name": arc.name, "line": f"You let {arc.name} go."})
        elif arc is not None and ending is not None and was.paid:
            rows.append({"name": arc.name, "line": ending.shown})
    return rows


def end_card(
    state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]
) -> dict[str, Any] | None:
    """The card below a story's last scene: what the player did, what came of it, what it paid and what
    changed. A story let go has a short one (MF11.S12). None when these events hold neither."""
    paid = next((p for t, p in events if t == "story_paid"), None)
    if paid is None:
        return _let_go(state, data, events)
    arc, ending = data.arc_of(paid["story"]), stories.ending_of(data, paid["story"], paid["ending"])
    if arc is None or ending is None:
        return None
    return {
        "label": "Story over",
        "name": arc.name,
        "after": stories.done_lines(state, arc),
        "shown": ending.shown,
        "facts": [["You get", _pay(paid, data)], [stories.place_name(data, ending), ending.place.text]],
    }


def _let_go(
    state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]
) -> dict[str, Any] | None:
    gone = next((p for t, p in events if t == "story_ended" and p["left"]), None)
    arc = data.arc_of(gone["story"]) if gone is not None else None
    if arc is None:
        return None
    return {
        "label": "Story let go",
        "name": arc.name,
        "after": stories.done_lines(state, arc),
        "shown": "You let it go. It goes on without you, and it will not ask for you again.",
        "facts": [["You keep", "all that you earned on the way"]],
    }


def _pay(paid: dict[str, Any], data: GameData) -> str:
    got = [f"{paid['xp']:,} XP"]
    if item := data.item_of(paid["item"] or ""):
        name = item.name[:1].lower() + item.name[1:]
        got.append(f"{'an' if name[0] in 'aeiou' else 'a'} {name}")
    if title := next((t for t in data.titles if t.id == paid["title"]), None):
        got.append(f"the title {title.name}")
    return " and ".join(filter(None, [", ".join(got[:-1]), got[-1]]))


def end_lines(state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]) -> list[str]:
    """The same card as plain lines, for `pantheon play`."""
    card = end_card(state, data, events)
    if card is None:
        return []
    facts = [f"{name}: {text}" for name, text in card["facts"]]
    return [f"{card['label']}: {card['name']}", *(f"- {did}" for did in card["after"]), card["shown"], *facts]
