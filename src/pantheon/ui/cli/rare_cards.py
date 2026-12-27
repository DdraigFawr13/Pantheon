"""The card of each rarer ability, written from the rule its own code runs (D-211 S3, D-208).

Each ability is a rule of its own, so each has its own lines here; every number is read from the ability's
`params` or from the module that uses it. How often it can be used and what it takes are facts, the same for
all. An ability with no lines keeps the short text of its row until someone writes them.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pantheon.engine import rare, rare_story, rare_use
from pantheon.engine.state import GameState
from pantheon.ui.cli.cards import ATTACKER, LIMIT, MOVE_COST, Card, Fighter, adds, card, count, hp, listed
from pantheon.world.schemas import GameData, RareSkill

type Does = tuple[str, list[str]]  # The lead, and what it does.
type Says = Callable[[GameState, GameData, Any], Does]

ELITE = "[[elite|elite]]"
MINION = "[[minion|minion]]"
FREE = "In a fight, before your move. You still make your move this [[turn|turn]]."
OUTSIDE = "Outside a fight."
BLOCK_THEN = (
    "You must use your move on turn {} to [[block|block]], or you lose {} HP too. "
    "Any result of the block will do."
)


def _hp(state: GameState, data: GameData, hits: int) -> str:
    """What a foe loses to this many hits of the character's: no roll sizes them, so the best stat does."""
    return Fighter(state, data).takes(hits)


def _span(turns: int) -> str:
    """What is put on a foe in the player's own move and lasts this many turns, that one counted."""
    return f"this turn and {'next turn' if turns == 2 else f'the next {turns - 1} turns'}"


def _all_lose(state: GameState, data: GameData, hits: int) -> str:
    return f"every foe loses {_hp(state, data, hits)}, even one that is blocking"


# In a fight -----------------------------------------------------------------------------------------------
def _pocket_embers(state: GameState, data: GameData, p: Any) -> Does:
    return "Throw a small burning ember that hurts every foe.", [
        f"In a fight, {_all_lose(state, data, p['hits'])}. You don't roll for it.",
        "Outside a fight, an ember can be a fuse, a signal or a trap. It burns when you want it to.",
        "You get new embers when you take a [[full_rest|full rest]].",
    ]


def _sweep_away(state: GameState, data: GameData, p: Any) -> Does:
    return "A wave carries the weakest foes out of the fight.", [
        f"Every {MINION} leaves the fight. You don't roll for it.",
        "They are alive. You get no XP and no loot for them.",
        f"If you win the fight, there is a {p['grudge_percent']} in 100 chance that one of them comes back "
        "later to get even with you.",
        "It can't take the last foe of a [[rift|rift]].",
    ]


def _gathering_storm(state: GameState, data: GameData, p: Any) -> Does:
    last = p["turns"]
    return f"Start a storm that gets stronger for {last} turns.", [
        "Turn 1, the turn you use it: rain. The fight is now on [[ground_wet|wet ground]].",
        f"From turn 2: wind. Each attack on you misses 1 time in {p['miss_one_in']}.",
        f"From turn 3 to turn {last}: thunder. Every foe is [[shaken|shaken]].",
        f"At the end of turn {last}: lightning. Then {_all_lose(state, data, p['hits'])}. The "
        "storm is over, but the ground stays wet.",
    ]


def _split_the_field(state: GameState, data: GameData, p: Any) -> Does:
    return "Put a wall between you and some of the foes.", [
        "You choose which foes stay on your side of the wall. At least one must stay, and at least one must "
        "be behind it.",
        f"The foes behind the wall can't attack you {_span(p['turns'])}. You can't attack them either.",
        "Then the wall falls and they are back in the fight.",
    ]


def _swing_a_foe(state: GameState, data: GameData, p: Any) -> Does:
    return "Grab one foe by its metal and hit another foe with it.", [
        f"You choose the two foes. Each loses {_hp(state, data, p['hits'])}, even if it is blocking. You "
        "don't roll for it.",
        "The foe you grab can't attack this turn. The other one can.",
        "You need two foes for this.",
    ]


def _turn_into_a_hare(state: GameState, data: GameData, p: Any) -> Does:
    return "Turn one foe into a small, harmless animal for a few turns.", [
        f"The foe can't attack or block {_span(p['turns'])}. You don't roll for it.",
        "If it loses HP, it turns back at once.",
        "If all the foes that are left are animals when a turn ends, they give in and you win. You can "
        "question them or let them go. The last foe of a [[rift|rift]] doesn't give in this way.",
        f"If the foe is an {ELITE}, there is a {p['elite_resists']} in 100 chance that this fails. "
        "Then the use is gone, and every foe can attack you as usual.",
    ]


