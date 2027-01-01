"""Skills, caps, shards, titles and evolution (ENG-07, `world/power_tiers.md`; assumptions in D-037).

Each command validates first, then emits events. A refusal changes nothing and uses no randomness (D-022).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import partial
from typing import Any

from pantheon.engine import (
    affinity,
    big_deeds,
    changes,
    foe_hp,
    gear,
    level_pace,
    mixes,
    own_paths,
    people_trait,
    prices,
    rare,
    skill_growth,
    talent_growth,
    talents,
    usable,
)
from pantheon.engine.affinity import closed_to, shard_skills
from pantheon.engine.affinity import on as on_affinity_rules
from pantheon.engine.branches import offer_branches
from pantheon.engine.paths import offer_paths
from pantheon.engine.rng import deal
from pantheon.engine.state import (
    HP_PER_STEP,
    HP_PER_VIGOR,
    GameState,
    first_offer_key,
    tier_at,
)
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.lookup import by_id, once, row_of
from pantheon.world.schemas import RARITIES, BaseClass, Evolution, GameData, OwnThing, Skill

_MIN_TIER_FOR_RARITY = {"mythic": 6, "divine": 8}
_SKILL_CAP_BY_TIER = {0: 1, 1: 2, 2: 3, 3: 4}
MAX_SKILL_RANK = 5
_UNWRITTEN_AFFINITY_CAP = 3
_OFFER_SIZE = 3
_OFFER_LEVELS = {1, 3, 5, 7, 9}
_DEFAULT_FRAGMENTS = 3
_EVOLUTION_BONUS = 5


def affinity_cap(state: GameState) -> int:
    return _UNWRITTEN_AFFINITY_CAP if state.level == 0 else state.tier + 1


def skill_rank_cap(state: GameState, affinity: str | None) -> int:
    """Capped by tier, and by the affinity's rank for a skill that has one (D-013 for the Unwritten)."""
    if state.level == 0:
        cap = max(1, max(state.affinities.values(), default=1))
    else:
        cap = _SKILL_CAP_BY_TIER.get(state.tier, MAX_SKILL_RANK)
    return cap if affinity is None else min(cap, state.affinities.get(affinity, 0))


def rank_cap(state: GameState, data: GameData, skill: Skill | None) -> int:
    """A skill's rank cap: `skill_rank_cap` by its affinity, or for a mapped martial skill on the affinity
    ruleset by its highest awake mapped rank, at least 1 (MA.S3)."""
    mapped = affinity.mapped_rank(state, data, skill) if skill is not None else None
    if mapped is not None:
        return min(skill_rank_cap(state, None), mapped)
    if skill is None or not skill.affinities:
        return skill_rank_cap(state, None)
    ranks = (affinity.learning_rank(state, data, a) for a in skill.affinities)
    return min(skill_rank_cap(state, None), max(ranks))  # A joined skill: the higher of its two (MP3.S11).


def _skill(state: GameState, data: GameData, skill_id: str) -> Skill:
    skill = skill_data(state, data, skill_id)
    if skill is None:
        raise Rejected(f"unknown skill: {skill_id}")
    return skill


def offer_skills(sim: Simulation) -> None:
    """The class offers 3 skills at levels 1, 3, 5, 7 and 9 of a tier. No content: no offer, no roll. On the
    affinity ruleset there is no class, and big deeds bring skills (`offer_deed_skill`, D-256)."""
    if sim.state.level % 10 not in _OFFER_LEVELS or sim.state.class_id is None:
        return
    _offer_class_skills(sim)


def class_skill_levels(state: GameState, first: int, last: int) -> list[int]:
    """The levels from `first` to `last` that offer a character with a class a skill."""
    if state.class_id is None or affinity.on(state):
        return []
    return [n for n in range(first, last + 1) if n % 10 in _OFFER_LEVELS]


@once
def _commons(rows: tuple[Skill, ...]) -> list[Skill]:
    """All that `affinity.learnable` can say yes to, whoever asks: 490 of 1,206 skills (2026-12-25)."""
    return [s for s in rows if s.rarity == "common"]


def _outside_skills(state: GameState, data: GameData) -> list[str]:
    """The Common skills for life outside fights that this character may learn now, less what an open offer
    holds: the everyday magic, which a town teaches for less, only when there is no other (D-242)."""
    waiting = {s for offer in state.skill_offers for s in offer}
    found = [
        s.id
        for s in _commons(data.skills_on(True))
        if s.id not in waiting and usable.outside(data, s) and affinity.learnable(state, data, s)
    ]
    everyday = data.everyday_magic()
    return [s for s in found if s not in everyday] or found


