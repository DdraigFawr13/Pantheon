"""Rerolls of one part of a new character: the Talents alone, or the affinities alone (D-246).

A Talent hand is drawn as creation draws the first offer, from the character's own seed (ENG-03), so no odds
change. A unique Talent is made of the affinities, so each roll of those has hands of its own (D-261). Where
none are dealt, the Talents on offer stay, but for one that would do nothing with the new affinities.
"""

from __future__ import annotations

from collections.abc import Collection

from pantheon.engine import talent_draw
from pantheon.engine.rng import RngStreams, reroll_seeds
from pantheon.engine.state import GameState
from pantheon.engine.talents import first_offer, stale
from pantheon.engine.timeline import Simulation
from pantheon.engine.unique.kept import KIND
from pantheon.world.schemas import GameData


def talent_hands(
    sheet: GameState, data: GameData, seed: int, count: int, had: Collection[str] = ()
) -> list[list[str]]:
    """The offers "Reroll Talents" goes through after the character's own. `sheet` is the character as
    creation left it, so a pick made since then changes none of them."""
    if data.talents is None or sheet.talents or not sheet.talent_offers or stale(sheet):
        return []
    dice = [RngStreams.from_seed(s) for s in reroll_seeds(seed, count, "talents")]
    if not any(t.startswith(f"{KIND}_") for t in sheet.talent_offers):
        # Made before there were unique ones: as they were dealt.
        return [talent_draw.draw(sheet, data, rng, swap=False) for rng in dice]
    return [first_offer(sheet, data, rng, had) for rng in dice]


def hands_of(
    sheet: GameState, data: GameData, seed: int, count: int, had: Collection[str]
) -> list[list[str]]:
    """The offer of a character as creation leaves it, and then its rerolls."""
    return [[*sheet.talent_offers], *talent_hands(sheet, data, seed, count, had)]


def keep_talents(sheet: GameState, data: GameData, hands: list[list[str]]) -> list[list[str]]:
    """These offers as the character on `sheet` can have them. A Talent that would do nothing for it gives way
    to one of its own offer: a Rare one for a Rare one, and one of another kind of rule, if it can."""
    fits = talent_draw.workable(sheet, data)
    kind = {t.id: t.kind for t in (data.talents.talents if data.talents is not None else ())}
    found = []
    for hand in hands:
        kept = [t for t in hand if t in fits]
        spare = [t for t in sheet.talent_offers if t not in kept]
        now = []
        for talent in hand:
            if talent not in fits and spare:
                rare, kinds = talent_draw.rare_count(data, [talent]), {kind[t] for t in kept}
                talent = min(
                    spare, key=lambda t: (talent_draw.rare_count(data, [t]) != rare, kind[t] in kinds)
                )
                spare.remove(talent)
                kept.append(talent)
            now.append(talent)
        found.append(now)
    return found


def offer(sim: Simulation, hand: list[str]) -> None:
    """Put this hand on offer in place of the one there."""
    if hand != sim.state.talent_offers:
        sim.emit("talent_offered", {"options": hand, "draw": talent_draw.DRAW})
