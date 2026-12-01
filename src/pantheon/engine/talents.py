"""Talents: one rule of the character's own that changes how their skills work (magic S2; D-056, D-058).

The engine offers three (A3), the player picks one and names it (A11), and it gains a facet at each tier from
Tier 2 (A10). Every amount comes from `world/data/talents.yaml`; the narrator only suggests a name in prose.
This module holds no fight rules: `traits.skill_cost`, `magic.bonuses` and `combat` read `params` from here.
"""

from __future__ import annotations

import re
from typing import Any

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
    if state.class_id is None:
        return tags
    cls = data.class_of(state.class_id)
    base = cls.from_class if isinstance(cls, Evolution) else state.class_id
    return tags | {state.class_id, base} | {a for a, rank in state.affinities.items() if rank >= 1}


def _base_class(state: GameState, data: GameData) -> str | None:
    cls = data.class_of(state.class_id)
    return cls.from_class if isinstance(cls, Evolution) else state.class_id


def offer_talents(sim: Simulation) -> None:
    """Three distinct Talents, drawn by weight (1 + shared tags) on the `world` stream, walking the weights
    in id order and removing each pick. A Talent that duplicates the class trait (`excludes_trait`) is left
    out."""
    state, data = sim.state, sim.rules.data
    if data.talents is None:
        return
    mine, base = _tags(state, data), _base_class(state, data)
    pool = {
        t.id: 1 + len(mine & set(t.tags))
        for t in sorted(data.talents.talents, key=lambda t: t.id)
        if t.excludes_trait is None or t.excludes_trait != base
    }
    picks: list[str] = []
    while pool and len(picks) < OFFER_SIZE:
        roll = sim.rng.roll("world", sum(pool.values()))
        for talent_id, weight in pool.items():
            roll -= weight
            if roll <= 0:
                picks.append(talent_id)
                del pool[talent_id]
                break
    if picks:
        sim.emit("talent_offered", {"options": picks})


def due(state: GameState) -> bool:
    """A Talent is offered once the character has a class or walks the Unwritten path, has none and has no
    open offer (third-pass rules, "Talent offer timing")."""
    started = state.class_id is not None or bool(state.flags.get("unwritten_path"))
    return state.created and started and state.talent is None and not state.talent_offers


def needs_name(state: GameState) -> bool:
    """A chosen Talent waits for its name before play goes on (owner's mock-up answer pending; spec J3)."""
    return state.talent is not None and state.talent_name is None


def ensure_talent_offer(sim: Simulation) -> None:
    """Runs at the start of each `session turn` and `pantheon play` turn; old saves get their offer here."""
    if due(sim.state):
        offer_talents(sim)


def choose_talent(sim: Simulation, talent_id: str) -> None:
    state = sim.state
    if state.talent is not None:
        raise Rejected("the character already has a Talent")
    if talent_id not in state.talent_offers:
        raise Rejected(f"{talent_id} is not on offer")
    chosen = sim.rules.data.talent_of(talent_id)
    assert chosen is not None
    sim.emit("talent_chosen", {"talent": talent_id, "name": chosen.name, "rarity": chosen.rarity})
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
    """A facet per tier entered, Tier 2 to 7 (A10). The Unwritten have no level, so no facets (G-38)."""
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


_STEP_WORDS = {
    "percent": lambda n: f"{n} % more off",
    "bonus": lambda n: f"+{n} more",
    "count": lambda n: f"{n} more foe",
    "exchanges": lambda n: f"{n} more exchange",
    "casts": lambda n: "one more free skill" if n == 1 else f"{n} more free skills",
    "check_bonus": lambda n: f"+{n} on its checks",
}


def _and(items: list[int]) -> str:
    words = [str(i) for i in items]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def next_facet(state: GameState, data: GameData) -> str | None:
    """The next growth step, for the Character tab: "At Tier 2: ..."."""
    chosen = talent(state, data)
    if chosen is None or state.level == 0:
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
