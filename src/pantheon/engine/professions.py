"""Professions at work (M3.5 item 2, D-121): profession levels and XP, crafting a recipe, gathering.

Canon (`world/power_tiers.md`, Professions): professions level separately from 1 to 70, recipes are data,
output quality uses the rarity ladder, and profession XP comes from gathering, crafting and trade. Content
lives in `world/data/crafts.yaml`; numbers in `rewards.yaml` `profession` (first guesses, D-121 Assumed).
The check itself is rolled by `tools`, so this module only plans and pays out.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import gear, jobs, rifts, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import format_cp
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Gathering, Recipe, Trade


def level_bonus(state: GameState, data: GameData, reach: int = 0) -> tuple[str, int]:
    """The profession level's bonus on its own craft and gather checks, as a Ledger line. `reach` here and
    below is the level a Master for a Day works at (D-207), 0 for none."""
    level = max(state.profession_level, reach)
    amount = level * data.rewards.profession.check_bonus_per_level
    return (f"{(state.profession or '').capitalize()} level {level}", amount)


def trade_for(state: GameState, data: GameData, what: str) -> Trade:
    """The character's trade, or why they cannot work at it now."""
    crafts = data.crafts
    if state.fight is not None:
        raise Rejected(f"nobody can {what} in a fight")
    rifts.no_rest(state, what)
    if state.profession is None:
        raise Rejected("the character has no profession yet")
    trade = crafts.trades.get(state.profession)
    if trade is None:
        raise Rejected(f"a {state.profession} has no recipes or gathering yet")
    return trade


def plan_craft(sim: Simulation, recipe_id: str, reach: int = 0) -> tuple[Recipe, Trade]:
    """Every refusal before anything is rolled or spent (ENG-02)."""
    return recipe_for(sim.state, sim.rules.data, recipe_id, sim.state.purse_cp, reach)


def lacking(state: GameState, recipe: Recipe) -> dict[str, int]:
    """What the pack lacks for one try at a recipe."""
    return {i: n - held for i, n in recipe.inputs.items() if (held := state.inventory.get(i, 0)) < n}


def material_cost(data: GameData, materials: dict[str, int]) -> int:
    """List price, in copper."""
    return sum(item.value_cp * n for i, n in materials.items() if (item := data.item_of(i)) is not None)


def _named(materials: dict[str, int]) -> str:
    return ", ".join(f"{n} {i}" for i, n in materials.items())


def cannot_get(state: GameState, data: GameData, recipe: Recipe, funds: int | None) -> str:
    """Why what the pack lacks can't be bought here, or nothing. `funds` None checks no coin."""
    short = lacking(state, recipe)
    if not short:
        return ""
    unsold = {i: n for i, n in short.items() if i not in data.crafts.town_materials}
    buyable = {i: n for i, n in short.items() if i not in unsold}
    price = format_cp(material_cost(data, buyable))
    said = []
    if unsold:
        said.append(f"{_named(unsold)} (no town sells that)")
    if buyable and jobs.town_of(state, data) is None:
        said.append(f"{_named(buyable)} ({price} in a town with a job board)")
    elif buyable and (unsold or (funds is not None and funds < material_cost(data, buyable))):
        purse = "" if funds is None else f", and the character has {format_cp(max(0, funds))}"
        said.append(f"{_named(buyable)} ({price} in this town{purse})")
    return f"missing materials: {'; '.join(said)}" if said else ""


def recipe_for(
    state: GameState, data: GameData, recipe_id: str, funds: int | None, reach: int = 0
) -> tuple[Recipe, Trade]:
    """A recipe the character could make now, or why not. In a board town what the pack lacks may be bought
    from `funds` (D-238); None checks no coin, for a week, which checks its whole sum at once."""
    trade = trade_for(state, data, "craft")
    recipe = data.crafts.recipe_of(recipe_id.strip().lower())
    if recipe is None:
        own = [r.id for r in data.crafts.recipes if r.profession == state.profession]
        raise Rejected(
            f"there is no recipe {recipe_id}; a {state.profession} knows: {', '.join(own) or 'none'}"
        )
    if recipe.profession != state.profession:
        raise Rejected(f"{recipe.id} is a {recipe.profession}'s recipe")
    if max(state.profession_level, reach) < recipe.level:
        raise Rejected(f"{recipe.id} needs {recipe.profession} level {recipe.level}")
    if why := cannot_get(state, data, recipe, funds):
        raise Rejected(why)
    return recipe, trade


def buy_lacking(sim: Simulation, recipe: Recipe) -> str:
    """Buy what the pack lacks for one try, at list price and in one payment, before the roll. Returns what
    was bought and for how much, in words. `recipe_for` has checked it all."""
    data, short = sim.rules.data, lacking(sim.state, recipe)
    if not short:
        return ""
    cost = material_cost(data, short)
    named = ", ".join(f"{n} {i.replace('_', ' ')}" for i, n in short.items())
    sim.emit("currency_changed", {"delta_cp": -cost, "reason": f"bought {named}"})
    for item, n in short.items():
        sim.emit("item_changed", {"item": item, "quantity": n, "reason": f"bought to craft {recipe.id}"})
    return f"{named}, {format_cp(cost)}"


def _cheapest_first(data: GameData, recipe: Recipe) -> list[str]:
    """A recipe's inputs in the order they are lost: the cheapest material first, a weapon or armour last."""

    def order(item_id: str) -> tuple[bool, int]:
        item = data.item_of(item_id)
        return (False, 0) if item is None else (item.kind in ("weapon", "armour"), item.value_cp)

    return sorted(recipe.inputs, key=order)


def challenge_tier(sim: Simulation, item_id: str) -> int:
    item = sim.rules.data.item_of(item_id)
    return item.tier if item is not None else max(1, sim.state.tier)