def _with_outside(sim: Simulation, options: Sequence[str], pool: Sequence[str]) -> list[str]:
    """The offer with a skill for life outside fights in it, drawn from the pool if none is there yet (D-242).
    It takes a free place, or else the last one that does not hold the offer's only attack (D-232)."""
    state, data = sim.state, sim.rules.data
    rows = by_id(data.skills_on(affinity.on(state)))
    found, made = [s for s in pool if usable.outside(data, rows[s])], list(options)
    if not found or any(usable.outside(data, rows[s]) for s in made):
        return made
    # One that works as the character stands, where there is one.
    found = [s for s in found if usable.usable(state, data, rows[s])] or found
    drawn = sim.rng.choose_distinct("world", tuple(sorted(found)), 1)[0]
    if len(made) < _OFFER_SIZE:
        return [*made, drawn]
    strikes = [s for s in made if usable.attacks(data, rows[s])]
    made[max(i for i, s in enumerate(made) if strikes != [s])] = drawn
    return made


def offer_deed_skill(sim: Simulation) -> None:
    """Once enough big deeds are done (D-256): one of 3 Common skills that a town would teach this character,
    less the everyday magic, which wins no fights, and what another open offer holds. One of the three is for
    life outside fights (D-242). With nothing left to learn the count waits."""
    state, data = sim.state, sim.rules.data
    if not big_deeds.offer_due(state, data):
        return
    out = {*data.everyday_magic(), *(s for offer in state.skill_offers for s in offer)}
    rows = _commons(data.skills_on(True))
    pool = [s.id for s in rows if s.id not in out and affinity.learnable(state, data, s)]
    if pool:
        options = sim.rng.choose_distinct("world", tuple(sorted(pool)), min(_OFFER_SIZE, len(pool)))
        offer = _with_outside(sim, options, _outside_skills(state, data))
        count = data.affinity_rules.skill_deeds.count
        sim.emit("skill_offered", {"level": 0, "options": offer, "deeds": count})


def _class_ids(state: GameState, data: GameData) -> set[str]:
    cls = data.class_of(state.class_id)
    base = cls.from_class if isinstance(cls, Evolution) else None
    return {c for c in (state.class_id, base) if c is not None}


def missed_skill_offers(state: GameState, data: GameData) -> int:
    """Class skill offers the character has reached but never had, such as an old save's Level 1 pick that
    found no skill its affinities allowed (D-080 (13), GAME-05): offer levels reached, less the class's skills
    held and the offers open."""
    if state.class_id is None or state.level < 1:
        return 0
    start = state.class_from or 0  # A late awakening gets its class's offer at once, not every one passed.
    reached = sum(1 for level in range(start + 1, state.level + 1) if level % 10 in _OFFER_LEVELS)
    reached += 1 if start else 0
    reached += 1 if state.people_offer is not None and not start else 0  # A Human's extra one (D-309).
    mine = _class_ids(state, data)
    held = sum(
        1 for s in data.skills if s.id in (*state.skills, *state.forgotten) and not mine.isdisjoint(s.classes)
    )
    return max(0, reached - held - len(state.skill_offers))


def open_class_affinity(sim: Simulation) -> None:
    """The class's affinity opens at rank 1 if the character lacks it (D-087). A save from before it gets it
    at the next turn's start, through `offer_missed_picks`."""
    cls = sim.rules.data.class_of(sim.state.class_id)
    base = sim.rules.data.class_of(cls.from_class) if isinstance(cls, Evolution) else cls
    affinity = base.affinity if isinstance(base, BaseClass) else None
    if affinity is not None and not sim.state.affinities.get(affinity):
        sim.emit("affinity_raised", {"affinity": affinity, "rank": 1})


def offer_missed_picks(sim: Simulation) -> None:
    """At a turn's start: word of a skill that has changed (D-216), and outside fights each class skill offer
    the character missed, while the class has skills its affinities allow (D-080 (13))."""
    prices.tell(sim)
    level_pace.tell(sim)
    big_deeds.tell(sim)
    talent_growth.tell(sim)
    offer_deed_skill(sim)
    skill_growth.offer(sim)
    talent_growth.offer(sim)
    changes.tell(sim)  # In a fight too: the new rule already runs there.
    if sim.state.fight is not None:
        return
    open_class_affinity(sim)
    offer_paths(sim, missed=True)  # An old save at level 5 or more has no path yet (D-099 (2)).
    if sim.state.path_offers:
        return  # Skill offers wait for the path, so they can hold its skills; `choose_path` makes them.
    for _ in range(missed_skill_offers(sim.state, sim.rules.data)):
        before = len(sim.state.skill_offers)
        _offer_class_skills(sim)
        if len(sim.state.skill_offers) == before:
            return


@once
def _by_class(rows: tuple[Skill, ...]) -> dict[str, list[Skill]]:
    """The skills a class may offer, by class. A cut one is never offered, but stays held (D-099 (6))."""
    found: dict[str, list[Skill]] = {}
    for s in rows:
        for c in () if s.cut else s.classes:
            found.setdefault(c, []).append(s)
    return found


