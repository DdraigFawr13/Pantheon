"""The affinity ruleset (experimental, milestone MA; docs/specs/affinity-magic.md, D-136).

No class: a rite gives every named affinity a value from 0 to 100, and only awake ones (a value of
`awake_at` or more) carry a rank in `GameState.affinities`, so every rule that reads ranks keeps working.
Engine rules branch on `on(state)`; the ruleset is compared by name only here and in `GameState.needs_class`.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal, cast

from pantheon.engine import mixes, own_paths, talents_held
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.lookup import row_of
from pantheon.world.schemas import AffinityRules, Effect, GameData, Rarity, Skill, Stat

AFFINITY = "affinity"
Rite = Literal["usual", "wild", "twin"]  # A new character's rite: a wild one wakes three, all rolled (D-194);
# a twin one wakes two, both strong, and never a third (D-217). A fated start has two strong on any (D-221).


def named(ruleset: str) -> bool:
    """True if a ruleset name is the affinity ruleset's."""
    return ruleset == AFFINITY


def on(state: GameState) -> bool:
    """True for a character made on the affinity ruleset."""
    return state.ruleset == AFFINITY  # `named`, without the call: a fight asks this most of all.


def offer_carry(sim: Simulation, rested: bool = False) -> dict[str, str]:
    """Open the choice of which paths to carry, where there is one now: a full rest has ended (`rested`), or a
    skill was learned since (D-320). Returns what a result tells the narrator, once for each opening."""
    state, data = sim.state, sim.rules.data
    if not on(state) or not own_paths.may_choose(state, data) or (state.own_swap and not rested):
        return {}
    if not state.own_swap:
        sim.emit("own_swap_opened", {"turn": sim.turn})
    up = own_paths.carried(state, data)
    return {
        "paths": "The player may choose which 2 paths to carry, until the next fight or the next day. "
        f"Carried now: {', '.join(t.name for t in up)}. "
        f"Not carried: {', '.join(t.name for t in own_paths.started(state, data) if t not in up)}."
    }


def band(rules: AffinityRules, value: int) -> int:
    """The rank a value sits in: the count of band starts at or below it (0 to 5)."""
    return sum(1 for start in rules.bands if value >= start)


def awake(state: GameState) -> dict[str, int]:
    """Awake affinities and their values; hidden ones never leave the engine (J2)."""
    return state.awake_values


def _draw(sim: Simulation, low: int, high: int) -> int:
    return low + sim.rng.roll("world", high - low + 1) - 1


def _one_in(sim: Simulation, sides: int) -> bool:
    return sim.rng.roll("world", sides) == 1


def _extras(sim: Simulation, woke: tuple[str, ...], kind: Rite) -> tuple[str, ...]:
    """The affinities that wake beyond the first two, basic ones or now and then a rare one (D-194). A twin
    rite has none. An ordinary start has one at most, always on a wild rite (D-217); a fated one up to two
    (D-221)."""
    listed, rules = sim.rules.data.affinities, sim.rules.data.affinity_rules
    if kind == "twin":
        return ()
    if sim.state.fated:
        count, rare_one_in = _draw(sim, *rules.fated.weaker[kind]), rules.fated.rare_one_in
    else:
        count = int(kind == "wild" or _one_in(sim, rules.rite.extra.more_one_in))
        rare_one_in = rules.rite.extra.rare_one_in
    found: tuple[str, ...] = ()
    for _ in range(count):
        pool = listed.rare if _one_in(sim, rare_one_in) else listed.basic
        left = tuple(a for a in pool if a not in (*woke, *found))
        found += tuple(sim.rng.choose_distinct("world", left, 1))
    return found


def is_strong(rules: AffinityRules, value: int) -> bool:
    """Whether a value is a strong start (D-217): it opens Uncommon skills, skill rank 2 and two changes in a
    weave, as rank 2 begins there."""
    return value >= rules.rite.strong[0]


