"""Professions at work (M3.5 item 2, D-121): profession levels and XP, crafting a recipe, gathering.

Canon (`world/power_tiers.md`, Professions): professions level separately from 1 to 70, recipes are data,
output quality uses the rarity ladder, and profession XP comes from gathering, crafting and trade. Content
lives in `world/data/crafts.yaml`; numbers in `rewards.yaml` `profession` (first guesses, D-121 Assumed).
The check itself is rolled by `tools`, so this module only plans and pays out.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from pantheon.engine import equipment, gear, improve, jobs, outside_feats, rifts, talent_ways, talents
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


def plan_craft(
    sim: Simulation, recipe_id: str, reach: int = 0, salvage: bool = False
) -> tuple[Recipe, Trade]:
    """Every refusal before anything is rolled or spent (ENG-02)."""
    return recipe_for(sim.state, sim.rules.data, recipe_id, sim.state.purse_cp, reach, salvage)


def usable(state: GameState, data: GameData, item_id: str) -> int:
    """How many a recipe may use: never the piece with a name of its own or one with
    stars or a rune on it (D-309), and what counts as salvage does."""
    terms, held = data.crafts.improve, state.inventory.get(item_id, 0)
    if terms is not None and item_id == terms.salvage:
        held += sum(state.inventory.get(i, 0) for i in terms.counts_as_salvage)
    own = item_id in state.own_names and equipment.copy_at(state, item_id) == equipment.PLAIN
    return held - own - equipment.worked(state, item_id)


def salvage_held(state: GameState, data: GameData) -> int:
    return usable(state, data, data.crafts.improve.salvage) if data.crafts.improve is not None else 0


def lacking(state: GameState, data: GameData, recipe: Recipe) -> dict[str, int]:
    """What the pack lacks for one try at a recipe."""
    return {i: n - held for i, n in recipe.inputs.items() if (held := usable(state, data, i)) < n}


def spend(sim: Simulation, spent: dict[str, int], reason: str) -> dict[str, int]:
    """Take materials from the pack; for salvage, first what no recipe uses. Returns what went."""
    terms, went = sim.rules.data.crafts.improve, dict(spent)
    if terms is not None and (due := went.pop(terms.salvage, 0)):
        for item in (*terms.counts_as_salvage, terms.salvage):
            if n := min(due, sim.state.inventory.get(item, 0)):
                went[item], due = n, due - n
    for item, n in went.items():
        if item not in sim.state.finishes:
            sim.emit("item_changed", {"item": item, "quantity": -n, "reason": reason})
            continue
        for _ in range(n):  # The plain ones, whichever of them is in use (D-309).
            copy = equipment.plain_copy(sim.state, item)
            sim.emit("item_changed", {"item": item, "quantity": -1, "reason": reason, "copy": copy})
    return went


def material_cost(data: GameData, materials: dict[str, int]) -> int:
    """List price, in copper."""
    return sum(item.value_cp * n for i, n in materials.items() if (item := data.item_of(i)) is not None)


def _named(materials: dict[str, int]) -> str:
    return ", ".join(f"{n} {i}" for i, n in materials.items())


def cannot_get(state: GameState, data: GameData, recipe: Recipe, funds: int | None) -> str:
    """Why what the pack lacks can't be bought here, or nothing. `funds` None checks no coin."""
    short = lacking(state, data, recipe)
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
    state: GameState, data: GameData, recipe_id: str, funds: int | None, reach: int = 0, salvage: bool = False
) -> tuple[Recipe, Trade]:
    """A recipe the character could make now, or why not. In a board town what the pack lacks may be bought
    from `funds` (D-238); None checks no coin, for a week, which checks its whole sum at once. `salvage` adds
    what makes a success the fine version."""
    trade = trade_for(state, data, "craft")
    recipe = named_recipe(state, data, recipe_id)
    if recipe is None:
        own = [r.id for r in data.crafts.recipes if r.profession == state.profession]
        own += improve.ids(state, data)
        raise Rejected(
            f"there is no recipe {recipe_id}; a {state.profession} knows: {', '.join(own) or 'none'}"
        )
    if recipe.profession != state.profession:
        raise Rejected(f"{recipe.id} is a {recipe.profession}'s recipe")
    if max(state.profession_level, reach) < recipe.level:
        raise Rejected(f"{recipe.id} needs {recipe.profession} level {recipe.level}")
    if salvage:
        recipe = improve.with_salvage(data, recipe)
    if why := cannot_get(state, data, recipe, funds):
        raise Rejected(why)
    return recipe, trade


def named_recipe(state: GameState, data: GameData, recipe_id: str) -> Recipe | None:
    """A recipe by its id, or the improvement by that name (refused when there is nothing to improve)."""
    wanted = recipe_id.strip().lower()
    return improve.recipe(state, data, wanted) if wanted in improve.KINDS else data.crafts.recipe_of(wanted)


