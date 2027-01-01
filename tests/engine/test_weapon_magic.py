"""ENG-12. An actual weapon in hand, including between fights."""

from typing import Any

from pantheon.engine import foe_hp
from pantheon.engine.checks import STEP, Outcome
from pantheon.engine.state import GameState
from pantheon.engine.tools import apply_tool, equip_item
from pantheon.engine.traits import bonuses, rolled_stat
from tests.engine.test_magic import DATA, force, move
from tests.engine.test_own import awake, facing

__all__ = ["force"]
SKILLS = ("conjure_weapon", "mana_blade")


def test_eng12_field_weapon_and_edge_round_trip() -> None:
    sim = awake(*SKILLS)
    s = sim.state
    s.inventory["dagger"] = 1
    s.equipped["weapon"] = "dagger"
    args = dict(purpose="other", target="spear", stat="intellect", challenge_tier=0)
    for skill in SKILLS:
        result = apply_tool(sim, "cast", dict(args, skill=skill))
        assert result.accepted, result.reason
    assert s.conjured == "spear" and s.edge_attacks == 2
    assert foe_hp.weapon(GameState.model_validate_json(s.model_dump_json()), DATA, edged=True) == 9
    equip_item(sim, "dagger")
    assert not s.conjured and not s.edge_attacks and foe_hp.weapon(s, DATA, edged=True) == 5


def test_eng12_attack_follow_through_and_technique(force: Any) -> None:
    sim = facing(*SKILLS, hits=100)
    force(Outcome.SUCCESS)
    move(sim, move="attack", skill="conjure_weapon", choice="spear", target="f1")
    s = sim.state
    assert s.conjured == "spear" and foe_hp.weapon(s, DATA, edged=True) == 6
    assert ("Conjured spear", STEP) in bonuses(s, DATA, "agility", None, "attack")
    assert rolled_stat(s, DATA, None, "agility") == "agility"
    assert rolled_stat(s, DATA, "mana_blade", "agility", "attack") == "agility"
    move(sim, move="attack", skill="mana_blade", target="f1")
    assert s.edge_attacks == 2
    for left in (1, 0):
        assert foe_hp.weapon(s, DATA, edged=True) == 9
        move(sim, move="attack", stat="agility", target="f1")
        assert s.edge_attacks == left
    assert foe_hp.weapon(s, DATA, edged=True) == 6


def test_eng12_physical_edge_refresh_and_miss(force: Any) -> None:
    sim = facing(*SKILLS, hits=100)
    s = sim.state
    s.equipped["weapon"] = "dagger"
    force(Outcome.SUCCESS)
    for _ in range(2):
        move(sim, move="attack", skill="mana_blade", target="f1")
        assert s.edge_attacks == 2 and foe_hp.weapon(s, DATA, edged=True) == 8
    force(Outcome.FAILURE)
    move(sim, move="attack", stat="vigor", target="f1")
    assert s.edge_attacks == 1
    move(sim, move="attack", skill="conjure_weapon", choice="axe", target="f1")
    assert s.conjured == "axe" and not s.edge_attacks
    assert foe_hp.weapon(s, DATA, edged=True) == 6


def test_eng12_no_spend_for_ambiguous_shape_and_dismissal() -> None:
    from pantheon.engine.tools import unequip_item

    sim = awake(*SKILLS)
    args = dict(purpose="other", skill="conjure_weapon", stat="intellect", challenge_tier=0)
    before = sim.state.mana
    assert not apply_tool(sim, "cast", dict(args, target="axe or spear")).accepted
    assert sim.state.mana == before
    assert apply_tool(sim, "cast", dict(args, target="a hammer")).accepted
    assert sim.state.conjured == "hammer"
    unequip_item(sim, "weapon")
    assert not sim.state.conjured and sim.state.mana == before - 10


def test_eng12_edge_damage_preview_agrees_with_one_physical_hit(force: Any) -> None:
    from pantheon.ui.cli.foe_lines import promise

    sim = facing(*SKILLS, hits=100)
    force(Outcome.SUCCESS)
    move(sim, move="attack", skill="conjure_weapon", choice="spear", target="f1")
    move(sim, move="attack", skill="mana_blade", target="f1")
    s = sim.state
    check = dict(move="attack", stat="agility", target="f1")
    before = s.model_dump()
    expected = promise(s, sim.rules, check)
    assert "Conjured spear 6 + Mana Blade 3" in expected.full and s.model_dump() == before
    events = move(sim, **check)["events"]
    damage = next(p["damage"] for k, p in events if k == "foe_hit")
    assert expected.short == f"{damage} damage"
    assert not any(k == "skill_spent" for k, _ in events)


def test_eng12_paid_edge_survives_a_guard_and_ends_when_downed(force: Any) -> None:
    from pantheon.engine.state import apply_event

    sim = facing(*SKILLS, hits=100)
    force(Outcome.SUCCESS)
    move(sim, move="attack", skill="conjure_weapon", choice="hammer", target="f1")
    move(sim, move="attack", skill="mana_blade", target="f1")
    move(sim, move="guard", stat="vigor")
    assert sim.state.edge_attacks == 2
    apply_event(sim.state, "downed", {})
    assert sim.state.conjured is None and not sim.state.edge_attacks


def test_eng12_new_spear_replaces_weapon_before_damage_and_replays(force: Any) -> None:
    from pantheon.engine.state import replay

    sim = facing(*SKILLS, hits=100)
    s = sim.state
    before = s.model_copy(deep=True)
    force(Outcome.SUCCESS)
    events = move(sim, move="attack", skill="conjure_weapon", target="f1", choice="spear")["events"]
    hit = next(p for k, p in events if k == "foe_hit")
    assert hit["damage"] == max(s.stats["agility"], s.stats["vigor"]) + foe_hp.for_level(s, DATA) + 6
    restored = replay(events, start=before)
    assert restored.conjured == "spear" and restored.edge_attacks == 0
    assert restored.equipped == s.equipped and restored.mana == s.mana


def test_eng12_intellect_improves_damage_only(force: Any) -> None:
    from pantheon.engine.tools import check_preview, own_stat
    from pantheon.ui.cli.foe_lines import promise

    force(Outcome.SUCCESS)
    sim = facing(*SKILLS, hits=100)
    s = sim.state
    s.stats.update(vigor=18, agility=20, intellect=39)
    for action, stat in [
        (dict(skill="conjure_weapon", choice="spear", stat="agility"), "agility"),
        (dict(skill="mana_blade", stat="vigor"), "vigor"),
        (dict(stat="intellect"), "agility"),
    ]:
        check = dict(move="attack", target="f1", **action)
        assert own_stat(s, DATA, check)["stat"] == stat
        chance = check_preview(s, DATA, check).chance
        s.stats["intellect"] = 200
        assert check_preview(s, DATA, check).chance == chance
        s.stats["intellect"] = 39
        expected = promise(s, sim.rules, check)
        events = move(sim, **check)["events"]
        assert next(p["stat"] for k, p in events if k == "check_resolved") == stat
        damage = next(p["damage"] for k, p in events if k == "foe_hit")
        if expected.short:
            assert expected.short == f"{damage} damage"
        assert damage == s.stats[stat] + foe_hp.for_level(s, DATA) + 7 + (4 if "skill" not in check else 0)
    assert foe_hp.weapon(s, DATA, edged=True) == 11
    s.stats["intellect"] = 999
    assert foe_hp.weapon(s, DATA, edged=True) == 25
