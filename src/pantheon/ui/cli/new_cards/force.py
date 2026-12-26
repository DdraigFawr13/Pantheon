"""What the cards say of Force (MF15.S2, D-247), to the standard of docs/specs/ability-text.md.

The rules are in `engine/own/force.py`; every number comes from `world/data/affinities/force.yaml`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from pantheon.ui.cli.new_cards.parts import Words

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.engine.state import Foe, GameState
    from pantheon.engine.timeline import Simulation
    from pantheon.ui.cli.cards import Card
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use

STORED = "[[count_force|stored force]]"
ALWAYS = "It always works. You don't roll for it."
GOOD = "[[good_hit|good hit]]"
IF_BLOCKED = "If the foe is [[blocking|blocking]], it loses HP, and the rest happens, only on a Triumph."
RIDDEN = "If you go [[path_recoil|all out]] next turn, attacks on you do their usual damage."
UNLESS_BLOCKED = " HP, or none if it is blocking. Nothing else"  # A cost loses its hit to a block.
ANYWAY = "This works even if the foe is [[blocking|blocking]]."


def _numbers(use: Use) -> dict[str, Any]:
    return next(a.params for a in use.acts if a.kind == "own")


def _prone(use: Use, turns: int) -> str:
    from pantheon.ui.cli.skill_cards import condition_word, span

    return f"{condition_word(use.data, 'prone')} {span(use.longer(turns))}"


# Whole cards ------------------------------------------------------------------------------------------------

type _Lines = Callable[[Use, dict[str, Any]], list[str]]


def _attack(lead: str, does: _Lines) -> Callable[[Use], Card]:
    def made(use: Use) -> Card:
        from pantheon.ui.cli.skill_cards import attack_card

        return attack_card(use, lead, does(use, _numbers(use)))

    return made


def _block(lead: str, does: _Lines) -> Callable[[Use], Card]:
    def made(use: Use) -> Card:
        from pantheon.ui.cli.skill_cards import block_card

        return block_card(use, lead, does(use, _numbers(use)))

    return made


def _force_bolt(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "You also push the foe. If another foe is about to attack you, you choose where, after you see "
        "your roll.",
        f"Into the other foe: that one's attack does {p['cut']} % less damage this turn.",
        f"Off balance: the attack of the foe you hit does {p['less']} % less damage next turn. This is what "
        "happens if no other foe is about to attack.",
        "The push works even if the foe is [[blocking|blocking]]. The foe then loses HP only on a Triumph.",
    ]


def _soften(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"You also get a cushion. It takes {p['cut']} % of the damage in the first turn in which attacks get "
        "past your block or your shell. That can be this turn or a later one. Then it is gone.",
        f"Once it is gone, your next {GOOD} makes the foe lose {use.more(p['hits'])}.",
        "You can have one cushion at a time.",
    ]


def _flooring_punch(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK
    from pantheon.ui.cli.skill_cards import condition_word, span

    held = f"{condition_word(use.data, 'held')} {span(use.longer(p['exchanges']))}"
    return [
        f"If the foe is about to attack you, it is {_prone(use, p['exchanges'])}.",
        f"If it is about to make a [[heavy|heavy attack]], it is also {held}. {NO_LOCK}",
    ]


def _throw_back(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word

    return [
        f"The first foe that attacks you this turn is {condition_word(use.data, 'prone')} next turn. It "
        "doesn't matter if its attack does damage.",
    ]


def _press_down(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word, span

    prone = condition_word(use.data, "prone")
    return [
        f"The foe is heavy {span(p['exchanges'])}. The first time it becomes {prone} in that time, it loses "
        f"{use.takes(p['hits'], later=True)}. Then it is no longer heavy.",
        "It doesn't matter what makes it Prone, or if it was Prone already.",
        IF_BLOCKED,
    ]


def _battering_ram(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import attack_card

    hits = use.more(_numbers(use)["hits"])
    line = f"If the foe is [[blocking|blocking]], that doesn't protect it, and it loses {hits}."
    made = attack_card(use, "Attack, best against a foe that blocks.", [line])
    rows = [[k, said.replace(" HP. Nothing else", UNLESS_BLOCKED)] for k, said in made["rolls"]["rows"]]
    return {**made, "rolls": {**made["rolls"], "rows": rows}}


def _crushing_grip(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK

    return [
        "The foe is in your grip. On each turn after this one, choose one of these two. It doesn't use your "
        "move for the turn.",
        f"Hold on: you pay {p['mana']} mana, and the foe can't attack you this turn. You can do this "
        f"{p['exchanges']} times. {NO_LOCK} Your own hold of last turn doesn't count.",
        f"Crush: the foe loses {use.takes(p['hits'], later=True)} at the end of the turn, and is out of "
        "your grip.",
        "If you choose neither, the grip ends.",
        IF_BLOCKED,
    ]


def _dodge(lead: str, then: Callable[[Use], str]) -> Callable[[Use], Card]:
    """A move that keeps the character in the fight and out of reach for this turn."""

    def made(use: Use) -> Card:
        from pantheon.ui.cli.cards import MOVE_COST, card
        from pantheon.ui.cli.skill_cards import facts_of

        does = ["No attack reaches you this turn.", then(use), f"{ALWAYS} You stay in the fight."]
        return card(lead, does, None, facts_of(use, MOVE_COST))

    return made


def _burst_forward(use: Use) -> str:
    return f"Your next {GOOD} in this fight makes the foe lose {use.more(_numbers(use)['hits'])}."


def _give_it_all_back(use: Use) -> Card:
    from pantheon.ui.cli.adapted_cards_s6 import no_hit

    p = _numbers(use)
    return no_hit(use, "Make a foe lose as much HP as you lost.", [
        "The foe loses as much HP as foes' attacks took from you in the last 2 turns. This turn doesn't "
        f"count. It is {use.damage(p['hits'])} HP at most.",
        ANYWAY,
        "You can't use it if no attack took HP from you in those turns.",
        "It is used up for this fight whatever you roll.",
    ])  # fmt: skip


def _hold_still(use: Use) -> Card:
    from pantheon.ui.cli.cards import MOVE_COST, card
    from pantheon.ui.cli.skill_cards import facts_of, span

    long = span(_numbers(use)["turns"])
    does = [
        f"No foe can attack you {long}.",
        "You can't attack either in that time. You can still block, heal or use other skills that are not "
        "attacks.",
        ALWAYS,
    ]
    return card("Stop every attack for a short time, yours too.", does, None, facts_of(use, MOVE_COST))


def _boulder(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"One other foe also loses {use.takes(p['hits'])}, even if it is [[blocking|blocking]].",
        "If the foe you choose is blocking, it loses HP only on a Triumph. The other foe still loses HP.",
    ]


def _healing(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import block_card

    made = block_card(use, "Block, and heal for each attack on you.")
    heal = use.hp(_numbers(use)["heal"])
    return {
        **made,
        "does": [f"You heal {heal} HP for each attack on you this turn, unless you roll a Failure."],
    }


def _thunder_punch(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"If any foe attacked you last turn, the foe you choose loses {use.more(p['hits'])}. It doesn't "
        "matter if that attack did damage.",
        "If the foe is [[blocking|blocking]], it loses HP only on a Triumph.",
    ]


def _blow_away(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"After this turn, the next attack of each foe does {p['cut']} % less damage. It doesn't matter how "
        "long the foe waits with it.",
    ]


# The paths and their skills ---------------------------------------------------------------------------------


def _stored(p: Of) -> list[str]:
    each, turns = p.effect("own_force_wall", "each"), p.effect("own_force_wall", "turns")
    return [
        "You store force when foes attack you. If you [[block|block]], you get 1 stored force for each "
        f"attack on you that turn. If you don't, you get {p['gain']} on a turn with at least one attack.",
        f"You can have {p.most} at most. You keep it until you use it or the fight ends.",
        f"{p.skill('release_force')} makes a foe lose more HP for each stored force. "
        f"{p.skill('force_wall')} makes attacks do {each} % less damage for each, for {turns} turns. "
        f"{p.skill('shockwave')} hurts every foe.",
    ]


def _recoil(p: Of) -> list[str]:
    return [
        "When you attack with a Force skill, you can choose to go all out.",
        f"The foe then loses {p.more(p['hits'])} on a {GOOD}.",
        f"All attacks on you do {p['cost'] // 100} times the damage that turn, whatever you roll. You see "
        "what each foe is about to do before you choose.",
    ]


def _wall(use: Use, a: Active) -> list[str]:
    return [
        f"This uses up all your {STORED}. You can't use it without any.",
        f"In the next {a.params['turns']} turns, attacks do {a.params['each']} % less damage to you for each "
        "stored force you used. This turn, only the block protects you.",
        "A new wall replaces the old one.",
    ]


def _wave(use: Use, a: Active) -> list[str]:
    row = next(t for t in use.data.own_things if t.id == "stored_force")
    least, falls = row.params["wave"], row.params["falls"]
    return [
        f"Every other foe loses {use.takes(int(a.params['others']))}, even if it is [[blocking|blocking]].",
        f"This uses up all your {STORED}. You need at least {least} to use it.",
        f"If you had {falls}, every other foe is also {_prone(use, int(a.params['exchanges']))}.",
    ]


def _ride(use: Use, a: Active) -> list[str]:
    return [
        "No attack reaches you this turn.",
        RIDDEN,
    ]


def _full_swing(use: Use, a: Active) -> list[str]:
    return [
        f"On top of that, the foe loses {use.more(int(a.params['hits']))}.",
        "All attacks on you do double damage this turn and next turn, whatever you roll.",
    ]


# What is chosen with a move ---------------------------------------------------------------------------------


def _chosen(sim: Simulation, choice: str) -> Sequence[str] | None:
    """What an order does, with the fight's copy changed so that the rest of the card knows of it."""
    from pantheon.engine.own import force as rules
    from pantheon.engine.own.parts import met, note
    from pantheon.ui.cli.cards import Fighter

    state, data, fight = sim.state, sim.rules.data, sim.state.fight
    assert fight is not None
    if choice == rules.ALL_OUT:
        row = next(t for t in data.own_things if t.id == "recoil")
        note(sim, rules.OUT, fight.exchange)
        if fight.own.get(rules.RIDE) == fight.exchange - 1:
            return ["You go all out. Attacks on you do their usual damage, thanks to Ride the Recoil."]
        note(sim, rules.OPEN, max(fight.own.get(rules.OPEN, 0), fight.exchange))
        more = ["You also store 1 force."] if met(state, data, "force") else []
        return [
            f"You go all out: attacks on you do {row.params['cost'] // 100} times the damage this turn.",
            *more,
        ]
    held = next((f for f in fight.standing if f.own.get(rules.GRIP, fight.exchange) < fight.exchange), None)
    row_ = data.effect_of("own_crushing_grip")
    if held is None or row_ is None or choice not in (rules.HOLD_ON, rules.CRUSH):
        return None
    if choice == rules.HOLD_ON:
        note(sim, rules.GRIPPED, fight.exchange, held)
        return [f"The grip holds {held.name}: it can't attack you this turn."]
    takes = Fighter(state, data).takes(int(str(row_.params["hits"])))
    return [f"The grip crushes {held.name}: it loses {takes} at the end of this turn."]


