"""The cards for classes, evolved classes and class paths (D-211 S4, docs/specs/ability-text.md).

What a class does is worded from its row in `combat.yaml` `traits`, one sentence for each field, so the text
says what the engine does. Sixteen base classes have a trait the engine does not run, or runs only in part
(D-045): `_NOT_BUILT` says so on the card instead of promising it.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine.state import GameState
from pantheon.engine.traits import trait_of
from pantheon.ui.cli.cards import Card, adds, card, count, listed
from pantheon.ui.cli.glossary import blow_hp
from pantheon.ui.cli.item_cards import when
from pantheon.world.schemas import BaseClass, Evolution, GameData, Trait

_LEADS = {  # What each base class is for. Assumed wording (D-211).
    "sellsword": "A fighter whose attacks succeed more often the longer they keep succeeding.",
    "reaver": "A fighter who attacks better when badly hurt.",
    "warden": "A fighter with a shield who protects a companion.",
    "oathknight": "A holy fighter who can heal a companion.",
    "marshal": "A leader who makes a companion fight better.",
    "fistsworn": "A fighter who uses fists and wears no armour.",
    "spellblade": "A fighter who uses both a sword and spells.",
    "cutpurse": "A thief whose surprise attacks do more damage.",
    "wayfinder": "A scout and archer who knows the wild.",
    "inquisitor": "An investigator who attacks better after the first turn of a fight.",
    "riftwalker": "A traveller who uses magic to move from place to place.",
    "arcanist": "A scholar who fights with many kinds of spells.",
    "elementalist": "A mage who is best at one affinity.",
    "wildblood": "A mage who can pay for spells with HP.",
    "cantor": "A singer whose songs are magic.",
    "seer": "A mage who sees what may happen.",
    "votary": "A mage who serves the gods and can learn to heal.",
    "hexer": "A mage who curses one foe in each fight.",
    "gravewalker": "A mage who talks to the dead.",
    "wildkin": "A friend of animals, with a beast that fights beside them.",
    "greenwarden": "A mage of plants and of the wild.",
    "skinchanger": "A fighter who turns into a beast.",
    "hearthwright": "A maker of useful things.",
    "runesmith": "A smith who writes magic signs on metal.",
    "gearwright": "An inventor who fights with traps and tools.",
}
_NOT_BUILT = {  # What canon gives the class and no rule of the game does yet (D-045).
    "oathknight": "A bonus to rolls when you keep your Oath's rule.",
    "spellblade": "Casting a spell and attacking with a weapon in the same turn.",
    "wayfinder": "Acting before the foes on the first turn of a fight.",
    "riftwalker": "Moving to any place you can see, once in each fight.",
    "arcanist": "One more skill to choose from each time you learn one.",
    "cantor": "Song skills that cost 20 % less mana.",
    "seer": "Learning whether a roll would succeed before you make it.",
    "votary": "Healing and protecting skills that cost 20 % less.",
    "gravewalker": "Death and Spirit skills that cost 20 % less.",
    "greenwarden": "A bonus to rolls in the wild, and Growth and Life skills that cost 20 % less.",
    "runesmith": "Writing a sign on an item once a day, for a bonus when you use the item.",
    "gearwright": "Preparing a trap or another tool each time you rest.",
}
_STORY = {  # What the story grants, with no roll and no number.
    "wayfinder": "In the story, you never get lost.",
    "riftwalker": "In the story, you can feel where a rift's centre is from one floor away.",
    "cantor": "In the story, everyone who can hear you hears your songs clearly.",
    "gravewalker": "In the story, you can ask the spirits of the dead questions.",
}


def _base(data: GameData, cls: BaseClass | Evolution) -> BaseClass:
    if isinstance(cls, BaseClass):
        return cls
    return next(c for c in data.classes if c.id == cls.from_class)


def _row(data: GameData, cls: BaseClass | Evolution) -> Trait | None:
    """The trait row the class runs, as `traits.trait_of` finds it for a character of that class."""
    return data.combat.traits.get(cls.id) or data.combat.traits.get(_base(data, cls).id)


def class_card(state: GameState, data: GameData, cls: BaseClass | Evolution) -> Card:
    """A class: what it is, what it does by the engine's rules, and what it gives at each level."""
    base, row = _base(data, cls), _row(data, cls)
    does = [line for says in _RULES for line in says(state, data, row)] if row is not None else []
    does += _with_a_companion(data, base)
    if cls.fragments_to_fuse != 3:
        does.append(
            f"You need only {cls.fragments_to_fuse} pieces of a [[shard|shard]] of the same kind to make "
            "a whole shard. Other characters need 3."
        )
    if base.id in _STORY:
        does.append(_STORY[base.id])
    gains = data.rewards.level_gains
    facts = [
        (
            "Each level",
            f"{gains.primary} more {cls.primary.capitalize()} and {gains.secondary} more "
            f"{cls.secondary.capitalize()}.",
        )
    ]
    if isinstance(cls, BaseClass) and cls.affinity is not None:
        facts.append(
            ("Magic", f"You can use the [[affinity|affinity]] {data.affinities.label(cls.affinity)}.")
        )
    if isinstance(cls, Evolution):
        facts.append(("Skills", f"You keep your skills and go on learning the skills of the {base.name}."))
    if base.id in _NOT_BUILT:
        facts.append(("Not in the game yet", _NOT_BUILT[base.id]))
    return card(_lead(data, cls, base), does, facts=facts)


