"""MF10.S1: a foe beaten in an exchange does not strike in it, on any result (D-232, ENG-12)."""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent, foretell
from tests.engine import test_magic as magic
from tests.engine.test_answers_and_ties import foes, left
from tests.engine.test_magic import HOUND, RULES, character, damage, fight, move
from tests.engine.test_play_types import ward
from tests.engine.test_play_types_2 import pair
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

force = magic.force
RAT = {**HOUND, "name": "Rift Rat", "threat": "minion"}
AT_COST = Outcome.SUCCESS_AT_COST


def test_eng12_a_foe_beaten_at_a_cost_does_not_strike(force: Any) -> None:
    sim = fight(character(), "strike", "guard", foes=(RAT, HOUND))
    force(AT_COST)
    done = move(sim, move="attack", target="f1")
    assert [f.id for f in sim.state.fight.standing] == ["f2"]  # type: ignore[union-attr]
    assert damage(done["events"]) == 0
    assert "No blow lands." in done["result"]["summary"]


def test_eng12_at_a_cost_only_the_foes_still_standing_land_their_blows(force: Any) -> None:
    sim = fight(character(), "heavy", "strike", foes=(RAT, HOUND))
    force(AT_COST)
    assert damage(move(sim, move="attack", target="f1")["events"]) == 9  # The Hound's strike alone.


def test_eng12_a_foe_hurt_at_a_cost_but_standing_still_strikes(force: Any) -> None:
    sim = fight(character(), "strike", foes=(HOUND,))
    force(AT_COST)
    assert damage(move(sim, move="attack", target="f1")["events"]) == 9


def test_eng12_a_bystander_the_spell_fells_does_not_strike(force: Any) -> None:
    sim = fight(character("chain_lightning"), "strike", "heavy", foes=(HOUND, RAT))
    force(Outcome.SUCCESS)  # Stops the Hound's blow; the chain fells the Rat.
    done = move(sim, move="attack", target="f1", skill="chain_lightning")
    assert left(sim) == [1, 0] and damage(done["events"]) == 0


def test_eng12_a_foe_that_gives_in_at_a_cost_does_not_strike(force: Any) -> None:
    sim = fight(character(), "strike", "guard", foes=(RAT, HOUND))
    force(AT_COST)
    done = move(sim, move="settle", target="f1")
    assert left(sim) == [0, 2] and damage(done["events"]) == 0


def test_eng12_a_foe_a_guard_brings_down_does_not_strike(force: Any) -> None:
    """Early Harvest wards and lands the waiting blast at once, before the blows."""
    sim = foes(pair("delayed_blast", "early_harvest"), 3, 3)
    force(Outcome.FAILURE)  # The ward lets most of a blow through, and what waits comes on any roll.
    ward(sim, "delayed_blast")
    one = sum(blow_percent(armed(sim).state, RULES.data, f) for f in sim.state.fight.foes[1:])  # type: ignore[union-attr]
    done = ward(sim, "early_harvest")
    assert left(sim) == [0, 3]
    through = one * (100 - done["result"]["block_percent"]) // 100  # The second foe's blow alone.
    assert damage(done["events"]) == RULES.data.combat.blow_cost(1, through) > 0


@pytest.mark.parametrize("outcome", list(Outcome))
@pytest.mark.parametrize("skill", [None, "chain_lightning"])
def test_eng12_the_card_and_the_turn_agree_on_who_strikes(
    force: Any, outcome: Outcome, skill: str | None
) -> None:
    sim = fight(character("chain_lightning"), "strike", "strike", foes=(RAT, RAT))
    known = next((s for s in RULES.data.skills if s.id == skill), None)
    points = sum(foretell(sim.state, RULES, "f1", outcome, known)[1].values())
    force(outcome)
    done = move(sim, move="attack", target="f1", **({"skill": skill} if skill else {}))
    assert damage(done["events"]) == (RULES.data.combat.blow_cost(1, points) if points else 0)
