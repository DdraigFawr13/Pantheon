"""What each affinity path does, for the player (D-211 S3, docs/specs/ability-text.md): one row for each path
`world/data/own_things.yaml`, by its id.

The same lines are the path's own card and the meaning of its name where another card marks it
(`[[path_<id>|...]]`). Every number is read from the path's row, its count and the character's state. The
rules are in `engine/own/`; when one changes, its lines here change too.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pantheon.engine import own_paths
from pantheon.engine.own import light
from pantheon.engine.own.parts import LOCK
from pantheon.engine.state import GameState
from pantheon.ui.cli import new_cards
from pantheon.ui.cli.cards import Card, Sized, adds, adds_with, blow_hp, card, count, hp, listed
from pantheon.world.schemas import GameData, OwnThing

HIT = "[[good_hit|good hit]]"
FIRST = "the first foe on the list that is still in the fight"
# The rule against stopping one foe again and again (`parts.can_stop`).
NO_LOCK = f"This can't stop a foe from attacking if something else stopped it in the last {LOCK} turns."


@dataclass(frozen=True)
class Of(Sized):
    """A path in this character's hands."""

    state: GameState
    data: GameData
    row: OwnThing

    def __getitem__(self, key: str) -> int:
        return self.row.params[key]

    @property
    def most(self) -> int:
        return self.data.counts[self.row.stock or ""].max

    def hp(self, percent: int) -> int:
        return hp(self.state, percent)

    def less(self, amount: int) -> str:
        return f"about {blow_hp(self.state, self.data, amount)} HP less damage"

    def effect(self, effect_id: str, key: str) -> int:
        return next(int(str(e.params[key])) for e in self.data.effects if e.id == effect_id)

    def skill(self, skill_id: str) -> str:
        return next(s.name for s in self.data.skills if s.id == skill_id)


type Says = Callable[[Of], list[str]]


def _colours(p: Of) -> list[str]:
    """What each affinity's colour does, those that do the same together."""
    label = p.data.affinities.label
    by: dict[tuple[str, int], list[str]] = {}
    for affinity, (condition, turns) in light.LEAVES.items():
        by.setdefault((condition, turns), []).append(label(affinity))
    said = [
        f"{listed(names)}: [[{c}|{c.capitalize()}]] {'this turn' if n == 1 else 'this turn and next turn'}"
        for (c, n), names in by.items()
    ]
    return [f"What the foe gets after each affinity: {'; '.join(said)}."]