def doing(state: GameState, data: GameData, recipe: Recipe) -> str:
    """What the work is, for its check and the Ledger."""
    if (kind := improve.KINDS.get(recipe.id)) is None:
        return f"craft {recipe.id}"
    return improve.label(state, data, kind)


def buy_lacking(sim: Simulation, recipe: Recipe) -> str:
    """Buy what the pack lacks for one try, at list price and in one payment, before the roll. Returns what
    was bought and for how much, in words. `recipe_for` has checked it all."""
    data, short = sim.rules.data, lacking(sim.state, sim.rules.data, recipe)
    if not short:
        return ""
    cost = material_cost(data, short)
    named = ", ".join(f"{n} {i.replace('_', ' ')}" for i, n in short.items())
    sim.emit("currency_changed", {"delta_cp": -cost, "reason": f"bought {named}"})
    for item, n in short.items():
        reason = f"bought to {doing(sim.state, data, recipe)}"
        sim.emit("item_changed", {"item": item, "quantity": n, "reason": reason})
    return f"{named}, {format_cp(cost)}"


def _cheapest_first(data: GameData, recipe: Recipe) -> list[str]:
    """A recipe's inputs in the order they are lost: the cheapest material first, a weapon or armour last."""

    def order(item_id: str) -> tuple[bool, int]:
        item = data.item_of(item_id)
        return (False, 0) if item is None else (item.kind in ("weapon", "armour"), item.value_cp)

    return sorted(recipe.inputs, key=order)


