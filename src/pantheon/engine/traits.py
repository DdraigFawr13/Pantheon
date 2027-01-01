"""Class traits the engine runs (D-045). Each is data in `world/data/combat.yaml`; this module reads it.

Every bonus here feeds the same check calculation as the odds on screen (GAME-02), so a trait shows on
an option before the player picks it.
"""

from __future__ import annotations

from pantheon.engine import affinity, equipment, new_talents, prices, skill_growth, talents, weapon_magic
from pantheon.engine.oaths import boon_growth, gifts_of
from pantheon.engine.state import GameState
from pantheon.world.lookup import once, row_of
from pantheon.world.schemas import Evolution, GameData, Item, Skill, Trait

_ATTACK = "attack"
_DISCOUNT_CAP = 50  # Class and Talent discounts together (docs/specs/magic.md A5).


def trait_of(state: GameState, data: GameData) -> Trait | None:
    """The character's class trait: an evolved class's own row (D-117), else its base class's trait."""
    cls = data.class_of(state.class_id)
    if cls is None:
        return None
    own = data.combat.traits.get(cls.id)
    if own is not None or not isinstance(cls, Evolution):
        return own
    return data.combat.traits.get(cls.from_class)


def needs_attunement(state: GameState, data: GameData) -> bool:
    trait = trait_of(state, data)
    return bool(trait and trait.attunements) and state.attunement is None


def skill_data(state: GameState, data: GameData, skill: str | None) -> Skill | None:
    """A skill's row as the character has it: `plain_skill`, then how it has grown (D-258) and what is woven
    into it."""
    name = (skill or "").lower()
    found = plain_skill(state, data, name)
    if found is not None and name in state.skill_growth:
        found = skill_growth.row(state, data, found)
    fight = state.fight
    if found is not None and fight is not None and fight.weave_skill == name and fight.weave:
        # A woven move (MA.S4): every reader of the skill's effects sees the weave through this one lookup.
        return found.model_copy(update={"effects": (*affinity.own_signatures(data, found), *fight.weave)})
    return found


def plain_skill(state: GameState, data: GameData, name: str) -> Skill | None:
    """A skill's row as the character's ruleset has it: a canon row first, then the skills invented in play
    (S7, D-107)."""
    return row_of(data.skills_on(affinity.on(state)), name) or state.invented.get(name)


def can_do(state: GameState, data: GameData, skill: str | None) -> str:
    """What a skill does to the world and what to try it on (`Skill.can`, D-251), for its card and for tricks;
    empty for a skill with no line yet and on the class rules."""
    found = skill_data(state, data, skill) if affinity.on(state) else None
    return found.can if found else ""


@once
def _by_id(rows: tuple[Skill, ...]) -> dict[str, Skill]:
    return {s.id: s for s in rows}


def known_skills(state: GameState, data: GameData) -> dict[str, Skill]:
    """Every skill row by id, invented ones too; a canon row wins over an invented one with its id."""
    rows = {**state.invented, **_by_id(data.skills_on(affinity.on(state)))}
    for grown in state.skill_growth:
        if grown in rows:
            rows[grown] = skill_growth.row(state, data, rows[grown])
    return rows


def skill_cost(state: GameState, data: GameData, skill: Skill) -> int:
    """A skill's cost after the class trait's and the Talent's discounts, rounded in the player's favour.

    Discounts add up, capped at 50 % (A5). A `first_cast_free` Talent makes the fight's first uses free. An
    `echo` Talent's cut comes after, outside the cap (D-156), and in a fight a rule's own price last (MF16).
    """
    if skill.pool is None:
        return skill.cost
    if talents.free_by(state, data, skill) is not None:
        return 0
    percent = talents.discount_percent(state, data, skill)
    trait = trait_of(state, data)
    if trait is not None:
        percent += trait.pool_discount_percent.get(skill.pool, 0)
        if skill.affinity is not None and skill.affinity == state.attunement and skill.pool == "mana":
            percent += trait.attuned_discount_percent
    cost = prices.now(state, skill.cost)
    cost -= cost * min(percent, _DISCOUNT_CAP) // 100
    cost = talents.echo_cost(state, data, skill, cost)  # After the capped discounts (D-156).
    cost = new_talents.mixed(state, data, skill, cost)  # Mix Your Magic (D-257).
    cost = skill_growth.price(state, data, skill, cost)  # Half Price (D-258).
    if state.fight is None:
        return cost
    from pantheon.engine import own  # It reads this module.

    return own.price(state, data, skill, cost)


def rolled_stat(
    state: GameState, data: GameData, skill: str | None, named: str, move: str | None = None
) -> str:
    """The stat a check with this skill rolls: its affinity's own, as the stats' cards say, whatever stat the
    call names (MF11.S5b, D-236); a joined skill's better one. Any other check rolls the stat named, and so
    does every check on the class rules."""
    # A weapon spell still needs a physical swing. Older moves supplied the affinity stat.
    if move == _ATTACK and (
        weapon_magic.of(data, skill) is not None or (not skill and (state.conjured or state.edge_attacks))
    ):
        return (
            named if named in ("vigor", "agility") else max(("vigor", "agility"), key=state.stats.__getitem__)
        )
    used = skill_data(state, data, skill) if skill and affinity.on(state) else None
    stat_of = data.affinity_rules.stat_of
    own = [stat_of[a] for a in used.affinities if a in stat_of] if used is not None else []
    return max(own, key=lambda s: state.stats.get(s, 0)) if own else named


