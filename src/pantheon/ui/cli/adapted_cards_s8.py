"""The cards of the fourteen Rares of MF7.S8 (D-216), whose rules are in `engine/own/adapted_s8.py`, and the
words of what a player may choose with them in a fight.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pantheon.engine.own import adapted_s8 as rules
from pantheon.engine.own.parts import note
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.cards import MOVE_COST, Card, Fighter, also, card, listed
from pantheon.ui.cli.skill_cards import Use, attack_card, block_card, condition_word, facts_of
from pantheon.world.schemas import GameData

type Lines = Callable[[Use, dict[str, Any]], list[str]]

NOTHING = "Nothing happens"
ALL_OR_NOTHING = {
    "triumph": "All of it",
    "success": "All of it",
    "success_at_cost": NOTHING,
    "failure": NOTHING,
}
SAY = "Your [[roll|roll]] decides if this happens:"
STOPS = "The foe you choose can't attack you this turn."
THROUGH = "If the foe is [[blocking|blocking]], that doesn't protect it."
NO_ROLL = "It always works. You don't roll for it."
BOSS = "[[elite|elite]]"


def _own(use: Use) -> dict[str, Any]:
    """The numbers of the skill's own rule."""
    return next(a.params for a in use.acts if a.kind == "own")


def _turns(n: int) -> str:
    return "2 turns (this turn and next turn)" if n == 2 else f"{n} turns (this turn and the next {n - 1})"


def _attack(lead: str, does: Lines) -> Callable[[Use], Card]:
    """An attack skill that does no damage when it is used: only its rule, on a Triumph or a Success."""
    return lambda use: card(lead, does(use, _own(use)), (SAY, ALL_OR_NOTHING), facts_of(use, MOVE_COST))


def _struck(lead: str, does: Lines) -> Callable[[Use], Card]:
    """An attack skill that does an attack's usual damage, and its rule on a Triumph or a Success."""
    return lambda use: attack_card(use, lead, does(use, _own(use)))


def _block(lead: str, does: Lines) -> Callable[[Use], Card]:
    return lambda use: block_card(use, lead, does(use, _own(use)))


def _breathe_fire(use: Use) -> Card:
    p, hits = _own(use), use.data.combat.attack_hits
    burning = condition_word(use.data, rules.BURNING)
    does = [
        "Roll first. On a Triumph or a Success, you then choose one of these two.",
        f"One foe: the foe you attacked loses {use.takes(hits['success'] + p['hits'])}.",
        f"Every foe: the foe you attacked loses {use.damage(hits['success'])} HP, every other foe loses "
        f"{use.damage(1)} HP even if it is [[blocking|blocking]], and all of them are {burning} for "
        f"{_turns(p['exchanges'])}.",
        "If the foe you attacked is blocking, it loses HP from the attack only on a Triumph.",
    ]
    rolls = {
        "triumph": "You choose, and the foe you attacked loses "
        f"{use.damage(hits['triumph'] - hits['success'])} more HP",
        "success": "You choose",
        "success_at_cost": f"The foe you attacked loses {use.damage(hits['success_at_cost'])} HP, or none if "
        "it is blocking. You don't get to choose",
        "failure": NOTHING,
    }
    say = "Your [[roll|roll]] decides if you get to choose:"
    return card("Attack, see your roll, then choose one foe or all.", does, (say, rolls),
                facts_of(use, MOVE_COST))  # fmt: skip


def _fire(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"You turn into fire for {_turns(p['turns'])}.",
        f"Each foe that attacks you in that time is {condition_word(use.data, rules.BURNING)} that turn. So "
        "is each foe that you hit.",
        "After this turn, and until the fire ends, you can't block.",
        "Nothing can heal you until the fire ends, from this turn on.",
    ]


def _body_of_fire(use: Use) -> Card:
    return also(
        _block("Block, and burn every foe that attacks you.", _fire)(use),
        "Outside a fight, you can be fire for one minute: nothing can hold you or tie you up. You don't roll "
        "for this.",
    )


def _whiteout(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"For {_turns(p['turns'])}, nobody in the fight can see.",
        "Each foe's attack goes at you or at one of the other foes, at random. Each has the same chance.",
        f"A foe that is attacked by mistake loses {use.takes(p['hits'], later=True)}.",
        "If only one foe is left, its attack misses you 1 time in 2.",
        "Your own attacks go at one of the foes, at random, whichever you choose.",
    ]


