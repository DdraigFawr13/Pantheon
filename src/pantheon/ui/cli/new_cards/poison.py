"""What the cards say of Poison (MF15.S4, D-247), to the standard of docs/specs/ability-text.md.

Every number is read from the skill's effects or its path's row. `skill_cards` takes `WORDS` in as it loads,
so its patterns are imported where they are used."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pantheon.engine.own import poison as rules
from pantheon.ui.cli.cards import Card, adds, adds_with, also, card, count
from pantheon.ui.cli.new_cards.parts import Words

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use

HIT = "[[good_hit|good hit]]"
DOSE, DOSES = "[[path_dose|dose]]", "[[path_dose|doses]]"
IN_YOU = "[[path_venom|poison]]"
NO_ROLL = "You don't roll for this."
OUTSIDE = "Outside fights only."


def _p(use: Use) -> dict[str, Any]:
    return next(a.params for a in use.acts if a.kind == "own")


def _numbers(use: Use, effect: str) -> dict[str, Any]:
    """A Shape carries no effect into a fight's own steps, so its row is read by id."""
    row = use.data.effect_of(effect)
    assert row is not None
    return row.params


def _word(use: Use, name: str) -> str:
    from pantheon.ui.cli.skill_cards import condition_word

    return condition_word(use.data, name)


def _long(use: Use, turns: int) -> str:
    from pantheon.ui.cli.skill_cards import span

    return span(turns)


def _carries(use: Use, path: str) -> str:
    name = next(t.name for t in use.data.own_things if t.id == path)
    return f"If you carry the path [[path_{path}|{name}]], "


# The paths --------------------------------------------------------------------------------------------------


def _doses(p: Of) -> list[str]:
    worth = p.damage(1) * p["worth"] // 100
    return [
        f"Each {HIT} with a Poison skill puts 1 dose in the foe. Doses stay for the whole fight, and there "
        "is "
        "no limit.",
        f"Each dose counts for {worth} HP. When a foe has no more HP left than its doses count for, it falls "
        "at once.",
        "Until then, doses take no HP.",
        f"{p.skill('paralyse')} uses up {p['needs']} doses to stop a foe from attacking.",
        "Six skills of Beast, Growth and Flame that poison foes also put 1 dose in each foe they poison: "
        f"{', '.join(p.skill(s) for s in rules.OLDER[:-1])} and {p.skill(rules.OLDER[-1])}.",
    ]


def _venom(p: Of) -> list[str]:
    return [
        f"You can carry {p.most} poison at most. {p.skill('drink_poison')} gives you 2.",
        f"Your attacks get {adds_with(p['attack'], p.most, 'poison')}.",
        f"For each poison you carry, you lose {p.hp(p['pay'])} HP at the end of each turn. This never takes "
        "your last HP.",
        f"{p.skill('pass_it_on')} uses up all of it to hurt a foe. {p.skill('bitter_medicine')} uses up "
        "all of "
        "it to heal you.",
        "When the fight ends, it is gone.",
    ]


def _dose(use: Use, a: Active) -> list[str]:
    gets = f"the foe gets {a.params['doses']} {DOSES} instead of 1."
    if had := a.params.get("had"):
        gets = f"a foe that has {had} {DOSE} or more gets {a.params['doses']} more instead of 1."
    return [f"{_carries(use, rules.DOSE)}{gets}" if use.skill.joins else gets.capitalize()]


def _coat(use: Use, a: Active) -> list[str]:
    more = count(int(a.params["doses"]), "more dose")
    return [
        f"For the rest of the fight, each {HIT} of any attack leaves {more} than it would. A plain attack "
        f"leaves 1 {DOSE}.",
        "You can't use this twice in one fight.",
    ]


def _paralyse(use: Use, a: Active) -> list[str]:
    n = int(a.params["doses"])
    return [
        f"Choose a foe with {n} {DOSES} or more. It loses {n} of them.",
        f"It is {_word(use, 'held')} {_long(use, int(a.params['exchanges']))}: it can't attack or block.",
    ]


def _gale(use: Use, a: Active) -> list[str]:
    return [
        f"{_carries(use, rules.DOSE)}the foe gets its {DOSE} first. Then every other foe with fewer doses "
        "gets as "
        "many as this foe has."
    ]


def _drink(use: Use, a: Active) -> list[str]:
    most = use.data.counts[rules.VENOM].max
    return [f"You take in {a.params['gain']} {IN_YOU}. You can carry {most} at most."]


