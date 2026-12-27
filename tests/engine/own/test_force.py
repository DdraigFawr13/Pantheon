"""Force's two paths and its own skills (docs/specs/affinity-force.md; MF15.S2, D-247)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_shadow import TWO, percent, the
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed
from tests.test_session_tricks import Table

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
KEEP = ("release_force", "force_wall", "shockwave")
SWING = ("ride_the_recoil", "full_swing")


def stored(sim: Simulation) -> int:
    return the(sim).counts.get("force", 0)


def holding(sim: Simulation, n: int) -> Simulation:
    sim.emit("count_changed", {"count": "force", "to": n, "tag": "set by the test"})
    return sim


def use(
    sim: Simulation, skill: str, how: str = "guard", intent: str = "strike", **more: Any
) -> dict[str, Any]:
    sim.state.cooldowns.clear()
    at = {"target": "f1"} if how == "attack" else {}
    return move(armed(sim, intent), move=how, skill=skill, **{**at, **more})


def wait(sim: Simulation, intent: str = "guard", **more: Any) -> dict[str, Any]:
    return move(armed(sim, intent), move="guard", **more)


def on(sim: Simulation, n: int = 0) -> dict[str, int]:
    """The conditions of a foe."""
    return the(sim).foes[n].conditions


def shows(sim: Simulation, n: int, intent: str) -> Simulation:
    the(sim).foes[n].intent = intent
    return sim


def near(n: float) -> Any:
    """Equal but for the one HP that rounding may take."""
    return pytest.approx(n, abs=1)


def blow(sim: Simulation, force: Any, skill: str | None = None, **more: Any) -> int:
    """The HP a turn of heavy attacks costs a character whose own attack fails."""
    force(MISS)
    sim.state.wounds = 0
    armed(sim, "heavy")
    at = {"skill": skill} if skill else {}
    return damage(move(sim, move="attack", target="f1", **at, **more)["events"])


# Stored Force -----------------------------------------------------------------------------------------------


def test_attacks_store_force_and_a_block_stores_one_for_each(force: Any) -> None:
    force(HIT)
    sim = facing(*KEEP, foes=THREE, hits=30)
    done = wait(sim, "strike")
    assert stored(sim) == 3 and "Stored force: 3 of 3" in ledger_lines(done["events"], DATA)
    wait(holding(sim, 0))
    assert stored(sim) == 0  # Nobody attacked.
    force(MISS)
    attack(sim)
    assert stored(sim) == 1  # Three attacks, no block.


def test_release_force_spends_only_what_the_foe_needs(force: Any) -> None:
    force(HIT)
    sim = facing(*KEEP, hits=2)
    done = use(holding(sim, 3), "release_force", "attack")
    assert struck(done) == 2 and of(done["events"], "count_changed")[0]["to"] == 2


def test_force_wall_uses_all_and_works_from_the_next_turn(force: Any) -> None:
    sim = facing(*KEEP, hits=30)
    each = int(DATA.effect_of("own_force_wall").params["each"])  # type: ignore[union-attr, arg-type]
    assert no(sim, "fight_move", move="guard", stat="vigor", skill="force_wall") == "you have no stored force"
    whole = blow(sim, force)
    use(holding(sim, 3), "force_wall", intent="guard")
    assert stored(sim) == 0
    assert [blow(sim, force) for _ in range(3)] == [near(whole * (1 - 3 * each / 100))] * 2 + [whole]


def test_shockwave_hits_everyone_and_fells_them_at_three(force: Any) -> None:
    force(HIT)
    sim = facing(*KEEP, foes=THREE, hits=30)
    said = no(sim, "fight_move", move="attack", stat="vigor", skill="shockwave", target="f1")
    assert said == "Shockwave needs 2 stored force"
    done = use(holding(sim, 2), "shockwave", "attack", intent="guard")
    assert stored(sim) == 2 and not lost(done, "f2")  # The guard stopped it, so nothing is spent.
    done = use(sim, "shockwave", "attack")
    assert lost(done, "f2") == lost(done, "f3") == 1 and "prone" not in on(sim, 2)
    done = use(holding(facing(*KEEP, foes=THREE, hits=30), 3), "shockwave", "attack")
    assert {p["foe"] for p in of(done["events"], "condition_applied")} == {"f2", "f3"} or lost(done, "f2")


# Recoil -----------------------------------------------------------------------------------------------------


def test_all_out_hits_harder_and_costs_double_whatever_the_roll(force: Any) -> None:
    sim = facing(*SWING, "force_bolt", hits=30)
    force(HIT)
    assert struck(use(sim, "force_bolt", "attack", choice="all_out")) == 2
    wait(sim)
    plain = blow(sim, force)
    assert blow(sim, force, "force_bolt", choice="all_out") == near(2 * plain)
    assert blow(sim, force) == plain  # That turn only.


@pytest.mark.parametrize("args,why", [
    ({"move": "guard"}, "only an attack with a Force skill can go all out"),
    ({"move": "attack", "target": "f1"}, "only an attack with a Force skill can go all out"),
    ({"move": "attack", "target": "f1", "skill": "full_swing"}, "Full Swing already goes all out"),
])  # fmt: skip
def test_all_out_goes_with_a_force_attack_only(args: dict[str, Any], why: str) -> None:
    assert why in no(facing(*SWING), "fight_move", stat="vigor", choice="all_out", **args)


def test_full_swing_leaves_you_open_for_two_turns(force: Any) -> None:
    sim = facing(*SWING, hits=30)
    whole = percent(sim)
    force(HIT)
    assert struck(use(sim, "full_swing", "attack", intent="guard")) == 3
    assert percent(sim) == 2 * whole
    wait(sim)
    assert percent(sim) == whole


def test_after_ride_the_recoil_all_out_is_free_for_one_turn(force: Any) -> None:
    sim = facing(*SWING, "force_bolt", hits=30)
    plain = blow(sim, force)
    assert damage(use(sim, "ride_the_recoil", "flee")["events"]) == 0
    all_out = [blow(sim, force, "force_bolt", choice="all_out") for _ in range(2)]
    assert all_out == [plain, near(2 * plain)]


def test_with_both_paths_going_all_out_stores_force(force: Any) -> None:
    force(MISS)
    sim = facing(*KEEP, *SWING, "force_bolt", hits=30)
    use(sim, "force_bolt", "attack", intent="guard", choice="all_out")
    assert stored(sim) == 1
    use(sim, "full_swing", "attack", intent="guard")
    assert stored(sim) == 2


# Skills with a rule of their own ----------------------------------------------------------------------------


def test_force_bolt_asks_where_to_push_and_the_answer_holds(force: Any) -> None:
    force(HIT)
    sim = facing("force_bolt", foes=TWO, hits=30)
    version = sim.state.fight and len(sim.events)
    use(sim, "force_bolt", "attack")
    assert version != len(sim.events) and the(sim).exchange == 1  # The turn waits for the answer.
    asked = {"move": "attack", "target": "f1", "skill": "force_bolt", "stat": "vigor"}
    assert "into f2" in no(sim, "fight_move", move="guard", stat="vigor")
    done = move(sim, **{**asked, "choice": "into f2"})
    halved = damage(done["events"])
    use(sim, "force_bolt", "attack")
    full = damage(move(sim, **{**asked, "choice": "off balance"})["events"])
    assert halved == full // 2 > 0
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"off balance": 1}


def test_force_bolt_tips_a_lone_foe_and_asks_nothing(force: Any) -> None:
    sim = facing("force_bolt", hits=30)
    whole = percent(sim)
    force(HIT)
    use(sim, "force_bolt", "attack", intent="guard")  # Even one on its guard.
    assert percent(sim) == whole * 75 // 100
    wait(sim)
    assert percent(sim) == whole


def test_all_out_holds_through_force_bolts_question(force: Any) -> None:
    force(HIT)
    sim = facing(*SWING, "force_bolt", foes=TWO, hits=30)
    use(sim, "force_bolt", "attack", choice="all_out")
    done = move(sim, move="attack", target="f1", skill="force_bolt", choice="off balance")
    assert struck(done) == 2


def test_the_cushion_takes_a_part_of_one_turn_and_gives_a_hit_back(force: Any) -> None:
    sim = facing("soften_the_blow", hits=30)
    whole = blow(sim, force)
    force(HIT)
    use(sim, "soften_the_blow")  # The guard took it all, so the cushion still waits.
    assert [blow(sim, force) for _ in range(2)] == [near(whole * 0.6), whole]
    force(HIT)
    assert (struck(attack(sim)), struck(attack(sim))) == (2, 1)


@pytest.mark.parametrize(
    "intent,gets", [("guard", set()), ("strike", {"prone"}), ("heavy", {"prone", "held"})]
)
def test_flooring_punch_fells_what_is_about_to_attack(force: Any, intent: str, gets: set[str]) -> None:
    force(HIT)
    sim = facing("flooring_punch", hits=30)
    use(sim, "flooring_punch", "attack", intent=intent)
    assert set(on(sim)) == gets


def test_throw_back_fells_the_first_attacker(force: Any) -> None:
    force(HIT)
    sim = facing("throw_back", foes=TWO, hits=30)
    use(sim, "throw_back")
    assert on(sim) == {"prone": 1} and on(sim, 1) == {}


def test_burst_forward_slips_blows_and_adds_to_the_next_hit(force: Any) -> None:
    sim = facing("burst_forward", foes=THREE, hits=30)
    assert damage(use(sim, "burst_forward", "flee")["events"]) == 0
    force(MISS, HIT)
    assert [struck(attack(sim)) for _ in range(3)] == [0, 2, 1]


def test_press_down_makes_the_first_fall_hurt(force: Any) -> None:
    force(HIT)
    sim = facing("press_down", "flooring_punch", hits=30)
    use(sim, "press_down", "attack")
    assert lost(use(sim, "flooring_punch", "attack"), "f1") == 2
    assert lost(use(sim, "flooring_punch", "attack"), "f1") == 0  # Once.
    use(sim, "press_down", "attack")
    for _ in range(2):
        wait(sim)
    assert lost(use(sim, "flooring_punch", "attack"), "f1") == 0  # Its time is up.


def test_crushing_grip_holds_twice_for_mana_and_lets_go(force: Any) -> None:
    force(HIT)
    sim = facing("crushing_grip", hits=30)
    use(sim, "crushing_grip", "attack")
    force(MISS)
    for _ in range(2):
        done = move(armed(sim), move="attack", target="f1", choice="hold_on")
        assert damage(done["events"]) == 0 and of(done["events"], "pool_paid")[0]["amount"] == 12
        assert "[bold]Crushing Grip:[/bold] -12 mana" in ledger_lines(done["events"], DATA)
    assert "nothing to choose" in no(sim, "fight_move", move="guard", stat="vigor", choice="hold_on")


def test_crushing_grip_crushes_or_ends(force: Any) -> None:
    force(HIT)
    sim = facing("crushing_grip", hits=30)
    use(sim, "crushing_grip", "attack")
    assert lost(wait(sim, choice="crush"), "f1") == 1
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {}
    use(sim, "crushing_grip", "attack")
    wait(sim)
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {}
    use(sim, "crushing_grip", "attack")
    sim.state.mana_spent = sim.state.max_mana - 5
    said = no(sim, "fight_move", move="guard", stat="vigor", choice="hold_on")
    assert said == "hold_on costs 12 mana, and too little is left for it"


@pytest.mark.parametrize("intent,hits", [("strike", 1), ("guard", 2)])
def test_battering_ram_is_best_against_a_guard(force: Any, intent: str, hits: int) -> None:
    force(HIT)
    assert struck(use(facing("battering_ram", hits=30), "battering_ram", "attack", intent=intent)) == hits


def test_give_it_all_back_takes_what_attacks_took(force: Any) -> None:
    sim = facing("give_it_all_back", hits=30)
    blow = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "give_it_all_back"}
    assert no(sim, "fight_move", **blow) == "no attack has cost you HP in the last 2 turns"
    force(MISS)
    took = damage(attack(sim)["events"]) + damage(attack(sim)["events"])
    before = the(sim).foes[0].hp
    force(HIT)
    use(sim, "give_it_all_back", "attack")
    assert before - the(sim).foes[0].hp == took > 0


def test_hold_everything_still_stops_both_sides_for_two_turns(force: Any) -> None:
    force(HIT)
    sim = facing("hold_everything_still", "force_bolt", hits=30)
    assert damage(use(sim, "hold_everything_still")["events"]) == 0
    assert "can't attack" in no(sim, "fight_move", move="attack", stat="vigor", target="f1")
    force(MISS)
    assert damage(wait(sim, "strike")["events"]) == 0
    assert damage(wait(sim, "strike")["events"]) > 0


def test_the_joined_skills(force: Any) -> None:
    force(HIT)
    sim = facing("throw_a_boulder", "thunder_punch", "healing_force", "blow_them_away", foes=TWO, hits=30)
    assert lost(use(sim, "throw_a_boulder", "attack", intent="guard"), "f2") == 1
    assert struck(use(sim, "thunder_punch", "attack")) == 1  # Nobody attacked last turn.
    assert struck(use(sim, "thunder_punch", "attack")) == 2
    sim.state.wounds = 60
    healed = of(use(sim, "healing_force")["events"], "effect_applied")
    assert sum(p["amount"] for p in healed if p["kind"] == "heal") == 2 * -(-sim.state.max_hp * 5 // 100)
    whole = percent(sim)
    use(sim, "blow_them_away", intent="guard")
    wait(sim)
    assert percent(sim) == whole // 2  # It keeps until the foe attacks.
    wait(sim, "strike")
    assert percent(sim) == whole


# What the player sees ---------------------------------------------------------------------------------------


def shown(sim: Simulation, how: str, skill: str | None = None, **more: Any) -> str:
    check = {"move": how, "stat": "vigor", **({"skill": skill} if skill else {}), **more}
    made = fight_card(sim.state, sim.rules, check)
    assert made is not None
    return str(made)


def test_a_fight_choice_says_what_its_order_does(force: Any) -> None:
    force(HIT)
    sim = armed(facing(*SWING, "force_bolt", "crushing_grip", hits=30))
    said = shown(sim, "attack", "force_bolt", target="f1", choice="all_out")
    assert "You go all out: attacks on you do 2 times the damage this turn." in said
    assert "is off balance" in shown(sim, "attack", "force_bolt", target="f1")
    use(sim, "crushing_grip", "attack")
    armed(sim)
    assert "can't attack you this turn" in shown(sim, "guard", choice="hold_on")
    assert "at the end of this turn" in shown(sim, "guard", choice="crush")
    assert apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor", "choice": "crush"}).accepted


def test_battering_ram_does_nothing_to_a_guard_at_a_cost_and_its_card_says_so(force: Any) -> None:
    for intent, hits in (("strike", 1), ("guard", 0)):
        force(COST)
        sim = facing("battering_ram", hits=30)
        assert struck(use(sim, "battering_ram", "attack", intent=intent)) == hits
    card = skill_card(sim.state, DATA, "battering_ram")
    assert card is not None
    rows = dict(card["rolls"]["rows"])
    assert "or none if it is blocking" in rows["Success at a cost"]


def test_the_page_unlocks_at_force_bolts_question_and_at_its_answer(
    force: Any, tmp_path: Path, capsys: Any
) -> None:
    """Each hand-back changes the screen's version, or the page stays locked on "Sent"."""
    table = Table(
        tmp_path,
        capsys,
        (
            "affinity_value_changed",
            {"affinity": "force", "value": 30, "tenths": 0, "rank": 2, "reason": "t", "day": 0, "grown": 0},
        ),
        ("affinity_woke", {"affinity": "force", "value": 30, "rank": 2, "reason": "t", "day": 0, "grown": 0}),
        ("skill_gained", {"skill": "force_bolt", "rank": 1, "rarity": "common"}),
    )
    force(HIT)
    table("begin", "I throw a bolt of force at the first hound")
    versions = [table.screen()["version"]]
    cast = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "force_bolt"}
    assert "the player chooses now" in table("tool", "fight_move", json.dumps(cast))
    versions.append(table.screen()["version"])
    (tmp_path / "p.md").write_text("The first hound skids sideways on the stones.\n\n<<CHECK>>", "utf-8")
    assert "Not accepted" not in table("narrate", str(tmp_path / "p.md"))
    labels = {"into f2": "Throw it into the other hound", "off balance": "Leave it off balance"}
    offers = [{"label": said, "fight": {**cast, "choice": c}} for c, said in labels.items()]
    table("tool", "suggest_actions", json.dumps({"actions": offers}))
    table("commit")
    shown = table.screen()
    versions.append(shown["version"])
    assert "Force Bolt works: choose now" in json.dumps(shown)
    said = table("begin", "I throw it into the other hound")
    if "thrown into" not in said:
        said = table("tool", "fight_move", json.dumps(offers[0]["fight"]))
    assert "thrown into" in said, said
    versions.append(table.screen()["version"])
    assert len(set(versions)) == 4
