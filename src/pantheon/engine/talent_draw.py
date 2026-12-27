"""Which Talents an offer may hold, and the draw itself (docs/specs/talents-rework.md, D-197).

An offer is three Talents: one that works in fights, one that works outside them, and one of either sort. Each
must work with something the character holds or can pick now, so no offer holds a Talent that does nothing.
By a chance of its own, one of the three is a Legendary instead (docs/specs/legendary-talents.md, D-207).
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

from pantheon.engine import affinity, talents_on_talents
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.world.lookup import once, once_for
from pantheon.world.schemas import HOLDABLE, OUTSIDE_KINDS, Evolution, GameData, Skill, Talent

OFFER_SIZE = 3
DRAW = 2  # Raise it when the draw or the list changes enough that an offer nobody has picked from is redrawn.
WITH_LEGENDS = 2  # The first draw that could hold a Legendary (D-207).
LEGENDARY = "legendary"
_HITS = ("bolt", "strike")
_GUARDS = ("ward", "guard", "wall")
_NONE: frozenset[str] = frozenset()
_OWN_RULE = ("two_rivers", "master_day", "equal_strength", "beast_bond")  # Kinds `fits` asks more of.
_BINDS_FOE = ("condition", "spread", "tether")  # Signature kinds that put a condition on a foe.


def base_class(state: GameState, data: GameData) -> str | None:
    cls = data.class_of(state.class_id)
    return cls.from_class if isinstance(cls, Evolution) else state.class_id


def _tied_to(chosen: Talent, named: frozenset[str]) -> tuple[frozenset[str], frozenset[str]]:
    """The affinities a Talent is built on, and those it is tagged with."""
    built = frozenset(str(chosen.params[k]) for k in ("from", "target") if k in chosen.params)
    tied = chosen.params.get("affinities")
    return built & named, (frozenset(chosen.tags) | frozenset(tied if isinstance(tied, list) else ())) & named


@once_for
def _ties(
    rows: tuple[Talent, ...], basic: tuple[str, ...], rare: tuple[str, ...]
) -> dict[str, tuple[Talent, frozenset[str], frozenset[str]]]:
    """`_tied_to` for every Talent in the data, each with its row: an offer asks it of all of them."""
    named = frozenset(basic + rare)
    return {t.id: (t, *_tied_to(t, named)) for t in rows}


@once
def _offered(rows: tuple[Talent, ...]) -> tuple[Talent, ...]:
    return tuple(sorted((t for t in rows if t.offered), key=lambda t: t.id))


@once
def _places(rows: tuple[Skill, ...]) -> dict[str, int]:
    return {s.id: i for i, s in enumerate(rows)}


def fits(state: GameState, data: GameData, chosen: Talent) -> bool:
    """Whether a Talent can work for the character's affinities (D-080 (12)): one built on an affinity (a
    second element's `from`, a `target`) needs it; one tagged with affinities, or with `affinities` (D-156),
    needs one of them; one with no affinity fits anyone."""
    return (
        _fits_by_rule(state, data, chosen) if chosen.kind in _OWN_RULE else _suits(state, data, [chosen])[0]
    )


def _fits_by_rule(state: GameState, data: GameData, chosen: Talent) -> bool:
    if chosen.kind == "two_rivers":  # An attack of one that takes the other's mark (D-197).
        pair, skills = affinity.strongest(state), in_reach(state, data) or []
        marks = {a for c in data.conditions for a in c.applied_by}
        return any(
            s.form in _HITS and set(pair) & set(s.affinities) and marks & {*pair} - {*s.affinities}
            for s in skills
        )
    if chosen.kind == "master_day":  # A service trade has nothing to make or find.
        return state.profession is None or state.profession in data.crafts.trades
    if chosen.kind == "equal_strength":
        return affinity.evens_out(state)
    from pantheon.engine import legend_people  # Here: it reads rules that read the Talents.

    return legend_people.beast_fits(state, data)


def _suits(state: GameState, data: GameData, several: Sequence[Talent]) -> list[bool]:
    """For each of these, whether the character has the affinities it is tied to."""
    known = data.affinities
    ties = _ties(data.talents.talents if data.talents is not None else (), known.basic, known.rare)
    mine = {a for a, rank in state.affinities.items() if rank >= 1}
    found = []
    for chosen in several:
        row, needed, tagged = ties.get(chosen.id, (None, _NONE, _NONE))
        if row is not chosen:  # A changed copy of one, as a test or a tool may hold.
            needed, tagged = _tied_to(chosen, frozenset(known.all_named()))
        found.append(needed <= mine if needed else not tagged or not tagged.isdisjoint(mine))
    return found


def in_reach(state: GameState, data: GameData) -> list[Skill] | None:
    """The skills held and those on open offers; None while a class is still to choose, since nobody can say
    yet which skills it brings."""
    if state.class_id is None and not affinity.on(state) and not state.unwritten:
        return None
    ids = {*state.skills, *(s for offer in state.skill_offers for s in offer)}
    rows = data.skills_on(affinity.on(state))
    places = _places(rows)  # In the order of the rows, without reading all of them.
    known = sorted(places[i] for i in ids if i in places)
    return [rows[i] for i in known] + [s for i, s in state.invented.items() if i in ids]


def in_fights(data: GameData, skill: Skill) -> bool:
    rule = data.form_rule(skill.form)
    return rule is not None and rule.move != "none"


def leaves_condition(data: GameData, skill: Skill) -> bool:
    """Whether a clean use of the skill puts any condition on a foe."""
    if skill.form == "bind":
        return True
    if skill.form not in _HITS:
        return False
    if skill.effects:
        rows = [row for e in skill.effects if (row := data.effect_of(e)) is not None]
        return any(r.kind in _BINDS_FOE or (r.kind == "own" and r.params.get("condition")) for r in rows)
    return any(a in c.applied_by for c in data.conditions for a in skill.affinities)


def leaves(data: GameData, skill: Skill, condition: str) -> bool:
    """Whether a clean use of the skill puts this condition on a foe."""
    if skill.form == "bind" and condition == "held":  # Unless it sends the foe away instead (MP2.S9).
        return not any((r := data.effect_of(e)) is not None and r.kind == "away" for e in skill.effects)
    if skill.form not in (*_HITS, "bind"):
        return False
    if skill.effects:
        rows = [data.effect_of(e) for e in skill.effects]
        return any(r is not None and r.params.get("condition") == condition for r in rows)
    known = data.condition_of(condition)
    return skill.form in _HITS and known is not None and any(a in known.applied_by for a in skill.affinities)


def works(data: GameData, chosen: Talent, skills: list[Skill]) -> bool:
    """Whether any of these skills sets the Talent off; one that needs no skill always works."""
    p = chosen.params
    tied = p.get("affinities") or []
    assert isinstance(tied, list)

    def some(forms: tuple[str, ...] | list[str] | None = None, *, of: str | None = None) -> bool:
        return any(
            (forms is None or s.form in forms)
            and (not tied or any(a in tied for a in s.affinities))
            and (of is None or of in s.affinities)
            for s in skills
        )

    costed = [s for s in skills if s.pool is not None]
    match chosen.kind:
        case "price_swap":
            return any(s.pool == "mana" for s in skills)
        case "held_spell":
            return any(s.form in HOLDABLE and s.affinity for s in costed)
        case "discount" | "refund":
            return any(p["target"] in (s.form, *s.affinities) for s in costed)
        case "extra_target":
            return some(_strings(p["forms"]))
        case "rider":
            forms = _strings(p["forms"])
            return some(forms) or (
                "spell" in forms and any(s.affinity and in_fights(data, s) for s in skills)
            )
        case "second_element":
            return some(_HITS, of=str(p["from"]))
        case "purpose_bonus":
            purpose = data.purpose_of(str(p["purpose"]))
            return purpose is not None and any(purpose.serves(s) for s in skills)
        case "lingering":
            return any(leaves_condition(data, s) for s in skills)
        case "turncoat":
            return any(s.form in (*_HITS, "bind") for s in costed)
        case "first_cast_free":
            return any(in_fights(data, s) for s in costed)
        case "echo":
            return any(
                in_fights(data, s) and (not tied or any(a in tied for a in s.affinities)) for s in costed
            )
        case "pool_swap":
            return any(s.pool == "mana" for s in skills)
        case "momentum" | "windfall":
            return not tied or some(_HITS)
        case "riposte":
            return not tied or some(_GUARDS)
        case "once":
            if p["act"] == "trick":
                return some(("shape",))
            return p["act"] != "swap" or some((*_HITS, *_GUARDS))
        case "second_target":
            return any(s.form in _HITS for s in skills)
        case "push_luck":  # Something it would have to wait for.
            return any(s.cooldown and in_fights(data, s) for s in skills)
        case "make_weakness":
            return any(s.form in _HITS and s.affinity for s in skills)
        case "small_companion":
            from pantheon.engine import adapted_talents  # Here: it reads rules that read the Talents.

            return bool(adapted_talents.animal_skills(data, skills))
        case "jump":
            return any(leaves(data, s, str(p["condition"])) for s in skills)
        case "shade":
            return some(_HITS)
        case "skill_for_life":
            return any(in_fights(data, s) for s in skills)
        case "wild":
            return any(in_fights(data, s) and s.affinity for s in costed)
        case "cure":
            return some(("mend",))
    from pantheon.engine import new_talents, outside_feats  # Here: they read this module.

    return new_talents.works(data, chosen, skills) and outside_feats.works(chosen, skills)


def _strings(value: object) -> list[str]:
    assert isinstance(value, list)
    return [str(v) for v in value]


_MOST = 64  # Sets of skills `_working` remembers.


@once_for
def _worked_out(*tables: object) -> dict[tuple[int, ...], tuple[list[Skill], frozenset[str]]]:
    """What `_working` has answered under these tables. Each answer keeps its skills, so no other can take
    the place of one in memory while the answer stands."""
    return {}


def _working(data: GameData, offered: tuple[Talent, ...], skills: list[Skill]) -> frozenset[str]:
    """The ids of the Talents that any of these skills sets off (`works`). It hangs on nothing but the rows
    read here, and one character's offer and rerolls ask it a dozen times over, so answers are kept."""
    seen = _worked_out(offered, data.forms, data.effects, data.conditions, data.purposes)
    key = tuple(map(id, skills))
    known = seen.get(key)
    if known is None:
        if len(seen) >= _MOST:
            seen.clear()
        known = seen[key] = (skills, frozenset(t.id for t in offered if works(data, t, skills)))
    return known[1]


