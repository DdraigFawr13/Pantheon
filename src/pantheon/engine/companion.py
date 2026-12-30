"""One companion: who comes along, how they fight, and why they leave (MF.S6, D-170).

A bonded beast (`engine/beasts.py`) may have the same one place, by the same rules for fights, hurt and being
left behind; it has no trust, values or story. What skills and class traits do for either is in
`engine/ally_parts.py`.

The engine rolls everything they do on its own `companion` stream, so a fight with nobody along rolls exactly
as before. How they see the character is `Npc.trust` (`engine/trust.py`); there is no second score. What they
care about makes a deed count more, and each carries a story from `world/companions/`, which the owner must
not read before it is played: the page and the Ledger never show its words.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any, NamedTuple

from pantheon.engine import (
    effects,
    foe_hp,
    grudges,
    new_talents,
    own_story,
    past,
    talent_ways,
    talents,
    trust,
    written,
)
from pantheon.engine.calendar import day_and_month
from pantheon.engine.checks import Difficulty, Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.state import Ally, Beast, Companion, EventRecord, Foe, GameState, Npc
from pantheon.engine.talents_held import Held, working
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import (
    AllyTrait,
    CompanionAct,
    Companions,
    CompanionStyle,
    Evolution,
    GameData,
    Trick,
)

SOURCE = "companion"  # On `foe_hit` and `effect_applied`: the companion did it.
MAX_TIERS_ABOVE = written.MAX_TIERS_ABOVE  # Nobody further above the character follows them.
_CHANCE_MIN, _CHANCE_MAX = 5, 95
_WEAKEST_FIRST = ("minion", "standard")


def _rules(data: GameData) -> Companions:
    if data.companions is None:
        raise Rejected("nobody can join in this build")
    return data.companions


_STONE_LIFE = "stone_life"
_PAIRS = {frozenset(key.split("_")): key for key in (_STONE_LIFE, "wind_growth", "iron_light")}


def _paired_style(data: GameData, key: str) -> CompanionStyle:
    if key == _STONE_LIFE:
        return _stone_life(data)
    styles = _rules(data).styles
    blade, shield, mender = styles["blade"], styles["shield"], styles["mender"]
    strike = blade.acts["strike"]
    if key == "wind_growth":
        return CompanionStyle(
            label="Wind and Growth",
            hits=blade.hits,
            fights="strike with Wind or bind wounds with Growth",
            acts={
                "strike": CompanionAct(
                    hit=strike.hit,
                    draw=0,
                    button="Wind · Strike",
                    next="drives a gust at your target without drawing a blow",
                ),
                "tend": CompanionAct(
                    heal=mender.acts["tend"].heal,
                    draw=mender.acts["tend"].draw,
                    button="Growth · Bind wounds",
                    next="binds your wounds with living fibres instead of attacking",
                ),
                "back": blade.acts["back"],
            },
        )
    return CompanionStyle(
        label="Iron and Light",
        hits=shield.hits,
        fights="intercept blows with Iron or attack with Light",
        acts={
            "cover": CompanionAct(
                draw=shield.acts["cover"].draw,
                button="Iron · Guard",
                next="braces an iron guard to take blows in your place",
            ),
            "strike": CompanionAct(
                hit=strike.hit,
                draw=0,
                button="Light · Strike",
                next="aims a flash at your target without intercepting blows",
            ),
            "back": shield.acts["back"],
        },
    )


def _combined(style: CompanionStyle) -> CompanionAct:
    """Split attention between the two signature actions. Use their existing rates."""
    heal = style.acts["tend"].heal // 2 if "tend" in style.acts else 0
    draw = style.acts["cover"].draw // 2 if "cover" in style.acts else 0
    hit = 0 if heal and draw else style.acts["strike"].hit // 2
    if not hit:
        effect = f"shields you while mending up to {heal}% of your maximum HP"
    elif heal:
        effect = f"aims a less accurate gust while mending up to {heal}% of your maximum HP"
    else:
        effect = "risks a less accurate flash of light from behind an iron guard"
    if draw:
        effect += f". {draw}% chance to take a blow for you"
    return CompanionAct(heal=heal, draw=draw, hit=hit, button="Combine", next=effect)


def _stone_life(data: GameData) -> CompanionStyle:
    """An affinity survivor trades the mender's simultaneous attack for a choice of duties."""
    styles = _rules(data).styles
    mender = styles["mender"]
    cover = styles["shield"].acts["cover"]
    tend = mender.acts["tend"]
    return CompanionStyle(
        label="Stone and Life",
        hits=mender.hits,
        fights="draw blows with Stone or heal with Life, one duty per exchange",
        acts={
            "cover": CompanionAct(
                draw=cover.draw,
                button="Stone · Cover me",
                next=f"steps in behind a stone shield. {cover.draw}% chance to take a blow meant for you",
            ),
            "tend": CompanionAct(
                draw=tend.draw,
                heal=tend.heal,
                button="Life · Mend me",
                next=f"heals up to {tend.heal}% of your maximum HP. {tend.draw}% chance to draw a blow",
            ),
            "strike": mender.acts["strike"],
            "back": mender.acts["back"],
        },
    )


