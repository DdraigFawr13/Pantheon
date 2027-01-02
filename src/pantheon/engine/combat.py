"""Fights in exchanges, Downed, Last Breath and Reckonings (`world/power_tiers.md`; assumptions in D-039).

Each exchange the player moves, the engine rolls, and the foes' shown intents land. Every number is engine
data; the narrator only describes the result (ENG-01, GAME-03).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Any

from pantheon.engine import (
    adapted_talents,
    allies,
    ally_parts,
    bestiary,
    casting,
    clever_moves,
    comeback,
    companion,
    effects,
    equipment,
    fight_tricks,
    foe_hp,
    gear,
    ground,
    grudges,
    in_hand,
    jobs,
    legend_fights,
    legend_people,
    legend_rolls,
    loop_foes,
    new_talents,
    own,
    own_paths,
    own_talents,
    prices,
    rare,
    rare_field,
    rare_foes,
    rare_story,
    settle,
    skill_growth,
    talent_moves,
    talent_ways,
    talents,
    told_time,
    vows,
    way_out,
    weapon_magic,
)
from pantheon.engine.affinity import on as affinity_on
from pantheon.engine.affinity import stat_gains as affinity_gains
from pantheon.engine.branches import added_condition
from pantheon.engine.calendar import hour_of
from pantheon.engine.checks import Outcome, adds
from pantheon.engine.fight_tricks import FightTrick
from pantheon.engine.loot import pay_kills, victory_loot
from pantheon.engine.magic import (
    CLEAN,
    HELD,
    aftermaths,
    apply_condition,
    attack_affinities,
    blow_cut,
    bolt_targets,
    extra_count,
    guarding,
    has_effect,
    hit_conditions,
    hit_length,
    hits_after_modifiers,
    leave_marks,
    mend_size,
    no_blow_words,
    own_rule_marks,
    pair_ends,
    rider_effect,
    second_marks,
    size_of,
    spend_lent,
    strike_plus,
    tick_conditions,
    wake,
    weak_to,
)
from pantheon.engine.oaths import gifts_of, has_gift, strongest
from pantheon.engine.progression import settle_levels
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import (
    AWAY,
    HP_PER_VIGOR,
    RUSHES,
    STATS,
    WON,
    Fight,
    Foe,
    GameState,
    Grudge,
    Tie,
)
from pantheon.engine.talents_held import working
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.traits import next_momentum, trait_of
from pantheon.engine.unique import fights as unique_fights
from pantheon.engine.unique import kept as unique_kept
from pantheon.world.schemas import GameData, Skill

INJURY_AMOUNT = 10
_LANDED = {Outcome.SUCCESS_AT_COST, Outcome.FAILURE}
# What the exchange's end tells of the character's own (MP.S2, MP2.S7, MP3).
GATHERED = ("count_changed", "shell_changed", "own_changed", "meal_eaten")


def _draw_intent(sim: Simulation, kind: str | None = None) -> str:
    """Draw an intent kind: from the foe kind's own weights when it has them (D-116), else the shared list."""
    data = sim.rules.data
    own = data.foe_of(kind)
    weights = [(i.kind, i.weight) for i in own.intents] if own and own.intents else []
    weights = weights or [(i.id, i.weight) for i in data.combat.intents]
    roll = sim.rng.roll("combat", sum(w for _, w in weights))
    for intent_id, weight in weights:
        roll -= weight
        if roll <= 0:
            return intent_id
    raise AssertionError("weights add up to the roll's range")  # pragma: no cover


# What the narrator is told of an ambush (D-240).
CAUGHT = "No foe has seen the character coming, so none strikes in the first exchange."


def intent_label(data: GameData, intent_id: str, kind: str | None = None) -> str:
    """How an intent shows: the foe kind's own words for it (D-116), else the shared label."""
    own = data.foe_of(kind)
    words = next((i.label for i in own.intents if i.kind == intent_id), None) if own else None
    return words or next(i.label for i in data.combat.intents if i.id == intent_id)


def start_fight(
    sim: Simulation,
    foes: Iterable[tuple[str, int, str]],
    ambush: bool = False,
    tracked: bool = False,
    affinities: Sequence[str | None] = (),
    kinds: Sequence[str | None] = (),
    creatures: Sequence[str | None] = (),
    grudge: Grudge | None = None,
    was: Sequence[str | None] = (),
    trial: int | None = None,
    own_foes: Sequence[tuple[str, bool]] = (),
    beside: Sequence[dict[str, Any]] = (),
    stays_out: Sequence[str] = (),
) -> dict[str, Any]:
    """`trial`: the fight way of a Trial (D-233), and the percent of its HP its foe starts with. The character
    is alone in it, and its foe counts for nothing else.
    `was` is each foe's threat before the character's plan weakened it (D-232).
    `creatures` names what each foe is, for the bestiary; None, or none given, is a person (MF.S3).
    `grudge` marks the one foe as come back, with its extra hits (MF.S7).
    `own_foes`, in a loop story's rift: which of its own foes each is, and whether it is `unpaid` (D-264).
    `beside`: who fights with the character for this fight alone (`allies.come_along`), and `stays_out` who
    is there and does not (MF22.S14)."""
    state, table = sim.state, sim.rules.data.combat
    listed = list(foes)
    named = sim.rules.data.affinities.all_named()
    for affinity in affinities:
        if affinity is not None and affinity not in named:
            raise Rejected(f"a foe's affinity must be one of {list(named)}")  # Magic S3: the foe's element.
    if state.fight is not None:
        raise Rejected("a fight is already on")
    if not 1 <= len(listed) <= table.max_foes:
        raise Rejected(f"a fight has 1 to {table.max_foes} foes")
    for name, tier, threat in listed:
        if threat not in table.threats:
            raise Rejected(f"threat must be one of {sorted(table.threats)}")
        if tier > state.tier + table.max_tier_above:
            raise Rejected(f"{name} is too far above this character's tier to fight in exchanges")
    fighters = list(beside) if trial is None else []
    own_ally = companion.fighter(state, sim.rules.data) if trial is None else None
    fighters = [own_ally, *fighters] if own_ally is not None else fighters
    ally = fighters[0] if fighters else None
    more = companion.one_more([t for _, _, t in listed], table.max_foes - len(listed)) if ally else None
    if more is not None:  # A near equal at the character's side brings one more foe (D-170).
        name, tier, threat = listed[more]
        listed.append((companion.another(name), tier, threat))
        affinities, kinds, creatures = (
            [*(list(row) + [None] * len(listed))[: len(listed) - 1], row[more] if more < len(row) else None]
            for row in (affinities, kinds, creatures)
        )
    rules = sim.rules.data.companions
    tougher = rules.tougher if ally and more is None and rules is not None else 1
    # Each one past the first beside the character makes every foe tougher by a part of its HP (D-322).
    part = rules.allies.more_hp * (len(fighters) - 1) if rules and rules.allies and fighters else 0

    def _full(hits: int, tier: int) -> dict[str, int]:  # HP for each of its hits, by its tier (MF9.S3).
        size = table.hit_hp_at(tier)
        # What a foe gains for those beside the character is sized by what they can do: one a Tier above them
        # gains hits of their own tier (D-322).
        theirs = min(size, table.hit_hp_at(ally["tier"])) if ally else size
        whole = hits * size + hits * theirs * ((tougher - 1) * 100 + part) // 100
        return {"hp": whole, "max_hp": whole, "hit_hp": size}

    drawn = [
        {
            "id": f"f{number}",
            "name": name,
            "tier": tier,
            "threat": threat,
            **_full(table.threats[threat].hits + (grudge.extra_hits if grudge else 0), tier),
            "intent": _draw_intent(sim, kinds[number - 1] if number <= len(kinds) else None),
            **(
                {"affinity": affinities[number - 1]}
                if number <= len(affinities) and affinities[number - 1]
                else {}
            ),
            **({"kind": kinds[number - 1]} if number <= len(kinds) and kinds[number - 1] else {}),
            **(
                {"creature": bestiary.key_of(creatures[number - 1] or "")}
                if number <= len(creatures) and creatures[number - 1]
                else {}
            ),
            # It pays no XP or loot and counts toward nothing, so a companion never earns the player more.
            **(
                {"extra": True, "xp_paid": True, "learned": True}
                if trial is not None or (more is not None and number == len(listed))
                else {}
            ),
            **(
                {"unpaid": True, "xp_paid": True, "learned": True}
                if number <= len(own_foes) and own_foes[number - 1][1]
                else {}
            ),
            **(
                {"own_foe": own_foes[number - 1][0]}
                if number <= len(own_foes) and own_foes[number - 1][0]
                else {}
            ),
            **({"grudge": grudge.id} if grudge else {}),
            **({"was": was[number - 1]} if number <= len(was) and was[number - 1] else {}),
        }
        for number, (name, tier, threat) in enumerate(listed, 1)
    ]
    if trial is not None:
        for row in drawn:
            row["hp"] = math.ceil(int(str(row["max_hp"])) * trial / 100)
    sim.emit(
        "fight_started",
        {
            "foes": drawn,
            **({"trial": True} if trial is not None else {}),
            **({"ambush": True} if ambush else {}),
            **({"tracked": True} if tracked else {}),
            **({"ally": ally, "tougher": more is None} if ally else {}),
            **({"more_allies": fighters[1:]} if fighters[1:] else {}),
            **({"stays_out": list(stays_out)} if stays_out else {}),
        },
    )
    effects.ready_counts(sim)
    talent_ways.fight_begins(sim)
    own.started(sim)
    own_talents.started(sim)
    adapted_talents.started(sim)
    if trial is None:
        legend_people.started(sim)
    see_ahead(sim)
    bestiary.meet(
        sim,
        [
            (
                creature,
                listed[n][1],
                affinities[n] if n < len(affinities) else None,
                kinds[n] if n < len(kinds) else None,
            )
            for n, creature in enumerate(creatures)
            if creature and n != (len(listed) - 1 if more is not None else None)
        ],
    )
    notes = [f"{CAUGHT} The next move is free of blows, so offer ways to use it."] if ambush else []
    if ally is not None:
        grew = [f"{listed[-1][0]} is there too"] if more is not None else []
        grew += ["every foe has more HP than usual"] if more is None or part else []
        names = " and ".join(f["name"] for f in fighters)
        fight_word = "fights" if len(fighters) == 1 else "fight"
        notes.append(f"{names} {fight_word} beside the character, so {' and '.join(grew)}.")
    return {"foes": len(drawn), **({"note": " ".join(notes)} if notes else {})}


def come_back(sim: Simulation) -> dict[str, Any]:
    """The character is back in a fight they left by a way that leads back into it (Back Way, MF16.S10c)."""
    comeback.start(sim, lambda kind: _draw_intent(sim, kind))
    see_ahead(sim)
    fight = sim.state.fight
    assert fight is not None
    return {"foes": len(fight.standing), "note": f"The same fight goes on. {CAUGHT}"}


def foe_of(fight: Fight, target: str | None, far: Sequence[str] = ()) -> Foe:
    """The foe a move is aimed at, or Rejected. `far`: those out of reach that this attack gets to (MP3)."""
    within = [f for f in fight.standing if f in fight.reachable or f.id in far]
    foe = next((f for f in within if f.id == target), None)
    if foe is None and not within:
        where = "too far off" if any(f.far or f.blown for f in fight.standing) else "out of the world"
        where = _apart(fight) if any(f.walled for f in fight.standing) else where
        where = "under water" if any(f.under for f in fight.standing) else where
        where = "on your side" if all(f.ours for f in fight.standing) else where
        raise Rejected(f"every foe is {where} this turn; guard, cast on yourself or flee")
    if foe is None:
        raise Rejected(f"target must be one of {[f.id for f in within]}")
    return foe


def _apart(fight: Fight) -> str:
    walled = next(f for f in fight.standing if f.walled)
    return "cut off from you" if rare_foes.no_wall(fight, walled) else "behind a wall"


def move_terms(
    state: GameState, data: GameData, move: str, target: str | None, skill: Skill | None = None
) -> tuple[str, int]:
    """The difficulty and challenge tier of a move. The engine sets both, never the narrator (ENG-02).

    A cast rolls like an attack on its target foe; a Mend is Routine at the character's own tier (magic S1).
    """
    fight, table = state.fight, data.combat
    if fight is None:
        raise Rejected("there is no fight")
    if move == "cast" and skill is not None and skill.form == "mend":
        return "routine", state.tier
    if move in ("attack", "cast", "study", "settle"):
        foe = foe_of(fight, target, _further(state, data, move, skill))
        return table.threats[foe.threat].difficulty, foe.tier
    highest = max(f.tier for f in fight.standing)
    return (table.guard_difficulty if move == "guard" else table.flee_difficulty), highest


def _further(state: GameState, data: GameData, move: str, skill: Skill | None) -> Sequence[str]:
    """The foes out of reach that this move gets to all the same."""
    if move == "settle":
        return own.heard(state, data)
    return own.reached(state, data, skill) if move == "attack" else ()


def _blow_percent(sim: Simulation, foe: Foe) -> int:
    return blow_percent(sim.state, sim.rules.data, foe)


def blow_percent(state: GameState, data: GameData, foe: Foe) -> int:
    """What the foe's shown blow costs, before the character's own block; nothing for a heavy attack that is
    sure to miss (Learn the Blow, D-257)."""
    return 0 if new_talents.misses_all(state, data, foe) else _whole_blow(state, data, foe)


def _whole_blow(state: GameState, data: GameData, foe: Foe) -> int:
    """What the foe's shown blow costs, before the character's own block, in points: percents of the HP that
    `blow_hp` gives the character's tier (D-222)."""
    table = data.combat
    intent = next(i for i in table.intents if i.id == foe.intent)
    stopped = (
        foe.far
        or foe.walled
        or foe.blown
        or foe.under
        or foe.ours
        or foe.foiled
        or has_effect(data, foe, "no_blow")
    )  # Held, frightened, asleep.
    stopped = stopped or rare_field.out_of_reach(state) or rare_field.elsewhere(state)  # D-208.
    stopped = stopped or (state.fight is not None and state.fight.caught)  # D-240.
    if intent.damage_percent == 0 or stopped:
        return 0
    percent = _points(state, data, foe)
    if (weak := own.weak(state, data)) and _shrunk(state, data, foe, percent) <= weak:
        return 0  # Thick Hide (MF16).
    trait = trait_of(state, data)
    fight = state.fight
    if trait and fight and fight.cursed == foe.id:
        percent = max(0, percent - trait.curse_damage_percent)  # Malediction: the cursed foe's blows weaken.
    armour = data.item_of(state.equipped.get("armour", ""))
    if armour is not None and not own.unarmoured(state, data):
        percent = gear.after_armour(state, data, armour, percent)
    if fight and fight.wall:
        percent = max(0, percent - fight.wall)  # A Wall left standing from last exchange (magic S1).
    if fight:  # A `bonus` defence effect (Bulwark), and the foe's slowed or weakened conditions (D-102).
        percent = max(0, percent - sum(n for _, n in effects.bonus_of(fight, "defence")))
        percent = max(0, percent - own.defence_bonus(state, data) - own.blow_cut(state, data, foe))  # MP3.
        percent = max(0, percent - own_talents.defence_bonus(state, data))
    percent = max(0, percent - blow_cut(data, foe))
    if has_effect(data, foe, "half_blow"):
        percent //= 2  # Blinded: the blow is halved, rounded down, after every cut (magic S3).
    percent = adapted_talents.distrusts(state, data, foe, own.blow(state, data, foe, percent))
    percent = weapon_magic.past_shield(state, data, percent)
    return unique_kept.blow(state, data, foe, percent)  # D-261.


