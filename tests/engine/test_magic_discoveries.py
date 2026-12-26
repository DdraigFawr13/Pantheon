"""Magic S6: skills discovered by use (docs/specs/magic.md J8, A6; D-056, D-058).

Fixture skills and discoveries stand in for canon (the spec's "Journeys and checks"): `cordon` is offered
after 5 clean uses of a Storm Wall skill. Each check's outcome is forced, so the rule is tested, not the dice.
"""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import magic
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import CanonError, load_data
from pantheon.world.schemas import Discovery
from tests.engine import test_magic
from tests.engine.test_magic import DATA, FIXTURES, HOUND, RULES, _skill, fight, move, of

force = test_magic.force  # The S1 tests' fixture that fixes the next checks' outcomes.

SKILLS = (
    *(s for s in FIXTURES if s.id != "cordon"),
    _skill("static_screen", "storm", "wall"),  # The Storm Wall the character practises.
    _skill("cordon", "storm", "wall", "uncommon", cost=8),  # The discovery.
    _skill("tide_screen", "tide", "ward"),
    _skill("free_spark", "storm", "bolt", pool=None, cost=0),  # Costs nothing, so never counts.
)
FOUND = tuple(
    Discovery.model_validate(d)
    for d in (
        {"skill": "cordon", "needs": {"affinity": "storm", "form": "wall", "uses": 5}},
        {"skill": "tidal_step", "needs": {"affinity": "tide", "form": "ward", "uses": 5}},
        {"skill": "iron_strike", "needs": {"affinity": "martial", "form": "strike", "uses": 5}},
    )
)
DISCOVERING = replace(RULES, data=DATA.model_copy(update={"skills": SKILLS, "discoveries": FOUND}))
WALL = {"move": "guard", "skill": "static_screen"}


def walling(*skills: str) -> Simulation:
    sim = test_magic.character("static_screen", *skills, rules=DISCOVERING)
    if not sim.state.affinities.get("storm"):
        sim.emit("affinity_raised", {"affinity": "storm", "rank": 1})
    fight(sim, "strike", foes=(HOUND,))
    return sim


def uses(sim: Simulation, times: int, **args: Any) -> list[tuple[str, dict[str, Any]]]:
    """Use a skill `times` times in the fight, resting its cooldown and pool between; returns the events."""
    events: list[tuple[str, dict[str, Any]]] = []
    for _ in range(times):
        sim.emit("effect_applied", {"kind": "heal", "amount": 0, "source": "rest", "reason": "breath"})
        events += move(sim, **(args or WALL))["events"]
    return events


def test_d056_discovery_after_clean_uses_once_per_tier(force: Any) -> None:
    """J8: the fifth clean use brings the offer at once; taking it spends the tier's one offer."""
    sim = walling("tideward")
    force(Outcome.SUCCESS)
    four = uses(sim, 4)
    assert len(of(four, "skill_resolved")) == 4
    assert of(four, "skill_resolved")[0] == {
        "skill": "static_screen",
        "affinity": "storm",
        "form": "wall",
        "move": "guard",
        "clean": True,
    }
    assert not of(four, "discovery_offered")
    fifth = uses(sim, 1)
    assert of(fifth, "discovery_offered") == [{"skill": "cordon", "tier": 1}]
    assert sim.state.discovery_offer == "cordon" and sim.state.skill_uses == {"storm:wall": 5}

    start = len(sim.events)
    magic.choose_discovery(sim, "cordon")
    assert sim.events[start:] == [
        (
            "skill_gained",
            {"skill": "cordon", "rank": 1, "rarity": "uncommon", "from_discovery": True, "changed": "cordon"},
        )
    ]
    assert sim.state.skills["cordon"] == 1 and sim.state.discovery_offer is None
    # Tideward's five clean uses would earn Tidal Step, but this tier's discovery is spent.
    later = uses(sim, 5, move="guard", skill="tideward")
    assert sim.state.skill_uses["tide:ward"] == 5
    assert not of(later, "discovery_offered")


def test_d056_discovery_declined_still_spends_the_tier_and_the_next_tier_offers_again(force: Any) -> None:
    sim = walling("tideward")
    force(Outcome.TRIUMPH)
    uses(sim, 5)
    magic.choose_discovery(sim, "Decline")
    assert of(sim.events, "discovery_declined") == [{"skill": "cordon"}]
    assert sim.state.discovery_offer is None and "cordon" not in sim.state.skills
    assert not of(uses(sim, 5, move="guard", skill="tideward"), "discovery_offered")
    sim.emit("level_up", {"level": 11, "xp_spent": 0, "gains": {}, "free_points": 0})  # Tier 2.
    # The next clean use at Tier 2 offers the lowest ready id: cordon, declined at Tier 1, before tidal_step.
    assert of(uses(sim, 1), "discovery_offered") == [{"skill": "cordon", "tier": 2}]


def test_d056_discovery_failed_and_costly_uses_do_not_count(force: Any) -> None:
    sim = walling()
    force(Outcome.FAILURE, Outcome.SUCCESS_AT_COST, Outcome.SUCCESS)
    events = uses(sim, 3)
    assert [p["clean"] for p in of(events, "skill_resolved")] == [False, False, True]
    assert sim.state.skill_uses == {"storm:wall": 1}


