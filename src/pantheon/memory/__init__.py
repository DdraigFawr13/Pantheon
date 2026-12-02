"""What the narrator remembers (M3, D-086): the Story so far and the lore and dossiers this turn needs.

`context` is the one function both play paths call for layers 4 and 5 (architecture section 4): the API
loop through `assemble`, and the session brief. It reads only the save and the public canon.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.memory import budget, lore
from pantheon.storage.db import Database
from pantheon.world.loader import World


def context(state: GameState, world: World, db: Database, tid: str, player_input: str) -> str:
    """Layers 4 and 5 for the latest message: the Story so far, then lore and dossiers retrieved by FTS5."""
    summaries = db.summaries(tid)
    story = budget.chronicle(summaries)
    last = db.recent_turns(tid, 1)
    last_scene = last[-1][1] if last else ""
    found = lore.index_for(world).retrieve(state, summaries, player_input, last_scene, skip=story)
    parts = [f"[Story so far:\n{story}]"] if story else []
    if found:
        parts.append(f"[Lore and dossiers for this turn:\n{found}]")
    return "\n".join(parts)