def _pull(use: Use, p: dict[str, Any]) -> list[str]:
    after = p["turns"] - 1
    return [
        "The foe you choose is pulled under water.",
        f"At the start of each of the next {after} turns, one more foe is pulled under: the one whose attack "
        "would do the most damage.",
        "A foe under water can't attack you, and you can't attack it or hurt it.",
        f"At the end of the last of those {after} turns, they all come up, and each loses "
        f"{use.takes(p['hits'], later=True)}.",
    ]


def _ride(use: Use) -> Card:
    p = _own(use)
    does = [
        f"Every foe that isn't [[blocking|blocking]] loses {use.takes(p['hits'])}.",
        "No attack reaches you this turn.",
        f"{NO_ROLL} You stay in the fight.",
    ]
    return also(
        card("Hit every foe, and take no damage this turn.", does, None, facts_of(use, MOVE_COST)),
        "Outside a fight, you can move at once to a place that you can see. You don't roll for this.",
    )


def _balls(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        STOPS,
        f"{p['balls']} balls of lightning appear.",
        f"At the end of each turn, from this one on, each ball takes {use.takes(p['hits'], later=True)} "
        "from one foe, at random. It works even if that foe is [[blocking|blocking]].",
        f"After that, each ball is gone 1 time in {p['gone']}.",
    ]


def _air(use: Use, p: dict[str, Any]) -> list[str]:
    winded, prone = (condition_word(use.data, c) for c in (rules.WINDED, rules.PRONE))
    return [
        STOPS,
        "The foe can't breathe, and gets worse each turn.",
        f"Next turn, it is {winded}: its attack is weaker.",
        f"The turn after that, it is {prone}: its attack does half damage. At the end of that turn it loses "
        f"{use.takes(p['hits'], later=True)}.",
        "If it attacks on a turn when you lose HP and didn't [[blocking|block]], it can breathe "
        "again and all "
        "of this ends.",
    ]


def _stone(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        STOPS,
        "Each turn, more of the foe turns to stone.",
        "This turn, it can't run away.",
        "Next turn, it can't [[blocking|block]] either.",
        "The turn after that, its attacks also do half damage. At the end of that turn it is a statue. It is "
        "out of the fight, but alive. Life magic can turn it back.",
        f"An {BOSS} foe, or a foe on the last floor of a [[rift|rift]], "
        "never becomes a statue. It can't block and does "
        "half damage for the rest of the fight.",
    ]


def _weapons(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "For the rest of the fight, the weapons of foes who are out of the fight are on your side. So is "
        f"the weapon of each foe that was {condition_word(use.data, rules.DISARMED)} at any time in "
        "the fight.",
        "While you have at least one weapon, the foe you attacked last loses "
        f"{use.takes(p['hits'], later=True)} at the end of each turn. More weapons don't make it more.",
        "Each weapon also stops one attack on you, once.",
        "If no foe is out of the fight or disarmed yet, nothing happens until one is.",
    ]


def _blades(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"For {_turns(p['turns'])}, blades turn in the air around you.",
        f"Each foe that attacks you loses {use.takes(p['hits'], later=True)}, even if you take no damage.",
        "On the turns after this one, this doesn't happen if you block.",
        f"Each time you attack while the blades are there, you lose {use.hp(p['pays'])} HP.",
    ]


def _trees(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The trees fight for you for {_turns(p['turns'])}. Each turn, you choose what they do. This doesn't "
        "use your move for the [[turn|turn]].",
        "Hold: one foe you choose can't attack you this turn.",
        "Protect: the trees stop one attack on you this turn.",
        f"Hit: one foe you choose loses {use.takes(p['hits'], later=True)}.",
        "They can't do the same thing two turns in a row. If you don't choose, they protect you if they can.",
    ]


def _wake_the_trees(use: Use) -> Card:
    made = _block("Block, and get trees that fight for you.", _trees)(use)
    where = "In a fight outdoors, but not in a [[rift|rift]]. It uses your move for this turn."
    return {**made, "facts": [[k, where if k == "When" else v] for k, v in made["facts"]]}


def _cage(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        STOPS,
        f"It is in a cage of thorns for {_turns(p['turns'])}.",
        f"On each of the later turns in which it wants to attack, it waits instead 1 time in "
        f"{p['waits']}, at "
        "random. You see this before you choose your move.",
        f"Each time it does attack from the cage, it loses {use.takes(p['hits'], later=True)}.",
    ]


def _trample(use: Use, p: dict[str, Any]) -> list[str]:
    prone = condition_word(use.data, rules.PRONE)
    turns = "this turn and next turn" if p["exchanges"] == 2 else f"for {p['exchanges']} turns"
    return [
        STOPS,
        f"Every foe that isn't [[blocking|blocking]] loses {use.takes(p['hits'])} and is {prone} {turns}: "
        "its attacks do half damage.",
        "A foe that is blocking loses no HP, but it can't block next turn.",
        "It reaches all foes, whichever you choose.",
    ]


