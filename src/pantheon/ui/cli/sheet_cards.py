"""The cards for stats and professions (D-211 S1, docs/specs/ability-text.md)."""

from __future__ import annotations

from typing import Any

from pantheon.engine import affinity, professions
from pantheon.engine.checks import OUTSIDE_MOST, outside_edge, par
from pantheon.engine.state import HP_PER_VIGOR, STATS, GameState
from pantheon.ui.cli import improve_words
from pantheon.ui.cli.cards import OUTCOME_NAMES, Card, a, card, chances, listed
from pantheon.ui.cli.glossary import blow_hp, hp
from pantheon.world.schemas import GameData, Gathering, Item, Recipe

IN_FIGHTS = "In fights and Trials, every 5 points give 1 chance in 100."  # `checks.stat_edge`.

# What each stat is for, outside of its skills. Assumed wording (D-082, D-211).
_FOR = {
    "vigor": ("Vigor gives you most of your health.", "heavy work, such as lifting or breaking something"),
    "agility": ("Agility gives you stamina and quick hands.", "speed or careful hands"),
    "intellect": ("Intellect gives you mana for spells.", "knowing something or working something out"),
    "resolve": ("Resolve helps you stay calm and firm.", "standing up to fear, pain or pressure"),
    "presence": ("Presence helps you deal with people.", "getting people to trust, follow or fear you"),
}


def stat_card(state: GameState, data: GameData, stat: str) -> Card:
    """One stat, with what the character's own points of it give now."""
    have, title = state.stats[stat], stat.capitalize()
    lead, use = _FOR[stat]
    pools: dict[str, tuple[str, int]] = {
        "vigor": ("[[full_hp|full HP]]", state.max_hp),
        "agility": ("[[stamina|stamina]]", state.max_stamina),
        "intellect": ("[[mana|mana]]", state.max_mana),
    }
    does = []
    if stat in pools:
        pool, most = pools[stat]
        gives = HP_PER_VIGOR * have if stat == "vigor" else 2 * have
        rest = f" The other {most - gives} come from your level." if most > gives else ""
        does.append(
            f"Each point of {title} gives you 2 {pool}. Your {have} {title} gives you "
            f"{gives} of your {most}.{rest}"
        )
    does.append(f"The game uses {title} when you [[roll|roll]] for {use}.")
    if affinity.on(state):
        mine = [a_ for a_, by in data.affinity_rules.stat_of.items() if by == stat]
        does.append(f"It also uses {title} for skills of {listed([data.affinities.label(m) for m in mine])}.")
    does += [_outside(have, state.tier, title), IN_FIGHTS]
    return card(lead, does)


def _outside(have: int, tier: int, title: str) -> str:
    """What this many points add to a roll outside a fight now, and what more would (D-239)."""
    edge, usual, says = outside_edge(have, tier), par(tier), f"Outside fights your {have} {title}"
    many = f"{abs(edge)} chance{'' if abs(edge) == 1 else 's'} in 100"
    if edge < 0:
        return f"{says} takes {many} off those rolls. Every 5 more points give 1 back."
    if edge == 0:
        return f"{says} adds nothing to those rolls yet. Every 2 points above {usual} add 1 chance in 100."
    most = "Every 2 more points add 1 more." if edge < OUTSIDE_MOST else "That is the most a stat can add."
    return f"{says} adds {many} to those rolls. {most}"


def setup_meanings(data: GameData) -> dict[str, dict[str, Any]]:
    """What each stat does, for the pop-ups on the new-character form (D-220): no character exists yet, so
    these give the rule for a point, not a total. Same shape as `glossary.meanings`, with no marked words."""
    pools = {"vigor": (HP_PER_VIGOR, "full HP"), "agility": (2, "stamina"), "intellect": (2, "mana")}
    gains, found = data.rewards.level_gains, {}
    for stat, (_, use) in _FOR.items():
        title = stat.capitalize()
        lines = [f"The game uses {title} when you roll for {use}."]
        if stat == "presence":
            lines.append("In a fight, the game uses it when you talk a foe down or scare one off.")
        if stat in pools:
            lines.append("Each point gives you {} {}.".format(*pools[stat]))
        else:
            lines.append("It gives you no HP, stamina or mana.")
        mine = [data.affinities.label(a_) for a_, by in data.affinity_rules.stat_of.items() if by == stat]
        lines += [
            f"Outside fights, every 2 points above {par(1)} add 1 chance in 100 to rolls that use {title}. "
            + IN_FIGHTS,
            f"With the affinity rules, the game also uses {title} for skills of {listed(mine)}.",
            f"When you level up with those rules, you gain {gains.primary} {title} if your strongest "
            f"affinity is {listed(mine, 'or')}, and {gains.secondary} if your second strongest is.",
        ]
        found[stat] = {"title": title, "lines": lines}
    return found