def _strengthen(sim: Simulation, innate: str, others: tuple[str, ...], kind: Rite) -> dict[str, int]:
    """New values for the affinities that come out strong (D-217): both of a twin rite's, and on the other
    rites now and then one after the first. A fated start's second always does, and its others never (D-221).
    """
    rules = sim.rules.data.affinity_rules
    if kind == "twin":
        return {a: _draw(sim, *rules.rite.strong) for a in (innate, *others)}
    if sim.state.fated:
        return {others[0]: _draw(sim, *rules.rite.strong)}
    return {a: _draw(sim, *rules.rite.strong) for a in others if _one_in(sim, rules.rite.strong_one_in)}


def rite(sim: Simulation, innate: str, chosen: str | None = None, kind: Rite = "usual") -> tuple[str, ...]:
    """Roll a value for each named affinity on the `world` stream, in `affinities.yaml` order:
    the innate one awake, one other basic awake, the rest hidden. The sealed slot gets no value. A `chosen`
    second, common or rare (D-247), wakes in place of the rolled one, which stays hidden; the dice fall the
    same (MP.S2). Any beyond those wake last, as faint as the second (D-194); then some come out strong
    (D-217). Returns the ones beyond the first two."""
    data = sim.rules.data
    rules = data.affinity_rules
    basic, rare = data.affinities.basic, data.affinities.rare
    others = tuple(a for a in basic if a != innate)
    rolled = others[sim.rng.roll("world", len(others)) - 1]
    second = chosen or rolled
    values: dict[str, int] = {}
    for a in (*basic, *rare):
        if a == innate:
            span = rules.fated.innate if sim.state.fated else rules.rite.innate
        elif a == second:
            span = rules.rite.second
        elif a in basic:
            span = rules.rite.hidden_basic
        else:
            span = rules.rite.hidden_rare
        values[a] = _draw(sim, *span)
    extras = _extras(sim, (innate, second), kind)
    values |= {a: _draw(sim, *rules.rite.second) for a in extras}
    values |= _strengthen(sim, innate, (second, *extras), kind)
    woke = (innate, second, *extras)
    shown = {a: values[a] for a in woke}
    sim.emit(
        "affinity_values_set",
        {
            "values": values,
            "start": dict(values),
            "people": sim.state.people,
            "awake": shown,
            **({"fated": True} if sim.state.fated else {}),  # The Ledger's sign (D-206).
        },
    )
    for a in woke:
        sim.emit(
            "affinity_woke",
            {"affinity": a, "value": values[a], "rank": band(rules, values[a]), "reason": "rite"},
        )
    for a in woke:
        grant_kit(sim, a)
    return extras


def grant_kit(sim: Simulation, name: str) -> None:
    """An affinity's core kit comes with it when it wakes: each of its 2 everyday skills not already held, at
    rank 1 (MA.S3b, D-142). The class ruleset never calls this, and a character made since D-214 gets none:
    towns teach them (`lessons`)."""
    if sim.state.one_start:
        return
    skills = {s.id: s for s in sim.rules.data.skills}
    for skill_id in sim.rules.data.affinity_kits.get(name, ()):
        if skill_id not in (*sim.state.skills, *sim.state.forgotten):
            rarity = skills[skill_id].rarity
            sim.emit("skill_gained", {"skill": skill_id, "rank": 1, "rarity": rarity, "kit": name})


def _top_two(state: GameState) -> list[str]:
    return [a for a, _ in sorted(awake(state).items(), key=lambda kv: (-kv[1], kv[0]))[:2]]


def strongest(state: GameState) -> list[str]:
    """The two strongest awake affinities, by value on these rules and by rank on the class rules."""
    if on(state):
        return _top_two(state)
    held = [(a, rank) for a, rank in state.affinities.items() if rank >= 1]
    return [a for a, _ in sorted(held, key=lambda kv: (-kv[1], kv[0]))[:2]]


