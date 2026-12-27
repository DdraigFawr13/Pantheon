"""D-223, MF8.S6: the cards the blind tester found wrong or unclear (blind playtest of 2026-12-24)."""

from typing import Any

import pytest

from pantheon.engine import affinity, rare_foes
from pantheon.engine.checks import Outcome
from pantheon.engine.state import Action
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import _signatures, apply_tool, weavable
from pantheon.ui.cli import cards, fight_cards
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_magic import DATA, force, move
from tests.engine.test_rare_foes_d208 import fight, foe, go, lost, show
from tests.engine.test_rare_foes_d208 import made as character
from tests.test_rules_cards import check_text, somebody
from tests.test_skill_cards import facing, results
from tests.test_skill_cards import foe as plain_foe
from tests.test_skills_rework_s3 import CANON

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NONE = "No foe attacks you this turn."
MOVES: tuple[dict[str, Any], ...] = (
    {"move": "attack", "target": "f2"},
    {"move": "guard"},
    {"move": "flee"},
    {"move": "study", "target": "f1"},
    {"move": "settle", "target": "f1"},
)


def option(sim: Simulation, **check: Any) -> cards.Card:
    made = fight_cards.fight_card(sim.state, CANON, {"stat": "vigor", "skill": None, **check})
    assert made is not None, check
    check_text({**made, "lead": "A choice."}, somebody())  # The choice's own label is its lead.
    return made


def dancing(*intents: str) -> Simulation:
    sim = fight(character(3), *intents)
    go(sim, "lead_the_dance")
    show(sim, *intents)
    return sim


# F71: a rarer ability that is on turned every choice into shorthand -----------------------------------------


@pytest.mark.parametrize("check", MOVES, ids=lambda c: c["move"])
def test_f71_every_choice_keeps_its_clear_card_in_the_dance(check: dict[str, Any]) -> None:
    made = option(dancing("heavy", "guard"), **check)
    first = made["does"][0]
    text = cards.plain(cards.as_text(made))
    if check["move"] == "attack":
        assert "all of them attack and none of them blocks" in first and "is blocking" not in text
        assert "still attack" in results(made)["Success"]
    else:
        assert "none of them attacks you this turn" in first and "still attack" not in text
        assert NONE not in made["does"]  # It is not said twice.
        assert "full damage" not in text  # A guard has nothing to block.


def test_f71_the_dance_does_what_the_attack_card_says(force: Any) -> None:
    sim = dancing("heavy", "guard")
    said = results(option(sim, move="attack", target="f2"))["Success"]
    before = foe(sim, 2).hp
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f2")
    left = foe(sim, 2).hp
    assert said.startswith(f"{foe(sim, 2).name} loses {before - left} HP ({left} left).")
    assert before > left and lost(done) > 0


def test_f71_a_forbidden_move_says_what_it_costs(force: Any) -> None:
    sim = fight(character(3), "guard", "guard")
    go(sim, "one_law", choice="striking")
    show(sim, "guard", "guard")
    cost = rare_foes.breach_cost(sim.state, DATA, "attack")
    assert option(sim, move="attack", target="f1")["does"][0] == (
        f"This is forbidden now, so it costs you {cost} HP."
    )
    assert "forbidden" not in cards.as_text(option(sim, move="guard"))
    force(Outcome.FAILURE)
    assert lost(move(sim, move="attack", target="f1")) == cost > 0


# F69: the ability's own words, and only on a move it fits ---------------------------------------------------


def _offer(sim: Simulation, fight: dict[str, Any]) -> Any:
    others = [
        {"label": "Raise your guard", "fight": {"move": "guard", "stat": "vigor"}, "cost": "their blows"},
        {"label": "Run for the gate", "fight": {"move": "flee", "stat": "agility"}},
    ]
    return apply_tool(sim, "suggest_actions", {"actions": [{"label": "Lead them", "fight": fight}, *others]})


def test_f69_a_choice_that_is_a_rarer_ability_shows_its_card() -> None:
    sim = fight(character(3), "heavy", "heavy")
    sim.emit("rare_learned", {"skill": "lead_the_dance", "name": "x", "rarity": "epic", "ready": True})
    used = {"rare": {"skill": "lead_the_dance"}, "stat": "presence"}
    refused = _offer(sim, {**used, "move": "settle", "target": "f1"})
    assert not refused.accepted and "is the whole move: use move rare" in str(refused.reason)
    taken = _offer(sim, {**used, "move": "rare"})
    assert taken.accepted, taken.reason
    first = sim.state.suggested[0]
    assert (first.rare, first.check) == ("lead_the_dance", None)
    made = fight_cards.option_card(sim.state, CANON, first)
    assert made is not None and "you" in cards.as_text(made) and made["facts"][0][0] == "Limit"
    assert fight_cards.option_card(sim.state, CANON, Action(label="Wait")) is None


