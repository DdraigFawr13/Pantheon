"""The unique Talent itself: which one a character holds, the three that are dealt at the start, and its gift
(docs/specs/unique-talents.md, D-261). Its id names its parts: `unique_kind_seed_flame1`.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from itertools import product
from typing import Any

from pantheon.engine import affinity, talent_draw
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, HeldTalent
from pantheon.engine.talents_held import Held, every, of_their_own, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.unique.kept import CHANGE, EMBERS, KIND
from pantheon.world.lookup import once_for
from pantheon.world.schemas import GameData, Skill, Talent, UniqueTalents

CASTS = ("bolt", "strike", "bind", "sense", "mend")  # The forms that can go off by themselves,
GUARDS = ("ward", "guard", "wall")  # and those that stop attacks when they do.
_HEALS = ("drain", "regrow", "overheal")  # Signature kinds that give HP back.
_OFFER = 3


def held(state: GameState, data: GameData) -> Held | None:
    """The character's unique Talent, while it is at work."""
    return one(state, data, KIND)


def giver(state: GameState, data: GameData) -> Held | None:
    """The Talent whose gift the character can use: a unique one, or a Legendary with a gift of the mix. A
    Legendary that is silent keeps its gift, which is no part of its terms."""
    return next(
        (t for t in every(state, data) if (t.own.gift or t.kind == KIND) and t.row.pair is None),
        None,
    )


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


@once_for
def _pairs_kept(table: UniqueTalents) -> dict[tuple[frozenset[str], bool], list[tuple[str, str]]]:
    return {}


def _pairs(table: UniqueTalents, of: Collection[str], half: bool) -> list[tuple[str, str]]:
    """`pairs`, kept for the next deal: a character's rerolls all ask for the same ones. Only to be read."""
    kept, key = _pairs_kept(table), (frozenset(of), half)
    if key not in kept:
        if len(kept) >= 64:
            kept.clear()
        kept[key] = pairs(table, of, half)
    return kept[key]


@once_for
def _works(data: GameData, *skills: Skill) -> dict[str, bool]:
    """For each moment and change, whether it can do anything with these skills. Only to be read."""
    table = _table(data)
    return {p: suits(data, p, skills) for p in (*table.moments, *table.changes)}


def _gifts(table: UniqueTalents, pair: tuple[str, str], affinities: Collection[str]) -> list[str]:
    """The gifts that go with it: from a third affinity, or with fewer from any of the character's."""
    from_, to = table.moments[pair[0]][0], table.changes[pair[1]][0]
    rest = sorted({*affinities} - {from_, to}) or sorted({from_, to})
    return [f"{a}{n}" for a in rest for n in (1, 2)]


def deal(
    affinities: Collection[str],
    data: GameData,
    rng: RngStreams,
    had: Collection[str] = (),
    skills: Sequence[Skill] | None = None,
) -> list[str]:
    """Three Talents to choose from, with three different moments, changes and gifts: two that share a
    moment or a change come only when nothing else is left of the character's own. None that an earlier
    character `had` is dealt again. When a character's own parts run out, a gift of any other affinity makes
    new Talents, then a moment or a change of any other, and then any parts do."""
    table = _table(data)
    mine = [a for a in affinities if a in table.affinities]
    all_ = list(table.affinities)
    if not mine:
        mine = all_
    had = frozenset(had)
    picks: list[str] = []
    theirs = ((mine, mine, False), (mine, all_, False), (mine, mine, True), (mine, all_, True))
    works = _works(data, *skills) if skills is not None else None  # None: nobody can say yet, so all may.
    steps = [*product(("apart", "new", "any"), theirs), *product(("apart", "any"), [(all_, all_, False)])]
    for useful, (differs, (of, gifts, half)) in product((True, False), steps):
        if len(picks) == _OFFER:
            break
        open_ = [
            p for p in _pairs(table, of, half) if not useful or works is None or (works[p[0]] and works[p[1]])
        ]
        while len(picks) < _OFFER:
            left = _left(table, open_, gifts, picks, differs)
            given = {t.rsplit("_", 1)[1] for t in picks}
            if not had.issuperset(fresh := [t for t in left if t.rsplit("_", 1)[1] not in given]):
                left = fresh
            if had.issuperset(left):
                break
            place = rng.roll("unique", len(left)) - 1
            # Past those that are gone, so one that somebody else picks later changes no other deal.
            picks.append(next(t for t in (*left[place:], *left[:place]) if t not in had))
    return picks


