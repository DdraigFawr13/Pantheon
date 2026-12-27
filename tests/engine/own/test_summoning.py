"""Summoning's two paths and its own skills (docs/specs/affinity-conjuring-summoning.md; MF15.S8, D-247)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import effects, own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import summoning
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Body
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.fight_cards import fight_card
from tests.engine import one_talent
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_force import on, shown, shows, use, wait
from tests.engine.own.test_shadow import TWO, percent, the
from tests.engine.test_adapted_s6 import luck
from tests.engine.test_magic import DATA, damage, force, move
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed
from tests.test_session_tricks import Table

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force", "luck"]  # The fixtures are imported so pytest finds them here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
YOURS = ("summon_giant", "summon_hunter", "send_it_forward", "fight_as_one")
WAY = ("quick_imp", "horned_charger", "distant_dragon", "call_it_closer")


def chips(sim: Simulation) -> str:
    return " | ".join(own.chips(sim.state, DATA))


def uses(sim: Simulation) -> int:
    return the(sim).own.get(summoning.USES, 0)


def due(sim: Simulation) -> int:
    return the(sim).own.get(summoning.DUE, 0)


def hurt(sim: Simulation, **more: Any) -> int:
    """The HP a turn of attacks costs a character whose own attack fails."""
    sim.state.wounds = 0
    return damage(move(armed(sim), move="attack", target="f1", **more)["events"])


def giant(sim: Simulation, skill: str = "summon_giant") -> Simulation:
    """Called in a turn in which nobody attacks."""
    use(sim, skill, intent="guard")
    return sim


# Your Creature ----------------------------------------------------------------------------------------------


def test_eng01_a_giant_halves_the_first_attack_twice_and_goes_home(force: Any) -> None:
    force(MISS)
    whole = hurt(facing(*YOURS, hits=30))
    sim = giant(facing(*YOURS, hits=30))
    assert uses(sim) == 2 and "Giant: protects you, can protect you 2 more times" in chips(sim)
    for left in (1, 0):
        assert hurt(sim) == pytest.approx(whole / 2, abs=1) and uses(sim) == left
    assert "Giant" not in chips(sim) and hurt(sim) == whole


def test_eng01_it_protects_from_one_attack_a_turn(force: Any) -> None:
    force(MISS)
    whole = hurt(facing(*YOURS, foes=TWO, hits=30))
    sim = giant(facing(*YOURS, foes=TWO, hits=30))
    assert hurt(sim) == pytest.approx(whole * 3 / 4, abs=1) and uses(sim) == 1


def test_eng01_an_order_holds_until_the_next_one(force: Any) -> None:
    force(MISS)
    whole = hurt(facing(*YOURS, hits=30))
    sim = giant(facing(*YOURS, hits=30))
    assert hurt(sim, choice="attack") == hurt(sim) == whole and uses(sim) == 2
    assert hurt(sim, choice="protect") < whole and uses(sim) == 1


@pytest.mark.parametrize(("skill", "every"), [("summon_giant", 5), ("summon_hunter", 2)])
def test_eng01_it_attacks_every_few_turns_when_told(force: Any, skill: str, every: int) -> None:
    force(MISS)
    sim = giant(facing(*YOURS, hits=30), skill)
    wait(sim, choice="attack")
    hits = [1 if n == 1 else struck(wait(sim)) for n in range(1, 1 + 2 * every)]
    assert [n for n, hit in enumerate(hits, 1) if hit and n > 1] == [every, 2 * every]


def test_eng01_no_order_without_a_creature_and_the_card_says_what_one_does(force: Any) -> None:
    force(MISS)
    sim = facing(*YOURS, hits=30)
    ask = {"move": "attack", "stat": "vigor", "target": "f1"}
    assert "nothing to choose" in no(sim, "fight_move", **ask, choice="attack")
    armed(giant(sim, "summon_hunter"))
    said = str(shown(sim, "attack", target="f1", choice="attack"))
    assert "Your hunter attacks in 1 turn" in said
    assert "It can do that 1 more time" in str(shown(sim, "attack", target="f1", choice="protect"))
    wait(sim)
    said = str(shown(sim, "attack", target="f1", choice="attack"))
    assert "Your hunter attacks at the end of this turn" in said


def test_eng01_a_new_creature_or_another_body_sends_the_old_one_home(force: Any) -> None:
    force(MISS)
    sim = giant(facing(*YOURS, hits=30))
    assert effects.helpers(the(sim))
    giant(sim, "summon_hunter")
    assert uses(sim) == 1 and "Giant" not in chips(sim)
    wolf = Body(effect="x", name="wolf", blows=2, max=2, since=0)
    sim.emit("body_changed", {"body": wolf.model_dump(), "tag": "a wolf"})
    wait(sim)
    assert not uses(sim) and the(sim).body is not None
    giant(sim)
    assert uses(sim) == 2 and the(sim).body is None


def test_eng01_send_it_forward_hits_and_keeps_every_attack_off(force: Any) -> None:
    force(MISS)
    sim = facing(*YOURS, hits=30)
    go = {"move": "flee", "stat": "vigor", "skill": "send_it_forward"}
    assert "no creature" in no(sim, "fight_move", **go, target="f1")
    giant(sim)
    assert "needs a target" in no(sim, "fight_move", **go)
    wait(sim, choice="attack")
    done = use(sim, "send_it_forward", "flee", target="f1", intent="heavy")
    assert struck(done) == 1 and damage(done["events"]) == 0 and uses(sim) == 2
    assert [struck(wait(sim)) for _ in range(5)] == [0, 0, 0, 0, 1]  # Counted anew.


def test_eng01_a_rush_at_a_foe_that_loose_magic_has_just_beaten_hits_nobody(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Talent goes first, and its stray spark may be all that the last foe had left (D-256)."""
    force(HIT)
    sim = giant(facing(*YOURS, hits=30))
    one_talent.hold(sim.state, "loose_magic")
    assert DATA.talents is not None and DATA.talents.wild[0].does == "hit"
    monkeypatch.setattr(RngStreams, "roll", lambda *_: 1)
    the(sim).foes[0].hits_left = 1
    use(sim, "send_it_forward", "flee", target="f1")
    assert sim.state.fight is None