PATHS: dict[str, Says] = {
    "momentum": lambda p: [
        f"Each turn you attack or use a [[move_skill|Move skill]], you get {p['gain']} momentum at the end "
        f"of the turn. It doesn't matter what you roll. You can have {p.most} at most.",
        f"For each momentum you have, attacks do {p['soften']} % less damage to you.",
        "If you block, or do anything else that isn't an attack or a Move skill, you lose all of it.",
        f"Each turn an attack takes HP from you, you lose {p['drop']}.",
    ],
    "carried_marks": lambda p: [
        "When a [[condition|condition]] on a foe ends, or a foe that has one falls, you catch the condition "
        "and carry it.",
        f"You carry what you catch until you use {p.skill('wind_drop')} or the fight ends. That skill puts "
        "all of it on one foe.",
    ],
    "hidden": lambda p: [
        "When you use a Shadow skill that blocks or moves you, you are Hidden from next turn.",
        f"While you are Hidden, each attack does {p.less(p['defence'])} to you.",
        f"Your next {HIT} while you are Hidden makes the foe lose {p.more(p['hits'])}. Then you "
        "are no longer Hidden. If the foe falls from it, you stay Hidden.",
    ],
    "shadow_self": lambda p: [
        f"Once you use {p.skill('wake_your_shadow')} in a fight, your shadow does what you did the turn "
        "before, for the rest of the fight.",
        f"If you had a {HIT} last turn, {FIRST} loses {p.takes(p['hits'])} at the end of this turn.",
        f"If you blocked last turn instead, attacks do {p['block']} % less damage to you this turn, whatever "
        "you do.",
    ],
    "charge": lambda p: [
        f"Each {HIT} with a Storm skill gives you {count(p['gain'], 'charge')}. You can have {p.most} at "
        "most.",
        f"Each turn you block, you lose {p['drop']}.",
        f"If you have {p.most} charges, your next {HIT} with a Storm skill uses them all. The foe loses "
        f"{p.more(p['hits'])}, and every other foe loses {p.takes(p['others'])}. "
        f"{p.skill('discharge_all')} uses charges in its own way instead.",
    ],
    "thunder": lambda p: [
        f"A {HIT} with a Storm skill brings thunder at the end of the next turn.",
        "The thunder makes the foe you hit [[held|Held]] on the turn after that. For example, you hit it on "
        "turn 1, the thunder comes at the end of turn 2, and the foe is Held on turn 3.",
        f"If you also have a {HIT} with a Storm skill on the turn the thunder comes, no foe is Held. Every "
        f"foe loses {p.takes(p['clap'])} instead.",
        NO_LOCK,
    ],
    "cold": lambda p: [
        f"Each {HIT} with a Frost skill puts {p['gain']} cold on the foe, up to {p['most']}. It stays for "
        "the fight.",
        f"For each cold on a foe, its attacks do {p.less(p['cut'])} to you.",
        f"At {p['most']} cold the foe is Frozen: it is [[held|Held]] this turn and next turn, and the cold "
        f"on it is gone. Your next {HIT} on it in that time, with any attack, makes it lose "
        f"{p.more(p['hits'])} and ends the freeze.",
        f"{NO_LOCK} Such a foe keeps its {p['most']} cold. Once those turns have passed, it "
        "freezes by itself at the end of a turn, and is Held on the next turn.",
    ],
    "on_ice": lambda p: [
        f"Each {HIT} with a Frost skill makes every [[condition|condition]] the foe already had last "
        f"{p['longer']} turns longer, up to {p['most']} turns. It doesn't matter what caused the condition.",
        "This doesn't work on a condition that stops the foe from attacking, such as [[held|Held]].",
    ],
    "seed": lambda p: [
        f"{p.skill('plant_a_seed')} gives you a seed of size 1. You have one seed at a time, for the fight.",
        "At the end of each turn in which you use a Growth skill, its size doubles: 2, then 4, then "
        f"{p.most} at most. It doesn't matter what you roll.",
        f"It doesn't grow on the turn you plant it. {p.skill('harvest_growth')} doesn't make it grow: that "
        "skill uses it up.",
    ],
    "vine": lambda p: [
        f"{p.skill('feeding_vine')} puts a vine on a foe. You have one vine at a time, for the fight.",
        f"At the end of each turn, you heal {p.hp(p['heal'])} HP and the vine gets 1 strength, up to "
        f"{p['most']}. Only {p.skill('strangle')} uses that strength: it makes the foe lose more HP.",
        f"The attacks of the foe with the vine do {p.less(p['cut'])} to you.",
        f"When that foe falls, the vine moves to {FIRST}, with the strength it had.",
    ],
    "tide": lambda p: [
        f"You have {p.most} water in each fight. Each one is either with you or with the foes. At the start, "
        "all of it is with you.",
        f"For each water with you, each attack does {p.less(p['defence'])} to you.",
        "Water with the foes helps you hit them. Your attacks get "
        f"{adds_with(p['attack'], p.most, 'water')}.",
        f"Each turn you have a {HIT} with a Water skill, 1 water goes to the foes at the end of the turn. "
        "Each turn you block, 1 comes back.",
        f"{p.skill('floodmark')} sends all of it to the foes, also what it didn't need to beat the foe.",
    ],
    "fire": lambda p: [
        f"Each turn you have a {HIT} with a Flame skill, you get {p['gain']} heat at the end of the turn. "
        f"You can have {p.most} at most.",
        f"Each turn without one, you lose {p['shrink']}, unless you use {p.skill('bank_the_fire')}.",
        f"At the end of each turn in which you have {p.most} heat, every foe loses {p.takes(p['hits'])} "
        f"and you lose {p.hp(p['burn'])} HP, but never your last HP.",
        f"{p.skill('vent')} and {p.skill('heat_burst')} use up all your heat.",
    ],
    "embers": lambda p: [
        f"Each {HIT} with a Flame skill puts 1 ember in the foe, up to {p['most']}.",
        f"Embers do nothing until you use {p.skill('wake_the_embers')}. Then each foe loses {p.takes(1)} "
        "for each ember in it, and the embers are gone.",
        f"When a foe falls, its embers go to {FIRST}. Embers you have used don't.",
    ],
    "metal": lambda p: [
        f"Each turn you have a {HIT} with any attack, or block while a foe attacks you, you get {p['gain']} "
        f"metal at the end of the turn. You can have {p.most} at most.",
        f"{p.skill('forge_blade')} turns all your metal into surer attacks. {p.skill('forge_armour')} "
        "turns it into less damage to you. Both last for the rest of the fight.",
        f"All you make in a fight comes to {adds(p['most'])} for your attacks, and {p.less(p['most'])} "
        "from each attack, at most.",
    ],
    "magnet": lambda p: [
        f"Each {HIT} with an Iron skill makes the foe magnetised for the rest of the fight.",
        f"That does nothing by itself. {p.skill('pull_in')} and {p.skill('push_away')} work on magnetised "
        "foes.",
    ],
    "rooted": lambda p: [
        f"The game counts how many turns in a row you block, up to {p['most']}. Any other turn sets the "
        "count back to 0.",
        f"{p.skill('waiting_strike')} makes a foe lose {p.more(1)} for each turn in the count.",
    ],
    "frenzy": lambda p: [
        f"Each {HIT}, with any attack, gives you {p['gain']} frenzy. You can have {p.most} at most.",
        f"Your attacks get {adds_with(p['attack'], p.most, 'frenzy')}.",
        "If you don't attack on a turn, you lose all of it.",
    ],
    "hunger": lambda p: [
        f"{p.skill('devour')} lets you eat a foe that fell. {p.skill('savage_bite')} eats the foe if it "
        "falls from the bite. Each foe you eat is a meal.",
        f"Your attacks get {adds_with(p['attack'], p['most'], 'meal')} or more. This lasts until "
        "you take a [[full_rest|full rest]].",
        f"If you know {p.skill('devour')} and win a fight with a fallen foe you haven't eaten, you eat one "
        "then.",
        "You can't eat a foe that your companion beat or that gave in.",
    ],
    "beat": lambda p: [
        "There are three kinds of turn: you attack, you block, or you do anything else.",
        f"Each turn of a different kind from your last turn heals you {p.hp(p['heal'])} HP and gives you 1 "
        f"heartbeat. You can have {p.most} at most.",
        "A turn of the same kind as your last turn makes you lose all your heartbeats.",
    ],
    "overflow": lambda p: [
        "When one of your skills would heal you past your [[full_hp|full HP]], you get 1 extra life at the "
        f"end of the turn. You can have {p.most} at most.",
        f"For each extra life you have, each attack does {p.less(p['defence'])} to you.",
    ],
    "weak_spot": lambda p: [
        f"A {HIT} with a Light skill shows you the foe's weak spot.",
        f"Your next {HIT} on that foe, with any attack, makes it lose {p.more(p['hits'])}. The "
        "weak spot is then gone. That attack doesn't show a new one, even with a Light skill.",
    ],
    "colours": lambda p: [
        "This works when you use a Light attack and the last skill you used was of another affinity.",
        f"If it is a {HIT}, the foe loses {p.more(p['hits'])} and gets a [[condition|condition]].",
        *_colours(p),
        f"After a Life skill, you heal {p.hp(p['heal'])} HP instead.",
    ],
    "thought": lambda p: [
        f"{p.skill('plant_thought')} puts a thought in a foe. A foe can have one at a time.",
        f"It works at the end of the second turn after that: the foe loses {p.takes(p['hits'])} and is "
        "[[held|Held]] on the next turn. For example, you plant it on turn 1, the foe loses the HP at the "
        "end of turn 3, and is Held on turn 4.",
        NO_LOCK,
    ],
    "foretold": lambda p: [
        f"With {p.skill('predict_a_blow')} or {p.skill('predict_a_guard')}, you say what a foe will do next "
        "turn.",
        f"If you are right, that move does nothing, and your next {HIT} makes the foe you hit lose "
        f"{p.more(p['hits'])}.",
        "If you are wrong, nothing happens.",
    ],
    "breath": lambda p: [
        f"You get {count(p['fell'], 'breath')} each time a foe falls.",
        f"You also get {p['withered']} at the end of each turn in which a foe is [[withered|Withered]]. More "
        "than one such foe still gives you the same.",
        f"You can have {p.most} at most. {p.skill('inhale')} uses them to heal you, and {p.skill('exhale')} "
        "uses them to make a foe lose HP.",
    ],
    "hour": lambda p: [
        f"{p.skill('set_the_hour')} sets a time on a foe: the end of the turn "
        f"{p.effect('own_set_the_hour', 'turns') - 1} turns later. When the time comes, the foe "
        f"loses {p.takes(p['toll'])}.",
        f"Each {HIT} on that foe, with any attack, brings the time {count(p['closer'], 'turn')} closer. The "
        "soonest it can come is the end of that turn.",
    ],
    "debt": lambda p: [
        f"{p.skill('blood_debt')} takes HP from you and makes your attacks surer. The game remembers how "
        "much HP you paid.",
        f"{p.skill('collect_debt')} gives you back all or half of that HP.",
        "If the fight ends first, you don't get it back.",
    ],
    "edge_of_death": lambda p: [
        f"This works while you have less than {p['under']} % of your [[full_hp|full HP]].",
        f"Your attacks get {adds(p['attack'])} to hit.",
        f"Each {HIT} with a Blood skill makes the foe lose {p.more(p['hits'])}.",
    ],
    "knot": lambda p: [
        "Some Binding skills tie a foe to you or to another foe. When one end of a tie is hurt, the other "
        f"end loses {p.takes(1)}.",
        f"Each turn a foe loses HP because of a tie, your knot gets {p['gain']} tighter, up to {p.most}.",
        f"For each time it got tighter, the attacks of tied foes do {p.less(p['cut'])} to you.",
        "When no tied foe is left in the fight, the knot goes back to 0.",
    ],
    "oath": lambda p: [
        f"{p.skill('swear_an_oath')} makes you promise to follow one rule for the rest of the fight.",
        "The game counts the turns in which you kept to the rule, with the turn you swear, up to "
        f"{p.most}. Your attacks get {adds_with(p['attack'], p.most, 'turn')}. For each turn, each attack "
        f"does {p.less(p['defence'])} to you.",
        f"If you break the rule, you lose all of that and {p.hp(p['broken'])} HP, but never your last HP.",
    ],
    "verse": lambda p: [
        f"Each turn you use a Song skill that isn't the last Song skill you used, you get "
        f"{count(p['gain'], 'verse')} at the end of the turn. It doesn't matter what you roll. You can have "
        f"{p.most} at most.",
        f"{p.skill('pick_a_verse')} always gives you 1.",
        f"{p.skill('bring_it_home')} and {p.skill('resounding_chorus')} give you none. They use verses up.",
    ],
    "note": lambda p: [
        f"{p.skill('hold_the_note')} starts a note.",
        f"At the end of each turn in which you use no skill, the note gets {p['gain']} bigger, up to "
        f"{p.most}. You can attack, block or do anything else, but without a skill.",
        f"For each time it got bigger, your attacks get {adds(p['attack'])} to hit, and you heal "
        f"{p.hp(p['heal'])} HP at the end of each turn.",
        "The note ends when you use any skill.",
    ],
    "wishes": lambda p: [
        f"{p.skill('spirit_circle')} calls three spirits for the rest of the fight. From next turn, one of "
        "them at a time asks you for something. It waits until you do it, helps you, and then the next one "
        "asks.",
        f"The Soldier asks you to attack. When you do, {FIRST} loses {p.takes(p['hits'])} at the end of "
        "the turn.",
        f"The Aunt asks you to block. When you do, attacks do {p['block']} % less damage to you that turn, "
        "on top of what you block.",
        "The Midwife asks you to use no skill for a turn. When you do, you heal "
        f"{p.hp(p['heal'])} HP at the end of it.",
    ],
    "out_of_body": lambda p: [
        f"{p.skill('leave_your_body')} makes your spirit step out of your body, from next turn.",
        f"While it is out, each {HIT}, with any attack, makes the foe lose {p.more(p['hits'])}, "
        "and [[blocking|blocking]] doesn't protect a foe from you.",
        "It goes back into your body when you block.",
    ],
    "portal": lambda p: [
        f"{p.skill('open_a_portal')} opens a portal. You can have {p.most} open at most.",
        "From next turn, each portal takes one attack that would hurt you. The attack does no damage to you, "
        f"and the foe that made it loses {p.takes(p['hits'])} at the end of the turn. The portal is "
        "then gone.",
    ],
    "far": lambda p: [
        f"{p.skill('push_far')} sends a foe far away for this turn and next turn. Only one foe can be far "
        "away at a time.",
        "A foe that is far away can't attack you, and you can't attack it.",
        f"{p.skill('pull_near')} still reaches it and brings it back sooner.",
    ],
}