def _left(
    table: UniqueTalents,
    open_: Sequence[tuple[str, str]],
    gifts: Collection[str],
    picks: Sequence[str],
    differs: str,
) -> list[str]:
    """The Talents of these pairs that are not picked; `apart`: that share no part with a pick; `new`: that
    differ from each in more than the gift."""
    made = [tuple(t.split("_")[1:3]) for t in picks]
    used = {part for pair in made for part in pair} if differs == "apart" else set()
    rows = [p for p in open_ if used.isdisjoint(p) and (differs == "any" or p not in made)]
    found = [f"{KIND}_{m}_{c}_{gift}" for m, c in rows for gift in _gifts(table, (m, c), gifts)]
    return [t for t in found if t not in picks]


def on(data: GameData) -> bool:
    return data.unique_talents is not None and data.unique_talents.dealt


def dealt(state: GameState, data: GameData) -> bool:
    """Whether a character's first Talent is a unique one."""
    return on(data) and not state.talents


def due(state: GameState, data: GameData) -> bool:
    """Whether a character in play is owed the three to choose from: they chose their Talent before there were
    unique ones, and it is no Legendary."""
    return on(data) and state.created and bool(state.talents) and not of_their_own(state, data)


def _own(state: GameState) -> list[str]:
    return sorted(affinity.awake(state) if affinity.on(state) else state.affinities)


def offer(
    state: GameState, data: GameData, rng: RngStreams, had: Collection[str], legend: bool | None = None
) -> list[str]:
    """The three for this character. By a chance of its own the last is a Legendary instead, which `legend`
    may settle beforehand (D-207)."""
    three = deal(_own(state), data, rng, had, talent_draw.in_reach(state, data))
    if data.talents is None:
        return three
    if legend is None:
        legend = talent_draw.legend_due(state, data, rng)
    if legend and (known := talent_draw.legends(state, data, had)):
        three[-1:] = [known[rng.roll("legend", len(known)) - 1].id]
    return three


# A Legendary's gift -----------------------------------------------------------------------------------------


def legend_gift(state: GameState, data: GameData, row: Talent) -> str | None:
    """The gift this Legendary brings to this character, one of their own affinities'. It is settled by the
    two alone, so the card on offer can name it."""
    if row.rarity != talent_draw.LEGENDARY or not on(data) or data.talents is None:
        return None
    table = _table(data)
    gifts = [f"{a}{n}" for a in _own(state) if a in table.affinities for n in (1, 2)]
    rows = [t.id for t in data.talents.talents if t.rarity == talent_draw.LEGENDARY]
    return gifts[rows.index(row.id) % len(gifts)] if gifts and row.id in rows else None


def gift_due(state: GameState, data: GameData) -> tuple[HeldTalent, str] | None:
    """A Legendary held that has no gift yet, and the one it brings."""
    if not on(data) or not state.created or state.fight is not None:
        return None
    for own in state.talents:
        row = data.talent_of(own.id)
        if row is not None and own.gift is None and (gift := legend_gift(state, data, row)):
            return own, gift
    return None


def give(sim: Simulation) -> None:
    """The Legendary's gift, once: as it is picked, or for a character in play between two turns."""
    state, data = sim.state, sim.rules.data
    if found := gift_due(state, data):
        own, gift = found
        row = data.talent_of(own.id)
        assert row is not None
        said = {"name": own.name or row.name, "gift": gift, "text": _table(data).gift(gift)}
        sim.emit("talent_gift_given", {"talent": own.id, **said})


def now(state: GameState, data: GameData, talent: Held) -> str:
    """What it has ready for the next fight, after its rule on the sheet."""
    if talent.kind != KIND or state.fight is not None:
        return ""
    if talent.row.pair:
        left = talent.own.formula_until - state.minutes
        return f" Ready again outside combat in {left} min." if left > 0 else " Ready outside combat."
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
    return str(_table(data).gift(talent.own.gift or str(talent.params["gift"])))


def gift_ready(state: GameState, talent: Held) -> bool:
    return talent.own.gift_on != state.day


def check_gift(state: GameState, data: GameData) -> Held:
    """The Talent whose gift can be used now, or Rejected."""
    talent = giver(state, data)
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
    return {"outcome": "success", "gift": True, "summary": f"{talent.label}: the character can {text}."}
