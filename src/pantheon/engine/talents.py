"""Talents: one rule of the character's own that changes how their skills work (magic S2; D-056, D-058).

The engine offers three (A3), the player picks one and names it (A11), and it gains a facet at each tier from
Tier 2 (A10). Every amount comes from `world/data/talents.yaml`; the narrator only suggests a name in prose.
This module holds no fight rules: `traits.skill_cost`, `magic.bonuses` and `combat` read `params` from here.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from pantheon.engine import affinity
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import Evolution, GameData, Skill, Talent

OFFER_SIZE = 3
_NAME = re.compile(r"^(?:[^\W\d_]|[' -])+$")  # Letters (any script), spaces, apostrophes, hyphens (A11).


def talent(state: GameState, data: GameData) -> Talent | None:
    return data.talent_of(state.talent)


def params(state: GameState, data: GameData) -> dict[str, Any]:
    """The Talent's params after every facet gained: the base params plus each growth step's adds."""
    chosen = talent(state, data)
    if chosen is None or data.talents is None:
        return {}
    found: dict[str, Any] = {"check_bonus": 0, **chosen.params}
    for tier in state.talent_facets:
        for step in data.talents.growth.get(chosen.kind, ()):
            if tier in step.tiers:
                for key, amount in step.add.items():
                    found[key] = int(found.get(key, 0)) + amount
    return found


def free_cast(state: GameState, data: GameData, skill: Skill) -> bool:
    """`first_cast_free`: the first `casts` skill uses of each fight cost 0. Costless skills use none."""
    fight = state.fight
    if fight is None or skill.pool is None or kind(state, data) != "first_cast_free":
        return False
    return fight.free_used < int(params(state, data)["casts"])


def discount_percent(state: GameState, data: GameData, skill: Skill) -> int:
    """`discount`: a percent off skills of the target form or affinity (A5 caps it with the class's)."""
    if kind(state, data) != "discount":
        return 0
    p = params(state, data)
    return int(p["percent"]) if p["target"] in (skill.form, skill.affinity) else 0


def label(state: GameState, data: GameData) -> str:
    """The Talent as a bonus is labelled: the player's name for it, else its own."""
    chosen = talent(state, data)
    return state.talent_name or (chosen.name if chosen else "Talent")


def kind(state: GameState, data: GameData) -> str | None:
    chosen = talent(state, data)
    return chosen.kind if chosen else None


def _tags(state: GameState, data: GameData) -> set[str]:
    """What a Talent's tags are matched against (A3); the Unwritten have only people and origin."""
    tags = {state.people, state.origin}
    if state.class_id is None:  # The affinity ruleset adds its awake affinities (MA.S1, D-076 (4)).
        return tags | set(state.affinities) if affinity.on(state) else tags
    cls = data.class_of(state.class_id)
    base = cls.from_class if isinstance(cls, Evolution) else state.class_id
    return tags | {state.class_id, base} | {a for a, rank in state.affinities.items() if rank >= 1}


def _base_class(state: GameState, data: GameData) -> str | None:
    cls = data.class_of(state.class_id)
    return cls.from_class if isinstance(cls, Evolution) else state.class_id


FITTING = 2  # At least this many of an offer's three fit the character's affinities (D-080 (12)).


def fits(state: GameState, data: GameData, talent_id: str) -> bool:
    """Whether a Talent can work for the character's affinities (D-080 (12)): one built on an affinity (a
    second element's `from`, an affinity discount's `target`) needs it; one tagged with affinities needs one
    of them; one with no affinity fits anyone."""
    chosen = data.talent_of(talent_id)
    if chosen is None:
        return False
    named = set(data.affinities.all_named())
    mine = {a for a, rank in state.affinities.items() if rank >= 1}
    needed = {str(chosen.params[k]) for k in ("from", "target") if k in chosen.params} & named
    if needed:
        return needed <= mine
    tagged = set(chosen.tags) & named
    return not tagged or bool(tagged & mine)


def offer_talents(sim: Simulation, swap: bool = False) -> None:
    """Three distinct Talents, drawn by weight (1 + shared tags) on the `world` stream, walking the weights
    in id order and removing each pick. A Talent that duplicates the class trait (`excludes_trait`) is left
    out. The first pick comes from the featured kinds only (D-079); a swap offer draws all three from them
    and leaves out the Talent already held. Once the slots left are only enough for the `FITTING` count, the
    draw keeps to Talents that fit, while any are left (D-080 (12))."""
    state, data = sim.state, sim.rules.data
    if data.talents is None:
        return
    mine, base = _tags(state, data), _base_class(state, data)
    featured = set(data.talents.featured_kinds)
    pool = {
        t.id: 1 + len(mine & set(t.tags))
        for t in sorted(data.talents.talents, key=lambda t: t.id)
        if (t.excludes_trait is None or t.excludes_trait != base) and t.id != state.talent
    }
    kinds = {t.id: t.kind for t in data.talents.talents}
    fitting = {k for k in pool if fits(state, data, k)}
    picks: list[str] = []
    while pool and len(picks) < OFFER_SIZE:
        only_featured = featured and (swap or not picks)
        weights = {k: w for k, w in pool.items() if not only_featured or kinds[k] in featured} or pool
        if swap and not any(kinds[k] in featured for k in weights):
            break
        if FITTING - len(fitting & set(picks)) >= OFFER_SIZE - len(picks):
            weights = {k: w for k, w in weights.items() if k in fitting} or weights
        roll = sim.rng.roll("world", sum(weights.values()))
        for talent_id, weight in weights.items():
            roll -= weight
            if roll <= 0:
                picks.append(talent_id)
                del pool[talent_id]
                break
    if picks:
        sim.emit("talent_offered", {"options": picks, **({"swap": True} if swap else {})})


def swap_due(state: GameState, data: GameData) -> bool:
    """One swap offer for a Talent chosen before the rule kinds (D-079): named, unsettled, no open offer."""
    if data.talents is None or not data.talents.featured_kinds or state.talent_swap_done:
        return False
    return state.talent is not None and state.talent_name is not None and not state.talent_offers


def due(state: GameState) -> bool:
    """A Talent is the first thing a new character picks, before class (D-080 (17), amending D-076's timing):
    offered once the character is created, has none and has no open offer. A timeline from before D-059
    (opening gods drawn) keeps the old order: once it has a class or walks the Unwritten path."""
    started = not state.opening_gods or state.class_id is not None or bool(state.flags.get("unwritten_path"))
    return state.created and started and state.talent is None and not state.talent_offers


def unnamed(state: GameState) -> bool:
    """A chosen Talent the player has not named. It keeps its base name, and naming it never blocks a turn
    (D-080 (11))."""
    return state.talent is not None and state.talent_name is None


def ensure_talent_offer(sim: Simulation) -> None:
    """Runs at the start of each `session turn` and `pantheon play` turn; old saves get their offer here,
    and a Talent chosen before D-079 gets its one swap offer."""
    if due(sim.state):
        offer_talents(sim)
    elif swap_due(sim.state, sim.rules.data):
        offer_talents(sim, swap=True)


def swap_open(state: GameState) -> bool:
    return state.talent is not None and bool(state.talent_offers)


def choose_talent(sim: Simulation, talent_id: str) -> None:
    """Pick from the open offer. With a Talent already held, the offer is the one swap: a pick swaps it and
    asks for a new name (facets stay by tier), and `keep` declines (D-079)."""
    state = sim.state
    if talent_id == "keep":
        if not swap_open(state):
            raise Rejected("there is no swap offer to decline")
        sim.emit("talent_swap_declined", {"talent": state.talent})
        return
    if state.talent is not None and not swap_open(state):
        raise Rejected("the character already has a Talent")
    if talent_id not in state.talent_offers:
        raise Rejected(f"{talent_id} is not on offer")
    chosen = sim.rules.data.talent_of(talent_id)
    assert chosen is not None
    if state.talent is not None:
        sim.emit("talent_swapped", {"from": state.talent, "to": talent_id})
        return
    sim.emit(
        "talent_chosen", {"talent": talent_id, "name": chosen.name, "rarity": chosen.rarity, "settled": True}
    )
    gain_facets(sim, 1)  # A save already past Tier 1 gets the facets of the tiers it has reached (A10).


def name_talent(sim: Simulation, name: str) -> None:
    """A11: 2 to 40 characters of letters, spaces, apostrophes and hyphens; names need not be unique."""
    name = " ".join(name.split())
    if sim.state.talent is None:
        raise Rejected("choose a Talent before naming it")
    if not 2 <= len(name) <= 40 or not _NAME.match(name) or not any(c.isalpha() for c in name):
        raise Rejected("a Talent's name is 2 to 40 letters, with spaces, apostrophes or hyphens")
    sim.emit("talent_named", {"name": name})


def gain_facets(sim: Simulation, old_tier: int) -> None:
    """A facet per tier entered, Tier 2 to 7 (A10); the Unwritten enter tiers by Crossings (D-119)."""
    state, data = sim.state, sim.rules.data
    if state.talent is None:
        return
    for tier in range(max(2, old_tier + 1), min(state.tier, 7) + 1):
        if tier in state.talent_facets:
            continue
        payload = {"tier": tier, "params": _after(state, data, tier), "talent": state.talent}
        sim.emit("talent_facet_gained", {**payload, "name": label(state, data)})


def _after(state: GameState, data: GameData, tier: int) -> dict[str, Any]:
    state.talent_facets.append(tier)
    try:
        return {k: v for k, v in params(state, data).items() if k != "check_bonus" or v}
    finally:
        state.talent_facets.remove(tier)


# Words for each kind's rule, filled from the current params. The page, the sheet and the Ledger use these.
def rule(kind_: str, p: dict[str, Any]) -> str:
    match kind_:
        case "discount":
            target = str(p["target"])
            noun = "skills" if target in _FORM_WORDS else "spells"
            return f"Your {target.capitalize()} {noun} cost {p['percent']} % less."
        case "extra_target":
            forms = " or ".join(str(f).capitalize() for f in p["forms"])
            more = f"{p['count']} more foe{'s' if int(p['count']) > 1 else ''}"
            return f"A clean {forms} reaches {more}." + _plus(p, f"on {forms} checks")
        case "lingering":
            n = int(p["exchanges"])
            longer = f"{n} exchange{'s' if n > 1 else ''} longer"
            return f"Every condition you put on a foe lasts {longer}." + _plus(p, "on Bind checks")
        case "wounded_power":
            return f"Below half HP: +{p['bonus']} on every check that uses a skill."
        case "first_cast_free":
            n = int(p["casts"])
            first = "The first skill" if n == 1 else f"The first {n} skills"
            costs = "costs" if n == 1 else "cost"
            return f"{first} you use in each fight {costs} nothing and cannot overspend." + _plus(
                p, "on those checks"
            )
        case "purpose_bonus":
            return f"+{p['bonus']} on spells cast to {p['purpose']}, outside fights."
        case "second_element":
            one, two = str(p["from"]).capitalize(), str(p["also"]).capitalize()
            back = f" Your {two} skills count as {one} too." if p.get("both_ways") else ""
            return (
                f"Your {one} skills also count as {two}: both elements' conditions, the better weakness."
                + back
                + _plus(p, f"on {one} and {two} skills")
            )
        case "rider":
            rides = [str(f) for f in p["forms"]]
            which = "spell" if rides == ["spell"] else " or ".join(f.capitalize() for f in rides)
            size = ("Common", "Uncommon", "Rare", "Epic", "Legendary")[min(int(p.get("size_step", 0)), 4)]
            return f"Every clean {which} also does a {size} {str(p['adds']).capitalize()}." + _plus(
                p, "on those checks"
            )
        case "innate":
            n = int(p["uses"])
            times = "Once a day" if n == 1 else f"{n} times a day"
            return f"{times}, outside fights: {p['words']} ({p['purpose']}). No roll, no cost." + _plus(
                p, f"on other spells cast to {p['purpose']}"
            )
        case "turncoat":
            n = int(p["skills"])
            nxt = "your next skill takes" if n == 1 else f"your next {n} skills take"
            return f"When a foe with an element hurts you, {nxt} its element." + _plus(p, "on those skills")
        case "last_stand":
            n = int(p["saves"])
            times = "Once a fight" if n == 1 else ("Twice a fight" if n == 2 else f"{n} times a fight")
            return f"{times}, a blow that would Down you leaves you at 1 HP." + _plus(
                p, "on guard and flee checks"
            )
        case "pool_swap":
            safe = " Overspending it never brings backlash." if p.get("no_backlash") else ""
            return (
                f"You may pay any mana cost from {p['pays_from']} instead, one for one, chosen each use."
                + safe
                + _plus(p, "on mana skills")
            )
    return ""


_FORM_WORDS = ("bolt", "ward", "wall", "sense", "mend", "bind", "shape", "strike", "guard", "move")


def _plus(p: dict[str, Any], where: str) -> str:
    return f" +{p['check_bonus']} {where}." if p.get("check_bonus") else ""


def growth_words(kind_: str, data: GameData) -> str:
    """How a kind grows, for the offer: from the growth table."""
    assert data.talents is not None
    parts = []
    for step in data.talents.growth.get(kind_, ()):  # type: ignore[call-overload]
        tiers = list(step.tiers)
        when = "at each tier from Tier 2" if tiers == [2, 3, 4, 5, 6, 7] else "at Tiers " + _and(tiers)
        for key, amount in step.add.items():
            parts.append(f"{_STEP_WORDS[key](amount)} {when}")
    return "Grows: " + "; ".join(parts) + "."


_STEP_WORDS: dict[str, Callable[[int], str]] = {
    "percent": lambda n: f"{n} % more off",
    "bonus": lambda n: f"+{n} more",
    "count": lambda n: f"{n} more foe",
    "exchanges": lambda n: f"{n} more exchange",
    "casts": lambda n: "one more free skill" if n == 1 else f"{n} more free skills",
    "check_bonus": lambda n: f"+{n} on its checks",
    "both_ways": lambda n: "works both ways",
    "size_step": lambda n: "a size larger",
    "uses": lambda n: "one more use a day",
    "skills": lambda n: "one more skill",
    "saves": lambda n: "one more save a fight",
    "no_backlash": lambda n: "no backlash from overspending it",
}


def stands_left(state: GameState, data: GameData) -> int:
    """Unfallen saves left in this fight (D-084); 0 without a `last_stand` Talent or outside a fight."""
    if kind(state, data) != "last_stand" or state.fight is None:
        return 0
    return max(0, int(params(state, data)["saves"]) - state.fight.stands_used)


def pays_from(state: GameState, data: GameData) -> str | None:
    """The pool an Iron Breath Talent may pay a mana cost from (D-084), else None."""
    if kind(state, data) != "pool_swap":
        return None
    return str(params(state, data)["pays_from"])


def gift_left(state: GameState, data: GameData) -> int:
    """Odd Gift uses left today (D-079); 0 without an `innate` Talent."""
    if kind(state, data) != "innate":
        return 0
    used = state.gift_used if state.gift_day == state.day else 0
    return max(0, int(params(state, data)["uses"]) - used)


def _and(items: list[int]) -> str:
    words = [str(i) for i in items]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def next_facet(state: GameState, data: GameData) -> str | None:
    """The next growth step, for the Character tab: "At Tier 2: ..."."""
    chosen = talent(state, data)
    if chosen is None or (state.level == 0 and not state.unwritten):  # Crossings bring facets (D-119).
        return None
    upcoming = [t for t in range(max(2, state.tier + 1), 8) if t not in state.talent_facets]
    if not upcoming:
        return None
    tier = upcoming[0]
    state.talent_facets.append(tier)
    try:
        return f"At Tier {tier}: {rule(chosen.kind, params(state, data))}"
    finally:
        state.talent_facets.remove(tier)


def summary(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The screen's `talent`: name, rarity, rule, the Talent it came from and the next growth step."""
    chosen = talent(state, data)
    if chosen is None:
        return None
    return {
        "id": chosen.id,
        "name": state.talent_name or chosen.name,
        "named": state.talent_name is not None,
        "base": chosen.name,
        "rarity": chosen.rarity.capitalize(),
        "rule": rule(chosen.kind, params(state, data)),
        "next": next_facet(state, data),
    }
