"""Who turns up in a fight, by the character's level (D-240): fights stay dangerous through who comes, never
through bigger numbers.

The groups are data. `turns_up` in `world/data/combat.yaml` is for the story's fights: the narrator picks who
comes, and this is its advice. `rifts.fights` in `world/data/jobs.yaml` is for small rifts, which the engine
deals.
"""

from __future__ import annotations

from collections.abc import Mapping

from pantheon.engine import affinity
from pantheon.engine.state import GameState
from pantheon.world.schemas import FoeGroup, GameData

UP = "_up"


def from_level[Row](table: Mapping[int, Row], level: int) -> Row:
    """The row that holds at this level: each holds from its own level to the next row's."""
    return table[max(first for first in table if first <= level)]


def foes_in(group: FoeGroup, tier: int) -> list[tuple[str, int, int]]:
    """Each threat in the group with its tier and how many of it come, for a character or rift of `tier`."""
    return [(role.removesuffix(UP), tier + role.endswith(UP), count) for role, count in group.items()]


def words_of(group: FoeGroup, tier: int) -> str:
    """Who comes, such as "1 Tier 2 standard with 2 Tier 1 minion"."""
    return " with ".join(f"{count} Tier {up} {threat}" for threat, up, count in foes_in(group, tier))


def early(state: GameState) -> bool:
    """The first affinity fights, before the level-four encounter groups begin."""
    return affinity.on(state) and 1 <= state.level <= 3 and state.rift is None and not state.in_trial


def paired(state: GameState) -> bool:
    """Two ordinary peers, without a special encounter, companion or established tactic."""
    fight = state.fight
    if not fight or len(fight.foes) != 2 or not early(state):
        return False
    if fight.ally or fight.trial or fight.tracked or fight.ambush:
        return False
    if {f.threat for f in fight.foes} != {"standard", "minion"}:
        return False
    return all(
        f.tier == state.tier
        and not (f.kind or f.creature or f.grudge or f.own_foe or f.was or f.before or f.extra or f.ours)
        for f in fight.foes
    )


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's advice on who comes when the story brings a fight. A rift has its own foes."""
    table = data.combat.turns_up
    elsewhere = state.fight is not None or state.rift is not None or state.in_trial
    if early(state) and not elsewhere:
        return [
            "For a fresh fight the story hasn't fixed, vary a lone standard with a pair of minions, "
            "or a standard and a minion for a hard fight. Use the character's Tier. Give each a clear "
            "aim, show a feature the player can use, and leave a way to avoid the fight. Only if the "
            "foe shows guard, let the player see the heavy blow it sets up. Keep established foes."
        ]
    if elsewhere or not table or state.level < min(table):
        return []
    sizes = from_level(table, state.level)
    if not sizes:
        return []
    said = "; ".join(
        f"about {s.share} are {s.size} ({', or '.join(words_of(g, state.tier) for g in s.groups)})"
        for s in sizes
    )
    return [
        f"Who turns up when the story starts a fight at Level {state.level} (start_fight): of ten fights, "
        f"{said}. Bring the whole group: a foe that stands alone is easily kept from striking at all. Choose "
        "what fits the place and the people, change it from fight to fight, and never name a threat or a "
        "Tier in prose. A foe that canon, a job, a rift, a grudge or the story has already set "
        "keeps its own Tier and threat."
    ]
