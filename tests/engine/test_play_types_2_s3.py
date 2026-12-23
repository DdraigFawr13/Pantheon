"""Play types for Beast, Light, Life and Death (docs/specs/play-types-2.md J2; MP2.S3, D-198).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from typing import Any

import pytest

from pantheon.engine import lasting
from pantheon.engine.checks import Outcome
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.words import skill_words
from tests.engine.test_magic import DATA, character, damage, fight, force, move, of
from tests.engine.test_play_types import counts, stance, stood, terms
from tests.engine.test_play_types_2 import marks, pair, put, taken
from tests.engine.test_play_types_outside import PATHS_MADE, ROWS, do, no, offers, older, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "beast": {"blood_scent", "run_it_down", "change_skin", "no_leash", "taste_of_it", "errand_crow",
              "low_voices"},
    "light": {"harsh_noon", "sentence", "split_beam", "bright_shield", "first_light", "noonfall",
              "plain_speech"},
    "life": {"steady_pulse", "clean_hands", "give_and_take", "bright_blow", "one_more", "back_on_your_feet",
             "name_the_sickness", "strong_stomach"},
    "death": {"gleaning", "call_time", "grey_touch", "years_at_once", "three_questions", "still_watch"},
}  # fmt: skip
WAITS = {
    "blood_scent": 3, "harsh_noon": 2, "bright_shield": 2, "steady_pulse": 2, "clean_hands": 2, "one_more": 3,
    "back_on_your_feet": 3, "years_at_once": 2,
}  # fmt: skip


def heals(done: dict[str, Any], source: str) -> list[int]:
    return [p["amount"] for p in of(done["events"], "effect_applied") if p.get("source") == source]


def percent(sim: Simulation, n: int) -> int:
    return -(-sim.state.max_hp * n // 100)


def strike(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]]
) -> dict[str, Any]:
    """A clean hit with the skill on the first of two foes, wounded enough for any heal to show."""
    sim = pair(skill)
    if before:
        put(sim, before, 3)
    sim.state.wounds = sim.state.max_hp // 2
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill)
    assert (taken(done), marks(done)) == (hits, put_on)
    assert sim.state.cooldowns.get(skill, 0) == WAITS.get(skill, 0)
    return {**done, "sim": sim}


# The skills -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "before", "hits", "put_on"),
    [
        ("run_it_down", None, 1, []),
        ("run_it_down", "withered", 1, []),  # Only bleeding counts.
        ("taste_of_it", None, 4, [("f1", "bleeding", 1)]),  # An Uncommon Strike's 2, 1 more, and it bleeds.
    ],
)
def test_beast_skills(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]]
) -> None:
    done = strike(force, skill, before, hits, put_on)
    assert bool(done["sim"].state.stamina_spent) == (skill != "taste_of_it")  # That one is paid in HP.


def test_run_it_down_after_rending_claws(force: Any) -> None:
    sim = stood("rending_claws", "run_it_down")
    put(sim, "bleeding", 2)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="run_it_down")
    assert [p["hits"] for p in of(done["events"], "foe_hit")] == [2, 1]  # The hit, then the bleeding.


def test_blood_scent_gives_a_second_move_and_attack(force: Any) -> None:
    sim = pair("blood_scent")
    force(Outcome.FAILURE)
    done = move(sim, move="flee", skill="blood_scent")
    assert sim.state.fight is not None and sim.state.fight.extra_move
    assert damage(done["events"]) == 0  # The blows wait for the second move.
    assert terms(sim, "attack") == [("Blood Scent", 10)]
    move(sim, move="attack", target="f1")
    assert terms(sim, "attack") == [("Blood Scent", 10)]  # This turn and the next.
    move(armed(sim), move="attack", target="f1")
    assert terms(sim, "attack") == []


def test_change_skin_turns_between_the_boar_and_the_wolf(force: Any) -> None:
    sim = stood("change_skin", "rending_claws")
    force(Outcome.FAILURE)
    seen = []
    for _ in range(3):
        sim.state.wounds = sim.state.mana_spent = 0
        move(armed(sim), move="guard", skill="change_skin")
        seen.append((stance(sim), sum(n for _, n in terms(sim, "defence")),
                     sum(n for _, n in terms(sim, "attack"))))  # fmt: skip
    assert seen == [("Boar", 20, 0), ("Wolf", 5, 15), ("Boar", 20, 0)]
    claws = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "rending_claws"}
    assert not (refused := apply_tool(sim, "fight_move", claws)).accepted
    assert "no skill that costs mana" in refused.reason
    move(armed(sim), move="guard", skill="change_skin")
    done = move(armed(sim), move="flee")
    assert of(done["events"], "fight_ended")[0]["result"] == "fled"  # The Wolf's escape cannot fail.


def test_no_leash_is_attack_without_guarding(force: Any) -> None:
    sim = stood("no_leash")
    force(Outcome.FAILURE)
    move(sim, move="guard", skill="no_leash")
    assert stance(sim) == "Rage" and terms(sim, "attack") == [("Rage", 20)]
    refused = apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor"})
    assert not refused.accepted and "no guarding" in refused.reason
    sim.state.wounds = 0
    move(armed(sim), move="guard", skill="no_leash")  # The way out is never barred.
    assert stance(sim) is None


@pytest.mark.parametrize(
    ("skill", "before", "hits", "put_on"),
    [
        ("harsh_noon", None, 1, [("f1", "blinded", 2), ("f2", "blinded", 2)]),
        ("sentence", None, 1, []),
        ("sentence", "blinded", 2, []),
        ("split_beam", None, 1, [("f1", "blinded", 2)]),
        ("noonfall", None, 1, [("f1", "blinded", 2)]),
    ],
)
def test_light_skills(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]]
) -> None:
    strike(force, skill, before, hits, put_on)


def test_split_beam_jumps_only_to_foes_that_suffer_something(force: Any) -> None:
    def jumped(*marked: str) -> list[str]:
        sim = fight(character("split_beam", rules=CANON), *["strike"] * 4, foes=(BRUTE,) * 4)
        for foe in marked:
            put(sim, "chilled", 2, foe)
        force(Outcome.SUCCESS)
        done = move(sim, move="attack", target="f1", skill="split_beam")
        return [p["foe"] for p in of(done["events"], "foe_hit") if p.get("source") == "chain"]

    assert jumped() == [] and jumped("f3") == ["f3"]
    assert jumped("f2", "f3", "f4") == ["f2", "f3"]  # Two at most.


def test_bright_shield_hits_back_and_blinds_who_strikes(force: Any) -> None:
    sim = pair("bright_shield")
    assert sim.state.fight is not None
    sim.state.fight.foes[1].intent = "guard"
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="bright_shield")
    assert (taken(done), taken(done, "f2")) == (1, 0) and marks(done) == [("f1", "blinded", 2)]
    assert taken(move(armed(sim), move="guard")) == 0  # This turn only.


def test_first_light_gathers_and_noonfall_spends_what_it_needs(force: Any) -> None:
    sim = stood("first_light", "noonfall")
    assert counts(sim) == {"dawn": 1}  # Both skills held: a fight starts with 1 (D-198).
    force(Outcome.SUCCESS)
    gathered = []
    for _ in range(3):
        sim.state.wounds = sim.state.mana_spent = 0
        move(armed(sim), move="guard", skill="first_light")
        gathered.append(counts(sim)["dawn"])
    assert gathered == [2, 3, 3]
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 3
    sim.state.mana_spent = 0
    done = move(armed(sim), move="attack", target="f1", skill="noonfall")
    (spent,) = of(done["events"], "count_changed")
    assert taken(done) == 3 and spent == {"count": "dawn", "to": 1, "tag": "Sunburst spends 2 light"}
    assert counts(stood("first_light")) == {}  # One of the two alone starts with none.


@pytest.mark.parametrize(
    ("skill", "heal"), [("give_and_take", 4), ("bright_blow", 6)], ids=["Common", "Uncommon"]
)
def test_life_skills(force: Any, skill: str, heal: int) -> None:
    done = strike(force, skill, None, 1, [])
    assert heals(done, "drain") == [percent(done["sim"], heal)]
    (healed,) = [p for p in of(done["events"], "effect_applied") if p.get("source") == "drain"]
    assert healed["reason"].endswith(f": heal {heal} % per hit")


def test_bright_blow_goes_through_a_guard(force: Any) -> None:
    sim = stood("bright_blow", intent="guard")
    force(Outcome.SUCCESS)
    assert taken(move(sim, move="attack", target="f1", skill="bright_blow")) == 1


@pytest.mark.parametrize(("skill", "heal", "turns"), [("steady_pulse", 5, 4), ("back_on_your_feet", 6, 3)])
def test_a_ward_that_heals_each_turn(force: Any, skill: str, heal: int, turns: int) -> None:
    sim = stood(skill)
    force(Outcome.SUCCESS)
    got = []
    for turn in range(turns + 1):
        sim.state.wounds = sim.state.max_hp // 2
        done = move(armed(sim), move="guard", **({"skill": skill} if not turn else {}))
        got.append(sum(heals(done, "regrow")))
    assert got == [percent(sim, heal)] * turns + [0]


def test_clean_hands_heals_ends_two_costs_and_guards_the_turn(force: Any) -> None:
    sim = stood("clean_hands")
    sim.state.strains = {"vigor": 5, "resolve": 10}
    sim.state.exhausted = True
    sim.state.wounds = sim.state.max_hp // 2
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", skill="clean_hands")
    assert heals(done, "mend")[0] > 0
    assert [p["ended"] for p in of(done["events"], "backlash_cleansed")] == ["exhaustion", "resolve strain"]
    (up,) = of(done["events"], "self_effect_applied")
    assert up["tag"] == "Cleansing Heal: +20 defence (1)"
    assert terms(sim, "defence") == []  # It was up for the blows of its own turn.


def test_one_more_leaves_1_hp_once_a_fight(force: Any) -> None:
    sim = stood("one_more", intent="heavy")
    force(Outcome.FAILURE)
    move(sim, move="guard", skill="one_more")
    for saves in (1, 0):
        sim.state.wounds = sim.state.max_hp - 2
        done = move(armed(sim, "heavy"), move="attack", target="f1")
        assert len(of(done["events"], "sustain_used")) == saves
        assert (sim.state.hp == 1) == bool(saves)
        if saves:  # A second cast brings no second save.
            sim.state.wounds = sim.state.stamina_spent = 0
            sim.state.cooldowns.clear()
            move(armed(sim), move="guard", skill="one_more")
    assert of(done["events"], "downed")


@pytest.mark.parametrize(
    ("skill", "before", "hits", "put_on", "heal"),
    [
        ("gleaning", None, 1, [], 0),
        ("gleaning", "withered", 1, [], 5),
        ("call_time", None, 2, [], 6),  # An Uncommon Strike's 2 hits, 3 % for each.
        ("call_time", "withered", 3, [], 9),
        ("grey_touch", None, 1, [("f1", "withered", 4), ("f2", "withered", 4)], 0),
        ("years_at_once", None, 1, [], 0),
        ("years_at_once", "withered", 3, [], 0),
    ],
)
def test_death_skills(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]], heal: int
) -> None:
    done = strike(force, skill, before, hits, put_on)
    each = heal // hits
    assert heals(done, "drain") == ([percent(done["sim"], each) * hits] if heal else [])


def test_grey_touch_withers_one_more_foe_and_no_other(force: Any) -> None:
    sim = fight(character("grey_touch", rules=CANON), *["strike"] * 3, foes=(BRUTE,) * 3)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="grey_touch")
    assert marks(done) == [("f1", "withered", 4), ("f2", "withered", 4)]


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
        ("low_voices", "speak", "the ferryman's dog"),
        ("plain_speech", "speak", "the miller about the grain"),
        ("name_the_sickness", "speak", "the sick child"),
        ("three_questions", "speak", "the drowned man"),
        ("errand_crow", "scout", "the mill"),
        ("still_watch", "scout", "the crypt"),
        ("strong_stomach", "endure", "marsh fever"),
    ],
)
def test_the_outside_skills_leave_their_spell(force: Any, skill: str, purpose: str, target: str) -> None:
    sim = character(skill, rules=CANON)
    args = {"skill": skill, "target": target, "stat": "resolve", "challenge_tier": 1}
    force(Outcome.SUCCESS)
    do(sim, "cast", purpose=purpose, **args)
    assert {p: (s.skill, s.target) for p, s in sim.state.lasting.items()} == {purpose: (skill, target)}
    assert lasting.offers(DATA, purpose) in skill_words(sim.state, DATA, skill)
    if purpose == "endure":
        why = no(
            sim, "apply_effect", kind="damage", severity="minor", source=f"hazard:{target}", reason="ill"
        )
        assert "Immunity keeps marsh fever from hurting" in why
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
    assert sorted(len(set(o)) for o in made) == [3] * 4
    assert {a for o in made for a in NEW if set(o) <= set(ROWS[a])} == set(NEW)
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == []  # Once ever.