def _stop_anything(state: GameState, data: GameData, p: Any) -> Does:
    return "Stop one moving thing, whatever its size.", [
        f"In a fight, one foe can't attack or block {_span(p['turns'])}. You don't roll for it, and it works "
        f"on an {ELITE} too.",
        "The foe still loses HP as usual when you hit it.",
        "Outside a fight, it can stop a falling tower, a runaway cart or a ship for a few breaths. Then the "
        "thing moves on.",
    ]


def _uncover_the_past(state: GameState, data: GameData, p: Any) -> Does:
    return "Open the ground, and find what it covered long ago.", [
        "It can be an old road, a cellar door, a grave or a whole house. You don't know what it is before "
        "you use this.",
        "You learn what was here before, and you can walk in.",
        "It stays open, so you can come back later.",
    ]


def _one_law(state: GameState, data: GameData, p: Any) -> Does:
    return "Forbid one thing in this fight. Whoever does it is hurt.", [
        f"You choose what is forbidden {_span(p['turns'])}: attacking, blocking or running away.",
        f"At the end of each of these turns, the first foe on the list that did it loses "
        f"{_hp(state, data, p['hits'])}.",
        f"If you do it yourself, you lose {hp(state, p['self_percent'])} HP at the end of the turn. If you "
        "run and get away, you lose nothing.",
        "If you forbid running away, no foe can leave the fight.",
    ]


def _lead_the_dance(state: GameState, data: GameData, p: Any) -> Does:
    return "For a few turns, every foe must do what you do.", [
        f"It works {_span(p['turns'])}. You don't roll for it.",
        "In a turn when you attack, every foe attacks you and none of them blocks. The foe you attack "
        "attacks you too.",
        "In a turn when you do anything else, no foe attacks you. So no foe attacks you in the turn you "
        "use this.",
    ]


def _fall_upward(state: GameState, data: GameData, p: Any) -> Does:
    return "Everyone floats up out of reach. Then everyone falls.", [
        f"The turn you use this is turn 1. Until the end of turn {p['turns']}, no foe can attack you, and "
        "you can't attack any foe. You can still do other things, such as heal.",
        f"At the end of turn {p['turns']}, {_all_lose(state, data, p['hits'])}. On turn {p['turns'] + 1}, "
        "every foe is [[prone|prone]].",
        BLOCK_THEN.format(p["turns"], hp(state, p["self_percent"])),
    ]


def _borrow_a_body(state: GameState, data: GameData, p: Any) -> Does:
    own, one = Fighter(state, data), data.combat.hit_hp_at(max(1, state.tier))
    return "Move into someone else's body for a short time.", [
        "In a fight, you choose a foe and make it attack another foe. The foe that is attacked loses "
        f"{own.foes(p['hits'])}, or {p['elite_hits'] * one} if the foe you control is an {ELITE}. If it is "
        f"blocking, it loses {one} less. {ATTACKER}",
        "Neither of these two foes can attack you this turn. The others can.",
        "Next turn you can use this again on the same foe. That is your move for the turn, but it doesn't "
        "count as another use. That turn, the foe you control can't attack you, but the one it attacks can.",
        "If the foe is alone, it hits itself and loses that much.",
        f"If the foe is an {ELITE}, there is a {p['elite_resists']} in 100 chance that this fails. "
        "Then the use is gone, and every foe can attack you as usual.",
        "Outside a fight, you walk for an hour as someone you know, with their face and voice but not their "
        "memories. Your own body lies still. That person remembers it as a dream. It doesn't work on "
        "someone of a higher [[tier|Tier]] than you, on your [[companion|companion]] or on someone who "
        "speaks for a god.",
    ]


def _stop_time(state: GameState, data: GameData, p: Any) -> Does:
    n = p["moves"]
    return f"Do {n} things while everyone else stands still.", [
        f"In a fight, you make {n} moves in a row before your move for the turn. The foes do nothing until "
        "you are done.",
        "None of these moves can be an attack or stop a foe, and you can't talk to a foe or use another "
        "rarer ability. You can block, heal, use an item or run away.",
        "If you block, that still protects you when the foes attack at the end of this turn.",
        f"Outside a fight, you do {n} things that nobody sees or can stop, such as take something from a "
        "table and leave. You don't roll for them. None of them can hurt anyone.",
    ]


