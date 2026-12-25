"""Magic S7: branches at Tier 2 (docs/specs/magic.md J9, A9; D-056, D-058).

Fixture skills stand in for canon; the branches are canon's `branches.yaml`. Each check's outcome is forced,
so the rule is tested, not the dice. The character reaches level 11 by passing the Ascension Trial.
"""

import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import branches
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import size_of
from pantheon.engine.progression import level_up
from pantheon.engine.state import replay, xp_to_next
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import CanonError, load_data
from pantheon.world.schemas import Branch
from tests.engine import test_magic
from tests.engine.test_magic import DATA, FIXTURES, HOUND, RULES, _skill, fight, move, of
from tests.trial_scene import face

force = test_magic.force  # The S1 tests' fixture that fixes the next checks' outcomes.

SKILLS = (*FIXTURES, _skill("gust_step", "wind", "move"), _skill("rock_fist", "stone", "strike"))
BRANCHING = replace(RULES, data=DATA.model_copy(update={"skills": SKILLS}))


def at_level_ten(*skills: str, ranks: dict[str, int], uses: dict[str, int]) -> Simulation:
    """A Warden at level 10 with full XP, the given affinity ranks and clean uses, ready for the Trial."""
    sim = test_magic.character(*skills, rules=BRANCHING)
    sim.emit("level_up", {"level": 10, "xp_spent": 0, "gains": {}, "free_points": 0})
    sim.emit("xp_gained", {"amount": xp_to_next(10), "kind": "milestone", "reason": "a long road"})
    sim.state.affinities = {}  # Only the given ranks: the Warden's own affinity would muddy A9's order.
    for affinity, rank in ranks.items():
        sim.emit("affinity_raised", {"affinity": affinity, "rank": rank})
    for key, count in uses.items():
        affinity, form = key.split(":")
        for _ in range(count):
            used = {"skill": "x", "affinity": affinity, "form": form, "move": "m", "clean": True}
            sim.emit("skill_resolved", used)
    return sim


def ascend(sim: Simulation, force: Any) -> list[tuple[str, dict[str, Any]]]:
    force(Outcome.SUCCESS)
    start = len(sim.events)
    assert face(sim) == "ascend"
    assert sim.state.level == 11
    return sim.events[start:]


def test_d056_branch_offer_order_and_effect(force: Any) -> None:
    """J9: Storm is the main affinity; Thunder (Bolt) comes first; then a Storm Bolt reads one row up."""
    sim = at_level_ten(
        "spark_bolt", "ember_bolt", ranks={"storm": 2, "flame": 1}, uses={"storm:bolt": 4, "storm:wall": 2}
    )
    events = ascend(sim, force)
    assert of(events, "branch_offered") == [{"affinity": "storm", "options": ["thunder", "static"]}]
    assert sim.state.branch_offers == ["thunder", "static"]

    start = len(sim.events)
    branches.choose_branch(sim, "Thunder")
    assert sim.events[start:] == [("branch_chosen", {"branch": "thunder", "affinity": "storm"})]
    assert sim.state.branch == "thunder" and sim.state.branch_offers == []

    fight(sim, "strike", "strike", foes=({**HOUND, "tier": 2}, {**HOUND, "tier": 2}))
    force(Outcome.SUCCESS)
    spark = of(move(sim, move="attack", target="f1", skill="spark_bolt")["events"], "form_applied")
    assert spark[0]["size"] == "uncommon"  # Spark Bolt is Common; Thunder reads it one row up.
    sim.emit("effect_applied", {"kind": "heal", "amount": 0, "source": "rest", "reason": "breath"})
    ember = of(move(sim, move="attack", target="f2", skill="ember_bolt")["events"], "form_applied")
    assert ember[0]["size"] == "common"  # A Flame Bolt is not Thunder's.


def test_d056_branch_order_with_no_uses_is_by_id(force: Any) -> None:
    sim = at_level_ten(ranks={"storm": 2}, uses={})
    offered = of(ascend(sim, force), "branch_offered")
    assert offered == [{"affinity": "storm", "options": ["static", "thunder"]}]


def test_d056_branch_main_affinity_ties_by_uses_then_id(force: Any) -> None:
    """A9: highest rank first; a tie goes to the affinity with more clean uses, then the lower id."""
    by_uses = at_level_ten(ranks={"frost": 2, "tide": 2}, uses={"tide:mend": 3, "frost:bolt": 1})
    assert of(ascend(by_uses, force), "branch_offered")[0]["affinity"] == "tide"
    by_id = at_level_ten(ranks={"tide": 2, "frost": 2}, uses={})
    assert of(ascend(by_id, force), "branch_offered")[0]["affinity"] == "frost"


def test_d056_branch_falls_back_to_the_next_affinity_with_branches(force: Any) -> None:
    """Third-pass rules: Mind has no branches, so the next affinity by A9's order is used; none, no offer."""
    sim = at_level_ten(ranks={"mind": 2, "wind": 1}, uses={})
    assert of(ascend(sim, force), "branch_offered") == [{"affinity": "wind", "options": ["gale", "squall"]}]
    none = at_level_ten(ranks={"mind": 2}, uses={})
    assert not of(ascend(none, force), "branch_offered") and none.state.branch_offers == []