def _asked(state: GameState, foe: Foe, choice: str) -> str | None:
    """Where Force Bolt pushes the foe it hit."""
    from pantheon.engine.own import force as rules

    does, _, at = choice.partition(" ")
    if choice == rules.OFF_BALANCE:
        return "Off balance"
    if does != rules.INTO or state.fight is None:
        return None
    return f"Into {next(f.name for f in state.fight.foes if f.id == at)}"


WORDS = Words(
    paths={"stored_force": _stored, "recoil": _recoil},
    leads={
        "stored_force": "Store the force of attacks on you, then use it to hit or to protect yourself.",
        "recoil": "Hit harder, but attacks on you do double damage that turn.",
    },
    both={"force": lambda p: f"Each time you go all out, you also get {p['stores']} stored force."},
    own={"force_wall": _wall, "shockwave": _wave, "ride": _ride, "full_swing": _full_swing},
    purpose={
        "force_wall": "take less damage in the next turns",
        "shockwave": "hurt every other foe",
        "ride": "take no damage this turn",
        "full_swing": "hit very hard, but take double damage",
    },
    says={
        "nudge": (
            "Push a light thing from where you stand.",
            "It can be a cup, a key, a latch or anything else of that weight that you can see.",
        ),
        "read_the_impact": (
            "Touch something broken and learn how it broke.",
            "You know what hit it, how hard, and from which side.",
        ),
        "soft_landing": ("Take no damage from one fall.", "It works on you, or on someone you can see."),
        "stop_the_shaking": ("Keep one shaking thing still for 10 minutes.",
                             "It can be a bridge, a cart or a shelf."),
        "burst_the_door": ("Break a locked or barred door open with one push.",
                           "Everyone near hears it."),
        "heavy_lift": ("Lift and move a very heavy thing for 1 minute.",
                       "It can be as heavy as a loaded cart."),
        "feel_the_strain": ("Touch something and know if it will hold.",
                            "It works on a wall, a floor or a rope. You also know where it breaks first."),
        "invisible_wall": ("Close a doorway or a narrow path for 10 minutes.",
                           "You can see through the wall. Nobody can walk through it."),
    },
    chosen=_chosen,
    asked=_asked,
    marks={
        "off balance": ("is off balance: its attack next turn does less damage", "is no longer off balance"),
        "heavy, a fall hurts it": ("is heavy, so the next fall hurts it", "is no longer heavy"),
        "in your grip": ("is in your grip", "is out of your grip"),
        "pushed back, weaker next attack": ("is pushed back", "is no longer pushed back"),
    },
    written={
        "force_bolt": _attack("Attack, and push the foe to weaken an attack.", _force_bolt),
        "soften_the_blow": _block("Block, and get a cushion that hits back.", _soften),
        "flooring_punch": _attack("Attack, and make a foe that is about to attack fall.", _flooring_punch),
        "throw_back": _block("Block, and make the first foe that attacks you fall.", _throw_back),
        "burst_forward": _dodge("Take no damage this turn, and hit harder after.", _burst_forward),
        "ride_the_recoil": _dodge("Take no damage this turn, then go all out for free.", lambda use: RIDDEN),
        "full_swing": _attack("Hit very hard, but attacks on you do double damage.", lambda use, p: []),
        "press_down": _attack("Attack, and hurt the foe again when it falls.", _press_down),
        "battering_ram": _battering_ram,
        "crushing_grip": _attack("Attack, then hold the foe or crush it.", _crushing_grip),
        "give_it_all_back": _give_it_all_back,
        "hold_everything_still": _hold_still,
        "throw_a_boulder": _attack("Attack one foe and hit another one too.", _boulder),
        "healing_force": _healing,
        "thunder_punch": _attack("Attack, harder if a foe attacked you last turn.", _thunder_punch),
        "blow_them_away": _block("Block, and weaken every foe's next attack.", _blow_away),
    },
)  # fmt: skip