def _equal(state: GameState, data: GameData) -> bool:
    """Equal Strength (D-207), read below `talents`, which imports this module."""
    return bool(state.talents) and talents_held.one(state, data, "equal_strength") is not None


def learning_value(state: GameState, data: GameData, name: str) -> int:
    """The value an affinity counts as for what may be learned: 0 unless awake, its own, or with Equal
    Strength the strongest awake one's."""
    values = awake(state)
    return max(values.values()) if name in values and _equal(state, data) else values.get(name, 0)


def learning_rank(state: GameState, data: GameData, name: str) -> int:
    """The same for its rank, on either ruleset: how high its skills may rise."""
    rank = state.affinities.get(name, 0)
    return max(state.affinities.values()) if rank and _equal(state, data) else rank


def evens_out(state: GameState) -> bool:
    """Whether Equal Strength would do something: an awake affinity is a rank below the strongest. On these
    rules a rank starts where a rarity's gate does, so the strongest is then at 25 or more."""
    ranks = [r for r in state.affinities.values() if r >= 1]
    return bool(ranks) and min(ranks) < max(ranks)


def primary_stat(state: GameState, data: GameData) -> Stat | None:
    """The stat of the highest awake value (ties: lower id); it stands where a class's primary stat would."""
    top = _top_two(state)
    return data.affinity_rules.stat_of[top[0]] if top else None


def stat_gains(state: GameState, data: GameData) -> dict[Stat, int]:
    """A level's stat gains: `primary` to the stat of the highest awake value, `secondary` to the second's
    (ties: lower id); both to one stat when they share it. The free point is given as today."""
    table, stat_of = data.rewards.level_gains, data.affinity_rules.stat_of
    top = _top_two(state)
    gains: dict[Stat, int] = {}
    for affinity, amount in zip(top, (table.primary, table.secondary), strict=False):
        stat = stat_of[affinity]
        gains[stat] = gains.get(stat, 0) + amount
    return gains


def value_cap(state: GameState, rules: AffinityRules) -> int:
    """The highest value an affinity may reach at the character's tier (Tier 1: 49)."""
    caps = rules.value_cap_by_tier
    return caps[min(max(1, state.tier), len(caps)) - 1]


def awake_cap(state: GameState, rules: AffinityRules) -> int:
    """How many affinities may be awake: the tier plus 2 (3 at Tier 1)."""
    return rules.awake_cap.base + rules.awake_cap.per_tier * max(1, state.tier)


def room_at(state: GameState, rules: AffinityRules) -> int | None:
    """The tier that makes room for one more awake affinity, or None if there is room now (D-194)."""
    if len(state.affinities) < awake_cap(state, rules):
        return None
    return (len(state.affinities) - rules.awake_cap.base) // rules.awake_cap.per_tier + 1


def cap_refusal(state: GameState, data: GameData, name: str) -> str | None:
    """Why an affinity's value cannot rise now, or None."""
    rules = data.affinity_rules
    cap = value_cap(state, rules)
    if value_of(state, name) >= cap:
        return f"{data.affinities.label(name)} is at its Tier {max(1, state.tier)} cap of {cap}"
    return None


def raise_value(sim: Simulation, name: str, tenths: int, reason: str) -> None:
    """Add tenths to an affinity, awake or hidden: whole points move to the value up to the tier cap, the
    rank follows for an awake one, and any hidden value that reaches `awake_at` wakes while there is room.
    Use (`use`) and rift (`rift`) growth count toward the day's cap; shards don't (Build rules)."""
    state, rules = sim.state, sim.rules.data.affinity_rules
    cap = value_cap(state, rules)
    points, rest = divmod(state.affinity_tenths.get(name, 0) + tenths, 10)
    value = min(cap, value_of(state, name) + points)
    if value == cap:
        rest = 0
    grown = grown_today(state, name)
    grown += tenths if reason in ("use", "rift") else 0
    was = state.affinities.get(name)
    rank = band(rules, value) if was is not None else None
    sim.emit(
        "affinity_value_changed",
        {
            "affinity": name,
            "value": value,
            "tenths": rest,
            "rank": rank,
            "reason": reason,
            "day": state.day,
            "grown": grown,
            **({"from_rank": was} if rank != was else {}),  # For the Ledger's line on a new rank (D-237).
        },
    )
    maybe_wake(sim, reason)


