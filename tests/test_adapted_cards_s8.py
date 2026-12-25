"""The cards of the fourteen Rares of MF7.S8 (D-216, `ui/cli/adapted_cards_s8.py`), and of the choices they
bring to a fight. The rules themselves are played in `tests/engine/test_adapted_s8.py`."""

from typing import Any

import pytest

from pantheon.engine import foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.own import adapted_s8 as s8
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import cards, fight_cards, skill_cards
from pantheon.ui.cli.adapted_cards_s8 import WRITTEN
from tests.engine.own.test_shadow import the
from tests.engine.test_adapted_s8 import HOUNDS, ICE, PAIR, THREE, beaten, blows, cast, left, tough
from tests.engine.test_magic import DATA, fight, force, move
from tests.engine.test_own import attack, awake
from tests.test_effects import armed
from tests.test_rules_cards import check_text

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
UNSAID = {"no_hit", "one_foe"}


def says(sim: Simulation, skill: str) -> str:
    made = skill_cards.skill_card(sim.state, DATA, skill)
    assert made is not None
    check_text(made, sim.state)
    return cards.as_text(made).replace("\u00a0", " ")


def choice(sim: Simulation, how: str, skill: str | None = None, **more: Any) -> str:
    check = {"move": how, "target": "f1", "stat": "resolve", **more, **({"skill": skill} if skill else {})}
    made = fight_cards.fight_card(sim.state, sim.rules, check)
    assert made is not None
    return cards.as_text(made).replace("\u00a0", " ")


def test_every_rule_of_the_slice_has_its_words() -> None:
    assert set(WRITTEN) == set(s8.RULES) <= set(skill_cards.whole_cards())


@pytest.mark.parametrize("skill", sorted(s8.RULES))
def test_the_words_read_their_numbers_from_the_rule(skill: str) -> None:
    """Every number of a rule is in its words: changed in the data, the card changes."""
    sim = awake(skill)
    row = next(e for e in DATA.effects if e.id == f"own_mf7_{skill}")
    for key, n in row.params.items():
        if not isinstance(n, int) or key in UNSAID or (skill, key) in {("body_of_fire", "burns"), AIR}:
            continue
        other = row.model_copy(update={"params": {**row.params, key: n + 40}})
        data = DATA.model_copy(update={"effects": [other if e is row else e for e in DATA.effects]})
        now = skill_cards.skill_card(sim.state, data, skill)
        assert now is not None and cards.as_text(now).replace("\u00a0", " ") != says(sim, skill), key


AIR = ("take_the_air", "exchanges")  # A turn each: the card walks through them.


def test_the_choice_after_a_roll_is_shown_before_and_after_it(force: Any, even_hits: None) -> None:
    sim = tough("breathe_fire", foes=THREE)
    before = choice(sim, "attack", "breathe_fire")
    assert "One foe: Brute loses 105 HP" in before and "One foe: Brute loses 140 HP" in before
    assert "Every foe: Brute loses 35 HP" in before
    force(HIT)
    attack(sim, "breathe_fire")
    every = choice(sim, "attack", "breathe_fire", choice="every")
    assert "You have rolled already: Success." in every and "Triumph" not in every
    assert every.count("loses 35 HP") == 3 and every.count("Burning") == 3
    one = choice(sim, "attack", "breathe_fire", choice="one")
    assert one.count("loses 105 HP") == 1 and "Burning" not in one
    assert left(sim) == [9, 9, 9]  # Only shown.
    check = {"move": "guard", "stat": "resolve"}
    assert fight_cards.fight_card(sim.state, sim.rules, check) is None  # Refused until the answer.


def test_what_the_trees_do_is_on_the_card_of_any_move(force: Any) -> None:
    sim = tough("wake_the_trees", foes=PAIR)
    the(sim).foes[1].name = "Wolf"
    assert "The trees hold Brute: it can't attack you" in choice(
        sim, "guard", "wake_the_trees", choice="hold f1"
    )
    force(HIT)
    cast(sim, "wake_the_trees", choice="hit f1")
    armed(sim)
    said = choice(sim, "flee", choice="hold f1")
    assert "Wolf still attacks you" in said and "Brute still" not in said
    assert "The trees stop one attack on you this turn." in choice(sim, "attack", choice="guard")
    one = foe_hp.hit(sim.state, DATA)  # No roll sizes it.
    assert f"The trees take {one} HP from Wolf." in choice(sim, "attack", choice="hit f2")


def test_whiteout_names_no_foe_your_attack_will_hit(force: Any) -> None:
    sim = tough("whiteout", foes=PAIR)
    the(sim).foes[1].name = "Wolf"
    assert "in the snow" not in choice(sim, "attack")
    force(HIT)
    cast(sim, "whiteout")
    armed(sim)
    said = choice(sim, "attack")
    assert "Your attack goes at Brute or Wolf, at random" in said and "Brute loses" not in said
    assert "Nobody can see in the snow: each foe's attack" in choice(sim, "guard")
    the(sim).foes[1].hits_left = 0
    assert "misses you 1 time in 2" in choice(sim, "attack")


def test_a_shape_says_which_foes_here_it_helps_against(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = beaten(awake("take_its_shape"))
    fight(sim, "strike", "strike", foes=(HOUNDS, ICE))
    said = choice(armed(sim), "guard", "take_its_shape", choice="cinder-hound")
    assert "You become cinder hound." in said and "Cinder Hound can't attack you" in said
    assert "Attacks from Rime Cat do 25 % more damage." in said


def test_wall_of_blades_says_what_an_attack_costs(force: Any) -> None:
    sim = tough("wall_of_blades", foes=PAIR)
    force(HIT)
    cast(sim, "wall_of_blades")
    lost = sim.state.wounds
    move(armed(sim), move="attack", target="f1")
    cost = [
        p["amount"] for t, p in sim.events if t == "effect_applied" and p.get("reason") == "Wall of Blades"
    ]
    assert not lost and len(cost) == 1 and f"you lose {cost[0]} HP" in says(sim, "wall_of_blades")
    assert blows(sim)