def test_eng01_fight_as_one_hits_harder_beside_a_creature_that_attacks(force: Any) -> None:
    force(HIT)
    sim = facing(*YOURS, hits=30)
    assert struck(use(sim, "fight_as_one", "attack")) == 1
    giant(sim)
    assert struck(use(sim, "fight_as_one", "attack")) == 1
    assert struck(use(sim, "fight_as_one", "attack", choice="attack")) == 2


# On Its Way -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("skill", "turns", "hits"), [(WAY[0], 1, 1), (WAY[1], 2, 1), (WAY[2], 4, 2)])
def test_eng01_what_is_called_comes_some_turns_later(force: Any, skill: str, turns: int, hits: int) -> None:
    force(MISS)
    sim = facing(*WAY, hits=30)
    assert struck(use(sim, skill, intent="guard")) == 0
    again = {"move": "guard", "stat": "vigor", "skill": "quick_imp"}
    sim.state.cooldowns.clear()
    assert "on its way already" in no(sim, "fight_move", **again)
    assert [struck(wait(sim)) for _ in range(turns)] == [*([0] * (turns - 1)), hits]
    assert struck(wait(sim)) == 0


def test_eng01_a_charger_fells_every_foe_for_their_next_attack(force: Any) -> None:
    force(MISS)
    sim = facing(*WAY, foes=TWO, hits=30)
    whole = percent(sim)
    use(sim, "horned_charger", intent="guard")
    wait(sim)
    assert not on(sim)
    wait(sim)
    assert on(sim) == on(sim, 1) == {"prone": 1} and percent(sim) == whole // 2
    wait(sim)
    assert not on(sim)


def test_eng01_a_dragon_hits_the_others_too(force: Any) -> None:
    force(MISS)
    sim = facing(*WAY, foes=THREE, hits=30)
    use(sim, "distant_dragon", intent="guard")
    done = [wait(sim) for _ in range(4)][-1]
    assert [lost(done, f) for f in ("f1", "f2", "f3")] == [2, 1, 1]


