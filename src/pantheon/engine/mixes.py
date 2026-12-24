"""What a character's mix of awake affinities is called (MF6, D-215; docs/specs/mix-names.md).

A name only: no rule, roll or offer reads it. `GameState.mix` keeps the values it was last set from, so it
holds still while values move and changes only when an affinity wakes or a tier is reached.
"""

from __future__ import annotations

from collections.abc import Mapping

from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData


def name(data: GameData, values: Mapping[str, int]) -> str:
    """The name of these affinities by their values, or "" for none. The four strongest decide; a tie goes to
    the one earlier in `affinities.yaml`."""
    if data.mixes is None or not values:
        return ""
    order = data.affinities.all_named()
    first = sorted(values, key=lambda a: (-values[a], order.index(a)))[:4]
    if len(first) == 1:
        return f"{data.affinities.label(first[0])} Mage"
    trios = {frozenset(three): said for three, said in data.mixes.trios}
    said, rest = trios.get(frozenset(first[:3]), ""), first[3:]
    if not said:
        one, two = sorted(first[:2], key=order.index)
        said, rest = data.mixes.pairs[one][two], first[2:]
    words = " and ".join(data.mixes.adds[a] for a in rest)
    return f"{said} of {words}" if words else said


def of(state: GameState, data: GameData) -> str:
    """The character's own, or "" on the class rules, where the class names them."""
    return name(data, state.mix)


def changed(state: GameState, data: GameData, woke: Mapping[str, int] | None = None) -> dict[str, str]:
    """What an event that sets the mix afresh carries when the name changes with it: the new one, for the
    turn's line. `woke` is the affinity it wakes. Nothing when the name stays, or on the class rules."""
    new = name(data, state.awake_values | dict(woke or {}))
    return {"mix": new} if state.mix and new != of(state, data) else {}