def _shrunk(state: GameState, data: GameData, foe: Foe, points: int) -> int:
    """The foe's blow once all that halves or quarters it has, and nothing else."""
    points = points // 2 if has_effect(data, foe, "half_blow") else points
    points = adapted_talents.distrusts(state, data, foe, own.blow(state, data, foe, points))
    return weapon_magic.past_shield(state, data, points)


def _points(state: GameState, data: GameData, foe: Foe) -> int:
    """The foe's own blow, before anything cuts it (D-222): sized by its threat (minions hit softer, D-080
    (2)) and its tier's HP, to the nearest point, a half rounded down. From a tier above, it has a cap."""
    table = data.combat
    size, whole = table.shown_blow(foe.intent, foe.threat, foe.tier), 100 * table.hp_at(state.tier)
    points = max(1, (2 * size + whole - 1) // (2 * whole))
    if foe.tier > state.tier:
        most = state.max_hp * table.blow_cap_percent // 100
        points = min(points, max(1, 100 * most // table.hp_at(state.tier)))
    return points


def _hurt(sim: Simulation, percent: int, reason: str) -> tuple[int, str]:
    """The blows land. A `hold` keeps their harm for later (MP2.S10), else a shell goes first (MP2.S7).
    Returns the HP lost, and the words for what is held."""
    state, data = sim.state, sim.rules.data
    whole = own.cap(state, data, data.combat.blow_cost(state.tier, percent))
    amount, held = effects.withhold(sim, whole)
    left, piled = unique_fights.sand(sim, effects.soak(sim, amount))  # D-261.
    left, paid = own.pays_hp(sim, left)  # Mana Shield (MF15.S3).
    return _lose(sim, left, "exchange", reason), " ".join(w for w in (held, piled, *paid) if w)


def _lose(sim: Simulation, amount: int, source: str, reason: str) -> int:
    """HP lost to blows, or to held harm as it comes off: what saves from a Down is tried first."""
    state = sim.state
    amount = min(rare_story.share_harm(sim, amount), state.hp)  # Blood Kin takes half first (D-208).
    stand = talents.stand_ready(state, sim.rules.data) if amount and amount >= state.hp else None
    if stand is not None:
        # Unfallen: a blow that would Down the character leaves 1 HP instead, `saves` times a fight (D-084).
        sim.emit("last_stand", {"talent": stand.id, "name": stand.label})
        amount = state.hp - 1
    held = effects.sustaining(state.fight) if state.fight is not None else None
    if amount and amount >= state.hp and held is not None:
        # Sustain (Life): once a fight, after any Unfallen save, a blow that would Down leaves 1 HP (D-103).
        sim.emit(
            "sustain_used",
            {"effect": held.effect, "name": held.name, "tag": effects.tag_of(sim.rules.data, held)},
        )
        amount = state.hp - 1
    if amount and amount >= state.hp:
        amount = effects.downed_by(sim, amount)  # A `downed` trigger (D-128), after Unfallen and Sustain.
    if amount and amount >= state.hp and (left := own.saved(sim)) is not None:
        amount = state.hp - left  # A skill's own rule (MF16).
    if amount and amount >= state.hp:
        amount = legend_fights.stay_up(sim, amount)  # A Skill for a Life, after what costs nothing (D-207).
    if amount:
        sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": source, "reason": reason})
    if amount and state.hp == 0:
        weapon_magic.end(sim, "you went down")
        sim.emit("downed", {"reason": reason})
        effects.stance_falls(sim)
    if amount and source == "exchange" and state.finishes and not own.unarmoured(state, sim.rules.data):
        equipment.trigger(sim, "armour")
    if source in ("exchange", effects.HARM):
        new_talents.hurt(sim, amount)  # Mana from Pain (D-257).
    return amount


def brought_down(sim: Simulation, reason: str) -> None:
    """A rule ends the character's last turn: they lose all the HP they have, unless something else saves
    them (Last Breath, MF16)."""
    _lose(sim, sim.state.hp, own.SOURCE, reason)


def _regen(spent: int, maximum: int, percent: int) -> int:
    return min(spent, math.ceil(maximum * percent / 100))


def _oath_regen(
    sim: Simulation, dropped: int = 0, fled: bool = False, regen: dict[str, int] | None = None
) -> dict[str, int]:
    """An Oath's `regen` and `harvest` gifts at the exchange's end, above 0 HP, capped at what was spent
    (D-059). Harvest counts each foe the player's attack brought to 0 hits this exchange; none on a flight.
    `regen` is what the exchange itself gives back of each pool, in percent, paid first, so the two never
    pass the maximum."""
    state, data = sim.state, sim.rules.data
    if state.hp <= 0:
        return {}
    gifts = gifts_of(state, data)
    percent = sum(int(g.params["percent"]) for _, g in gifts if g.kind == "regen")
    pools = 0
    if dropped and not fled:
        harvest = strongest(state, data, "harvest", "percent")
        percent += harvest * dropped
        restores = any(g.kind == "harvest" and g.params.get("restores_pools") for _, g in gifts)
        if restores and not state.exhausted:
            pools = harvest * dropped

    def pool(name: str, spent: int, maximum: int) -> int:
        spent = max(spent, 0)
        first = _regen(spent, maximum, (regen or {}).get(name, 0))
        return _regen(spent - first, maximum, pools) if pools else 0

    gained = {
        "hp": _regen(state.mendable, state.max_hp, percent) if percent else 0,
        "mana": pool("mana", state.mana_spent, state.max_mana),
        "stamina": pool("stamina", state.stamina_spent, state.max_stamina),
    }
    return gained if any(gained.values()) else {}


def _then(data: GameData, intent_id: str) -> str | None:
    """The intent that always follows this one: a guard shows a heavy blow next (D-080 (4))."""
    return next(i.then for i in data.combat.intents if i.id == intent_id)


def _next_intent(sim: Simulation, foe: Foe, used: list[str]) -> str:
    """A foe's next intent, once every rule has had its say."""
    intent = own.means(sim.state, sim.rules.data, foe, _has_in_mind(sim, foe, used))
    return unique_kept.means(sim.state, foe, intent)  # D-261.


def _has_in_mind(sim: Simulation, foe: Foe, used: list[str]) -> str:
    """The first foreseen one if Omens drew any, else the one its intent leads to, else a
    fresh draw (Intent sight)."""
    if foe.intent_queue:
        used.append(foe.id)
    if foe.own.get(RUSHES):  # It saw a long spell begin (D-210).
        return casting.HEAVY
    if new_talents.hesitates(sim.state, foe):  # Talk While You Fight (D-257).
        return next(i.id for i in sim.rules.data.combat.intents if i.guards)
    if adapted_talents.goads(sim.state, foe):  # Cutting Words (D-216).
        return _angry_intent(sim, foe)
    if foe.intent_queue:
        return foe.intent_queue[0]
    return _then(sim.rules.data, foe.intent) or _draw_intent(sim, foe.kind)


def _angry_intent(sim: Simulation, foe: Foe) -> str:
    """The attack a foe already had in mind, or one by the shared weights: never a guard."""
    blows = [i for i in sim.rules.data.combat.intents if i.damage_percent and not i.guards]
    planned = foe.intent_queue[0] if foe.intent_queue else _then(sim.rules.data, foe.intent)
    if planned in {i.id for i in blows}:
        return str(planned)
    roll = sim.rng.roll("combat", sum(i.weight for i in blows))
    for intent in blows:
        roll -= intent.weight
        if roll <= 0:
            return intent.id
    raise AssertionError("some intent is a blow")


def _end_exchange(
    sim: Simulation,
    ended: str | None,
    momentum: int = 0,
    attacked: bool = False,
    dropped: int = 0,
    struck: bool = False,
    walled: bool = False,
    hitters: Sequence[Foe] = (),
    hurt: int = 0,
    talent: dict[str, dict[str, Any]] | None = None,
    target: str | None = None,
    settling: bool = False,
    act: str = "",
    opened: int = 0,
    blocked: bool = False,
) -> int:
    """Close the exchange; returns the HP a `regrow` mended at its end. `talent`: the new Talent kinds' fight
    marks, by Talent id (D-156). `target`: the foe the player aimed at, for the companion (MF.S6), who holds
    back while the character is `settling` one (D-189). `act`: what the move was, and `opened`: where its
    events begin, for the affinities' own paths (MP3). `blocked`: it was spent on a block that held
    at least in part (After a Block, D-258)."""
    state = sim.state
    assert state.fight is not None
    begun = len(sim.events)
    legend_rolls.felt(sim, hitters, hurt)
    dropped += effects.retaliate(sim, [f for f in hitters if f.hp]) if not ended else 0
    if not ended:
        effects.stance_strikers(sim, [f for f in hitters if f.hp])
        ground.end(sim, act, [f for f in hitters if f.hp])  # MP2.S12.
    dropped += effects.tethered(sim, hurt) if not ended else 0
    dropped += effects.triggered(sim, [f for f in hitters if f.hp]) if not ended else 0
    dropped += effects.land_due(sim) if not ended else 0  # What waited for this turn (MP2.S9).
    frozen = rare_field.seen(sim, act) if not ended else []
    dropped += rare_field.end(sim, act, _lose) if not ended else 0  # D-208.
    if not ended and state.fight.standing:  # If the fight is won, `pay_debts` takes it, never the last HP.
        _lose(sim, effects.harm_due(sim), effects.HARM, "held harm")  # MP2.S10.
    effects.share(sim, begun)  # What the character's effects just put on a tied foe (MP2.S8).
    dropped += effects.summoned(sim) if not ended else 0
    dropped += effects.body_strikes(sim) if not ended and not settling else 0  # As the companion holds back.
    if not ended:
        companion.act(sim, target, not settling)  # A foe they fell is not counted in `dropped` (D-170).
        allies.act(sim, target, not settling)  # And whoever else fights beside the character (MF22.S14).
        effects.gather(sim)  # Low Water (MP.S2).
        effects.scar(sim, hurt)  # MP2.S10.
        dropped += own.end(sim, act, hurt, hitters, opened)  # Each affinity's own paths (MP3).
        felled, breach = rare_foes.end(sim, act, [f for f in hitters if f.hp])  # One Law (D-208).
        dropped += felled
        if breach and state.fight.standing:
            _lose(sim, math.ceil(state.max_hp * breach / 100), own.SOURCE, "Breaking the law")
        dropped += unique_fights.ends(sim, opened, hitters, hurt)  # D-261.
    casting.end(sim, bool(ended))  # D-210.
    regrown = effects.regrow(sim) if not ended else 0
    if not ended:
        effects.stance_price(sim)
    fielded = effects.fields(state.fight) if not ended else []
    grips = not ended and ground.closing(sim)
    returning = aftermaths(sim)
    # Before the victory test (Build rules, Conditions).
    ticking = len(sim.events)
    ticked, burned = tick_conditions(sim, lambda foe, condition: own.ticks(sim, foe, condition))
    ran_out = {(p["foe"], p["condition"]) for t, p in sim.events[ticking:] if t == "condition_ended"}
    dropped += unique_fights.ticked(sim, ticking) if not ended else 0
    if not ended:
        effects.tend_shell(sim)  # After burning, so what it felled counts (MP2.S7).
    marks = own.after_tick(sim, opened) if not ended else []
    talent_ways.remember(sim, [f for f in state.fight.foes if f.settled and not f.before])  # Lingers (D-257).
    leaps = talent_moves.jumps(sim, ran_out) if not ended else []
    stung, heirs = new_talents.stings(sim, sorted(ran_out)) if not ended else (0, [])  # D-257.
    dropped += stung
    ticked = {**ticked, **effects.tick(state.fight)}
    dropped += burned
    pay_kills(sim)  # Each foe's XP as it falls (D-080 (8)).
    jobs.fallen(sim)
    bestiary.learn_fallen(sim)
    wall = {"wall": 0} if state.fight.wall and not walled else {}
    result = ended or (None if state.fight.standing else settle.won_as(state.fight))
    used: list[str] = []
    intents = {} if result else {f.id: _next_intent(sim, f, used) for f in state.fight.standing}
    regen = {pool: prices.back_percent(state, sim.rules.data, pool) for pool in ("mana", "stamina")}  # D-256.
    oath_regen = _oath_regen(sim, dropped, ended == "fled", regen)
    gifts = gifts_of(state, sim.rules.data) if oath_regen or struck else []
    named = [g.name for _, g in gifts if g.kind == "regen"]
    harvests = [g.name for _, g in gifts if g.kind == "harvest"]
    if harvests and dropped and ended != "fled":
        named.append(harvests[-1])  # The highest level's harvest is the one that ran.
    sim.emit(
        "exchange_ended",
        {
            "mana_regen": _regen(state.mana_spent, state.max_mana, regen["mana"]),
            "stamina_regen": _regen(state.stamina_spent, state.max_stamina, regen["stamina"]),
            "intents": intents,
            "momentum": momentum,
            "attacked": attacked,
            **({"blocked": True} if blocked else {}),
            **({"talents": talent} if talent else {}),
            **({"oath_regen": oath_regen} if oath_regen else {}),
            **ticked,
            **wall,
            **({"foreseen_used": used} if used else {}),
            **({"oath_gifts": named} if oath_regen else {}),
            **(
                {"struck": True, "struck_by": next(o.name for o, g in gifts if g.kind == "first_strike")}
                if struck
                else {}
            ),
        },
    )
    if not result:
        leave_marks(sim, returning)
        effects.field_foes(sim, fielded)  # After the tick, so the condition bites next exchange (D-128).
        if grips:
            ground.take_hold(sim)
        own.land(sim, marks)
        talent_moves.jump(sim, leaps)
        new_talents.hand_on(sim, heirs)
        see_ahead(sim)
        rare_field.opening(sim, frozen)
    unique_fights.closes(sim, result)  # D-261.
    if result:
        casting.over(sim, "over")
        rare_field.fight_over(sim)
        effects.pay_debts(sim)
        if result in WON:
            own.won(sim)
            own_talents.won(sim)
            legend_rolls.teach(sim)
            victory_loot(sim)
            gear.won(sim, state.fight)
            rare.beaten(sim)
        companion.fight_over(sim, result)
        fight = state.fight
        own_talents.fight_ending(sim)
        talent_ways.fight_ends(sim, result in WON)
        legend_people.fight_ending(sim, result)
        vows.fight_ending(sim, result)
        comeback.keep(sim, result)
        sim.emit("fight_ended", {"result": result})
        if result in WON:
            in_hand.fight_over(sim)
        loop_foes.fight_over(sim, fight)
        grudges.fight_over(sim, fight, result)
        rare_foes.fight_over(sim, fight, result)
        rare_story.fight_ending(sim)
        settle_levels(sim)  # Levels earned in the fight come once it is over (D-080).
    return regrown


def _next_intents(sim: Simulation) -> str:
    fight = sim.state.fight
    if fight is None or (sim.state.in_trial_fight and sim.state.downed):  # A fall ends it at once (D-233).
        return "The fight is over."
    data = sim.rules.data
    shown = "; ".join(f"{f.name} now shows {intent_label(data, f.intent, f.kind)}" for f in fight.standing)
    return f"{shown}. Show this at the end of the scene."


def _taken(name: str, lost: int, left: int, how: str = "") -> str:
    """What an attack took from a foe, and what it has left, in HP."""
    if not left:
        return f"{name} is down."
    return f"{name} loses {f'{lost} HP{how}' if lost else 'no HP'} and has {left} left."


def guards(data: GameData, foe: Foe) -> bool:
    return _guarded(data, foe)


def plain_hit(sim: Simulation, foe: Foe, name: str) -> str:
    """1 hit that a Talent does by itself. Returns the words."""
    with sim.rolling(None):  # Not the hit of the roll it comes with: the character's best.
        landed, _ = _land(sim, foe, 1, None, {"source": "talent", "tag": name})
    return _taken(foe.name, landed.damage, foe.hp, f" from {name}")


def _guarded(data: GameData, foe: Foe) -> bool:
    """A foe's guard intent takes a hit off attacks, unless it is held or shaken."""
    return guarding(data, foe)


def _element_named(data: GameData, foe: Foe, mine: list[str], element: str | None) -> str | None:
    """Which of the skill's elements the foe was weak to, or resisted, for the summary and `foe_hit`."""
    if element == "weak":
        return next(a for a in mine if a in weak_to(data, foe))
    return mine[0] if mine else None


def _lend_element(sim: Simulation, acting: list[Foe], damage: int) -> str | None:
    """Stolen Weave (`turncoat`): a damaging blow from a foe with an element lends that element to the next
    skills; the first such foe by id lends, and a new lending replaces the old (D-079)."""
    state, data = sim.state, sim.rules.data
    thieves = working(state, data, "turncoat")
    if not damage or not thieves or state.fight is None:
        return None
    lender = next(
        (f for f in sorted(acting, key=lambda f: f.id) if f.affinity and _blow_percent(sim, f) > 0), None
    )
    if lender is None:
        return None
    skills = sum(int(t.params["skills"]) for t in thieves)
    sim.emit("element_lent", {"element": lender.affinity, "foe": lender.id, "skills": skills})
    return f"{lender.name}'s {lender.affinity} lingers for the next spell."


def _land(
    sim: Simulation,
    foe: Foe,
    hits: int,
    skill: Skill | None,
    extra: dict[str, Any],
    plus: int = 0,
    most: int | None = None,
    percent: int = 100,
) -> tuple[foe_hp.Landed, str]:
    """A hit after guard: its element and pair steps, then `foe_hit` with its damage (Build rules, hit order).

    A shatter takes the burning off. `most`: a rule lets no more hits than this through (MF16). `percent` is
    how big each hit is (`skill_growth.percent`). Returns what landed, and the reason in brackets for the
    summary or ""."""
    data = sim.rules.data
    mine = skill_growth.weighs_as(sim.state, skill, attack_affinities(sim.state, data, skill))
    wanted, element, pair = hits_after_modifiers(data, foe, skill, hits, mine, plus)
    wanted = wanted if most is None else min(wanted, most)
    affinity = _element_named(data, foe, mine, element)
    why = [
        f"weak to {affinity}" if element == "weak" else f"resists {affinity}" if element else "",
        pair or "",
    ]
    found: dict[str, Any] = {
        **({"element": element, "affinity": affinity} if element else {}),
        **({"pair": pair} if pair else {}),
    }
    size = None
    if percent != 100:
        size = skill_growth.part(foe_hp.hit(sim.state, data, sim.rolled, sim.edged), percent)
    landed = foe_hp.land(sim, foe, wanted, size, over=True, **extra, **found)
    ended = pair_ends(data, pair)
    if landed.hits and ended and foe.conditions.get(ended):
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": ended})
    if landed.hits and not skill_growth.quiet(sim.state, data, skill):
        wake(sim, foe)
    said = ", ".join(w for w in why if w)
    return landed, f" ({said})" if said else ""


def _bolt_extras(
    sim: Simulation, target: str, skill: Skill, size: dict[str, Any], cost: bool = False
) -> tuple[list[str], list[str], int]:
    """A clean Bolt's extra targets each take 1 hit, then guard, element and pair, then the clamp. `cost`: the
    roll was a success at a cost, so only an `extra_target` Talent that has grown so still reaches (D-257).

    Returns (ids, words, dropped)."""
    state = sim.state
    assert state.fight is not None
    ids, words, dropped = [], [], 0
    data = sim.rules.data
    outcome = Outcome.SUCCESS_AT_COST if cost else Outcome.SUCCESS
    forks = [t for t in working(state, data, "extra_target") if skill.form in t.params["forms"]]
    if cost:
        count = sum(int(t.params["count"]) for t in forks if t.way(1))
    else:
        count = (size["extra_targets"] if skill.form == "bolt" else 0) + extra_count(state, data, skill)
    marked = count and any(t.way(2) for t in forks)
    for other in bolt_targets(state.fight, target, count, sim.also):
        ids.append(other.id)
        hits = 0 if _guarded(sim.rules.data, other) else 1
        percent = _percent(state, data, other, skill, outcome)
        got, why = _land(sim, other, hits, skill, {"source": "bolt"}, percent=percent)
        if not hits:
            _blocked_all(sim, other, got)
        dropped += 1 if got.hits and not other.hp else 0
        words.append(_taken(other.name, got.damage, other.hp, f" from {skill.name}{why}"))
        words += effects.leave_marks(sim, other, skill) if marked else []  # The first of them (D-257).
        marked = False
    return ids, words, dropped


def _percent(
    state: GameState,
    data: GameData,
    foe: Foe,
    skill: Skill | None,
    outcome: Outcome = Outcome.SUCCESS,
    split: bool = False,
) -> int:
    """How big each hit of this attack is on this foe, in percent: by how its skill has grown and is used, and
    by the rules at work (D-258)."""
    size = skill_growth.percent(state, data, skill, split)
    size = size * own.size(state, data, foe, skill, outcome in CLEAN) // 100
    return size * unique_kept.size(state) // 100  # D-261.


def _split(
    sim: Simulation, first: Foe, outcome: Outcome, skill: Skill | None, acts: list[effects.Active]
) -> tuple[int, str]:
    """Split It (D-258): the attack itself on the second foe it is aimed at, through that foe's own guard and
    element. The skill's rule and its mark are for the first. Returns (foes it dropped, the summary words)."""
    state, data = sim.state, sim.rules.data
    use = skill_growth.use_of(state, skill)
    if use is None or use.split is None or state.fight is None:
        return 0, ""
    other = next((f for f in state.fight.others(first.id) if f.id == use.split), None)
    if other is None:
        return 0, ""
    hits, _ = _struck_hits(state, data, other, outcome, skill, acts)
    percent = _percent(state, data, other, skill, outcome, split=True)
    past = _past_guard(state, data, other, outcome, skill, acts)
    got, why = _land(sim, other, hits, skill, {"source": "split"}, percent=percent)
    if not past and data.combat.attack_hits[outcome.value]:
        _blocked_all(sim, other, got)
    return int(bool(got.hits) and not other.hp), _taken(other.name, got.damage, other.hp, why)


def _carry_through(sim: Simulation, felled: Foe, left: int) -> tuple[int, str]:
    """Carry Through (D-258): the damage a felled foe did not need goes to the next one, whatever it shows.
    Returns (foes it dropped, the summary words)."""
    fight = sim.state.fight
    other = next(iter(fight.others(felled.id, sim.also)), None) if fight is not None else None
    if other is None or left <= 0:
        return 0, ""
    got = foe_hp.cut(sim, other, left, source="carry_through")
    if not got.damage:
        return 0, ""
    return int(not other.hp), _taken(other.name, got.damage, other.hp, " as the attack carries through")


def _carry(sim: Simulation, felled: Foe, spare: int, percent: int = 100) -> tuple[int, str]:
    """A Triumph's extra hit that its target did not need goes on to the next foe still standing, through
    that foe's guard (D-080 (3)). Returns (foes it dropped, the summary words)."""
    fight = sim.state.fight
    assert fight is not None
    other = next(iter(fight.others(felled.id, sim.also)), None)
    if other is None or spare <= 0:
        return 0, ""
    hits = max(0, spare - (1 if _guarded(sim.rules.data, other) else 0))
    got, _ = _land(sim, other, hits, None, {"source": "carry"}, percent=percent)
    if not got.hits:
        _blocked_all(sim, other, got)
        return 0, f"{other.name}'s guard turns the Triumph's carry."
    if not other.hp:
        return 1, f"{other.name} falls to the Triumph's carry."
    return 0, _taken(other.name, got.damage, other.hp, " from the Triumph's carry")


def _blocked_all(sim: Simulation, foe: Foe, landed: foe_hp.Landed) -> None:
    """The Ledger's word that an attack which got through the roll took nothing from a foe because it blocks
    (MF11.S17). The caller knows that the block took its hit."""
    if not landed.damage and foe.hp and not foe_hp.outside(foe):
        sim.emit("attack_blocked", {"foe": foe.id, "name": foe.name})


def _past_guard(
    state: GameState,
    data: GameData,
    foe: Foe,
    outcome: Outcome,
    skill: Skill | None,
    acts: list[effects.Active],
) -> bool:
    """Whether the foe's guard takes nothing off this attack: it does not block, or a rule goes through."""
    if not _guarded(data, foe) or effects.ignores_guard(acts) or unique_kept.through(state):  # D-261.
        return True
    if outcome in CLEAN and own.ignores_guard(state, data, foe, skill):
        return True
    strike = skill is not None and skill.form == "strike" and outcome in CLEAN
    return strike and not own_paths.guard_stops(data, skill)


def _struck_hits(
    state: GameState,
    data: GameData,
    foe: Foe,
    outcome: Outcome,
    skill: Skill | None,
    acts: list[effects.Active],
    act: str | None = None,
) -> tuple[int, bool]:
    """An attack's hits on its target after the foe's guard, before its element and signatures. `act` is the
    Talent called on with it. Returns (hits, whether Long Hunt's first strike doubled it)."""
    fight = state.fight
    assert fight is not None
    if own_paths.no_hit(data, skill):
        return 0, False
    form = skill.form if skill is not None and outcome in CLEAN else None
    hits = data.combat.attack_hits[outcome.value]
    trait = trait_of(state, data)
    if trait and fight.ambush and not fight.opened:
        hits *= trait.ambush_hit_multiplier  # Opening: the unseen first strike (D-045).
    struck = False
    first = has_gift(state, data, "first_strike")
    if first and fight.tracked and not fight.struck and outcome not in _LANDED:
        hits *= int(first.params["multiplier"])  # Long Hunt: the first clean hit on a tracked quarry.
        struck = True
    if form == "strike":
        hits += strike_plus(state, data, skill)  # After the ambush multiplier (magic S1).
    if not _past_guard(state, data, foe, outcome, skill, acts):
        hits = 0 if own_paths.guard_stops(data, skill) else max(0, hits - 1)
    hits = legend_fights.struck(state, data, outcome, hits, act)
    most = own.most_hits(state, data, skill)  # MF16.
    return hits if most is None else min(hits, most), struck


def _opening(state: GameState, data: GameData, outcome: Outcome, skill: Skill | None) -> int:
    """The hit that a trick's opening adds to a clean attack, past the foe's guard (D-254). Not to a skill
    that does no hits: the opening waits for one that does."""
    ready = state.fight is not None and state.fight.opening and outcome in CLEAN
    ready = ready and own.most_hits(state, data, skill) is None  # A limit would waste it (MF16).
    return int(ready and not own_paths.no_hit(data, skill))


def _spends(
    state: GameState,
    data: GameData,
    foe: Foe,
    skill: Skill | None,
    acts: list[effects.Active],
    hits: int,
    plus: int,
    size: int,
    healing: bool = False,
) -> tuple[int, effects.Active | None, effects.Active | None, list[effects.Spend]]:
    """The hits a clean hit does with every other bonus counted, a debt passed on too (MP2.S9), and what it
    gives up for more: the shell, to a `shed` (MP2.S7), the body, to a `spend_body` (MP2.S11), then what an
    `own` (MP3), a `release` or the stance spends (MP.S1, MP.S2). `healing`: the hits the character's own
    thing adds are healing instead (MP3.S13). `size` is the HP one of the hits takes: nothing is given up for
    hits that a foe down to its last HP does not need."""
    assert state.fight is not None
    mine = skill_growth.weighs_as(state, skill, attack_affinities(state, data, skill))
    base, _, _ = hits_after_modifiers(data, foe, skill, hits, mine, plus)
    if (most := own.most_hits(state, data, skill)) is not None:  # Nothing is given up for no more (MF16).
        return min(base, most), None, None, []
    passed = effects.passing(state.fight, acts, base)
    base += int(passed[0].params["hits"]) if passed is not None else 0
    needs = foe_hp.needs(foe, size)
    shed = effects.shedding(state.fight, acts, base, needs)
    thrown = base + (int(shed.params["hits"]) if shed is not None else 0)
    given = effects.giving_up(state.fight, foe, acts, thrown, needs)
    if given is not None and not given.params.get("others"):
        thrown += int(given.params["hits"])
    mine_too = own.spending(state, data, foe, skill, acts, thrown, needs)
    room = own.room(state, data, mine_too)
    if healing:
        joined = skill.name if skill is not None and skill.joins is not None else None  # Its hit is its own.
        mine_too = [s if s.by == joined else s._replace(hits=0, heals=s.hits) for s in mine_too]
    mine_too = [*mine_too, *ground.more_hits(state, data, skill, base)]  # MP2.S12.
    thrown += sum(s.hits for s in mine_too)
    return (
        base,
        shed,
        given,
        [*mine_too, *effects.spending(state.fight, skill, acts, thrown, needs, room)],
    )


def would_spend(
    state: GameState,
    data: GameData,
    foe: Foe,
    skill: Skill | None,
    healing: bool = False,
    act: str | None = None,
    stat: str | None = None,
) -> tuple[effects.Active | None, effects.Active | None, list[effects.Spend]]:
    """What a success on this foe with this stat would spend, for the preview: the commit's own sums
    (GAME-02)."""
    acts = effects.active(state, data, skill) if skill and skill.form in effects.HIT_FORMS else []
    hits, _ = _struck_hits(state, data, foe, Outcome.SUCCESS, skill, acts, act)
    hits += _opening(state, data, Outcome.SUCCESS, skill)
    plus = effects.extra_hits(acts, effects.facts(data, foe, state.fight))
    size = foe_hp.hit(state, data, stat, weapon_magic.is_attack(skill))
    size = skill_growth.part(size, _percent(state, data, foe, skill, split=True))
    return _spends(state, data, foe, skill, acts, hits, plus, size, healing)[1:]


def would_pull(
    state: GameState, data: GameData, foe: Foe, skill: Skill | None, named: Sequence[str] = ()
) -> tuple[list[Foe], Tie | None]:
    """For the preview: the foes a success on this one also costs 1 hit, through a tie, and the tie the
    skill puts on (MP2.S8)."""
    assert state.fight is not None
    acts = effects.active(state, data, skill) if skill and skill.form in effects.HIT_FORMS else []
    hits, _ = _struck_hits(state, data, foe, Outcome.SUCCESS, skill, acts)
    hits += _opening(state, data, Outcome.SUCCESS, skill)
    made = effects.knot(state.fight, foe, acts, named)
    tie = made or state.fight.tie
    pulls = effects.pulled(state.fight, tie, [foe.id] if hits else [])
    return pulls, made


def further_targets(state: GameState, data: GameData, skill: Skill | None) -> int:
    """How many foes besides its target an attack or a Bind with this skill hits or marks by count: the places
    the player may name foes for (D-240). Not what takes every foe, nor a foe picked at random."""
    if skill is None or skill.form not in (*effects.HIT_FORMS, "bind"):
        return 0
    most = 0 if own_paths.no_hit(data, skill) else extra_count(state, data, skill)
    if skill.form == "bind":
        return most
    if skill.form == "bolt" and not own_paths.no_hit(data, skill):
        most += size_of(state, data, skill.id)["extra_targets"]
    acts = effects.active(state, data, skill)
    counts = [int(a.params["foes"]) - (a.kind == "tie") for a in acts if a.kind in ("chain", "spread", "tie")]
    counts.append(own.goes_on(state, data, skill, acts))
    one_more = any(a.kind == "throw" for a in acts)
    one_more = one_more or skill_growth.has(state, skill, skill_growth.CARRY)
    one_more = one_more or adapted_talents.second_target_left(state, data) is not None
    return max(most, *counts, int(one_more), 0)


def would_answer(state: GameState, data: GameData, skill: Skill) -> tuple[bool, Foe | None]:
    """For the preview: whether the skill answers a blow, and the foe it would meet now (MP2.S8)."""
    a = next((a for a in effects.active(state, data, skill) if a.kind == "answer"), None)
    if a is None or state.fight is None:
        return False, None
    landing = [f for f in state.fight.standing if blow_percent(state, data, f) > 0]
    return True, effects.answering(data, a, landing)


def _attack(
    sim: Simulation,
    target: str | None,
    outcome: Outcome,
    skill: Skill | None,
    act: str | None = None,
    own_move: bool = False,
) -> tuple[list[str], int, int, int, bool]:
    """The attack move: hits on the target, then a clean Bolt's or Strike's form. `act` is the Talent called
    on with it; `heal` turns the hits the character's own thing adds into healing, as in `_spends`.
    `own_move`: it is the turn's own attack, which alone uses a trick's opening (D-254).
    Returns (words, hits, left, dropped, struck)."""
    state, table, data = sim.state, sim.rules.data.combat, sim.rules.data
    assert state.fight is not None
    foe = foe_of(state.fight, target, own.reached(state, data, skill))
    form = skill.form if skill is not None and outcome in CLEAN else None
    size = size_of(state, data, skill.id) if skill is not None and form else {}
    acts = effects.active(state, data, skill) if form in effects.HIT_FORMS else []
    begun = len(sim.events)
    # What the signatures' `when` read, before this hit changes the foe.
    seen = effects.facts(data, foe, state.fight)
    spends: list[effects.Spend] = []
    most = own.most_hits(state, data, skill)  # MF16.
    plus = effects.extra_hits(acts, seen) if most is None else 0
    hits, struck = _struck_hits(state, data, foe, outcome, skill, acts, act)
    if own_move and (more := _opening(state, data, outcome, skill)):
        hits += more
        sim.emit("opening_used", {})
    melted = effects.note_guard_ignored(sim, skill, acts, seen) if skill is not None else []
    plus_tag = {"tag": ", ".join(a.tag for a in effects.extra_hit_acts(acts, seen))} if plus else {}
    given: effects.Active | None = None
    percent = _percent(state, data, foe, skill, outcome, split=True)  # D-258.
    hit_hp = skill_growth.part(foe_hp.hit(state, data, sim.rolled, sim.edged), percent)
    if outcome in CLEAN:
        base, shed, given, spends = _spends(state, data, foe, skill, acts, hits, plus, hit_hp, act == "heal")
        passed = effects.passing(state.fight, acts, base) if most is None else None
        if passed is not None:
            melted.append(effects.pass_on(sim, *passed))
            plus += int(passed[0].params["hits"])
        if shed is not None:
            melted.append(effects.throw_shell(sim, shed))
            plus += int(shed.params["hits"])
        if given is not None:
            melted.append(effects.give_up(sim, given))
            plus += 0 if given.params.get("others") else int(given.params["hits"])
        for s in spends:
            if s.spent:
                melted.append(effects.spend(sim, s.by, s.kind, s.spent))
            elif s.free:
                melted.append(f"{s.free}.")
            plus += s.hits
        melted += own_talents.heal_instead(sim, sum(s.heals for s in spends))
        melted += effects.run_dry(sim) if base else []
    tying = effects.tie_first(sim, foe, acts)  # Before the hit, so this one goes through it too (MP2.S8).
    knot = state.fight.tie
    blocks = not _past_guard(state, data, foe, outcome, skill, acts)
    struck_for, why = _land(sim, foe, hits, skill, plus_tag, plus, most, percent)
    hits, left = struck_for.hits, foe.hp
    dropped = 1 if hits and not left else 0
    unneeded = (struck_for.hits + struck_for.spare) * hit_hp - struck_for.damage if not left else 0
    words = [*melted, *tying, _taken(foe.name, struck_for.damage, left, why)]
    bare = own_paths.no_hit(data, skill) or most == 0  # MF7: only its rule works on the foe.
    if blocks and not bare and table.attack_hits[outcome.value]:
        _blocked_all(sim, foe, struck_for)
    spare = struck_for.spare
    if bare and skill is not None:
        words = [] if outcome in CLEAN else [f"{skill.name} fails to take hold of {foe.name}."]
    if given is not None and given.params.get("others"):
        before = len(sim.events)
        dropped += effects.burst_body(sim, foe, given)
        words += landed_words(sim.events[before:], {f.id: f for f in state.fight.foes})
    room = state.mendable
    drained, worth = effects.drain(sim, acts, seen, hits)
    words += drained
    own.healed(sim, skill, worth, min(worth, room))
    split_felled, split_words = _split(sim, foe, outcome, skill, acts)
    dropped += split_felled
    words.append(split_words)
    if hits and not left and skill_growth.has(state, skill, skill_growth.CARRY):  # Its Triumph's carry too.
        spare = 0
        carried, carry_words = _carry_through(sim, foe, unneeded)
        dropped += carried
        words.append(carry_words)
    elif outcome is Outcome.TRIUMPH and struck_for.spare and not left:
        goes_on = min(spare, table.attack_hits["triumph"] - table.attack_hits["success"])
        spare -= goes_on
        carried, carry_words = _carry(sim, foe, goes_on, percent)
        dropped += carried
        words.append(carry_words)
    if form in ("bolt", "strike") and skill is not None:
        reaches = not bare and (form == "bolt" or extra_count(state, data, skill))
        extra, said, more = _bolt_extras(sim, foe.id, skill, size) if reaches else ([], [], 0)
        words += said
        dropped += more
        sim.emit(
            "form_applied",
            {
                "form": form,
                "skill": skill.id,
                "size": size["rarity"],
                "foe": foe.id,
                **({"extra": extra} if reaches else {}),
            },
        )
        whole = own_rule_marks(state, data, skill)  # Two-Natured, once a fight (D-257).
        marks = hit_conditions(state, data, skill)
        if whole is not None and foe.hp:
            talent_ways.spend(sim, whole, 2, f"{skill.name} leaves the marks of both affinities too")
        for condition in marks:  # Two for a Two-Natured Talent (D-079).
            second = condition in second_marks(state, data, skill)
            if foe.hp and not (second and state.fight.second_mark):
                length = hit_length(data, condition)
                said_condition = apply_condition(sim, foe, condition, length, second=second)
                if said_condition:
                    words.append(said_condition)
        added = added_condition(state, data, skill)  # A branch's condition, for its row's exchanges (S7).
        if added and foe.hp:
            words.append(apply_condition(sim, foe, added, size["condition_exchanges"]) or "")
        words += effects.on_hit(sim, foe, skill, acts, seen)  # A clean hit's signatures (D-102).
        felled, execute_words = effects.execute(sim, foe, acts)  # Finishes a foe left nearly down (D-128).
        dropped += felled
        words += execute_words
        left = foe.hp if felled else left
        for other, a in effects.chain_targets(state.fight, foe, acts, sim.also):
            got, why_chain = _land(
                sim,
                other,
                0 if _guarded(data, other) else 1,
                skill,
                {"source": "chain", "tag": a.tag},
                percent=_percent(state, data, other, skill, outcome),
            )
            dropped += 1 if got.hits and not other.hp else 0
            words.append(_taken(other.name, got.damage, other.hp, f" from {a.effect.name}{why_chain}"))
        effects.story_line(sim, skill, acts)
    elif outcome is Outcome.SUCCESS_AT_COST and skill is not None and skill.form in ("bolt", "strike"):
        _, said, more = ([], [], 0) if bare else _bolt_extras(sim, foe.id, skill, size, cost=True)
        words, dropped = [*words, *said], dropped + more
    if skill is None and outcome in CLEAN and foe.hp:  # Magic Weapon (D-257).
        for condition in new_talents.weapon_marks(state, data):
            words.append(apply_condition(sim, foe, condition, hit_length(data, condition)) or "")
    if outcome in CLEAN:  # What each affinity's own path makes of it, a plain attack too (MP3).
        up, before = len(state.fight.standing), len(sim.events)
        as_well = tuple(own.counts_as(state, data, skill))
        as_well += new_talents.works_own(state, data) if skill is None else ()
        blow = own.Blow(foe, skill, hits, acts, seen, spends, outcome is Outcome.TRIUMPH, as_well, spare)
        words += own.after_hit(sim, blow) + own_talents.shared(sim, blow)
        words += landed_words(sim.events[before:], {f.id: f for f in state.fight.foes})
        dropped += up - len(state.fight.standing)
        said, felled = ground.after_hit(sim, foe, skill, hits, acts, seen)  # MP2.S12.
        words, dropped = [*words, *said], dropped + felled
    if hits and not foe.hp and skill is not None:  # On any result (MF7).
        words += own.brought_down(sim, skill, foe)
    if outcome in CLEAN and knot is not None:
        aside = (effects.BODY, own.SOURCE, ground.SOURCE)
        taking = [p["foe"] for t, p in sim.events[begun:] if t == "foe_hit" and p.get("source") not in aside]
        for other in effects.pulled(state.fight, knot, taking):  # No guard helps against it.
            got, _ = _land(sim, other, 1, None, {"source": "tie", "tag": knot.name})
            dropped += 1 if got.hits and not other.hp else 0
            words.append(_taken(other.name, got.damage, other.hp, f" through {knot.name}"))
    if outcome in CLEAN:
        felled, landed = _hasten(sim, acts)
        dropped += felled
        words += landed
        left = foe.hp
    if own_move:
        skill_growth.brought_down(sim, skill, dropped)
        words += _spare(sim, foe, skill)
    return words, hits, left, dropped, struck


def _spare(sim: Simulation, foe: Foe, skill: Skill | None) -> list[str]:
    """Stop Short (D-258): the target is beaten, and the player left it alive. It counts and pays as any."""
    use = skill_growth.use_of(sim.state, skill)
    if use is None or not use.spare or foe.hp:
        return []
    sim.emit("foe_spared", {"foe": foe.id, "name": foe.name})
    return [
        f"{foe.name} is beaten and alive, as the player chose. Once the fight is over, it answers one "
        "question with the truth if it can speak."
    ]


def _hasten(sim: Simulation, acts: list[effects.Active]) -> tuple[int, list[str]]:
    """A `hasten` at work: what waits lands now. Returns (foes it brought down, the words)."""
    if sim.state.fight is None or not any(a.kind == "hasten" for a in acts):
        return 0, []
    before, foes = len(sim.events), {f.id: f for f in sim.state.fight.foes}
    dropped = effects.hasten(sim)
    return dropped, landed_words(sim.events[before:], foes)


def landed_words(events: Sequence[tuple[str, dict[str, Any]]], foes: dict[str, Foe]) -> list[str]:
    """What effects that waited did in these events (MP2.S9), held harm as it came off (MP2.S10), the body's
    own strike (MP2.S11), and an affinity's paths (MP3)."""
    words = []
    for type_, p in events:
        if type_ == "self_effect_ended" and p.get("landed"):
            words.append(f"{p['tag']}.")
        elif type_ in ("last_stand", "sustain_used") or p.get("saved"):
            words.append(f"{p['name']} keeps the held harm from bringing the character down.")
        elif p.get("source") == effects.HARM:
            words.append(f"Held harm costs the character {p['amount']} HP.")
        elif p.get("source") not in (effects.LATER, effects.BODY, own.SOURCE, ground.SOURCE):
            continue
        elif type_ == "effect_applied" and p["kind"] == "heal":
            words.append(f"{p['reason']} heals {p['amount']} HP.")
        elif type_ == "effect_applied":
            words.append(f"{p['reason']} costs the character {p['amount']} HP.")
        elif type_ == "foe_hit":
            words.append(_taken(p["name"], p["damage"], foes[p["foe"]].hp, f" from {p['tag']}"))
    return words


def _guard_form(
    sim: Simulation, skill: Skill, outcome: Outcome, block: int, stays: bool = True
) -> tuple[int, bool]:
    """Ward, Guard and Wall add their size to the block on every outcome; a Wall's costly success holds like a
    success, and a Wall that holds and `stays` stands one more exchange (magic S1, D-072). Returns (block,
    walled)."""
    size = size_of(sim.state, sim.rules.data, skill.id)
    wall = skill.form == "wall"
    if wall and outcome is Outcome.SUCCESS_AT_COST:
        block = sim.rules.data.combat.block_percent[Outcome.SUCCESS.value]
    block = 0 if own_paths.no_block(sim.rules.data, skill) else min(100, block + size["ward_bonus"])
    standing = wall and stays and outcome is not Outcome.FAILURE
    sim.emit(
        "form_applied",
        {
            "form": skill.form,
            "skill": skill.id,
            "size": size["rarity"],
            "block_percent": block,
            **({"standing": size["ward_bonus"]} if standing else {}),
        },
    )
    return block, standing


def _cast(
    sim: Simulation, target: str | None, outcome: Outcome, skill: Skill, every: bool = False
) -> list[str]:
    """Sense, Mend or Bind: no ambush spent, no Momentum, and every standing foe still strikes (magic S1).
    `every`: a Bind takes hold of every foe within reach (Small Tricks, D-257)."""
    state, data = sim.state, sim.rules.data
    assert state.fight is not None
    size = size_of(state, data, skill.id)
    applied = {"form": skill.form, "skill": skill.id, "size": size["rarity"]}
    if skill.form == "mend":
        said = (  # Its signatures come first, so a `mend` bonus counts for this Mend (D-103).
            effects.on_mend(sim, skill, effects.active(state, data, skill))
            if outcome is not Outcome.FAILURE
            else []
        )
        percent = own.mend_percent(state, data, skill, int(size["mend_percent"]))  # MF16.
        worth = mend_size(sim, skill, outcome, percent)
        heal = min(worth, state.wounds)
        own.healed(sim, skill, worth, heal)
        spare = effects.active(state, data, skill), worth - heal  # Past full: an `overheal` shell (MP2.S7).
        if not heal and (filled := effects.overfill(sim, *spare)):
            sim.emit("form_applied", {**applied, "heal": 0})
            return [*filled, *said]
        if not heal:  # With no wounds it may still be for the companion (D-181).
            helps = outcome in CLEAN and ally_parts.helps(state, data, skill)
            helps = helps or own.heals_past_full(state, data, skill)  # Life's second path keeps it (MP3.S6).
            return said if helps else [*said, f"{skill.name} gives nothing."]
        sim.emit("effect_applied", {"kind": "heal", "amount": heal, "source": "mend", "reason": skill.name})
        sim.emit("form_applied", {**applied, "heal": heal})
        return [f"{skill.name} restores {heal} HP.", *effects.overfill(sim, *spare), *said]
    foe = foe_of(state.fight, target)
    if outcome not in CLEAN:
        return [f"{skill.name} fails to take hold of {foe.name}."]
    if skill.form == "sense":
        reads = {"foe": foe.id, "name": foe.name, "sense_bonus": size["sense_bonus"]}
        sim.emit("form_applied", {**applied, **reads})
        return [
            f"{skill.name} reads {foe.name}: {adds(foe.sense_bonus)} on every check against it this fight."
        ]
    more = extra_count(state, data, skill)  # An extra_target Talent.
    extra = state.fight.others(foe.id) if every else bolt_targets(state.fight, foe.id, more, sim.also)
    use = skill_growth.use_of(state, skill)
    second = next((f for f in state.fight.others(foe.id) if use is not None and f.id == use.split), None)
    if not own.grips(state, data, skill, sim.choice):  # Its rule says what it does instead (MF16).
        sim.emit("form_applied", {**applied, "foe": foe.id})
        return []
    seen = effects.facts(data, foe, state.fight)
    acts = effects.active(state, data, skill)
    exile = effects.exiling(acts)  # It takes the place of the hold (MP2.S9).
    held, tag = (AWAY, exile.tag) if exile is not None else (HELD, None)
    length = int(exile.params["exchanges"]) if exile is not None else size["condition_exchanges"]
    if second is not None:  # Split It (D-258): two foes, each for one turn less.
        length -= 1
        extra = [second, *(f for f in extra if f.id != second.id)]
    if foe.id not in state.fight.held_last:
        sim.emit("form_applied", {**applied, "foe": foe.id, "cancelled": [foe.id]})
    said = [apply_condition(sim, foe, held, length, tag=tag) or ""]
    if foe.conditions.get(held, 0) > 0:  # Its signatures go on a foe that is held (D-102).
        said += effects.on_bind(sim, foe, skill, acts, seen)
    return said + [apply_condition(sim, other, held, length, tag=tag) or "" for other in extra]


def land_long(
    sim: Simulation, skill: Skill, target: str | None, outcome: Outcome, waits: dict[str, Any]
) -> dict[str, Any]:
    """The turn a long spell is finished (D-210), before the foes strike: its hits on every foe within reach,
    then the rest of what it does. A Triumph adds a hit on the foe it was aimed at; at a cost every hit and
    every span is 1 less, never below 1. Returns the turn's `done`; a spell with a guard's form guards too."""
    state = sim.state
    assert state.fight is not None and skill.long is not None
    if outcome is Outcome.FAILURE:
        return {**casting.fail(sim), "opens": True}
    block, walled = 0, False
    if skill.form in talent_moves.GUARDS:
        stays = casting.leaves_a_wall(sim.rules.data, skill)
        block = sim.rules.data.combat.block_percent[outcome.value]
        block, walled = _guard_form(sim, skill, outcome, block, stays)
    short = 1 if outcome is Outcome.SUCCESS_AT_COST else 0
    words, up = [f"{skill.name} lands."], len(state.fight.standing)
    ran = sum(f.settled for f in state.fight.foes)
    lands = skill.long.lands
    for foe in state.fight.reachable:
        hits = lands.hits + (lands.aimed if foe.id == target else 0)
        if not hits:
            continue
        hits = max(1, hits - short)
        hits += 1 if outcome is Outcome.TRIUMPH and foe.id == target else 0
        hits -= 1 if _guarded(sim.rules.data, foe) and not lands.pierces else 0
        if not foe.hp:  # What another foe did not need was enough for it.
            continue
        size = skill_growth.percent(state, sim.rules.data, skill)
        got, why = _land(sim, foe, hits, skill, {"source": "long", "tag": skill.name}, percent=size)
        words.append(_taken(foe.name, got.damage, foe.hp, why))
        if foe.id == target and not foe.hp and skill_growth.has(state, skill, skill_growth.CARRY):
            hit_hp = skill_growth.part(foe_hp.hit(state, sim.rules.data, sim.rolled), size)
            words.append(_carry_through(sim, foe, (got.hits + got.spare) * hit_hp - got.damage)[1])
    words += casting.land(sim, skill, short, waits)
    words += own.landed(sim, skill, target, short)
    ran = sum(f.settled for f in state.fight.foes) - ran  # One that ran was not brought down.
    dropped = up - len(state.fight.standing) - ran
    skill_growth.brought_down(sim, skill, dropped)
    done = {"summary": " ".join(words), "block": block, "walled": walled, "dropped": dropped}
    return {**done, "opens": True}


def _attack_move(
    sim: Simulation,
    target: str | None,
    outcome: Outcome,
    skill: Skill | None,
    act: str | None,
    acting: list[Foe],
) -> tuple[list[str], int, int, int, bool, list[Foe]]:
    """The whole of an attack, and which of the `acting` foes it leaves their own move."""
    if skill is not None and weapon_magic.makes(skill) and sim.choice:
        weapon_magic.make(sim, skill, sim.choice)
    own.steps_to(sim, target)  # MF16.
    with weapon_magic.attacking(sim, skill):
        words, hits, left, dropped, struck = _attack(sim, target, outcome, skill, act, own_move=True)
    if outcome is Outcome.FAILURE:
        words += own_talents.missed(sim, target)
        words += own_talents.marks_anyway(sim, target, skill)
        said, felled = adapted_talents.second_target(sim, target, skill)  # D-216.
        words, dropped = [*words, *said], dropped + felled
    every = act == "open" or rare_foes.in_step(sim.state)  # Take the Hit, Lead the Dance.
    every = every or own_paths.lets_strike(sim.rules.data, skill)  # Boil the Blood (MF7).
    called = talents.with_act(sim.state, sim.rules.data, "open") if act == "open" else None
    if called is not None and called.way(1):  # Only the one attacked gets to strike (D-257).
        acting = [f for f in acting if f.id == target]
    if not every and outcome not in _LANDED:  # Else every blow lands, the target's too.
        acting = [f for f in acting if f.id != target]
    words.append(talent_moves.raise_shade(sim, skill, dropped))
    words += legend_fights.after_attack(sim, outcome)
    if back := legend_fights.holds_back(sim, dropped):  # Who Is Next (D-207).
        words, acting = [*words, *back], []
    if hits > 0 and weapon_magic.is_attack(skill):  # A weapon made for the attack has no rune.
        equipment.trigger(sim, "weapon")
    weapon_magic.finish_attack(sim, skill, hits > 0)
    return words, hits, left, dropped, struck, acting


def foretell(
    state: GameState,
    rules: Rules,
    target: str | None,
    outcome: Outcome,
    skill: Skill | None = None,
    stat: str | None = None,
    also: Sequence[str] = (),
    choice: str | None = None,
) -> tuple[GameState, dict[str, int]]:
    """What an attack with this result would do, for its preview: the commit's own code on a copy (GAME-02).
    `choice` is the one the skill asks for; an order has been heard already in the state (`hear_orders`).
    Returns the state right after the attack, and what each foe that would then still attack does, in points
    (`blow_percent`)."""
    sim = Simulation(state, RngStreams.from_seed(0), rules, 0)
    fight = sim.state.fight
    assert fight is not None
    sim.also, sim.choice = tuple(also), choice
    rare_foes.begin(sim, "attack")
    unique_fights.moves(sim, "attack", target, outcome.value, None)  # What answers to the attack (D-261).
    acting = [f for f in fight.standing if legend_fights.still_strikes(fight, f)]
    with sim.rolling(stat):
        *_, acting = _attack_move(sim, target, outcome, skill, None, acting)
    effects.share(sim, 0)
    acting = rare_foes.acting(sim, "attack", [f for f in acting if f.hp])
    able = [f for f in acting if not has_effect(rules.data, f, "no_blow")]
    return sim.state, {f.id: _blow_percent(sim, f) for f in able}


def foretell_long(
    state: GameState,
    rules: Rules,
    target: str | None,
    outcome: Outcome,
    skill: Skill,
    stat: str | None = None,
) -> tuple[GameState, dict[str, int]]:
    """What finishing a long spell with this result would do (D-210), as `foretell` does for an attack. A
    foe's percent is what the spell's own guard, if it has one, lets through."""
    sim = Simulation(state, RngStreams.from_seed(0), rules, 0)
    fight = sim.state.fight
    assert fight is not None
    acting = [f for f in fight.standing if legend_fights.still_strikes(fight, f)]
    move = casting.finish_move(rules.data, skill)
    with sim.rolling(stat):
        block = min(100, int(land_long(sim, skill, target, outcome, {}).get("block", 0)))
    rare_foes.begin(sim, move)
    acting = rare_foes.acting(sim, move, acting)
    able = [
        f for f in acting if f.hp and not (f.blown or f.under) and not has_effect(rules.data, f, "no_blow")
    ]
    through = effects.reaching(fight, [f for f in able if _blow_percent(sim, f) > 0])
    return sim.state, {f.id: (f in through) * _blow_percent(sim, f) * (100 - block) // 100 for f in able}


def resolve_exchange(
    sim: Simulation,
    move: str,
    target: str | None,
    outcome: Outcome | None,
    skill: Skill | None = None,
    act: str | None = None,
    turned_skill: Skill | None = None,
    choice: str | None = None,
    opened: int | None = None,
    done: dict[str, Any] | None = None,
    stat: str | None = None,
    trick: FightTrick | None = None,
    trick_skill: str | None = None,
    heard: tuple[list[str], int] | None = None,
    quick: bool = False,
) -> dict[str, Any]:
    """Apply one exchange after its check has rolled: the player's move and its skill's form, then the foes'
    intents. `act` is the `once` Talent called on, `turned_skill` the skill in its own form (D-197). `choice`
    is what the player chose for a skill that asks, and `opened` where the move's events begin (MP3).
    `done` is what a rarer ability that was the whole move did (`rare.Handler`, D-208), or a turn of a long
    spell (`casting.begin`, `land_long`; D-210), which may fell foes and use up an ambush.
    `stat` is the one the move rolled: the size of its hits, until the foes' blows. `trick` is what a trick
    tried to do, and `trick_skill` the one it was done with, which has no part in the exchange (D-254).
    `quick`: a Quick Trick, which leaves the turn its move (D-258).
    `heard`: the turn's orders have been heard already; their words, and how many foes they felled."""
    state, table = sim.state, sim.rules.data.combat
    assert state.fight is not None
    begun = len(sim.events)
    opened = begun if opened is None else opened
    empty = own_talents.emptied(state, sim.rules.data)  # As the turn begins (D-257).
    sim.by = skill.id if skill is not None and affinity_on(state) else None  # Until the blows (MF7).
    sim.rolled = stat  # The same.
    sim.choice = choice
    rare_foes.begin(sim, move)  # Lead the Dance (D-208).
    if done is not None and "acted" in done:  # A long spell that lands is the move it stands for.
        unique_fights.moves(sim, done["acted"], target, done["outcome"], done["skill"])
    else:
        used_skill = trick_skill if trick is not None else skill.id if skill is not None else None
        unique_fights.moves(sim, move, target, outcome.value if outcome is not None else None, used_skill)
    acting = [f for f in state.fight.standing if legend_fights.still_strikes(state.fight, f)]
    words, felled_first = heard if heard is not None else hear_orders(sim, choice, skill)  # MF7.
    acting = [f for f in acting if f.hp]
    nobody = _finds_nobody(state.fight, target) if felled_first and done is None else None
    if nobody is not None:  # An order was the end of them (MF16).
        move, skill, outcome, trick, act, turned_skill = "still", None, None, None, None, None
        done = {"summary": nobody}
    hits, left, block = 0, 0, 0
    ended = None
    dropped, struck, walled = felled_first, False, False
    opens = move == "attack" or bool(done and done.get("opens"))
    if move == "attack":
        assert outcome is not None  # An attack always rolls.
        target = own.led_astray(sim, target)  # MF7.
        first_target, strikers, rolled = target, acting, outcome
        said, hits, left, felled, struck, acting = clever_moves.watch(
            sim,
            skill.id if skill is not None else None,
            target,
            lambda s: _attack_move(s, first_target, rolled, skill, act, strikers),
        )
        words, dropped = [*words, *said], dropped + felled
    elif move == "cast" and outcome is not None and skill is not None:
        tricks = talents.with_act(state, sim.rules.data, act) if act == "trick" else None
        every = tricks is not None and tricks.way(1)
        words += clever_moves.watch(sim, skill.id, target, lambda s: _cast(s, target, outcome, skill, every))
    elif move == "study" and outcome is not None:  # The move goes to watching; the foes still strike (MF.S3).
        foe = foe_of(state.fight, target)
        words.append(bestiary.study(sim, state.creatures[foe.creature or ""].name, foe.tier, outcome))
    elif move == "settle" and outcome is not None:
        skill_growth.talked(sim)
        spoken_to = foe_of(state.fight, target, own.heard(state, sim.rules.data))
        words.append(settle.settle(sim, spoken_to, outcome))
        if new_talents.to_all(state, sim.rules.data, act):  # The same terms for each of them (D-257).
            words += [settle.settle(sim, f, outcome) for f in state.fight.reachable if f is not spoken_to]
        words += new_talents.talked(sim, act, spoken_to, outcome)
        words += talent_moves.owes_answer(sim, act, target)
        if outcome not in _LANDED:
            acting = [f for f in acting if f.id != target]
    elif trick is not None and outcome is not None:
        said, block = fight_tricks.land(sim, trick, target, trick_skill, outcome, quick)
        words += said
        if outcome in CLEAN and not quick:  # No blow lands, from any foe.
            acting = []
    elif done is not None:
        block, ended = int(done.get("block", 0)), done.get("ended")
        dropped, walled = dropped + int(done.get("dropped", 0)), bool(done.get("walled"))
        words.append(done["summary"])
    elif move == "item" or outcome is None:
        words.append(
            "The character stands frozen while the foes strike."
            if move == rare_field.FROZEN_MOVE
            else "The character spends the exchange on it while the foes strike."
        )
    else:
        block = table.block_percent[outcome.value]
        if move == "guard" and skill is not None and skill.form in ("ward", "guard", "wall"):
            small = skill_growth.small(state, skill)
            block, walled = _guard_form(sim, skill, outcome, block, not small)
            if small and target is not None:  # Half Price (D-258): it meets the one attack named.
                sim.emit("small_block", {"foe": target, "percent": block})
                block = 0
        if move == "flee" and way_out.stays(state, sim.rules.data, skill, choice):
            block = 0  # A step (D-112): no flight, no guard; its effect fires below.
            words.append(f"{skill.name if skill else 'The step'}: the character stays in the fight.")
        elif move == "flee" and outcome is not Outcome.FAILURE:
            stood = len(state.fight.standing)
            words += own.on_the_way_out(sim, skill)  # MF16.
            dropped += stood - len(state.fight.standing)
            if state.fight.standing:  # Else the fight is won, and there is nobody to run from.
                ended = "fled"
                words.append("The character gets away.")
                own.got_away(sim, skill)
                if ally_parts.for_two(state, sim.rules.data, skill) is not None:
                    words += companion.carry_out(sim)
        elif move == "guard" and own_paths.no_block(sim.rules.data, skill):
            words += effects.grow_waiting(sim)  # Its own rule says what it does (MF16).
        elif move == "guard" and state.fight.small_block:
            only = foe_of(state.fight, target).name
            words.append(f"The guard stops {state.fight.small_block[str(target)]} percent of {only}'s blow.")
            words += effects.grow_waiting(sim)
        elif move == "guard":
            words.append(f"The guard stops {block} percent of what comes.")
            words += effects.grow_waiting(sim)
        else:
            words.append("The escape fails.")
    rides = outcome in CLEAN or outcome is Outcome.SUCCESS_AT_COST
    if skill is not None and rides and ended is None and state.fight is not None:
        before, block = (
            block,
            rider_effect(sim, skill, target, block, outcome not in CLEAN),
        )  # Second Nature's added form (D-079).
        if block != before:
            words.append(f"The spell's edge wards {block} percent of what comes.")
    if skill is not None and outcome is not None and ended is None:
        with sim.done_by(None), sim.rolling(None):
            felled, said_wild = talent_moves.wild(sim, skill, outcome, target)
        dropped += felled
        words.append(said_wild)
    helps = outcome in CLEAN or (rides and ally_parts.at_a_cost(state, sim.rules.data, skill))
    if skill is not None and helps and ended is None:
        words += ally_parts.apply(sim, skill)  # Before a Surge's early return: up at once (D-181).
    spend_lent(sim, skill)  # This skill used up one lent element's use (Stolen Weave, D-079).
    if move == "guard" and ended is None:
        new_talents.guarded(sim, skill, outcome, block)  # Keep Guarding (D-257).
    if ended is None:
        said, felled = new_talents.ends_early(sim)  # Parting Sting (D-257).
        words, dropped = [*words, *said], dropped + felled
        acting = [f for f in acting if f.hp] if felled else acting
    if ended is None:
        said, felled = rare_field.last_hits(sim)  # Spell Trigger (D-208).
        words, dropped = [*words, *said], dropped + felled
        said, more_felled = unique_fights.on_top(sim, opened, target, skill)  # D-261.
        words, dropped, felled = [*words, *said], dropped + more_felled, felled + more_felled
        acting = [f for f in acting if f.hp] if felled else acting
    words += effects.share(sim, begun)  # Before the blows: a held foe's tied one is held too (MP2.S8).
    begun = len(sim.events)
    if ended is None:
        up, before = state.fight.standing, len(sim.events)
        turned_on = talent_moves.hits_instead(sim, act, [f for f in acting if _blow_percent(sim, f) > 0])
        if turned_on is not None:  # Change of Mind (D-257): its attack hits another foe.
            mover, struck_foe = turned_on
            acting = [f for f in acting if f is not mover]
            foe_hp.land(sim, struck_foe, 1, mover.hit_hp, source="stray", tag=f"{mover.name}'s blow")
        acting = unique_fights.turned(sim, acting)  # Mask (D-261).
        strayed = effects.stray(sim, [f for f in acting if _blow_percent(sim, f) > 0])
        words += [f"{f.name}'s blow strays." for f in strayed]
        words += _struck_by_others(state.fight, sim.events[before:])
        felled_too = [f for f in up if not f.hp]
        dropped += len(felled_too)
        acting = [f for f in acting if f not in strayed and f not in felled_too]
        words += [no_blow_words(f) for f in acting]
        acting = rare_foes.acting(sim, move, acting)
    hitters = [f for f in acting if _blow_percent(sim, f) > 0] if ended is None else []
    first = own.first_act(state, sim.rules.data, move, skill)  # Kept if this move leaves a second one.
    second = False
    if skill is not None and skill.form in effects.SELF_FORMS and ended is None:
        said, second = effects.on_cast(
            sim,
            skill,
            outcome,
            effects.active(state, sim.rules.data, skill),
            hitters,
            state.fight.extra_move,
            first,
        )
        words += said + _foresee_all(sim, effects.active(state, sim.rules.data, skill))
        felled, said = _hasten(sim, effects.active(state, sim.rules.data, skill))
        dropped += felled
        words += said
    if skill is not None and outcome is not None and move != "attack" and ended is None:  # MP3.
        mine = effects.active(state, sim.rules.data, skill)
        stood = len(state.fight.standing)
        words += clever_moves.watch(
            sim, skill.id, target, lambda s: own.after_cast(s, skill, outcome, mine, target, choice)
        )
        dropped += stood - len(state.fight.standing)
        words += own_talents.shared_cast(sim, skill) if outcome in CLEAN else []
        hitters = [
            f for f in hitters if not (f.far or f.walled or has_effect(sim.rules.data, f, "no_blow"))
        ]  # One just put out of reach, or held.
        if not state.fight.extra_move and own.quick(state, sim.rules.data, skill):  # D-218.
            sim.emit("extra_move_granted", {"tag": f"{skill.name}: you still make a move"} | first)
            second = True
    if move == "item" and not state.fight.extra_move and (said_item := own.hands_over(sim)) is not None:
        sim.emit("extra_move_granted", {"tag": said_item} | first)  # MF7: the thing was handed over.
        return _first_of_two(sim, [f"{said_item}."], hits, left, opened)
    if second and state.fight.standing:  # A Surge: the second move comes before the foes' blows (D-102).
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome)
        return _first_of_two(sim, words, hits, left, opened)
    if outcome in CLEAN and ended is None:
        words += talent_moves.held_mark(sim, act, skill, target)
    if turned_skill is not None and outcome is not None and ended is None:
        with sim.done_by(turned_skill.id if affinity_on(state) else None):
            words += talent_moves.own_effect(sim, turned_skill, outcome, hitters)
        if turned_skill.form in talent_moves.GUARDS and outcome in CLEAN:  # Half of what it stops (D-257).
            half = talents.with_act(state, sim.rules.data, "swap")
            if half is not None and half.way(1):
                bonus = int(size_of(state, sim.rules.data, turned_skill.id)["ward_bonus"])
                stops = min(100, table.block_percent[outcome.value] + bonus) // 2
                block = max(block, stops)
                words.append(f"{half.label}: {turned_skill.name} also stops {stops} percent of what comes.")
        if outcome in CLEAN:
            mine = effects.active(state, sim.rules.data, turned_skill)
            words += _foresee_all(sim, mine) if turned_skill.form in talent_moves.GUARDS else []
            felled, said = _hasten(sim, mine)
            dropped += felled
            words += said
        hitters = [f for f in hitters if _blow_percent(sim, f) > 0]
    two = act == legend_fights.TWO and bool(state.fight.reachable)
    if two and outcome is not None:
        legend_fights.first_of_two(sim, outcome, target, skill)
    if two or (
        act in talent_moves.ON_TOP and ended is None and state.fight.standing
    ):  # Spell in Hand (D-197).
        called = talents.with_act(state, sim.rules.data, act)
        assert called is not None
        name = called.label
        stops = min(100, block + state.fight.held_block)
        done = {"talent": True, "tag": name, "attacked": opens, "struck": struck, "block": stops}
        sim.emit("extra_move_granted", done | first)
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome)
        return _first_of_two(sim, words, hits, left, opened)
    # The first of the turn's two moves is one of these Talents (D-257).
    if act in new_talents.FIRST and ended is None and state.fight.standing:
        on_top = talents.with_act(state, sim.rules.data, act)
        assert on_top is not None
        stands = walled or state.fight.held_wall
        done = {"kept": True, "tag": on_top.label, "attacked": opens, "struck": struck, "walled": stands}
        stops = min(100, block + state.fight.held_block)
        sim.emit("extra_move_granted", done | {"block": stops} | first)
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome)
        return _first_of_two(sim, words, hits, left, opened)
    if quick and trick_skill is not None and ended is None and state.fight.standing:  # Quick Trick (D-258).
        name = skill_growth.way_name(sim.rules.data, skill_growth.QUICK)
        kept = {"kept": True, "attacked": False, "struck": False, "block": block, "walled": False}
        sim.emit("extra_move_granted", {"tag": name, "quick": trick_skill} | kept | first)
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome)
        return _first_of_two(sim, words, hits, left, opened)
    if (
        rare_field.still(state) and ended is None and state.fight.standing
    ):  # Stop Time: no blow comes until its moves are done (D-208).
        rare_field.stood_still(sim, block)
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome)
        return _first_of_two(sim, words, hits, left, opened)
    unkept = block
    if state.fight.held_block and ended is None:
        block = min(100, block + state.fight.held_block)
        words.append(f"What was done first stops {state.fight.held_block} percent of what comes.")
    if ended is None and state.fight.standing and (given := talent_moves.gives_wind(sim)):
        words.append(given)  # Then this move ends the turn, as any does (D-257).
    if state.fight.free_move and ended is None and state.fight.standing:  # Second Wind (D-197).
        name = talents.name_of(state, sim.rules.data, "second_wind")
        spent = {"talent": True, "tag": name, "attacked": opens, "struck": struck}
        if trick is not None:  # What it stops waits for the blows, after the next move (D-254).
            spent["block"] = max(block, state.fight.held_block)
        sim.emit("extra_move_granted", spent | first)
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome)
        return _first_of_two(sim, words, hits, left, opened)
    if ended is None and (more := own.another(state, sim.rules.data, move, skill, target, choice, outcome)):
        by, said_more = more  # A rule's other move (MF16): this one's block and wall wait for the blows.
        kept = {"kept": True, "attacked": opens, "struck": struck, "block": block, "walled": walled}
        sim.emit("extra_move_granted", {"tag": said_more} | kept | first)
        words.append(f"{said_more}.")
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome, again=by)
        return _first_of_two(sim, words, hits, left, opened)
    if ended is None and state.fight.standing and (more_by := unique_fights.another(sim, outcome)):  # D-261.
        kept = {"kept": True, "attacked": opens, "struck": struck, "block": block, "walled": walled}
        sim.emit("extra_move_granted", {"tag": more_by} | kept | first)
        words.append(f"{more_by}.")
        words += own.acted(sim, move, skill, target, last=False, choice=choice, outcome=outcome)
        return _first_of_two(sim, words, hits, left, opened)
    stood = len(state.fight.standing)
    if ended is None and (
        said := own.acted(sim, move, skill, target, choice=choice, outcome=outcome)
    ):  # MP3.
        words += said
        hitters = [f for f in acting if _blow_percent(sim, f) > 0]  # A broken oath guards no longer.
        dropped += stood - len(state.fight.standing)
    sim.by = None
    if state.fight.way_use is not None:  # The skill's own rule runs again from here on (D-258).
        sim.emit("way_used", {})
    heavy = _stopped(state, move, skill, outcome, hitters)
    sim.rolled = None
    if act != "open":  # A beaten foe does not strike (D-232). In Take the Hit its blow is the price (D-197).
        acting = [f for f in acting if f.hp]
        hitters = [f for f in hitters if f.hp]
    if ended is None:  # Learn the Blow (D-257).
        data = sim.rules.data
        known = [f for f in acting if new_talents.misses_all(state, data, f) and _whole_blow(state, data, f)]
        words += new_talents.dodged(sim, known)
        acting = [f for f in acting if f not in known]
    missed = ground.missed(sim, hitters) if ended is None else []  # MP2.S12.
    words += [ground.missed_words(sim.rules.data, state.fight, f) for f in missed]
    blown = rare_field.missed(sim, [f for f in hitters if f not in missed]) if ended is None else []  # D-208.
    words += [f"{f.name} is blown aside and misses." for f in blown]
    missed = [*missed, *blown]
    if ended is None:  # MF7: a blow that a skill's own rule makes miss, before a guard or a body meets it.
        stood = len(state.fight.standing)
        strayed, said = own.astray(sim, [f for f in hitters if f not in missed])
        missed, words = [*missed, *strayed], [*words, *said]
        dropped += stood - len(state.fight.standing)  # One that another foe's attack hit (Trade Places).
        missed += [f for f in hitters if not f.hp and f not in missed and act != "open"]
    if missed and ended is None:
        words += own_talents.dodged(sim)
    acting = [f for f in acting if f not in missed]
    hitters = [f for f in hitters if f not in missed]
    turned = max(hitters, key=lambda f: _blow_percent(sim, f), default=None)
    met = effects.answer(sim, hitters)  # Before anything else meets a blow (MP2.S8).
    for foe, name, lost in met:
        acting = [f for f in acting if f is not foe]
        hitters = [f for f in hitters if f is not foe]
        dropped += 0 if foe.hp else 1
        words.append(f"{name}: {foe.name}'s blow lands on nothing. {_taken(foe.name, lost, foe.hp)}")
    if ended is None:  # D-210.
        up, before = state.fight.standing, len(sim.events)
        elsewhere = effects.deflect(sim, hitters)
        words += _struck_by_others(state.fight, sim.events[before:])
        felled_too = [f for f in up if not f.hp]
        dropped += len(felled_too)
        near = effects.reaching(state.fight, hitters)
        kept_off = [f for f in hitters if f not in near and f not in elsewhere]
        words += [f"{f.name} can't get past the others to strike." for f in kept_off]
        acting = [f for f in acting if f not in elsewhere and f not in kept_off and f not in felled_too]
        hitters = [f for f in near if f not in felled_too]
    if ended is None and acting and state.fight.caught:
        words.append("No foe had seen the character coming, so none strikes back this turn.")
    if ended is None:
        block, said = own.block(sim, block, own.act_of(move, skill))  # MP3.
        words += said if hitters else []
    slip = effects.slipping(state.fight) or own.slipping(state, sim.rules.data)
    if slip and hitters:
        block = 100
        words.append(f"{slip}: the blows slide off.")
    if (eased_by := casting.eases(state)) and ended is None:  # D-210.
        block = max(block, eased_by)
        words.append(f"The spell takes {eased_by} percent off every blow." if hitters else "")
    before = len(sim.events)
    met_part = state.fight.small_block  # A small block's percent, by foe (D-258).
    aimed = [f for f in hitters if met_part.get(f.id, 0) < 100] if block < 100 else []
    if (aside := casting.turn_aside(sim, aimed)) is not None:  # D-210.
        aimed.remove(aside)
        acting = [f for f in acting if f is not aside]
        words.append(f"The spell turns {aside.name}'s blow aside.")
    shades = state.fight.shades - companion.shade_for_ally(sim)
    for _ in range(min(shades, len(aimed))):  # Each shade takes one blow, the worst first.
        worst = max(aimed, key=lambda f: _blow_percent(sim, f))
        aimed.remove(worst)
        acting = [f for f in acting if f is not worst]
        sim.emit("shade_struck", {"foe": worst.id})
        words.append(f"A shade takes {worst.name}'s blow and is gone.")
    taken, said = unique_fights.takes(sim, aimed, block) if ended is None else ([], [])  # D-261.
    aimed, acting = [f for f in aimed if f not in taken], [f for f in acting if f not in taken]
    words += said
    stopped = state.fight.body is not None and bool(aimed)
    if stopped:  # Then the body, one blow an exchange, the first in fight order (MP2.S11).
        first_blow = aimed.pop(0)
        acting = [f for f in acting if f is not first_blow]
        words.append(effects.body_takes(sim, first_blow))
    met_by_shade = len(sim.events)
    beside = aimed
    if ended is None and block == 100 > unkept and new_talents.ally_open(state, sim.rules.data):  # D-257.
        beside = [f for f in hitters if met_part.get(f.id, 0) < 100]
    met_by_ally = len(sim.events)
    drawn, said = companion.draw(sim, beside)  # The companion meets only what is left (D-198, rule 7).
    words += said
    taken_for = {p["foe"] for t, p in sim.events[met_by_ally:] if t == "companion_spared"}
    still = [f for f in beside if f not in drawn and f.id not in taken_for]
    more_drawn, said = allies.draw(sim, still)  # Then the others beside the character (MF22.S14).
    drawn, words = [*drawn, *more_drawn], [*words, *said]
    if ended is None:  # One that went for the companion instead is still to come (D-257).
        known = [f for f in aimed if f not in drawn and new_talents.misses(state, sim.rules.data, f)]
        words += new_talents.dodged(sim, known)
        acting, aimed = [f for f in acting if f not in known], [f for f in aimed if f not in known]
    shaded = {p["foe"] for t, p in sim.events[met_by_shade:] if t == "shade_struck"}
    gone, said = own.take_blows(sim, [f for f in aimed if f not in drawn])  # MP3.
    acting = [f for f in acting if f not in gone]
    words += said
    shares = companion.shared(sim.events[before:])  # Part of a blow meant for the companion (D-181).
    brace = ground.brace(state, sim.rules.data, own.act_of(move, skill))  # Off each blow (MP2.S12).
    reaches = {f.id: max(0, _blow_percent(sim, f) - brace) for f in [*acting, *drawn]}
    reaches = {i: n * (100 - met_part.get(i, 0)) // 100 for i, n in reaches.items()}
    reaches, said = legend_people.step_in(sim, [f for f in acting if f not in drawn], reaches, block)
    words += said
    percent = sum(reaches[f.id] for f in acting if f not in drawn)
    percent += sum(reaches[f.id] * shares.get(f.id, 0) // 100 for f in drawn)
    percent = percent * (100 - block) // 100
    percent, eased = own.soften(state, sim.rules.data, percent)  # Wind's momentum (MP3.S1).
    words += eased
    percent = legend_fights.worsened(state, sim.rules.data, act, outcome, percent)
    blows = {f.id: reaches[f.id] * (shares.get(f.id, 0) if f in drawn else 100) for f in [*acting, *drawn]}
    percent, late = legend_fights.delay(sim, percent, blows, ended is not None)
    words += late
    percent, warded = rare_field.ward(sim, percent, hitters)  # Spell Trigger (D-208).
    words += warded
    sustained = state.fight.sustain_used
    triggers = sum(e.kind == "trigger" for e in state.fight.self_effects)
    shell, before = state.fight.shell, len(sim.events)
    damage, held = _hurt(sim, percent, "blows in the exchange")
    words.append(held)
    soaked = [f"{p['tag']}." for t, p in sim.events[before:] if t == "shell_changed"]
    words += soaked
    if shell is not None and state.fight.shell is None:
        words += effects.burst(sim, shell, [f for f in hitters if f.hp])
    forgot = legend_fights.forgot_words(sim.events[before:])
    words += forgot
    words += own.saved_words(sim.events[before:])
    if state.fight.sustain_used != sustained:
        words.append("A blow that would bring the character down does not: Sustain leaves 1 HP.")
    if sum(e.kind == "trigger" for e in state.fight.self_effects) < triggers:
        words.append("A blow that would bring the character down does not: a trigger keeps them standing.")
    for name in [p["name"] for t, p in sim.events[before:] if t == "last_stand"]:
        words.append(f"A blow that would bring the character down does not: {name} stays up at 1 HP.")
    if damage:
        words.append(f"Blows land for {damage} HP, leaving {state.hp}.")
        if ended is None and not state.downed:
            words.append(_lend_element(sim, [f for f in acting if f not in drawn], damage) or "")
        if not state.downed:
            hit_by = [f for f in acting if f not in drawn and reaches[f.id] > 0]
            words.append(casting.struck(sim, hit_by))
            words += new_talents.learned(sim, hit_by)  # D-257.
    elif soaked or held:
        words.append("None of it reaches the character.")
    elif not (warded or forgot or late):
        words.append(
            "No blow lands on the character." if drawn or stopped or gone or taken else "No blow lands."
        )
    if act == "turn" and move != "guard":  # The one whose attack the companion took (D-257).
        met_by = next((f for f in drawn if f.hp and f.id not in shaded), None)
        turned = met_by
    turned = talent_moves.turns_on(sim, turned) if act == "turn" else turned
    if act == "turn" and (outcome in CLEAN or move != "guard") and turned is not None and turned.hp:
        words.append(talent_moves.turn_blow(sim, turned))
        dropped += 0 if turned.hp else 1
    said, felled = _strike_back(sim, skill, heavy, stat)  # D-258.
    words, dropped = [*words, *said], dropped + felled
    said, felled = rare_field.struck_back(sim, damage, hitters)
    words, dropped = [*words, *said], dropped + felled
    momentum = next_momentum(
        state, sim.rules.data, move == "attack", outcome is not None and outcome not in _LANDED
    )
    foes = {f.id: f for f in state.fight.foes}
    hp = state.hp
    # Felling only the one more foe a companion brings marks nothing (D-170): its XP counts as paid.
    paying = any(not f.hp and not f.xp_paid for f in state.fight.foes)
    marks = talents.fight_marks(
        state,
        sim.rules.data,
        move,
        skill,
        outcome in CLEAN,
        move == "guard"
        and ended is None
        and bool(hitters or met)
        and not damage
        and not soaked
        and not held
        and not stopped  # A shell or a body that took a blow, or harm that is held, is no full stop.
        and not gone,
        move == "attack" and bool(dropped) and paying,
        partly=move == "guard" and ended is None and bool(hitters or met) and block > 0,
    )
    if empty:
        marks = {**marks, **{i: {**marks.get(i, {}), **kept} for i, kept in empty.items()}}
    words += effects.share(sim, begun)
    before = len(sim.events)
    marked = {effects.strikers_tag(effects.stance_of(state.fight))} - {""}
    marked |= ground.end_tags(sim.rules.data, state.fight)
    regrown = _end_exchange(
        sim,
        ended,
        momentum,
        opens,
        dropped,
        struck,
        walled or state.fight.held_wall,
        hitters,
        damage,
        marks,
        target,
        move == "settle",
        own.act_of(move, skill),
        opened,
        move == "guard" and outcome not in (None, Outcome.FAILURE),
    )
    closed = next(n for n, (t, _) in enumerate(sim.events) if n >= before and t == "exchange_ended")
    words += landed_words(sim.events[before:closed], foes)
    words += own.saved_words(sim.events[before:closed])
    hp += _by_later(sim.events[before:closed])
    helped = companion.told(sim.events[before:], hp)
    words += helped.words
    words += [f"{p['tag']}." for t, p in sim.events[before:] if t in GATHERED and p.get("tag")]
    words += rare_field.told(sim.events[before:])
    hp += helped.healed
    words += [
        f"{p['name']} is {p['condition']}."
        for t, p in sim.events[before:]
        if t == "condition_applied" and (p.get("tied") or p.get("tag") in marked)
    ]
    if regrown:
        words.append(f"The character regrows {regrown} HP.")
    cost = [p for t, p in sim.events[before:] if t == "effect_applied" and p["source"] == effects.STANCE]
    paid = sum(p["amount"] for p in cost)
    words += [f"{p['reason']} costs the character {p['amount']} HP." for p in cost]
    words.append(_mended(sim, hp + regrown - paid))
    words += landed_words(sim.events[closed:], foes)  # A price the fight's end called in.
    words += [f"{p['tag']}." for t, p in sim.events[closed:] if t == "condition_applied" and p.get("back")]
    losing = {  # Each foe a condition cost a hit at the exchange's end: burning, bleeding, drowning.
        p["foe"]: (c, p["damage"])
        for t, p in sim.events[before:]
        if t == "foe_hit" and (c := sim.rules.data.condition_of(str(p.get("source")))) is not None
    }
    words += [
        f"{foes[i].name} {c.verb} and is down."
        if not foes[i].hp
        else _taken(foes[i].name, lost, foes[i].hp, f" from {c.name}")
        for i, (c, lost) in losing.items()
    ]
    if state.downed:
        words.append("The character falls Downed.")
        words += [
            f"{p['said']}." for t, p in sim.events if t == "weapon_ready" and not p["shape"] and "said" in p
        ]
    words += gear.told(sim.events[closed:], sim.rules.data)
    words += talent_moves.leapt(sim, sim.events[before:])
    words.append(talent_moves.catch_wind(sim, damage))
    words.append(_next_intents(sim))
    return {
        "hits": hits,
        "foe_hp_left": left,
        "block_percent": block,
        "damage": damage,
        "hp": state.hp,
        "max_hp": state.max_hp,
        "fight_over": state.fight is None,
        "summary": " ".join(w for w in words if w),
    }


def _stopped(
    state: GameState, move: str, skill: Skill | None, outcome: Outcome | None, hitters: Sequence[Foe]
) -> list[Foe]:
    """The foes whose heavy attack this block stops whole; a small one meets only the foe it names."""
    fight = state.fight
    if fight is None or move != "guard" or skill is None or outcome not in CLEAN:
        return []
    only = fight.small_block
    return [f for f in hitters if f.intent == skill_growth.HEAVY and (not only or f.id in only)]


def _strike_back(
    sim: Simulation, skill: Skill | None, heavy: Sequence[Foe], stat: str | None
) -> tuple[list[str], int]:
    """Strike Back (D-258): each foe whose heavy attack the skill stopped loses a part of a plain hit. Returns
    the words, and how many foes it brought down."""
    state, table = sim.state, sim.rules.data.skill_growth
    skill_growth.did(sim, skill, skill_growth.STRIKE_BACK, len(heavy))
    if table is None or not skill_growth.has(state, skill, skill_growth.STRIKE_BACK) or state.downed:
        return [], 0
    assert skill is not None
    size = foe_hp.hit(state, sim.rules.data, stat) * sim.rules.data.combat.attack_hits[Outcome.SUCCESS.value]
    lost, words, felled = skill_growth.part(size, table.way(skill_growth.STRIKE_BACK).percent), [], 0
    for foe in [f for f in heavy if f.hp]:
        got = foe_hp.cut(sim, foe, lost, source="strike_back", tag=skill.name)
        words.append(_taken(foe.name, got.damage, foe.hp, f" as {skill.name} strikes back"))
        felled += int(not foe.hp)
    return words, felled


def hear_orders(sim: Simulation, choice: str | None, skill: Skill | None = None) -> tuple[list[str], int]:
    """The turn's orders are heard, before its move is played: their words, and how many foes they felled."""
    fight = sim.state.fight
    assert fight is not None
    up = fight.standing
    return own.ordered(sim, choice, skill), sum(1 for f in up if not f.hp)


def _finds_nobody(fight: Fight, target: str | None) -> str | None:
    """The words for a move that has nobody left to act on, or None if it has."""
    foe = next((f for f in fight.foes if f.id == target and not f.hp), None)
    if foe is None:
        return None if fight.standing else ""
    return f"{foe.name} is down already, so the move finds nobody."


def _struck_by_others(fight: Fight, events: Sequence[tuple[str, dict[str, Any]]]) -> list[str]:
    """The foes that another foe's blow landed on (D-210)."""
    left = {f.id: f.hp for f in fight.foes}
    return [
        _taken(p["name"], p["damage"], left[p["foe"]], f" from {p['tag']}")
        for t, p in events
        if t == "foe_hit"
    ]


def _by_later(events: Sequence[tuple[str, dict[str, Any]]]) -> int:
    """HP that effects which waited, and the paths, gave back in these events, less what they and held harm
    took."""
    late = (effects.LATER, effects.HARM, own.SOURCE, ground.SOURCE)
    found = [p for t, p in events if t == "effect_applied" and p["source"] in late]
    return sum(p["amount"] if p["kind"] == "heal" else -p["amount"] for p in found)


def _first_of_two(sim: Simulation, words: list[str], hits: int, left: int, opened: int) -> dict[str, Any]:
    """A Surge's first move is done: the exchange's blows wait for the second move (D-102)."""
    state = sim.state
    sim.by = sim.rolled = None
    if state.fight is not None and state.fight.way_use is not None:
        sim.emit("way_used", {})
    own.between(sim, opened)
    unique_fights.between(sim, opened)
    if state.fight is not None and not state.fight.standing:  # Poison, say, took the last one: it is over.
        fell = [p for t, p in sim.events[opened:] if t == "foe_hit" and not p["left"]]
        words += [f"{p['name']} is down: {p['tag']}." for p in fell if p.get("tag")]
        over = resolve_exchange(sim, "still", None, None, done={"summary": ""}, heard=(words, len(fell)))
        return over | {"hits": hits, "foe_hp_left": left}
    words.append(rare_field.next_move(sim) or "The character takes a second move before the foes strike.")
    return {
        "hits": hits,
        "foe_hp_left": left,
        "block_percent": 0,
        "damage": 0,
        "hp": state.hp,
        "max_hp": state.max_hp,
        "fight_over": False,
        "second_move": True,
        "summary": " ".join(w for w in words if w),
    }


def _mended(sim: Simulation, hp: int) -> str:
    """HP an Oath's gift mended at the exchange's end, and the HP after it, so the prose never gives the HP
    from before the mending (D-080 (14))."""
    ended = next(p for t, p in reversed(sim.events) if t == "exchange_ended")
    healed = ended.get("oath_regen", {}).get("hp", 0)
    if not healed:
        return ""
    by = (ended.get("oath_gifts") or ["The Oath"])[0]
    return f"{by} mends {healed} HP, to {hp + healed}."


def foresee(sim: Simulation, foe_id: str) -> dict[str, Any]:
    """Omens: once a fight, draw a foe's next intents now on the `combat` stream (Intent sight)."""
    state, data = sim.state, sim.rules.data
    count = strongest(state, data, "intent_sight", "intents")
    if not count:
        raise Rejected("no Oath gift lets you foresee intents")
    fight = state.fight
    if fight is None:
        raise Rejected("Omens work only in a fight")
    if fight.foreseen:
        raise Rejected("Omens are spent for this fight")
    foe = next((f for f in fight.standing if f.id == foe_id), None)
    if foe is None:
        raise Rejected(f"foe must be one of {[f.id for f in fight.standing]}")
    intents = _draw_ahead(sim, foe, count)
    sim.emit("intents_foreseen", {"foe": foe.id, "name": foe.name, "intents": intents})
    return {"foe": foe.id, "intents": intents}


def _draw_ahead(sim: Simulation, foe: Foe, count: int, last: str | None = None) -> list[str]:
    """A foe's next intents, drawn now. They follow the same `then` rule as play (D-080 (4))."""
    intents: list[str] = []
    last = last or foe.intent
    for _ in range(count):
        last = _then(sim.rules.data, last) or _draw_intent(sim, foe.kind)
        intents.append(last)
    return intents


def see_ahead(sim: Simulation) -> None:
    """Far Eye (`foresight`, D-197): each foe's next moves are drawn as far ahead as the Talent sees."""
    _fill_ahead(sim, talent_moves.foresight(sim), "intents_seen")


def _fill_ahead(sim: Simulation, ahead: int, event: str, **more: Any) -> None:
    """Draw each foe's moves up to `ahead` of its shown one; those already seen stay as they are."""
    fight = sim.state.fight
    for foe in fight.standing if fight is not None and ahead else []:
        _fill(sim, foe, ahead, event, **more)


def _fill(sim: Simulation, foe: Foe, ahead: int, event: str, **more: Any) -> None:
    missing = ahead - len(foe.intent_queue)
    if missing > 0:
        last = foe.intent_queue[-1] if foe.intent_queue else foe.intent
        drawn = [*foe.intent_queue, *_draw_ahead(sim, foe, missing, last)]
        sim.emit(event, {"foe": foe.id, "name": foe.name, "intents": drawn, **more})


def show_moves(sim: Simulation, foe: Foe, ahead: int, by: str) -> list[str]:
    """One foe's next moves show, as in a scouted fight (D-218). Returns the words."""
    _fill(sim, foe, ahead, "intents_scouted", by=by)
    shown = ", then ".join(intent_label(sim.rules.data, i, foe.kind) for i in foe.intent_queue)
    return [f"{foe.name} will show {shown}."]


def _foresee_all(sim: Simulation, acts: list[effects.Active]) -> list[str]:
    """A cast's `foresee`: every foe's next moves show, as in a scouted fight (MP2.S8). Returns the words."""
    data, words = sim.rules.data, []
    for a in [a for a in acts if a.kind == "foresee"]:
        _fill_ahead(sim, int(a.params["intents"]), "intents_scouted", by=a.effect.name)
        for foe in sim.state.fight.standing if sim.state.fight is not None else []:
            shown = ", then ".join(intent_label(data, i, foe.kind) for i in foe.intent_queue)
            words.append(f"{foe.name} will show {shown}.")
    return words


def scouted(sim: Simulation) -> None:
    """The fight was scouted (MP.S3): every foe's next intents show from the start. Omens stay unspent."""
    assert sim.state.fight is not None
    for foe in sim.state.fight.standing:
        intents = _draw_ahead(sim, foe, sim.rules.data.affinity_rules.lasting.intents)
        sim.emit("intents_scouted", {"foe": foe.id, "name": foe.name, "intents": intents})


def injure(sim: Simulation, reason: str, skill: str | None = None) -> None:
    """A lasting Injury (D-009). Overspending a skill of rank 2 or more costs that skill a rank (D-115)."""
    state = sim.state
    if skill and state.skills.get(skill, 0) >= 2:
        sim.emit("injury_gained", {"stat": "", "skill": skill, "amount": 1, "reason": reason})
        return
    injure_stat(sim, sim.rng.choose_distinct("combat", STATS, 1)[0], reason)


def injure_stat(sim: Simulation, stat: str, reason: str) -> None:
    """The stat form of an Injury. Lost Vigor lowers max HP, but a character above 0 HP keeps 1: an Injury
    never leaves them at 0 without being Downed (D-159)."""
    state = sim.state
    amount = min(INJURY_AMOUNT, state.stats[stat])
    payload: dict[str, Any] = {"stat": stat, "amount": amount, "reason": reason}
    if stat == "vigor" and 0 < state.hp <= HP_PER_VIGOR * amount:
        if state.max_hp <= HP_PER_VIGOR * amount:  # No level or Renown yet: keep a point, so 1 HP fits.
            payload["amount"] = amount - 1
        payload["hp_floor"] = 1
    sim.emit("injury_gained", payload)


def _die(sim: Simulation) -> None:
    state, table = sim.state, sim.rules.data.combat
    count = state.reckonings + 1
    permadeath = sim.rules.permadeath if state.permadeath is None else state.permadeath
    if permadeath or count >= table.final_reckoning:
        sim.emit("died", {"reckonings": state.reckonings})
        if state.fight is not None:
            casting.over(sim, "over")
            sim.emit("fight_ended", {"result": "death"})
        return
    if state.xp:
        sim.emit("xp_lost", {"amount": state.xp, "reason": f"Reckoning {count}"})
    if count >= 2:
        improve = sim.rules.data.crafts.improve
        for item_id, held in list(state.inventory.items()):  # Carried gear is lost; what is worn stays.
            if improve is not None and item_id == improve.part:
                continue  # The step it stands for is already spent (D-238).
            out = state.loose is not None and state.loose.weapon == item_id  # Its own weapon, let go of.
            keep = 1 if out or item_id in state.equipped.values() else 0
            if held > keep:
                sim.emit(
                    "item_changed", {"item": item_id, "quantity": keep - held, "reason": f"Reckoning {count}"}
                )
    if count >= 3:
        if state.level > 1:
            cls = sim.rules.data.class_of(state.class_id)
            gains = sim.rules.data.rewards.level_gains
            wanted = {cls.primary: gains.primary, cls.secondary: gains.secondary} if cls else {}
            if affinity_on(state):  # What a level gave on the affinity ruleset (MA.S1).
                wanted = affinity_gains(state, sim.rules.data)
            losses = {s: min(amount, state.stats[s]) for s, amount in wanted.items()}
            sim.emit("level_lost", {"level": state.level - 1, "losses": losses})
        injure(sim, f"Reckoning {count}")
    shrine = sim.rules.data.regions.place_of(state.last_shrine)  # G-45: back at the last shrine.
    where = {"place": shrine.id, "name": shrine.name, "region": shrine.region} if shrine else {}
    sim.emit("reckoning", {"count": count, **where})
    if state.rift is not None:  # The shrine is outside; the floor is left behind (D-116).
        sim.emit("rift_left", {"rift": state.rift.rift, "reason": f"Reckoning {count}"})
    if state.fight is not None:
        casting.over(sim, "over")
        companion.fight_over(sim, "reckoning")
        fight = state.fight
        own_talents.fight_ending(sim)
        talent_ways.fight_ends(sim)
        legend_people.fight_ending(sim, "reckoning")
        vows.fight_ending(sim, "reckoning")
        sim.emit("fight_ended", {"result": "reckoning"})
        loop_foes.fight_over(sim, fight)
        grudges.fight_over(sim, fight, "reckoning")
        rare_story.fight_ending(sim)


def leave_fight(sim: Simulation, reason: str) -> None:
    """The fight stops where it is: what has fallen is paid for, nothing is lost, and nobody comes away with
    a grudge over it (False Death and a god's shelter, D-208)."""
    pay_kills(sim)
    jobs.fallen(sim)
    bestiary.learn_fallen(sim)
    rare_field.fight_over(sim)
    effects.pay_debts(sim)
    own_talents.fight_ending(sim)
    talent_ways.fight_ends(sim)
    legend_people.fight_ending(sim)
    casting.over(sim, "over")
    vows.fight_ending(sim, "story")
    fight = sim.state.fight
    sim.emit("fight_ended", {"result": "story", "reason": reason})
    if fight is not None:
        loop_foes.fight_over(sim, fight)
    rare_story.fight_ending(sim)
    settle_levels(sim)


def last_breath_brings(state: GameState, rules: Rules) -> str:
    """What the last mark brings this character, for the page while they are Downed (MF11.S17): `_die`'s own
    rules, in words. Empty in a Trial's fight, where nobody dies."""
    if not state.downed or state.fight is None or state.in_trial_fight:
        return ""
    table, count = rules.data.combat, state.reckonings + 1
    at = f"At Last Breath {table.last_breath_marks} you die"
    if (rules.permadeath if state.permadeath is None else state.permadeath) or count >= table.final_reckoning:
        return f"{at}, and this death is final."
    shrine = rules.data.regions.place_of(state.last_shrine)
    lost = ["the XP you have toward your next Level"] if state.xp else []
    lost += ["the things you carry but don't wear"] if count >= 2 else []
    lost += (["a Level"] if state.level > 1 else []) if count >= 3 else []
    listed = f"{', '.join(lost[:-1])} and {lost[-1]}" if len(lost) > 1 else "".join(lost)
    rift = ", outside the rift," if state.rift is not None else ""
    where = f"{at} and wake at {shrine.name if shrine else 'your last shrine'}{rift} with full HP."
    price = f" You lose {listed}." if listed else ""
    return where + price + (" You also get an Injury." if count >= 3 else "")


def downed_exchange(sim: Simulation) -> dict[str, Any]:
    """A hostile exchange while Downed: the player cannot act, and a Last Breath mark is added."""
    state, table = sim.state, sim.rules.data.combat
    marks = state.last_breath + 1
    sim.emit("last_breath", {"marks": marks})
    if marks < table.last_breath_marks:
        before = len(sim.events)
        foes = {f.id: f for f in state.fight.foes} if state.fight else {}
        _end_exchange(sim, None, state.fight.momentum if state.fight else 0)
        helped = companion.told(sim.events[before:], state.hp)
        return {
            "marks": marks,
            "summary": " ".join(
                [
                    f"The character lies Downed as the foes press on: Last Breath {marks}.",
                    *landed_words(sim.events[before:], foes),
                    *helped.words,
                    _next_intents(sim),
                ]
            ),
        }
    count = state.reckonings + 1
    _die(sim)
    if state.dead:
        return {"marks": marks, "summary": "Three Last Breaths: the character dies, and this death is final."}
    shrine = sim.rules.data.regions.place_of(state.last_shrine)
    return {
        "marks": marks,
        "reckoning": count,
        "summary": f"Three Last Breaths: the character dies, and wakes at "
        f"{shrine.name if shrine else 'the last shrine'}, alive and whole. "
        f"Their Ledger shows what the Reckoning took. The fight is over. The sheet's `hour` is still "
        f"{hour_of(state.minutes)}. {told_time.WAKING}",
    }