def _falling_star(state: GameState, data: GameData, p: Any) -> Does:
    return "Call a star down from the sky. It hits every foe a few turns later.", [
        f"The star falls at the end of turn {p['turns']}. The turn you use this is turn 1.",
        f"Then {_all_lose(state, data, p['hits'])}.",
        BLOCK_THEN.format(p["turns"], hp(state, p["self_percent"])),
        "The place is wrecked afterwards, and the rest of the fight is on [[ground_broken|broken ground]].",
        "You can't stop it. If the fight ends first, the star still falls and wrecks the place, but it hurts "
        "nobody.",
    ]


def _kneel(state: GameState, data: GameData, p: Any) -> Does:
    return "Make everyone who can hear you kneel.", [
        f"In a fight, every {MINION} gives in and is out of the fight. The "
        "last foe of a [[rift|rift]] doesn't give in this way. You don't roll for it.",
        f"Every other foe can't attack or block {_span(p['turns'])}.",
        "Outside a fight, a whole crowd kneels until you let them get up. They remember it, and some may be "
        "angry with you.",
    ]


def _wake_the_giant(state: GameState, data: GameData, p: Any) -> Does:
    own = f"1 time in {p['self_one_in']}"
    return f"Wake something huge that fights for {p['turns']} turns.", [
        f"At the end of each turn, the first foe on the list loses {_hp(state, data, p['hits'])}, even if "
        "it is blocking. The turn you use this is the first.",
        f"But {own}, the giant hits you instead. Then you lose {hp(state, p['self_percent'])} HP, also if "
        "you are blocking.",
        f"After {p['turns']} turns, or when the fight ends, the giant walks away. It stays in this region, "
        "and you may meet it again.",
        "Outside a fight, the giant gets up and walks off into the region.",
    ]


def _longest_night(state: GameState, data: GameData, p: Any) -> Does:
    return f"For {p['turns']} turns, whoever does the same thing twice in a row freezes.", [
        "Anyone who does the same thing in two turns in a row can't do anything in the next turn. The turn "
        "you use this is the first one that counts, and the last one can still freeze you for the turn "
        "after.",
        "This is so for every foe and for you.",
        "For a foe, a plain attack and a [[heavy|heavy attack]] are two different things.",
        "For you, there are four things: attacking, blocking, using a [[move_skill|Move skill]], and all the "
        "rest, such as healing or using an item.",
        "If you freeze, you lose that turn: the foes attack you and you can't block.",
    ]


def _your_later_self(state: GameState, data: GameData, p: Any) -> Does:
    n = p["turns"]
    return "You from later today comes and helps you.", [
        f"At the end of each turn, the first foe on the list loses {_hp(state, data, p['hits'])}, even if it "
        f"is blocking. This lasts {n} turns. The turn you use this is the first.",
        "You still make your own move in each of these turns.",
        "In the turn after that, you go back to do the helping. You do nothing in that turn, but no attack "
        "reaches you.",
        "If the fight ends first, you don't lose a turn.",
    ]


# In a fight and in the story ------------------------------------------------------------------------------
def _tree_road(state: GameState, data: GameData, p: Any) -> Does:
    return "Step into a tree and come out of another tree far away.", [
        "First you mark a tree where you are. Marking is free and you can do it at any place you know. You "
        f"can have {p['trees']} marked trees. If you mark one more, the oldest mark is gone.",
        "Then, from any tree, you can go to a marked one at once.",
        "In a fight, this takes you out of the fight if a tree is near. You don't roll for it, and no foe "
        "attacks you as you go.",
        "It doesn't work in a [[rift|rift]].",
    ]


def _false_death(state: GameState, data: GameData, p: Any) -> Does:
    return "You drop dead, and everyone believes it.", [
        "If you are in a fight, it ends at once. You didn't win it, but nothing is taken from you.",
        "Anyone who is hunting you stops.",
        "It ends when someone who knows you sees you alive. Your [[companion|companion]] always knows the "
        "truth.",
        "You can't use it when you are already at [[zero_hp|0 HP]].",
    ]