def maybe_wake(sim: Simulation, reason: str) -> None:
    """Every hidden value at `awake_at` or more wakes, lowest id first, while the awake count is under the
    cap; the rest wait for a tier rise, when `level_up` calls this again (MA.S5)."""
    state, rules = sim.state, sim.rules.data.affinity_rules
    waiting = sorted(
        a for a, v in state.affinity_values.items() if v >= rules.awake_at and a not in state.affinities
    )
    for name in waiting:
        if len(state.affinities) >= awake_cap(state, rules):
            return
        value = state.affinity_values[name]
        renamed = mixes.changed(state, sim.rules.data, {name: value})
        sim.emit(
            "affinity_woke",
            {"affinity": name, "value": value, "rank": band(rules, value), "reason": reason, **renamed},
        )
        grant_kit(sim, name)


def grown_today(state: GameState, name: str) -> int:
    """Tenths an affinity has grown today by use and rift floors (the daily cap's count)."""
    return state.affinity_grown.get(name, 0) if state.affinity_day == state.day else 0


def raise_daily(sim: Simulation, name: str, tenths: int, reason: str) -> None:
    """Raise a value by use or a rift floor, cut to what is left of the day's cap (MA.S5). Nothing happens
    once the cap is reached or the value is at its tier cap; a gain the tier cap clips still counts."""
    state, rules = sim.state, sim.rules.data.affinity_rules
    tenths = min(tenths, rules.growth.daily_cap_tenths - grown_today(state, name))
    if tenths <= 0 or value_of(state, name) >= value_cap(state, rules):
        return
    raise_value(sim, name, tenths, reason)


def aptitude_tenths(state: GameState, rules: AffinityRules, name: str) -> int:
    """Tenths one clean use grows: the base times 1 + start x 2 % (start 18: 13), in integers."""
    start = state.affinity_start.get(name, 0)
    base = rules.growth.tenths_per_clean_use
    return base * (100 + start * rules.aptitude_percent_per_start_point) // 100


def value_of(state: GameState, name: str) -> int:
    """An affinity's value, hidden or not. One that opened after the rite (MF15) has no roll: it counts as 0,
    and grows and wakes from there as any hidden one does."""
    return state.affinity_values.get(name, 0)


def growth_affinity(state: GameState, data: GameData, skill: Skill) -> str | None:
    """The affinity a clean use grows: the skill's own, the lower of a joined skill's two (MP3), or a mapped
    martial skill's highest awake mapped value (ties: lower id); None when it has neither."""
    listed = data.affinities.all_named()
    if skill.joins is not None:
        pair = [a for a in skill.affinities if a in listed]
        return min(pair, key=lambda a: (value_of(state, a), a), default=None)
    if skill.affinity is not None:
        return skill.affinity if skill.affinity in listed else None
    mapped = [a for a in data.martial_affinities.get(skill.id, ()) if a in state.affinities]
    if not mapped:
        return None
    return min(mapped, key=lambda a: (-value_of(state, a), a))


def grow(sim: Simulation, skill: Skill) -> None:
    """A clean use of a skill on this ruleset grows its affinity (J7); other rulesets are untouched."""
    state = sim.state
    if not on(state):
        return
    name = growth_affinity(state, sim.rules.data, skill)
    if name is not None:
        raise_daily(sim, name, aptitude_tenths(state, sim.rules.data.affinity_rules, name), "use")


def rift_floor(sim: Simulation, rift_affinity: str | None) -> None:
    """A cleared rift floor raises the rift's affinity, within the same daily cap as use (MA.S5)."""
    if not on(sim.state) or rift_affinity not in sim.rules.data.affinities.all_named():
        return
    raise_daily(sim, rift_affinity, sim.rules.data.affinity_rules.rift_floor_points * 10, "rift")


