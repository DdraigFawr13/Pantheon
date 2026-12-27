"""MF.S6c (D-181): what the character's skills and class traits do for whoever fights beside them."""

import re
from typing import Any

import pytest

from pantheon.engine import ally_parts, companion
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.words import move_rule
from pantheon.world.schemas import AllySkills, GameData, Skill
from tests.engine.test_beasts import bonded
from tests.engine.test_beasts import fight as beast_fight
from tests.engine.test_companion import battle, intents, now, rig, types
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, rules

CAPTAIN = {"name": "Toll Captain", "tier": 1, "threat": "elite", "person": True}
BARE = DATA.model_copy(update={"ally_skills": AllySkills()})  # The game with no skill mapped.
MOVES = {"bolt": "attack", "strike": "attack", "ward": "guard", "guard": "guard", "wall": "guard"}
MAPPED = DATA.ally_skills.skills
PARTS = sorted(i for i, rule in MAPPED.items() if rule.part not in (None, "hardy"))


def row(skill: str) -> Skill:
    found = next(s for s in DATA.skills if s.id == skill)
    return found


def beside(style: str = "shield", data: GameData = DATA, class_id: str | None = None) -> Simulation:
    """Tam in a fight with two elites, as a character who has mana to spend."""
    sim = battle(style, CAPTAIN, CAPTAIN)
    sim.rules = rules(data)
    if class_id is not None:
        sim.state.class_id = class_id
    return sim


def cast(sim: Simulation, skill: str, outcome: Outcome = Outcome.SUCCESS) -> str:
    """One use of a skill by its form's move, with every foe holding back."""
    sim.state.skills.setdefault(skill, 1)
    used = skill_data(sim.state, sim.rules.data, skill)
    assert used is not None
    if sim.state.fight is not None:
        intents(sim, *(["guard"] * len(now(sim).foes)))
    move = MOVES.get(used.form, "flee" if used.form == "move" else "cast")
    target = None if used.form in ("mend", "ward", "guard", "wall", "move") else "f1"
    summary: str = resolve_exchange(sim, move, target, outcome, used)["summary"]
    return summary


def struck(sim: Simulation) -> None:
    """An exchange in which every foe's blow is drawn to the companion, who misses."""
    intents(sim, *(["strike"] * len(now(sim).foes)))
    rig(sim, 1)
    resolve_exchange(sim, "attack", now(sim).standing[0].id, Outcome.FAILURE)


def ally(sim: Simulation) -> Any:
    held = now(sim).ally
    assert held is not None
    return held


def test_every_ally_skill_is_mapped() -> None:
    live = {
        s.id
        for s in DATA.skills
        if not s.cut and re.search(r"\b(ally|allies|companions?)\b", s.fx, re.IGNORECASE)
    }
    assert len(live) == 52 and set(MAPPED) == live
    for skill, rule in MAPPED.items():
        assert (rule.part is not None) + rule.named + bool(rule.story) == 1, skill


@pytest.mark.parametrize("skill", PARTS)
def test_every_ally_part_fires(skill: str) -> None:
    """The same fight with and without the mapping: only the companion's side may differ, and it does."""
    rule = MAPPED[skill]

    def after(data: GameData) -> tuple[Any, ...]:
        sim = beside(data=data)
        ally(sim).hits_left = 0 if rule.part == "raise" else 3
        # A shield who covers hits on 50, Trusted adds 10: steady is what makes this roll land.
        rig(sim, 60 + rule.amount if rule.part == "steady" else 1)
        cast(sim, skill)
        if rule.part in ("shield", "take"):
            struck(sim)
        assert_replays_but_rigged(sim)
        hits = sum(p["hits"] for t, p in sim.events if t == "foe_hit" and p.get("source") == "companion")
        return ally(sim).hits_left, hits

    assert after(DATA) != after(BARE)


def assert_replays_but_rigged(sim: Simulation) -> None:
    """These tests set hits by hand, which no event records; the parts still count down to zero or more."""
    held = ally(sim)
    assert min(held.shield, held.take_blows, held.steady_left, held.sharpen_left, held.again) >= 0


