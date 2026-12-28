"""D-208, MF4.S5 (docs/specs/rare-abilities.md): earning a rarer ability by a deed or a hunt. The deeds and
hunts here are made up for the tests; the real ones are tested in `test_hunts_canon.py`."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import rare, rare_finds, weeks
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.hunts import hunt_problems
from pantheon.world.schemas import HuntStep, RareDeed, RareHunt
from tests.engine import one_talent
from tests.engine.test_magic import DATA, force
from tests.engine.test_rare_d208 import able, refused

_ = force  # The fixture, re-exported for pytest.
RARE = DATA.rare_skills
assert RARE is not None
PACE = RARE.hunts
EMBERS, STAR = "pocket_embers", "falling_star"
PROOFS = (("a", "check"), ("b", "elite"), ("c", "check"))
STEPS = tuple(
    HuntStep.model_validate({"hook": f"Hook {n}.", "way": f"Way {n}.", "proof": p}) for n, p in PROOFS
)
DEED = RareDeed(skill=EMBERS, event="check_resolved", when='event.passed and event.category == "athletics"')


def ready(needs_oath: bool = False, **values: int) -> Simulation:
    """A character with these affinities, in a world with one deed and one hunt, late enough for a hunt."""
    sim = able(**(values or {"flame": 45}))
    hunt = RareHunt(skill=STAR, needs_oath=needs_oath, steps=STEPS)  # type: ignore[arg-type]
    data = DATA.model_copy(update={"rare_deeds": (DEED,), "rare_hunts": (hunt,)})
    sim.rules = replace(sim.rules, data=data)
    return later(sim, PACE.first_turn)


def later(sim: Simulation, turns: int) -> Simulation:
    """A new turn, this many turns on."""
    state = GameState.model_validate(sim.state.model_dump(mode="json"))  # As a save would bring it back.
    return Simulation(state, sim.rng, sim.rules, sim.turn + turns)


def check(sim: Simulation, difficulty: str = "hard", **args: Any) -> None:
    asked = {"stat": "vigor", "skill": "athletics", "difficulty": difficulty, "challenge_tier": 1}
    more = {"approach": "other", "stakes": "x", "reason": "x"}
    done = apply_tool(sim, "request_check", asked | more | args)
    assert done.accepted, done.reason


def close(sim: Simulation, kept: bool = True) -> Any:
    hunt = sim.state.hunt
    assert hunt is not None
    return apply_tool(sim, "resolve_hook", {"hook_id": hunt.hook, "reason": "it is over", "kept": kept})


def beat_elite(sim: Simulation) -> None:
    foe = {"id": "f1", "name": "Big Foe", "tier": 1, "threat": "elite", "hits_left": 1, "intent": "strike"}
    sim.emit("fight_started", {"foes": [foe]})
    sim.emit("foe_hit", {"foe": "f1", "name": "Big Foe", "hits": 1, "damage": 32})
    sim.emit("fight_ended", {"result": "victory"})


# Deeds ------------------------------------------------------------------------------------------------------


def test_d208_a_deed_offers_its_ability_and_two_more_that_fit(force: Any) -> None:
    sim = ready(flame=30, growth=30, stone=30, tide=30, wind=30)
    force(Outcome.SUCCESS)
    check(sim)
    rare_finds.settle(sim)
    assert EMBERS in sim.state.rare_offer and len(set(sim.state.rare_offer)) == RARE.offer
    assert sim.state.rare_deeds == [EMBERS] and not sim.state.rare_waiting
    rare.choose(sim, rare.DECLINE)
    sim = later(sim, 1)
    check(sim)
    rare_finds.settle(sim)
    assert not sim.state.rare_offer  # A deed counts once.


def test_d208_a_deed_not_done_or_that_fits_nobody_earns_nothing(force: Any) -> None:
    for roll, flame in ((Outcome.FAILURE, 30), (Outcome.SUCCESS, 24)):
        sim = ready(flame=flame, growth=30)
        force(roll)
        check(sim)
        rare_finds.settle(sim)
        assert not sim.state.rare_offer and not sim.state.rare_deeds


def test_d208_an_earned_one_waits_for_an_open_find_and_is_dropped_once_known(force: Any) -> None:
    sim = ready(flame=30, growth=30)
    rare.offer(sim, rare.fits(sim.state, DATA, "epic"), "core")
    force(Outcome.SUCCESS)
    check(sim)
    rare_finds.settle(sim)
    assert sim.state.rare_waiting == [EMBERS]
    learned = later(sim, 1)
    rare.choose(learned, EMBERS)
    rare_finds.settle(learned)
    assert not learned.state.rare_waiting and not learned.state.rare_offer
    other = later(sim, 1)
    rare.choose(other, "tree_road")
    other = later(other, rare.PASSED_TURNS)  # It was turned down a moment ago (D-266).
    rare_finds.settle(other)
    assert other.state.rare_offer == [EMBERS] and not other.state.rare_waiting


def test_d208_a_deed_on_a_check_that_was_rerolled_does_not_count(force: Any) -> None:
    sim = ready(flame=30)
    one_talent.hold(sim.state, "pay_the_toll")
    force(Outcome.SUCCESS)
    check(sim)
    assert sim.rare_claims
    first = next(p for t, p in sim.events if t == "check_resolved")
    sim.emit("check_rerolled", {**first, "outcome": "failure", "roll": 99, "toll": True})
    assert not sim.rare_claims


# Hunts ------------------------------------------------------------------------------------------------------


def test_d208_no_luck_leads_to_a_legendary() -> None:
    sim = able(flame=45)
    sim.state.rare_known = [EMBERS]
    before = sim.rng.state()
    rare.find(sim, "core")
    assert sim.rng.state() == before


def test_d208_a_hunt_runs_its_three_steps_and_offers_the_legendary_alone(force: Any) -> None:
    sim = ready()
    sim.state.rare_known = [EMBERS]  # So that the checks here do no deed.
    rare_finds.settle(sim)
    force(Outcome.SUCCESS)
    for step in STEPS:
        sim = later(sim, 1)
        assert sim.state.hunt is not None and sim.state.hunt.hook is not None
        said = "\n".join(rare_finds.lines(sim.state, sim.rules.data))
        assert step.hook in said and step.way in said and "Falling Star" not in said
        assert not close(sim).accepted  # Not without its proof.
        check(sim) if step.proof == "check" else beat_elite(sim)
        done = close(sim)
        assert done.accepted, done.reason
        rare_finds.settle(sim)
        if step is not STEPS[-1]:
            soon = later(sim, PACE.step_gap - 1)
            rare_finds.settle(soon)
            assert soon.state.hunt is not None and soon.state.hunt.hook is None
            sim = later(sim, PACE.step_gap)
            rare_finds.settle(sim)
    assert sim.state.rare_offer == [STAR] and sim.state.hunt is None and sim.state.hunted == [STAR]


def test_d208_the_next_hunt_waits_and_may_be_the_same_if_it_was_turned_down() -> None:
    sim = ready()
    sim.state.hunt_ended, sim.state.hunted = sim.turn, [STAR]
    soon = later(sim, PACE.next_gap - 1)
    rare_finds.settle(soon)
    assert soon.state.hunt is None
    on_time = later(sim, PACE.next_gap)
    rare_finds.settle(on_time)
    assert on_time.state.hunt is not None


def test_d208_an_easy_check_a_fight_move_or_a_lesser_foe_is_no_proof(force: Any) -> None:
    sim = ready()
    rare_finds.settle(sim)
    sim = later(sim, 1)
    force(Outcome.SUCCESS)
    check(sim, "routine")
    assert "hard or worse" in close(sim).reason
    force(Outcome.FAILURE)
    check(sim)
    assert not close(sim).accepted
    assert "with kept" in refused(sim, "resolve_hook", hook_id=sim.state.hunt.hook, reason="x")  # type: ignore[union-attr]
    assert sim.state.hunt is not None
    sim.state.hunt.step = 2
    assert "elite" in close(sim).reason


def test_d208_an_elite_beaten_turns_before_counts_but_not_one_in_a_rift() -> None:
    sim = ready()
    rare_finds.settle(sim)
    assert sim.state.hunt is not None
    sim.state.hunt.step = 2
    below = later(sim, 1)
    below.emit("rift_entered", {"rift": DATA.rifts[0].id})
    beat_elite(below)
    rare_finds.settle(below)
    assert below.state.hunt is not None and not below.state.hunt.elite
    sim = later(sim, 1)
    beat_elite(sim)
    rare_finds.settle(sim)
    sim = later(sim, 3)
    assert close(sim).accepted


def test_d208_a_lost_step_comes_again() -> None:
    sim = ready()
    rare_finds.settle(sim)
    sim = later(sim, 1)
    assert close(sim, kept=False).accepted
    sim = later(sim, PACE.step_gap)
    rare_finds.settle(sim)
    assert sim.state.hunt is not None and sim.state.hunt.step == 1 and sim.state.hunt.hook is not None
    assert "lost once" in "\n".join(rare_finds.lines(sim.state, sim.rules.data))


def test_d208_a_hunt_needs_the_affinity_the_turns_and_sometimes_an_oath() -> None:
    weak, early, unsworn = ready(flame=39), ready(), ready(needs_oath=True)
    early.turn = PACE.first_turn - 1
    for sim in (weak, early, unsworn):
        rare_finds.settle(sim)
        assert sim.state.hunt is None
    oath = DATA.oaths[0].id
    unsworn.state.oaths = [oath]
    rare_finds.settle(unsworn)
    assert unsworn.state.hunt is not None
    unsworn.state.breached = [oath]  # type: ignore[assignment]
    gone = later(unsworn, 1)
    rare_finds.settle(gone)
    assert gone.state.hunt is None and all(h.resolved for h in gone.state.hooks if h.hunt)
    assert not gone.state.rare_waiting


def test_d208_the_player_reads_only_that_there_is_a_trail(force: Any) -> None:
    sim = ready()
    rare_finds.settle(sim)
    hook = next(h for h in sim.state.hooks if h.hunt)
    shown = "\n".join([hook.shown, *ledger_lines(sim.events, DATA)])
    assert "trail to a Legendary ability" in shown
    assert not any(text in shown for step in STEPS for text in (step.hook, step.way))
    assert "Falling Star" not in shown and STAR not in shown
    assert hook not in weeks._open_threads(sim.state)


def test_d208_a_file_that_misses_one_or_writes_a_number_is_refused() -> None:
    bad = RareHunt(skill="kneel", steps=(STEPS[0].model_copy(update={"hook": "3 foes"}), *STEPS[1:]))
    odd = RareDeed(skill=EMBERS, event="check_resolved", when="fight.cast.cheese >= 1")
    said = "; ".join(hunt_problems((odd, odd), (bad,), DATA))
    for words in ("nothing leads to it", "named twice", "in words", "what no deed records"):
        assert words in said


@pytest.mark.parametrize("key", ["rare_deeds", "rare_waiting", "hunt", "hunted", "hunt_ended"])
def test_d208_an_older_save_starts_with_none(key: str) -> None:
    saved = able(flame=30).state.model_dump(mode="json")
    del saved[key]
    assert not getattr(GameState.model_validate(saved), key)


def test_d208_the_blow_that_ends_a_fight_counts_as_cast(force: Any) -> None:
    """Through the narrator's own tool: the tally must hold the last skill when the fight's end is judged."""
    sim = able(flame=30)
    sim.state.skills["cinder_shot"] = 1
    deed = RareDeed(skill=EMBERS, event="fight_ended", when="fight.cast.flame >= 1 and fight.turns >= 0")
    sim.rules = replace(sim.rules, data=DATA.model_copy(update={"rare_deeds": (deed,)}))
    foe = {"name": "Rat", "tier": 1, "threat": "minion", "creature": "rat"}
    assert apply_tool(sim, "start_fight", {"foes": [foe], "reason": "x"}).accepted
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 1
    force(Outcome.SUCCESS)
    move = {"move": "attack", "stat": "intellect", "skill": "cinder_shot", "target": "foe_1", "reason": "x"}
    move["target"] = sim.state.fight.foes[0].id
    done = apply_tool(sim, "fight_move", move)
    assert done.accepted, done.reason
    assert sim.state.fight is None and EMBERS in sim.rare_claims