def _spell_trigger(state: GameState, data: GameData, p: Any) -> Does:
    last = Fighter(state, data).foes(1)
    return "Prepare one of your skills so that it happens by itself later, for free.", [
        "Right after a [[full_rest|full rest]], you choose one of your skills and what sets it off.",
        f"You can choose: an attack would take HP from you, a foe has {last} or less left, or "
        f"something in the story, such as someone opening your door. {LIMIT}",
        "When that happens, the skill works as if you rolled a Success. It costs nothing and doesn't use "
        "your move. Then it is used up.",
        "For an attack on you, a [[block_skill|blocking skill]] works before the attack does its damage. Any "
        "other skill works after it.",
        "It must be a skill that costs mana or stamina, and not a [[move_skill|Move skill]]. For a foe with "
        "little HP left, it must be an [[attack_skill|attack skill]].",
    ]


def _boundless_mana(state: GameState, data: GameData, p: Any) -> Does:
    return "Fill up your mana completely.", [
        "You get back all the mana you have used. You don't roll for it.",
        "You can't use it while your mana is full.",
    ]


def _small_wish(state: GameState, data: GameData, p: Any) -> Does:
    return "Use any Common or Uncommon skill in the game once, also one you don't know.", [
        "You name the skill. It is then yours for one use, and that use costs no mana or stamina. You roll "
        "for it as usual.",
        "You don't have to use it at once.",
        "It can't be a skill that only works with a [[path|path]] or with another skill.",
    ]


def _bottle_a_foe(state: GameState, data: GameData, p: Any) -> Does:
    weak, strong = rare_story.BOTTLED["minion"], rare_story.BOTTLED["elite"]
    return "Lock a foe you have beaten into an object. Later it fights for you once.", [
        "You can lock in a foe from the last fight you won, on the same day.",
        "In a later fight, you break the object. This doesn't use your move. The foe then fights beside you.",
        f"The first {'attack' if strong[0] == 1 else f'{strong[0]} attacks'} on you "
        f"{'hits' if strong[0] == 1 else 'hit'} it instead of you. After that it is gone from the fight.",
        f"While it stands, the first foe on the list loses {_hp(state, data, 1)} at the end of every "
        f"{strong[1]} turns, even if that foe is blocking. The turn you break the object counts. If you "
        f"locked in a [[minion|minion]], it is every {weak[1]} turns.",
        "After that fight it is free. It remembers what you did, and it may come after you.",
        "Your rival can't be locked in.",
    ]


def _call_a_miracle(state: GameState, data: GameData, p: Any) -> Does:
    return "Ask your god for one thing. The god helps, and then wants something back.", [
        "You ask in your own words. The god chooses how to help. In a fight, one of these can happen: you "
        f"heal up to {hp(state, rare_story.MIRACLE_MEND)} HP, the fight ends and nobody follows you, or, if "
        "you have less than half your HP, the foe with the most HP left loses "
        f"{_hp(state, data, rare_story.MIRACLE_HITS)}.",
        "Outside a fight, you can get all your HP back or lose an [[injury|Injury]]. The god can also answer "
        "in a small way of its own.",
        f"Then the god asks you to do something, within {data.rewards.oath.request_days} days. If you "
        "refuse or don't do it, you break your [[oath|Oath]].",
        "You need an Oath that you have not broken.",
    ]


# In the story ---------------------------------------------------------------------------------------------
def _frozen_sleep(state: GameState, data: GameData, p: Any) -> Does:
    return "Put one living thing or object into ice. Time stops for it.", [
        "A dying friend doesn't get worse, a poison doesn't work, and a thing stays as it is.",
        "It must be something or someone that doesn't resist. It can't be you.",
        "It stays in the ice until you let it out. That is free.",
        "If something about it had a date, the date moves on by as many days as it was in the ice.",
    ]


def _ride_the_wind(state: GameState, data: GameData, p: Any) -> Does:
    return "Turn into cloud and fly to a place you know.", [
        "It takes 1 hour. The place must be in the region you are in.",
        "Anyone who holds on to you comes too.",
        "Nobody sees you, and nothing happens to you on the way.",
        "It doesn't work in a [[rift|rift]].",
    ]


def _send_your_shadow(state: GameState, data: GameData, p: Any) -> Does:
    hours = rare_story.ERRAND_MINUTES // 60
    return "Send your shadow away to do one thing for you.", [
        "You choose: it follows someone, it listens to someone, or it brings you one small thing.",
        f"It is back after about {hours} hours and tells you what it saw or heard, or gives you the thing.",
        "Until then you have no shadow, and people may notice. Your Shadow skills get "
        f"{adds(rare_story.NO_SHADOW)}.",
    ]


