"""The unique Talent itself: which one a character holds, the three that are dealt at the start, and its gift
(docs/specs/unique-talents.md, D-261). Its id names its parts: `unique_kind_seed_flame1`.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from itertools import product
from typing import Any

from pantheon.engine import affinity, talent_draw, talent_limits
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.talents_held import Held, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.unique.kept import CHANGE, EMBERS, KIND
from pantheon.world.schemas import GameData, Skill, UniqueTalents

CASTS = ("bolt", "strike", "bind", "sense", "mend")  # The forms that can go off by themselves,
GUARDS = ("ward", "guard", "wall")  # and those that stop attacks when they do.
_HEALS = ("drain", "regrow", "overheal")  # Signature kinds that give HP back.
_OFFER = 3


def held(state: GameState, data: GameData) -> Held | None:
    """The character's unique Talent, while it is at work."""
    return one(state, data, KIND)


def says_only(state: GameState, data: GameData, says: Collection[str]) -> bool:
    """Whether the player says something about this Talent and about no other."""
    talent = held(state, data)
    return talent is not None and {*says} == {talent.id}


def common(state: GameState, data: GameData) -> list[Skill]:
    """The Common skills of the character's affinities that they never learned (Memory)."""
    from pantheon.engine import rare_field  # It reads rules that read this package.

    mine = set(affinity.awake(state) if affinity.on(state) else state.affinities)
    return [
        s
        for s in rare_field.wishable(state, data)
        if s.rarity == "common" and s.affinities and mine >= {*s.affinities} and s.id not in state.skills
    ]


# What works for a character ---------------------------------------------------------------------------------


def _priced(skills: Sequence[Skill], *pools: str) -> list[Skill]:
    return [s for s in skills if s.pool in (pools or ("mana", "stamina"))]


def _heals(data: GameData, skill: Skill) -> bool:
    rows = [data.effect_of(e) for e in skill.effects]
    return skill.form == "mend" or any(r is not None and r.kind in _HEALS for r in rows)


def _marks(data: GameData, skills: Sequence[Skill]) -> int:
    return sum(talent_draw.leaves_condition(data, s) for s in skills)


# What a part needs of the character's skills to do anything; the others need nothing.
_NEEDS: dict[str, Callable[[GameData, Sequence[Skill]], bool]] = {
    **dict.fromkeys(("practised", "inventive", "flowing"), lambda _, skills: bool(_priced(skills))),
    **dict.fromkeys(
        ("costly", "called", "feigned", "empty"), lambda _, skills: bool(_priced(skills, "mana"))
    ),
    **dict.fromkeys(
        ("firm", "fading", "festering", "current"), lambda data, skills: _marks(data, skills) > 0
    ),
    **dict.fromkeys(("kind", "thorns"), lambda data, skills: any(_heals(data, s) for s in skills)),
    **dict.fromkeys(("renewed", "hourglass"), lambda _, skills: any(s.cooldown for s in skills)),
    "layered": lambda data, skills: _marks(data, skills) > 1,
    "seed": lambda _, skills: any(s.form in (*CASTS, *GUARDS) for s in skills),
    "keepsake": lambda _, skills: bool(_priced(skills)),
    "bargain": lambda _, skills: bool(_priced(skills, "mana")),
    "reflection": lambda _, skills: any(s.form in ("bolt", "strike") for s in skills),
    "blaze": lambda _, skills: len(skills) > 1,
    "formula": lambda _, skills: len(_priced(skills)) > 1 and any(s.form in CASTS for s in _priced(skills)),
}


def suits(data: GameData, part: str, skills: Sequence[Skill] | None) -> bool:
    """Whether this moment or change can do anything with these skills; None: nobody can say yet."""
    needs = _NEEDS.get(part)
    return skills is None or needs is None or needs(data, skills)


# The deal ---------------------------------------------------------------------------------------------------


def _table(data: GameData) -> UniqueTalents:
    if data.unique_talents is None:
        raise Rejected("this world has no unique Talents")
    return data.unique_talents


def pairs(table: UniqueTalents, affinities: Collection[str], half: bool = False) -> list[tuple[str, str]]:
    """Every moment and change that may be dealt together to a character of these affinities. They come from
    two of them, if there are two. `half`: one of these affinities and one of any other."""
    own = frozenset(affinities)
    mine = sorted(table.affinities if half else own)
    closed = {*table.taken, *table.never}
    return [
        (m.id, c.id)
        for one_, two in product(mine, mine)
        if (len({one_, two} & own) == 1 if half else one_ != two or len(mine) == 1)
        for m, c in product(table.affinities[one_].moments, table.affinities[two].changes)
        if f"{m.id} {c.id}" not in closed
    ]


def _gifts(table: UniqueTalents, pair: tuple[str, str], affinities: Collection[str]) -> list[str]:
    """The gifts that go with it: from a third affinity, or with fewer from any of the character's."""
    from_, to = table.moments[pair[0]][0], table.changes[pair[1]][0]
    rest = sorted({*affinities} - {from_, to}) or sorted({from_, to})
    return [f"{a}{n}" for a in rest for n in (1, 2)]