def _can_hold(state: GameState, data: GameData) -> list[Talent]:
    """Every Talent that is on and would do something for this character now, in id order. A Talent its class
    trait duplicates (`excludes_trait`), those already held and one not `offered` are left out."""
    assert data.talents is not None
    from pantheon.engine import mix_talents, own_talents  # They read rules that read the Talents.

    base, skills = base_class(state, data), in_reach(state, data)
    closed = data.adapted.closed_talents if affinity.on(state) else {}  # Replaced by another (MF7, D-216).
    offered, paths = _offered(data.talents.talents), own_talents.near(state, data, skills or [])
    working = None if skills is None else _working(data, offered, skills)
    return [
        t
        for t, suits in zip(offered, _suits(state, data, offered), strict=True)
        if (suits or t.kind in _OWN_RULE)
        and t.id not in state.talent_ids
        and t.id not in closed
        and (t.excludes_trait is None or t.excludes_trait != base)
        and (t.kind not in _OWN_RULE or _fits_by_rule(state, data, t))
        and (working is None or t.id in working)
        and (t.kind not in own_talents.KINDS or own_talents.fits(state, data, t, skills or [], paths))
        and (
            t.kind not in talents_on_talents.KINDS or talents_on_talents.goes_with(state, data, t) is not None
        )
        and (t.kind not in mix_talents.KINDS or mix_talents.fits(state, data, t, skills or []))
        and not (
            t.kind == "choose_find" and state.profession and not data.crafts.gathering_of(state.profession)
        )
    ]