def _offer_class_skills(sim: Simulation, people: bool = False) -> None:
    state = sim.state
    mine = _class_ids(state, sim.rules.data)  # An evolved character keeps its base class's skills (D-099).
    lists = _by_class(sim.rules.data.skills)
    open_skills = [
        s
        for s in {s.id: s for c in mine for s in lists.get(c, ())}.values()
        if (s.path is None or s.path == state.path)  # Only the chosen path's skills (D-099 (2)).
        and (s.evolution is None or s.evolution == state.class_id)  # Only that evolution's (D-128).
        and s.id not in (*state.skills, *state.forgotten)
        and not (people and any(s.id in offer for offer in state.skill_offers))
        and (s.affinity is None or state.affinities.get(s.affinity, 0) >= 1)
        and s.tier <= max(1, state.tier)
    ]
    # The highest tier's list that still has skills to offer: Tier 2 offers Tier 2 skills, and falls back
    # to the tier below only once its own list runs dry (D-128).
    top = max((s.tier for s in open_skills), default=1)
    pool = [s.id for s in open_skills if s.tier == top]
    if pool:
        options = sim.rng.choose_distinct("world", tuple(sorted(pool)), min(_OFFER_SIZE, len(pool)))
        made = {"level": state.level, "options": _with_outside(sim, options, pool)}
        sim.emit("skill_offered", {**made, **_of_people(people)})


@once
def _teachable(rows: tuple[Skill, ...]) -> dict[str, list[Skill]]:
    """The Common skills that cost something and no path or cut holds back, by affinity."""
    found: dict[str, list[Skill]] = {}
    for s in rows:
        if s.affinity and s.rarity == "common" and s.pool is not None and not s.cut and s.path is None:
            found.setdefault(s.affinity, []).append(s)
    return found


def _taught_pool(state: GameState, data: GameData, affinity: str) -> list[str]:
    """What `offer_taught_skill` draws from."""
    held = state.skills if on_affinity_rules(state) else {}
    everyday = data.everyday_magic() if on_affinity_rules(state) else data.basic_ids()
    return sorted(
        s.id
        for s in _teachable(data.skills).get(affinity, ())
        if s.id not in held and s.id not in everyday and closed_to(state, data, s) is None
    )


def offer_taught_skill(sim: Simulation, affinity: str, rest: bool = False) -> None:
    """The Unwritten's start: three Common skills of the people's affinity that cost something, taught by
    someone from the origin's story, not the Ledger (D-119). The affinity ruleset's rite offers the same pool
    once for each awake affinity (MA.S1), leaving out skills already held and
    the everyday magic, which towns teach for less (D-142, D-214). One of the three is always an attack, where
    the affinity has one (D-232), and one is for life outside fights (D-242). `rest`: it wakes late, so a full
    rest makes the offer."""
    if ids := _taught_pool(sim.state, sim.rules.data, affinity):
        offer_taught(sim, ids, rest)


def _of_people(people: bool) -> dict[str, bool]:
    """How `skill_offered` says that the offer is the one a people's trait gives (D-309)."""
    return {"people": True} if people else {}


def offer_taught(sim: Simulation, ids: Sequence[str], rest: bool = False, people: bool = False) -> None:
    """Three of these Common skills, an attack and one for life outside fights among them where there are."""
    data = sim.rules.data
    table = data.skills_on(on_affinity_rules(sim.state))  # The affinity rules change what some skills do.
    rows = [row_of(table, i) for i in ids]
    strikes = [s.id for s in rows if s is not None and usable.attacks(data, s)]
    options = list(sim.rng.choose_distinct("world", tuple(ids), min(_OFFER_SIZE, len(ids))))
    if strikes and not set(options) & set(strikes):
        options[-1] = sim.rng.choose_distinct("world", tuple(strikes), 1)[0]
    options = _with_outside(sim, options, ids)
    if rest:
        _offer_at_rest(sim, options)
    else:
        sim.emit("skill_offered", {"level": 0, "options": options, "taught": True, **_of_people(people)})


def _offer_at_rest(
    sim: Simulation, pool: Sequence[str], outside: Sequence[str] = (), people: bool = False
) -> None:
    """Offer 3 of these skills at the end of a full rest: those the character can use as they stand first, the
    others only where there are too few (D-232). One is for life outside fights: from the pool, or else from
    `outside` (D-242). The player may turn such an offer down."""
    state, data = sim.state, sim.rules.data
    rows = by_id(data.skills_on(True))
    works = {s for s in pool if usable.usable(state, data, rows[s])}
    options: list[str] = []
    for part in (sorted(works), sorted(set(pool) - works)):
        if size := min(_OFFER_SIZE - len(options), len(part)):
            options += sim.rng.choose_distinct("world", tuple(part), size)
    options = _with_outside(sim, _with_outside(sim, options, pool), outside)
    made = {"level": 0, "options": options, "taught": True, "rest": True}
    sim.emit("skill_offered", {**made, **_of_people(people)})


def _extra_pool(state: GameState, data: GameData) -> list[str]:
    """What the extra pick draws from with no class: the starting skills of every affinity of theirs."""
    waiting = {s for offer in state.skill_offers for s in offer}
    found = {s for name in state.affinities for s in _taught_pool(state, data, name)}
    return sorted(found - waiting)


