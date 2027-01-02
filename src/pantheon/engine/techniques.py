"""One more trick for a few skills, by itself, once they have grown twice and the character is of Tier 2
(D-268 and D-270; brought in by MF21.S7e, D-309).

Which skills, and their names, texts and numbers, are `techniques` of `world/data/skill_growth.yaml`. What
each does is in the skill's own rule (`engine/own/`), which asks here whether it is on.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData, Technique


def of(data: GameData, skill_id: str) -> Technique | None:
    table = data.skill_growth
    return next((t for t in table.techniques if t.skill == skill_id), None) if table is not None else None


def ready(state: GameState, data: GameData, skill_id: str) -> Technique | None:
    """The skill's trick if it is on. Growths for good count; what Rewrite It lends does not."""
    found, grown = of(data, skill_id), state.skill_growth.get(skill_id)
    table = data.skill_growth
    if found is None or grown is None or table is None or skill_id not in state.skills:
        return None
    on = state.tier >= table.last_from_tier and len(grown.ways) >= table.technique_after
    return found if on else None


def text(found: Technique) -> str:
    return f"{found.name}: {found.text.format(**found.params)}"


def card_line(state: GameState, data: GameData, skill_id: str) -> list[str]:
    """What the skill's card says of it, also before it is on."""
    found, table = of(data, skill_id), data.skill_growth
    if found is None or table is None:
        return []
    if ready(state, data, skill_id) is not None:
        return [text(found)]
    times = {1: "once", 2: "twice"}.get(table.technique_after, f"{table.technique_after} times")
    return [f"From Tier {table.last_from_tier}, once it has grown {times}, it also has {text(found)}"]