def test_f69_one_on_top_of_a_move_says_the_move_comes_too() -> None:
    sim = fight(character(3), "heavy", "heavy")
    check = {"move": "attack", "target": "f1", "rare": {"skill": "fall_upward"}}
    assert option(sim, **check)["does"][-1] == fight_cards.ON_TOP
    check["rare"] = {"skill": "false_death"}  # It ends the fight.
    assert fight_cards.ON_TOP not in option(sim, **check)["does"]


# F18: a move that no foe answers ----------------------------------------------------------------------------


@pytest.mark.parametrize("check", MOVES, ids=lambda c: c["move"])
def test_f18_no_choice_threatens_an_attack_before_the_second_move(check: dict[str, Any]) -> None:
    sim = facing(None, plain_foe(), plain_foe(2))
    assert sim.state.fight is not None
    before = cards.as_text(option(sim, **check))
    sim.state.fight.free_move = True
    made = option(sim, **check)
    text = cards.as_text(made)
    assert made["does"][0].startswith("You get one more move after this one.")
    assert "still attack" not in text and "can't attack you this turn" not in text and NONE not in text
    assert check["move"] == "guard" or "No foe attacks you after this move." in text
    assert "one more move" not in before


# F227: a foe that pays nothing says so ----------------------------------------------------------------------


def test_f227_settling_the_foe_a_companion_brought_promises_no_experience() -> None:
    sim = facing(None, plain_foe(), plain_foe(2, extra=True))
    pays, not_ = (option(sim, move="settle", target=t)["does"][0] for t in ("f1", "f2"))
    assert "as much experience as for beating them" in pays
    assert "pays no experience and no loot" in not_ and "as much experience" not in not_


# F10: a long spell's own changes are no weave ---------------------------------------------------------------


def test_f10_no_affinity_lists_a_change_twice_or_one_of_a_long_spell() -> None:
    names = {e.affinity for e in DATA.effects if e.affinity}
    state = somebody(affinities=dict.fromkeys(names, 3), affinity_values=dict.fromkeys(names, 50))
    assert len(weavable(state, DATA)) > 10
    for rows in weavable(state, DATA).values():
        told = [name for _, name, _ in rows]
        assert len(told) == len(set(told))
        assert not [i for i, _, _ in rows if i.startswith(("own_", "long_"))]
    assert "long_" not in _signatures(DATA, "binding")
    skill = next(s for s in DATA.skills if s.affinity == "binding")
    why = affinity.weave_refusal(state, DATA, skill, ["long_written_ring"])
    assert why is not None and "is not a change" in why


# F73, F190, F142: Ledger lines ------------------------------------------------------------------------------


def _said(kind: str, **payload: Any) -> str:
    return ledger_lines([(kind, payload)], DATA)[0]


def test_f190_loot_names_where_it_was_found_on_old_turns_too() -> None:
    assert _said("loot_granted", source="The Shroud Room") == "[bold]Loot[/bold] from the Shroud Room:"
    old = "rift_floor:small_rift_1:1"
    assert _said("loot_granted", source=old).endswith("from floor 1 of the rift:")
    assert _said("currency_changed", delta_cp=5, reason=old) == "+5 copper (floor 1 of the rift)"
    assert _said("item_changed", item="rat_pelt", quantity=1, reason="rift_core:x").endswith(
        "(the rift's core)"
    )
    bounty = _said("loot_granted", source="bounty:Clear the Stair's mouth")
    assert bounty.endswith('from the bounty "Clear the Stair\'s mouth":')


def test_f73_nobody_who_was_beaten_leaves_remains() -> None:
    assert _said("loot_granted", source="Aubrey Lisle's remains").endswith("from Aubrey Lisle:")


def test_f142_a_clock_says_which_way_it_moved() -> None:
    clock = {"name": "The Toll War", "segments": 6, "filled": False}
    assert _said("clock_advanced", **clock, value=1, was=2) == "The Toll War eases: 1 of 6, was 2"
    assert _said("clock_advanced", **clock, value=3, was=2) == "The Toll War moves: 3 of 6, was 2"
    assert _said("clock_advanced", **clock, value=3) == "The Toll War moves: 3 of 6"
