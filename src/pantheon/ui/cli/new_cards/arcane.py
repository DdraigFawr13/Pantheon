"""What the cards say of Arcane (MF15.S3, D-247), to the standard of docs/specs/ability-text.md.

The rules are in `engine/own/arcane.py`; every number comes from `world/data/affinities/arcane.yaml`. What a
choice does with a move is said by the rules themselves (`Path.choice_words`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pantheon.engine import prices, weapon_magic
from pantheon.engine.own.parts import CAP
from pantheon.ui.cli.new_cards.parts import Words

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.engine.state import Foe, GameState
    from pantheon.ui.cli.cards import Card
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use

GOOD = "[[good_hit|good hit]]"
POWER = "[[count_power|power]]"
NO_ROLL = "It always works. You don't roll for it."
IF_BLOCKED = "If the foe is [[blocking|blocking]], this happens only on a Triumph."


def _numbers(use: Use) -> dict[str, Any]:
    """The numbers of all its own effects."""
    return {k: n for a in use.acts if a.kind == "own" for k, n in a.params.items()}


def _mana(use: Use, percent: int) -> int:
    from pantheon.engine.own.parts import share_of

    return share_of(use.state.max_mana, percent)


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


def _arcane_bolt(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import attack_card

    made = attack_card(use, "Attack one foe. If you miss, the bolt waits for your next hit.")
    return {
        **made,
        "does": [
            *made["does"],
            f"On a Failure, the bolt circles you. Your next {GOOD}, with any attack, makes the foe lose "
            f"{use.more(_numbers(use)['hits'])}. Then the bolt is gone.",
            "Only one bolt can circle at a time. It is gone when the fight ends.",
        ],
    }


def _arcane_ward(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import block_card

    made = block_card(use, "Block now, or save the block for later.")
    return {
        **made,
        "does": [
            *made["does"],
            "If no foe attacks you this turn, the block waits. On the first later turn in which a foe "
            "attacks you, it stops as much as you rolled for it now, whatever your move is.",
            "On a Failure, nothing waits.",
            "Only one block can wait at a time. A new one takes its place. It is gone when the fight ends.",
        ],
    }


def _mana_blade(use: Use, p: dict[str, Any]) -> list[str]:
    assert use.skill.weapon is not None
    more = weapon_magic.worth(use.state, use.skill)
    return [
        f"When you hit with a weapon in hand, it also gets an edge: each hit of your next "
        f"{use.skill.weapon.attacks} weapon attacks does {more} more damage. An attack that misses counts as "
        "one of them. Spells don't.",
        "Only this first cut gets through a block and gives mana back. If you hit with it again, the edge is "
        "as new.",
        f"When you hit, you get up to {prices.now(use.state, p['mana'])} mana back, even through a block.",
        "It costs no mana, so it doesn't count as a spell.",
    ]


def _draw_in(use: Use) -> Card:
    from pantheon.ui.cli.cards import also
    from pantheon.ui.cli.skill_cards import block_card

    made = block_card(use, "Block, and get some mana back.")
    back = f"You get {_mana(use, _numbers(use)['percent'])} mana back, unless you roll a Failure."
    return also(
        {**made, "does": [back]},
        "Outside a fight, touch one magic thing, such as a lock, a trap or a lamp. It stops working until "
        f"tomorrow. {NO_ROLL}",
    )


def _mana_step(use: Use) -> Card:
    from pantheon.ui.cli.cards import MOVE_COST, also, card
    from pantheon.ui.cli.skill_cards import facts_of

    does = ["No attack reaches you this turn.", f"{NO_ROLL} You stay in the fight."]
    made = card("Take no damage this turn.", does, None, facts_of(use, MOVE_COST))
    steps = _numbers(use)["steps"]
    return also(made, f"Outside a fight, take up to {steps} steps on thin air. {NO_ROLL}")


def _shape(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "Choose what your next attack spell does. It can be a spell of any affinity.",
        f"Second foe: one other foe also loses {use.takes(p['hits'], later=True)}, if the spell is a {GOOD}.",
        "Through a block: it works even if the foe is [[blocking|blocking]].",
        "No mana: it costs you no mana.",
        "It is used up by your next attack spell, even if that spell misses.",
    ]


def _burst(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "If one of your skills has put a condition on the foe, such as Burning or Chilled, that condition "
        f"ends and the foe loses {use.more(p['hits'])}.",
        "If there is more than one, you choose which ends, after you see your roll.",
        IF_BLOCKED,
    ]


def _beam(use: Use, p: dict[str, Any]) -> list[str]:
    return [f"If you also hit this foe with Arcane Beam last turn, it loses {use.more(p['hits'])}."]


def _drain(use: Use, p: dict[str, Any]) -> list[str]:
    return [f"You get {_mana(use, p['percent'])} mana back, if the foe lost HP."]


def _seeking(use: Use) -> Card:
    from pantheon.ui.cli.cards import MOVE_COST, card
    from pantheon.ui.cli.skill_cards import facts_of

    does = [
        f"The foe loses {use.takes(1)}, even if it is [[blocking|blocking]].",
        NO_ROLL,
    ]
    return card("Hit one foe for certain.", does, None, facts_of(use, MOVE_COST))


def _bottle(use: Use) -> Card:
    from pantheon.ui.cli.cards import card
    from pantheon.ui.cli.skill_cards import facts_of

    does = [
        "Choose one of your Common attack spells. This skill's mana pays for it.",
        "In a fight, you can throw the bottle once as an attack with that spell. You roll as usual, and it "
        "costs no mana.",
        "Outside a fight, you can throw it or give it to someone. It then works once for them.",
        "You can have one bottle at a time.",
        NO_ROLL,
    ]
    return card("Put a spell in a bottle, and use it later for free.", does, None,
                facts_of(use, "Filling it: outside a fight. Throwing it: at any time."))  # fmt: skip


def _spellfire(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word, span

    burns = condition_word(use.data, "burning")
    return [
        f"The foe is {burns} {span(use.longer(p['exchanges']))}.",
        f"If you have 3 {POWER}, it is Burning {span(use.longer(p['full']))}.",
    ]


def _charged(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"It counts as a spell, so you keep your {POWER} and get more.",
        "Your power doesn't make this attack itself better.",
    ]


def _cool(use: Use, p: dict[str, Any]) -> list[str]:
    return [f"For the next {p['turns']} turns, your {POWER} doesn't make your spells cost more mana."]


def _two(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "Next turn, if you use a Common skill that costs mana, you can use another one before any foe "
        "attacks.",
        "You pay for both. The second can be the same skill.",
    ]


def _blood(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"You lose {use.hp(p['pay'])} HP, but never your last HP. "
        f"You get {_mana(use, p['percent'])} mana back.",
        "You can't use it while your mana is full.",
    ]


# The paths and their skills ---------------------------------------------------------------------------------


def _row(p: Of) -> list[str]:
    from pantheon.ui.cli.cards import adds_with

    return [
        f"A spell here is any skill that costs mana. At the end of each turn in which you used one, you get "
        f"{p['gain']} power. You can have {p.most} at most.",
        f"Your attack spells get {adds_with(p['attack'], p.most, 'power')}.",
        f"Each power makes every spell cost {p['cost']} more mana.",
        f"At {p.most} power, a {GOOD} with a spell makes the foe lose {p.more(p['full'])}.",
        "A turn with no spell takes all your power away.",
        f"{p.skill('release_power')} uses up your power, and makes the foe lose more HP for each.",
    ]


def _pour(p: Of) -> list[str]:
    measures = [p["mana"] * n for n in range(1, p["most"] + 1)]
    return [
        f"When you attack with an Arcane skill, you can pour in {measures[0]}, {measures[1]} or "
        f"{measures[2]} more mana.",
        f"For each {p['mana']} mana, the foe loses {p.more(p['hits'])} on a {GOOD}.",
        "If the attack misses, that mana is lost.",
        f"All your paths and skills together add at most {p.takes(CAP)} to one attack, and what comes from "
        "your power counts too.",
    ]


def _gather(use: Use, a: Active) -> list[str]:
    return [f"You get {a.params['gain']} {POWER} this turn instead of 1."]


def _release(use: Use, a: Active) -> list[str]:
    return [
        f"The foe loses {use.more(1)} for each {POWER} you have. This uses up all your power.",
        "If it misses, you keep your power. You can't use it without any.",
    ]


def _shield(use: Use, a: Active) -> list[str]:
    return [
        f"For the rest of the fight, {a.params['percent']} % of the HP that attacks would take from you "
        "comes out of your mana instead, as long as you have any.",
    ]


def _storm(use: Use, a: Active) -> list[str]:
    return [
        f"If you [[path_pour|pour]] any mana in, every other foe loses {use.takes(int(a.params['others']))}, "
        "even if it is [[blocking|blocking]]."
    ]


def _asked(state: GameState, foe: Foe, choice: str) -> str | None:
    """What Burst Magic ends, chosen after its roll."""
    from pantheon.engine import answers

    held = answers.asked(state)
    if held is None or held.skill != "burst_magic" or choice not in foe.conditions:
        return None
    return f"{choice.replace('_', ' ').capitalize()} ends"


WORDS = Words(
    paths={"in_a_row": _row, "pour": _pour},
    leads={
        "in_a_row": "Use a spell every turn. Your spells get better and cost more, until you stop.",
        "pour": "Pour more mana into an Arcane attack to do more damage. A miss wastes it.",
    },
    both={"arcane": lambda p: f"A turn in which you pour in mana gives you {p['gain']} more power."},
    own={
        "gather_power": _gather,
        "release_power": _release,
        "mana_shield": _shield,
        "arcane_storm": _storm,
    },
    purpose={
        "gather_power": "get more power",
        "release_power": "use up your power for damage",
        "mana_shield": "let your mana take part of the damage",
        "arcane_storm": "hurt every other foe",
    },
    more_when={"release_power": "you have power"},
    says={
        "find_magic": (
            "Tell which things around you are magic.",
            "It works on things you can see, and on what is hidden close by.",
        ),
        "magic_mark": (
            "Leave a mark that only the people you choose can see.",
            "You feel it when somebody touches it.",
        ),
        "magic_trail": (
            "See the trail that a spell left.",
            "You can follow it to the one who cast the spell.",
        ),
        "feed_magic": ("Put mana into a magic thing that has run dry.", "It works one more time."),
        "study_an_item": ("Learn what a magic item does before you use it.",),
        "break_a_spell": ("End a magic seal, a magic lock or a curse on a thing.",),
    },
    asked=_asked,
    marks={"in your beam": ("is in your beam", "is out of your beam")},
    written={
        "arcane_bolt": _arcane_bolt,
        "arcane_ward": _arcane_ward,
        "mana_blade": _attack("Attack one foe, and get some mana back.", _mana_blade),
        "draw_in_mana": _draw_in,
        "mana_step": _mana_step,
        "shape_a_spell": _block("Block, and change what your next attack spell does.", _shape),
        "burst_magic": _attack("Attack, and set off a condition you put on the foe.", _burst),
        "arcane_beam": _attack("Attack, harder if you keep hitting the same foe.", _beam),
        "drain_magic": _attack("Attack, weaken the foe and get some mana back.", _drain),
        "seeking_bolt": _seeking,
        "spell_in_a_bottle": _bottle,
        "spellfire": _attack("Attack one foe, and set it on fire.", _spellfire),
        "charged_blade": _attack("Hit hard with a weapon, and keep your power.", _charged),
        "cool_head": _block("Block, and stop your spells from costing more.", _cool),
        "two_spells_at_once": _block("Block, and use two spells next turn.", _two),
        "blood_for_mana": _block("Block, and turn some of your HP into mana.", _blood),
    },
)  # fmt: skip
