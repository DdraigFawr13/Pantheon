"""Opening, offering, carrying and swapping paths (docs/specs/affinity-own.md J1 to J3, J7; MP3.S2, D-199)."""

from collections import Counter
from typing import Any

import pytest

from pantheon.engine import affinity, own, own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.progression import carry_paths, pick_skill
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import sheet_words
from pantheon.world.loader import _effect_problems, _magic_problems
from tests.conftest import WORLD
from tests.engine.own.test_shadow import the
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, character, fight, force, move, of
from tests.engine.test_own import CLASSES, NAMES, awake, facing, momentum, rested, saved
from tests.engine.test_play_types_outside import do, no
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON, _panel

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

ROWS = {s.id: s for s in DATA.skills}
PATHS = {t.id: t for t in DATA.own_things}
GARINS = tuple(t for t in DATA.own_things if t.affinity in ("shadow", "wind"))  # No other affinity's offers.


def learn(sim: Simulation, *skills: str) -> Simulation:
    for skill in skills:
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": ROWS[skill].rarity})
    return sim


def carried(sim: Simulation) -> list[str]:
    return [t.id for t in own_paths.carried(sim.state, DATA)]


def three() -> Simulation:
    """A character with three paths started, in this order."""
    return awake("slip_away", "stoop", "leave_the_ground", "wind_catch")


# J1: opening and the offers ---------------------------------------------------------------------------------


def test_a_second_path_opens_with_two_skills() -> None:
    sim = awake()
    known = [ROWS[s] for s in ("wake_your_shadow", "slip_away", "unseen_strike")]
    assert [affinity.closed_to(sim.state, DATA, s) for s in known] == [None] * 3
    learn(sim, "slip_away")
    why = "Wake Your Shadow belongs to a path that is not open yet: Your Shadow Follows"
    wake = ROWS["wake_your_shadow"]
    assert affinity.closed_to(sim.state, DATA, wake) == why
    assert affinity.learn_refusal(sim.state, DATA, wake, "common") == why  # A shard, a shop and a teacher.
    assert "wake_your_shadow" not in affinity.shard_skills(sim.state, DATA, "shadow", "common")
    assert affinity.closed_to(sim.state, DATA, ROWS["lift_the_nerve"]) is None  # No path's: always open.
    assert affinity.closed_to(sim.state, DATA, ROWS["wind_catch"]) is None  # Another affinity's.
    learn(sim, "unseen_strike")
    assert affinity.closed_to(sim.state, DATA, wake) is None
    learn(sim, "wake_your_shadow")
    assert affinity.closed_to(sim.state, DATA, ROWS["shadow_swap"]) is None


def test_the_older_skills_of_a_path_open_the_other_one() -> None:
    sim = awake("leave_the_ground")
    assert affinity.closed_to(sim.state, DATA, ROWS["wind_catch"]) is not None
    learn(sim, "stoop")
    assert affinity.closed_to(sim.state, DATA, ROWS["wind_catch"]) is None


def test_a_saved_character_gets_one_offer_a_path() -> None:
    """Garin: Shadow and Wind, and Wind's first offer made and taken before this slice."""
    sim = learn(saved(*GARINS), "stoop")
    sim.state.style_offered.append("own:momentum")
    assert [sorted(o) for o in rested(sim)] == [["slip_away", "wake_your_shadow"]]
    assert "own:hidden" in sim.state.style_offered and "own:carried_marks" not in sim.state.style_offered
    pick_skill(sim, "slip_away")
    assert rested(sim) == []  # Neither second path is open.
    learn(sim, "leave_the_ground")
    assert [sorted(o) for o in rested(sim)] == [["wind_catch"]]  # Wind Drop needs it first.
    assert "own:carried_marks" in sim.state.style_offered and "own:shadow_self" not in sim.state.style_offered
    pick_skill(sim, "wind_catch")
    learn(sim, "unseen_strike")
    assert rested(sim) == [["wake_your_shadow"], ["wind_drop"]]  # Wind Drop's own offer (D-202).
    assert rested(sim) == []


def test_a_path_started_some_other_way_takes_the_second_offer_for_the_first_one() -> None:
    """Whichever path is not started is the one the second offer is for."""
    sim = learn(saved(*GARINS), "wake_your_shadow", "shadow_swap")
    sim.state.style_offered += ["own:momentum", "own:hidden"]
    assert rested(sim) == [["slip_away"]] and "own:shadow_self" in sim.state.style_offered