def style_of(data: GameData, style: str) -> CompanionStyle:
    """A person's style or a beast's way."""
    if style in _PAIRS.values():
        return _paired_style(data, style)
    known: list[tuple[str, CompanionStyle]] = [*_rules(data).styles.items(), *_rules(data).ways.items()]
    found = next((s for name, s in known if name == style), None)
    if found is None:
        raise Rejected(f"style must be one of {sorted(_rules(data).styles)}")
    return found


def _orders(style: CompanionStyle, ally: Ally) -> dict[str, CompanionAct]:
    orders: dict[str, CompanionAct] = {}
    for name, rule in style.acts.items():
        orders[name] = rule
    if ally.trusted and ally.style in _PAIRS.values():
        orders["combine"] = _combined(style)
    return orders


def _act_of(data: GameData, ally: Ally, act: str) -> CompanionAct:
    style = style_of(data, ally.style)
    orders = _orders(style, ally)
    if act not in orders:
        raise Rejected(f"{style.label} can {', '.join(orders)}")
    return orders[act]


def _person(state: GameState, npc: str) -> Npc:
    return next(n for n in state.npcs if n.id == npc)


def with_you(state: GameState) -> Npc | None:
    """The person travelling with the character, wherever they are; None when nobody has joined, or a beast
    has the place. Trust, values, stories and deeds read this."""
    held = state.companion
    return _person(state, held.npc) if held is not None and held.npc is not None else None


class Beside(NamedTuple):
    """Whoever has the companion's place, person or beast."""

    name: str
    hurt_until: int | None
    person: Npc | None  # None for a beast.

    @property
    def tag(self) -> dict[str, Any]:
        """Who an event is about."""
        if self.person is None:
            return {"npc": None, "name": self.name, "beast": True}
        return {"npc": self.person.id, "name": self.name}


def beside(state: GameState) -> Beside | None:
    """Whoever has the place, wherever they are now; None when it is empty."""
    if state.companion is not None and state.companion.beast:
        assert state.beast is not None
        return Beside(state.beast.called, state.beast.hurt_until, None)
    person = with_you(state)
    return Beside(person.name, person.hurt_until, person) if person is not None else None


def hurt(state: GameState, until: int | None) -> bool:
    return until is not None and state.day < until


def fit_beast(state: GameState) -> Beast | None:
    """The beast, while it is beside the character, found and not hurt."""
    held, beast = state.companion, state.beast
    if held is None or not held.beast or held.search_until is not None or beast is None:
        return None
    return None if hurt(state, beast.hurt_until) else beast


def tricks_of(state: GameState, data: GameData) -> list[Trick]:
    """What the beast has learned."""
    known = state.beast.tricks if state.beast is not None else []
    return [t for name, t in _rules(data).tricks.items() if name in known]


# Joining: the narrator may offer, and only the player says yes.


def _check_offer(sim: Simulation, person: Npc) -> None:
    """Everything that keeps this person from joining now. Read again when the player answers."""
    state, data = sim.state, sim.rules.data
    held = state.companion
    if held is not None and held.beast and held.search_until is not None:
        raise Rejected("the character's beast is left behind; find it or give up looking first")
    if held is not None and not held.beast:
        raise Rejected("someone is already with the character; one companion at a time")
    if state.fight is not None or state.downed:
        raise Rejected("nobody joins in a fight or while the character is Downed")
    if not state.rival_affinities and data.rival is not None and person.id == data.rival.id:
        raise Rejected(f"{person.name} is the rival and walks their own road")
    past.refuse_joining(state, person)
    if person.role.strip().lower().startswith("vessel"):
        raise Rejected(f"{person.name} speaks for a god and cannot be a companion")
    if person.betrayed:
        raise Rejected(f"{person.name} holds a betrayal not made right")
    if grudges.held_by(state, person.name) is not None:
        raise Rejected(f"{person.name} holds a grudge that is not settled")
    if person.disposition not in ("friendly", "trusted"):
        raise Rejected(f"{person.name} is {person.disposition}; only someone Friendly or Trusted comes along")
    if person.tier > state.tier + MAX_TIERS_ABOVE:
        raise Rejected(f"{person.name} is too far above the character to follow them")


def _values(sim: Simulation, person: Npc, cares: str | None, cannot_stand: str | None) -> dict[str, str]:
    """The person's two values: the ones they already have, else the narrator's."""
    if person.cares:
        return {"cares": person.cares, "cannot_stand": person.cannot_stand}
    if not cares or not cannot_stand:
        raise Rejected(
            f"say what {person.name} cares about and what they can't stand: cares and cannot_stand"
        )
    return {"cares": cares, "cannot_stand": cannot_stand}