def offer_extra_pick(sim: Simulation, rest: bool = False) -> None:
    """Versatile (D-309): one more starting skill, beside or after the others, and none that they offer.
    `rest`: the character began before this was a rule, or had nothing left to learn then."""
    state, data = sim.state, sim.rules.data
    trait = people_trait.of(state, data)
    if trait is None or not trait.picks or state.people_offer is not None:
        return
    if state.class_id is not None and not affinity.on(state):
        _offer_class_skills(sim, people=True)
    elif (pool := _extra_pool(state, data)) and rest:
        _offer_at_rest(sim, pool, people=True)
    elif pool:
        offer_taught(sim, pool, people=True)


def offer_styles(sim: Simulation) -> None:
    """At the end of a full rest on the affinity rules, each awake affinity with new play types offers 3 of
    their Common skills, once ever (MP.S3, D-180), and once more of those that came later (MP2.S12, D-198);
    then its paths offer theirs (`_path_offers`). With none left to learn it makes no offer. A character
    who began with one skill for each affinity gets the paths' offers alone (D-214)."""
    state, data = sim.state, sim.rules.data
    if not on_affinity_rules(state):
        return
    if state.one_start:  # One pick for each affinity, also one that woke later; towns teach the rest (D-214).
        for name in sorted(a for a in state.affinities if first_offer_key(a) not in state.style_offered):
            offer_taught_skill(sim, name, rest=True)
            sim.emit("style_offered", {"affinity": first_offer_key(name)})
    else:
        _style_offers(sim)
    for key, row in _path_offers(state, data):
        on_offer = {s for offer in state.skill_offers for s in offer}
        if not on_offer & set(_left(state, data, row)):  # Else ask at the next rest, once that is answered.
            _offer_row(sim, key, row)


def _style_offers(sim: Simulation) -> None:
    """The two offers of play type skills, for a character from before D-214."""
    state, data = sim.state, sim.rules.data
    styles = data.affinity_rules.style_offer
    for name in sorted(styles):
        if name in state.affinities and name not in state.style_offered:
            _offer_row(sim, name, styles[name])
    more = data.affinity_rules.second_offer  # One more for each, once the first is answered (MP2.S12).
    for name in sorted(set(more) & set(state.affinities)):
        waiting = {s for offer in state.skill_offers for s in offer}
        if second_offer_key(name) not in state.style_offered and not waiting & set(styles.get(name, ())):
            _offer_row(sim, second_offer_key(name), more[name])


def offer_joined(sim: Simulation) -> None:
    """At the end of a full rest, up to 3 of the joined skills and plays for a mix that are open to the
    character (`own_paths.joinable`), unless an earlier offer of them still waits (MP3.S11, D-199). Nothing is
    added to these for life outside fights: they come back at every rest, so that would be a free lesson a
    night (D-242)."""
    state, data = sim.state, sim.rules.data
    if not on_affinity_rules(state):
        return
    known = {s.id for s in own_paths.rest_skills(data)}
    pool = [s.id for s in own_paths.joinable(state, data)]
    if not pool or any(set(offer) <= known for offer in state.skill_offers):
        return
    _offer_at_rest(sim, pool)


def _left(state: GameState, data: GameData, row: Sequence[str]) -> list[str]:
    """The skills of a row that the character may still learn."""
    known = {s.id: s for s in data.skills}
    return [s for s in row if s not in state.skills and closed_to(state, data, known[s]) is None]


def _offer_row(sim: Simulation, key: str, row: Sequence[str]) -> None:
    """Offer 3 of a row's skills, and mark it as offered for good. No path has a skill for life outside
    fights, so one that a town would teach stands beside them (D-242)."""
    on_offer = {s for offer in sim.state.skill_offers for s in offer}
    pool = [s for s in _left(sim.state, sim.rules.data, row) if s not in on_offer]
    if pool:
        _offer_at_rest(sim, pool, _outside_skills(sim.state, sim.rules.data))
    sim.emit("style_offered", {"affinity": key})


def _path_offers(state: GameState, data: GameData) -> list[tuple[str, list[str]]]:
    """The offers that the paths owe now, by the key that marks each (MP3, D-199). An affinity makes two, each
    once ever: first the Common skills of every open path, then, once its other path has opened and is not
    started, that one's. A skill that needs another first could be in neither, so it has one of its own once
    that other is known (D-202)."""
    begun, found = {t.id for t in own_paths.started(state, data)}, []
    needs = {s.id: s.needs for s in data.skills if s.needs is not None}
    for name in sorted({t.affinity for t in data.own_things} & set(state.affinities)):
        pair = sorted((t for t in data.own_things if t.affinity == name), key=lambda t: t.order)
        up = [t for t in pair if own_paths.is_open(state, data, t)]
        key = own_offer_key(pair[0])
        if key not in state.style_offered:
            found.append((key, [s for t in up for s in t.offer]))
            continue
        fresh = [t for t in up if t.id not in begun]
        if (
            len(pair) == len(up) == 2
            and len(fresh) == 1
            and own_offer_key(pair[1]) not in state.style_offered
        ):
            found.append((own_offer_key(pair[1]), list(fresh[0].offer)))
        late = [s for t in up for s in t.offer if needs.get(s) in state.skills and s not in state.skills]
        found += [(f"own:{s}", [s]) for s in late if f"own:{s}" not in state.style_offered]
    return found