def stat_cards(state: GameState, data: GameData) -> dict[str, Card]:
    return {stat: stat_card(state, data, stat) for stat in STATS}


# Professions ------------------------------------------------------------------------------------------------

# What each one is for, and what its bonus is called for: the check categories in plain words.
_LEADS = {
    "herbalist": "Find healing herbs, and treat wounds better.",
    "miner": "Find ore and gems, and notice more.",
    "hunter": "Find hides and meat, and get by in the wild.",
    "fisher": "Catch fish, and climb, swim and run better.",
    "alchemist": "Make potions, and treat wounds better.",
    "smith": "Make weapons from ore, and make or repair things better.",
    "leatherworker": "Make light armour from hides, and get by in the wild.",
    "tailor": "Make padded clothes and cloaks, and hide better.",
    "jeweller": "Make rings, lenses and pendants, and notice more.",
    "enchanter": "Put magic into gear, and do rituals better.",
    "scribe": "Make runes and map cases, and know more.",
    "cook": "Make food that heals, and win people over better.",
    "physician": "Treat wounds much better than anyone else.",
    "tamer": "Handle animals, follow tracks and get by in the wild.",
    "merchant": "Win people over better, and sell shards for more.",
}
CHECK_WHEN = {
    "medicine": "When you treat a wound, a poison or a sickness",
    "perception": "When you search for something or try to notice it",
    "survival": "When you track, find food or deal with animals or weather in the wild",
    "athletics": "When you climb, swim, run, keep your balance or sail",
    "craft": "When you make or repair something",
    "stealth": "When you hide, sneak or try to look like someone else",
    "ritual": "When you do a ritual, or deal with a shrine, a magic barrier or the dead",
    "lore": "When you try to know something about history, gods or law",
    "persuasion": "When you bargain, lie, or try to get someone to agree",
    "streetwise": "When you find your way in a city, deal with thieves or listen for rumours",
}


_PLURAL = ("trail rations", "healing herbs")  # Names that are read as more than one.
_MANY = {"bolt of linen": "bolts of linen", "raw hide": "raw hides"}


def _name(data: GameData, item_id: str) -> str:
    item = data.item_of(item_id)
    return (item.name if item else item_id.replace("_", " ")).lower()


def _one(data: GameData, item_id: str) -> str:
    """The item with "a" or "an"; a name that is plural already has neither."""
    name = _name(data, item_id)
    return name if name in _PLURAL else a(name)


def _some(data: GameData, item_id: str, n: int) -> str:
    name = _name(data, item_id)
    return f"{n} {_MANY.get(name, name) if n > 1 else name}"


def profession_card(state: GameState, data: GameData, name: str) -> Card:
    gathering = data.crafts.gathering_of(name)
    recipes = sorted((r for r in data.crafts.recipes if r.profession == name), key=lambda r: r.level)
    perk = data.crafts.perks[name]
    does = [f"{CHECK_WHEN[perk.check]}, you get {chances(perk.bonus)}."]
    if perk.shard_sale_percent:
        usual = data.rewards.shard_sale.buy_percent
        does.append(
            f"When you sell a [[shard|shard]] at the Tallyhouse, a market for rift finds, you get "
            f"{perk.shard_sale_percent} % of its price. Others get {usual} %."
        )
    if name == "physician":
        does.append(
            "If you raise the [[speciality|speciality]] Medicine to Rare, you can cure an [[injury|Injury]]."
        )
    if gathering is not None:
        return _gathering(data, name, gathering, does)
    if recipes:
        return _crafting(state, data, name, recipes, does)
    return card(_LEADS[name], [*does, "You don't make or gather anything with this profession."])


def _level_line(data: GameData, name: str, work: str) -> str:
    more = chances(data.rewards.profession.check_bonus_per_level)
    return (
        f"Your [[job_level|{name.capitalize()} level]] slowly rises when you {work}. Each level gives you "
        f"{more} when you {work}."
    )


def _gathering(data: GameData, name: str, gathering: Gathering, perk: list[str]) -> Card:
    terms, extra = data.rewards.profession, data.crafts.perks[name].gather_extra
    now = [_name(data, f.item) for f in gathering.finds if f.level <= 1]
    later = [f for f in gathering.finds if f.level > 1]
    does = [
        f"Outside a fight, you can spend {gathering.hours} hours gathering. "
        + (f"You find {now[0]}." if len(now) == 1 else f"Each thing you find is {listed(now, 'or')}."),
        *(
            f"From {name.capitalize()} level {f.level}, you sometimes find {_one(data, f.item)} instead"
            f"{_worth(data, f.item, [g.item for g in gathering.finds if g.level <= 1])}."
            for f in later
        ),
        *perk,
        _level_line(data, name, "gather"),
    ]
    found = {o: n + extra if (n := terms.gather_yield.get(o, 0)) else 0 for o in OUTCOME_NAMES}
    rolls = {o: str(n) if n else "None" for o, n in found.items()}
    return card(
        _LEADS[name],
        does,
        ("When you gather, your [[roll|roll]] decides how many things you find:", rolls),
        _used_by(data, now),
    )