def workable(state: GameState, data: GameData) -> set[str]:
    """The ids of every Talent that would do something for this character now, of any rarity."""
    return {t.id for t in _can_hold(state, data)}


def eligible(state: GameState, data: GameData) -> list[Talent]:
    """What an ordinary slot of an offer may hold. Never a Legendary: those come by a chance of their own
    (D-206 (2), D-207). Nor a feat that does what the character's gift does already (D-261)."""
    table = data.unique_talents
    same = {table.repeats.get(gift) for gift in gifts_held(state, data)} if table is not None else set()
    return [t for t in _can_hold(state, data) if t.rarity != LEGENDARY and t.id not in same]


def gifts_held(state: GameState, data: GameData) -> list[str]:
    """The gifts from the character's mix, by affinity and place: a unique Talent's or a Legendary's."""
    found = []
    for own in state.talents:
        row = data.talent_of(own.id)
        if own.gift is not None:
            found.append(own.gift)
        elif row is not None and row.kind == "unique":
            found.append(str(row.params["gift"]))
    return found


def legends(state: GameState, data: GameData, had: Collection[str] = ()) -> list[Talent]:
    """The Legendary Talents an offer may hold for this character now. One that an earlier character `had`
    comes back only once all of them have been held (D-261)."""
    assert data.talents is not None
    every = {t.id for t in _offered(data.talents.talents) if t.rarity == LEGENDARY}
    gone = every & {*had}
    if gone == every:
        gone = set()
    return [t for t in _can_hold(state, data) if t.rarity == LEGENDARY and t.id not in gone]