def offer(
    sim: Simulation, name: str, style: str, cares: str | None = None, cannot_stand: str | None = None
) -> dict[str, Any]:
    state, person = sim.state, trust.known(sim.state, name)
    if person is with_you(state) and not person.cares:  # They joined before companions had values.
        values = _values(sim, person, cares, cannot_stand)
        sim.emit("companion_values", {"npc": person.id, "name": person.name, **values})
        return {"npc": person.name, "note": "Their values are recorded."}
    card = written.card_of(sim.rules.data, person)
    style = card.style if card is not None else style  # Someone written in advance fights as they do.
    rival = sim.rules.data.rival
    pair = _PAIRS.get(frozenset(state.rival_affinities))
    if rival and person.id == rival.id and pair:
        style = pair
    elif style in _PAIRS.values():
        raise Rejected("This style requires the matching survivor")
    label = style_of(sim.rules.data, style).label
    if state.companion_offer is not None or state.beast_offer is not None:
        raise Rejected("an offer to come along is already open")
    if state.story_offer is not None:
        raise Rejected("a story's card waits for the player's answer first")
    if state.offered_on or state.clash is not None:
        raise Rejected("an Oath waits for the player's answer first")
    _check_offer(sim, person)
    asked = [sim.checks[check] for check, npc in sim.asked.items() if npc == person.id]
    if person.disposition == "friendly" and all(o is Outcome.FAILURE for o in asked):
        raise Rejected(
            f"{person.name} is Friendly, so they come only after a request_check this turn with asks naming "
            "them that did not fail"
        )
    values = _values(sim, person, cares, cannot_stand)
    sim.emit(
        "companion_offered",
        {"npc": person.id, "name": person.name, "style": style, "label": label, "turn": sim.turn, **values},
    )
    return {"npc": person.name, "note": "The game asks the player; never answer for them."}


def answer(sim: Simulation, yes: bool) -> str:
    """The player's own yes or no. Returns the line the narrator is told."""
    waiting = sim.state.companion_offer
    if waiting is None:
        raise Rejected("nobody is waiting to come along")
    person = _person(sim.state, waiting.npc)
    if not yes:
        sim.emit("companion_declined", {"npc": person.id, "name": person.name, "reason": "refused"})
        return f"[I tell {person.name} not to come along. Narrate the moment.]"
    _check_offer(sim, person)
    label = style_of(sim.rules.data, waiting.style).label
    if sim.state.companion is not None:  # The one place: the beast waits, at no cost (D-181).
        assert sim.state.beast is not None
        sim.emit("beast_waits", {"name": sim.state.beast.called, "for": person.name})
    sim.emit(
        "companion_joined",
        {
            "npc": person.id,
            "name": person.name,
            "style": waiting.style,
            "label": label,
            "since_day": sim.state.day,
            "since_turn": sim.turn,
        },
    )
    return f"[{person.name} comes along with me. Narrate the moment.]"


def offer_choices(state: GameState, data: GameData) -> list[tuple[str, str, str]]:
    """The open offer as the player's choices: (id, label, terms)."""
    waiting = state.companion_offer
    if waiting is None:
        return []
    person, style = _person(state, waiting.npc), style_of(data, waiting.style)
    terms = (
        f"In a fight: {style.label}, {style.hits} hits, {style.fights}. Fights grow to match. "
        "The offer lapses after your next turn."
    )
    return [
        ("companion:yes", f"Travel with {person.name}", terms),
        ("companion:no", f"Go on without {person.name}", "No harm done. They may offer again."),
    ]


# In a fight.