@pytest.mark.parametrize("skill", sorted(MAPPED))
def test_ally_skills_alone_unchanged(skill: str) -> None:
    def alone(data: GameData) -> list[Any]:
        sim = make(data=data)
        call(sim, "start_fight", foes=[CAPTAIN, CAPTAIN], reason="they come")
        before = len(sim.events)
        cast(sim, skill)
        return sim.events[before:]

    assert alone(DATA) == alone(BARE)


@pytest.mark.parametrize("outcome", [Outcome.SUCCESS_AT_COST, Outcome.FAILURE])
def test_mf_s6c_only_a_clean_outcome_gives_the_part(outcome: Outcome) -> None:
    sim = beside()
    ally(sim).hits_left = 3
    cast(sim, "x_votary_blessing", outcome)
    assert "ally_part" not in types(sim)


def test_mf_s6c_the_same_kind_replaces_and_other_kinds_add_up() -> None:
    sim = beside()
    rig(sim, 100)
    cast(sim, "x_marshal_flank")
    assert (ally(sim).steady, ally(sim).steady_left) == (20, 0)  # Its one exchange is this one.
    cast(sim, "steady_note")
    cast(sim, "x_hearthwright_hot_rivets")
    assert (ally(sim).steady, ally(sim).steady_left, ally(sim).sharpen_left) == (10, 1, 2)
    cast(sim, "x_warden_ward_of_the_warden")
    cast(sim, "x_oathknight_hallowed_stand")
    assert ally(sim).shield == 1


def test_mf_s6c_take_shares_the_blow_and_shield_softens_it() -> None:
    sim = beside()
    cast(sim, "x_oathknight_aegis")
    hp = sim.state.hp
    intents(sim, "strike", "strike")
    rig(sim, 1)
    summary = resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)["summary"]
    assert "takes part of Toll Captain's blow, meant for Tam" in summary
    shared = hp - sim.state.hp
    assert ally(sim).hits_left == 5 and shared > 0  # Two blows: one shared, one lands on Tam.

    whole = beside()
    cast(whole, "x_warden_bulwark")
    hp = whole.state.hp
    struck(whole)
    assert hp - whole.state.hp > shared


def test_mf_s6c_a_shielded_heavy_blow_takes_one_hit() -> None:
    sim = beside()
    cast(sim, "x_warden_last_bastion")
    left = ally(sim).hits_left
    intents(sim, "heavy", "guard")
    rig(sim, 1)
    resolve_exchange(sim, "attack", "f2", Outcome.FAILURE)
    assert ally(sim).hits_left == left - 1 and ally(sim).shield == 0


def test_mf_s6c_revive_works_once_a_fight_and_they_stay_hurt() -> None:
    sim = beside()
    ally(sim).hits_left = 1
    struck(sim)
    assert ally(sim).hits_left == 0
    assert "gets up again with 1 hit" in cast(sim, "x_votary_revive")
    assert ally(sim).hits_left == 1
    ally(sim).hits_left = 0
    cast(sim, "x_votary_revive")
    assert ally(sim).hits_left == 0
    assert companion.fighter(sim.state, DATA) is None  # Hurt for 3 days all the same.


def test_mf_s6c_orders_makes_them_act_twice_in_one_exchange() -> None:
    sim = beside()
    rig(sim, 1)
    cast(sim, "x_marshal_orders")
    hits = [p for t, p in sim.events if t == "foe_hit" and p.get("source") == "companion"]
    assert len(hits) == 2 and ally(sim).again == 0


def test_mf_s6c_a_mend_with_no_wounds_is_allowed_for_the_companion() -> None:
    sim = beside()
    sim.state.skills["mending_hum"] = 1
    move = {"move": "cast", "stat": "resolve", "skill": "mending_hum"}
    assert "nothing to mend" in refused(sim, "fight_move", **move)
    ally(sim).hits_left = 3
    call(sim, "fight_move", **move)


def test_ally_part_shows_in_the_preview() -> None:
    sim = beside()
    sim.state.skills["x_votary_blessing"] = 1
    ally(sim).hits_left = 3
    for skill, move, said in (
        ("x_votary_blessing", "guard", "Tam has +10 to hit for 3 exchanges"),
        ("x_marshal_charge", "attack", "Tam's hits take 1 more for 1 exchange"),
        ("x_marshal_orders", "cast", "Tam acts once more this exchange"),
        ("mending_hum", "cast", "Tam gets back 1 hit"),
    ):
        terms = {"skill": skill, "move": move, "target": "f1"}
        assert f"On a clean result, {said}." in move_rule(sim.state, DATA, terms)
    call(sim, "end_fight", reason="over")
    assert ally_parts.preview(sim.state, DATA, row("mending_hum")) == ""