def from_before(state: GameState) -> bool:
    """A fated character whose Talents were offered before there were Legendaries: they are owed one offer
    that holds one for sure (D-206 (2), D-207 (4))."""
    return state.fated and bool(state.talents or state.talent_offers) and state.talent_draw < WITH_LEGENDS


def legend_due(state: GameState, data: GameData, rng: RngStreams) -> bool:
    """Whether this offer holds a Legendary: 1 time in 4 for a fated character, 1 in 20 for any other, on a
    stream of its own, so nobody's other dice move."""
    assert data.talents is not None
    if from_before(state):
        return True
    one_in = data.affinity_rules.fated.legend_one_in if state.fated else data.talents.legend_one_in
    return rng.roll("legend", one_in) == 1


def is_legend(data: GameData, talent_id: str) -> bool:
    row = data.talent_of(talent_id)
    return row is not None and row.rarity == LEGENDARY


def rare_count(data: GameData, options: list[str]) -> int:
    """How many of the Talents on an offer are Rare; a Legendary counts as one (D-207)."""
    found = (data.talent_of(o) for o in options)
    return sum(1 for t in found if t is not None and t.rarity in ("rare", LEGENDARY))


def draw(
    state: GameState,
    data: GameData,
    rng: RngStreams,
    swap: bool,
    legend: bool | None = None,
    had: Collection[str] = (),
) -> list[str]:
    """Up to three distinct Talents on the `world` stream, each as likely as any other of its slot (D-150
    (5)), and the three are different kinds of rule while any are left. A slot whose sort has none left takes
    any. An old character's swap offer draws from the featured kinds (D-079). A Legendary takes the place of
    the one in the slot its sort fits; `legend` says whether there is one, else `legend_due` does (D-207). A
    fated character's offer holds a Rare one: if none was drawn, the third is drawn again from the Rare ones
    that fit (D-206)."""
    assert data.talents is not None
    featured = swap and not from_before(state)
    pool = eligible(state, data)
    if featured:
        pool = [t for t in pool if t.kind in data.talents.featured_kinds]
    picks: list[str] = []
    kinds: set[str] = set()
    for outside in (None, None, None) if featured else (False, True, None):
        slot = [t for t in pool if outside is None or (t.kind in OUTSIDE_KINDS) == outside] or pool
        slot = [t for t in slot if t.kind not in kinds] or slot
        if not slot:
            break
        pick = slot[rng.roll("world", len(slot)) - 1]
        picks.append(pick.id)
        pool = [t for t in pool if t is not pick]
        kinds.add(pick.kind)
    if featured:
        return picks
    if legend is None:
        legend = legend_due(state, data, rng)
    if legend and (known := legends(state, data, had)):
        chosen = known[rng.roll("legend", len(known)) - 1]
        place = 1 if chosen.kind in OUTSIDE_KINDS else 0
        picks[place : place + 1] = [chosen.id]
    if state.fated and not rare_count(data, picks):
        kept = picks[: OFFER_SIZE - 1]
        held = {t.kind for o in kept if (t := data.talent_of(o)) is not None}
        rares = [t for t in pool if t.rarity == "rare"]
        rares = [t for t in rares if t.kind not in held] or rares
        if rares:
            picks = [*kept, rares[rng.roll("world", len(rares)) - 1].id]
    return picks