def _with_a_companion(data: GameData, base: BaseClass) -> list[str]:
    """What the class does for someone who fights beside the character (`companions.yaml`)."""
    if data.companions is None:
        return []
    beast, helps = data.companions.beast, data.companions.ally_traits.get(base.id)
    if beast is not None and base.id in beast.classes:
        return ["In the story, you can meet a beast that becomes your [[companion|companion]]."]
    if helps is None:
        return []
    beside = "When a [[companion|companion]] fights beside you,"
    return {
        "bulwark": [
            f"{beside} you can protect them. Then the first attack on them each [[turn|turn]] hurts you "
            "instead. You turn this on and off with a button."
        ],
        "edge": [
            f"{beside} you can give them back "
            f"{count(helps.hits, '[[companion_hits|hit]]', '[[companion_hits|hits]]')} along "
            f"with your move. It costs {helps.mana} [[mana|mana]], and you can do it once each [[turn|turn]]."
        ],
        "rally": [
            f"{beside} each of their attacks gets {adds(helps.hit)} to hit.",
            "Once in each fight, you can make them act one more time along with your move.",
        ],
    }[helps.kind]


# One sentence for each thing a trait row can do -------------------------------------------------------------


def _in_a_row(state: GameState, data: GameData, row: Trait) -> list[str]:
    if not row.attack_bonus_per_success:
        return []
    return [
        f"Each time your [[attack|attack]] is a Triumph or a Success, your next attacks in this fight "
        f"get {adds(row.attack_bonus_per_success)} to hit. This adds up, to "
        f"{adds(row.attack_bonus_cap)} at most.",
        "When your attack is a Success at a cost or a Failure, this bonus goes back to 0. Other moves don't "
        "change it.",
    ]


def _when_hurt(state: GameState, data: GameData, row: Trait) -> list[str]:
    attack, other = row.low_hp_attack_bonus, row.low_hp_defence_bonus
    if not attack and not other:
        return []
    says = []
    if attack:
        says.append(f"your attacks, and your skills that don't attack, get {adds(attack)}")
    if other:  # `traits.bonuses`: a skill counts with the attacks, and every other move here.
        moves = "all your other moves" if attack else "all your moves except attacks and skills"
        says.append(f"{moves}, such as to [[block|block]] or [[get_away|run away]], get {adds(other)}")
    return [f"In a fight, while you have less than half of your [[full_hp|full HP]], {', and '.join(says)}."]


def _best_stat(state: GameState, data: GameData, row: Trait) -> list[str]:
    if not row.defence_stats:
        return []
    stats = listed([s.capitalize() for s in row.defence_stats])
    return [
        f"In a fight, when your move isn't an attack or a skill, such as when you [[block|block]] or "
        f"[[get_away|run away]], the game looks at the stat that the move uses and at your {stats}, "
        "and rolls with the highest. This works only while you wear no armour."
    ]


def _cheaper(state: GameState, data: GameData, row: Trait) -> list[str]:
    return [
        f"Skills that cost [[{pool}|{pool}]] cost {percent} % less."
        for pool, percent in row.pool_discount_percent.items()
    ]


def _surprise(state: GameState, data: GameData, row: Trait) -> list[str]:
    if not row.ambush_attack_bonus:
        return []
    times = {2: "twice", 3: "three times"}[row.ambush_hit_multiplier]
    return [
        "When you start a fight with a [[surprise|surprise attack]], your first [[attack|attack]] gets "
        f"{adds(row.ambush_attack_bonus)} to hit, and if it takes [[hits|HP]] from the "
        f"foe, it takes {times} as much. Your later attacks are normal."
    ]


def _watched(state: GameState, data: GameData, row: Trait) -> list[str]:
    if not row.studied_attack_bonus:
        return []
    start = row.studied_from_exchange
    since = "In a fight" if start <= 1 else f"From [[turn|turn]] {start} of each fight"
    return [f"{since}, all your [[attack|attacks]] get {adds(row.studied_attack_bonus)} to hit."]