def _failure_loses(state: GameState, data: GameData, recipe: Recipe) -> dict[str, int]:
    """What a failed try costs: some of the materials, the cheapest first; for an improvement some of the
    salvage alone. The salvage added for a fine version is counted where it is spent."""
    terms, percent = data.crafts.improve, data.rewards.profession.failure_lose_percent
    if talents.no_waste(state, data) or not percent:
        return {}
    salvage = terms.salvage if terms is not None else ""
    if recipe.id in improve.KINDS:
        return {salvage: recipe.inputs[salvage] * percent // 100}
    units = [i for i in _cheapest_first(data, recipe) if i != salvage for _ in range(recipe.inputs[i])]
    return dict(Counter(units[: max(1, len(units) * percent // 100)]))


def most_cost(state: GameState, data: GameData, recipe: Recipe, tries: int) -> int:
    """The most a town could charge for the materials of so many tries in a row, however each one goes. A try
    that needs what no town sells and the pack has run out of never comes (D-265)."""
    terms, failed = data.crafts.improve, _failure_loses(state, data, recipe)
    wasted = _cheapest_first(data, recipe)[0]  # One more of it goes on a success at a cost, if there is one.
    if terms is not None and recipe.id in improve.KINDS:
        wasted = terms.salvage
    made = {i: n + (i == wasted) for i, n in recipe.inputs.items()}

    def most(held: dict[str, int], left: int) -> int:
        short = {i: n - held[i] for i, n in recipe.inputs.items() if held[i] < n}
        if not left or any(i not in data.crafts.town_materials for i in short):
            return 0
        have = {i: max(held[i], n) for i, n in recipe.inputs.items()}
        after = [{i: max(0, n - lost.get(i, 0)) for i, n in have.items()} for lost in (failed, made)]
        return material_cost(data, short) + max(most(h, left - 1) for h in after)

    return most({i: usable(state, data, i) for i in recipe.inputs}, tries)


def challenge_tier(sim: Simulation, item_id: str) -> int:
    item = sim.rules.data.item_of(item_id)
    return item.tier if item is not None else max(1, sim.state.tier)


def finish_craft(
    sim: Simulation, recipe: Recipe, outcome: Outcome, reason: str, reach: int = 0
) -> dict[str, Any]:
    """Spend the materials, make the item (a fine one on a triumph, or a master's clean result), pay
    profession XP."""
    state, terms = sim.state, sim.rules.data.rewards.profession
    spent, salvage = dict(recipe.inputs), sim.rules.data.crafts.improve
    more = spent.pop(salvage.salvage, 0) if salvage is not None else 0  # Added for the fine version (D-238).
    cheapest = [i for i in _cheapest_first(sim.rules.data, recipe) if i in spent]
    made: str | None = None
    if outcome is Outcome.FAILURE:
        no_waste = talents.no_waste(state, sim.rules.data)
        more = 0 if no_waste else more * terms.failure_lose_percent // 100
        spent = _failure_loses(state, sim.rules.data, recipe)
    else:
        fine = outcome is Outcome.TRIUMPH or ((reach > 0 or more > 0) and outcome is Outcome.SUCCESS)
        more = 0 if outcome is Outcome.TRIUMPH else more
        made = recipe.fine if fine and recipe.fine else recipe.output
        if outcome is Outcome.SUCCESS_AT_COST:  # One more of the cheapest is wasted, if there is one.
            first = cheapest[0]
            if usable(state, sim.rules.data, first) > spent[first]:
                spent[first] += 1
    if more and salvage is not None:
        spent[salvage.salvage] = more
    sim.emit("crafted", {"recipe": recipe.id, "outcome": outcome.value, "made": made, "reason": reason})
    spent = spend(sim, spent, f"used crafting {recipe.id}")
    if made is not None:
        item_made = sim.rules.data.item_of(made)
        step = gear.counted(state, sim.rules.data, item_made) if item_made is not None else {}
        sim.emit("item_changed", {"item": made, "quantity": 1, "reason": f"crafted ({recipe.id})", **step})
    xp = terms.xp_base + terms.xp_per_level * recipe.level
    if outcome is Outcome.FAILURE:
        xp = xp * terms.failure_xp_percent // 100
        _sell_flawed(sim, recipe)
    gained = gain_profession_xp(sim, xp, f"crafting {recipe.id}")
    return {"made": made, "spent": spent, "profession_xp": xp, **gained}


def _sell_flawed(sim: Simulation, recipe: Recipe) -> None:
    """Sure Hands, way 1 (D-257): what a failed craft leaves is sold for a quarter of the item's price."""
    data = sim.rules.data
    held, item = talent_ways.grew(sim.state, data, "no_waste", 1), data.item_of(recipe.output)
    paid = item.value_cp // 4 if item is not None else 0
    if held is not None and item is not None and paid:
        reason = f"{held.label}: a flawed {item.name.lower()}, sold"
        sim.emit("currency_changed", {"delta_cp": paid, "reason": reason})


def finish_improve(
    sim: Simulation, recipe: Recipe, outcome: Outcome, reason: str, name: str | None = None
) -> dict[str, Any]:
    """The piece becomes the next step's item and keeps its name, or takes the player's new one. A failure
    costs half the salvage, never the rare part or the piece (D-238)."""
    state, data = sim.state, sim.rules.data
    terms, pay = data.crafts.improve, data.rewards.profession
    kind, step = improve.KINDS[recipe.id], data.item_of(recipe.output)
    assert terms is not None and step is not None
    old, work = gear.piece(state, data, kind), doing(state, data, recipe)
    was = None if old is None else gear.called(state, old)
    failed, salvage = outcome is Outcome.FAILURE, recipe.inputs[terms.salvage]
    xp = pay.xp_base + pay.xp_per_level * gear.step_number(data, step)
    if failed:
        xp = xp * pay.failure_xp_percent // 100
        lost = _failure_loses(state, data, recipe).get(terms.salvage, 0)
    else:
        one_more = outcome is Outcome.SUCCESS_AT_COST and salvage_held(state, data) > salvage
        lost = 0 if outcome is Outcome.TRIUMPH else salvage + one_more
    shown = name or was or step.name
    sim.emit(
        "gear_improved",
        {
            "slot": kind,
            "from": None if old is None else old.id,
            "to": None if failed else step.id,
            "piece": was,
            "name": shown,
            "own_name": shown if shown != step.name else None,
            "in_use": old is not None and state.equipped.get(kind) == old.id,
            "was": None if old is None else gear.gives(state, data, old),
            "now": gear.gives(state, data, step, old.id if old else ""),
            "outcome": outcome.value,
            "reason": reason,
        },
    )
    spent = spend(sim, {**({} if failed else {terms.part: 1}), terms.salvage: lost}, f"used to {work}")
    gained = gain_profession_xp(sim, xp, f"to {work}")
    made = {"made": None} if failed else {"made": step.id, "called": shown}
    return {**made, "spent": spent, "profession_xp": xp, **gained}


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


def most_found(state: GameState, data: GameData) -> int:
    """How many finds the best roll brings."""
    perk = data.crafts.perks.get(state.profession or "")
    return max(data.rewards.profession.gather_yield.values()) + (perk.gather_extra if perk is not None else 0)


def draw(sim: Simulation, gathering: Gathering, count: int, reach: int = 0) -> list[str]:
    """So many finds, of those open at this profession level."""
    open_finds = [f for f in gathering.finds if f.level <= max(sim.state.profession_level, reach)]
    total, found = sum(f.weight for f in open_finds), []
    for _ in range(count):
        pick, running = sim.rng.roll("loot", total), 0
        for find in open_finds:
            running += find.weight
            if pick <= running:
                found.append(find.item)
                break
    return found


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
    count = terms.gather_yield.get(outcome.value, 0)
    perk = sim.rules.data.crafts.perks.get(state.profession or "")
    if count and perk is not None:
        count += perk.gather_extra
    if not count and talents.no_waste(state, sim.rules.data):
        count = 1  # Sure Hands: a failed gathering still brings one thing home (D-197).
    ahead = [] if reach else (outside_feats.seen(state, sim.rules.data) or [])  # Seen already (D-257).
    found = [*ahead[:count], *draw(sim, gathering, count - len(ahead[:count]), reach)]
    outside_feats.picked(sim)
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
