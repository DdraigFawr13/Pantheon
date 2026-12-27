"""Feats, which levels bring, and how one grows (MF18.S11b, D-261, docs/specs/unique-talents.md).

A feat is a Talent row that a level brought: every one held but the first, which is the character's Talent.
Levels 3 and 9 bring one more to pick, and at Level 6 one that is held grows in one of its two ways. The
unique Talent never does. A character from before the unique ones (MF18.S11e) is offered theirs here too, and
the Talent they had is a feat from then on, which no level brought and which can grow. The levels are in
`world/data/talent_growth.yaml`. What is owed is counted from the level and from what has been taken. Either
choice waits as long as the player likes. When both are open the new feat comes first, so that it can be the
one that grows.

A game begun under the older levels (D-257: one more at 3, 6 and 9, growth at 4 and 7) is told, once. What the
levels up to then brought is still owed, and the levels after it follow the new table.

What a way does stands where its kind's own rule is: `Held.way`, and `talent_ways` for what the player says.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from pantheon.engine import talent_draw, talents, talents_on_talents
from pantheon.engine.state import GameState
from pantheon.engine.talents_held import every, of_id
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.lookup import once
from pantheon.world.schemas import (
    OUTSIDE_KINDS,
    GameData,
    Talent,
    TalentGrowth,
    TalentLevels,
    TalentPair,
    TalentWay,
)

WAYS = (1, 2)
TEXT = (
    "Levels bring feats now, and less often: a new one at {many} 3 and 9, and one of them grows at {one} 6. "
    "You keep all you have, and all you still have to choose. What your levels brought before is called a "
    "feat now."
)


class Growth(NamedTuple):
    """One way a Talent may grow now, as an option of the choice."""

    talent: Talent
    number: int
    way: TalentWay
    held: bool = True  # False: the Talent is still on offer, and must be picked first.

    @property
    def id(self) -> str:
        return f"{self.talent.id}:{self.number}"


# What is owed -----------------------------------------------------------------------------------------------


def _passed(state: GameState, levels: Sequence[int]) -> int:
    """How many of these levels the character has reached; the Unwritten's Renown steps count as levels."""
    return sum(state.steps >= level for level in levels)


def told_due(state: GameState) -> bool:
    return state.old_feats


def tell(sim: Simulation) -> None:
    """The news, once. A level this fight still brings comes after it, by the new table."""
    state = sim.state
    if told_due(state):
        many, one = ("Renown", "Renown") if state.unwritten else ("Levels", "Level")
        text = TEXT.format(many=many, one=one)
        if held := every(state, sim.rules.data):
            text += f" {held[0].label} is still your Talent."
        sim.emit("feats_told", {"text": text, "steps": state.steps})


def levels_of(state: GameState, table: TalentGrowth) -> TalentLevels:
    """The levels that bring this character a feat, and those at which one grows."""
    told = state.steps if state.old_feats else state.feats_from

    def both(old: Sequence[int], new: Sequence[int]) -> tuple[int, ...]:
        return (*(n for n in old if n <= told), *(n for n in new if n > told))

    return TalentLevels(
        offers=both(table.before.offers, table.offers), grows=both(table.before.grows, table.grows)
    )


def talents_owed(state: GameState, data: GameData) -> int:
    """The feats the levels have brought, less those taken. Nobody without a first
    Talent, or with a swap still open, is owed another."""
    table = data.talent_growth
    if table is None or not state.talents:
        return 0
    brought = sum(not feat.start for feat in state.talents[1:])
    return max(0, _passed(state, levels_of(state, table).offers) - brought)


def growths_owed(state: GameState, data: GameData) -> int:
    table = data.talent_growth
    if table is None:
        return 0
    return max(0, _passed(state, levels_of(state, table).grows) - sum(len(t.ways) for t in state.talents))


def feat_due(state: GameState, data: GameData) -> bool:
    """Whether a feat's offer is to be drawn now: one offer at a time, and never in a fight."""
    return _quiet(state, data) and talents_owed(state, data) > 0 and bool(talent_draw.eligible(state, data))


def _quiet(state: GameState, data: GameData) -> bool:
    return state.fight is None and not state.talent_offers and not talents.swap_due(state, data)


def offer_due(state: GameState, data: GameData) -> bool:
    """The same for whatever `offer` brings: a feat, a unique Talent for a character in play, or a gift."""
    from pantheon.engine.unique import parts  # It reads rules that read this module.

    own = _quiet(state, data) and parts.due(state, data)
    return own or feat_due(state, data) or parts.gift_due(state, data) is not None


def offer(sim: Simulation) -> None:
    """A feat that is owed comes before the unique Talent, so a feat's offer that the page has shown and no
    save holds yet is dealt the same again."""
    from pantheon.engine.unique import parts

    state, data = sim.state, sim.rules.data
    parts.give(sim)
    if feat_due(state, data):
        talents.offer_talents(sim, adds=True)
    elif _quiet(state, data) and parts.due(state, data):
        talents.offer_own(sim)