# What each path is for, in one line.
LEADS: dict[str, str] = {
    "momentum": "Take less damage while you keep attacking or moving.",
    "carried_marks": "Collect the conditions that end on foes, and put them on another foe.",
    "hidden": "Hide with Shadow skills, take less damage, then hit harder once.",
    "shadow_self": "Your shadow repeats what you did the turn before.",
    "charge": "Collect charges with Storm attacks, then use them all to hit every foe.",
    "thunder": "Storm attacks stop a foe from attacking 2 turns later, or hit every foe.",
    "cold": "Freeze a foe with Frost attacks, then hit it harder.",
    "on_ice": "Frost attacks make the conditions on a foe last longer.",
    "seed": "Plant a seed, let it double, then use it for damage and healing.",
    "vine": "Put a vine on a foe. It heals you and weakens the foe's attacks.",
    "tide": "Move water between you, to take less damage, and the foes, to attack more surely.",
    "fire": "Collect heat with Flame attacks. With enough of it, every foe is hurt, and so are you.",
    "embers": "Put embers in foes with Flame attacks, then make them all hurt at once.",
    "metal": "Collect metal as you fight, then use it to attack more surely or take less damage.",
    "magnet": "Make foes magnetised with Iron attacks, then pull them in or push them away.",
    "rooted": "Block for a few turns in a row, then hit harder.",
    "frenzy": "Attack every turn, and your attacks get surer.",
    "hunger": "Eat fallen foes to make your attacks surer.",
    "beat": "Do a different kind of thing each turn, and you heal.",
    "overflow": "Keep the healing you don't need, and take less damage.",
    "weak_spot": "Light attacks show a weak spot, and your next attack there does more damage.",
    "colours": "Use a Light attack right after a skill of another affinity, and it does more.",
    "thought": "Put a thought in a foe. It hurts and stops the foe 2 turns later.",
    "foretold": "Guess what a foe will do next. If you are right, it fails.",
    "breath": "Get breaths when foes fall or are Withered. Use them to heal or to hit.",
    "hour": "Set a time on a foe. When it comes, the foe loses a lot of HP.",
    "debt": "Pay HP to attack more surely, then get the HP back.",
    "edge_of_death": "Attack better while you have less than half your HP.",
    "knot": "Tie foes, and their attacks get weaker each time a tie hurts one.",
    "oath": "Promise to follow a rule in a fight, and get stronger each turn you do.",
    "verse": "Use a different Song skill each turn to collect verses, then use them all.",
    "note": "Stop using skills for a while: you heal, and your attacks get surer.",
    "wishes": "Three spirits ask you for things. Each helps you when you do what it asks.",
    "out_of_body": "Leave your body to hit harder, until you block.",
    "portal": "Open portals that turn attacks back on the foes.",
    "far": "Send one foe away for a short while, or bring it back.",
}

