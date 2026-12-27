"""What skills cost, and what a fight turn gives back (MF18.S1, D-256).

Every price in mana or stamina doubled on 2026-12-27, and a pool gives nothing back in a turn that spends from
it. The data holds the new numbers. A fight that a save was in the middle of ends under the old ones: until
the character has been told of the change, which waits until no fight is on, `old` is true in a fight.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData

_OLD_REGEN = 5  # Percent of each pool, every exchange, whatever was spent.
TEXT = (
    "Skills now cost twice as much mana or stamina: a Common skill 10, not 5, an Uncommon one 16, not 8, "
    "and a Rare one 24, not 12. In a fight you get {percent} % of your mana back in a turn in which you "
    "spend none of it, and nothing in a turn in which you do. Before, you got {before} % back every turn. "
    "Stamina works the same way. Any mana or stamina that a skill's own text names has doubled too, paid or "
    "given back."
)


def old(state: GameState) -> bool:
    return state.old_prices and state.fight is not None


def now(state: GameState, price: int) -> int:
    """A price in mana or stamina from the data, as it is in this fight."""
    return price // 2 if old(state) else price


def tell(sim: Simulation) -> None:
    """The news, once, between fights; the new prices hold from then on."""
    if due(sim.state):
        text = TEXT.format(percent=sim.rules.data.combat.pool_regen_percent, before=_OLD_REGEN)
        sim.emit("prices_changed", {"text": text})


def due(state: GameState) -> bool:
    return state.old_prices and state.fight is None


def back_percent(state: GameState, data: GameData, pool: str) -> int:
    """What the exchange that ends gives back of a pool, in percent of its maximum."""
    if state.exhausted:  # Backlash (magic S4).
        return 0
    if old(state):
        return _OLD_REGEN
    paid = state.fight is not None and state.fight.paid.get(pool, 0) > 0
    return 0 if paid else data.combat.pool_regen_percent