def learn_refusal(state: GameState, data: GameData, skill: Skill, rarity: str) -> str | None:
    """Why a character on the affinity ruleset may not learn a skill it does not hold, or None. The gate is
    the value `rarity_gate` names for the rarity; a skill's `classes` are ignored; `cut`, `path` and
    `evolution` skills are never learnable; Epic and above wait for a later phase (Design, Learning)."""
    if skill.cut:
        return f"{skill.name} is no longer taught"
    if skill.path is not None or skill.evolution is not None:
        return f"{skill.name} is not learnable on the affinity rules"
    if refusal := closed_to(state, data, skill):
        return refusal
    gate = data.affinity_rules.rarity_gate.get(cast(Rarity, rarity))
    if gate is None:
        return f"a {rarity} skill cannot be learned on the affinity rules yet"
    names = gating(data, skill)
    if not names:  # A skill with no affinity and no mapping: anyone, Common only.
        return None if rarity == "common" else f"{skill.name} is taught at Common only"
    if any(learning_value(state, data, a) >= gate for a in names):
        return None
    return f"needs {' or '.join(data.affinities.label(a) for a in names)} {gate}"


def retired(state: GameState, data: GameData, skill: str) -> bool:
    """Whether the affinity rules no longer offer this skill to anyone; who holds it keeps it (MF7, D-216)."""
    return on(state) and skill in data.adapted.closed


def closed_to(state: GameState, data: GameData, skill: Skill) -> str | None:
    """Why no offer, draw, shop or teacher gives this character the skill yet, or None: it is for the affinity
    rules alone, its path is not open, or it needs another skill first (MP3, D-199). It says nothing of the
    value a skill needs."""
    if skill.id in state.forgotten:  # A Skill for a Life (D-207).
        return f"{skill.name} was given up for good"
    if retired(state, data, skill.id):
        return f"{skill.name} is no longer taught"
    if skill.affinity_only and not on(state):
        return f"{skill.name} is only for the affinity rules"
    if skill.joins is not None:
        return f"{skill.name} joins two affinities; it comes only at the end of a full rest"
    if skill.mix:
        return f"{skill.name} is a play for a mix of affinities; it comes only at the end of a full rest"
    path = own_paths.path_of(data, skill) if on(state) else None
    if path is not None and not own_paths.is_open(state, data, path):
        return f"{skill.name} belongs to a path that is not open yet: {path.name}"
    if skill.needs is not None and skill.needs not in state.skills:
        first = row_of(data.skills, skill.needs)
        return f"{skill.name} needs {first.name if first is not None else skill.needs} first"
    return None


def shard_skills(state: GameState, data: GameData, element: str, rarity: str) -> tuple[str, ...]:
    """The skills a shard of this element and rarity can teach this character: the data's list, less what is
    closed to them."""
    rows = {s.id: s for s in data.skills}
    listed = data.shard_skills(element, rarity)
    return tuple(i for i in listed if closed_to(state, data, rows[i]) is None)


def gating(data: GameData, skill: Skill) -> tuple[str, ...]:
    """The affinities that gate a skill on this ruleset: its own, or a martial skill's mapped ones (MA.S3)."""
    if skill.affinity is not None:
        return (skill.affinity,)
    return data.martial_affinities.get(skill.id, ())


def mapped_rank(state: GameState, data: GameData, skill: Skill) -> int | None:
    """For a mapped martial skill on this ruleset, the highest awake mapped rank, at least 1 so a held one
    keeps rank cap 1 (Build rules); None for any other skill or ruleset."""
    if not on(state) or skill.affinity is not None or skill.id not in data.martial_affinities:
        return None
    return max(1, max(learning_rank(state, data, a) for a in data.martial_affinities[skill.id]))


