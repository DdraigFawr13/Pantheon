"""The cards of the rarer skills of Blood, Mind, Song, Shadow, Binding, Space and Spirit with a new rule, and
of the two molten ones (MF16.S13b, D-251). Their rules are in `engine/own/varied_s13.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine.magic import HELD
from pantheon.engine.own import varied_s13 as rules
from pantheon.engine.own.joined import BLEEDING, CONFUSED, SUNDERED
from pantheon.engine.own.shared import named
from pantheon.engine.state import AWAY, GameState
from pantheon.ui.cli.adapted_cards_s6 import no_hit, numbers
from pantheon.ui.cli.cards import MOVE_COST, Card, adds, card
from pantheon.ui.cli.skill_cards import Use, attack_card, block_card, condition_word, facts_of, span

ELITE = "[[elite|elite]]"
FIGHT = "for the rest of the fight"
HEAVY = "[[heavy|heavy attack]]"
LATER = "If it works, you choose one of these after your roll:"
SURE = "It always works. You don't roll for it."
SOON = "a foe that was stopped in the last 3 turns"
THROUGH = "If the foe is [[blocking|blocking]], that doesn't protect it."
HP_ON_A_TRIUMPH = (
    "If the foe is [[blocking|blocking]], it loses HP only on a Triumph. The rest happens all the same."
)


# Blood ------------------------------------------------------------------------------------------------------


def _tear_the_wound(use: Use) -> Card:
    p, bleeding = numbers(use), condition_word(use.data, BLEEDING)
    return attack_card(use, "Attack one foe, then hurt it more now or let it bleed.", [
        LATER,
        f"Tear it wide: the foe loses {use.more(p['wide'])}, or {use.more(p['open'])} if it was already "
        f"{bleeding}. It then stops bleeding.",
        f"Cut it deep: the foe is {bleeding} {span(use.longer(p['deep']))}.",
    ])  # fmt: skip


# Mind -------------------------------------------------------------------------------------------------------


def _sidestep_fate(use: Use) -> Card:
    return block_card(use, "Block, and avoid all attacks on turns that you choose later.", [
        f"You get {numbers(use)['steps']} sidesteps for later turns of this fight. On any later turn, you "
        "can use one along with your move: no attack reaches you that turn.",
        "You can't use this skill again while you have one left.",
    ])  # fmt: skip


def _ill_portent(use: Use) -> Card:
    one, two, three = (use.damage(n) for n in (1, 2, 3))
    return attack_card(use, "Attack, and choose a later turn on which the foe can't attack.", [
        "If it works, you choose a turn for the foe you attacked: next turn, 2 turns from now or 3 turns "
        "from now.",
        f"On that turn, it can't attack you. If your attack makes it lose HP then, it loses {one}, {two} or "
        f"{three} HP more. The longer the wait, the more it loses.",
        f"{SOON[0].upper()}{SOON[1:]} can still attack on that turn, but it loses the HP.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _mirror_images(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and make images that take attacks or join yours.", [
        f"You get {p['images']} images of yourself. Each takes one attack that your block doesn't stop "
        "fully, and is then gone.",
        f"A {HEAVY} takes both images with it.",
        "You can also send one along with an attack of yours. A block doesn't stop that attack. The image is "
        "then gone.",
        "You can't use this skill again while you have one left.",
    ])  # fmt: skip


# Song -------------------------------------------------------------------------------------------------------


def _stilling_dirge(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Stop one foe from attacking for as long as you sing.", [
        f"The foe can't attack you {span(2)}.",
        "Each later turn in which you use another Song skill, on anyone, makes this last 1 turn longer. It "
        f"lasts {p['turns']} turns at most, or {p['elite']} for an {ELITE}.",
        f"This doesn't stop {SOON}.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _discord(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack two foes, and let only one of them attack you.", [
        f"The two get in each other's way, {span(p['turns'])}. When both would attack you, only the one with "
        "the stronger attack does.",
        f"A foe that is alone is {condition_word(use.data, CONFUSED)} {span(use.longer(p['alone']))} "
        "instead.",
        f"This does nothing if one of the two is {SOON}.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


# Shadow -----------------------------------------------------------------------------------------------------


def _shadow_snare(use: Use) -> Card:
    p = numbers(use)
    return no_hit(use, "Stop two foes from attacking until you attack them.", [
        f"{p['foes']} foes can't attack you, {span(p['turns'])}. They lose no HP now.",
        f"Your first attack on each of them in that time makes it lose {use.more(p['hits'])}, and a block "
        "doesn't stop it. Whatever you roll, that foe is then free.",
        "Only your own attack on it frees a foe. Losing HP in another way, such as by burning, doesn't.",
        f"This doesn't stop {SOON}.",
    ])  # fmt: skip


def _clean_cut(use: Use) -> Card:
    p = numbers(use)
    return no_hit(use, "Make a cut that hurts the foe on a turn you choose.", [
        f"The foe loses no HP now. On one of the next {p['turns']} turns, you can let the cut open along "
        "with your move.",
        f"Right after that move, the foe loses {use.takes(p['hits'], later=True)}, even if it is "
        "[[blocking|blocking]].",
        "If you don't do it in that time, the cut closes and nothing happens.",
    ])  # fmt: skip


# Binding ----------------------------------------------------------------------------------------------------


def _witchs_knot(use: Use) -> Card:
    p = numbers(use)
    first, last = p["less"], p["less"] * p["pulls"]
    return attack_card(use, "Attack one foe, and make each of its attacks weaker than the last.", [
        f"The foe's next attack on you does {first} % less damage, and the one after it {last} % less.",
        f"After that, the foe can't attack you for {p['shut']} turns. Then it is free of the knot.",
        f"If it was stopped in the last 3 turns, the knot stays at {last} % less until it can be stopped.",
        "You can have one knot at a time.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _reversal(use: Use) -> Card:
    does = [
        f"The next time an attack of yours fails, {span(numbers(use)['turns'])}, the foe you attacked can't "
        "attack you that turn.",
        "Its Failure is what counts, so an attack that is a Success at a cost doesn't use this up. Nor does "
        f"an attack on {SOON}.",
        "You still make a move this turn, before the foes attack.",
        f"{SURE} You stay in the fight.",
    ]
    lead = "If your next attack fails, stop that foe from attacking."
    return card(lead, does, None, facts_of(use, "In a fight."))


def _tripping_rope(use: Use) -> Card:
    return block_card(use, "Block, and lay a rope that trips a heavy attack.", [
        f"The rope stays {FIGHT}, until the first turn with a {HEAVY} on you. Every heavy attack of "
        "that turn misses, whatever you do.",
        "The rope is then gone. You can have one rope at a time.",
    ])  # fmt: skip


def _tie_them_all(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and tie foes so that one's fall hurts the rest.", [
        f"Up to {p['foes']} foes, this one too, are tied {FIGHT}.",
        f"When one of them is out of the fight, each of the others loses {use.takes(p['hits'], later=True)}, "
        "even if it is [[blocking|blocking]]. If that puts one out too, it pulls at the rest again.",
        "You can have foes tied by one skill at a time.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


# Space ------------------------------------------------------------------------------------------------------


def _pocket_prison(use: Use) -> Card:
    p, prone = numbers(use), condition_word(use.data, rules.PRONE)
    return no_hit(use, "Send one foe away, then drop it on another.", [
        f"The foe is {condition_word(use.data, AWAY)} {span(use.longer(p['exchanges']))}: it can't attack, "
        "and nothing can hurt it.",
        f"Then it falls onto another foe. If there are several, you choose which one after your roll. Both "
        f"lose {use.takes(p['hits'], later=True)} and are {prone} for {p['prone']} turns.",
        "If it is alone, only that foe loses the HP.",
        f"This does nothing to {SOON}.",
    ])  # fmt: skip


def _folded_wall(use: Use) -> Card:
    p, time = numbers(use), span(numbers(use)["turns"])
    return block_card(use, "Block, and turn back the first attack of each foe.", [
        f"{time[0].upper()}{time[1:]}, the first attack of each foe on you misses.",
        "On the turn after its attack was turned back, a foe has its back to you. A block doesn't protect it "
        f"then, and your attack makes it lose {use.more(p['hits'])}.",
    ])  # fmt: skip


def _ripple(use: Use) -> Card:
    return block_card(use, "Block, and make attacks miss more often each turn.", [
        "Each attack on you misses 2 times in 4 this turn, 3 times in 4 next turn, and always on the turn "
        "after that. Then this is over.",
        "It ends early at the end of a turn in which an attack costs you HP.",
    ])  # fmt: skip


def _strike_from_behind(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and stay behind it to take less damage.", [
        THROUGH,
        f"You stay behind the foe: its attacks do {100 - numbers(use)['percent']} % less damage to you.",
        "This lasts for as long as you attack that foe every turn, whatever you roll. If you do anything "
        "else, it is over.",
    ])  # fmt: skip


def _maze_of_doors(use: Use) -> Card:
    p = numbers(use)
    away, prone = condition_word(use.data, AWAY), condition_word(use.data, rules.PRONE)
    return block_card(use, "Send every foe away, and let them come back one by one.", [
        f"Every foe is {away}: it can't attack, and nothing can hurt it.",
        "The foe with the weakest attack comes back at the end of this turn, one more at the end of next "
        f"turn, and all the others at the end of the turn after that, turn {p['turns']}.",
        f"Each is {prone} for 2 turns when it comes back: its attacks do half damage.",
        f"This does nothing to {SOON}.",
    ])  # fmt: skip


# Spirit -----------------------------------------------------------------------------------------------------


def _ghost_form(use: Use) -> Card:
    p = numbers(use)
    turns = span(use.longer(p["exchanges"]))
    does = [
        "No attack does damage to you this turn. You walk through a foe that you choose, and take one thing:",
        f"Its strength: it is {condition_word(use.data, rules.DISARMED)} {turns}, so its attacks do half "
        f"damage. The next foe that you hit loses {use.more(p['hits'])}.",
        f"Its block: it is {condition_word(use.data, SUNDERED)} {turns}, so it can't block.",
        f"Its plan: you see its next {p['moves']} moves, and your attacks on it get {adds(p['bonus'])} to "
        f"hit {FIGHT}.",
        f"{SURE} You stay in the fight.",
    ]
    lead = "Take no damage for a turn, and weaken one foe."
    return card(lead, does, None, facts_of(use, MOVE_COST))


# Joined -----------------------------------------------------------------------------------------------------


def _molten_blade(use: Use) -> Card:
    turns = span(use.longer(numbers(use)["exchanges"]))
    burning, held = condition_word(use.data, rules.BURNING), condition_word(use.data, HELD)
    return attack_card(use, "Attack one foe, burn it, and stop it from blocking later.", [
        THROUGH,
        f"The foe is {burning} {turns}, with molten metal on it.",
        f"When it stops burning, the metal sets hard: the foe can't block {FIGHT}.",
        f"If you hit it with a Frost or Water skill while it burns, the metal sets at once. The foe is then "
        f"also {held} {turns}: it can't attack. {SOON[0].upper()}{SOON[1:]} can't be Held.",
    ])  # fmt: skip


def _molten_floor(use: Use) -> Card:
    p, time = numbers(use), span(numbers(use)["turns"])
    return block_card(use, "Block, and hurt every foe that doesn't attack.", [
        f"{time[0].upper()}{time[1:]}, each foe that doesn't attack you loses "
        f"{use.takes(p['hits'], later=True)} at the end of the turn, even if it is [[blocking|blocking]].",
        f"That counts for every foe that stands still, also one that is {condition_word(use.data, HELD)}.",
    ])  # fmt: skip


def answered(state: GameState, choice: str) -> str | None:
    """What is chosen after a roll of one of these skills, in words."""
    if choice in (rules.WIDE, rules.DEEP, *rules.IllPortent.WAITS):
        return choice.capitalize()
    onto = named(state, choice, rules.ONTO)
    return f"It falls onto {onto[0].name}" if onto else None


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "pull_the_thread": _tear_the_wound,
    "t2_seer_not_there": _sidestep_fate,
    "t2_seer_bad_omen": _ill_portent,
    "three_of_me": _mirror_images,
    "stilling_dirge": _stilling_dirge,
    "t2_cantor_sour_note": _discord,
    "shadow_snare": _shadow_snare,
    "one_clean_cut": _clean_cut,
    "witchs_knot": _witchs_knot,
    "t2_hexer_turnabout": _reversal,
    "pull_the_knot": _tripping_rope,
    "tie_them_all": _tie_them_all,
    "pocket_prison": _pocket_prison,
    "folded_wall": _folded_wall,
    "t2_riftwalker_ripple": _ripple,
    "behind_you": _strike_from_behind,
    "maze_of_doors": _maze_of_doors,
    "thin": _ghost_form,
    "molten_blade": _molten_blade,
    "molten_floor": _molten_floor,
}