def _all(
    table: UniqueTalents, affinities: Collection[str], gifts: Collection[str], half: bool = False
) -> list[str]:
    return [
        f"{KIND}_{pair[0]}_{pair[1]}_{gift}"
        for pair in pairs(table, affinities, half)
        for gift in _gifts(table, pair, gifts)
    ]


def _split(talent_id: str) -> tuple[str, str]:
    _, moment, change, _ = talent_id.split("_")
    return moment, change


def deal(
    affinities: Collection[str],
    data: GameData,
    rng: RngStreams,
    had: Collection[str] = (),
    skills: Sequence[Skill] | None = None,
) -> list[str]:
    """Three Talents to choose from, with three different moments and changes while there are some. None that
    an earlier character `had` is dealt again. When a character's own parts run out, a gift of any other
    affinity makes new Talents, then a moment or a change of any other, and then any parts do."""
    table = _table(data)
    mine = [a for a in affinities if a in table.affinities]
    every = list(table.affinities)
    if not mine:
        mine = every
    had = frozenset(had)
    picks: list[str] = []
    pools = ((mine, mine, False), (mine, every, False), (mine, every, True), (every, every, False))
    for useful, (of, gifts, half) in product((True, False), pools):
        if len(picks) == _OFFER:
            break
        pool = _all(table, of, gifts, half)
        if useful:
            works = {p: suits(data, p, skills) for p in (*table.moments, *table.changes)}
            pool = [t for t in pool if all(works[p] for p in _split(t))]
        for apart in (True, False):  # First those that share no part with one that is picked.
            while len(picks) < _OFFER and (left := _left(pool, had, picks, apart)):
                picks.append(left[rng.roll("unique", len(left)) - 1])
    return picks


def fits(state: GameState, data: GameData, talent_id: str) -> bool:
    """Whether a Talent on offer is made of parts of the character's own affinities, and works for them. One
    part is enough for a character whose own make fewer than three pairs."""
    table = _table(data)
    moment, change = _split(talent_id)
    skills = talent_draw.in_reach(state, data)
    own = {*_own(state)}
    mine = {table.moments[moment][0], table.changes[change][0]} & own
    whole = mine == {table.moments[moment][0], table.changes[change][0]}
    works = [p for p in pairs(table, own) if all(suits(data, x, skills) for x in p)]
    return (
        (whole or (bool(mine) and len(works) < _OFFER))
        and suits(data, moment, skills)
        and suits(data, change, skills)
    )


def _left(pool: Sequence[str], had: Collection[str], picks: Sequence[str], apart: bool) -> list[str]:
    """Those of the pool that nobody had and that are not picked; `apart`: that share no part with a pick."""
    used = {part for t in picks if apart for part in _split(t)}
    return [t for t in pool if t not in had and t not in picks and used.isdisjoint(_split(t))]


def dealt(state: GameState, data: GameData) -> bool:
    """Whether a character's first Talent is a unique one. Off until MF18.S11e."""
    return data.unique_talents is not None and data.unique_talents.dealt and not state.talents


def _own(state: GameState) -> list[str]:
    return sorted(affinity.awake(state) if affinity.on(state) else state.affinities)


def offer(state: GameState, data: GameData, rng: RngStreams, had: Collection[str]) -> list[str]:
    """The three for this character, who has just been made."""
    return deal(_own(state), data, rng, had, talent_draw.in_reach(state, data))


def now(state: GameState, data: GameData, talent: Held) -> str:
    """What it has ready for the next fight, after its rule on the sheet."""
    if talent.kind != KIND or state.fight is not None:
        return ""
    said, kept = [], talent.own.kept
    if change := kept.get(CHANGE):
        said.append(
            f"{_table(data).changes[str(change)][1].name} waits for the next fight, until a full rest"
        )
    if embers := kept.get(EMBERS):
        said.append(f"you hold {embers} {'ember' if embers == 1 else 'embers'}")
    return f" Now: {'; '.join(said)}." if said else ""


# The gift ---------------------------------------------------------------------------------------------------


def gift_text(data: GameData, talent: Held) -> str:
    return str(_table(data).gift(str(talent.params["gift"])))


def gift_ready(state: GameState, talent: Held) -> bool:
    return talent.own.spent_on != state.day


def check_gift(state: GameState, data: GameData) -> Held:
    """The Talent whose gift can be used now, or Rejected."""
    talent = held(state, data)
    if talent is None:
        raise Rejected("the character has no gift")
    if state.fight is not None:
        raise Rejected("the gift works outside a fight")
    if not gift_ready(state, talent):
        raise Rejected("the gift has been used today; it can be used again tomorrow")
    return talent


def use_gift(sim: Simulation) -> dict[str, Any]:
    """The gift is used: it always works, and the narrator tells what comes of it."""
    talent = check_gift(sim.state, sim.rules.data)
    text = gift_text(sim.rules.data, talent)
    sim.emit("unique_gift_used", {"talent": talent.id, "name": talent.label, "text": text})
    talent_limits.spend(sim, talent)
    return {"outcome": "success", "gift": True, "summary": f"{talent.label}: the character can {text}."}
