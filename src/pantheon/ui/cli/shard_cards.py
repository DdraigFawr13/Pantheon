"""The page's list of held shards, where a fragment says what it is for (D-232)."""

from __future__ import annotations

from typing import Any

from pantheon.engine.progression import fragments_needed
from pantheon.engine.state import GameState, Shard
from pantheon.ui.cli.app import shard_label
from pantheon.world.schemas import GameData


def rows(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """One row for shards that are alike, in the order they were found."""
    alike: dict[str, list[Shard]] = {}
    for shard in state.shards:
        alike.setdefault(f"{shard_label(shard, data)} ({shard.rarity})", []).append(shard)
    return [
        {
            "name": name + (f", {len(held)} of them" if len(held) > 1 else ""),
            **({"about": _fragment(state, data, held[0])} if held[0].fragment else {}),
        }
        for name, held in alike.items()
    ]


def _fragment(state: GameState, data: GameData, one: Shard) -> str:
    """What `progression.fuse_fragments` makes of it. Fragments of any rarity count together there."""
    needed, element = fragments_needed(state, data), data.affinities.label(one.target)
    have = sum(s.fragment and (s.kind, s.target) == (one.kind, one.target) for s in state.shards)
    makes = (
        f"a {element} skill shard. It teaches you a {element} skill that you pick, or raises its rank"
        if one.kind == "skill"
        else f"a {element} affinity shard, which raises your {element} affinity"
    )
    then = "You have enough. Write that you fuse them" if have >= needed else f"You have {have}"
    return f"{needed} of these make {makes}. {then}."