def defence_stat(state: GameState, data: GameData, stat: str, move: str) -> str:
    """Still Centre: guard and flee roll the best of the trait's stats when that beats the one named."""
    trait = trait_of(state, data)
    if move in (_ATTACK, "cast") or trait is None or not trait.defence_stats or "armour" in state.equipped:
        return stat  # Still Centre needs the character unarmoured.
    return max((stat, *trait.defence_stats), key=lambda s: state.stats[s])


def yours(state: GameState, item: Item) -> str:
    """A worn item as a part of the modifier (D-259): "Your dagger", or the name alone of one that has its
    own, such as "Kaul's Blade"."""
    name = state.own_names.get(item.id, item.name)
    if item.id in state.own_names or item.rarity != "common" or not name[1:].islower():
        return name
    return f"Your {item.name.lower()}"


def bonuses(
    state: GameState,
    data: GameData,
    stat: str,
    skill: str | None,
    move: str | None = None,
    target: str | None = None,
    activating: bool = False,
    category: str | None = None,
    flags: frozenset[str] = frozenset(),
) -> list[tuple[str, int]]:
    """Each trait bonus on this check, as (trait name, amount). `activating`: the move uses the trait now.

    `category` is the check's everyday skill (G-14), for traits such as Kitcraft. `flags` are the check's
    `search` and `wilds` marks, which an Oath's `check_bonus` gift reads (D-059).
    """
    found: list[tuple[str, int]] = []
    if flags:
        for oath, gift in gifts_of(state, data):
            if gift.kind == "check_bonus" and gift.params.get("flag") in flags:
                found.append((oath.name, int(gift.params["amount"])))
    used = weapon_magic.of(data, skill)
    making = used if weapon_magic.makes(used) else None
    found += equipment.stat_bonuses(state, data, stat, making is not None)
    weapon = data.item_of(state.equipped.get("weapon", ""))
    if move == _ATTACK and state.fight is not None and making is not None and making.weapon is not None:
        found.append((making.name, making.weapon.hit))
    elif move == _ATTACK and state.fight is not None and state.conjured:
        found.append((weapon_magic.name(state.conjured), weapon_magic.hit_bonus(state, data)))
    elif weapon is not None and weapon.attack_bonus and move == _ATTACK and state.fight is not None:
        found.append((yours(state, weapon), weapon.attack_bonus + boon_growth(state, data, weapon.id)))
    if category:  # A title's +5 on one kind of check (world/power_tiers.md, Titles; D-118).
        found += [
            (t.name, t.check_bonus) for t in data.titles if t.id in state.titles and t.check_kind == category
        ]
        charm = data.item_of(state.equipped.get("charm", ""))  # A worn charm (D-123).
        in_reach = charm is not None and not (charm.keepsake and state.fight is not None)  # MF.S11.
        if charm is not None and in_reach and charm.check == category:
            found.append(
                (
                    yours(state, charm),
                    charm.check_bonus + equipment.bonus(data, charm, equipment.active(state, "charm")),
                )
            )
        perk = data.crafts.perks.get(state.profession or "")  # The profession's signature perk (D-123).
        if perk is not None and perk.check == category:
            found.append((perk.name, perk.bonus))
    trait = trait_of(state, data)
    if trait is None:
        return found
    if category and trait.category_bonus.get(category):
        found.append((trait.name, trait.category_bonus[category]))
    used = skill_data(state, data, skill)
    if trait.attuned_bonus and used and used.affinity and used.affinity == state.attunement:
        found.append((trait.name, trait.attuned_bonus))
    fight = state.fight
    if fight is None or move is None:
        return found
    attack = move == _ATTACK
    if state.hp * 2 < state.max_hp:  # Blood Up treats a cast as an attack; nothing else does (magic S1).
        amount = trait.low_hp_attack_bonus if attack or move == "cast" else trait.low_hp_defence_bonus
        if amount:
            found.append((trait.name, amount))
    if attack and trait.attack_bonus_per_success and fight.momentum:
        found.append((trait.name, fight.momentum))
    if attack and trait.ambush_attack_bonus and fight.ambush and not fight.opened:
        found.append((trait.name, trait.ambush_attack_bonus))
    if attack and trait.studied_attack_bonus and fight.exchange >= trait.studied_from_exchange:
        found.append((trait.name, trait.studied_attack_bonus))
    cursing = activating and trait.once_per_fight == "curse"
    if attack and trait.curse_attack_bonus and (fight.cursed == target or cursing):
        found.append((trait.name, trait.curse_attack_bonus))
    in_form = fight.form or (activating and trait.once_per_fight == "form")
    if in_form and stat in trait.form_stats:
        found.append((trait.name, trait.form_bonus))
    return found


def next_momentum(state: GameState, data: GameData, attacked: bool, landed: bool) -> int:
    """Momentum after an exchange: a clean attack builds it, a costly or failed one loses it."""
    trait = trait_of(state, data)
    fight = state.fight
    if fight is None or trait is None or not trait.attack_bonus_per_success:
        return 0
    if not attacked:
        return fight.momentum
    if not landed:
        return 0
    return min(trait.attack_bonus_cap, fight.momentum + trait.attack_bonus_per_success)
