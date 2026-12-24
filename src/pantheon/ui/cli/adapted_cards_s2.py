"""The cards of MF7.S2's ten plays, written by hand (D-211, D-216; `engine/own/adapted_s2.py` has the rules).

Each has a rule of its own, so no sentence pattern fits. The numbers come from its effect's `params`."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from pantheon.ui.cli.cards import MOVE_COST, Card, card, chances, count
from pantheon.ui.cli.skill_cards import (
    Use,
    block_results,
    condition_word,
    facts_of,
    hits_word,
    span,
)

STILL = f"{MOVE_COST} The foes still attack you."
SURE = "It always works. You don't roll for it."


def _params(use: Use) -> dict[str, Any]:
    effect = use.data.effect_of(use.skill.effects[0])
    assert effect is not None
    return effect.params


def _also(rows: list[tuple[str, str]], more: str) -> list[tuple[str, str]]:
    """The rows with one more use outside fights, in the same row as the others."""
    others = " ".join(text for name, text in rows if name == "Also")
    return [*(row for row in rows if row[0] != "Also"), ("Also", f"{others} {more}".strip())]


def _attack(use: Use, lead: str, does: Sequence[str]) -> Card:
    """An attack that does no hits by itself."""
    results = {
        "triumph": "All of it",
        "success": "All of it",
        "success_at_cost": "Nothing happens",
        "failure": "Nothing happens",
    }
    say = "Your [[roll|roll]] decides if this happens:"
    return card(lead, does, (say, results), facts_of(use, MOVE_COST))


def _smoke_burst(use: Use) -> Card:
    burning, blinded = (condition_word(use.data, c) for c in ("burning", "blinded"))
    return _attack(
        use,
        "Turn one foe's fire into smoke, so that every foe's attacks do less damage.",
        [
            f"You can only use it on a foe that is {burning}.",
            f"That foe stops Burning. Every foe is {blinded} {span(_params(use)['exchanges'])}.",
            "No foe loses [[hits|hits]] from this.",
        ],
    )


def _slow_down(use: Use) -> Card:
    turns, elite = _params(use)["turns"], _params(use)["elite"]
    return _attack(
        use,
        "Stop one foe from attacking on every second turn.",
        [
            f"For {turns} turns after this one, the foe you choose can't attack on the first turn, can on "
            "the second, can't on the third, and so on.",
            f"On an elite it ends after {elite} turns instead, so an elite misses one attack.",
            "The foe loses no [[hits|hits]] from this.",
        ],
    )


def _snowball(use: Use) -> Card:
    does = [
        "The foe you choose can't hurt you with its attack this turn.",
        f"{SURE} You stay in the fight.",
        "The foe loses no [[hits|hits]] from this.",
    ]
    others = f"{MOVE_COST} The other foes still attack you."
    thrown = "Or throw it at someone, which makes them laugh or makes them angry."
    return card("Make one foe's attack miss you.", does, None, _also(facts_of(use, others), thrown))


def _water_ball(use: Use) -> Card:
    return _attack(
        use,
        "Stop one foe from attacking on each of the next turns.",
        [
            f"On each of the next {_params(use)['turns']} turns a ball of water picks up one foe, and that "
            "foe can't attack on that turn.",
            "It takes the foe that is about to do the most damage. You don't choose it.",
            "It never takes the same foe two turns in a row. If only one foe is left, that foe can attack on "
            "every second turn.",
            "No foe loses [[hits|hits]] from this.",
        ],
    )


def _call_lightning(use: Use) -> Card:
    params = _params(use)
    return card(
        "Hit a foe on turns when you don't attack.",
        [
            f"A storm cloud stays for {params['turns']} turns, this one included.",
            f"At the end of the second and the fourth of those turns, the foe you chose loses "
            f"{hits_word(params['hits'])}, but only if you didn't attack on that turn.",
            "You can choose another foe with any later move. If the foe you chose is gone, the lightning "
            "goes to the next one.",
            f"{SURE} You stay in the fight.",
        ],
        None,
        facts_of(
            use,
            f"{MOVE_COST} You don't [[block|block]] on the turn you use it, and the foes attack you.",
        ),
    )


def _lift_and_drop(use: Use) -> Card:
    params, prone = _params(use), condition_word(use.data, "prone")
    return _attack(
        use,
        "Stop one foe from attacking, then drop it.",
        [
            "The foe you choose goes up into the air. It can't attack or block next turn.",
            f"At the end of next turn it falls. It loses {hits_word(params['hits'])}, and it is {prone} "
            "on the turn after.",
            "If a skill stopped this foe from attacking in the last 3 turns, it falls at once instead.",
        ],
    )


def _step_into_stone(use: Use) -> Card:
    params = _params(use)
    hide = "Or hide in rock or earth for up to an hour, where nobody can find you."
    rows = [*facts_of(use, MOVE_COST), ("Uses", "Once a fight, for 1 turn or 2 turns in a row.")]
    return card(
        "Avoid every attack this turn, then hit harder.",
        [
            "You step into rock or earth. No attack can hurt you this turn.",
            f"Your next attack takes {count(params['hits'], 'more hit')} from the foe on a Triumph or a "
            "Success. On any other result that hit is lost.",
            "Use it again on the very next turn to stay inside for that turn too. You pay the cost again.",
            SURE,
        ],
        None,
        _also(rows, hide),
    )


def _razor_edge(use: Use) -> Card:
    does = [
        "For the rest of the fight, each time you roll a Triumph on an attack, the foe loses "
        f"{count(_params(use)['hits'], 'more [[hits|hit]]')}.",
        "You get this on any result of this turn's roll, even a Failure.",
    ]
    say = "You block this turn's attacks. Your [[roll|roll]] decides how much:"
    rolls = block_results(use.state, use.data, use.skill)
    return card("Block, and make your best attacks do more.", does, (say, rolls), facts_of(use, MOVE_COST))


def _healing_berries(use: Use) -> Card:
    params = _params(use)
    return card(
        "Grow berries that heal.",
        [
            f"You grow {params['berries']} berries at each [[full_rest|full rest]]. Any that are left from "
            "before are gone then.",
            f"Eat one to heal {use.hp(params['heal'])} HP. {SURE}",
            "In a fight you can use one berry each turn, and you still make your move on that turn.",
            "In a fight you can give that berry to your [[companion|companion]] instead. They get back 1 "
            "hit.",
        ],
        None,
        [("Cost", "One berry"), ("When", "In a fight or outside one.")],
    )


def _animal_gift(use: Use) -> Card:
    more = chances(_params(use)["bonus"])
    return card(
        "Get better at one kind of roll.",
        [
            f"Choose one animal. Every roll of its kind gets {more}.",
            "The cat is for Stealth, the hawk for Perception, the goat for Athletics, the dog for Survival.",
            "It lasts until you choose another animal, which you can do once after each "
            "[[full_rest|full rest]].",
            SURE,
        ],
        None,
        facts_of(use, "Outside a fight."),
    )


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "smoke_burst": _smoke_burst,
    "slow_down": _slow_down,
    "y_snowball": _snowball,
    "water_ball": _water_ball,
    "call_lightning": _call_lightning,
    "lift_and_drop": _lift_and_drop,
    "step_into_stone": _step_into_stone,
    "razor_edge": _razor_edge,
    "healing_berries": _healing_berries,
    "animal_gift": _animal_gift,
}