def test_an_offer_waits_for_an_open_one_that_holds_its_skills() -> None:
    sim = saved(PATHS["hidden"], PATHS["shadow_self"])
    sim.emit("skill_offered", {"level": 0, "options": ["slip_away", "unseen"], "taught": True})
    assert rested(sim) == [] and "own:hidden" not in sim.state.style_offered
    pick_skill(sim, "unseen")
    assert [sorted(o) for o in rested(sim)] == [["slip_away", "wake_your_shadow"]]


def test_a_new_character_gets_its_first_offer_at_a_full_rest() -> None:
    new = next(s for s in map(made, range(1, 90)) if {"wind", "shadow"} & set(s.state.affinities))
    assert not [k for k in new.state.style_offered if k.startswith("own:")]
    new.state.skill_offers.clear()
    assert rested(new)
    assert [k for k in new.state.style_offered if k.startswith("own:")]


@pytest.mark.parametrize(
    ("path", "first", "late"),
    [
        ("carried_marks", "wind_catch", "wind_drop"),
        ("seed", "plant_a_seed", "harvest_growth"),
        ("overflow", "fill_to_the_brim", "spill_over"),
        ("debt", "blood_debt", "collect_debt"),
        ("out_of_body", "leave_your_body", "snap_back"),
    ],
)
def test_a_skill_that_needs_another_is_offered_once_that_one_is_known(
    path: str, first: str, late: str
) -> None:
    """D-202: it was left out of its path's one offer, which was then spent, so no rest ever offered it."""
    sim = awake()
    if PATHS[path].affinity not in sim.state.affinities:
        event = {"affinity": PATHS[path].affinity, "value": 13, "rank": 1, "reason": "test"}
        sim.emit("affinity_woke", event)
    sim.state.skill_offers.clear()
    sim.state.style_offered = [f"{a}{n}" for a in sim.state.affinities for n in ("", ":2")]
    sim.state.style_offered += [f"own:{t}" for t in PATHS]
    assert late not in str(rested(sim))  # Its first skill is not known yet.
    sim.state.skill_offers.clear()
    learn(sim, first)
    assert [late] in rested(sim)
    sim.state.skill_offers.clear()
    assert [late] not in rested(sim)  # Once ever.
    assert replay(sim.events).skills == sim.state.skills


# J2: carrying and swapping ----------------------------------------------------------------------------------