def _move_a_wound(state: GameState, data: GameData, p: Any) -> Does:
    return "Take a wound, sickness or poison out of someone and put it into someone else.", [
        "It can come from you, from someone you know or from your animal.",
        "It can go into you, into someone who likes you and agrees, or into a foe you beat in your last "
        "fight today.",
        "If you take it into yourself, you get an [[injury|Injury]]. A person who takes it is hurt for "
        f"{rare_story.WOUND_DAYS} days.",
        "It never just goes away. Someone always has it.",
    ]


def _perfect_poison(state: GameState, data: GameData, p: Any) -> Does:
    return "Make one poison that nobody can taste, find or trace.", [
        "You choose what it does: sleep, sickness or death.",
        "You also choose the hour it starts to work, from the next hour to "
        f"{rare_story.POISON_HOURS // 24} days from now. Before that, it does nothing.",
        "You still have to get it into someone. The story decides if you can.",
        "You can have one at a time.",
    ]


def _take_a_memory(state: GameState, data: GameData, p: Any) -> Does:
    return "Make one person forget one thing.", [
        "It must be someone you know. It can be a face, a debt, or something you did.",
        "If they liked you more or less because of it, that is undone. If you promised them something, they "
        "no longer expect it.",
        "If they ever learn that you did this, they feel betrayed.",
        "It doesn't work on someone who speaks for a god.",
    ]


def _blood_kin(state: GameState, data: GameData, p: Any) -> Does:
    return "Make one person your kin. Each of you can take damage for the other.", [
        "It must be someone who likes you and agrees.",
        "You always know where they are and how they are.",
        "If you would fall to [[zero_hp|0 HP]], they take half of that damage, however far away they are. If "
        "half would still take you to 0 HP, you take all of it and they take none. They are hurt by this, "
        f"and can't do it again for {rare_story.KIN_HURT_DAYS} days.",
        "If they fight beside you and an attack would take them out of the fight, you take half of its "
        "damage instead and they stay. This doesn't happen if it would bring you to 0 HP.",
        "It ends if they stop liking you, or if you choose someone else.",
    ]


def _one_more_day(state: GameState, data: GameData, p: Any) -> Does:
    return "Bring someone dead back to life until the next dawn.", [
        "They are themselves, and they know that they have only one day.",
        "They live for at least 12 hours. If dawn is sooner than that, they live until the dawn after it.",
        "You can have one person back at a time, and each person only once.",
    ]


def _castle_until_dawn(state: GameState, data: GameData, p: Any) -> Does:
    return "Make a small castle that stands until the next dawn.", [
        "It has walls, a gate, beds and a fire. There is room for you and everyone with you.",
        "Nothing gets in unless you open the gate.",
        "It stands for at least 12 hours. If dawn is sooner than that, it stands until the dawn after it.",
    ]


def _everyone_believes(state: GameState, data: GameData, p: Any) -> Does:
    return "Say one false thing. Everyone in this place believes it until the next dawn.", [
        "They act as if it is true. You don't roll for it.",
        "It lasts at least 12 hours. If dawn is sooner than that, it lasts until the dawn after it.",
        "Then everyone there knows that it was a lie and that you told it. Those you know like you less.",
    ]


def _false_place(state: GameState, data: GameData, p: Any) -> Does:
    return "Make a whole place look like another one until the next dawn.", [
        "It can be a camp, a house, a ship or another place that you can see. You choose what it looks like.",
        "Everyone who comes near sees it that way. You don't roll for it.",
        "Only the look changes. The place sounds, smells and feels as before.",
        "It lasts at least 12 hours. If dawn is sooner than that, it lasts until the dawn after it.",
    ]


def _summon_colossus(state: GameState, data: GameData, p: Any) -> Does:
    return f"Call a creature as tall as a tower for {count(p['minutes'], 'minute')}.", [
        "It does one thing that you ask: it breaks a wall, holds a gate, or carries all of you across.",
        "It always works. You don't roll for it.",
        "It doesn't fight for you, and you can't use this in a fight.",
    ]


def _choose_the_weather(state: GameState, data: GameData, p: Any) -> Does:
    rows = []
    for row in data.weathers.values():
        if row.ground is None:
            rows.append(f"{row.name}: fights outdoors start on plain ground, and all roads are open.")
            continue
        ground = data.grounds[row.ground].name.lower()
        shut = " Nobody can travel on the roads." if row.roads_closed else ""
        rows.append(f"{row.name}: fights outdoors start on [[ground_{row.ground}|{ground}]].{shut}")
    return f"Choose the weather for a whole region, for {count(p['days'], 'day')}.", [
        *rows,
        "People notice the weather, such as farmers and sailors.",
    ]