def finish_craft(
    sim: Simulation, recipe: Recipe, outcome: Outcome, reason: str, reach: int = 0
) -> dict[str, Any]:
    """Spend the materials, make the item (a fine one on a triumph, or a master's clean result), pay
    profession XP."""
    state, terms = sim.state, sim.rules.data.rewards.profession
    spent = dict(recipe.inputs)
    cheapest = _cheapest_first(sim.rules.data, recipe)
    made: str | None = None
    if outcome is Outcome.FAILURE:
        units = [i for i in cheapest for _ in range(recipe.inputs[i])]
        lost = max(1, len(units) * terms.failure_lose_percent // 100) if terms.failure_lose_percent else 0
        lost = 0 if talents.no_waste(state, sim.rules.data) else lost
        spent = {}
        for item in units[:lost]:
            spent[item] = spent.get(item, 0) + 1
    else:
        fine = outcome is Outcome.TRIUMPH or (reach > 0 and outcome is Outcome.SUCCESS)
        made = recipe.fine if fine and recipe.fine else recipe.output
        if outcome is Outcome.SUCCESS_AT_COST:  # One more of the cheapest is wasted, if there is one.
            first = cheapest[0]
            if state.inventory.get(first, 0) > spent[first]:
                spent[first] += 1
    sim.emit("crafted", {"recipe": recipe.id, "outcome": outcome.value, "made": made, "reason": reason})
    for item, n in spent.items():
        sim.emit("item_changed", {"item": item, "quantity": -n, "reason": f"used crafting {recipe.id}"})
    if made is not None:
        item_made = sim.rules.data.item_of(made)
        step = gear.counted(state, sim.rules.data, item_made) if item_made is not None else {}
        sim.emit("item_changed", {"item": made, "quantity": 1, "reason": f"crafted ({recipe.id})", **step})
    xp = terms.xp_base + terms.xp_per_level * recipe.level
    if outcome is Outcome.FAILURE:
        xp = xp * terms.failure_xp_percent // 100
    gained = gain_profession_xp(sim, xp, f"crafting {recipe.id}")
    return {"made": made, "spent": spent, "profession_xp": xp, **gained}


def plan_gather(sim: Simulation) -> tuple[Gathering, Trade]:
    return gathering_for(sim.state, sim.rules.data)


def gathering_for(state: GameState, data: GameData) -> tuple[Gathering, Trade]:
    """What the character could gather now, or why not."""
    trade = trade_for(state, data, "gather")
    found = data.crafts.gathering_of(state.profession)
    if found is None:
        raise Rejected(f"a {state.profession} does not gather; gathering is for gathering professions")
    return found, trade


def check_wanted(state: GameState, data: GameData, gathering: Gathering, wanted: list[str]) -> None:
    """Green Thumb's named finds (D-197), refused before anything rolls. They may be above the profession's
    level: two trades have a single find open at level 1, and choosing from one would be no choice."""
    if len(wanted) > (most := talents.finds_chosen(state, data)):
        raise Rejected(f"the character chooses {most or 'none'} of what they gather")
    able = [f.item for f in gathering.finds]
    unknown = [w for w in wanted if w not in able]
    if unknown:
        raise Rejected(f"cannot gather {', '.join(unknown)} here; this trade finds: {', '.join(able)}")


def finish_gather(
    sim: Simulation,
    gathering: Gathering,
    outcome: Outcome,
    reason: str,
    wanted: list[str] | None = None,
    reach: int = 0,
) -> dict[str, Any]:
    """Draw the finds the outcome allows from the finds open at this profession level. `wanted` finds take
    the place of the first drawn (Green Thumb, D-197)."""
    state, terms = sim.state, sim.rules.data.rewards.profession
    open_finds = [f for f in gathering.finds if f.level <= max(state.profession_level, reach)]
    count = terms.gather_yield.get(outcome.value, 0)
    perk = sim.rules.data.crafts.perks.get(state.profession or "")
    if count and perk is not None:
        count += perk.gather_extra
    if not count and talents.no_waste(state, sim.rules.data):
        count = 1  # Sure Hands: a failed gathering still brings one thing home (D-197).
    total = sum(f.weight for f in open_finds)
    found: list[str] = []
    for _ in range(count):
        pick = sim.rng.roll("loot", total)
        running = 0
        for find in open_finds:
            running += find.weight
            if pick <= running:
                found.append(find.item)
                break
    chosen = (wanted or [])[:count]
    found[: len(chosen)] = chosen
    sim.emit("gathered", {"profession": state.profession, "outcome": outcome.value, "reason": reason})
    for item in sorted(set(found)):
        sim.emit("item_changed", {"item": item, "quantity": found.count(item), "reason": "gathered"})
    xp = terms.xp_base if outcome is not Outcome.FAILURE else terms.xp_base * terms.failure_xp_percent // 100
    gained = gain_profession_xp(sim, xp, "gathering")
    return {"found": found, "profession_xp": xp, **gained}


def gain_profession_xp(sim: Simulation, amount: int, reason: str) -> dict[str, Any]:
    """Add profession XP and take each level it pays for, up to the cap (level n costs level_cost x n)."""
    state, terms = sim.state, sim.rules.data.rewards.profession
    if amount <= 0 or state.profession is None:
        return {"profession_level": state.profession_level}
    sim.emit("profession_xp_gained", {"amount": amount, "reason": reason})
    while state.profession_level < terms.max_level:
        cost = terms.level_cost * state.profession_level
        if state.profession_xp < cost:
            break
        sim.emit("profession_levelled", {"level": state.profession_level + 1, "cost": cost})
    return {"profession_level": state.profession_level}