def learnable(state: GameState, data: GameData, skill: Skill) -> bool:
    """A Common skill that an awake affinity opens, its own or a weapon skill mapped to it, and that the
    character can learn now: what towns teach (D-214) and what big deeds pay (D-256)."""
    return (
        skill.rarity == "common"
        and skill.tier <= max(1, state.tier)
        and any(a in state.affinities for a in gating(data, skill))
        and skill.id not in state.skills
        and learn_refusal(state, data, skill, skill.rarity) is None
    )


# MA.S4: weaves. A weave adds signatures of the skill's own affinity to one cast (spec J6, Design "Weaves").


HIT_FORMS = ("bolt", "strike")


def signature(effect: Effect) -> bool:
    """A change a weave or an invented skill may carry, not a row that serves one skill (`own_`) or the long
    version of one (`long_`, D-210)."""
    return not effect.id.startswith(("own_", "long_"))


def own_signatures(data: GameData, skill: Skill) -> tuple[str, ...]:
    """The signatures a skill already carries. A Bolt or Strike with none puts its element's plain condition
    on a clean hit (`magic.hit_conditions`); that counts as the matching signature, so a weave adds to it
    instead of replacing it (D-139)."""
    if skill.effects or skill.form not in HIT_FORMS or skill.affinity is None:
        return tuple(skill.effects)
    plain = {c.id for c in data.conditions if skill.affinity in c.applied_by}
    found = next(
        (
            e.id
            for e in data.effects
            if e.affinity == skill.affinity
            and signature(e)
            and e.kind == "condition"
            and e.params.get("condition") in plain
            and not e.params.get("when")
        ),
        None,
    )
    return (found,) if found else ()


def weave_refusal(state: GameState, data: GameData, skill: Skill, ids: list[str]) -> str | None:
    """Why these change ids cannot be woven into this skill, or None. `tools` adds the form check, since
    which kinds a form carries lives in `effects`, which this module cannot import (it imports `talents`)."""
    if not on(state):
        return "a weave needs the affinity rules"
    if skill.affinity is None:
        return f"{skill.name} has no affinity to weave"
    label = data.affinities.label(skill.affinity)
    if len(set(ids)) != len(ids):
        return "each change can be woven once"
    rows = []
    for effect_id in ids:
        row = data.effect_of(effect_id)
        if row is None or not signature(row):
            return f"{effect_id} is not a change {label} can weave"
        if row.affinity != skill.affinity:
            return (
                f"{row.name} is {data.affinities.label(row.affinity)}'s; {skill.name} weaves only {label}'s"
            )
        if effect_id in own_signatures(data, skill):
            return f"{skill.name} already has {row.name}"
        rows.append(row)
    rank = state.affinities.get(skill.affinity, 0)
    if len(ids) > rank:
        return f"{label} at rank {rank} weaves at most {rank} change{'s' if rank != 1 else ''} at once"
    terms = data.affinity_rules.weave
    if sum(1 for r in rows if r.kind == "bonus") > terms.max_bonus_kind:
        most = "one" if terms.max_bonus_kind == 1 else str(terms.max_bonus_kind)
        return f"a weave takes at most {most} boost (bonus kind)"
    return None


def knows_weave(state: GameState, skill: str | None, ids: Iterable[str]) -> bool:
    """Whether the character has cast this very weave before, so no price is asked first (D-232)."""
    kept = ((skill or "").lower(), sorted(ids))
    return any((w.skill, w.effects) == kept for w in state.known_weaves)


def weave_extra(rules: AffinityRules, cost: int, changes: int) -> int:
    """The weave's added cost: a share of the cost per change, rounded up once (Build rules, Integer math)."""
    return -(-cost * rules.weave.cost_percent_per_change * changes // 100)


def weave_risk(rules: AffinityRules, changes: int) -> int:
    """The chance, in percent, that the weave lands a light backlash row."""
    return min(100, rules.weave.risk_percent_per_change * changes)