# What both paths of an affinity do together, by the affinity.
BOTH: dict[str, Callable[[Of], str]] = {
    "wind": lambda p: (
        f"When you have {p.data.counts['momentum'].max} momentum, {p.skill('wind_drop')} puts "
        "the conditions you carry on every foe."
    ),
    "shadow": lambda p: "You stay Hidden when your shadow makes a foe lose HP.",
    "storm": lambda p: (
        "On the turn after you use up all your charges for more damage, the thunder always makes "
        f"every foe lose {p.damage(1)} HP."
    ),
    "frost": lambda p: (
        f"A foe that freezes while {p.skill('keep_on_ice')} lasts stays Frozen for "
        f"{p['hold']} turns, counting this turn, unless a good hit ends it."
    ),
    "growth": lambda p: "While your vine is on a foe, your seed doubles every turn, whatever you do.",
    "flame": lambda p: (
        f"Each time your 3 heat hurts every foe, each foe also loses {p.damage(1)} HP for each ember in it. "
        "Those embers are then gone."
    ),
    "iron": lambda p: (
        f"If you use {p.skill('pull_in')} on a foe that was already magnetised, you get 2 metal "
        "that turn instead of 1."
    ),
    "beast": lambda p: f"You keep your frenzy on a turn in which you use {p.skill('devour')}.",
    "life": lambda p: "While you are at full HP, each heartbeat you get also gives you 1 extra life.",
    "light": lambda p: (
        "When a good hit uses a weak spot, every foe gets the condition of the last other "
        "affinity whose skill you used."
    ),
    "mind": lambda p: (
        "When you are right about what a foe will do, a thought in that foe works at the end of "
        "that same turn."
    ),
    "death": lambda p: "A foe that falls because its time came gives you 3 breaths instead of 1.",
    "blood": lambda p: (
        f"While you have less than half your HP, {p.skill('collect_debt')} always gives you "
        "back all the HP you paid."
    ),
    "binding": lambda p: "Each turn you keep to your rule while a foe is tied, your knot gets 1 tighter.",
    "song": lambda p: "Each turn your note gets bigger, you also get 1 verse.",
    "spirit": lambda p: (
        "While your spirit is out of your body, an attack counts as what the spirit asks for, "
        "whatever that is."
    ),
    "space": lambda p: (
        "While you have a portal open, you can attack a foe that is far away. It still can't attack you."
    ),
}

