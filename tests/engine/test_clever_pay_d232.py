"""MF10.S4 (D-232 (5)): a foe that the character's plan weakened before the fight pays as what it was, and
fights as what it is now. In the playtest an elite whose fire was put out first paid 311 XP, not 748."""

from typing import Any

from pantheon.engine import rare
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import foe_xp
from pantheon.engine.rare_finds import elite_beaten
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_gear_d230 import CAPTAIN, W1, at, found
from tests.engine.test_magic import force, of  # noqa: F401
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused
from tests.engine.test_settle import calm

EMBER = {"name": "Ember Boar", "tier": 1, "creature": "boar", "affinity": "flame"}
DOUSED = {**EMBER, "threat": "standard", "was": "elite"}


def beat(sim: Simulation, foe: dict[str, Any]) -> list[str]:
    """Bring one foe down with triumphs; the loot tables its body was searched by."""
    call(sim, "start_fight", foes=[foe], reason="x")
    while sim.state.fight is not None:
        calm(sim).state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
        call(sim, "fight_move", move="attack", stat="vigor", target="f1")
    return [p["source"] for p in of(sim.events, "loot_granted")]


def test_eng09_mf10_a_weakened_foe_fights_as_it_is_and_pays_as_it_was(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = make()
    whole = foe_xp(
        sim.state, DATA, Foe(id="f1", name="x", tier=1, threat="elite", hits_left=3, intent="guard")
    )
    beat(sim, DOUSED)
    [started] = of(sim.events, "fight_started")
    assert started["foes"][0]["hp"] == DATA.combat.threats["standard"].hits * DATA.combat.hit_hp_at(1)
    assert [p["amount"] for p in of(sim.events, "xp_gained")] == [whole]
    lines = "\n".join(ledger_lines(sim.events, DATA))
    assert f"+{whole} XP (brought down Ember Boar, an elite before your plan)" in lines
    assert_replays(sim)


def test_eng09_mf10_its_body_is_searched_as_what_it_was(force: Any, monkeypatch: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    tables: list[str] = []
    monkeypatch.setattr(
        "pantheon.engine.loot.roll_loot", lambda _s, table, *_a, **_k: tables.append(table) or {}
    )
    beat(make(), DOUSED)
    beat(make(), {**EMBER, "threat": "minion", "was": "standard"})
    beat(make(), {**EMBER, "threat": "standard"})
    assert tables == ["foe:elite", "foe:standard", "foe:standard"]


def test_eng09_mf10_it_counts_as_an_elite_for_gear_and_rarer_finds(force: Any, monkeypatch: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    looked: list[str] = []
    monkeypatch.setattr(rare, "find", lambda _s, source: looked.append(source))
    sim = at(5, "dagger", "padded_jerkin", "hide_vest")
    beat(sim, {**CAPTAIN, "threat": "standard", "was": "elite"})
    assert found(sim) == [W1] and looked == ["elite"] and elite_beaten(sim)
    plain = at(5, "dagger", "padded_jerkin", "hide_vest")
    beat(plain, {**CAPTAIN, "threat": "standard"})
    assert found(plain) == [] and looked == ["elite"] and not elite_beaten(plain)


def test_eng02_mf10_a_plan_weakens_a_foe_by_one_step_only() -> None:
    sim = make()
    for foe in (
        {**EMBER, "threat": "minion", "was": "elite"},
        {**EMBER, "threat": "elite", "was": "elite"},
        {**EMBER, "threat": "elite", "was": "standard"},
    ):
        assert "one step weaker" in refused(sim, "start_fight", foes=[foe], reason="x")


def test_eng02_mf10_a_listed_kind_may_be_weakened_and_keeps_its_own_worth() -> None:
    kind = next(k for k in DATA.foes if k.threat == "elite" and k.tier == 1)
    foe = {"name": kind.name, "tier": 1, "threat": "standard", "kind": kind.id}
    sim = make()
    assert "Tier 1 elite" in refused(sim, "start_fight", foes=[foe], reason="x")
    call(sim, "start_fight", foes=[{**foe, "was": "elite"}], reason="x")
    assert sim.state.fight is not None and sim.state.fight.foes[0].worth == "elite"