SAYS: dict[str, Says] = {
    "pocket_embers": _pocket_embers,
    "frozen_sleep": _frozen_sleep,
    "sweep_away": _sweep_away,
    "gathering_storm": _gathering_storm,
    "ride_the_wind": _ride_the_wind,
    "split_the_field": _split_the_field,
    "swing_a_foe": _swing_a_foe,
    "tree_road": _tree_road,
    "turn_into_a_hare": _turn_into_a_hare,
    "stop_anything": _stop_anything,
    "uncover_the_past": _uncover_the_past,
    "one_law": _one_law,
    "send_your_shadow": _send_your_shadow,
    "move_a_wound": _move_a_wound,
    "false_death": _false_death,
    "perfect_poison": _perfect_poison,
    "false_place": _false_place,
    "summon_colossus": _summon_colossus,
    "take_a_memory": _take_a_memory,
    "lead_the_dance": _lead_the_dance,
    "spell_trigger": _spell_trigger,
    "fall_upward": _fall_upward,
    "blood_kin": _blood_kin,
    "borrow_a_body": _borrow_a_body,
    "stop_time": _stop_time,
    "one_more_day": _one_more_day,
    "boundless_mana": _boundless_mana,
    "small_wish": _small_wish,
    "falling_star": _falling_star,
    "kneel": _kneel,
    "everyone_believes": _everyone_believes,
    "castle_until_dawn": _castle_until_dawn,
    "choose_the_weather": _choose_the_weather,
    "bottle_a_foe": _bottle_a_foe,
    "wake_the_giant": _wake_the_giant,
    "call_a_miracle": _call_a_miracle,
    "longest_night": _longest_night,
    "your_later_self": _your_later_self,
}
# What keeps an ability with no count of uses from being used at will.
OWN_LIMIT = {
    "frozen_sleep": "One thing in the ice at a time.",
    "spell_trigger": "One skill prepared at a time.",
    "blood_kin": "One person at a time.",
    "one_more_day": "Once ever for each person.",
    "bottle_a_foe": "One foe at a time.",
}


def limit(skill: RareSkill) -> str:
    """How often it can be used, from its row."""
    found = []
    if skill.per_rest is not None:
        found.append(f"{count(skill.per_rest, 'time')} for each [[full_rest|full rest]]")
    if skill.per_fight is not None:
        found.append(f"{'once' if skill.per_fight == 1 else f'{skill.per_fight} times'} in a fight")
    if skill.every_days is not None:
        days = skill.every_days
        found.append("once a day" if days == 1 else f"once every {days} days")
    if not found:
        return OWN_LIMIT.get(skill.id, f"{skill.limit[0].upper()}{skill.limit[1:]}.")
    said = listed(found)
    return f"{said[0].upper()}{said[1:]}."


def _when(skill: RareSkill) -> str:
    if skill.id == "false_death":  # It ends the fight, so there is no move left to make.
        return "In a fight, before your move, or outside a fight."
    fight = MOVE_COST if skill.takes == "move" else FREE
    if skill.id == "bottle_a_foe" or skill.id == "spell_trigger":
        return OUTSIDE
    return {"fight": fight, "outside": OUTSIDE, "both": f"{fight} Outside a fight too."}[skill.where]


def rare_card(state: GameState, data: GameData, skill_id: str) -> Card | None:
    """The card, or None for an ability whose lines nobody has written."""
    skill = rare.row(data, skill_id)
    if skill is None or skill_id not in SAYS:
        return None
    lead, does = SAYS[skill_id](state, data, skill.params)
    return card(lead, does, facts=[("When", _when(skill)), ("Limit", limit(skill))])


def screen(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The abilities the character knows, each with its card."""
    rows = rare_use.rows(state, data)
    return [
        {
            **row,
            **({"about": made} if (made := rare_card(state, data, row["id"])) else {}),
            **({"spent": said} if (said := spent(row)) else {}),
        }
        for row in rows
    ]


def spent(row: dict[str, Any]) -> str:
    """Why this ability can't be used now, said while the player types its name (MF11.S13)."""
    status = str(row["status"])
    if status == "Not ready":
        return f"{row['name']} is not ready. You choose which ones are after a full rest."
    left = status.removeprefix("Used: ")
    return f"{row['name']} is used up: {left}." if left != status else ""