for _words in new_cards.ALL:  # MF15 (D-247).
    PATHS.update(_words.paths)
    LEADS.update(_words.leads)
    BOTH.update(_words.both)


def lines(state: GameState, data: GameData, row: OwnThing) -> list[str]:
    return PATHS[row.id](Of(state, data, row))


def path_card(state: GameState, data: GameData, row: OwnThing) -> Card:
    names = [s.name for s in data.skills if s.id in row.skills]
    also = [s.name for s in data.skills if s.id in row.older]
    needs = [n for n in names if n not in also]
    facts = [("Skills", f"You can use {listed(needs)} only while you carry this path.")] if needs else []
    if also:
        facts.append(("Also", f"You can use {listed(also)} with this path or without it."))
    return card(LEADS[row.id], lines(state, data, row), None, facts)


def both(state: GameState, data: GameData, affinity: str) -> str:
    """What the two paths of this affinity do together, when both are carried."""
    rows = [t for t in data.own_things if t.affinity == affinity]
    row = next((t for t in rows if t.meets), rows[0])
    return BOTH[affinity](Of(state, data, row))


def screen(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The page's Paths card (`own_paths.screen`) with each path's card and what two do together."""
    made = own_paths.screen(state, data)
    if made is None:
        return None
    rows = {t.id: t for t in data.own_things}
    for path in made["list"]:
        path["does"] = LEADS[path["id"]]
        path["about"] = path_card(state, data, rows[path["id"]])
    for pair in made["both"]:
        pair["gives"] = both(state, data, rows[pair["ids"][0]].affinity)
    return made