def test_d056_branch_offered_only_on_reaching_level_eleven(force: Any) -> None:
    sim = at_level_ten(ranks={"storm": 2}, uses={})
    ascend(sim, force)
    branches.choose_branch(sim, "static")
    sim.emit("xp_gained", {"amount": xp_to_next(11), "kind": "milestone", "reason": "more"})
    start = len(sim.events)
    level_up(sim)
    assert sim.state.level == 12 and not of(sim.events[start:], "branch_offered")


def test_d056_branch_choice_rejections(force: Any) -> None:
    sim = at_level_ten(ranks={"storm": 2}, uses={})
    with pytest.raises(Rejected, match="no branch is on offer"):
        branches.choose_branch(sim, "thunder")
    ascend(sim, force)
    with pytest.raises(Rejected, match="choose static or thunder"):
        branches.choose_branch(sim, "wildfire")
    branches.choose_branch(sim, "thunder")
    with pytest.raises(Rejected, match="no branch is on offer"):
        branches.choose_branch(sim, "static")


def test_d056_branch_size_up_divine_stays_divine() -> None:
    sim = at_level_ten("spark_bolt", ranks={"storm": 2}, uses={})
    sim.emit("branch_offered", {"affinity": "storm", "options": ["thunder", "static"]})
    sim.emit("branch_chosen", {"branch": "thunder", "affinity": "storm"})
    sim.state.skill_rarity["spark_bolt"] = "divine"
    assert size_of(sim.state, sim.rules.data, "spark_bolt")["rarity"] == "divine"


def test_d056_branch_adds_condition_on_clean_hits(force: Any) -> None:
    """Undertow: a clean Tide Bolt holds its target for the size row's `condition_exchanges`."""
    tide_bolt = _skill("tide_lash", "tide", "bolt")
    rules = replace(RULES, data=DATA.model_copy(update={"skills": (*SKILLS, tide_bolt)}))
    sim = test_magic.character("tide_lash", rules=rules)
    sim.emit("affinity_raised", {"affinity": "tide", "rank": 1})
    sim.emit("branch_offered", {"affinity": "tide", "options": ["undertow", "current"]})
    sim.emit("branch_chosen", {"branch": "undertow", "affinity": "tide"})
    fight(sim, "strike", "strike")
    force(Outcome.FAILURE)
    missed = move(sim, move="attack", target="f1", skill="tide_lash")["events"]
    assert not of(missed, "condition_applied")
    sim.emit("effect_applied", {"kind": "heal", "amount": 0, "source": "rest", "reason": "breath"})
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="tide_lash")
    exchanges = DATA.sizes.rows["common"].condition_exchanges  # type: ignore[union-attr]
    assert of(done["events"], "condition_applied") == [
        {"foe": "f1", "name": "Ash Hound", "condition": "held", "exchanges": exchanges}
    ]


def test_d056_branch_condition_not_yet_in_canon_does_nothing(force: Any) -> None:
    """Quake's `shaken` comes with magic S3; until conditions.yaml has it, the modifier applies nothing."""
    if DATA.condition_of("shaken") is not None:
        pytest.skip("conditions.yaml has shaken: the effect is live")  # Magic S3 has landed.
    sim = test_magic.character("rock_fist", rules=BRANCHING)
    sim.emit("affinity_raised", {"affinity": "stone", "rank": 1})
    sim.emit("branch_offered", {"affinity": "stone", "options": ["quake", "bulwark"]})
    sim.emit("branch_chosen", {"branch": "quake", "affinity": "stone"})
    fight(sim, "strike", "strike")
    force(Outcome.SUCCESS)
    assert not of(move(sim, move="attack", target="f1", skill="rock_fist")["events"], "condition_applied")


def test_d056_branch_state_replays_and_reads_in_the_ledger(force: Any) -> None:
    sim = at_level_ten(ranks={"storm": 2}, uses={})
    ascend(sim, force)
    branches.choose_branch(sim, "thunder")
    again = replay(sim.events)
    assert again.branch == "thunder" and again.branch_offers == []
    lines = ledger_lines([e for e in sim.events if e[0].startswith("branch")], sim.rules.data)
    assert lines == [
        "[bold]Branch:[/bold] Storm opens into Static or Thunder",
        "[bold]Branch:[/bold] Thunder, a branch of Storm",
    ]


def test_d056_branch_canon_is_checked(tmp_path: Path) -> None:
    """The schema refuses `adds_condition` without a condition; the loader refuses an unknown affinity."""
    assert len(DATA.branches) == 12
    assert {b.affinity for b in DATA.branches} == {"flame", "frost", "storm", "stone", "wind", "tide"}
    with pytest.raises(ValueError, match="condition"):
        Branch.model_validate(
            {"id": "x", "name": "X", "affinity": "stone", "favours": "strike", "modifier": "adds_condition"}
        )
    folder = tmp_path / "data"
    shutil.copytree(Path("world/data"), folder)
    path = folder / "branches.yaml"
    path.write_text(
        path.read_text(encoding="utf-8").replace("tide, favours: mend", "tides, favours: mend"),
        encoding="utf-8",
    )
    with pytest.raises(CanonError, match="branch current: unknown affinity tides"):
        load_data(folder)