def _worth(data: GameData, item_id: str, others: list[str]) -> str:
    """How much more a rare find is worth than the dearest common one."""
    rare, best = data.item_of(item_id), max((_value(data, o) for o in others), default=0)
    times = round(rare.value_cp / best) if rare and best else 0
    return f", which is worth about {times} times as much" if times > 1 else ""


def _value(data: GameData, item_id: str) -> int:
    item = data.item_of(item_id)
    return item.value_cp if item else 0


def _used_by(data: GameData, finds: list[str]) -> list[tuple[str, str]]:
    """Which professions make something from these finds."""
    uses = {
        f: sorted(
            {f"{r.profession}s" for r in data.crafts.recipes if f in [_name(data, i) for i in r.inputs]}
        )
        for f in finds
    }
    return [("Used for", " ".join(f"{listed(who).capitalize()} use {f}." for f, who in uses.items() if who))]


def _improving(state: GameState, data: GameData, name: str) -> list[str]:
    """What a trade does with salvage and rare parts, and what the character has of them (D-238)."""
    terms, does = data.crafts.improve, []
    if terms is None:
        return []
    if name in improve_words.makers(data):
        have = professions.salvage_held(state, data)
        does.append(
            f"Add {terms.fine_salvage} salvage, the useful pieces of beaten foes, and a Success makes the "
            f"[[fine|fine]] one. You have {have} salvage."
        )
    if works := data.crafts.trades[name].works:
        kinds = listed(["a weapon" if k == "weapon" else k for k in works], "or")
        does += [
            "After a great deed, such as beating an elite foe, you may find a rare part. With it you can "
            f"improve {kinds} you carry. It keeps its name.",
            *improve_words.needs(state, data),
        ]
    return does


def _crafting(state: GameState, data: GameData, name: str, recipes: list[Recipe], perk: list[str]) -> Card:
    first, lose = recipes[0], data.rewards.profession.failure_lose_percent
    ready = [r for r in recipes if r.level <= 1]
    needs = listed([_some(data, i, n) for i, n in first.inputs.items()])
    made, one = data.item_of(first.output), _one(data, first.output)
    takes, it = ("take", "They") if one == _name(data, first.output) else ("takes", "It")
    does = [
        "Outside a fight, you can make things from materials you find or buy. It takes "
        f"{min(r.hours for r in recipes)} to {max(r.hours for r in recipes)} hours to make one.",
        "In a town with a job board, you buy the common materials you don't have as you work.",
        f"At first you can make {listed(list(dict.fromkeys(_one(data, r.output) for r in ready)))}. "
        f"{one.capitalize()} {takes} {needs}. {it} {_does(state, data, made, it)}.",
        *_improving(state, data, name),
        *perk,
        _level_line(data, name, "make things"),
    ]
    later: dict[int, list[str]] = {}
    for r in recipes:
        if r.level > 1:
            later.setdefault(r.level, []).append(_one(data, r.output))
    share = "half" if lose == 50 else f"{lose} %"
    rolls = {
        "triumph": "You make a [[fine|fine]] one"
        + ("" if all(r.fine for r in recipes) else ", if the thing has a fine version"),
        "success": "You make it",
        "success_at_cost": "You make it, but use up 1 more of the cheapest material if you have it",
        "failure": f"You make nothing and lose about {share} of the materials, the cheapest first",
    }
    facts = [
        ("Later", " ".join(f"From level {lvl}: {listed(names)}." for lvl, names in sorted(later.items())))
    ]
    return card(
        _LEADS[name],
        does,
        ("When you make something, your [[roll|roll]] decides how it turns out:", rolls),
        facts,
    )


def _does(state: GameState, data: GameData, item: Item | None, it: str) -> str:
    """What the first thing a crafter makes is good for."""
    assert item is not None  # The loader checks that a recipe makes a known item.
    s, them = ("", "them") if it == "They" else ("s", "it")
    if item.heal_percent:
        return f"heal{s} {hp(state, item.heal_percent)} HP when you use {them}"
    if item.block_percent:
        less = f"about {blow_hp(state, data, item.block_percent)} HP"
        return f"lower{s} the damage of each attack on you by {less} while you wear {them}"
    if item.attack_bonus:
        return f"give{s} your attacks {chances(item.attack_bonus)} while you use {them} as your weapon"
    assert item.check is not None
    when = CHECK_WHEN[item.check].replace("W", "w")
    return f"give{s} you {chances(item.check_bonus)} {when}, while you wear {them}"
