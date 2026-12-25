"""Beast's two paths: frenzy, and hunger (docs/specs/affinity-own.md J4; MP3.S6, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import beast
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import sheet_words
from tests.engine import test_own
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no, rest
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
FRENZY = ("build_frenzy", "release_frenzy")
HUNGER = ("devour", "savage_bite")
THREE = (*TWO, HOUND)


def attack(sim: Simulation, skill: str | None = None, target: str = "f1") -> dict[str, Any]:
    sim.state.wounds = 30  # Room for every heal, and no blow brings the character down.
    return move(armed(sim), move="attack", target=target, **({"skill": skill} if skill else {}))


def guard(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    sim.state.wounds = 30
    return move(armed(sim), move="guard", **({"skill": skill} if skill else {}))


def frenzy(sim: Simulation) -> int:
    return the(sim).counts.get("frenzy", 0)


def enraged(sim: Simulation, held: int) -> Simulation:
    sim.emit("count_changed", {"count": "frenzy", "to": held, "tag": "set by the test"})
    return sim


def bonus(sim: Simulation) -> dict[str, int]:
    return dict(own.attack_bonuses(sim.state, DATA, "attack"))


def healed(done: dict[str, Any]) -> list[int]:
    return [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"]


def part(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


# Frenzy -----------------------------------------------------------------------------------------------------


def test_frenzy_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*FRENZY, "rending_claws", "water_lash", hits=30)
    assert bonus(sim) == {}
    for held, skill in ((1, None), (2, "rending_claws"), (3, "water_lash"), (3, None)):  # Any clean hit.
        done = attack(sim, skill)
        assert frenzy(sim) == held and bonus(sim) == {"Frenzy": 7 * held}
    enraged(sim, 1)
    done = attack(sim)
    assert "Frenzy: 2 of 3" in ledger_lines(done["events"], DATA)
    assert done["result"]["summary"].count("Frenzy: 2 of 3") == 1
    for outcome in (MISS, COST):  # Attacking keeps it, hit or miss.
        force(outcome)
        attack(sim)
        assert frenzy(sim) == 2
    force(HIT)
    done = move(armed(sim, "guard"), move="attack", target="f1")
    assert struck(done) == 0 and frenzy(sim) == 2  # A guard took the hit.
    done = guard(sim)
    assert frenzy(sim) == 0
    assert "A turn without an attack. Frenzy: 0 of 3" in ledger_lines(done["events"], DATA)


def test_a_second_move_that_attacks_keeps_the_frenzy(force: Any) -> None:
    force(HIT)
    sim = enraged(facing(*FRENZY, "blood_scent"), 2)
    move(armed(sim), move="flee", skill="blood_scent")
    assert frenzy(sim) == 2
    attack(sim)
    assert frenzy(sim) == 3


def test_frenzy_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*FRENZY, hits=30)
    attack(sim, "build_frenzy")
    assert frenzy(sim) == 2
    done = attack(sim, "release_frenzy")
    assert struck(done) == 4 and frenzy(sim) == 0  # An Uncommon Strike's 2, and 2 more. It adds none.
    enraged(sim, 1)
    assert struck(attack(sim, "release_frenzy")) == 2 and frenzy(sim) == 2  # Nothing to spend: a plain hit.
    enraged(sim, 3)
    force(MISS)
    attack(sim, "release_frenzy")
    assert frenzy(sim) == 3


# Hunger -----------------------------------------------------------------------------------------------------


def test_hunger_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*HUNGER, foes=THREE, hits=1)
    why = no(sim, "fight_move", move="guard", stat="vigor", skill="devour")
    assert why == "there is no foe you brought down left to eat" and sim.state.stamina_spent == 0
    attack(sim)
    assert the(sim).foes[0].hits_left == 0 and "A fallen foe to eat" in own.chips(sim.state, DATA)
    assert sim.state.meals == 0 and bonus(sim) == {}
    done = guard(sim, "devour")
    assert sim.state.meals == 1 and bonus(sim) == {"Hunger": 7} and healed(done) == [part(sim, 8)]
    assert "Brute is eaten. Meals: 1 of 3" in ledger_lines(done["events"], DATA)
    assert done["result"]["summary"].count("Meals: 1 of 3") == 1
    assert "Meals 1 of 3" in own.chips(sim.state, DATA)
    assert no(sim, "fight_move", move="guard", stat="vigor", skill="devour").startswith("there is no foe")


def test_hunger_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*HUNGER, foes=THREE, hits=5)
    done = attack(sim, "savage_bite")
    assert struck(done) == 2 and healed(done) == [part(sim, 4)] and sim.state.meals == 0
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="savage_bite")
    the(sim).foes[0].hits_left = 2
    done = attack(sim, "savage_bite")
    assert sim.state.meals == 1 and healed(done) == [part(sim, 4)]
    assert no(sim, "fight_move", move="guard", stat="vigor", skill="devour").startswith("there is no foe")
    force(MISS)
    assert healed(attack(sim, "savage_bite", "f2")) == [] and sim.state.meals == 1


def test_no_more_than_three_meals_and_devour_heals_all_the_same(force: Any) -> None:
    force(HIT)
    sim = facing(*HUNGER, foes=THREE, hits=1)
    sim.emit("meal_eaten", {"to": 3, "tag": "set by the test"})
    attack(sim)
    done = guard(sim, "devour")
    assert sim.state.meals == 3 and healed(done) == [part(sim, 8)] and of(done["events"], "meal_eaten") == []
    assert "Brute is eaten." in done["result"]["summary"]


@pytest.mark.parametrize(("skills", "meals"), [(("devour",), 1), (("savage_bite",), 0)])
def test_winning_with_a_foe_uneaten_gives_one_meal(force: Any, skills: tuple[str, ...], meals: int) -> None:
    force(HIT)
    sim = facing(*skills, foes=TWO, hits=1)
    attack(sim)
    the(sim).foes[1].hits_left = 1
    done = attack(sim, None, "f2")
    assert sim.state.fight is None and sim.state.meals == meals  # One, though two lay there; no healing.
    assert healed(done) == [] and ("Meals: 1 of 3" in done["result"]["summary"]) == bool(meals)


def test_a_foe_bitten_down_last_is_no_second_meal(force: Any) -> None:
    force(HIT)
    sim = facing(*HUNGER, hits=1)
    attack(sim, "savage_bite")
    assert sim.state.fight is None and sim.state.meals == 1


def test_whose_fall_it_was(force: Any) -> None:
    """Your wolf's, or a bleeding you left: yours. The companion's: not."""
    for source, yours in (("body", True), ("own", True), ("bleeding", True), ("companion", False)):
        sim = facing(*HUNGER, foes=TWO, hits=1)
        sim.emit("foe_hit", {"foe": "f1", "name": "Brute", "hits": 1, "damage": 35, "source": source})
        beast._find_prey(sim)
        assert ("A fallen foe to eat" in own.chips(sim.state, DATA)) == yours, source


def test_the_wolfs_kill_can_be_eaten(force: Any) -> None:
    force(HIT)
    sim = facing(*HUNGER, "call_a_wolf", foes=TWO, hits=1)
    guard(sim, "call_a_wolf")
    for _ in range(3):
        if the(sim).foes[0].hits_left:
            guard(sim)
    assert the(sim).foes[0].hits_left == 0
    guard(sim, "devour")
    assert sim.state.meals == 1


def test_meals_last_until_a_full_rest_and_replay_the_same(force: Any) -> None:
    force(HIT)
    sim = facing(*HUNGER, hits=1)
    attack(sim)
    row = next(s for s in DATA.skills if s.id == "devour")
    assert "Meals: 1 of 3, until a full rest." in sheet_words(sim.state, DATA, row)
    assert replay(sim.events).meals == 1
    fight(sim, "strike", foes=(BRUTE,))
    assert bonus(sim) == {"Hunger": 7}
    the(sim).foes[0].hits_left = 1
    attack(sim)
    assert sim.state.meals == 2
    rest(sim)
    assert sim.state.meals == 0 and "Meals" not in sheet_words(sim.state, DATA, row)
    old = sim.state.model_dump()
    del old["meals"]
    assert GameState.model_validate(old).meals == 0


# Both -------------------------------------------------------------------------------------------------------


def test_beast_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    for together in (True, False):
        sim = enraged(facing(*FRENZY, *HUNGER, foes=THREE, hits=1), 2)
        if not together:
            monkeypatch.setattr(beast, "met", lambda state, data, affinity: False)
        attack(sim)
        assert frenzy(sim) == 3 and bonus(sim) == {"Frenzy": 21}
        guard(sim, "devour")
        assert frenzy(sim) == (3 if together else 0) and sim.state.meals == 1
        guard(sim)
        assert frenzy(sim) == 0  # Any other guard costs it.


def test_beast_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("rending_claws", "thick_hide", foes=TWO, hits=1)
    test_own.attack(sim, "rending_claws")
    assert frenzy(sim) == 0 and bonus(sim) == {} and the(sim).foes[0].own == {}
    sim.emit("meal_eaten", {"to": 2, "tag": "set by the test"})
    assert bonus(sim) == {}  # Meals held from before, with the path left behind.
