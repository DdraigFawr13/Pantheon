"""Talents about affinities, prices and the day (docs/specs/talents-rework.md MT.S3, D-197)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from pantheon.engine import affinity, magic, talent_days, talent_draw, talents, tools
from pantheon.engine.checks import Outcome
from pantheon.engine.state import replay
from pantheon.engine.talents_held import every
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import state_view
from pantheon.narrator.notices import reroll_notice
from tests.engine import one_talent
from tests.engine.test_talent_moves_d197 import DATA, HOUND, fight, force, held, move, of, refused
from tests.engine.test_weaves import MOVE as WOVEN_MOVE
from tests.engine.test_weaves import _woven_sim

_ = force  # The fixture, re-exported for pytest.

BOLT, WARD = "rime_dart", "frost_shell"


def done(sim: Simulation, tool: str, **args: Any) -> Any:
    result = apply_tool(sim, tool, args)
    assert result.accepted, result.reason
    return result


def no(sim: Simulation, tool: str, **args: Any) -> str:
    result = apply_tool(sim, tool, args)
    assert not result.accepted
    return str(result.reason)


def check(sim: Simulation, **args: Any) -> Any:
    plain = {"stat": "vigor", "difficulty": "hard", "challenge_tier": sim.state.tier, "stakes": "x"}
    return done(sim, "request_check", **{**plain, **args})


def rest(sim: Simulation) -> None:
    sim.rested = False
    tools.full_rest(sim, "sleep")


# Two Rivers -------------------------------------------------------------------------------------------------


def rivers(*woken: tuple[str, int]) -> Simulation:
    sim = held("two_rivers", "cinder_shot", BOLT)
    sim.state.affinities = {a: 1 for a, _ in woken}
    if affinity.on(sim.state):
        sim.state.affinity_values = dict(woken)
    else:
        sim.state.affinities = {a: n for a, n in woken}
    return sim


def test_d197_two_rivers_counts_the_two_strongest_as_each_other(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = rivers(("flame", 3), ("frost", 2), ("iron", 1))
    skills = {s.id: s for s in DATA.skills}
    assert affinity.strongest(sim.state) == ["flame", "frost"]
    assert set(magic.skill_affinities(sim.state, DATA, skills["cinder_shot"])) == {"flame", "frost"}
    assert set(magic.skill_affinities(sim.state, DATA, skills[BOLT])) == {"flame", "frost"}
    assert magic.skill_affinities(sim.state, DATA, skills["iron_hail"]) == ["iron"]  # Only the top two.
    assert "held" in magic.hit_conditions(sim.state, DATA, skills["cinder_shot"])
    fought = fight(sim, "guard", "guard")
    marks = [c for _ in range(2) for c in _hit(fought)]
    assert marks.count("held") == 1  # Once a fight.
    alone = rivers(("flame", 3))
    assert magic.skill_affinities(alone.state, DATA, skills["cinder_shot"]) == ["flame"]


def _hit(sim: Simulation) -> list[str]:
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hits_left = 3
    sim.state.cooldowns = {}
    done_ = move(sim, move="attack", target="f1", skill="cinder_shot")
    return [c["condition"] for c in of(done_["events"], "condition_applied")]


def test_d197_two_rivers_is_offered_only_with_two_affinities() -> None:
    row = next(t for t in DATA.talents.talents if t.id == "two_rivers")  # type: ignore[union-attr]
    assert talent_draw.fits(rivers(("flame", 3), ("frost", 2)).state, DATA, row)
    assert not talent_draw.fits(rivers(("flame", 3)).state, DATA, row)
    assert not talent_draw.fits(rivers(("iron", 3), ("death", 2)).state, DATA, row)  # Neither leaves a mark.


# Guest in the Blood -----------------------------------------------------------------------------------------


def test_d197_a_guest_comes_with_each_full_rest_and_leaves_nothing(force: Any) -> None:
    sim = held("guest_in_the_blood")
    seen = set()
    for _ in range(6):
        before, own = sim.state.guest, dict(sim.state.skills)
        rest(sim)
        guest = sim.state.guest
        assert guest is not None and guest != before and not sim.state.affinities.get(guest)
        assert set(sim.state.guest_skills) <= set(DATA.affinity_kits[guest]) and sim.state.skills == own
        seen.add(guest)
    assert len(seen) > 2 and replay(sim.events) == sim.state
    found = one_talent.summary(sim.state, DATA)
    assert found is not None and "Visiting now: " in found["rule"]
    assert set(sim.state.guest_skills) <= set(state_view(sim.state, DATA)["skills"])


def test_d197_a_guests_spell_works_and_teaches_nothing(force: Any) -> None:
    sim = held("guest_in_the_blood")
    sim.emit("guest_arrived", {"affinity": "iron", "skills": ["iron_hail"], "name": "Mine"})
    sim = fight(sim, "strike", "strike")
    force(Outcome.SUCCESS)
    result = move(sim, move="attack", target="f1", skill="iron_hail")
    assert result["result"]["hits"] >= 1 and not of(result["events"], "skill_resolved")
    sim.emit("guest_arrived", {"affinity": "frost", "skills": [WARD], "name": "Mine"})
    assert "not on the sheet" in refused(sim, move="attack", target="f1", skill="iron_hail")


# Pay the Toll -----------------------------------------------------------------------------------------------


def test_d197_the_toll_turns_a_failed_check_once_a_day(force: Any) -> None:
    sim = held("pay_the_toll")
    force(Outcome.FAILURE)
    first = check(sim).data["check_id"]
    hp, price = sim.state.hp, math.ceil(sim.state.max_hp / 4)
    assert talent_days.tollable(sim) == first
    paid = talent_days.toll(sim, first)
    assert paid["outcome"] == "success" and sim.checks[first] is Outcome.SUCCESS
    assert sim.state.hp == hp - price == hp - paid["hp_paid"]
    assert sim.state.rerolls_on == {}  # Not the Oath's reroll.
    turned = [p for t, p in sim.events if t == "check_rerolled"]
    assert reroll_notice(turned[0]).startswith("***Mine: success")
    assert replay(sim.events) == sim.state
    second = check(sim).data["check_id"]
    with pytest.raises(Rejected, match="used today"):
        talent_days.toll(sim, second)
    sim.emit("time_advanced", {"minutes": 1440, "reason": "x"})
    assert talents.day_left(sim.state, every(sim.state, DATA)[0]) == 1


def test_d197_the_toll_never_drops_the_character_or_buys_a_success(force: Any) -> None:
    sim = held("pay_the_toll")
    force(Outcome.SUCCESS)
    with pytest.raises(Rejected, match="just failed"):
        talent_days.toll(sim, check(sim).data["check_id"])
    force(Outcome.FAILURE)
    low = sim.state.hp - talent_days.toll_price(sim.state, every(sim.state, DATA)[0])
    sim.emit("effect_applied", {"kind": "damage", "amount": low, "source": "x", "reason": "x"})
    with pytest.raises(Rejected, match="would drop"):
        talent_days.toll(sim, check(sim).data["check_id"])
    other = held("spell_in_hand")
    with pytest.raises(Rejected, match="no Talent"):
        talent_days.toll(other, check(other).data["check_id"])


# Paid in Silver and Red Ink ---------------------------------------------------------------------------------


def _cost(skill: str) -> int:
    return next(s.cost for s in DATA.skills if s.id == skill)


def test_d197_a_mana_cost_paid_in_coin(force: Any) -> None:
    sim = fight(held("paid_in_silver", BOLT), "strike", "strike")
    force(Outcome.SUCCESS)
    mana, purse = sim.state.mana, 200 - sim.state.purse_cp
    sim.emit("currency_changed", {"delta_cp": purse, "reason": "x"})
    used = move(sim, move="attack", target="f1", skill=BOLT, pay_with_coin=True)
    assert not [p for p in of(used["events"], "skill_spent") if p["cost"]]
    assert sim.state.purse_cp == 200 - 10 * _cost(BOLT) and sim.state.mana >= mana
    sim.emit("currency_changed", {"delta_cp": -sim.state.purse_cp, "reason": "x"})
    sim.state.cooldowns = {}
    assert "the character has" in refused(sim, move="attack", target="f1", skill=BOLT, pay_with_coin=True)
    both = {"pay_with_coin": True, "pay_with_hp": True}
    assert "one way" in refused(sim, move="attack", target="f1", skill=BOLT, **both)
    plain = fight(held("red_ink", BOLT), "strike", "strike")
    assert "Paid in Silver" in refused(plain, move="attack", target="f1", skill=BOLT, pay_with_coin=True)


def test_d197_a_mana_cost_paid_in_hp(force: Any) -> None:
    sim = fight(held("red_ink", BOLT), "guard", "guard")
    force(Outcome.SUCCESS)
    mana, hp = sim.state.mana, sim.state.hp
    move(sim, move="attack", target="f1", skill=BOLT, pay_with_hp=True)
    assert sim.state.hp == hp - _cost(BOLT) and sim.state.mana >= mana
    assert replay(sim.events) == sim.state
    other = fight(held("paid_in_silver", BOLT), "strike", "strike")
    assert "Surge" in refused(other, move="attack", target="f1", skill=BOLT, pay_with_hp=True)


@pytest.mark.parametrize(("talent", "way"), [("paid_in_silver", "pay_with_coin"), ("red_ink", "pay_with_hp")])
def test_d197_a_cast_outside_a_fight_paid_another_way(force: Any, talent: str, way: str) -> None:
    sim = held(talent, "ice_bridge")
    sim.emit("currency_changed", {"delta_cp": 500, "reason": "x"})
    mana, purse, hp = sim.state.mana, sim.state.purse_cp, sim.state.hp
    force(Outcome.FAILURE)
    cast = {"skill": "ice_bridge", "purpose": "cross", "target": "the river", "stat": "resolve"}
    done(sim, "cast", **cast, challenge_tier=0, **{way: True})
    cost = _cost("ice_bridge")
    assert sim.state.mana == mana
    paid = (purse - sim.state.purse_cp, hp - sim.state.hp)
    assert paid == ((10 * cost, 0) if way == "pay_with_coin" else (0, cost))
    assert replay(sim.events) == sim.state


# Spell in Hand ----------------------------------------------------------------------------------------------


def hold(sim: Simulation, skill: str) -> dict[str, Any]:
    return {"skill": skill, "purpose": "hold", "target": "self", "stat": "vigor", "challenge_tier": 0}


def test_d197_a_held_spell_goes_on_top_of_a_move(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = held("spell_in_hand", BOLT)
    mana, cast = sim.state.mana, hold(sim, BOLT)
    assert check_preview(sim.state, DATA, cast).outcome is Outcome.SUCCESS
    done(sim, "cast", **cast)
    assert sim.state.held_spell == BOLT and sim.state.mana == mana - _cost(BOLT)
    assert "already held" in no(sim, "cast", **cast)
    sim = fight(sim, "strike", "strike")
    view = state_view(sim.state, DATA)["talent"]
    assert view["fight_uses"] == 1 and view["held_spell"] == BOLT
    (mine,) = every(sim.state, DATA)
    assert talents._now(sim.state, DATA, mine) == " Held now: Icicle."  # As canon names `rime_dart`.
    before = sim.state.mana
    assert "name it as the skill" in refused(sim, move="attack", target="f1", talent=True)
    force(Outcome.FAILURE)
    let_go = move(sim, move="attack", target="f1", skill=BOLT, talent=True)
    assert let_go["result"]["second_move"] and let_go["result"]["hits"] >= 1
    assert let_go["result"]["damage"] == 0 and sim.state.mana == before
    assert sim.state.held_spell is None and sim.state.fight is not None and sim.state.fight.exchange == 1
    assert not of(let_go["events"], "condition_applied")  # A held attack leaves no mark.
    assert of(let_go["events"], "skill_resolved")[0]["affinity"] == "frost"
    assert "no spell is held" in refused(sim, move="attack", target="f1", skill=BOLT, talent=True)
    after = move(sim, move="guard")
    assert "second_move" not in after["result"] and after["result"]["damage"] > 0


def test_d197_a_held_guard_stops_the_blows_of_the_move_after_it(force: Any) -> None:
    sim = held("spell_in_hand", WARD)
    done(sim, "cast", **hold(sim, WARD))
    sim = fight(sim, "heavy", "strike")
    move(sim, move="guard", skill=WARD, talent=True)
    force(Outcome.FAILURE)
    struck = move(sim, move="attack", target="f1")
    assert struck["result"]["damage"] == 0 and "let go first" in struck["result"]["summary"]
    assert sim.state.fight is not None and sim.state.fight.held_block == 0


def test_d197_one_spell_until_a_full_rest(force: Any) -> None:
    sim = held("spell_in_hand", BOLT, "ice_bridge")
    assert "not a fight spell" in no(sim, "cast", **hold(sim, "ice_bridge"))
    done(sim, "cast", **hold(sim, BOLT))
    rest(sim)
    assert sim.state.held_spell == BOLT  # It waits through the night.
    sim = fight(sim, "strike", foes=(HOUND,))
    force(Outcome.SUCCESS)
    move(sim, move="attack", target="f1", skill=BOLT, talent=True)
    sim.emit("fight_ended", {"result": "victory"})
    done(sim, "cast", **hold(sim, BOLT))  # The night had given the use back.
    sim.state.held_spell = None
    assert "until a full rest" in no(sim, "cast", **hold(sim, BOLT))
    other = held("red_ink", BOLT)
    assert "Spell in Hand" in no(other, "cast", **hold(other, BOLT))


@pytest.mark.parametrize(("talent", "way"), [("paid_in_silver", "pay_with_coin"), ("red_ink", "pay_with_hp")])
@pytest.mark.parametrize("row", ["none", "strain"])
def test_d197_a_weave_paid_another_way_costs_what_it_showed(
    talent: str, way: str, row: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(magic, "weave_row", lambda *_: row)  # With the weave's own backlash and without.
    sim = _woven_sim()
    sim.emit("talent_chosen", {"talent": talent, "name": "Mine", "rarity": "uncommon", "settled": True})
    sim.emit("currency_changed", {"delta_cp": 500, "reason": "x"})
    woven = {**WOVEN_MOVE, "weave": ["flame_spread"], way: True}
    price = "1 sp 5 lcp" if way == "pay_with_coin" else "15 HP"  # 15 mana: 150 copper, or 15 HP.
    assert f"Spread: {price}." in apply_tool(sim, "fight_move", woven).data["preview"]
    purse, start = sim.state.purse_cp, len(sim.events)
    done(sim, "fight_move", **woven, confirmed=True)
    new = sim.events[start:]
    assert not [p for t, p in new if t == "skill_spent" and p["cost"]]
    assert [t for t, _ in new].count("backlash_rolled") == (row == "strain")
    bled = [p["amount"] for t, p in new if t == "effect_applied" and p["source"] == "talent"]
    assert (purse - sim.state.purse_cp, bled) == ((150, []) if way == "pay_with_coin" else (0, [15]))
    assert replay(sim.events) == sim.state


def test_d197_the_narrators_sheet_says_what_the_talent_has_left(force: Any) -> None:
    """The prompt and the play skill read these; S2 left `fight_uses` out of the narrator's sheet."""
    called = fight(held("cornered_wolf"), "strike")
    assert "fight_uses" in state_view(called.state, DATA)["talent"]
    sim = held("spell_in_hand", BOLT)
    view = state_view(sim.state, DATA)["talent"]
    assert view["can_hold"] is True and view["held_spell"] is None
    done(sim, "cast", **hold(sim, BOLT))
    view = state_view(sim.state, DATA)["talent"]
    assert view["can_hold"] is False and view["held_spell"] == BOLT
    assert state_view(held("pay_the_toll").state, DATA)["talent"]["tolls_left_today"] == 1
