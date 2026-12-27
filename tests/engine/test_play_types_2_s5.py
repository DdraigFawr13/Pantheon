"""Play types for Binding, Space and Blood, and choosing the three as the second affinity
(docs/specs/play-types-2.md J2; MP2.S5, D-198).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from typing import Any

import pytest

from pantheon.engine import effects, lasting
from pantheon.engine.checks import Outcome
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import skill_words
from tests.engine.test_magic import DATA, character, damage, fight, force, move, of
from tests.engine.test_play_types import terms
from tests.engine.test_play_types_2 import marks, pair, put, taken
from tests.engine.test_play_types_2_s3 import heals, percent
from tests.engine.test_play_types_outside import PATHS_MADE, ROWS, do, offers, older, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "binding": {"crossed_stars", "everything_at_once", "shared_skin", "pull_the_knot", "sealed_step",
                "written_ring", "fair_terms"},
    "space": {"half_a_step_out", "behind_you", "bad_door", "maze_of_doors", "familiar_door", "deep_pocket"},
    "blood": {"paper_cuts", "pull_the_thread", "pay_up_front", "drink_deep", "fresh_vigour",
              "follow_the_drop"},
}  # fmt: skip
WAITS = {
    "everything_at_once": 2, "pull_the_knot": 2, "sealed_step": 3, "written_ring": 3, "half_a_step_out": 3,
    "maze_of_doors": 3, "pull_the_thread": 2, "pay_up_front": 2, "fresh_vigour": 3,
}  # fmt: skip
FIGHT = effects.FIGHT  # What a condition "for the fight" is counted down from.


# The skills -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "before", "hits", "put_on"),
    [
        ("crossed_stars", None, 1, [("f1", "cursed", FIGHT), ("f2", "cursed", FIGHT)]),
        ("everything_at_once", None, 1, []),
        ("everything_at_once", "cursed", 3, []),
        ("everything_at_once", "bleeding", 1, []),  # Only a curse counts.
        ("behind_you", None, 2, [("f1", "prone", 2)]),  # An Uncommon Strike's 2.
        ("paper_cuts", None, 1, [("f1", "bleeding", 2), ("f2", "bleeding", 2)]),
        ("pull_the_thread", None, 2, []),
        ("pull_the_thread", "bleeding", 4, []),
        ("pay_up_front", None, 3, []),
        ("drink_deep", None, 1, []),
        ("drink_deep", "bleeding", 1, []),
    ],
)
def test_binding_space_and_blood_skills(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]]
) -> None:
    """A clean hit on the first of two foes, wounded enough for any heal to show."""
    sim = pair(skill)
    if before:
        put(sim, before, 3)
    sim.state.wounds = sim.state.max_hp // 2
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill)
    from_skill = [p["hits"] for p in of(done["events"], "foe_hit") if p["foe"] == "f1"]
    bled = before == "bleeding" or skill == "paper_cuts"  # The bleeding takes its own hit at the end.
    assert sum(from_skill) - bled == hits and marks(done) == put_on
    assert sim.state.cooldowns.get(skill, 0) == WAITS.get(skill, 0)
    assert heals(done, "drain") == (
        [percent(sim, 6)] if (skill, before) == ("drink_deep", "bleeding") else []
    )


@pytest.mark.parametrize("skill", ["crossed_stars", "paper_cuts"])
def test_a_spread_marks_one_more_foe_and_no_other(force: Any, skill: str) -> None:
    sim = fight(character(skill, rules=CANON), *["strike"] * 3, foes=(BRUTE,) * 3)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill)
    assert [foe for foe, _, _ in marks(done)] == ["f1", "f2"]


@pytest.mark.parametrize("outcome", [Outcome.SUCCESS, Outcome.FAILURE])
def test_shared_skin_costs_the_foe_a_hit_when_you_are_hurt(force: Any, outcome: Outcome) -> None:
    sim = pair("shared_skin")
    force(outcome)
    done = move(sim, move="attack", target="f1", skill="shared_skin")
    back = [p["hits"] for p in of(done["events"], "foe_hit") if p.get("source") == "tether"]
    assert damage(done["events"]) > 0
    assert back == ([1] if outcome is Outcome.SUCCESS else [])  # Only a clean hit ties it.


@pytest.mark.parametrize(
    ("skill", "back", "put_on"),
    [
        ("pull_the_knot", 1, ("prone", 2)),
        ("sealed_step", 0, ("held", 2)),
        ("written_ring", 0, ("cursed", FIGHT)),
        ("bad_door", 1, None),
        ("maze_of_doors", 0, ("held", 3)),
        ("fresh_vigour", 0, ("bleeding", 1)),
    ],
)
def test_a_guard_marks_only_who_strikes(
    force: Any, skill: str, back: int, put_on: tuple[str, int] | None
) -> None:
    sim = pair(skill)
    assert sim.state.fight is not None
    sim.state.fight.foes[1].intent = "guard"
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill=skill)
    returned = [p["foe"] for p in of(done["events"], "foe_hit") if p.get("source") == "retaliate"]
    assert returned == ["f1"] * back
    assert marks(done) == ([("f1", *put_on)] if put_on else [])
    assert sim.state.cooldowns.get(skill, 0) == WAITS.get(skill, 0)


@pytest.mark.parametrize(("skill", "turns"), [("pull_the_knot", 2), ("bad_door", 1)])
def test_how_long_a_blow_comes_back(force: Any, skill: str, turns: int) -> None:
    sim = pair(skill)
    force(Outcome.SUCCESS)
    seen = [taken(move(sim, move="guard", skill=skill))]
    for _ in range(2):
        sim.state.wounds = 0
        seen.append(taken(move(armed(sim), move="guard")))
    assert seen == [1] * turns + [0] * (3 - turns)


@pytest.mark.parametrize(("skill", "stopped"), [("sealed_step", 1), ("maze_of_doors", 2)])
def test_who_steps_on_a_seal_or_in_the_maze_loses_its_next_blows(
    force: Any, skill: str, stopped: int
) -> None:
    """The turn of the guard counts as one of the turns it says (play-types-2.md)."""
    sim = pair(skill)
    force(Outcome.SUCCESS)
    move(sim, move="guard", skill=skill)
    force(Outcome.FAILURE)
    hurt = []
    for _ in range(3):
        sim.state.wounds = 0
        hurt.append(damage(move(armed(sim), move="attack", target="f1")["events"]) > 0)
    assert hurt == [False] * stopped + [True] * (3 - stopped)


def test_written_ring_defends_for_three_turns(force: Any) -> None:
    sim = pair("written_ring")
    force(Outcome.SUCCESS)
    up = []
    for turn in range(3):
        sim.state.wounds = 0
        move(armed(sim), move="guard", **({} if turn else {"skill": "written_ring"}))
        up.append(sum(n for _, n in terms(sim, "defence")))
    assert up == [15, 15, 0]  # What the next turn's defence gets: the guard's own turn was the first.


def test_half_a_step_out_takes_no_blow_and_confuses_who_tried(force: Any) -> None:
    sim = pair("half_a_step_out")
    force(Outcome.FAILURE)  # A step works on any outcome.
    done = move(sim, move="flee", skill="half_a_step_out")
    assert sim.state.fight is not None and not sim.state.fight.extra_move  # It is no flight.
    assert damage(done["events"]) == 0
    assert marks(done) == [("f1", "confused", 2), ("f2", "confused", 2)]
    for foe in armed(sim).state.fight.foes:
        foe.conditions.clear()  # So no blow strays: the step kept them off for its own turn only.
    assert damage(move(sim, move="attack", target="f1")["events"]) > 0


def test_pay_up_front_costs_hp_and_no_stamina(force: Any) -> None:
    sim = pair("pay_up_front")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="pay_up_front")
    (price,) = [p for p in of(done["events"], "effect_applied") if p["source"] == "blood_price"]
    assert (price["kind"], price["amount"]) == ("damage", 10) and sim.state.stamina_spent == 0


def test_drink_deep_after_bloodletting_cut(force: Any) -> None:
    """The kit's own pair: the affinity's everyday Strike opens the wound this one drinks from."""
    sim = pair("bloodletting_cut", "drink_deep")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="bloodletting_cut")
    assert [c for _, c, _ in marks(done)] == ["bleeding"]
    sim.state.wounds = sim.state.max_hp // 2
    done = move(armed(sim), move="attack", target="f1", skill="drink_deep")
    assert heals(done, "drain") == [percent(sim, 6)]


def test_fresh_vigour_heals_for_three_turns(force: Any) -> None:
    sim = pair("fresh_vigour")
    force(Outcome.SUCCESS)
    got = []
    for turn in range(4):
        sim.state.wounds = sim.state.max_hp // 2
        done = move(armed(sim), move="guard", **({} if turn else {"skill": "fresh_vigour"}))
        got.append(sum(heals(done, "regrow")))
    assert got == [percent(sim, 4)] * 3 + [0]
    assert "4 %" in effects.preview_line(
        sim.state, DATA, next(s for s in DATA.skills if s.id == "fresh_vigour")
    )


def test_every_new_skill_is_in_the_tests_and_belongs_to_no_class() -> None:
    rows = {s.id: s for s in DATA.skills if s.id in set().union(*NEW.values())}
    assert {a: {i for i, s in rows.items() if s.affinity == a} for a in NEW} == NEW
    assert all(s.classes == () for s in rows.values())
    drawn = {s for a in NEW for r in ("common", "uncommon") for s in DATA.shard_skills(a, r)}
    assert set(rows) <= drawn
    assert {i: s.cooldown for i, s in rows.items() if s.cooldown} == WAITS
    for affinity, ids in NEW.items():  # The offer holds every Common one.
        assert set(ROWS[affinity]) == {i for i in ids if rows[i].rarity == "common"}


# Outside fights, and the offers -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "purpose", "target"),
    [
        ("fair_terms", "speak", "the toll keeper"),
        ("familiar_door", "scout", "the counting house"),
        ("follow_the_drop", "scout", "where the thief went"),
        ("deep_pocket", "pass", "the gate guards"),
    ],
)
def test_the_outside_skills_leave_their_spell(force: Any, skill: str, purpose: str, target: str) -> None:
    sim = character(skill, rules=CANON)
    force(Outcome.SUCCESS)
    done = do(sim, "cast", purpose=purpose, skill=skill, target=target, stat="resolve", challenge_tier=1)
    assert {p: (s.skill, s.target) for p, s in sim.state.lasting.items()} == {purpose: (skill, target)}
    assert lasting.offers(DATA, purpose) in skill_words(sim.state, DATA, skill)
    if purpose == "pass":  # A hidden thing is not a hidden face: the words fit both.
        assert "or a thing they carry" in done["result"]["summary"]
        assert "with a thing hidden" in skill_words(sim.state, DATA, skill)
    assert replay(sim.events).model_dump() == sim.state.model_dump()


def test_an_older_character_gets_one_offer_for_each() -> None:
    sim = older()
    sim.state.style_offered = [
        *PATHS_MADE,
        *(a for a in ROWS if a not in NEW),
    ]  # Whatever else the rite woke.
    for affinity in NEW:
        if affinity not in sim.state.affinities:
            sim.emit("affinity_woke", {"affinity": affinity, "value": 13, "rank": 1, "reason": "test"})
    start = len(sim.events)
    rest(sim)
    made = offers(sim, start)
    assert sorted(len(set(o)) for o in made) == [3] * 3
    assert {a for o in made for a in NEW if set(o) <= set(ROWS[a])} == set(NEW)
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == []  # Once ever.


@pytest.mark.parametrize("affinity", sorted(NEW))
def test_a_new_character_who_chose_one_owes_no_second_offer(affinity: str) -> None:
    sim: Simulation = older(innate_affinity="tide", second_affinity=affinity)
    assert set(sim.state.affinities) >= {"tide", affinity}
    start = len(sim.events)
    rest(sim)
    # The last place may hold one for life outside fights, where the row has none (D-242).
    assert [set(o[:2]) <= set(ROWS[affinity]) for o in offers(sim, start)].count(True) == 1