def rested(sim: Simulation) -> dict[str, str]:
    """What a full rest owes once it is over: the offers, and the choice of which two paths to carry for a
    character with more. Returns what its result tells the narrator."""
    offer_styles(sim)
    offer_extra_pick(sim, rest=True)
    offer_joined(sim)
    rare.rested(sim)
    state, data = sim.state, sim.rules.data
    if not on_affinity_rules(state) or len(mine := own_paths.started(state, data)) <= own_paths.CARRIED:
        return {}
    if not state.own_swap:
        sim.emit("own_swap_opened", {"turn": sim.turn})
    up = own_paths.carried(state, data)
    return {
        "paths": "The player may choose which 2 paths to carry, until the next fight or the next day. "
        f"Carried now: {', '.join(t.name for t in up)}. "
        f"Not carried: {', '.join(t.name for t in mine if t not in up)}."
    }


def carry_paths(sim: Simulation, wanted: Sequence[str]) -> list[OwnThing]:
    """Carry these two paths, by id or name, from the end of a full rest until the next fight or day (MP3)."""
    state, data = sim.state, sim.rules.data
    mine = own_paths.started(state, data) if on_affinity_rules(state) else []
    if len(mine) <= own_paths.CARRIED:
        raise Rejected("only a character with more than 2 paths chooses which to carry")
    if not state.own_swap:
        raise Rejected("paths are chosen at the end of a full rest, before the next fight or the next day")
    names = {n.lower(): t for t in mine for n in (t.id, t.name)}
    missing = [w for w in wanted if w.strip().lower() not in names]
    if missing:
        raise Rejected(f"no such path: {', '.join(missing)}; yours are {', '.join(t.name for t in mine)}")
    chosen = [names[w.strip().lower()] for w in wanted]
    if len(chosen) != own_paths.CARRIED or chosen[0] is chosen[1]:
        raise Rejected("choose 2 different paths")
    sim.emit("own_carried", {"paths": [t.id for t in chosen], "names": [t.name for t in chosen]})
    return chosen


def second_offer_key(name: str) -> str:
    """How `style_offered` records an affinity's second offer (MP2.S12)."""
    return f"{name}:2"


def own_offer_key(thing: OwnThing) -> str:
    """How `style_offered` records that an own thing was offered (MP3): by thing, as an affinity may have
    several."""
    return f"own:{thing.id}"


def first_pick(state: GameState, data: GameData) -> str | None:
    """The affinity whose one starting pick is the next offer; None for any other offer (a joined skill)."""
    if not state.one_start or not state.skill_offers or is_extra_pick(state):
        return None
    skills = by_id(data.skills)
    of = {skills[s].affinity for s in state.skill_offers[0] if s in skills}
    name = next(iter(of)) if len(of) == 1 else None
    held = {skills[s].affinity for s in state.skills if s in skills}
    if name is None or first_offer_key(name) not in state.style_offered:
        return None  # It woke since the last full rest, so this is another offer and its own is to come.
    owed = name in state.affinities and name not in held and name not in state.first_declined
    return name if owed else None


def is_extra_pick(state: GameState) -> bool:
    """Whether the first open offer is the one a Human's trait gives (D-309)."""
    return bool(state.skill_offers) and state.skill_offers[0] == state.people_offer


def open_offer(state: GameState) -> list[str]:
    """What the first open offer still holds: an offer waits while the story goes on (D-242), so the character
    may have learned one of its skills somewhere else."""
    return [s for s in state.skill_offers[0] if s not in state.skills] if state.skill_offers else []


def start_pool(state: GameState, data: GameData) -> list[str]:
    """What the starting pick now open may be rerolled to: all its affinity could offer. Rerolls have no
    limit, so each of these may be picked (D-245). Empty for every later offer: by then time has passed. The
    page takes all the picks at once (D-252), so none of these is in a Human's extra one, which has no reroll
    of its own."""
    name = first_pick(state, data)
    if name is None or state.minutes > 0 or state.skill_offers[0] in state.rest_offers:
        return []
    extra = state.people_offer or ()
    return [s for s in _taught_pool(state, data, name) if s not in extra]


def start_deals(state: GameState, data: GameData, seed: int) -> list[list[str]]:
    """The rest of that pool, dealt in threes from the character's own seed (ENG-03, D-245)."""
    offer = open_offer(state)
    rest = [s for s in start_pool(state, data) if s not in offer]
    return deal(seed, f"skills:{first_pick(state, data)}", rest, _OFFER_SIZE)


def can_decline(state: GameState) -> bool:
    """Whether the offer now open came with a full rest, so that the player may take none of it (D-232). The
    picks at a start, of a level and for big deeds can't be (D-214, D-223), unless nothing in one is new."""
    return bool(state.skill_offers) and (state.skill_offers[0] in state.rest_offers or not open_offer(state))