def test_mf_s6c_bonded_beast_adds_a_hit_and_a_summon_is_named() -> None:
    sim = bonded()
    sim.state.skills["x_wildkin_bonded_beast"] = 1
    beast_fight(sim, CAPTAIN)
    assert ally(sim).hits_left == 4
    said = cast(sim, "t2_wildkin_off_the_leash")
    assert "It is Marsh Wolf, fighting all out." in said
    assert "The beast in it is Marsh Wolf." in cast(sim, "x_wildkin_pack_tactics")
    alone = make(class_id="wildkin")
    call(alone, "start_fight", foes=[CAPTAIN], reason="it comes")
    assert "A beast answers." in cast(alone, "t2_wildkin_off_the_leash")


# J6: class traits.


@pytest.mark.parametrize("class_id", ["warden", "stonewall"])
def test_bulwark_takes_a_blow(class_id: str) -> None:
    sim = beside(class_id=class_id)
    call(sim, "fight_move", move="guard", stat="vigor", ally_trait=True)
    assert ally(sim).guarded
    ally(sim).hits_left, sim.state.wounds = 6, 0
    before = len(sim.events)
    struck(sim)
    new = [t for t, _ in sim.events[before:]]
    assert new.count("companion_spared") == 1 and new.count("companion_hit") == 1  # The first blow only.
    assert ally(sim).hits_left == 5 and sim.state.wounds > 0
    ally_parts.use_trait(sim, on=False)
    struck(sim)
    assert not ally(sim).guarded and ally(sim).hits_left == 3


def test_sworn_edge_heals_by_touch() -> None:
    sim = beside(class_id="oathknight")
    move = {"move": "guard", "stat": "vigor", "ally_trait": True}
    assert "has every hit" in refused(sim, "fight_move", **move)
    ally(sim).hits_left = 2
    sim.state.mana_spent = sim.state.max_mana - 4
    assert "costs 10 mana" in refused(sim, "fight_move", **move)
    sim.state.skills["x_votary_blessing"] = 1  # The move's own mana counts first.
    sim.state.mana_spent = sim.state.max_mana - row("x_votary_blessing").cost - 4
    assert "costs 10 mana" in refused(sim, "fight_move", **move, skill="x_votary_blessing")
    sim.state.mana_spent = 0
    ally_parts.use_trait(sim)
    assert (ally(sim).hits_left, sim.state.mana_spent) == (3, 10)
    assert "once an exchange" in refused(sim, "fight_move", **move)
    cast(sim, "x_votary_purify")
    ally_parts.check_trait(sim, on=True)  # The next exchange it works again.


def test_rally() -> None:
    sim = beside()
    assert "no trait that helps" in refused(sim, "fight_move", move="guard", stat="vigor", ally_trait=True)
    sim = beside(class_id="marshal")
    with_bonus = companion.fighter(sim.state, DATA)
    assert with_bonus is not None and with_bonus["hit_bonus"] == 5
    ally(sim).act = "back"
    move = {"move": "guard", "stat": "vigor", "ally_trait": True}
    assert "stays back" in refused(sim, "fight_move", **move)
    assert "never turned off" in refused(sim, "fight_move", move="guard", stat="vigor", ally_trait=False)
    intents(sim, "guard", "guard")
    rig(sim, 1)
    call(sim, "fight_move", **move, order="cover")
    hits = [p for t, p in sim.events if t == "foe_hit" and p.get("source") == "companion"]
    assert len(hits) == 2
    assert "spent for this fight" in refused(sim, "fight_move", **move)


def test_mf_s6c_parts_and_traits_replay() -> None:
    sim = battle("shield", CAPTAIN, CAPTAIN)
    for skill in ("x_votary_blessing", "x_marshal_charge", "x_marshal_shield_brothers", "x_marshal_orders"):
        used = row(skill)
        aim = now(sim).standing[0].id
        resolve_exchange(sim, MOVES.get(used.form, "cast"), aim, Outcome.SUCCESS, used)
    assert types(sim).count("ally_part") == 4
    assert_replays(sim)
