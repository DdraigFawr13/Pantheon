"""Skills rework S7 (D-107; docs/specs/skills-rework.md, J6 and Invented skills): `invent_skill`."""

import yaml

from pantheon.engine import magic
from pantheon.engine.state import GameState, replay
from pantheon.engine.tools import apply_tool
from pantheon.engine.traits import skill_data
from pantheon.engine.version import RULES_VERSION
from pantheon.narrator.loop import SCRIBE_TOOLS
from pantheon.ui.cli.session import invented_lines
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

WARD = {
    "name": "Ancestors' Cover",
    "affinity": "spirit",
    "form": "ward",
    "effects": ["spirit_ancestor"],
    "fx": "The dead stand with you: +10 to every check this scene",
    "blurb": "Names whispered at your back.",
}


def gravewalker():  # type: ignore[no-untyped-def]
    sim = make(class_id="gravewalker")
    sim.emit("affinity_raised", {"affinity": "spirit", "rank": 1})  # The spec's J6 character holds Spirit.
    return sim


def test_j6_invent_offer_take() -> None:
    sim = gravewalker()
    sim = turn(sim)
    result = call(sim, "invent_skill", **WARD)
    assert result["skill"] == "ancestors_cover" and result["rarity"] == "common"
    kinds = [t for t, _ in sim.events]
    assert kinds[-2:] == ["skill_invented", "discovery_offered"]
    made = sim.state.invented["ancestors_cover"]
    assert (made.pool, made.cost, made.cooldown, made.classes) == ("mana", 10, 0, ())
    assert made.effects == ("spirit_ancestor",) and sim.state.invented_turns["ancestors_cover"] == 1
    assert sim.state.discovery_offer == "ancestors_cover"
    assert sim.state.discovered_tiers == []  # Not a discovery: the tier's own offer is still to come.
    assert "ancestors_cover" not in sim.state.skills
    assert_replays(sim)
    magic.choose_discovery(sim, "ancestors_cover")
    assert sim.state.skills["ancestors_cover"] == 1 and sim.state.discovery_offer is None
    assert sim.state.skill_rarity["ancestors_cover"] == "common"
    assert magic.size_of(sim.state, DATA, "ancestors_cover")["rarity"] == "common"
    assert skill_data(sim.state, DATA, "ancestors_cover") is made
    assert_replays(sim)
    (line,) = invented_lines(sim.state)
    row = yaml.safe_load(line)  # One skills.yaml line; the comment carries the turn.
    assert row[0]["id"] == "ancestors_cover" and row[0]["effects"] == ["spirit_ancestor"]
    assert line.endswith("# invented turn 1")


def test_j6_rejections() -> None:
    sim = gravewalker()
    assert "frost" in refused(sim, "invent_skill", **{**WARD, "effects": ["frost_chill"]})
    assert "1 or 2" in refused(
        sim, "invent_skill", **{**WARD, "effects": ["spirit_ancestor", "spirit_possess", "spirit_banish"]}
    )
    assert "no flame affinity" in refused(
        sim, "invent_skill", **{**WARD, "affinity": "flame", "effects": ["flame_burn"]}
    )
    assert "clashes" in refused(sim, "invent_skill", **{**WARD, "name": "Iron Guard"})
    assert "clashes" in refused(sim, "invent_skill", **{**WARD, "name": "ember   brand"})
    assert "signature" in refused(sim, "invent_skill", **{**WARD, "effects": ["nonsense"]})
    assert "signature" in refused(sim, "invent_skill", **{**WARD, "effects": ["own_y_spirit_ward"]})
    assert "1 or 2" in refused(
        sim, "invent_skill", **{**WARD, "effects": ["spirit_possess", "spirit_possess"]}
    )
    assert "1 or 2" in refused(sim, "invent_skill", **{**WARD, "effects": []})
    assert "form" in refused(sim, "invent_skill", **{**WARD, "form": "fireball"})
    call(sim, "invent_skill", **WARD)
    assert "already open" in refused(sim, "invent_skill", **{**WARD, "name": "Another"})
    magic.choose_discovery(sim, "decline")
    assert "clashes" in refused(sim, "invent_skill", **WARD)  # A declined name stays taken.


def test_s7_no_invention_in_a_fight() -> None:
    sim = gravewalker()
    sim.state.fight = object()  # type: ignore[assignment]
    assert "fight" in refused(sim, "invent_skill", **WARD)


def test_s7_declined_is_kept_and_never_offered_again() -> None:
    sim = gravewalker()
    call(sim, "invent_skill", **WARD)
    magic.choose_discovery(sim, "decline")
    assert sim.state.discovery_offer is None and sim.state.invented_declined == ["ancestors_cover"]
    assert "ancestors_cover" in sim.state.invented and "ancestors_cover" not in sim.state.skills
    magic.maybe_offer_discovery(sim)
    assert sim.state.discovery_offer is None
    assert_replays(sim)


def test_s7_engine_sets_rarity_pool_cost_cooldown() -> None:
    sim = gravewalker()
    call(sim, "invent_skill", **{**WARD, "form": "strike", "effects": ["spirit_banish"]})
    assert sim.state.invented["ancestors_cover"].pool == "stamina"
    magic.choose_discovery(sim, "decline")
    sim.state.level = 11  # Tier 2.
    call(sim, "invent_skill", **{**WARD, "name": "Grave Hold", "form": "bind", "effects": ["spirit_possess"]})
    held = sim.state.invented["grave_hold"]
    assert (held.rarity, held.pool, held.cost, held.cooldown) == ("uncommon", "mana", 16, 2)


def test_s7_canon_row_wins_over_an_invented_one() -> None:
    sim = gravewalker()
    call(sim, "invent_skill", **WARD)
    canon = DATA.model_copy(
        update={
            "skills": (*DATA.skills, sim.state.invented["ancestors_cover"].model_copy(update={"cost": 9}))
        }
    )
    assert skill_data(sim.state, canon, "ancestors_cover").cost == 9  # type: ignore[union-attr]
    assert skill_data(sim.state, DATA, "ancestors_cover").cost == 10  # type: ignore[union-attr]


def test_s7_old_save_still_loads() -> None:
    old = GameState().model_dump()
    for key in ("invented", "invented_turns", "invented_declined"):
        del old[key]
    state = GameState.model_validate(old)
    assert state.invented == {} and state.invented_declined == []
    assert invented_lines(state) == ["No skills invented."]


def test_s7_tool_is_a_scribe_tool_and_version_moved() -> None:
    assert "invent_skill" in SCRIBE_TOOLS
    assert apply_tool(make(), "invent_skill", {}).accepted is False  # Missing fields refuse, not crash.
    assert tuple(int(n) for n in RULES_VERSION.split(".")) >= (2026, 12, 13)  # As numbers: .100 is after .13.
    assert replay([]) == GameState()