def pick_skill(sim: Simulation, skill_id: str) -> None:
    """The player's pick from the first open offer, or none of it where a full rest made the offer."""
    if skill_id == rare.DECLINE and can_decline(sim.state):
        first = first_pick(sim.state, sim.rules.data)
        sim.emit("skill_offer_declined", {"skills": list(sim.state.skill_offers[0]), "first": first})
        return
    if skill_id not in open_offer(sim.state) and skill_id not in start_pool(sim.state, sim.rules.data):
        raise Rejected(f"{skill_id} is not on offer")
    skill = _skill(sim.state, sim.rules.data, skill_id)
    sim.emit("skill_gained", {"skill": skill.id, "rank": 1, "rarity": skill.rarity, "from_offer": True})
    if not sim.state.skill_offers and sim.state.minutes == 0 and not sim.state.one_start:
        offer_extra_pick(sim)


def _absorb_affinity(sim: Simulation, target: str) -> None:
    listed = sim.rules.data.affinities
    if target not in (*listed.basic, *listed.rare):  # No command takes an unlisted affinity (D-012).
        raise Rejected(f"{target} is not an affinity the Ledger lists")
    if affinity.on(sim.state):  # Values, not ranks, rise on this ruleset, awake or hidden (MA.S2).
        refusal = affinity.cap_refusal(sim.state, sim.rules.data, target)
        if refusal:
            raise Rejected(refusal)
        affinity.raise_value(sim, target, sim.rules.data.affinity_rules.shard_points * 10, "shard")
        return
    rank = sim.state.affinities.get(target, 0)
    if rank >= affinity_cap(sim.state):
        raise Rejected(f"{target} is at its cap of {affinity_cap(sim.state)}")
    sim.emit("affinity_raised", {"affinity": target, "rank": rank + 1})


def _absorb_skill(sim: Simulation, target: str, rarity: str) -> None:
    state = sim.state
    skill = _skill(sim.state, sim.rules.data, target)
    if skill.cut and target not in state.skills:
        raise Rejected(f"{skill.name} is no longer taught")
    if target in state.forgotten:
        raise Rejected(f"{skill.name} was given up for good")
    if affinity.on(state) and target not in state.skills:  # The value gate (MA.S2).
        refusal = affinity.learn_refusal(state, sim.rules.data, skill, rarity)
        if refusal:
            raise Rejected(refusal)
    if skill.affinity is not None and state.affinities.get(skill.affinity, 0) < 1:
        raise Rejected(f"this needs rank 1 in the affinity {sim.rules.data.affinities.label(skill.affinity)}")
    rank = state.skills.get(target)
    if rank is None:
        sim.emit("skill_gained", {"skill": target, "rank": 1, "rarity": rarity})
        return
    if state.skill_rarity.get(target, skill.rarity) != rarity:
        raise Rejected("the shard's rarity does not match the skill")
    if rank >= MAX_SKILL_RANK:
        next_rarity = RARITIES[RARITIES.index(rarity) + 1] if rarity != RARITIES[-1] else None
        if next_rarity is None:
            raise Rejected(f"{target} cannot evolve further")
        if state.tier < _MIN_TIER_FOR_RARITY.get(next_rarity, 0):
            raise Rejected(f"{next_rarity} needs Tier {_MIN_TIER_FOR_RARITY[next_rarity]}")
        sim.emit("skill_gained", {"skill": target, "rank": 1, "rarity": next_rarity})
        return
    cap = rank_cap(state, sim.rules.data, skill)
    if rank >= cap:
        raise Rejected(f"{target} is at its cap of {cap}")
    sim.emit("skill_gained", {"skill": target, "rank": rank + 1, "rarity": rarity})


def absorb_shard(sim: Simulation, index: int) -> None:
    """Absorb one held shard by its place in the list. The Unwritten can do this too."""
    shards = sim.state.shards
    if not 0 <= index < len(shards):
        raise Rejected("there is no such shard")
    shard = shards[index]
    if shard.fragment:
        raise Rejected("a fragment must be fused before it can be absorbed")
    offered = [
        *(s for offer in sim.state.skill_offers for s in offer),
        sim.state.discovery_offer,
        *sim.state.lesson_offer,
    ]
    if shard.kind == "skill" and shard.target in offered and shard.target not in sim.state.skills:
        # Learned first from the shard, the offered pick would be spent on nothing or set its rank back.
        raise Rejected("that skill is on offer now; answer the offer first")
    if shard.kind == "affinity":
        _absorb_affinity(sim, shard.target)
    else:
        _absorb_skill(sim, shard.target, shard.rarity)
    sim.emit("shard_used", {"index": index})


def fragments_needed(state: GameState, data: GameData) -> int:
    """How many fragments of a kind make a shard for this character."""
    current = data.class_of(state.class_id)
    return current.fragments_to_fuse if current else _DEFAULT_FRAGMENTS


