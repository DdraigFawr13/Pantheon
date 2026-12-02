"""What the narrator remembers (M3, D-086): the Story so far and the lore and dossiers this turn needs.

`layers` is the one function both play paths call for layers 4 and 5 (architecture section 4): the API
loop through `take_turn`, and the session brief. Each trims it with `budget.fit` before the call (S3). It
reads only the save and the public canon.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.memory import budget, lore
from pantheon.memory.budget import Memory
from pantheon.storage.db import Database
from pantheon.world.loader import World

__all__ = ["Memory", "context", "layers"]


def layers(state: GameState, world: World, db: Database, tid: str, player_input: str) -> Memory:
    """Layers 4 and 5 in parts: the Story so far, the core digests, then lore and dossiers by FTS5 rank.

    A secret released in the open scene (after the last scene summary) leads the retrieved part (D-094)."""
    summaries = db.summaries(tid)
    story = budget.chronicle_kept(summaries)
    last = db.recent_turns(tid, 1)
    last_scene = last[-1][1] if last else ""
    scenes_done = max((s.span_end for s in summaries if s.level == "scene"), default=0)
    fresh = [
        str(e["payload"]["id"])
        for e in db.events(tid)
        if e["type"] == "secret_released" and int(e["turn"]) > scenes_done
    ]
    digests, found = lore.index_for(world).retrieve_parts(
        state, summaries, player_input, last_scene, skip=budget.story_text(story), fresh=fresh
    )
    return Memory(story, digests, found)


def context(state: GameState, world: World, db: Database, tid: str, player_input: str) -> str:
    """Layers 4 and 5 as the latest message carries them, untrimmed."""
    return layers(state, world, db, tid, player_input).text()
