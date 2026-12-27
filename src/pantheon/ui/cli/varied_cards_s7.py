"""The cards of the Common skills of Stone, Iron, Growth and Beast with a new rule (MF16.S7b, D-251). Their
rules are in `engine/own/varied_s7.py`; Push Away's words are with its path's, in `own_lines.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine.magic import size_of
from pantheon.engine.own.joined import BLEEDING, SUNDERED
from pantheon.engine.own.varied_s7 import POISONED
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import MOVE_COST, Card, adds, card
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    block_card,
    condition_word,
    facts_of,
    mend_card,
    span,
)

HEAVY = "[[heavy|heavy attack]]"
FIGHT = "for the rest of the fight"
AGAIN = "A foe that was stopped in the last 3 turns can't be stopped again: it only loses the HP."
SURE = "It always works. You don't roll for it."
WEAPON = "your weapon, your hands or a [[strike|Strike]] skill"
HP_ON_A_TRIUMPH = "If the foe is [[blocking|blocking]], it loses HP only on a Triumph."


def _foes(n: int) -> str:
    return "one other foe loses" if n == 1 else f"up to {n} other foes lose"


# Stone ------------------------------------------------------------------------------------------------------


def _granite_hide(use: Use) -> Card:
    return block_card(use, "Block, and make a later heavy attack weaker.", [
        f"From next turn, a layer of stone is on you. The next {HEAVY} on you does "
        f"{numbers(use)['part']} % less damage, whatever you do on that turn. The stone is then gone.",
        "You can have one layer at a time.",
    ])  # fmt: skip


def _anchored(use: Use) -> Card:
    return block_card(use, "Block, and make what helps you last longer.", [
        "Everything that helps you for a number of turns lasts 1 turn longer, such as less damage to you or "
        "healing each turn.",
        "Each of them can be made longer once.",
    ])  # fmt: skip


def _bulwark(use: Use) -> Card:
    return block_card(use, "Block behind a wall that stays until you step out.", [
        f"The wall stays: attacks do about {use.blow_hp(numbers(use)['defence'])} HP less damage to you.",
        f"It falls when you attack with {WEAPON}. Other attack skills, such as a [[bolt|Bolt]], go over it.",
    ])  # fmt: skip


def _pebble_shot(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe. On broken ground, hit others too.", [
        f"If the ground is [[ground_broken|broken]], {_foes(p['foes'])} "
        f"{use.takes(p['hits'], later=True)} each, and the ground is no longer broken.",
    ])  # fmt: skip


def _sure_footing(use: Use) -> Card:
    p = numbers(use)
    does = [
        f"Attacks on you this turn do {100 - p['percent']} % less damage.",
        f"{FIGHT.capitalize()}, bad ground helps you: while the ground is icy, wet, dark, overgrown or "
        f"broken, your attacks get {adds(p['attack'])} to hit, and attacks do about "
        f"{use.blow_hp(p['defence'])} HP less damage to you.",
        f"{SURE} You stay in the fight.",
    ]
    return card("Take less damage now, and fight better on bad ground.", does, None, facts_of(use, MOVE_COST))


def _stone_feet(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and let it attack only every second turn.", [
        f"For the next {p['turns']} turns, the foe can't attack on the first turn, then it can, then it "
        "can't, then it can.",
        f"An [[elite|elite]] is slow for the next {p['elite']} turns.",
        AGAIN,
    ])  # fmt: skip


def _rockslide(use: Use) -> Card:
    p = numbers(use)
    both = use.takes(p["hits"] + p["guarded"], later=True)
    return block_card(use, "Block, and drop rocks on the foes that attack you later.", [
        f"The rocks fall at the end of the turn after next. Each foe that attacks you on that turn loses "
        f"{use.takes(p['hits'], later=True)}, or {both} if you block on that turn.",
        "A foe that doesn't attack you on that turn loses nothing.",
    ])  # fmt: skip


# Iron -------------------------------------------------------------------------------------------------------


def _tempered_edge(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack a foe that blocks, and hit harder after it.", [
        "If the foe was [[blocking|blocking]], your weapon also gets harder: your "
        f"next {p['attacks']} attacks with {WEAPON} that hit do {use.more(p['hits'])} each, to any foe.",
    ])  # fmt: skip


def _iron_skin(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and take less damage for as long as you pay for it.", [
        f"Your skin stays iron: attacks do about {use.blow_hp(p['defence'])} HP less damage to you.",
        f"It costs you {p['mana']} more [[mana|mana]] at the end of each later turn, and you can't "
        "[[get_away|run away]].",
        "It ends when you use this skill again, or when you don't have the mana.",
    ])  # fmt: skip


def _iron_hail(use: Use) -> Card:
    p = numbers(use)
    held = condition_word(use.data, SUNDERED)
    return attack_card(use, "Attack several foes, or stop one from blocking.", [
        "You also choose one of two things:",
        f"Wide: {_foes(p['foes'])} {use.takes(1, later=True)} each, but a foe that is blocking loses none.",
        f"Together: the foe is {held} {span(use.longer(p['turns']))}: it can't block.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _rust(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and rust its weapon and armour.", [
        f"After {p['turns']} more turns, the foe's attacks do {p['part']} % less damage and it can't block, "
        f"{FIGHT}.",
        "If a Water attack makes it lose HP, or the ground is wet, that happens at once.",
    ])  # fmt: skip


def _ironhand_wrench(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe and take its weapon, to throw it later.", [
        f"You hold the foe's weapon for the next {p['turns']} turns, or {p['elite']} for an "
        "[[elite|elite]]. In that time, its attacks do half damage.",
        "On a later turn you can throw the weapon along with any attack. If the attack hits, the foe you "
        f"attack loses {use.more(p['hits'], later=True)}. The owner then has its weapon back, hit or miss.",
        "You can hold one weapon at a time.",
    ])  # fmt: skip


def _break_guard(use: Use) -> Card:
    return attack_card(use, "Attack one foe and break its block.", [
        f"If the foe was [[blocking|blocking]], its next attack is a plain one, not a {HEAVY}.",
    ])  # fmt: skip


def _magnet_pull(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and make a shell from its armour.", [
        f"You get a [[shell|shell]] of {use.hp(p['percent'])} HP, or {use.hp(p['guarded'])} HP if the foe "
        "is blocking. It loses HP before you do.",
        f"This adds to a shell that you already have, up to {use.hp(p['to'])} HP.",
    ])  # fmt: skip


# Growth -----------------------------------------------------------------------------------------------------


def _thorn_spray(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack two foes, and leave thorns in them for later.", [
        f"{_foes(p['foes']).capitalize()} {use.takes(1, later=True)} too, but not if it is blocking.",
        "Thorns stay in both foes. What they do depends on the next other Growth skill that you use:",
        f"An attack that hits: each foe with thorns loses {use.takes(p['hits'], later=True)}, and the "
        "thorns are gone.",
        "Anything else: no foe with thorns can attack you on that turn, and the thorns are gone. A foe that "
        "was stopped in the last 3 turns can still attack, and keeps its thorns.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _barkskin(use: Use) -> Card:
    p = numbers(use)
    most = p["most"] // p["step"]
    return block_card(use, "Block, and grow bark that gets thicker while nothing hurts you.", [
        f"{FIGHT.capitalize()}, attacks do about {use.blow_hp(p['step'])} HP less damage to you for each "
        "layer of bark. You start with 1 layer.",
        f"At the end of each turn in which no attack cost you HP, you get 1 more layer, up to {most}. An "
        "attack that costs you HP leaves you with 1.",
    ])  # fmt: skip


def _thornbark_guard(use: Use) -> Card:
    return block_card(use, "Block, and hurt every foe that attacks you.", [
        "If no foe attacks you this turn, your next attack that makes a foe lose HP does "
        f"{use.more(numbers(use)['hits'], later=True)}.",
    ])  # fmt: skip


def _through_the_thicket(use: Use) -> Card:
    bonus = size_of(use.state, use.data, use.skill.id)["move_bonus"]
    does = [
        "No foe attacks you this turn.",
        f"The ground is [[ground_overgrown|overgrown]] {FIGHT}: every third turn, it stops every foe from "
        "attacking, an elite only once.",
        "Choose one of two things:",
        "Stay: you stay in the fight.",
        f"Run: you also try to [[get_away|run away]]. Your roll gets {adds(bonus)}. If you don't get "
        "away, you are still safe this turn.",
        "You roll only if you run.",
    ]
    return card("Be safe from every foe for a turn, and run away if you want.", does, None,
                facts_of(use, MOVE_COST))  # fmt: skip


def _bark_shell(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and grow a shell that you can turn into healing.", [
        f"You get a [[shell|shell]] of {use.hp(p['percent'])} HP. It loses HP before you do, and gets "
        f"{use.hp(p['regrow'])} HP back at the end of each turn until it breaks.",
        "While you have it, you can use this skill again without a wait. You then block, the shell is gone, "
        "and you heal as much HP as it had left.",
    ])  # fmt: skip


# Beast ------------------------------------------------------------------------------------------------------


def _viper_spit(use: Use) -> Card:
    p = numbers(use)
    poisoned = condition_word(use.data, POISONED)
    return attack_card(use, "Attack one foe, and poison it for longer if it attacks.", [
        f"Each time the foe attacks you while it is {poisoned}, that lasts {p['longer']} turn longer. It "
        f"never has more than {p['most']} turns left.",
    ])  # fmt: skip


def _thick_hide(use: Use) -> Card:
    return block_card(use, "Block, and stop weak attacks from hurting you at all.", [
        f"{FIGHT.capitalize()}, an attack does no damage to you if it is at most half as strong as an "
        "ordinary foe's plain attack.",
        "A small foe's plain attack is that weak. So is an ordinary foe's when something halves it.",
        f"The first {HEAVY} that costs you HP on a turn when you don't block ends this.",
    ])  # fmt: skip


def _running_wolf(use: Use) -> Card:
    does = [
        f"Choose one foe. It loses {use.takes(numbers(use)['hits'], later=True)}, even if it is "
        "[[blocking|blocking]]. This can't put an [[elite|elite]] out of the fight.",
        "Then you get out of the fight.",
        "If that foe was the last one and it falls, you win the fight instead.",
        SURE,
    ]
    return card("Bite one foe and get out of the fight.", does, None, facts_of(use, MOVE_COST))


def _beasts_mending(use: Use) -> Card:
    p = numbers(use)
    made = mend_card(use, "Heal more, the more turns have cost you HP.")
    each = use.hp(size_of(use.state, use.data, use.skill.id)["mend_percent"] - p["instead"] + p["heal"])
    top = use.hp(size_of(use.state, use.data, use.skill.id)["mend_percent"] - p["instead"]
                 + p["heal"] * p["most"])  # fmt: skip
    does = [
        f"You heal {each} HP if attacks cost you HP in 1 turn of this fight. With more such turns, you heal "
        f"more, up to {top} HP for {p['most']} turns.",
        "Each turn counts once: when you use this again, only new turns count. You can't use it when there "
        "are none.",
    ]
    results = {
        "triumph": "All of it",
        "success": "All of it",
        "success_at_cost": "You heal half as much",
        "failure": "Nothing happens",
    }
    say = "Your [[roll|roll]] decides how much of this happens:"
    return {**made, **card(made["lead"], does, (say, results), facts_of(use, f"{MOVE_COST} The foes still "
                                                                       "attack you."))}  # fmt: skip


def _half_change(use: Use) -> Card:
    p = numbers(use)
    held = condition_word(use.data, SUNDERED)
    return attack_card(use, "Attack one foe, and choose which part of you changes.", [
        "You also choose one of these, each once in a fight:",
        f"Claws: the foe loses {use.more(p['hits'], later=True)}.",
        f"Jaws: the foe is {held} {span(use.longer(p['held']))}: it can't block.",
        f"Legs: the other foes' attacks this turn do {100 - p['part']} % less damage.",
        f"Nose: you see the next {p['moves']} moves of every foe.",
    ])  # fmt: skip


def _blood_scent(use: Use) -> Card:
    p = numbers(use)
    does = [
        "You make two moves this turn, this one and another, before the foes attack.",
        f"If the second is an attack on a foe that has lost HP, it gets {adds(p['bonus'])} to hit.",
        "If you put a foe out of the fight this turn, you can use this again next turn, without a wait.",
        "This move is not an attack: no foe loses HP from it.",
        f"{SURE} You stay in the fight.",
    ]
    return card("Finish off a hurt foe, and go on to the next.", does, None, facts_of(use, "In a fight."))


def _hunt_the_wounded(use: Use) -> Card:
    p, bleeding = numbers(use), condition_word(use.data, BLEEDING)
    return attack_card(use, "Attack a foe that is bleeding, then hunt the next one.", [
        f"If this attack puts the foe out of the fight, another foe is {bleeding} "
        f"{span(use.longer(p['exchanges']))}: the one you choose, or the one with the least HP.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "granite_hide": _granite_hide,
    "rooted": _anchored,
    "x_warden_bulwark": _bulwark,
    "y_pebble_shot": _pebble_shot,
    "y_sure_footing": _sure_footing,
    "heavy_feet": _stone_feet,
    "start_a_rockslide": _rockslide,
    "tempered_edge": _tempered_edge,
    "iron_skin": _iron_skin,
    "iron_hail": _iron_hail,
    "y_rust": _rust,
    "ironhand_wrench": _ironhand_wrench,
    "shear_the_rivets": _break_guard,
    "drag_by_the_mail": _magnet_pull,
    "thorn_spray": _thorn_spray,
    "barkskin": _barkskin,
    "thornbark_guard": _thornbark_guard,
    "through_the_thicket": _through_the_thicket,
    "new_bark": _bark_shell,
    "viper_spit": _viper_spit,
    "thick_hide": _thick_hide,
    "running_wolf": _running_wolf,
    "lick_the_wound": _beasts_mending,
    "x_skinchanger_half_change": _half_change,
    "blood_scent": _blood_scent,
    "run_it_down": _hunt_the_wounded,
}