def _pass_on(use: Use, a: Active) -> list[str]:
    return [
        f"The foe loses {use.more(1)} for each {IN_YOU} you carry. This uses up all of it.",
        "If the attack isn't a good hit, you keep the poison.",
    ]


def _medicine(use: Use, a: Active) -> list[str]:
    return [
        f"This uses up all the {IN_YOU} you carry. For each, you heal {use.hp(int(a.params['heal']))} HP.",
        "You need at least 1 poison to use this skill.",
    ]


# Whole cards ------------------------------------------------------------------------------------------------


def _delayed(use: Use) -> Card:
    from pantheon.ui.cli.path_cards import NO_LOCK
    from pantheon.ui.cli.skill_cards import attack_card

    return attack_card(use, "Attack one foe, and stop it from attacking on a later turn.", [
        "After your roll, you choose next turn or the turn after.",
        f"The foe is {_word(use, 'held')} on that turn: it can't attack or block.",
        NO_LOCK,
    ])  # fmt: skip


def _acid(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import attack_card

    made = attack_card(use, "Attack one foe, and stop it from blocking.")
    return also(
        made, f"Outside a fight, the acid eats through one lock, chain or bar without a sound. {NO_ROLL}"
    )


def _antidote(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import block_card

    bonus = adds(_p(use)["bonus"])
    made = block_card(use, "Block, and offer a poisoned foe the cure.", [
        f"Choose a foe that is {_word(use, rules.POISONED)} or has {DOSES} in it.",
        f"On a later turn, your next roll to [[calm|talk that foe]] into giving up gets {bonus}.",
        "If it gives up, you cure it.",
    ])  # fmt: skip
    return also(
        made,
        f"Outside a fight, offer the cure to someone you have poisoned, once a day for each person. Your "
        "next "
        f"roll to persuade gets {bonus}. {NO_ROLL}",
    )


def _reaction(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import attack_card

    p, poisoned = _p(use), _word(use, rules.POISONED)
    return attack_card(use, "Attack one foe. It does more if the foe is Burning, Bleeding or Chilled.", [
        f"If it was {_word(use, rules.BURNING)}, it loses {use.more(p['hits'])}, and every other foe loses "
        f"{use.takes(p['others'])}.",
        f"If it was {_word(use, 'bleeding')}, it loses {use.more(p['hits'])}, and it is {poisoned} for the "
        "rest "
        "of the fight.",
        f"If it was {_word(use, rules.CHILLED)}, being Chilled and being Poisoned both last {p['longer']} "
        f"turns longer, up to {p['most']} turns.",
        "If it had more than one of these, all of them work.",
    ])  # fmt: skip


def _sleep(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import attack_card

    made = attack_card(use, "Attack one foe, and put it to sleep.")
    return also(
        made,
        f"Outside a fight, one person who hasn't noticed you sleeps for ten minutes. {NO_ROLL}",
    )


def _fog(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import block_card

    turns = next(a.params["exchanges"] for a in use.acts if a.kind == "field") - 1
    return block_card(use, "Block, and fill the place with poison fog that can burn.", [
        f"In the {turns} turns after this one, a {HIT} with a Flame skill burns the fog. Every foe loses "
        f"{use.takes(_p(use)['hits'])}, the one you hit too, and the fog is gone.",
    ])  # fmt: skip


def _quiet(use: Use, lead: str, does: list[str], when: str = OUTSIDE) -> Card:
    """A Shape that always works."""
    from pantheon.ui.cli.skill_cards import facts_of

    return card(lead, [*does, NO_ROLL], None, facts_of(use, when))


def _collect(use: Use) -> Card:
    p = _numbers(use, "own_collect_poison")
    poisoned = _word(use, rules.POISONED)
    return _quiet(use, "Fill a vial from a foe you beat, and use it on a later foe.", [
        f"After a fight you won, fill one vial from one of its foes, on the same day. You can hold "
        f"{p['most']}.",
        f"What is in it depends on the foe's [[affinity|affinity]]: a Flame foe gives "
        f"{_word(use, 'burning')}, a "
        f"Frost foe {_word(use, 'chilled')}. A foe with no affinity gives {poisoned}.",
        f"In a fight, you can use up one vial with any attack. If it is a {HIT}, the foe gets that "
        "condition, "
        "for one or two turns.",
        "The vial is used up even if the attack fails.",
    ], "Filling it: outside a fight. Using it: with any attack, at no cost.")  # fmt: skip


def _contact(use: Use) -> Card:
    p = _numbers(use, "own_contact_poison")
    return _quiet(use, "Poison a thing, so that whoever touches it falls asleep or sick.", [
        "Choose one thing, such as a cup, a door handle or a coin, and say who is meant to touch it.",
        "Choose asleep or sick. The first to touch it within a day is asleep or sick for an hour.",
        f"If you fight the one you named in that time, they start the fight {_word(use, rules.POISONED)} for "
        f"{p['exchanges']} turns.",
        f"{_carries(use, rules.DOSE)}they also start with {p['doses']} {DOSES}.",
        "Only the last thing you poisoned this way works.",
    ])  # fmt: skip


def _draw_out(use: Use) -> Card:
    turns = _numbers(use, "own_draw_out_poison")["exchanges"]
    return _quiet(use, "Take a poison out of one person, and keep it for a foe.", [
        f"Your next {HIT} in a fight, with any attack, uses it. That foe is {_word(use, rules.POISONED)} "
        f"{_long(use, turns)}.",
        "You can keep one poison at a time.",
    ])  # fmt: skip


def _thorns(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import block_card

    return block_card(use, "Block, and poison each foe that attacks you.", [
        f"{_carries(use, rules.DOSE)}each foe that attacks you this turn gets {_p(use)['doses']} {DOSES}, "
        "even "
        "if you block the attack or it misses."
    ])  # fmt: skip


def _kill_or_cure(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import block_card

    p = _p(use)
    return block_card(use, "Block, and heal more the more doses your foes have.", [
        f"For each {DOSE} in all foes together, you heal {use.hp(p['heal'])} HP, up to {use.hp(p['most'])} "
        "HP.",
        "The doses stay in the foes.",
    ])  # fmt: skip


def _bad_blood(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import attack_card

    p = _p(use)
    return attack_card(use, "Attack one foe for more damage, and pay with HP.", [
        f"The foe loses {use.more(p['hits'])}.",
        f"It costs you {use.hp(p['pay'])} HP, but never your last HP.",
        f"{_carries(use, rules.VENOM)}you also take in {p['gain']} poison.",
    ])  # fmt: skip


# When Delayed Poison works, chosen after the roll.
WHEN = {rules.NEXT: "It can't attack next turn", rules.AFTER: "It can't attack the turn after"}

WORDS = Words(
    paths={"dose": _doses, "venom": _venom},
    leads={
        "dose": "Put doses of poison in a foe. When there are enough, it falls at once.",
        "venom": "Carry poison in your own body. Attack better, then give it to a foe or heal with it.",
    },
    both={
        "poison": lambda p: (
            "While you carry poison, each foe that attacks you gets 1 dose, even if you block the attack "
            "or it "
            "misses."
        )
    },
    own={
        "dose": _dose,
        "coat": _coat,
        "paralyse": _paralyse,
        "gale": _gale,
        "drink": _drink,
        "pass_on": _pass_on,
        "medicine": _medicine,
    },
    purpose={
        "dose": "put more doses in it",
        "coat": "poison your weapon",
        "paralyse": "stop a foe that has doses in it",
        "gale": "give the other foes as many doses",
        "drink": "take in poison",
        "pass_on": "give it the poison you carry",
        "medicine": "heal with the poison you carry",
    },
    more_when={"pass_on": "you carry poison"},
    stops=frozenset({"paralyse"}),
    says={
        "detect_poison": (
            "Know if a thing is poisoned.",
            "It works on food, a drink, a wound or a blade.",
            "You also know which poison it is, and if you have met the one who made it.",
        ),
        "upset_stomach": (
            "Make one person feel sick for a few minutes.",
            "You must see them. They have to leave.",
        ),
        "fake_a_sickness": (
            "Make yourself look deathly ill.",
            "It also works on someone who wants it.",
            "Healers believe it too. It lasts until you end it.",
        ),
        "kill_pests": ("Drive rats, insects and mould out of one room.", "They stay away for a month."),
        "spoil_food": ("Make one meal or drink taste foul.", "Nobody will want to eat or drink it."),
        "numb_pain": ("Stop the pain of one wound for an hour.", "The wound doesn't heal."),
        "kill_weeds": ("Kill the plants on a small patch of ground.",),
    },
    written={
        "delayed_poison": _delayed,
        "acid": _acid,
        "offer_the_antidote": _antidote,
        "bad_reaction": _reaction,
        "sleep_dart": _sleep,
        "poison_fog": _fog,
        "collect_poison": _collect,
        "contact_poison": _contact,
        "draw_out_poison": _draw_out,
        "poison_thorns": _thorns,
        "kill_or_cure": _kill_or_cure,
        "bad_blood": _bad_blood,
    },
    asked=lambda state, foe, choice: WHEN.get(choice),
)