def _shape(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "Choose a creature that you have beaten before. You look like it for the rest of the fight.",
        "Foes of the same kind don't attack you, until you attack one of them.",
        f"If the creature resists an [[affinity|affinity]], foes of that affinity do {p['resists']} % less "
        "damage to you.",
        f"If the creature is weak to an affinity, foes of that affinity do {p['weak']} % more damage to you.",
    ]


def _take_its_shape(use: Use) -> Card:
    hour = _own(use)["minutes"]
    return also(
        _block("Block, and turn into a creature you have beaten.", _shape)(use),
        f"Outside a fight, the shape lasts {hour} minutes, and into a fight that starts in that time. You "
        "don't roll for this.",
    )


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "breathe_fire": _breathe_fire,
    "body_of_fire": _body_of_fire,
    "whiteout": _block("Block, and make every attack go at random.", _whiteout),
    "pull_them_under": _attack("Take one foe after another out of reach, then hurt them all.", _pull),
    "ride_the_lightning": _ride,
    "wandering_lightning": _attack("Get balls of lightning that hit random foes each turn.", _balls),
    "take_the_air": _attack("Weaken one foe over three turns, then make it lose a lot of HP.", _air),
    "turn_to_stone": _struck("Attack one foe, and turn it to stone over three turns.", _stone),
    "arm_the_room": _block("Block, and get the weapons of beaten foes to fight for you.", _weapons),
    "wall_of_blades": _block("Block, and hurt each foe that attacks you.", _blades),
    "wake_the_trees": _wake_the_trees,
    "cage_of_thorns": _struck("Attack one foe, and put it in a cage that hurts it when it attacks.", _cage),
    "trample": _attack("Hit every foe and put them on the ground.", _trample),
    "take_its_shape": _take_its_shape,
}


ANSWERS = {rules.ONE: "One foe", rules.EVERY: "Every foe"}  # What is chosen after a roll.


# What is chosen in a fight ----------------------------------------------------------------------------------


def after_choice(sim: Simulation, choice: str) -> list[str] | None:
    """What a choice made with a move does, in words, with `sim` (a copy) changed so that the rest of the
    card knows of it. None: no words for this choice."""
    state, data = sim.state, sim.rules.data
    fight = state.fight
    assert fight is not None
    if choice in state.creatures:
        known = state.creatures[choice]
        same = [f.name for f in fight.standing if f.creature == choice]
        spared = [f"{listed(same)} can't attack you, until you attack one of its kind."] if same else []
        note(sim, rules.SHAPE, choice)
        return [f"You become {known.name}.", *spared, *_worse(state, data, choice)]
    does, _, at = choice.partition(" ")
    foe = next((f for f in fight.reachable if f.id == at), None)
    if does == rules.GUARD:
        return ["The trees stop one attack on you this turn."]
    if foe is None or does not in (rules.HIT, rules.HOLD):
        return None
    if does == rules.HIT:
        row = data.effect_of("own_mf7_wake_the_trees")
        assert row is not None
        use = Fighter(state, data)  # The trees are no roll of the character's.
        return [f"The trees take {use.takes(int(str(row.params['hits'])))} from {foe.name}."]
    note(sim, rules.HELD_BACK, fight.exchange, foe)
    return [f"The trees hold {foe.name}: it can't attack you this turn."]


def _worse(state: GameState, data: GameData, shape: str) -> list[str]:
    """Which foes here the shape helps against, and which it doesn't."""
    fight, row = state.fight, data.effect_of("own_mf7_take_its_shape")
    known = data.elements.affinities.get(state.creatures[shape].affinity or "") if data.elements else None
    if known is None or fight is None or row is None:
        return []
    others = [f for f in fight.standing if f.creature != shape]
    less = [f.name for f in others if f.affinity in known.resists]
    more = [f.name for f in others if f.affinity in known.weak_to and f.affinity not in known.resists]
    return [
        *([f"Attacks from {listed(less)} do {row.params['resists']} % less damage."] if less else []),
        *([f"Attacks from {listed(more)} do {row.params['weak']} % more damage."] if more else []),
    ]


def snowed(state: GameState) -> list[str]:
    """What Whiteout changes about every move while it lasts: nobody knows who is attacked."""
    if state.fight is None or not rules.snowing(state):
        return []
    if len(state.fight.reachable) < 2:
        return ["Nobody can see in the snow: the foe's attack misses you 1 time in 2."]
    return ["Nobody can see in the snow: each foe's attack goes at you or at another foe, at random."]
