"""Time's two paths and its own skills (docs/specs/affinity-time.md; MF15.S9, D-247)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.timeline import Simulation
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_force import near, on, shown, shows, use, wait
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, damage, fight, force, move
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed
from tests.test_session_tricks import GUARD, PLAIN, TALK, Table, scene

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
BORROW = ("borrow_a_turn", "buy_time", "steal_time")
LOOP = ("once_more", "break_the_loop")
PAY = {"move": "guard", "stat": "vigor", "choice": "pay"}


def owed(sim: Simulation) -> int:
    return int(sim.state.skill_notes.get("borrowed_turns", {}).get("owed", 0))


def turn(sim: Simulation) -> int:
    return the(sim).exchange


def borrow(sim: Simulation, then: str | None = None, intent: str = "guard") -> dict[str, Any]:
    """Borrow a Turn, and the second move of that turn."""
    use(sim, "borrow_a_turn", "attack", intent=intent)
    return move(sim, move="attack", target="f1", **({"skill": then} if then else {}))


def blows(sim: Simulation, **more: Any) -> int:
    """The HP a turn of attacks costs a character whose own attack fails; `force(MISS)` comes first."""
    sim.state.wounds = 0
    return damage(move(armed(sim), move="attack", target="f1", **more)["events"])


# Borrowed Turns ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("roll", [HIT, MISS])
def test_eng01_borrow_gives_a_second_move_hit_or_miss(force: Any, roll: Outcome) -> None:
    force(roll)
    sim = facing(*BORROW, hits=30)
    before = turn(sim)
    use(sim, "borrow_a_turn", "attack")
    assert turn(sim) == before and the(sim).extra_move and owed(sim) == 1
    move(sim, move="attack", target="f1")
    assert turn(sim) == before + 1 and owed(sim) == 1


def test_eng01_a_borrowed_move_borrows_no_other_and_two_are_the_most(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, hits=30)
    use(sim, "borrow_a_turn", "attack")
    sim.state.cooldowns.clear()
    ask = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "borrow_a_turn"}
    assert "second move" in no(sim, "fight_move", **ask)
    move(sim, move="attack", target="f1")
    borrow(sim)
    assert owed(sim) == 2
    assert "owe 2 turns" in no(sim, "fight_move", **ask)


def test_eng01_a_debt_left_unpaid_takes_the_third_turn_after(force: Any) -> None:
    """Borrowed on turn N, a turn may be paid on N+1 or N+2; else N+3 is lost."""
    force(MISS)
    sim = facing(*BORROW, hits=30)
    start = turn(sim)
    borrow(sim)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 2, 1)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 4, 0)  # Turn N+3 went by at once.


def test_eng01_a_paid_turn_does_nothing_and_settles_one(force: Any) -> None:
    force(MISS)
    whole = blows(facing(*BORROW, hits=30))
    sim = facing(*BORROW, hits=30)
    borrow(sim)
    start, sim.state.wounds = turn(sim), 0
    done = move(armed(sim), **PAY)
    assert damage(done["events"]) == whole  # It is no block.
    assert not struck(done) and not owed(sim) and turn(sim) == start + 1
    wait(sim)
    wait(sim)
    assert turn(sim) == start + 3  # Nothing is lost later.


def test_eng01_a_turn_is_paid_by_doing_nothing_else(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, hits=30)
    assert "nothing to choose" in no(sim, "fight_move", **PAY)
    use(sim, "borrow_a_turn", "attack")
    no(sim, "fight_move", **PAY)  # Not with the borrowed move itself.
    move(sim, move="attack", target="f1")
    no(sim, "fight_move", **{**PAY, "move": "attack", "target": "f1"})
    no(sim, "fight_move", **{**PAY, "skill": "buy_time"})
    assert "doing nothing" in no(sim, "fight_move", **PAY, ally_trait=True)


def test_eng01_the_second_debt_starts_its_own_two_turns(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, hits=30)
    borrow(sim)
    borrow(sim)
    start = turn(sim)
    move(armed(sim, "guard"), **PAY)
    assert (turn(sim), owed(sim)) == (start + 1, 1)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 2, 1)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 4, 0)


def test_eng01_buy_time_moves_the_due_turn_two_later(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, hits=30)
    ask = {"move": "guard", "stat": "vigor", "skill": "buy_time"}
    assert "owe no turn" in no(sim, "fight_move", **ask)
    start = turn(sim)
    borrow(sim)
    use(sim, "buy_time", intent="guard")
    for n in (3, 4):
        wait(sim)
        assert (turn(sim), owed(sim)) == (start + n, 1)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 6, 0)


def test_eng01_steal_time_hits_for_what_you_owe_and_a_kill_clears_it(force: Any) -> None:
    force(HIT)
    sim = facing(*BORROW, hits=30)
    borrow(sim)
    assert struck(use(sim, "steal_time", "attack")) == 2 and owed(sim) == 1
    sim = facing(*BORROW, foes=TWO, hits=3)
    use(sim, "borrow_a_turn", "attack")
    the(sim).foes[0].hits_left = 2
    move(sim, move="attack", target="f1", skill="steal_time")
    assert not the(sim).foes[0].hp and not owed(sim)


def test_eng01_a_kill_by_borrow_a_turn_clears_no_debt(force: Any) -> None:
    force(HIT)
    sim = facing(*BORROW, foes=TWO, hits=3)
    borrow(sim, intent="strike")
    use(sim, "borrow_a_turn", "attack")
    assert not the(sim).foes[0].hp and owed(sim) == 2


def test_eng01_a_second_debt_gives_the_first_no_more_time(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, hits=30)
    start = turn(sim)
    borrow(sim)
    borrow(sim)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 4, 1)  # The first is lost on N+3 all the same.


def test_eng01_a_debt_brought_into_a_fight_takes_its_third_turn(force: Any) -> None:
    force(HIT)
    sim = facing(*BORROW, hits=2)
    borrow(sim, intent="strike")
    assert sim.state.fight is None and owed(sim) == 1
    fight(sim, "guard")
    the(sim).foes[0].hits_left = 30
    start = turn(sim)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 1, 1)
    wait(sim)
    assert (turn(sim), owed(sim)) == (start + 3, 0)


def test_eng01_a_debt_stays_after_the_fight_until_a_full_rest(force: Any) -> None:
    force(HIT)
    sim = facing(*BORROW, hits=2)
    use(sim, "borrow_a_turn", "attack")
    move(sim, move="attack", target="f1")
    assert sim.state.fight is None and owed(sim) == 1
    own.rested(sim)
    assert not owed(sim)


# Time Loop --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("intent", ["strike", "heavy", "guard"])
def test_eng01_a_time_hit_makes_the_foe_repeat_itself(force: Any, intent: str) -> None:
    force(HIT)
    sim = facing(*LOOP, "slow_air", "too_late", hits=30)
    use(sim, "too_late", "attack", intent=intent)
    assert the(sim).foes[0].intent == intent


def test_eng01_a_repeated_attack_does_half_and_a_repeated_block_stops_nothing(force: Any) -> None:
    force(MISS)
    whole = blows(facing(*LOOP, hits=30))
    sim = facing(*LOOP, hits=30)
    use(sim, "once_more", target="f1")
    assert blows(sim) == near(whole / 2)
    assert blows(sim) == whole  # One use, one repeat.
    force(HIT)
    use(sim, "once_more", intent="guard", target="f1")
    assert the(sim).foes[0].intent == "guard" and struck(attack_as_shown(sim)) == 1


def attack_as_shown(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    """An attack while the foe does what it shows."""
    sim.state.cooldowns.clear()
    return move(sim, move="attack", target="f1", **({"skill": skill} if skill else {}))


def again(sim: Simulation) -> None:
    sim.state.cooldowns.clear()
    move(sim, move="guard", skill="once_more", target="f1")


def test_eng01_a_foe_repeats_itself_three_times_at_most_and_a_block_once(force: Any) -> None:
    force(MISS)
    sim = facing(*LOOP, hits=30)
    armed(sim)
    marks = []
    for _ in range(4):
        again(sim)
        marks.append(own.foe_marks(sim.state, DATA, the(sim).foes[0]).get("loop", 0))
        shows(sim, 0, "strike")
    assert marks == [1, 2, 3, 0]
    sim = facing(*LOOP, hits=30)
    armed(sim, "guard")
    again(sim)
    assert the(sim).foes[0].intent == "guard"
    again(sim)
    assert the(sim).foes[0].intent == "heavy"  # A block leads to its heavy attack.


def test_eng01_a_foe_made_to_do_something_else_is_in_no_loop(force: Any) -> None:
    force(MISS)
    whole = blows(facing(*LOOP, hits=30))
    sim = facing(*LOOP, hits=30)
    use(sim, "once_more", intent="guard", target="f1")
    assert blows(sim) == whole  # It attacks after all.


def test_eng01_break_the_loop_adds_a_hit_a_repeat_and_ends_it(force: Any) -> None:
    force(HIT)
    sim = facing(*LOOP, hits=30)
    assert struck(use(sim, "break_the_loop", "attack")) == 1
    armed(sim)
    for _ in range(2):
        again(sim)
    assert struck(attack_as_shown(sim, "break_the_loop")) == 3
    assert not own.foe_marks(sim.state, DATA, the(sim).foes[0]).get("loop")


def test_eng01_with_both_paths_a_looped_foe_loses_the_turn_too(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, *LOOP, hits=30)
    borrow(sim)
    use(sim, "once_more", target="f1")
    sim.state.wounds = 0
    assert damage(move(sim, **PAY)["events"]) == 0
    sim = facing(*BORROW, *LOOP, hits=30)
    borrow(sim)
    sim.state.wounds = 0
    assert damage(move(armed(sim), **PAY)["events"]) > 0  # No loop, no turn lost.


# In fights --------------------------------------------------------------------------------------------------


def test_eng01_a_slowed_attack_comes_late_with_the_next_one(force: Any) -> None:
    force(MISS)
    whole = blows(facing("slow_motion", hits=30))
    sim = facing("slow_motion", hits=30)
    force(HIT)
    use(sim, "slow_motion", "attack")
    force(MISS)
    shows(sim, 0, "guard")
    wait(sim)  # A block in between changes nothing.
    assert [blows(sim) for _ in range(3)] == [0, near(whole * 1.25), whole]


def test_eng01_a_good_hit_stops_both_attacks(force: Any) -> None:
    sim = facing("slow_motion", hits=30)
    force(HIT)
    use(sim, "slow_motion", "attack")
    force(MISS)
    assert blows(sim) == 0
    force(HIT)
    attack(sim)
    force(MISS)
    assert blows(sim) == blows(sim) > 0  # Nothing is left in the air.


def test_eng01_a_good_hit_on_the_slowed_turn_leaves_nothing_to_come(force: Any) -> None:
    force(MISS)
    whole = blows(facing("slow_motion", hits=30))
    sim = facing("slow_motion", hits=30)
    force(HIT)
    use(sim, "slow_motion", "attack")
    attack(sim)  # The hit lands while the attack hangs.
    force(MISS)
    assert blows(sim) == whole


def test_eng01_too_late_hits_twice_through_a_block_and_stops_nothing(force: Any) -> None:
    force(HIT)
    sim = facing("too_late", hits=30)
    done = use(sim, "too_late", "attack")
    assert struck(done) == 2 and damage(done["events"]) > 0
    assert struck(use(sim, "too_late", "attack", intent="guard")) == 2
    sim = facing("too_late", foes=TWO, hits=2)
    shows(armed(sim, "guard"), 0, "strike")
    done = move(sim, move="attack", target="f1", skill="too_late")
    assert damage(done["events"]) == 0  # A foe that falls strikes nobody.


def test_eng01_skip_ahead_slips_and_brings_the_waits_closer(force: Any) -> None:
    force(MISS)
    sim = facing("skip_ahead", "slow_air", "stand_still", hits=30)
    sim.state.cooldowns.update({"slow_air": 3, "stand_still": 1})
    sim.state.wounds = 0
    done = move(armed(sim), move="flee", skill="skip_ahead")
    assert sim.state.fight is not None and damage(done["events"]) == 0
    assert "stand_still" not in sim.state.cooldowns and sim.state.cooldowns["slow_air"] == 1
    alone = facing("skip_ahead", hits=30)
    move(armed(alone), move="flee", skill="skip_ahead")
    assert sim.state.cooldowns["skip_ahead"] == alone.state.cooldowns["skip_ahead"]  # Not its own.


@pytest.mark.parametrize("turns,percent", [(1, 4), (3, 12), (6, 16)])
def test_eng01_days_of_healing_are_worth_more_the_longer_they_wait(
    force: Any, turns: int, percent: int
) -> None:
    force(MISS)
    sim = facing("days_of_healing", hits=30)
    start = turn(sim)
    move(armed(sim, "guard"), move="cast", skill="days_of_healing")  # With no wounds too.
    assert turn(sim) == start and not sim.state.wounds
    sim.state.cooldowns.clear()
    ask = {"move": "cast", "stat": "vigor", "skill": "days_of_healing"}
    assert "gathering already" in no(sim, "fight_move", **ask)
    wait(sim)
    for _ in range(turns - 1):
        wait(sim)
    sim.state.wounds = before = sim.state.max_hp - 5
    wait(sim, choice="take")
    assert before - sim.state.wounds == -(-sim.state.max_hp * percent // 100)
    assert "nothing to choose" in no(sim, "fight_move", move="guard", stat="vigor", choice="take")


def test_eng01_slow_air_takes_a_quarter_off_every_attack_for_three_turns(force: Any) -> None:
    force(MISS)
    whole = blows(facing("slow_air", foes=THREE, hits=30))
    sim = facing("slow_air", foes=THREE, hits=30)
    use(sim, "slow_air")
    assert [blows(sim) for _ in range(3)] == [near(whole * 3 / 4)] * 2 + [whole]


def test_eng01_not_yet_puts_harm_off_until_the_end_of_next_turn(force: Any) -> None:
    force(MISS)
    plain = facing("not_yet", hits=30)
    whole = damage(wait(plain, "strike")["events"])
    sim = facing("not_yet", hits=30)
    done = use(sim, "not_yet")
    assert whole and damage(done["events"]) == 0
    left = whole * (100 - done["result"]["block_percent"]) / 100
    assert damage(wait(sim)["events"]) == near(left)
    assert damage(wait(sim)["events"]) == 0


def test_eng01_harm_from_a_foe_that_is_down_never_comes(force: Any) -> None:
    force(MISS)
    sim = facing("not_yet", foes=TWO, hits=1)
    use(sim, "not_yet")
    shows(armed(sim, "guard"), 0, "strike")
    held = sum(the(sim).own.get(k, 0) for k in the(sim).own if k.startswith("not_yet")) + sum(the(sim).harm)
    force(HIT)
    done = move(sim, move="attack", target="f1")
    assert held and not the(sim).foes[0].hp
    assert 0 < damage(done["events"]) < held  # Only the other foe's part is left.


def test_eng01_hits_on_a_foe_outside_time_land_together_with_one_more(force: Any) -> None:
    force(HIT)
    sim = facing("stand_still", hits=30)
    done = move(armed(sim), move="cast", skill="stand_still", target="f1")
    assert damage(done["events"]) == 0
    assert struck(attack(sim)) == 0
    left = the(sim).foes[0].hits_left
    done = attack(sim)
    assert left == 30 and lost(done, "f1") == 3 and the(sim).foes[0].hits_left == 27


def test_eng01_a_foe_nobody_hit_outside_time_loses_nothing(force: Any) -> None:
    force(HIT)
    sim = facing("stand_still", hits=30)
    move(armed(sim), move="cast", skill="stand_still", target="f1")
    force(MISS)
    assert blows(sim) == blows(sim) == 0
    assert the(sim).foes[0].hits_left == 30 and blows(sim) > 0


def test_eng01_conditions_hurt_a_foe_outside_time_only_afterwards(force: Any) -> None:
    force(HIT)
    sim = facing("stand_still", hits=30)
    move(armed(sim), move="cast", skill="stand_still", target="f1")
    apply_condition(sim, the(sim).foes[0], "burning", 1)
    force(MISS)
    wait(sim)
    assert the(sim).foes[0].hits_left == 30
    wait(sim)
    assert the(sim).foes[0].hits_left == 28


def test_eng01_try_again_rolls_the_next_miss_once_more(force: Any) -> None:
    force(HIT)
    sim = facing("try_again", hits=30)
    use(sim, "try_again")
    assert struck(attack(sim)) == 1  # A hit uses nothing up.
    force(MISS, HIT)
    assert struck(attack(sim)) == 1
    force(MISS, HIT)
    assert struck(attack(sim)) == 0  # Once.


# Joined skills ----------------------------------------------------------------------------------------------


def test_eng01_already_there_passes_a_block_and_that_foes_attack_misses(force: Any) -> None:
    force(HIT)
    sim = facing("already_there", hits=30)
    assert struck(use(sim, "already_there", "attack", intent="guard")) == 1
    force(MISS)
    sim.state.wounds = 0
    assert damage(use(sim, "already_there", "attack")["events"]) == 0


def test_eng01_lightning_strikes_the_same_foe_at_the_end_of_next_turn(force: Any) -> None:
    force(HIT)
    sim = facing("lightning_twice", foes=TWO, hits=30)
    assert struck(use(sim, "lightning_twice", "attack")) == 1
    done = wait(sim)
    assert lost(done, "f1") == 1 and not lost(done, "f2")
    assert not struck(wait(sim))


def test_eng01_heal_ahead_heals_now_and_bars_healing_for_three_turns(force: Any) -> None:
    force(HIT)
    sim = facing("heal_ahead", "days_of_healing", hits=30)
    sim.state.wounds = before = sim.state.max_hp - 5
    move(armed(sim, "guard"), move="cast", skill="heal_ahead")
    assert before - sim.state.wounds == -(-sim.state.max_hp * 16 // 100)
    barred = []
    for _ in range(4):
        barred.append(sim.state.healing_barred)
        wait(sim)
    assert barred == [True, True, True, False]


def test_eng01_early_grave_withers_and_hurries_the_hour(force: Any) -> None:
    force(HIT)
    sim = facing("early_grave", "set_the_hour", hits=30)
    use(sim, "early_grave", "attack")
    assert on(sim)["withered"] == 2  # This turn was the first of 3.
    plain = facing("early_grave", "set_the_hour", hits=30)
    for one in (sim, plain):
        use(one, "set_the_hour", "attack")
    early = use(sim, "early_grave", "attack")
    assert "hour has come" in early["result"]["summary"]  # Set 4 turns away, one gone by, 2 sooner.
    came = ["hour has come" in wait(plain)["result"]["summary"] for _ in range(3)]
    assert came == [False, False, True]


def test_eng01_seen_it_before_shows_two_turns_and_halves_the_next(force: Any) -> None:
    force(MISS)
    whole = blows(facing("seen_it_before", hits=30))
    sim = facing("seen_it_before", hits=30)
    use(sim, "seen_it_before")
    assert the(sim).foes[0].intent_queue
    assert [blows(sim), blows(sim)] == [near(whole / 2), whole]


# What the player reads --------------------------------------------------------------------------------------


def test_ui_the_card_says_what_is_owed_and_what_paying_does(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, hits=30)
    borrow(sim)
    chips = " | ".join(own.chips(sim.state, DATA))
    assert "You owe 1 turn" in chips and "2 turns" in chips
    said = shown(armed(sim), "guard", choice="pay")
    assert "do nothing" in said and "no block" in said
    assert "Block" not in said and "%" not in said  # Nothing is rolled.


def test_ui_the_turn_time_takes_is_told(force: Any) -> None:
    force(MISS)
    sim = facing(*BORROW, hits=30)
    borrow(sim)
    wait(sim)
    done = wait(sim)
    assert "the turn you owed" in done["result"]["summary"]


# The two-turn spell, the Epic and what lies between ---------------------------------------------------------


def test_eng01_the_two_turn_stand_still_holds_all_and_its_foe_a_turn_longer(force: Any) -> None:
    force(HIT)
    sim = facing("stand_still", foes=TWO, hits=30)
    ask = {"move": "cast", "skill": "stand_still"}
    move(armed(sim), **ask, long="begin")
    done = move(armed(sim), **ask, long="finish", target="f1")
    assert damage(done["events"]) == 0
    marks = [own.foe_marks(sim.state, DATA, f).get("outside time", 0) for f in the(sim).foes]
    assert marks == [3, 0]  # 4 turns, this one counted; the other foe was only stopped for this turn.
    force(MISS)
    assert blows(sim) > 0


def test_eng01_harm_put_off_by_a_foe_that_fell_never_comes_at_the_fights_end(force: Any) -> None:
    force(MISS)
    sim = facing("not_yet", hits=1)
    use(sim, "not_yet")
    wounds = sim.state.wounds
    force(HIT)
    done = attack(sim)
    assert sim.state.fight is None and damage(done["events"]) == 0 and sim.state.wounds <= wounds


def _waking(*skills: str) -> list[tuple[str, dict[str, Any]]]:
    """The events that make somebody a Time mage who holds these skills."""
    grown = {"affinity": "time", "value": 30, "rank": 2, "reason": "t", "day": 0, "grown": 0}
    gained = [("skill_gained", {"skill": s, "rank": 1, "rarity": "common"}) for s in skills]
    return [("affinity_value_changed", {**grown, "tenths": 0}), ("affinity_woke", grown), *gained]


def _ends(table: Table) -> None:
    (table.path / "p.md").write_text(scene("The hounds circle, and nobody moves."), encoding="utf-8")
    assert "Not accepted" not in table("narrate", str(table.path / "p.md"))
    table("tool", "suggest_actions", json.dumps({"actions": [GUARD, TALK, PLAIN]}))
    table("commit")


def test_ui_the_page_unlocks_after_a_turn_that_is_paid(tmp_path: Path, capsys: Any) -> None:
    """Each hand-back changes the screen's version, or the page stays locked on "Sent"."""
    owes = ("skill_noted", {"skill": "borrowed_turns", "set": {"owed": 1}})
    table = Table(tmp_path, capsys, *_waking("borrow_a_turn"), owes)
    pays = {"label": "Stand still and let the moment go", "fight": PAY}
    table.turn(scene(), GUARD, pays, PLAIN)
    seen = table.screen()
    assert "You do nothing this turn" in str(seen)
    said = table("begin", "Stand still and let the moment go")
    if "Engine fight" not in said:
        said = table("tool", "fight_move", '{"move": "guard", "stat": "vigor", "choice": "pay"}')
    assert "pays a turn they owed" in said, said
    versions = [seen["version"], table.screen()["version"]]
    _ends(table)
    versions.append(table.screen()["version"])
    assert versions[0] != versions[2] and not table.saved().skill_notes["borrowed_turns"].get("owed")


def test_ui_the_page_unlocks_after_the_days_are_begun_and_taken(tmp_path: Path, capsys: Any) -> None:
    table = Table(tmp_path, capsys, *_waking("days_of_healing"))
    versions = []
    table("begin", "I breathe out, and let the days gather")
    for ask in ({"move": "cast", "skill": "days_of_healing"}, {"move": "guard"}):
        table("tool", "fight_move", json.dumps({"stat": "vigor", **ask}))
        versions.append(table.screen()["version"])
    _ends(table)
    versions.append(table.screen()["version"])
    table("begin", "I take the days, behind my guard")
    said = table("tool", "fight_move", json.dumps({"move": "guard", "stat": "vigor", "choice": "take"}))
    versions.append(table.screen()["version"])
    assert "Days of Healing heals" in said and len(set(versions)) == 4