def _one_affinity(state: GameState, data: GameData, row: Trait) -> list[str]:
    if not row.attunements:
        return []
    kinds = listed([data.affinities.label(e) for e in row.attunements], "or")
    return [
        f"You choose one [[affinity|affinity]]: {kinds}. You can't change it later.",
        f"Skills of that affinity cost {row.attuned_discount_percent} % less [[mana|mana]] and get "
        f"{adds(row.attuned_bonus)}, in a fight and outside.",
    ]


def _pay_in_hp(state: GameState, data: GameData, row: Trait) -> list[str]:
    if not row.hp_for_mana:
        return []
    return [
        "In a fight, you can pay for a skill with HP instead of [[mana|mana]]: 1 HP for each mana. You must "
        "have more HP than it costs."
    ]


def _curse(state: GameState, data: GameData, row: Trait) -> list[str]:
    if row.once_per_fight != "curse":
        return []
    less = blow_hp(state, data, row.curse_damage_percent)
    weaker = (
        f" Each of its attacks does about {less} HP less damage to you." if row.curse_damage_percent else ""
    )
    return [
        f"Once in each fight, when you [[attack|attack]] a foe, you can say that you use {row.name} on it.",
        f"This attack and all your later attacks on that foe get {adds(row.curse_attack_bonus)} to hit."
        f"{weaker} This lasts until the fight ends.",
    ]


def _beast_form(state: GameState, data: GameData, row: Trait) -> list[str]:
    if row.once_per_fight != "form":
        return []
    stats = listed([s.capitalize() for s in row.form_stats], "or")
    return [
        "Once in each fight, when you [[attack|attack]], [[block|block]] or [[get_away|run away]], you can "
        f"say that you use {row.name}. You turn into a beast until the fight ends.",
        f"As a beast, your rolls that use {stats} get {adds(row.form_bonus)}, but you can't use "
        "any skills or spells.",
    ]


def _checks(state: GameState, data: GameData, row: Trait) -> list[str]:
    return [f"You get {adds(bonus)} {when(check)}." for check, bonus in row.category_bonus.items()]


_Says = Callable[[GameState, GameData, Trait], list[str]]
_RULES: tuple[_Says, ...] = (
    _one_affinity,
    _in_a_row,
    _surprise,
    _watched,
    _curse,
    _beast_form,
    _when_hurt,
    _best_stat,
    _pay_in_hp,
    _cheaper,
    _checks,
)

# Evolved classes: what one adds to its base class, or grows, by the field of the trait row that differs.
_ADDS = {
    "attack_bonus_per_success": "attacks that succeed more often as they keep succeeding",
    "attack_bonus_cap": "a bigger bonus for attacks that keep succeeding",
    "ambush_attack_bonus": "surprise attacks that do much more",
    "ambush_hit_multiplier": "surprise attacks that do even more",
    "studied_attack_bonus": "better attacks after the first turn of a fight",
    "studied_from_exchange": "better attacks from the first turn of a fight",
    "attuned_discount_percent": "cheaper skills of your affinity",
    "attuned_bonus": "a bigger bonus for skills of your affinity",
    "curse_attack_bonus": "better attacks on one foe in each fight",
    "curse_damage_percent": "a curse that weakens the foe more",
    "form_bonus": "a stronger beast form",
    "low_hp_attack_bonus": "better attacks when you are badly hurt",
    "low_hp_defence_bonus": "better blocking when you are badly hurt",
    "defence_stats": "better blocking without armour",
    "pool_discount_percent": "cheaper skills",
    "category_bonus": "a bonus to some rolls outside fights",
}