def test_eng01_call_it_closer_saves_a_turn_on_a_hit(force: Any) -> None:
    force(HIT)
    sim = facing(*WAY, hits=30)
    ask = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "call_it_closer"}
    assert "nothing is on its way" in no(sim, "fight_move", **ask)
    use(sim, "distant_dragon", intent="guard")
    assert due(sim) == 4 and struck(use(sim, "call_it_closer", "attack")) == 1 and due(sim) == 2
    force(MISS)
    use(sim, "call_it_closer", "attack")
    assert due(sim) == 1 and "at the end of this turn" in chips(sim)
    force(HIT)
    assert struck(use(sim, "call_it_closer", "attack")) == 3


def test_eng01_with_both_paths_a_creature_that_protects_brings_the_other(force: Any) -> None:
    force(MISS)
    for skills, left in ((YOURS, 3), ((*YOURS, *WAY), 2)):
        sim = giant(facing(*skills, hits=30))
        sim.emit("own_changed", {"key": summoning.COMING, "to": "distant_dragon"})
        sim.emit("own_changed", {"key": summoning.DUE, "to": 4})
        hurt(sim)
        assert due(sim) == (left if skills != YOURS else 4)


# Skills with a rule of their own ----------------------------------------------------------------------------


def test_eng01_bats_turn_an_attack_on_another_foe(force: Any) -> None:
    force(HIT)
    sim = facing("bat_swarm", foes=TWO, hits=30)
    done = use(sim, "bat_swarm", "attack")
    assert (struck(done), lost(done, "f2")) == (1, 1)
    shows(armed(sim, "guard"), 1, "guard")
    done = move(sim, move="attack", target="f1", skill="bat_swarm")
    assert lost(done, "f2") == 0


def test_eng01_a_hit_at_a_cost_leaves_half_of_the_foes_attack(force: Any) -> None:
    force(Outcome.SUCCESS_AT_COST)
    whole = damage(move(facing(foes=TWO, hits=30), move="attack", target="f1")["events"])
    sim = facing("bat_swarm", foes=TWO, hits=30)
    done = use(sim, "bat_swarm", "attack")
    assert lost(done, "f2") == 0
    assert damage(done["events"]) == pytest.approx(whole * 3 / 4, abs=1)
    sim = facing("bat_swarm", hits=30)
    whole = percent(sim)
    use(sim, "bat_swarm", "attack")
    assert percent(armed(sim)) == whole


def test_eng01_a_worm_comes_up_next_turn_under_a_foe_or_you(force: Any) -> None:
    force(MISS)
    whole = hurt(facing("burrowing_worm", hits=30))
    sim = facing("burrowing_worm", foes=TWO, hits=30)
    ask = {"move": "guard", "stat": "vigor", "skill": "burrowing_worm"}
    assert "needs a target" in no(sim, "fight_move", **ask, choice="under a foe")
    use(sim, "burrowing_worm", choice="under a foe", target="f2", intent="guard")
    assert "comes up under" in chips(sim)
    done = move(armed(sim), move="attack", target="f1")
    assert lost(done, "f2") == 0 and damage(done["events"]) == pytest.approx(whole * 3 / 2, abs=1)
    assert not on(sim, 1) and "comes up" not in chips(sim)
    use(sim, "burrowing_worm", choice="under you", intent="guard")
    assert hurt(sim) == 0 and hurt(sim) > 0


def test_eng01_a_worm_whose_foe_is_down_takes_another(force: Any) -> None:
    force(MISS)
    sim = facing("burrowing_worm", foes=TWO, hits=30)
    use(sim, "burrowing_worm", choice="under a foe", target="f1", intent="guard")
    the(sim).foes[0].hp = 0
    done = move(armed(sim), move="attack", target="f2")
    assert "The worm comes up under" in str(done["result"])


@pytest.mark.parametrize(("choice", "gets"), [("weapon", "disarmed"), ("armour", "sundered")])
def test_eng01_rust_eater_asks_after_the_roll_and_lasts_two_more_turns(
    force: Any, choice: str, gets: str
) -> None:
    force(HIT)
    sim = facing("rust_eater", hits=30)
    use(sim, "rust_eater", "attack")
    assert the(sim).exchange == 1
    ask = {"move": "attack", "target": "f1", "skill": "rust_eater", "choice": choice}
    assert gets in str(fight_card(sim.state, sim.rules, {**ask, "stat": "vigor"}))
    move(sim, **ask)
    assert on(sim) == {gets: 2}