# The three of an offer --------------------------------------------------------------------------------------


@once
def _by_kind(pairs: tuple[TalentPair, ...]) -> dict[str, dict[str, str]]:
    """Each kind's partners, with why they work together."""
    found: dict[str, dict[str, str]] = {}
    for pair in pairs:
        one, other = pair.of
        found.setdefault(one, {})[other] = pair.why
        found.setdefault(other, {})[one] = pair.why
    return found


def partner(state: GameState, data: GameData, chosen: Talent) -> tuple[str, str] | None:
    """The first held Talent this one works with, by what it is called, and why."""
    if data.talent_growth is None:
        return None
    known = _by_kind(data.talent_growth.pairs).get(chosen.rule_key, {})
    found = next(((t.label, known[k]) for t in every(state, data) if (k := t.row.rule_key) in known), None)
    if found is None and chosen.kind in talents_on_talents.KINDS:
        goes = talents_on_talents.goes_with(state, data, chosen)
        return (goes.label, talents_on_talents.WHY[chosen.kind]) if goes is not None else None
    return found


def draw(sim: Simulation) -> list[str]:
    """Three Talents that fit, none held and none Legendary: one for fights, one for outside them, and one
    that works with a Talent already held. A slot that nothing fits takes any that is left (D-257)."""
    state, data = sim.state, sim.rules.data
    pool, picks, kinds = talent_draw.eligible(state, data), [], set()
    slots = (
        lambda t: t.kind not in OUTSIDE_KINDS,
        lambda t: t.kind in OUTSIDE_KINDS,
        lambda t: partner(state, data, t) is not None,
    )
    # The third is drawn first, so that the other two never take its only candidate.
    for place in (2, 0, 1):
        slot = [t for t in pool if slots[place](t)] or pool
        slot = [t for t in slot if t.rule_key not in kinds] or slot
        if not slot:
            break
        pick = slot[sim.rng.roll("world", len(slot)) - 1]
        picks.append((place, pick.id))
        pool = [t for t in pool if t is not pick]
        kinds.add(pick.rule_key)
    return [talent_id for _, talent_id in sorted(picks)]


# How one grows ----------------------------------------------------------------------------------------------


def ways_of(data: GameData, row: Talent) -> tuple[TalentWay, ...]:
    """The two ways a Talent grows; none for a Legendary."""
    if data.talent_growth is None or row.rarity == talent_draw.LEGENDARY:
        return ()
    return data.talent_growth.ways.get(row.rule_key, ())


def _open(data: GameData, row: Talent, taken: Sequence[int], held: bool) -> list[Growth]:
    return [
        Growth(row, n, way, held)
        for n, way in enumerate(ways_of(data, row), 1)
        if way.built and n not in taken and _does_something(row, n)
    ]


def _does_something(row: Talent, number: int) -> bool:
    """Not a second affinity that counts as the first already (`both_ways`): the way would be empty."""
    return not (row.rule_key == "second_element" and number == 1 and row.params.get("both_ways"))


def growths(state: GameState, data: GameData) -> list[Growth]:
    """The choice of a way to grow, while one is owed: every way that is built and not taken, of each Talent
    held, then of those on the open offer for one more. Nothing is open in a fight."""
    if state.fight is not None or not growths_owed(state, data):
        return []
    mine = {t.id for t in state.talents}  # Never one that is only borrowed.
    found = [g for t in every(state, data) if t.id in mine for g in _open(data, t.row, t.own.ways, True)]
    if state.talent_adds and not state.talent_first:
        offered = [t for o in state.talent_offers if (t := data.talent_of(o)) is not None]
        found += [g for t in offered for g in _open(data, t, (), False)]
    return found


def choose(sim: Simulation, choice: str) -> None:
    """A player command: `<talent id>:<1 or 2>`, for good."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None:
        raise Rejected("a feat grows between fights")
    if not growths_owed(state, data):
        raise Rejected("no feat is waiting to grow")
    found = {g.id: g for g in growths(state, data)}
    wanted = found.get(choice.strip().lower())
    if wanted is None:
        raise Rejected(f"choose one of {', '.join(found) or 'none: nothing held can grow yet'}")
    if not wanted.held:
        raise Rejected(f"pick {wanted.talent.name} first, and then it can grow")
    talents.grow(sim, wanted.talent.id, wanted.number)


def taken(state: GameState, data: GameData, talent_id: str) -> list[str]:
    """The rule of each way a held Talent has grown in, in the order it took them."""
    held = of_id(state, data, talent_id)
    if held is None:
        return []
    ways = ways_of(data, held.row)
    return [ways[n - 1].text for n in held.own.ways if n <= len(ways)]