# What each class path is about, in plain words from its canon line. Assumed wording (D-211).
_PATHS = {
    "duelist": "fighting one foe at a time",
    "bladestorm": "attacking many foes at once",
    "bodyguard": "protecting someone else",
    "bloodrager": "getting stronger when hurt",
    "headtaker": "killing foes with a heavy weapon and scaring them",
    "ironhide": "taking less damage",
    "stoneshield": "standing in front and taking less damage",
    "guardian": "protecting one person",
    "bastion": "staying in one place and stopping foes from moving past",
    "shield_of_the_faith": "protecting people who are weaker",
    "avenger": "fighting people who break Oaths or do evil",
    "pilgrim": "travelling, healing and speaking for a god",
    "vanguard": "leading an attack from the front",
    "tactician": "telling your side where to stand and when to move",
    "quartermaster": "giving your side supplies and better protection",
    "open_hand": "using a foe's own force against it",
    "storm_fist": "fast attacks with wind magic",
    "still_mountain": "waiting while the foe gets tired",
    "flamedancer": "sword attacks with fire",
    "runeblade": "putting a spell in your sword before a fight",
    "arcane_knight": "using armour and magic together",
    "knife": "surprise attacks that kill",
    "grifter": "lies and disguises",
    "roofrunner": "climbing, running and jumping",
    "sharpshooter": "shooting one foe from far away",
    "windrunner": "moving fast while you shoot",
    "scout": "finding the way and seeing danger early",
    "witchhunter": "fighting people who use magic or curses",
    "investigator": "finding clues and learning about people before a fight",
    "zealot": "scaring and burning foes in the name of a god",
    "phase_blade": "moving to a foe by magic, attacking and moving away again",
    "riftcaller": "bringing things to you through rifts",
    "pathmaker": "making magic ways to travel",
    "wardwright": "protecting a place with magic",
    "illusionist": "making people see things that aren't real",
    "foldwright": "moving and crushing things with Space magic",
    "pyre": "attacks with Flame and Storm magic",
    "tidecaller": "stopping foes with Water and Frost magic",
    "earthshaper": "moving the ground and the air with Stone and Wind magic",
    "stormborn": "lightning magic",
    "chaos_heart": "magic of many affinities that changes by chance",
    "tamed_blood": "controlling your magic so that it is more certain",
    "warsinger": "songs that help your side fight",
    "dirgekeeper": "sad songs, and songs for sleep and for the dead",
    "silvertongue": "talking people out of a fight",
    "oracle": "seeing what will happen",
    "dreamwalker": "going into people's dreams",
    "truthseer": "seeing lies, disguises and hidden things",
    "healer": "healing yourself and others",
    "warpriest": "fighting for a god with weapons",
    "exorcist": "driving away spirits, curses and the dead",
    "malefic": "curses that get stronger and go from one foe to another",
    "pactkeeper": "getting power from spirits and paying for it later",
    "threadbinder": "holding foes and turning their attacks away with magic cords and dolls",
    "ancestor_speaker": "asking the spirits of your family for help",
    "bonecaller": "making the dead fight for you",
    "reaper": "taking life from foes and killing them",
    "packmaster": "fighting with more than one beast",
    "beastheart": "making your one companion stronger",
    "wildheart": "fighting like a beast beside your companion",
    "thornguard": "protecting yourself with plants and thorns",
    "weathercaller": "making rain, storms and fog",
    "lifebloom": "healing with plants",
    "wolfskin": "chasing foes as a wolf",
    "bearskin": "being strong and hard to hurt, like a bear",
    "ravenskin": "flying, looking for things and stealing, like a raven",
    "brewer": "making potions and poisons",
    "smith": "making and repairing weapons and armour",
    "hearthkeeper": "making a good camp and food for your group",
    "battlesmith": "fighting with weapons you made",
    "runecarver": "writing magic signs on stone and metal",
    "armourer": "keeping your group's armour and weapons in good condition",
    "trapper": "setting traps before a foe comes",
    "artificer": "building machines that help you",
    "sparkwright": "keeping lightning in jars and tools",
}


def _lead(data: GameData, cls: BaseClass | Evolution, base: BaseClass) -> str:
    if isinstance(cls, BaseClass):
        return _LEADS[cls.id]
    mine, before = data.combat.traits[cls.id], data.combat.traits.get(base.id) or Trait(name=base.name)
    added = [f for f in _ADDS if getattr(mine, f) != getattr(before, f)]
    if "attack_bonus_per_success" in added:  # The bonus and its ceiling come together.
        added.remove("attack_bonus_cap")
    if "ambush_attack_bonus" in added:
        added.remove("ambush_hit_multiplier")
    article = "an" if base.name[0] in "AEIO" else "a"
    return f"What {article} {base.name} can become, with {listed([_ADDS[f] for f in added])}."


def own_class_card(state: GameState, data: GameData) -> Card | None:
    """The card of the character's own class, for the Character tab."""
    cls = data.class_of(state.class_id)
    return class_card(state, data, cls) if cls is not None else None


def attunement_line(state: GameState, data: GameData, element: str) -> str:
    """What choosing this affinity gives, under its name in the choice."""
    row = trait_of(state, data)
    assert row is not None
    return (
        f"Your {data.affinities.label(element)} skills cost {row.attuned_discount_percent} % less mana and "
        f"get {adds(row.attuned_bonus)}."
    )


def path_card(state: GameState, data: GameData, path_id: str) -> Card:
    """A class path: the skills that only it can learn (D-099 (2))."""
    path = next(p for c in data.classes for p in c.paths if p.id == path_id)
    skills = [s.name for s in data.skills if s.path == path_id and not s.cut and s.tier <= max(1, state.tier)]
    does = ["You choose one path. You can't change it later."]
    if skills:
        does.insert(
            0,
            f"When you learn a skill, {listed(skills, 'or')} can be among the choices. "
            "Characters of your class on another path can't learn "
            f"{'it' if len(skills) == 1 else 'them'}.",
        )
    return card(f"A path for {_PATHS[path.id]}.", does)
