"""Which Talents an offer may hold, and the draw itself (docs/specs/talents-rework.md, D-197).

An offer is three Talents: one that works in fights, one that works outside them, and one of either sort. Each
must work with something the character holds or can pick now, so no offer holds a Talent that does nothing.
"""

from __future__ import annotations

from pantheon.engine import affinity
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.world.schemas import HOLDABLE, OUTSIDE_KINDS, Evolution, GameData, Skill, Talent

OFFER_SIZE = 3
DRAW = 1  # Raise it when the draw or the list changes enough that an offer nobody has picked from is redrawn.
LEGENDARY = "legendary"
_HITS = ("bolt", "strike")
_GUARDS = ("ward", "guard", "wall")
_BINDS_FOE = ("condition", "spread", "tether")  # Signature kinds that put a condition on a foe.


def base_class(state: GameState, data: GameData) -> str | None:
    cls = data.class_of(state.class_id)
    return cls.from_class if isinstance(cls, Evolution) else state.class_id


def fits(state: GameState, data: GameData, chosen: Talent) -> bool:
    """Whether a Talent can work for the character's affinities (D-080 (12)): one built on an affinity (a
    second element's `from`, a `target`) needs it; one tagged with affinities, or with `affinities` (D-156),
    needs one of them; one with no affinity fits anyone."""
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
    if chosen.kind == "beast_bond":
        from pantheon.engine import legend_people  # Here: it reads rules that read the Talents.

        return legend_people.beast_fits(state, data)
    named = set(data.affinities.all_named())
    mine = {a for a, rank in state.affinities.items() if rank >= 1}
    needed = {str(chosen.params[k]) for k in ("from", "target") if k in chosen.params} & named
    if needed:
        return needed <= mine
    tied = chosen.params.get("affinities")
    tagged = (set(chosen.tags) | (set(tied) if isinstance(tied, list) else set())) & named
    return not tagged or bool(tagged & mine)


def in_reach(state: GameState, data: GameData) -> list[Skill] | None:
    """The skills held and those on open offers; None while a class is still to choose, since nobody can say
    yet which skills it brings."""
    if state.class_id is None and not affinity.on(state) and not state.unwritten:
        return None
    ids = {*state.skills, *(s for offer in state.skill_offers for s in offer)}
    return [s for s in data.skills if s.id in ids] + [s for i, s in state.invented.items() if i in ids]


def in_fights(data: GameData, skill: Skill) -> bool:
    rule = data.form_rule(skill.form)
    return rule is not None and rule.move != "none"


def _leaves_condition(data: GameData, skill: Skill) -> bool:
    if skill.form == "bind":
        return True
    if skill.form not in _HITS:
        return False
    if skill.effects:
        kinds = {row.kind for e in skill.effects if (row := data.effect_of(e)) is not None}
        return bool(kinds & set(_BINDS_FOE))
    return any(a in c.applied_by for c in data.conditions for a in skill.affinities)


def _leaves(data: GameData, skill: Skill, condition: str) -> bool:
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
            return any(_leaves_condition(data, s) for s in skills)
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
        case "jump":
            return any(_leaves(data, s, str(p["condition"])) for s in skills)
        case "shade":
            return some(_HITS)
        case "skill_for_life":
            return any(in_fights(data, s) for s in skills)
        case "wild":
            return any(in_fights(data, s) and s.affinity for s in costed)
        case "cure":
            return some(("mend",))
    return True


def _strings(value: object) -> list[str]:
    assert isinstance(value, list)
    return [str(v) for v in value]


def eligible(state: GameState, data: GameData) -> list[Talent]:
    """Every Talent an ordinary draw may hold for this character now, in id order. A Talent its class trait
    duplicates (`excludes_trait`), the one already held and one not `offered` are left out, and so is every
    Legendary: those come by a chance of their own (D-206 (2), D-207)."""
    assert data.talents is not None
    from pantheon.engine import own_talents  # They read rules that read the Talents.

    base, skills = base_class(state, data), in_reach(state, data)
    return [
        t
        for t in sorted(data.talents.talents, key=lambda t: t.id)
        if t.offered
        and t.rarity != LEGENDARY
        and t.id != state.talent
        and (t.excludes_trait is None or t.excludes_trait != base)
        and fits(state, data, t)
        and (skills is None or works(data, t, skills))
        and own_talents.fits(state, data, t, skills or [])
        and not (
            t.kind == "choose_find" and state.profession and not data.crafts.gathering_of(state.profession)
        )
    ]


def rare_count(data: GameData, options: list[str]) -> int:
    """How many of the Talents on an offer are Rare."""
    return sum(1 for o in options if (t := data.talent_of(o)) is not None and t.rarity == "rare")


def draw(state: GameState, data: GameData, rng: RngStreams, swap: bool) -> list[str]:
    """Up to three distinct Talents on the `world` stream, each as likely as any other of its slot (D-150
    (5)), and the three are different kinds of rule while any are left. A slot whose sort has none left takes
    any. A swap offer draws from the featured kinds (D-079). A fated character's first offer holds a Rare one:
    if none was drawn, the third is drawn again from the Rare ones that fit (D-206)."""
    assert data.talents is not None
    pool = eligible(state, data)
    if swap:
        pool = [t for t in pool if t.kind in data.talents.featured_kinds]
    picks: list[str] = []
    kinds: set[str] = set()
    for outside in (None, None, None) if swap else (False, True, None):
        slot = [t for t in pool if outside is None or (t.kind in OUTSIDE_KINDS) == outside] or pool
        slot = [t for t in slot if t.kind not in kinds] or slot
        if not slot:
            break
        pick = slot[rng.roll("world", len(slot)) - 1]
        picks.append(pick.id)
        pool.remove(pick)
        kinds.add(pick.kind)
    if state.fated and not swap and not rare_count(data, picks):
        kept = picks[: OFFER_SIZE - 1]
        held = {t.kind for o in kept if (t := data.talent_of(o)) is not None}
        rares = [t for t in pool if t.rarity == "rare"]
        rares = [t for t in rares if t.kind not in held] or rares
        if rares:
            picks = [*kept, rares[rng.roll("world", len(rares)) - 1].id]
    return picks