def test_only_carried_paths_run(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = three()
    assert carried(sim) == ["hidden", "momentum"]  # The first two started.
    fight(sim, "strike", foes=(BRUTE,))
    why = no(sim, "fight_move", move="flee", stat="agility", skill="wind_catch")
    assert why == "you aren't carrying this path: Wind Catch belongs to On the Wind"
    assert sim.state.mana == sim.state.max_mana
    move(armed(sim), move="attack", target="f1")
    assert momentum(sim) == 1
    # An older skill of a path that is not carried does what it always did.
    sim = three()
    sim.emit("own_carried", {"paths": ["hidden", "carried_marks"], "names": []})
    fight(sim, "strike", foes=(BRUTE,))
    move(armed(sim), move="attack", target="f1", skill="stoop")
    assert momentum(sim) == 0
    assert "Dive Strike" not in own.words(sim.state, DATA)


def test_the_narrator_is_told_what_cannot_be_used(force: Any) -> None:
    sim = fight(three(), "strike", foes=(BRUTE,))
    sim.emit("own_changed", {"key": "hidden", "to": 1})
    told = due_material(sim.state, WORLD, sim.state.region)
    assert "The character's paths: Hidden. Never state their numbers." in told
    assert "Not usable now, as their path is not carried: Wind Catch." in told


def test_paths_swap_at_a_full_rest_only() -> None:
    sim = three()
    wanted = ["On the Wind", "hidden"]
    with pytest.raises(Rejected, match="at the end of a full rest"):
        carry_paths(sim, wanted)
    sim.rested, sim.call_counts = False, Counter()
    done = do(sim, "advance_time", span="rest", reason="sleep")
    assert "which 2 paths to carry" in done["result"]["paths"] and sim.state.own_swap
    assert "Not carried: On the Wind." in done["result"]["paths"]
    assert any("which 2 paths to carry" in line for line in ledger_lines(done["events"], DATA))
    for bad, why in (
        (["hidden", "hidden"], "2 different"),
        (["hidden"], "2 different"),
        (["hidden", "shadow_self"], "no such path"),
    ):
        with pytest.raises(Rejected, match=why):
            carry_paths(sim, bad)
    carry_paths(sim, wanted)
    assert carried(sim) == ["carried_marks", "hidden"] and sim.state.own_swap
    carry_paths(sim, ["momentum", "On the Wind"])  # As often as they like.
    assert carried(sim) == ["momentum", "carried_marks"]
    assert "Paths carried:" in ledger_lines(sim.events[-1:], DATA)[0]
    fight(sim, "strike", foes=(BRUTE,))
    assert not sim.state.own_swap


def test_the_choice_closes_with_the_day() -> None:
    sim = three()
    sim.emit("own_swap_opened", {"turn": 1})
    day = sim.state.day
    left = 1440 - sim.state.minutes % 1440
    sim.emit("time_advanced", {"minutes": left - 1, "span": "minutes", "reason": "a walk"})
    assert sim.state.own_swap and sim.state.day == day
    sim.emit("time_advanced", {"minutes": 1, "span": "minutes", "reason": "a walk"})
    assert not sim.state.own_swap


def test_with_two_paths_there_is_nothing_to_choose() -> None:
    sim = awake("slip_away", "stoop")
    sim.rested, sim.call_counts = False, Counter()
    assert "paths" not in do(sim, "advance_time", span="rest", reason="sleep")["result"]
    with pytest.raises(Rejected, match="more than 2 paths"):
        carry_paths(sim, ["hidden", "momentum"])


def test_a_path_chosen_and_then_lost_leaves_its_place_to_the_next() -> None:
    sim = three()
    sim.emit("own_carried", {"paths": ["carried_marks", "hidden"], "names": []})
    del sim.state.skills["wind_catch"]
    assert carried(sim) == ["hidden", "momentum"]


def test_the_rules_that_run_follow_each_change_of_the_paths() -> None:
    """D-219: the answer is kept between questions, so it must hang on every fact that changes it."""

    def rules(sim: Simulation) -> set[str]:
        return {row.id for _, row in own._paths(sim.state, DATA)}

    sim = three()
    assert rules(sim) == {"hidden", "momentum"} == set(carried(sim))
    sim.emit("own_carried", {"paths": ["carried_marks", "hidden"], "names": []})
    assert rules(sim) == {"carried_marks", "hidden"}
    gone = sim.state.skills.pop("wind_catch")
    assert rules(sim) == {"hidden", "momentum"}
    sim.state.skills["wind_catch"] = gone
    assert rules(sim) == {"carried_marks", "hidden"}
    bare = DATA.model_copy(update={"own_things": tuple(t for t in DATA.own_things if t.id != "hidden")})
    assert {row.id for _, row in own._paths(sim.state, bare)} == {"carried_marks", "momentum"}
    sim.state.ruleset = "classes"
    assert rules(sim) == set()


def test_a_lent_skill_starts_no_path() -> None:
    sim = awake()
    sim.state.guest_skills = ["slip_away"]
    assert carried(sim) == []


def test_the_sheet_says_which_paths_are_carried_and_how_two_meet() -> None:
    sim = three()
    assert "Hidden (carried): A Shadow skill" in sheet_words(sim.state, DATA, ROWS["slip_away"])
    assert "On the Wind (not carried): When a mark" in sheet_words(sim.state, DATA, ROWS["wind_catch"])
    meets = "With both paths: At 3 momentum"
    assert meets not in sheet_words(sim.state, DATA, ROWS["stoop"])
    sim.emit("own_carried", {"paths": ["momentum", "carried_marks"], "names": []})
    assert "Hidden (not carried)" in sheet_words(sim.state, DATA, ROWS["slip_away"])
    said = [meets in sheet_words(sim.state, DATA, ROWS[s]) for s in ("stoop", "wind_catch")]
    assert said == [False, True]


# J3 and J7: off, and old saves ------------------------------------------------------------------------------


def test_paths_stay_off(force: Any) -> None:
    """A class character who somehow holds the skills has no path: no offer, no rule and no state."""
    force(Outcome.SUCCESS)
    sim = character("unseen", "stoop", rules=CANON)
    sim.rested, sim.call_counts = False, Counter()
    assert "paths" not in do(sim, "advance_time", span="rest", reason="sleep")["result"]
    assert not [k for k in sim.state.style_offered if k.startswith("own:")] and not sim.state.own_swap
    fight(sim, "strike", foes=(BRUTE,))
    start = len(sim.events)
    move(armed(sim), move="flee", skill="unseen")
    move(armed(sim), move="attack", target="f1")
    assert of(sim.events[start:], "own_changed") == [] and the(sim).own == {} and the(sim).own_words == {}


def test_old_saves_have_no_own_state(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = facing("slip_away", "stoop")
    old = sim.state.model_dump()
    for key in ("own_carried", "own_swap"):
        del old[key]
    for key in ("own", "own_words"):
        del old["fight"][key]
    for foe in old["fight"]["foes"]:
        del foe["own"]
    sim.state = GameState.model_validate(old)
    assert (sim.state.own_carried, sim.state.own_swap, the(sim).own) == ([], False, {})
    assert carried(sim) == ["hidden", "momentum"]
    move(armed(sim), move="flee", skill="slip_away")
    assert "Hidden" in _panel(sim.state)["effects"]


def test_what_a_path_holds_replays_the_same(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = facing("slip_away", "wind_catch", "wind_drop")
    sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "cursed", "exchanges": 1})
    move(armed(sim), move="flee", skill="slip_away")
    again = replay(sim.events).fight
    assert again is not None and the(sim).own_words == {"caught": "cursed"} == again.own_words
    assert the(sim).own.keys() == {"hiding", "hidden"} and again.own == the(sim).own


def test_the_waits_of_the_steps_are_shared(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = facing("slip_away", "wind_catch", "unseen")
    move(armed(sim), move="flee", skill="slip_away")
    assert sim.state.cooldowns == {"slip_away": 3, "wind_catch": 3}  # Vanish is older, and waits alone.


# The loader -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"order": 1}, "wind: two own things of order 1"),
        ({"older": ("unseen",)}, "own thing carried_marks: unseen is older, but not in skills"),
        ({"skills": ("wind_catch", "stoop")}, "skill stoop: in more than one own thing"),
    ],
)
def test_the_loader_checks_a_pair_of_paths(change: dict[str, Any], why: str) -> None:
    rows = tuple(t.model_copy(update=change) if t.id == "carried_marks" else t for t in DATA.own_things)
    assert why in _magic_problems(DATA.model_copy(update={"own_things": rows}), NAMES, CLASSES)


