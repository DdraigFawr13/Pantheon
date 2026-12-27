"""MA.S4: weaves on the affinity ruleset (docs/specs/affinity-magic.md J6; D-136, D-139)."""

import re
from dataclasses import replace
from typing import Any

from pantheon.engine import affinity, magic
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, KnownWeave, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, known_weave_rows, weavable, weave_move
from pantheon.world.schemas import Skill
from tests.conftest import WORLD
from tests.engine.test_affinity_learning import _flame, _set
from tests.engine.test_affinity_rite import made
from tests.engine.test_combat import fighting

assert WORLD.data is not None
DATA = WORLD.data
HOUND = {"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True}
SHOT = "cinder_shot"  # A Common Flame bolt, 5 mana, Burn of its own.
MOVE = {"move": "attack", "stat": "intellect", "target": "f1", "skill": SHOT}


def _woven_sim(
    seed: int = 1, value: int = 25, data: Any = DATA, skill: str = SHOT, foe: dict[str, Any] = HOUND
) -> Simulation:
    """A rite character with Flame awake at `value`, holding `skill`, in a fight with two hounds."""
    sim = made(seed)
    if data is not DATA:
        sim = Simulation(sim.state, sim.rng, replace(sim.rules, data=data), sim.turn)
    _flame(sim, value)
    sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    result = apply_tool(sim, "start_fight", {"foes": [foe, foe], "reason": "they come"})
    assert result.accepted, result.reason
    return sim


# J6: an unconfirmed weave previews; a confirmed one casts, priced and recorded.


def test_mas4_weave_preview_then_cast() -> None:
    sim = _woven_sim()
    assert sim.state.affinities["flame"] == 2
    events, rng, exchange = (
        len(sim.events),
        repr(sim.rng.state()),
        sim.state.fight and sim.state.fight.exchange,
    )
    seen = apply_tool(sim, "fight_move", {**MOVE, "weave": ["flame_spread"]})
    assert seen.accepted, seen.reason
    assert set(seen.data) == {"preview"}
    assert (
        "Cinder Shot + Spread: 15 mana" in seen.data["preview"]
        and "backlash: unlikely" in seen.data["preview"]
    )
    assert len(sim.events) == events and repr(sim.rng.state()) == rng  # Nothing rolls, nothing emitted.
    assert sim.state.fight is not None and sim.state.fight.exchange == exchange
    mana = sim.state.mana
    done = apply_tool(sim, "fight_move", {**MOVE, "weave": ["flame_spread"], "confirmed": True})
    assert done.accepted, done.reason
    (cast,) = [p for t, p in sim.events[events:] if t == "weave_cast"]
    assert cast["skill"] == SHOT and cast["effects"] == ["flame_spread"]
    assert cast["cost"] == 15 and cast["risk"] == 5 and 1 <= cast["roll"] <= 100  # 10 + 10 x 50 %.
    spent = [p for t, p in sim.events[events:] if t == "skill_spent"]
    assert spent[0]["cost"] == 15
    regen = sum(p["mana_regen"] for t, p in sim.events[events:] if t == "exchange_ended")
    assert sim.state.mana == mana - 15 + regen
    assert sim.state.known_weaves == [KnownWeave(skill=SHOT, effects=["flame_spread"])]
    assert sim.state.fight is None or (sim.state.fight.weave_skill is None and sim.state.fight.weave == [])
    assert replay(sim.events) == sim.state


def test_mas4_woven_effect_is_the_only_source() -> None:
    """A Flame bolt with no signature of its own spreads its burn to a second foe only through the weave;
    its plain burn counts as Burn, so weaving Burn again is refused (D-139)."""
    plain = Skill(id="test_ember", name="Test Ember", affinity="flame", form="bolt", rarity="common",
                  pool="mana", cost=5)  # fmt: skip
    data = DATA.model_copy(update={"skills": (*DATA.skills, plain)})
    brute = {
        "name": "Ash Brute",
        "tier": 1,
        "threat": "elite",
        "person": True,
    }  # 3 hits: a clean shot leaves it standing.
    move = {**MOVE, "skill": plain.id}
    assert "already has Burn" in _refusal(_woven_sim(data=data, skill=plain.id, foe=brute),
                                          {**move, "weave": ["flame_burn"], "confirmed": True})  # fmt: skip
    for seed in range(1, 40):  # The first seed whose shot lands clean: the weave's Spread must follow it.
        sim = _woven_sim(seed, data=data, skill=plain.id, foe=brute)
        before = len(sim.events)
        done = apply_tool(sim, "fight_move", {**move, "weave": ["flame_spread"], "confirmed": True})
        assert done.accepted, done.reason
        if Outcome(done.data["outcome"]) in (Outcome.SUCCESS, Outcome.TRIUMPH):
            burns = {p["foe"] for t, p in sim.events[before:] if t == "condition_applied"}
            assert burns == {"f1", "f2"}
            again = _woven_sim(seed, data=data, skill=plain.id, foe=brute)  # The same seed, unwoven.
            mark = len(again.events)
            apply_tool(again, "fight_move", move)
            assert {p["foe"] for t, p in again.events[mark:] if t == "condition_applied"} == {"f1"}
            return
    raise AssertionError("no seed gave a clean hit")


def _refusal(sim: Simulation, move: dict[str, Any]) -> str:
    before = len(sim.events)
    result = apply_tool(sim, "fight_move", move)
    assert not result.accepted
    assert len(sim.events) == before
    return result.reason


def test_mas4_weave_refusals() -> None:
    sim = _woven_sim()
    woven = {**MOVE, "confirmed": True}
    assert "Frost" in _refusal(sim, {**woven, "weave": ["frost_chill"]})
    assert "not a change" in _refusal(sim, {**woven, "weave": ["own_x_hearthwright_hearthfire"]})
    assert "already has Burn" in _refusal(sim, {**woven, "weave": ["flame_burn"]})
    assert "once" in _refusal(sim, {**woven, "weave": ["flame_spread", "flame_spread"]})
    assert "cannot carry Forge" in _refusal(sim, {**woven, "weave": ["flame_forge"]})
    assert "at most 2" in _refusal(sim, {**woven, "weave": ["flame_melt", "flame_spread", "flame_forge"]})
    # Two boosts (`bonus` kind) in one weave, on a Stone ward that can carry them.
    stone = _woven_sim(skill="rooted")
    _set(stone, "flame", 25)
    stone.emit("affinity_woke", {"affinity": "stone", "value": 30, "rank": 2, "reason": "shard"})
    _set(stone, "stone", 30)
    ward = {"move": "guard", "stat": "vigor", "skill": "rooted", "confirmed": True}
    assert "one boost" in _refusal(stone, {**ward, "weave": ["stone_bulwark", "stone_earthwork"]})
    # A skill with no affinity, and any weave on the class ruleset.
    sim.emit("skill_gained", {"skill": "hew", "rank": 1, "rarity": "common"})
    assert "no affinity" in _refusal(sim, {**woven, "skill": "hew", "weave": ["flame_melt"]})
    classes = fighting()
    classes.emit("skill_gained", {"skill": SHOT, "rank": 1, "rarity": "common"})
    assert "affinity rules" in _refusal(classes, {**woven, "weave": ["flame_melt"]})


def test_mas4_known_weaves_keep_twelve_newest_last() -> None:
    state = GameState()
    from pantheon.engine.state import apply_event

    for n in range(14):
        apply_event(state, "weave_cast", {"skill": f"s{n}", "effects": ["flame_melt"], "cost": 1, "risk": 5,
                                          "roll": 50, "row": "none"})  # fmt: skip
    apply_event(state, "weave_cast", {"skill": "s5", "effects": ["flame_melt"], "cost": 1, "risk": 5,
                                      "roll": 50, "row": "none"})  # fmt: skip
    assert len(state.known_weaves) == 12
    assert state.known_weaves[-1].skill == "s5" and [w.skill for w in state.known_weaves].count("s5") == 1
    assert state.known_weaves[0].skill == "s2"


def test_mas4_weave_price_rounds_once() -> None:
    rules = DATA.affinity_rules
    assert affinity.weave_extra(rules, 5, 1) == 3 and affinity.weave_extra(rules, 5, 2) == 5
    assert affinity.weave_risk(rules, 2) == 10


def test_mas4_weave_risk_lands_a_light_row_never_an_injury() -> None:
    """The risk roll spreads the lesser band (40 points) over the risk: 5 % reads rows 1, 9, 17, 25, 33."""
    assert [magic.weave_row(DATA, 5, roll) for roll in range(1, 7)] == [
        "hp_loss", "hp_loss", "strain", "strain", "exhausted", "none"
    ]  # fmt: skip
    sim = _woven_sim()
    before = len(sim.events)
    assert magic.weave_backlash(sim, SHOT, "mana", "intellect", 5, 3) == "strain"
    (rolled,) = [p for t, p in sim.events[before:] if t == "backlash_rolled"]
    assert rolled["source"] == "weave" and rolled["percent"] == 0 and rolled["row"] == "strain"
    assert sim.state.strains["intellect"] == -5
    assert not [t for t, _ in sim.events[before:] if t == "injury_gained"]
    assert magic.weave_backlash(sim, SHOT, "mana", "intellect", 5, 6) == "none"


# The page and the sheet (mock-up approved, round mockup-approval-weaves-1).


def test_mas4_known_weave_rows_and_the_tap() -> None:
    sim = _woven_sim()
    assert apply_tool(sim, "fight_move", {**MOVE, "weave": ["flame_spread"], "confirmed": True}).accepted
    state = sim.state
    if state.fight is None:  # The shot may end the fight; start another for the tap.
        assert apply_tool(sim, "start_fight", {"foes": [HOUND], "reason": "another"}).accepted
    (row,) = known_weave_rows(sim.state, DATA)
    assert row["n"] == 1 and row["label"] == "Cinder Shot + Spread"
    assert row["price"] == "15 mana · backlash unlikely"
    assert row["rule"].startswith("15 mana · backlash unlikely · Spread: ")
    assert re.fullmatch(r"Intellect \+\d+", row["odds"]) and "in 100" not in str(row)
    move = weave_move(sim.state, DATA, 1)
    assert move["move"] == "attack" and move["weave"] == ["flame_spread"] and move["confirmed"] is True
    assert move["stat"] == DATA.affinity_rules.stat_of["flame"]
    assert move["target"] == sim.state.fight.standing[0].id  # type: ignore[union-attr]
    for bad in (0, 2):
        try:
            weave_move(sim.state, DATA, bad)
        except Rejected as exc:
            assert "no known weave" in str(exc)
        else:
            raise AssertionError("weave_move took a weave that does not exist")
    shown = weavable(sim.state, DATA)
    assert [name for _, name, _ in shown["Flame"]][:4] == ["Burn", "Melt", "Spread", "Forge"]
    assert set(shown) == {DATA.affinities.label(a) for a in sim.state.affinities}


def test_mas4_ledger_names_the_weave_and_its_backlash() -> None:
    from pantheon.ui.cli.app import ledger_lines

    cast = {"skill": SHOT, "effects": ["flame_melt", "flame_spread"], "cost": 10, "risk": 10, "roll": 3,
            "row": "strain"}  # fmt: skip
    lash = {"skill": SHOT, "pool": "mana", "stat": "intellect", "percent": 0, "chance": 0, "roll": 3,
            "row": "strain", "source": "weave", "amount": 0, "strain": -5}  # fmt: skip
    woven, backlash = ledger_lines([("weave_cast", cast), ("backlash_rolled", lash)], DATA)
    assert woven == "Woven: Cinder Shot + Melt + Spread."
    assert backlash.startswith("[bold]Backlash[/bold] from the weave on Cinder Shot: ")
    assert "Injury" not in backlash and "over" not in backlash


def test_mas4_the_sheet_lists_weave_ids_and_known_weaves() -> None:
    from pantheon.narrator.assemble import state_view

    sim = _woven_sim()
    view = state_view(sim.state, DATA)
    assert view["weaves"]["Flame"]["flame_spread"].startswith("Spread: ")
    assert "own_" not in " ".join(i for rows in view["weaves"].values() for i in rows)
    assert view["known_weaves"] == []
    assert apply_tool(sim, "fight_move", {**MOVE, "weave": ["flame_spread"], "confirmed": True}).accepted
    assert state_view(sim.state, DATA)["known_weaves"] == ["Cinder Shot + Spread"]
    assert "weaves" not in state_view(fighting().state, DATA)  # The class rules have none.
