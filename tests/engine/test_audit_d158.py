"""D-158: the engine defects the 2026-12-22 audit found, one test each."""

from typing import Any

import pytest

from pantheon.engine import oaths
from pantheon.engine.preview import chance
from pantheon.engine.progression import absorb_shard
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from tests.engine.test_affinity_learning import COMMON_FLAME, UNCOMMON_FLAME, _set, _shard
from tests.engine.test_magic import RULES as MAGIC_RULES
from tests.engine.test_magic import character, fight
from tests.engine.test_oath_levels import _at, _hurt_fight
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_rifts import inside, won
from tests.engine.test_weaves import MOVE, _woven_sim
from tests.test_m4_oath_conflicts import RAISE, _sim

DEBT = {"description": "Marrow is owed a crossing", "due_condition": "at the ferry"}


def _hooked() -> tuple[Simulation, int]:
    sim = make()
    hook_id = int(call(sim, "register_hook", **DEBT)["hook_id"])
    return sim, hook_id


def test_nar05_a_story_hook_closes_once_the_story_settles_it() -> None:
    sim, hook_id = _hooked()
    assert "registered this turn" in refused(sim, "resolve_hook", hook_id=hook_id, reason="paid")
    sim = turn(sim)
    assert "no hook 99" in refused(sim, "resolve_hook", hook_id=99, reason="paid")
    assert "how the story settled it" in refused(sim, "resolve_hook", hook_id=hook_id, reason=" ")
    call(sim, "resolve_hook", hook_id=hook_id, reason="Wren rowed Marrow over")
    assert next(h for h in sim.state.hooks if h.id == hook_id).resolved
    assert "already closed" in refused(sim, "resolve_hook", hook_id=hook_id, reason="again")
    assert_replays(sim)


@pytest.mark.parametrize(
    ("extra", "words"),
    [({"petition_god": "veshra"}, "a god's"), ({"bounty": "b"}, "a bounty")],
)
def test_nar05_hooks_with_their_own_tool_stay_open(extra: dict[str, Any], words: str) -> None:
    sim, hook_id = _hooked()
    sim = turn(sim)
    hook = next(h for h in sim.state.hooks if h.id == hook_id)
    for key, value in extra.items():
        setattr(hook, key, value)
    assert words in refused(sim, "resolve_hook", hook_id=hook_id, reason="done")
    assert not hook.resolved


def test_d116_a_refilled_floor_pays_only_for_a_new_win() -> None:
    sim = inside()
    won(sim)
    call(sim, "clear_floor", reason="search")
    sim = turn(sim)
    sim.emit("time_advanced", {"minutes": 7 * 24 * 60, "reason": "days on the floor"})
    assert "win a new fight" in refused(sim, "clear_floor", reason="again")
    won(sim)
    assert call(sim, "clear_floor", reason="the new ones")["xp"] > 0
    assert_replays(sim)


def test_eng07_a_shard_of_an_offered_skill_waits_for_the_offer() -> None:
    sim = _woven_sim()
    sim.emit("fight_ended", {"result": "victory"})
    index = _shard(sim, "skill", COMMON_FLAME)
    sim.emit("skill_offered", {"options": [COMMON_FLAME, "kindle"]})
    with pytest.raises(Rejected, match="on offer now"):
        absorb_shard(sim, index)
    assert len(sim.state.shards) == index + 1


def test_mas2_a_taught_skill_keeps_its_own_rarity() -> None:
    sim = _woven_sim()
    sim.emit("fight_ended", {"result": "victory"})
    _set(sim, "flame", 40)
    row = next(s for s in DATA.skills if s.id == UNCOMMON_FLAME)
    call(sim, "introduce_npc", name="Ilse Varrow", role="smith", tier=2, disposition="friendly")
    sim = turn(sim)
    call(sim, "name_teacher", npc="Ilse Varrow", skills=[row.id], reason="she offers")
    sim.emit("currency_changed", {"delta_cp": 100_000, "reason": "a purse"})
    for _ in range(2):  # Six days, three a call.
        call(sim, "train", skill=row.id, days=3, teacher="Ilse Varrow", reason="at the forge")
        sim = turn(sim)
    assert row.id in sim.state.skills and sim.state.skill_rarity[row.id] == "uncommon"


def test_mas4_a_woven_blood_price_is_shown_as_the_hp_it_takes() -> None:
    sim = _woven_sim(skill="x_reaver_crimson_tide")  # A Blood strike paid in mana.
    _set(sim, "blood", 30)
    sim.emit("affinity_woke", {"affinity": "blood", "value": 30, "rank": 2, "reason": "shard"})
    _set(sim, "blood", 30)
    cast = {**MOVE, "skill": "x_reaver_crimson_tide", "weave": ["blood_bloodprice"]}
    cast["stat"] = DATA.affinity_rules.stat_of["blood"]
    seen = apply_tool(sim, "fight_move", cast)
    assert seen.accepted, seen.reason
    before = len(sim.events)
    done = apply_tool(sim, "fight_move", {**cast, "confirmed": True})
    assert done.accepted, done.reason
    paid = [p for t, p in sim.events[before:] if t == "effect_applied" and p["source"] == "blood_price"]
    assert f": {paid[0]['amount']} HP. " in seen.data["preview"]


def test_d103_a_sure_flight_is_previewed_as_certain() -> None:
    from dataclasses import replace

    sim = fight(character("short_fold", rules=replace(MAGIC_RULES, data=DATA)), "strike")
    assert chance(sim.state, DATA, {"move": "flee", "stat": "agility", "skill": "short_fold"}) == "certain"


def test_d147_an_oath_in_an_open_clash_is_not_breached_by_its_burden() -> None:
    sim = _sim()
    assert apply_tool(sim, "raise_oath_conflict", RAISE).accepted
    broken = {"oath_id": "held_line", "situation": "She left the landing.", "kept": False}
    result = apply_tool(sim, "test_burden", broken)
    assert not result.accepted and "open clash" in result.reason
    assert sim.state.clash is not None and not sim.state.breached
    assert len(oaths.clash_choices(sim.state, DATA)) == 2


def test_d059_a_harvest_and_the_exchanges_regen_stop_at_the_full_pool() -> None:
    for seed in range(80):
        sim = _hurt_fight(
            _at("last_rest", "chosen"), seed, [{"name": "Rat", "tier": 1, "threat": "minion", "person": True}]
        )
        spent = sim.state.mana_spent
        sim.emit("skill_spent", {"skill": "x", "pool": "mana", "cost": 1 - spent, "cooldown": 0})
        assert sim.state.mana == sim.state.max_mana - 1
        assert apply_tool(sim, "fight_move", {"move": "attack", "target": "f1", "stat": "vigor"}).accepted
        if sim.state.fight is None:
            assert sim.state.mana <= sim.state.max_mana
            return
    raise AssertionError("no seed dropped the minion")


def test_d107_a_refused_invention_names_the_signatures_it_may_use() -> None:
    from tests.test_skills_rework_s7 import WARD

    for sim in (make(),):
        name = next(iter(sim.state.affinities))
        text = refused(sim, "invent_skill", **{**WARD, "affinity": name, "effects": ["nonsense"]})
        ids = [e.id for e in DATA.effects if e.affinity == name and not e.id.startswith("own_")]
        assert ids and all(i in text for i in ids)