def fuse_fragments(sim: Simulation, kind: str, target: str) -> None:
    state = sim.state
    needed = fragments_needed(state, sim.rules.data)
    matches = [i for i, s in enumerate(state.shards) if s.fragment and s.kind == kind and s.target == target]
    if len(matches) < needed:
        raise Rejected(f"fusing takes {needed} fragments of a kind")
    rarity = state.shards[matches[0]].rarity
    skills: tuple[str, ...] = ()
    if kind == "skill":  # Fused skill fragments offer three of the element's skills (D-123).
        if state.shard_offer is not None:
            raise Rejected("pick a skill from the last fused fragments first")
        skills = shard_skills(state, sim.rules.data, target, rarity)
        if not skills:
            raise Rejected(
                f"no {rarity} {sim.rules.data.affinities.label(target)} skill can be taught by a shard yet"
            )
    for index in reversed(matches[:needed]):  # From the end, so earlier places stay valid.
        sim.emit("shard_used", {"index": index})
    if kind == "skill":
        offered = sim.rng.choose_distinct("world", skills, min(_OFFER_SIZE, len(skills)))
        sim.emit("shard_offered", {"element": target, "rarity": rarity, "skills": list(offered)})
        return
    sim.emit("shard_gained", {"kind": kind, "target": target, "rarity": rarity, "fragment": False})


def pick_shard_skill(sim: Simulation, skill: str) -> None:
    """Take one skill from fused skill fragments' offer: it becomes a skill shard to absorb (D-123)."""
    offer = sim.state.shard_offer
    if offer is None:
        raise Rejected("no fused fragments are waiting for a pick")
    if skill not in offer.skills:
        raise Rejected(f"pick one of: {', '.join(offer.skills)}")
    sim.emit("shard_offer_taken", {"skill": skill})
    sim.emit("shard_gained", {"kind": "skill", "target": skill, "rarity": offer.rarity, "fragment": False})


def random_skill_shard(sim: Simulation, element: str | None, rarity: str, reason: str) -> str | None:
    """A whole skill shard of a random catalogue skill (a closed core, an elite's remains; D-123). An element
    with none at that rarity falls back to every element's, and so does a rare one that is only woken by
    choice (`choosable_rare`) for a character without it (MP.S2)."""
    data = sim.rules.data
    closed = element in data.affinity_rules.choosable_rare and not sim.state.affinities.get(element or "")
    mine = partial(shard_skills, sim.state, data)  # Less what this character cannot learn yet.
    pool = mine(element, rarity) if element and not closed else ()
    if not pool:
        pool = tuple(s for a in data.affinities.basic for s in mine(a, rarity))
    if not pool:
        return None
    skill = sim.rng.choose_distinct("loot", pool, 1)[0]
    sim.emit("shard_gained", {"kind": "skill", "target": skill, "rarity": rarity, "fragment": False})
    return skill


def grant_title(sim: Simulation, title_id: str, witness: str) -> None:
    title = next((t for t in sim.rules.data.titles if t.id == title_id), None)
    if title is None:
        raise Rejected(f"unknown title: {title_id}")
    if title_id in sim.state.titles:
        raise Rejected(f"{title.name} is already earned")
    if title.needs_witness and witness == "none":
        raise Rejected(f"{title.name} needs a witness")
    sim.emit("title_earned", {"title": title.id, "stat": title.stat, "bonus": title.stat_bonus})


def is_open(evolution: Evolution) -> bool:
    """The class's open option: gated by a stat alone (D-117 (2))."""
    e = evolution
    return not (e.needs_affinity or e.needs_oath or e.needs_skill or e.needs_title)


def _unlocked(evolution: Evolution, state: GameState) -> bool:
    if is_open(evolution):
        return True  # Offered whatever the stats, so no one reaches Level 10 with no evolution (D-134).
    return (
        all(state.affinities.get(a, 0) >= rank for a, rank in evolution.needs_affinity.items())
        and all(state.stats.get(s, 0) >= value for s, value in evolution.needs_stat.items())
        and (evolution.needs_oath is None or evolution.needs_oath in state.oaths)
        and (evolution.needs_skill is None or evolution.needs_skill in state.skills)
        and (evolution.needs_title is None or evolution.needs_title in state.titles)
    )


def evolution_options(state: GameState, data: GameData) -> list[Evolution]:
    return [e for e in data.evolutions if e.from_class == state.class_id and _unlocked(e, state)]


def choose_evolution(sim: Simulation, evolution_id: str) -> None:
    options = evolution_options(sim.state, sim.rules.data)
    chosen = next((e for e in options if e.id == evolution_id), None)
    if not sim.state.needs_evolution or chosen is None:
        raise Rejected(f"{evolution_id} is not an option right now")
    sim.emit("class_evolved", {"class_id": chosen.id, "stat": chosen.primary, "bonus": _EVOLUTION_BONUS})