@pytest.mark.parametrize("came", [1, 2, 3])
def test_eng01_open_call_brings_one_of_three(force: Any, luck: Any, came: int) -> None:
    force(MISS)  # It needs no roll, and it is no block.
    luck(came)
    sim = facing("open_call", foes=TWO, hits=30)
    sim.state.wounds = 40
    done = use(sim, "open_call")
    assert [lost(done, f) for f in ("f1", "f2")] == [2 if came == 1 else 0] * 2
    assert (damage(done["events"]) == 0) == (came == 2)
    assert ("heals" in str(done)) == (came == 3)


def test_eng01_a_distant_roar_lasts_longer_if_something_comes(force: Any) -> None:
    force(MISS)
    sim = facing("distant_roar", *WAY, hits=30)
    assert damage(use(sim, "distant_roar")["events"]) == 0 and hurt(sim) > 0
    use(sim, "distant_dragon", intent="guard")
    assert damage(use(sim, "distant_roar")["events"]) == 0
    assert hurt(sim) == 0 and hurt(sim) > 0


def test_eng01_a_herd_tramples_everyone_and_the_fallen_more(force: Any) -> None:
    force(HIT)
    sim = facing("trampling_herd", foes=THREE, hits=30)
    for foe in the(sim).foes[1:]:
        foe.hp = 900
    on(sim, 1)["prone"] = 2
    done = use(sim, "trampling_herd", "attack")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 2, 1]
    assert [on(sim, n) for n in range(3)] == [{"prone": 1}] * 3
    done = use(sim, "trampling_herd", "attack")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [2, 2, 2]


def test_eng01_a_guardian_keeps_the_first_attack_off_for_three_turns(force: Any) -> None:
    force(MISS)
    sim = facing("winged_guardian", foes=TWO, hits=30)
    whole = hurt(sim)
    use(sim, "winged_guardian", choice="lift you", intent="guard")
    assert [hurt(sim) for _ in range(3)] == [pytest.approx(whole / 2, abs=1)] * 2 + [whole]


def test_eng01_a_guardian_drops_a_foe_at_the_turns_end(force: Any) -> None:
    force(MISS)
    sim = facing("winged_guardian", hits=30)
    ask = {"move": "guard", "stat": "vigor", "skill": "winged_guardian"}
    assert "needs a target" in no(sim, "fight_move", **ask, choice="lift a foe")
    done = use(sim, "winged_guardian", choice="lift a foe", target="f1", intent="heavy")
    assert damage(done["events"]) == 0 and struck(done) == 1
    assert on(sim).get("prone", 0) >= 1 and "away" not in on(sim)
    the(sim).foes[0].own["stopped"] = the(sim).exchange - 1
    assert "stopped again" in no(sim, "fight_move", **ask, choice="lift a foe", target="f1")


# Joined skills ----------------------------------------------------------------------------------------------


def test_eng01_a_burning_creature_burns_the_others(force: Any) -> None:
    force(HIT)
    sim = facing("burning_creature", *YOURS, foes=TWO, hits=30)
    use(sim, "burning_creature", "attack")
    assert "burning" in on(sim) and not on(sim, 1)
    giant(sim)
    use(sim, "burning_creature", "attack")
    assert "burning" in on(sim) and "burning" in on(sim, 1)


def test_eng01_wounds_move_both_ways(force: Any) -> None:
    force(HIT)
    sim = facing("trade_wounds", *YOURS, hits=30)
    ask = {"move": "guard", "stat": "vigor", "skill": "trade_wounds"}
    assert "no creature" in no(sim, "fight_move", **ask, choice="heal yourself")
    giant(sim)
    assert "one of ['heal yourself']" in no(sim, "fight_move", **ask, choice="heal your creature")
    sim.state.wounds = 40
    use(sim, "trade_wounds", choice="heal yourself")
    assert uses(sim) == 1 and sim.state.wounds < 40
    before = sim.state.wounds
    use(sim, "trade_wounds", choice="heal your creature")
    assert uses(sim) == 2 and sim.state.wounds > before
    for _ in range(2):
        use(sim, "trade_wounds", choice="heal yourself")
    assert not uses(sim) and "Giant" not in chips(sim)