def test_d056_discovery_skills_with_no_cost_never_count(force: Any) -> None:
    sim = walling("free_spark")
    force(Outcome.SUCCESS)
    events = move(sim, move="attack", target="f1", skill="free_spark")["events"]
    assert not of(events, "skill_resolved") and not sim.state.skill_uses


def test_d056_discovery_martial_skills_key_as_martial(force: Any) -> None:
    sim = walling("iron_strike")
    force(Outcome.FAILURE)  # Failed strikes still resolve, so the foe stands for all five.
    uses(sim, 5, move="attack", target="f1", skill="iron_strike", stat="vigor")
    force(Outcome.SUCCESS)
    sim.state.skill_uses["martial:strike"] = 4  # Four clean strikes before this one.
    events = move(sim, move="attack", target="f1", skill="iron_strike", stat="vigor")["events"]
    assert of(events, "skill_resolved")[0]["affinity"] is None
    assert sim.state.skill_uses["martial:strike"] == 5
    # Iron Strike is already on the sheet, so it is not offered; nothing else is ready.
    assert not of(events, "discovery_offered")


def test_d056_discovery_cast_outside_fights_counts_with_its_purpose(force: Any) -> None:
    sim = test_magic.character("static_screen", rules=DISCOVERING)
    sim.emit("affinity_raised", {"affinity": "storm", "rank": 1})
    force(Outcome.SUCCESS)
    args = {"skill": "static_screen", "purpose": "cross", "target": "the ford", "stat": "intellect"}
    result = apply_tool(sim, "cast", {**args, "challenge_tier": 1})
    assert result.accepted, result.reason
    assert of(sim.events, "skill_resolved")[-1]["move"] == "cross"
    assert sim.state.skill_uses == {"storm:wall": 1}


def test_d056_discovery_choices_are_checked_and_change_nothing_when_refused(force: Any) -> None:
    sim = walling()
    with pytest.raises(Rejected, match="no discovery"):
        magic.choose_discovery(sim, "cordon")
    force(Outcome.SUCCESS)
    uses(sim, 5)
    start = len(sim.events)
    with pytest.raises(Rejected, match="choose cordon or decline"):
        magic.choose_discovery(sim, "tidal_step")
    assert len(sim.events) == start
    assert sim.state.discovery_offer == "cordon"


def test_d056_discovery_offer_waits_while_one_is_open(force: Any) -> None:
    sim = walling("tideward")
    force(Outcome.SUCCESS)
    uses(sim, 5)
    sim.emit("level_up", {"level": 11, "xp_spent": 0, "gains": {}, "free_points": 0})
    assert not of(uses(sim, 5, move="guard", skill="tideward"), "discovery_offered")  # Cordon still open.
    assert sim.state.discovered_tiers == [1]


def test_d056_discovery_replays_to_the_same_state(force: Any) -> None:
    sim = walling()
    force(Outcome.SUCCESS)
    uses(sim, 5)
    magic.choose_discovery(sim, "cordon")
    again = replay(sim.events, GameState())
    assert again.skill_uses == sim.state.skill_uses
    assert again.discovered_tiers == [1] and again.discovery_offer is None
    assert again.skills["cordon"] == 1
    old = replay([e for e in sim.events if e[0] not in {"skill_resolved", "discovery_offered"}], GameState())
    assert old.skill_uses == {} and old.discovered_tiers == []  # A save from before S6 folds to defaults.


def test_d056_discovery_shows_on_the_ledger(force: Any) -> None:
    sim = walling()
    force(Outcome.SUCCESS)
    lines = ledger_lines(uses(sim, 5), DISCOVERING.data)
    assert any("Discovery" in line and "Cordon" in line for line in lines)  # By name, as the sheet shows it.
    start = len(sim.events)
    magic.choose_discovery(sim, "cordon")
    assert any("your own discovery" in line for line in ledger_lines(sim.events[start:], DISCOVERING.data))
    assert not any("skill_resolved" in line for line in lines)


def test_d058_canon_discoveries_name_discovery_only_skills_of_their_affinity() -> None:
    skills = {s.id: s for s in DATA.skills}
    assert {d.skill for d in DATA.discoveries} == {"cordon", "tidal_step", "searing_mark"}
    for found in DATA.discoveries:
        assert found.needs.uses >= 5
        assert skills[found.skill].affinity == found.needs.affinity
        assert not skills[found.skill].classes  # No class offers a discovery.


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("{skill: cordon,", "{skill: thunderclap,", "discovery thunderclap: unknown skill"),
        ("affinity: storm, form: bolt", "affinity: tide, form: bolt", "needs tide uses but is storm"),
        ("form: bolt, uses: 8", "form: bolt, uses: 4", "greater than or equal to 5"),
    ],
)
def test_d058_discoveries_are_checked_on_load(tmp_path: Path, old: str, new: str, message: str) -> None:
    world = Path(__file__).resolve().parents[2] / "world" / "data"
    for f in world.glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    found = tmp_path / "discoveries.yaml"
    found.write_text(found.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    with pytest.raises(CanonError, match=message):
        load_data(tmp_path)