def test_the_loader_checks_what_an_own_effect_does() -> None:
    for params in ({"does": "fly", "says": "it flies"}, {"does": "wake"}):
        rows = tuple(
            e.model_copy(update={"params": params}) if e.id == "own_wake_your_shadow" else e
            for e in DATA.effects
        )
        problems = _effect_problems(DATA.model_copy(update={"effects": rows}), NAMES)
        assert any(p.startswith("effect own_wake_your_shadow: an own effect does one of") for p in problems)


def test_every_path_has_a_rule_and_every_rule_a_path() -> None:
    assert set(PATHS) == set(own.RULES)


def test_mp3_the_page_lists_each_path_and_opens_after_a_full_rest() -> None:
    """D-203: what the page shows to choose from is the engine's, with what leaving one costs."""
    assert own_paths.screen(made().state, DATA) is None
    two = learn(made(), "stoop", "slip_away")
    page = own_paths.screen(two.state, DATA)
    assert page is not None and page["when"].startswith("You carry every path you have.")
    two.emit("own_swap_opened", {"turn": 0})
    page = own_paths.screen(two.state, DATA)
    assert page is not None and not page["open"]  # Nothing to choose between.
    sim = three()
    page = own_paths.screen(sim.state, DATA)
    assert page is not None and not page["open"] and "after a full rest" in page["when"]
    sim.emit("own_swap_opened", {"turn": 0})
    page = own_paths.screen(sim.state, DATA)
    assert page is not None and page["open"] and "now" in page["when"]
    rows = {r["id"]: r for r in page["list"]}
    assert [i for i, r in rows.items() if r["carried"]] == carried(sim)
    assert rows["carried_marks"]["idle"] == ["Wind Catch"]
    assert "Dive Strike" not in rows["momentum"]["idle"]  # Older than the paths: it works without one.
    assert rows["hidden"]["does"] == PATHS["hidden"].short and rows["hidden"]["rule"] == PATHS["hidden"].text
    wind = [t.id for t in DATA.own_things if t.affinity == "wind" and t.id in rows]
    assert [(b["affinity"], sorted(b["ids"])) for b in page["both"]] == [("Wind", sorted(wind))]


def test_mp3_a_lent_skill_counts_as_one_you_lose_without_its_path() -> None:
    sim = three()
    sim.state.guest, sim.state.guest_skills = "shadow", ["unseen_strike"]
    page = own_paths.screen(sim.state, DATA)
    assert page is not None
    idle = next(r["idle"] for r in page["list"] if r["id"] == "hidden")
    assert idle == ["Slip Away", "Unseen Strike"]
