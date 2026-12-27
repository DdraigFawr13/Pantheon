"""Rerolls of one part of a new character: the Talents alone, or the affinities alone (D-246).

A Talent hand is drawn as creation draws the first offer, from the character's own seed (ENG-03), so no odds
change. When the affinities are rolled again the Talents on offer stay, but for one that would do nothing with
the new affinities.
"""

from __future__ import annotations

from collections.abc import Collection

from pantheon.engine import talent_draw
from pantheon.engine.rng import RngStreams, reroll_seeds
from pantheon.engine.state import GameState
from pantheon.engine.talents import first_offer, stale
from pantheon.engine.timeline import Simulation
from pantheon.engine.unique import parts
from pantheon.world.schemas import GameData


def talent_hands(
    sheet: GameState, data: GameData, seed: int, count: int, had: Collection[str] = ()
) -> list[list[str]]:
    """The offers "Reroll Talents" goes through after the character's own. `sheet` is the character as
    creation left it, so a pick made since then changes none of them."""
    if data.talents is None or sheet.talents or not sheet.talent_offers or stale(sheet):
        return []
    seeds = reroll_seeds(seed, count, "talents")
    return [first_offer(sheet, data, RngStreams.from_seed(s), had) for s in seeds]


def keep_talents(sheet: GameState, data: GameData, hands: list[list[str]]) -> list[list[str]]:
    """These offers as the character on `sheet` can have them. A Talent that would do nothing for it gives way
    to one of its own offer: a Rare one for a Rare one, and one of another kind of rule, if it can."""
    if parts.dealt(sheet, data):  # Made of the affinities: with others, the character's own offer (D-261).
        whole = [all(parts.fits(sheet, data, t) for t in hand) for hand in hands]
        return [hand if ok else [*sheet.talent_offers] for hand, ok in zip(hands, whole, strict=True)]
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
