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


def counts(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """A new-kind Talent's skill filter (D-155): any skill, or with `affinities`, only a skill of one of them.
    No skill (a plain attack or guard) counts only for a Talent with no affinities."""
    wanted = params(state, data).get("affinities") or []
    if not wanted:
        return True
    return skill is not None and skill.affinity in wanted


def echo_cost(state: GameState, data: GameData, skill: Skill, cost: int) -> int:
    """`echo` (D-155): a skill of the last clean skill's form costs `percent` less in this fight, rounded
    down, never below 1; it comes after every other discount."""
    fight = state.fight
    if fight is None or not cost or kind(state, data) != "echo" or fight.echo_form != skill.form:
        return cost
    return max(1, cost * (100 - int(params(state, data)["percent"])) // 100)


def fight_marks(
    state: GameState,
    data: GameData,
    move: str,
    skill: Skill | None,
    clean: bool,
    stopped: bool,
    felled: bool,
) -> dict[str, Any]:
    """What an exchange leaves for the new kinds (D-155), as `exchange_ended`'s `talent` payload.

    `momentum`: a clean hit that counts adds `per`, up to `cap`; any attack that is not clean resets it.
    `riposte`: a guard that counts and stopped every blow readies the bonus; any attack spends it.
    `echo`: a costed skill sets the form a clean one that counts leaves, or clears it.
    `windfall`: a felling attack with a skill that counts marks the fight for a tied Talent."""
    fight, chosen = state.fight, kind(state, data)
    if fight is None or chosen is None:
        return {}
    p = params(state, data)
    if chosen == "momentum" and move == "attack":
        if not clean:
            return {"streak": 0}
        if counts(state, data, skill):
            return {"streak": min(int(p["cap"]), fight.streak + int(p["per"]))}
    if chosen == "riposte":
        if move == "attack" and fight.riposte:
            return {"riposte": False}
        if move == "guard" and stopped and counts(state, data, skill):
            return {"riposte": True}
    if chosen == "echo" and skill is not None and skill.pool is not None:
        return {"echo_form": skill.form if clean and counts(state, data, skill) else None}
    if chosen == "windfall" and felled and p.get("affinities") and counts(state, data, skill):
        return {"gleaned": True}
    return {}


def extra_loot_rolls(state: GameState, data: GameData) -> int:
    """`windfall` (D-155): more loot rolls after a won fight; a tied Talent only when one of its affinities'
    skills felled a foe."""
    fight = state.fight
    if fight is None or kind(state, data) != "windfall":
        return 0
    p = params(state, data)
    return int(p["rolls"]) if not p.get("affinities") or fight.gleaned else 0


def work_bonus(state: GameState, data: GameData, work: str) -> tuple[str, int] | None:
    """`tradecraft` (D-155): a bonus on the profession's `works` (craft, gather)."""
    if kind(state, data) != "tradecraft" or state.profession is None:
        return None
    p = params(state, data)
    return (label(state, data), int(p["bonus"])) if work in p["works"] else None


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
    second element's `from`, an affinity discount's `target`) needs it; one tagged with affinities, or a new
    kind's `affinities` (D-155), needs one of them; one with no affinity fits anyone."""
    chosen = data.talent_of(talent_id)
    if chosen is None:
        return False
    named = set(data.affinities.all_named())
    mine = {a for a, rank in state.affinities.items() if rank >= 1}
    needed = {str(chosen.params[k]) for k in ("from", "target") if k in chosen.params} & named
    if needed:
        return needed <= mine
    tied = chosen.params.get("affinities")
    tagged = (set(chosen.tags) | (set(tied) if isinstance(tied, list) else set())) & named
    return not tagged or bool(tagged & mine)


def offer_talents(sim: Simulation, swap: bool = False) -> None:
    """Three distinct Talents, each as likely as any other (D-150 (5): tags add no weight), drawn on the
    `world` stream in id order, removing each pick. A Talent duplicating the class trait (`excludes_trait`)
    is left out. The first pick comes from the featured kinds only (D-079); a swap offer draws all three from
    them and leaves out the Talent already held. Once the slots left are only enough for the `FITTING` count,
    the draw keeps to Talents that fit, while any are left (D-080 (12))."""
    state, data = sim.state, sim.rules.data
    if data.talents is None:
        return
    base = _base_class(state, data)
    featured = set(data.talents.featured_kinds)
    pool = {
        t.id: 1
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
        case "momentum":
            per, cap = p["per"], p["cap"]
            return (
                f"Each clean hit in a row{_with(p)} adds +{per} to your checks in that fight, up to +{cap}."
                + (" A miss resets it.")
            )
        case "riposte":
            guard = f"{_or(p)} guard" if p["affinities"] else "guard"
            return f"When your {guard} stops every blow, your next attack gets +{p['bonus']}."
        case "echo":
            what = f"{_or(p)} skill" if p["affinities"] else "skill"
            cut = "half" if int(p["percent"]) == 50 else f"{p['percent']} % less"
            return (
                f"After a clean {what}, the next skill of the same form in that fight costs {cut}."
                + _plus(p, "on that skill")
            )
        case "windfall":
            n = int(p["rolls"])
            more = "one extra loot roll" if n == 1 else f"{n} extra loot rolls"
            if p["affinities"]:
                return f"When a {_or(p)} skill fells a foe, {more} after the fight is won."
            return f"After a won fight, {more}."
        case "tradecraft":
            works = " and ".join({"craft": "crafting", "gather": "gathering"}[str(w)] for w in p["works"])
            return f"+{p['bonus']} on your profession's {works} checks."
    return ""


def _or(p: dict[str, Any]) -> str:
    return " or ".join(str(a).capitalize() for a in p["affinities"])


def _with(p: dict[str, Any]) -> str:
    return f" with a {_or(p)} skill" if p["affinities"] else ""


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
    "cap": lambda n: f"+{n} higher cap",
    "rolls": lambda n: "one more loot roll" if n == 1 else f"{n} more loot rolls",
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