def gain_xp(sim: Simulation, amount: int, kind: str, reason: str, foe: str | None = None) -> bool:
    """Add XP and take every level it pays for, stopping at a tier's gate (D-037). True if a level came.

    In a fight the levels wait for its end (`settle_levels`), so no pick or point is asked mid-fight (D-080).
    """
    sim.emit("xp_gained", {"amount": amount, "kind": kind, "reason": reason, **({"foe": foe} if foe else {})})
    return settle_levels(sim)


def settle_levels(sim: Simulation) -> bool:
    """Take every level (or Renown step, D-119) the XP held pays for, outside a fight. True if one came."""
    state = sim.state
    if state.fight is not None:
        return False
    leveled = False
    while state.unwritten and state.renown < state.renown_cap and state.xp >= state.xp_bar:
        renown_up(sim)
        leveled = True
    while state.level % 10 != 0 and state.xp >= state.xp_bar:
        level_up(sim)
        leveled = True
    return leveled


def plain_strike(state: GameState, data: GameData, tier: int) -> dict[str, Any]:
    """What a standard foe's plain strike takes from the character once they are of this tier, through the
    armour they wear, for the line a level-up shows (D-222)."""
    table = data.combat
    points = next(i.damage_percent for i in table.intents if i.damage_percent and not i.guards)
    armour = data.item_of(state.equipped.get("armour", ""))
    block = points - gear.after_armour(state, data, armour, points) if armour is not None else 0
    found = {"tier": tier, "hp": table.blow_cost(tier, max(0, points - block))}
    return {**found, "armour": True} if block else found


def _tougher(sim: Simulation, tier: int, gains: Mapping[Any, int] | None = None) -> dict[str, Any]:
    """What one more step does to the character's HP and to their attack, for the player to see (D-222)."""
    vigor = (gains or {}).get("vigor", 0)
    was = sim.state.max_hp
    grown = was + HP_PER_VIGOR * vigor + HP_PER_STEP
    return {
        "max_hp": [was, grown],
        "strike": plain_strike(sim.state, sim.rules.data, tier),
        "attack": foe_hp.next_hit(sim.state, sim.rules.data, gains or {}),
    }


def _grown(state: GameState, gains: Mapping[Any, int]) -> dict[str, Any]:
    """Mana, stamina and each stat a level raises, before and after, for the level's page (MF18.S6b)."""
    stats = {s: [n, n + gains.get(s, 0)] for s, n in state.stats.items()}
    after = {"level": state.level + 1, "stats": {s: now for s, (_, now) in stats.items()}}
    grown = state.model_copy(update=after)
    return {
        "max_mana": [state.max_mana, grown.max_mana],
        "max_stamina": [state.max_stamina, grown.max_stamina],
        "stats": {str(s): row for s, row in stats.items() if row[0] != row[1]},
    }


def renown_up(sim: Simulation) -> None:
    """An Unwritten step: pools grow as for a level (through `steps`) and a free point, but no class gains
    and no class skills (D-119)."""
    state = sim.state
    sim.emit(
        "renown_gained",
        {
            "renown": state.renown + 1,
            "xp_spent": state.xp_bar,
            "free_points": sim.rules.data.rewards.level_gains.free_points,
            **_tougher(sim, state.tier),
        },
    )


def cross(sim: Simulation) -> None:
    """A Crossing passed: the Unwritten's tier rises one, a Talent facet may come, and past the first the
    held Renown step is taken as a level is after a Trial. No branch (D-119)."""
    state = sim.state
    old_tier = state.tier
    first = state.renown_tier == 0
    strike = plain_strike(state, sim.rules.data, old_tier + 1)
    sim.emit("crossed", {"tier": old_tier + 1, "strike": strike})
    talents.gain_facets(sim, old_tier)
    if not first and state.xp >= state.xp_bar:
        renown_up(sim)
    settle_levels(sim)


def level_up(sim: Simulation) -> None:
    state = sim.state
    old_tier = state.tier
    table = sim.rules.data.rewards
    cls = sim.rules.data.class_of(state.class_id)
    gains = (
        {cls.primary: table.level_gains.primary, cls.secondary: table.level_gains.secondary} if cls else {}
    )
    if affinity.on(state):  # The top two awake affinities' stats (MA.S1).
        gains = affinity.stat_gains(state, sim.rules.data)
    sim.emit(
        "level_up",
        {
            "level": state.level + 1,
            "xp_spent": state.xp_bar,
            "gains": gains,
            "free_points": table.level_gains.free_points,
            **_tougher(sim, tier_at(state.level + 1), gains),
            **_grown(state, gains),
            **(mixes.changed(state, sim.rules.data) if state.level % 10 == 0 else {}),  # A new tier.
        },
    )
    talents.gain_facets(sim, old_tier)
    if affinity.on(state) and state.tier > old_tier:  # The awake cap grew: a waiting value wakes (MA.S5).
        affinity.maybe_wake(sim, "tier")
    offer_paths(sim)  # Before the skill offer, as the spec orders.
    if not sim.state.path_offers:
        offer_skills(sim)  # With a path offer open, `choose_path` makes this offer (D-101 (3)).
    offer_branches(sim)