def fighter(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The companion as a new fight takes them in, or None when nobody fit is there."""
    side, held = beside(state), state.companion
    if side is None or held is None or held.search_until is not None or hurt(state, side.hurt_until):
        return None
    style, person = style_of(data, held.style), side.person
    if person is not None and person.away:  # Their story took them this very turn (MF.S6d).
        return None
    trait = ally_trait(state, data)
    rally = trait.hit if trait is not None else 0
    if person is None:
        tricks = tricks_of(state, data)
        more = sum(t.hits for t in tricks) + _hardy(state, data)
        return {
            **side.tag,
            "style": held.style,
            "tier": state.tier,
            "hits_left": style.hits + more,
            "act": next(iter(style.acts)),
            "more_hits": more,
            "hit_bonus": rally + sum(t.hit for t in tricks),
            "bond": any(t.sure for t in tricks),
            "prone": max((t.prone for t in tricks), default=0),
        }
    return {
        "npc": person.id,
        "name": person.name,
        "style": held.style,
        "tier": max(person.tier, state.tier),
        "trusted": person.disposition == "trusted",
        "hits_left": style.hits,
        "act": next(iter(style.acts)),
        **({"bond": True} if person.story is not None and person.story.bond else {}),
        **({"hit_bonus": rally} if rally else {}),
    }


def ally_trait(state: GameState, data: GameData) -> AllyTrait | None:
    """What the character's class trait does for a companion; an evolved class has its base class's."""
    cls = data.class_of(state.class_id)
    if cls is None or data.companions is None:
        return None
    return data.companions.ally_traits.get(cls.from_class if isinstance(cls, Evolution) else cls.id)


def _hardy(state: GameState, data: GameData) -> int:
    """Hits a known skill, such as Bonded Beast, adds to a beast's."""
    rows = data.ally_skills.skills.items()
    return sum(rule.hits for skill, rule in rows if rule.part == "hardy" and skill in state.skills)


def full_hits(data: GameData, ally: Ally) -> int:
    """The hits they started this fight with."""
    return style_of(data, ally.style).hits + ally.more_hits


def protect(state: GameState, people: Sequence[str]) -> None:
    """Nobody fights the person at their side as a foe, whatever the story says (D-170)."""
    person = with_you(state)
    if person is not None and person.name.casefold() in [name.strip().casefold() for name in people]:
        raise Rejected(f"{person.name} is the character's companion and never fights against them")


def one_more(threats: Sequence[str], room: int) -> int | None:
    """Which foe a fight with a companion has one more of: the last of the weakest. None when one more does
    not fit, because the foe stands alone, all are elite or the fight is full; then each is tougher."""
    if len(threats) < 2 or room < 1:
        return None
    for threat in _WEAKEST_FIRST:
        if threat in threats:
            return len(threats) - 1 - list(reversed(threats)).index(threat)
    return None


def another(name: str) -> str:
    bare = name.strip()
    for article in ("the ", "a ", "an "):
        if bare.lower().startswith(article):
            bare = bare[len(article) :]
    return f"Another {bare}"


def check_order(sim: Simulation, act: str) -> Ally:
    fight = sim.state.fight
    if fight is None or fight.ally is None:
        raise Rejected("no companion is in a fight")
    if not fight.ally.hits_left:
        raise Rejected(f"{fight.ally.name} is down")
    _act_of(sim.rules.data, fight.ally, act)
    return fight.ally


def order(sim: Simulation, act: str) -> None:
    """The player tells them what to do. It costs nothing and lasts until changed or the fight ends."""
    ally = check_order(sim, act)
    if act != ally.act:
        sim.emit("companion_ordered", {**_tag(ally), "act": act})


def _tag(ally: Ally) -> dict[str, Any]:
    return {"npc": ally.npc, "name": ally.name, **({"beast": True} if ally.beast else {})}


def draw(sim: Simulation, hitters: Sequence[Foe]) -> tuple[list[Foe], list[str]]:
    """Each foe about to land a blow may strike the companion instead. Returns those foes and the words.

    One thing at most spares them each blow (D-181): the Bulwark trait takes the first of the exchange, then
    a `take` part, then a `shield` part. Before all of them, a `hold` that takes their harm (MP2.S10) lets no
    blow through to them. A blow that lands on the character whole is not in the list; a share
    of one is read from the events by `shared`."""
    from pantheon.engine import adapted_talents, combat, rare_story  # Here: they import us.

    state = sim.state
    fight, drawn, words = state.fight, [], []
    ally = fight.ally if fight is not None else None
    if fight is None or ally is None:
        return [], []
    rules = _rules(sim.rules.data)
    chance = _act_of(sim.rules.data, ally, ally.act).draw
    guarded, held = ally.guarded, effects.holding(fight, companion=True) is not None
    shade_ready, stood, spared = shade_for_ally(sim), False, []
    for foe in hitters if chance else ():
        if adapted_talents.goaded(state, foe):  # Cutting Words (D-216): it goes for the character alone.
            continue
        if not ally.hits_left or sim.rng.roll("companion", 100) > chance:
            continue
        kin = ally.hits_left <= 1 and rare_story.takes_for_kin(
            state, sim.rules.data, ally.npc, combat.blow_percent(state, sim.rules.data, foe)
        )
        if shade_ready:  # The shade stands in front of the companion this turn (D-257).
            shade_ready = False
            sim.emit("shade_struck", {"foe": foe.id})
            words.append(f"A shade takes {foe.name}'s blow, meant for {ally.name}, and is gone.")
            spared.append(foe)
            continue
        if held or guarded or ally.take_blows or kin:
            percent = 100 if held or guarded else ally.take_percent if ally.take_blows else 50
            how = "hold" if held else "trait" if guarded else "take" if ally.take_blows else "kin"
            sim.emit(
                "companion_spared",
                {"name": ally.name, "foe": foe.id, "by": foe.name, "how": how, "percent": percent},
            )
            guarded = False
            whole = percent == 100
            if not whole:
                drawn.append(foe)
            words.append(
                f"The character takes {'' if whole else 'part of '}{foe.name}'s blow, meant for {ally.name}."
            )
            continue
        shielded = ally.shield > 0
        full = rules.heavy_blow_hits if foe.intent == "heavy" else 1
        most = ally.hits_left - (1 if fight.holy else 0)  # Nobody falls on holy ground (MF16).
        distrusts = talent_ways.grew(state, sim.rules.data, "distrust_magic", 1)
        if foe.intent == "heavy" and foe.affinity and distrusts is not None:  # D-257.
            full = max(0, full - 1)
        hits = max(0, min(most, full - (1 if shielded else 0)))
        if hits and hits >= ally.hits_left and not stood and (stand := _stands(sim)) is not None:
            stood = True  # For the whole turn, as it does for the character.
            tag = f"{stand.label}: {ally.name} would go down, and stays up"
            sim.emit("last_stand", {"talent": stand.id, "name": stand.label, "tag": tag})
            words.append(f"{tag}.")
        if stood:
            hits = min(hits, ally.hits_left - 1)
        left = ally.hits_left - hits
        sim.emit(
            "companion_hit",
            {
                "name": ally.name,
                "foe": foe.id,
                "by": foe.name,
                "hits": hits,
                "left": left,
                **({"shielded": True} if shielded else {}),
            },
        )
        drawn.append(foe)
        turned = ", softened," if shielded else ""
        words.append(
            f"{foe.name}'s blow{turned} lands on {ally.name} instead, "
            + (f"who has {left} hit{'s' if left > 1 else ''} left." if left else "who goes down, hurt.")
        )
        if not left:
            _get_hurt(sim, _tag(ally))
    return [*drawn, *spared], words


def shade_for_ally(sim: Simulation) -> bool:
    """Whether a shade waits this turn for an attack meant for the companion (D-257)."""
    fight, held = sim.state.fight, talent_ways.grew(sim.state, sim.rules.data, "shade", 1)
    return fight is not None and fight.shades > 0 and talent_ways.said(sim.state, held, "companion")


def _stands(sim: Simulation) -> Held | None:
    """`last_stand`, way 1 (D-257): its one use saves the companion, when the player says so."""
    stand = talents.stand_ready(sim.state, sim.rules.data)
    saves = stand is not None and stand.way(1) and talent_ways.said(sim.state, stand, "companion")
    return stand if saves else None


def shared(events: Sequence[EventRecord]) -> dict[str, int]:
    """Foe id to the percent of its blow, drawn to the companion, that lands on the character all the same."""
    return {
        p["foe"]: p["percent"]
        for type_, p in events
        if type_ == "companion_spared" and p["percent"] < 100  # A whole blow is the foe's own.
    }


def _get_hurt(sim: Simulation, who: dict[str, Any]) -> None:
    until = sim.state.day + _rules(sim.rules.data).hurt_days
    sim.emit("companion_hurt", {**who, "until": until})


def steadied(sim: Simulation, by_id: str, by: str, double: bool = False) -> None:
    """The companion's attack this turn hits as surely as one can, for twice as much with `double` (Free
    Combination, Spend Early; D-257)."""
    ally = sim.state.fight.ally if sim.state.fight is not None else None
    if ally is None or not ally.hits_left:
        return
    words = f"{by}: {ally.name}'s next attack almost always hits"
    part = {"skill": by_id, "by": by, "name": ally.name, "part": "steady", "words": words}
    sim.emit("ally_part", {**part, "amount": 100, "exchanges": 1})
    if double:
        words = f"{by}: {ally.name}'s next hit does twice as much"
        sim.emit("ally_part", {**part, "part": "sharpen", "words": words, "exchanges": 1})


def _toll(sim: Simulation) -> bool:
    """Pay the Toll, way 2 (D-257): the player has said they pay for the companion's miss this turn."""
    from pantheon.engine import talent_days  # It imports what imports this module.

    return talent_days.ally_toll(sim)


def hit_chance(data: GameData, tier: int, trusted: bool, act: CompanionAct, foe: Foe, bonus: int = 0) -> int:
    rules = _rules(data)
    chance = act.hit + (tier - foe.tier) * rules.tier_step + (rules.trusted_bonus if trusted else 0) + bonus
    return max(_CHANCE_MIN, min(_CHANCE_MAX, chance))


def act(sim: Simulation, target: str | None, strike: bool = True) -> None:
    """The companion's own part of the exchange, after the foes' blows, and once more for each `again`. They
    hold back (`strike` False) while the character settles a foe (D-189)."""
    fight = sim.state.fight
    for _ in range(1 + fight.ally.again if fight is not None and fight.ally is not None else 0):
        _act_once(sim, target, strike)


def _act_once(sim: Simulation, target: str | None, strike: bool) -> None:
    """A heal, then a strike at the player's target if it still stands, else at the first foe. A foe they fell
    is not the player's (`dropped`)."""
    from pantheon.engine import adapted_talents  # It imports this module.

    state, fight = sim.state, sim.state.fight
    if fight is None or fight.ally is None or not fight.ally.hits_left:
        return
    ally = fight.ally
    rule = _act_of(sim.rules.data, ally, ally.act)
    if rule.heal and state.mendable and not state.downed:
        size = talents.part_less(
            state, sim.rules.data, math.ceil(state.max_hp * rule.heal / 100), healing=True
        )
        amount = min(state.mendable, size)
        sim.emit(
            "effect_applied",
            {
                "kind": "heal",
                "amount": amount,
                "source": SOURCE,
                "by": ally.name,
                "reason": f"{ally.name} tends you",
            },
        )
    foe = next((f for f in fight.reachable if f.id == target), next(iter(fight.reachable), None))
    if foe is None or not rule.hit or not strike:
        return
    bonus = ally.hit_bonus + (ally.steady if ally.steady_left else 0)
    chance = hit_chance(sim.rules.data, ally.tier, ally.trusted, rule, foe, bonus)
    seen = fight.talent_marks.get(adapted_talents.ALLY_NEXT)  # Looked at already (D-257).
    sure = new_talents.ally_sure(sim, foe)  # Follow the Trick (D-257).
    hit = sure or (seen or sim.rng.roll("companion", 100)) <= chance
    if seen:
        sim.emit("talent_marked", {"set": {adapted_talents.ALLY_NEXT: 0}})
    bonded = not hit and ally.bond
    if bonded:  # Once a fight, their first miss hits instead (MF.S6b), or a beast's (Sure Bite).
        sim.emit("companion_bond", _tag(ally))
    hit = hit or (not bonded and _toll(sim))
    if hit or bonded:
        said: dict[str, Any] = {"source": SOURCE, "tag": ally.name, **({"bond": True} if bonded else {})}
        size = foe_hp.companion_hit(sim.state, sim.rules.data, ally.tier)
        size = adapted_talents.ally_uses_weakness(sim, foe, size)
        foe_hp.land(sim, foe, 2 if ally.sharpen_left else 1, size, **said)
        if ally.prone and foe.hp:  # One more than the trick says: this exchange's own end counts one.
            apply_condition(sim, foe, "prone", ally.prone + 1, tag="Bring Down")
        if ally.prone:
            sim.emit("beast_prone", {"name": ally.name, "foe": foe.id})
    else:
        adapted_talents.ally_missed(sim, foe, foe_hp.companion_hit(sim.state, sim.rules.data, ally.tier))


class Helped(NamedTuple):
    words: list[str]
    healed: int


def told(events: Sequence[EventRecord], hp: int) -> Helped:
    """What the companion did in these events, for the summary. `hp` is the HP before their heal."""
    words, healed = [], 0
    for type_, payload in events:
        if payload.get("source") != SOURCE:
            continue
        if type_ == "effect_applied":
            healed += payload["amount"]
            words.append(f"{payload['by']} tends the character for {payload['amount']} HP, to {hp + healed}.")
        elif type_ == "foe_hit":
            saved = ", a blow that looked sure to miss" if payload.get("bond") else ""
            words.append(f"{payload['tag']} hits {payload['name']} for {payload['damage']} HP{saved}.")
    return Helped(words, healed)


def fight_over(sim: Simulation, result: str) -> None:
    """Called just before a fight ends: someone down when the character fled or died is left behind."""
    fight = sim.state.fight
    ally = fight.ally if fight is not None else None
    if ally is None or ally.hits_left or ally.carried or result not in ("fled", "reckoning"):
        return
    if result == "fled" and any(
        t.params["act"] == "flee" and t.way(1) for t in working(sim.state, sim.rules.data, "once")
    ):
        return  # Take the Door (D-257): they always get away too.
    until = sim.state.day + _rules(sim.rules.data).search_days
    sim.emit("companion_left_behind", {**_tag(ally), "until": until})


def carry_out(sim: Simulation) -> list[str]:
    """A skill that has grown For Two gets a companion who is down out of the fight too (D-258)."""
    ally = sim.state.fight.ally if sim.state.fight is not None else None
    if ally is None or ally.hits_left:
        return []
    sim.emit("companion_carried", _tag(ally))
    return [f"{ally.name}, who is down, gets away with the character."]


def hurt_beside(state: GameState) -> Beside | None:
    """The companion, if they are with the character and hurt."""
    side, held = beside(state), state.companion
    if side is None or held is None or held.search_until is not None or not hurt(state, side.hurt_until):
        return None
    return side


def tend(sim: Simulation) -> str:
    """A Mend that has grown For Two, outside a fight: a hurt companion can fight again a day sooner."""
    side = hurt_beside(sim.state)
    if side is None or side.hurt_until is None:
        return ""
    sim.emit("companion_tended", {**side.tag, "until": side.hurt_until - 1})
    now = beside(sim.state)
    well = now is not None and not hurt(sim.state, now.hurt_until)
    when = "can fight again now" if well else f"can fight again on {day_and_month(side.hurt_until - 1)}"
    return f"{side.name} is better too, and {when}."


# Left behind, opinions, and parting.


def check_search(sim: Simulation, difficulty: Difficulty, challenge_tier: int) -> None:
    """A check that looks for a companion left behind: Hard at the character's own tier, once a day."""
    held, person = sim.state.companion, beside(sim.state)
    if held is None or person is None or held.search_until is None:
        raise Rejected("no companion has been left behind")
    if sim.state.day > held.search_until:
        raise Rejected(f"too late: {person.name} is lost")
    if held.searched_on == sim.state.day or sim.search_check is not None:
        raise Rejected(f"the character has looked for {person.name} today; once a day")
    if difficulty is not Difficulty.HARD or challenge_tier != sim.state.tier:
        raise Rejected(f"looking for {person.name} is hard at challenge_tier {sim.state.tier}")


def search_words(sim: Simulation, outcome: Outcome) -> str:
    person = beside(sim.state)
    assert person is not None
    if outcome is Outcome.FAILURE:
        return f"{person.name} is not found today."
    return f"{person.name} is found: alive, hurt, and with the character again."


def _part(sim: Simulation, side: Beside, reason: str) -> None:
    waiting = own_story.open_step(sim.state, side.person) if side.person is not None else None
    if waiting is not None:  # Their story waits; it opens again if they come back.
        sim.emit("hook_closed", {"hook_id": waiting.id, "reason": f"{side.name} left"})
    lost_on = {"day": sim.state.day} if side.person is None else {}
    sim.emit("companion_parted", {**side.tag, "reason": reason, **lost_on})


def part(sim: Simulation) -> str:
    """The player parts ways, or gives up looking for someone left behind, which loses them."""
    held, person = sim.state.companion, beside(sim.state)
    if held is None or person is None:
        raise Rejected("nobody is with the character")
    if sim.state.fight is not None:
        raise Rejected("nobody leaves in the middle of a fight")
    if held.search_until is not None:
        _part(sim, person, "lost")
        return f"[I give up looking for {person.name}. Narrate the moment.]"
    if person.person is None:
        raise Rejected(f"{person.name} is bonded to the character; tell it to wait instead")
    _part(sim, person, "choice")
    return f"[I part ways with {person.name}. Narrate the parting.]"


def leave(sim: Simulation, reason: str) -> None:
    """Whoever is with the character leaves their side for a reason the engine gives (D-208)."""
    side = beside(sim.state)
    assert side is not None
    _part(sim, side, reason)


def settle(sim: Simulation, story: bool = True) -> None:
    """Before a commit: an old offer lapses, a search is counted, and the companion acts on what they think.
    `story` is False for a player command, which is no turn."""
    _settle(sim, story)
    if not sim.state.dead:
        trust.close_visits_of_the_gone(sim)


def _settle(sim: Simulation, story: bool) -> None:
    state = sim.state
    if state.dead:
        return
    own_story.count_ends(sim)
    if story:
        written.settle(sim)
    waiting = state.companion_offer
    if story and waiting is not None and waiting.turn < sim.turn:
        name = _person(state, waiting.npc).name
        sim.emit("companion_declined", {"npc": waiting.npc, "name": name, "reason": "lapsed"})
    held, side = state.companion, beside(state)
    if held is None or side is None:
        return
    if side.person is not None and held.since_turn is None:  # A save from before stories counted turns.
        sim.emit("companion_clock_set", {"turn": sim.turn})
    if side.person is not None and side.person.away:
        _part(sim, side, side.person.fate)
        for hook in [h for h in state.hooks if h.who == side.name and not (h.resolved or h.grudge)]:
            sim.emit("hook_closed", {"hook_id": hook.id, "reason": f"{side.name} is gone for good"})
        return
    if sim.search_check is not None:  # Read here, so a reroll of the check has already counted.
        check_id, day = sim.search_check
        found = sim.checks[check_id] is not Outcome.FAILURE
        sim.search_check = None
        sim.emit("companion_searched", {**side.tag, "day": day, "found": found})
        if found:
            _get_hurt(sim, side.tag)
    if held.search_until is not None:
        returns = side.person is None and any(t.returns for t in tricks_of(state, sim.rules.data))
        if returns and state.day >= held.search_until:  # Finds Its Way (D-181).
            sim.emit("companion_searched", {**side.tag, "day": state.day, "found": True, "returned": True})
            _get_hurt(sim, side.tag)
        elif state.day > held.search_until:
            _part(sim, side, "lost")
        return
    person = side.person
    if person is None:
        return
    if person.betrayed:
        _part(sim, side, "betrayal")
    elif state.fight is None and person.disposition in ("wary", "hostile"):
        _part(sim, side, "trust")
    elif story:
        _warn(sim, person, held.warned)
        own_story.go_on(sim, person, held)


def _warn(sim: Simulation, person: Npc, stage: str) -> None:
    """Each time their word falls to Neutral, the narrator's next turn holds one warning."""
    following = {"": "due", "due": "told"}.get(stage, stage) if person.disposition == "neutral" else ""
    if following != stage:
        sim.emit("companion_warned", {"npc": person.id, "name": person.name, "stage": following})


# What they care about, and their own story (MF.S6b).


def touched(sim: Simulation, person: Npc, kind: str, touches: str | None) -> tuple[str, int]:
    """The value a deed touches, in words, and what that adds to its size; nothing when it touches none."""
    if touches is None:
        return "", 0
    held, rules = sim.state.companion, _rules(sim.rules.data)
    if held is None or held.npc != person.id or held.search_until is not None or not person.cares:
        raise Rejected(
            f"touches is only for the companion while they are with the character, not for {person.name} now"
        )
    warm = trust.SIZES[kind] > 0
    if warm != (touches == "cares"):
        raise Rejected(
            "a kindness, help or amends can touch what they care about, and a slight, harm or betrayal what "
            "they can't stand; leave touches out"
        )
    return _value_words(sim.rules.data, person)[0 if warm else 1], rules.value_bonus


def _value_words(data: GameData, person: Npc) -> tuple[str, str]:
    values = _rules(data).values
    cares = next((words for i, words in values.cares.items() if i == person.cares), "")
    return cares, next((words for i, words in values.cannot_stand.items() if i == person.cannot_stand), "")


# What the narrator and the page read.


def shape(state: GameState, hurt_until: int | None, beside: bool = True) -> str:
    held = state.companion
    if beside and held is not None and held.search_until is not None:
        return f"left behind, hurt; can be found until {day_and_month(held.search_until)}"
    if hurt_until is not None and hurt(state, hurt_until):
        return f"hurt, back in the fight on {day_and_month(hurt_until)}"
    return "fit to fight"


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's due material about the companion."""
    out = []
    if state.companion_offer is not None:
        name = _person(state, state.companion_offer.npc).name
        out.append(
            f"{name} has offered to come along, and the game asks the player: never answer it in prose or in "
            "suggest_actions."
        )
    held, side = state.companion, beside(state)
    if held is None or side is None:
        return out
    if held.search_until is not None:
        returns = side.person is None and any(t.returns for t in tricks_of(state, data))
        end = "when it comes back by itself" if returns else "then lost for good"
        return [
            *out,
            f"Left behind: {side.name}, {shape(state, side.hurt_until)}, {end}. When the character "
            "looks for them, request_check with find_companion true, hard, at the character's tier, once a "
            "day. Nothing else finds them.",
        ]
    ally = state.fight.ally if state.fight is not None else None
    person = side.person
    if person is not None:
        out += _person_lines(state, data, person, held)
    if ally is not None:
        does = _act_of(data, ally, ally.act).next
        out.append(
            f"In the fight {ally.name} "
            + (f"{does}; {ally.hits_left} hits left." if ally.hits_left else "is down.")
        )
    return out


def _person_lines(state: GameState, data: GameData, person: Npc, held: Companion) -> list[str]:
    out = [
        f"With you: {person.name}, {person.disposition}, {style_of(data, held.style).label}, "
        f"{shape(state, person.hurt_until)}. They are present and see what the character does."
    ]
    if held.style in _PAIRS.values() and state.fight and state.fight.ally:
        ally = state.fight.ally
        if ally.trusted and ally.hits_left:
            out.append(
                "Only on the player's order, Combine splits attention across both affinities. "
                "Use the engine's results for each effect."
            )
    cares, cannot_stand = _value_words(data, person)
    if cares:
        out.append(
            f"{person.name} cares about {cares}, and can't stand {cannot_stand}: their opinions come from "
            "this. A deed that touches one takes touches in remember_deed."
        )
    else:
        out.append(
            f"What {person.name} cares about is not recorded: call offer_companion for them once, with cares "
            "and cannot_stand. It only records them."
        )
    if state.fight is None:
        out += own_story.lines(state, data, person)
    if held.warned == "due":
        out.append(
            f"{person.name} is no longer sure of the character: this scene, have them say so once, plainly, "
            "with what they hold against them, and that they may leave."
        )
    return out


def fight_card(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The companion's row on the fight screen: hits left, their next act and the player's orders."""
    ally = state.fight.ally if state.fight is not None else None
    if ally is None:
        return None
    style = style_of(data, ally.style)
    left = ally.hits_left
    orders = _orders(style, ally)
    label = style.label if ally.style in _PAIRS.values() else style.label.split(" ")[-1]
    return {
        "name": ally.name,
        "style": f"{label} · with you",
        "hits_left": left,
        "state": f"{left} hit{'' if left == 1 else 's'} left" if left else "down",
        "next": orders[ally.act].next if left else "",
        "orders": [
            {"id": name, "label": rule.button, "next": rule.next, "on": name == ally.act}
            for name, rule in orders.items()
        ]
        if left and not state.downed
        else [],
    }


def person_card(state: GameState, data: GameData, person: Npc) -> list[list[str]] | None:
    """What a companion's entry in the People list adds; None for everyone else."""
    held = state.companion
    if held is None or held.npc != person.id:
        return None
    style = style_of(data, held.style)
    now = shape(state, person.hurt_until)
    rows = [["Fights as", f"{style.label}: {style.fights}"], ["Shape", now[:1].upper() + now[1:]]]
    if held.style in _PAIRS.values():
        rows.append(
            [
                "Trusted",
                "Combine both affinities in one exchange at reduced strength. "
                "Available in fights started while Trusted.",
            ]
        )
    cares, cannot_stand = _value_words(data, person)
    if cares:
        rows += [["Cares about", cares], ["Can't stand", cannot_stand]]
    if person.story is not None and person.story.bond:
        rows.append(["Bond", "Once a fight, their first miss hits instead"])
    return rows
