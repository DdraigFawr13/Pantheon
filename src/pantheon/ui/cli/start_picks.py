"""The starting skill picks of a new character, all on one page (MF17.S2, D-252).

The page shows every pick at once and sends them together. It also gets the starting skills of each reroll
ahead (`starts`), so a roll the player likes is taken in the same message as the picks.
"""

from __future__ import annotations

import base64
import gzip
import json
from collections.abc import Sequence
from typing import Any

from pantheon.engine.progression import open_offer, start_deals
from pantheon.engine.state import GameState
from pantheon.engine.traits import known_skills
from pantheon.ui.cli import glossary
from pantheon.ui.cli.app import skill_offer_title
from pantheon.ui.cli.cards import shown_in
from pantheon.ui.cli.skill_cards import offer_text
from pantheon.world.schemas import GameData

PAGE_BYTES = 250_000  # Assumed: the page's store takes a document of at most 256 KiB, so this leaves room.
TALENT_HANDS = (21, 11, 7, 4, 1)  # How many hands of Talents each roll may bring: the most that has room.


def one_by_one(state: GameState, begun: bool) -> list[GameState]:
    """The state as each open skill offer meets it, in order. Every offer of a new character can be answered
    at once, as each is of its own affinity; any other waits until the one before it is answered."""
    if begun or not state.one_start:
        return [state] if state.skill_offers else []
    offers = state.skill_offers
    return [state.model_copy(update={"skill_offers": offers[place:]}) for place in range(len(offers))]


def option(state: GameState, data: GameData, skill_id: str) -> dict[str, Any]:
    """A skill as a pick shows it."""
    skill = known_skills(state, data)[skill_id]
    row = {"id": skill_id, "name": skill.name, "detail": skill.rarity.capitalize()}
    return row | offer_text(state, data, skill_id)


def unpicked(state: GameState, events: Sequence[dict[str, Any]]) -> bool:
    """Whether a new character on the affinity rules still has every pick open: only then does each roll ahead
    need the same picks as the one it replaces."""
    picked = any(e["type"] == "skill_gained" and e["payload"].get("from_offer") for e in events)
    return state.one_start and state.needs_profession and bool(state.talent_offers) and not picked


def cards(made: Sequence[tuple[int, GameState]], data: GameData) -> dict[str, dict[str, Any]]:
    """Every starting skill these rolls could bring, once."""
    found: dict[str, dict[str, Any]] = {}
    for seed, state in made:
        for _, view, hands in _hands(seed, state, data):
            for skill_id in (s for hand in hands for s in hand if s not in found):
                found[skill_id] = option(view, data, skill_id)
    return found


def with_starts(
    screen: dict[str, Any],
    own: tuple[int, GameState],
    ahead: Sequence[tuple[int, GameState]],
    data: GameData,
    talents: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The screen with `starts`: the skill picks of each roll ahead and their cards, packed. Its own rerolled
    hands past the first pick then name their skills only, as the cards are in there. `talents` are those of
    each roll (`remake.talent_rolls`), which go along, with fewer rerolls where all have no room. Where even
    that has none, the screen stays as it was, and a roll is taken on its own, with its picks after it."""
    listed = cards([own, *ahead], data)
    rows = [
        [{"title": title, "hands": hands} for title, _, hands in _hands(seed, state, data)]
        for seed, state in ahead
    ]
    groups = [
        {**g, "more": [[o["id"] for o in hand] for hand in g["more"]]} if "slot" in g and "more" in g else g
        for g in screen["choice_groups"]
    ]
    for count in TALENT_HANDS if talents else (0,):
        cut = fewer(talents, count) if talents else None
        marked = glossary.meanings(own[1], data, shown_in([listed, cut or {}]))
        starts = packed({"cards": listed, "rows": rows, "words": marked, "talents": cut})
        found = {**screen, "choice_groups": groups, "starts": starts}
        if len(page_text(found).encode()) <= PAGE_BYTES:
            return found
    return screen


def fewer(talents: dict[str, Any], count: int) -> dict[str, Any]:
    """The first `count` hands of Talents of each roll, with their cards."""
    rows = [hands[:count] for hands in talents["rows"]]
    named = dict.fromkeys(key for hands in rows for hand in hands for key in hand)
    return {"rows": rows, "cards": {key: talents["cards"][key] for key in named}}


def with_lessons_packed(screen: dict[str, Any], state: GameState, data: GameData) -> dict[str, Any]:
    """The screen with its lessons for sale packed (MF17.S3): they were up to 74,000 of its characters, and
    the page unpacks them when the player opens one of the lists. Marked words that only they use go along."""
    lessons = screen["lessons"]
    if not lessons or not lessons["groups"]:
        return screen
    marked = glossary.meanings(state, data, shown_in(lessons))
    extra = {k: v for k, v in marked.items() if k not in screen["words"]}
    names = [{"affinity": g["affinity"], "count": len(g["skills"])} for g in lessons["groups"]]
    held = packed({"groups": lessons["groups"], "words": extra})
    return {**screen, "lessons": {"says": lessons["says"], "groups": names, **held}}


def packed(whole: dict[str, Any]) -> dict[str, str]:
    return {"gzip": base64.b64encode(gzip.compress(page_text(whole).encode(), mtime=0)).decode()}


def unpacked(found: dict[str, Any]) -> dict[str, Any]:
    """What `packed` packed. The page does the same."""
    whole: dict[str, Any] = json.loads(gzip.decompress(base64.b64decode(found["gzip"])))
    return whole


def page_text(shown: dict[str, Any]) -> str:
    """The page's data as it is sent: its store has a limit, so no byte goes to layout."""
    return json.dumps(shown, ensure_ascii=False, separators=(",", ":"))


def _hands(seed: int, state: GameState, data: GameData) -> list[tuple[str, GameState, list[list[str]]]]:
    views = one_by_one(state, begun=False)
    return [
        (
            skill_offer_title(view, data) + (f" ({n} of {len(views)})" if len(views) > 1 else ""),
            view,
            [open_offer(view), *start_deals(view, data, seed)],
        )
        for n, view in enumerate(views, 1)
    ]