def test_eng01_a_contract_stops_whole_attacks_for_two_turns(force: Any) -> None:
    force(MISS)
    sim = giant(facing("signed_contract", *YOURS, hits=30))
    use(sim, "signed_contract", intent="guard")
    assert hurt(sim) == 0 and uses(sim) == 1
    assert hurt(sim) > 0 and uses(sim) == 0


def test_eng01_arrive_now_brings_it_the_same_turn(force: Any) -> None:
    force(HIT)
    sim = facing("arrive_now", *WAY, hits=30)
    ask = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "arrive_now"}
    assert "nothing is on its way" in no(sim, "fight_move", **ask)
    use(sim, "distant_dragon", intent="guard")
    assert struck(use(sim, "arrive_now", "attack")) == 3 and not due(sim)


def test_ui_the_page_unlocks_at_rust_eaters_question_and_at_its_answer(
    force: Any, tmp_path: Path, capsys: Any
) -> None:
    """Each hand-back changes the screen's version, or the page stays locked on "Sent"."""
    table = Table(
        tmp_path,
        capsys,
        (
            "affinity_value_changed",
            {
                "affinity": "summoning",
                "value": 30,
                "tenths": 0,
                "rank": 2,
                "reason": "t",
                "day": 0,
                "grown": 0,
            },
        ),
        (
            "affinity_woke",
            {"affinity": "summoning", "value": 30, "rank": 2, "reason": "t", "day": 0, "grown": 0},
        ),
        ("skill_gained", {"skill": "rust_eater", "rank": 1, "rarity": "common"}),
    )
    force(HIT)
    table("begin", "I send something hungry at the first hound")
    versions = [table.screen()["version"]]
    cast = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "rust_eater"}
    assert "the player chooses now" in table("tool", "fight_move", json.dumps(cast))
    versions.append(table.screen()["version"])
    (tmp_path / "p.md").write_text("Small teeth close on the first hound's collar.\n\n<<CHECK>>", "utf-8")
    assert "Not accepted" not in table("narrate", str(tmp_path / "p.md"))
    labels = {"weapon": "Let it eat the spikes", "armour": "Let it eat the plates"}
    offers = [{"label": said, "fight": {**cast, "choice": c}} for c, said in labels.items()]
    table("tool", "suggest_actions", json.dumps({"actions": offers}))
    table("commit")
    shown_ = table.screen()
    versions.append(shown_["version"])
    assert "Rust Eater works: choose now" in json.dumps(shown_)
    said = table("begin", "I let it eat the spikes")
    if "disarmed" not in said:
        said = table("tool", "fight_move", json.dumps(offers[0]["fight"]))
    assert "disarmed" in said, said
    versions.append(table.screen()["version"])
    assert len(set(versions)) == 4


def test_eng01_the_story_line_says_that_the_creature_took_a_part(force: Any) -> None:
    force(MISS)
    sim = armed(giant(facing(*YOURS, hits=30)))
    assert "takes a part of" in str(move(sim, move="attack", target="f1"))


@pytest.mark.parametrize(
    ("skill", "says"),
    [
        ("burrowing_worm", {"under a foe": "comes up under the foe", "under you": "out of reach"}),
        ("winged_guardian", {"lift you": "first attack on you each turn misses", "lift a foe": "it falls"}),
        ("trade_wounds", {"heal yourself": "1 time less", "heal your creature": "1 more time"}),
    ],
)
def test_eng01_each_choice_of_a_block_says_what_it_does(force: Any, skill: str, says: dict[str, str]) -> None:
    force(MISS)
    sim = facing(*YOURS, skill, hits=30)
    hurt(giant(sim))  # The giant is hurt too, so it can be healed.
    for choice, said in says.items():
        target = {"target": "f1"} if "a foe" in choice else {}
        assert said in shown(sim, "guard", skill, choice=choice, **target)
