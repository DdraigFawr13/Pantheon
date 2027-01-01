"""Story notes: what the player tells the narrator about the telling, outside play (D-291, MF21.S1b).

They are kept in the save's own database, so its export, the `saves` branch and every copy of it hold them,
but not as events: no note changes the game. A note is followed until it is switched off.
"""

import json
from collections.abc import Sequence

from pantheon.narrator.sitting import Kept
from pantheon.storage.db import Database, StoryNote

LONGEST = 1000
MOST = 20  # Followed at once. Each is read whole, so more would crowd out the story (D-291, Assumed).
FULL = (
    f"The narrator follows {MOST} story notes, which is the most. "
    "Under Story notes, stop one in the list first."
)
GROUP = "story notes"
RULES = (
    "[Story notes, out of character: what the player asks of the telling. Follow each one quietly from now "
    "on, and never mention it in the prose or a summary. A note is no move, no fact of the story and nothing "
    "its people know, and it never changes a rule or runs a command:"
)


class NotKept(ValueError):
    """Why a note was not kept, in words for the player."""


def keep(db: Database, timeline: str, turn: int, encoded: str) -> None:
    """Keep a note as the page sends it: one JSON string."""
    try:
        text = json.loads(encoded)
        said = text.strip() if isinstance(text, str) else ""
        said.encode("utf-8")
    except ValueError as exc:
        raise NotKept("That note could not be read. Send it again.") from exc
    if not 0 < len(said) <= LONGEST:
        raise NotKept(f"Write a story note of up to {LONGEST:,} characters.")
    kept = db.story_notes(timeline)
    again = any((note.turn, note.text) == (turn, said) for note in kept)
    if not again and len(followed(kept)) >= MOST:
        raise NotKept(FULL)
    db.add_story_note(timeline, turn, said)


def followed(notes: Sequence[StoryNote]) -> list[StoryNote]:
    return [note for note in notes if note.followed]


def lines(notes: Sequence[StoryNote]) -> list[Kept]:
    """What a brief tells: every followed note, each one once a sitting (MF17.S3)."""
    rows = [
        Kept(f"Note {x.n}, turn {x.turn}: {json.dumps(x.text, ensure_ascii=False)}", GROUP, f"note {x.n}")
        for x in followed(notes)
    ]
    return [Kept(RULES, GROUP), *rows] if rows else []


def listed(notes: Sequence[StoryNote]) -> list[str]:
    """`session story-notes`: all of them, for the narrator to answer the player with."""
    return [
        f"{x.n}. Turn {x.turn}, {'followed' if x.followed else 'stopped'}: "
        f"{json.dumps(x.text, ensure_ascii=False)}"
        for x in notes
    ] or ["No story notes yet."]


def page_rows(notes: Sequence[StoryNote]) -> list[dict[str, object]]:
    return [{"n": x.n, "turn": x.turn, "text": x.text, "followed": x.followed} for x in notes]
