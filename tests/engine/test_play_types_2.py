"""Play types for the other 16 affinities: Shadow and Wind, and fear and sleep that stop blows
(docs/specs/play-types-2.md J0, J1; MP2.S1, D-198).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from typing import Any

import pytest

from pantheon.engine import effects, lasting, tools
from pantheon.engine.checks import Outcome, resolve_check
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_preview, tool_definition
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.words import skill_words
from tests.conftest import WORLD
from tests.engine.test_magic import DATA, character, damage, fight, force, move, of
from tests.engine.test_play_types import TITAN, counts, stance, stood, terms
from tests.engine.test_play_types_outside import ROWS, SEARCH, do, no, offers, older, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "shadow": {"unseen", "one_clean_cut", "something_behind_you", "scared_stiff", "lights_going_out",
               "lift_the_nerve", "borrow_a_face", "door_in_the_dark"},
    "wind": {"in_and_out", "lee_side", "return_post", "winded", "stolen_breath", "leave_the_ground", "stoop",
             "word_on_the_wind"},
}  # fmt: skip


def put(sim: Simulation, condition: str, exchanges: int, foe: str = "f1") -> None:
    sim.emit("condition_applied", {"foe": foe, "name": foe, "condition": condition, "exchanges": exchanges})


def marks(done: dict[str, Any]) -> list[tuple[str, str, int]]:
    return [(p["foe"], p["condition"], p["exchanges"]) for p in of(done["events"], "condition_applied")]


def taken(done: dict[str, Any], foe: str = "f1") -> int:
    return sum(p["hits"] for p in of(done["events"], "foe_hit") if p["foe"] == foe)


# J0 -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("condition", "said"),
    [
        ("held", "Brute is held and cannot strike."),
        ("frightened", "Brute is too frightened to strike."),
        ("lulled", "Brute sleeps and does not strike."),
    ],
)
@pytest.mark.parametrize("intent", ["strike", "heavy"])
def test_a_frightened_or_sleeping_foe_does_not_strike(
    force: Any, condition: str, said: str, intent: str
) -> None:
    sim = fight(character(rules=CANON), intent, foes=(BRUTE,))
    force(Outcome.FAILURE)  # Nothing the character does stops the blow.
    put(sim, condition, 1)
    done = move(sim, move="attack", target="f1")
    assert damage(done["events"]) == 0 and said in done["result"]["summary"]
    done = move(armed(sim), move="attack", target="f1")  # It ran out: the next blow lands.
    assert damage(done["events"]) > 0 and said not in done["result"]["summary"]


def test_only_the_frightened_foe_stops(force: Any) -> None:
    sim = fight(character(rules=CANON), "strike", "strike")
    force(Outcome.FAILURE)
    both = damage(move(sim, move="flee")["events"])
    sim.state.wounds = 0
    put(sim, "frightened", 1)
    one = damage(move(armed(sim), move="flee")["events"])
    assert 0 < one < both


def test_every_no_blow_condition_has_its_words() -> None:
    from pantheon.engine.magic import _STOPPED

    assert {c.id for c in DATA.conditions if c.effect == "no_blow"} == set(_STOPPED)


def stops_all() -> dict[str, int]:
    """Every skill that puts a `no_blow` condition on all who strike, on the field or on the other foes, and
    the ranks it grows to. `held` is left out: a foe shakes a second hold off (no stun-lock)."""
    stop = {c.id for c in DATA.conditions if c.effect == "no_blow"} - {"held"}
    rows = {e.id: e for e in DATA.effects}
    found = {}
    for s in DATA.skills:
        for e in (rows[i] for i in s.effects):
            wide = e.kind in ("field", "spread") or (e.kind == "condition" and s.form in effects.SELF_FORMS)
            if wide and e.params.get("condition") in stop:
                found[s.id] = s.cooldown
    return found


def test_no_skill_stops_every_foe_without_a_wait() -> None:
    assert stops_all() == {
        "grave_shroud": 3, "barrow_wall": 3, "y_spirit_ward": 3, "lights_going_out": 3,
        "t2_cutpurse_mantle_of_dusk": 5, "t2_wildblood_dead_calm": 5,
        "t2_cantor_cradlesong": 4, "t2_seer_doom_bell": 4,
    }  # fmt: skip


@pytest.mark.parametrize("rank", [1, 5])
@pytest.mark.parametrize("skill", sorted(stops_all()))
def test_blows_land_between_two_uses_of_a_skill_that_stops_every_foe(
    force: Any, skill: str, rank: int
) -> None:
    """Used every time it is ready, and nothing else done well, a skill still lets blows through."""
    shades = tuple({**f, "affinity": "death"} for f in (TITAN, TITAN))  # Spirit Ward stops only such foes.
    sim = fight(character(skill, rules=CANON), "strike", "strike", foes=shades)
    sim.state.skills[skill] = rank
    assert sim.state.fight is not None
    form = next(s.form for s in DATA.skills if s.id == skill)
    hurt = []
    for _ in range(12):
        sim.state.wounds = sim.state.mana_spent = sim.state.stamina_spent = 0
        for foe in armed(sim).state.fight.foes:
            foe.hits_left = 30
        if sim.state.cooldowns.get(skill):
            force(Outcome.FAILURE)
            done = move(sim, move="attack", target="f1")
        else:
            force(Outcome.SUCCESS)
            how = {"move": "attack", "target": "f1"} if form == "bolt" else {"move": "guard"}
            done = move(sim, **how, skill=skill)
        hurt.append(damage(done["events"]) > 0)
    assert hurt.count(False) >= 3 and hurt.count(True) >= 3, hurt


# J1: the fight skills --------------------------------------------------------------------------------------


def pair(*skills: str) -> Simulation:
    """Two foes that last, and shows of `strike`."""
    sim = fight(character(*skills, rules=CANON), "strike", "strike", foes=(TITAN, TITAN))
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hits_left = 30
    return sim


@pytest.mark.parametrize(
    ("skill", "before", "hits", "put_on"),
    [
        ("one_clean_cut", None, 3, []),  # An Uncommon Strike's 2, and 1.
        ("something_behind_you", None, 1, [("f1", "frightened", 2)]),
        ("scared_stiff", None, 1, []),
        ("scared_stiff", "frightened", 2, []),
        ("lights_going_out", None, 1, [("f1", "frightened", 2), ("f2", "frightened", 2)]),
        ("winded", None, 1, [("f1", "winded", 3)]),
        ("stolen_breath", None, 2, []),
        ("stolen_breath", "winded", 3, []),
        ("stoop", None, 1, []),
    ],
)
def test_shadow_and_wind_skills(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]]
) -> None:
    """What each attack does on a clean hit; the wards and steps are below."""
    sim = pair(skill)
    if before:
        put(sim, before, 3)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill)
    assert taken(done) == hits
    assert marks(done) == put_on
    assert sim.state.cooldowns.get(skill, 0) == next(s.cooldown for s in DATA.skills if s.id == skill)


def test_every_new_skill_is_in_the_tests_and_belongs_to_no_class() -> None:
    rows = {s.id: s for s in DATA.skills if s.id in NEW["shadow"] | NEW["wind"]}
    assert {a: {i for i, s in rows.items() if s.affinity == a} for a in NEW} == NEW
    assert all(s.classes == () for s in rows.values())
    drawn = {s for a in NEW for r in ("common", "uncommon") for s in DATA.shard_skills(a, r)}
    assert set(rows) <= drawn
    for affinity, ids in NEW.items():  # The offer holds every Common one.
        assert set(ROWS[affinity]) == {i for i in ids if rows[i].rarity == "common"}


@pytest.mark.parametrize(
    ("skill", "how", "bonus"), [("unseen", "flee", 20), ("in_and_out", "flee", 0), ("lee_side", "guard", 10)]
)
def test_a_dodge_keeps_blows_off_and_helps_the_next_attack(
    force: Any, skill: str, how: str, bonus: int
) -> None:
    sim = pair(skill)
    force(Outcome.FAILURE)  # A step or a ward works on any outcome.
    done = move(sim, move=how, skill=skill)
    assert sim.state.fight is not None  # A step is no flight.
    if skill == "in_and_out":  # The second move comes before the blows, and none of them lands.
        assert sim.state.fight.extra_move
        done = move(sim, move="attack", target="f1")
    assert damage(done["events"]) == 0
    assert sum(n for _, n in terms(sim, "attack")) == bonus
    done = move(armed(sim), move="attack", target="f1")
    assert damage(done["events"]) > 0 and terms(sim, "attack") == []


def test_lift_the_nerve_weakens_who_strikes_and_lends_attack(force: Any) -> None:
    sim = pair("lift_the_nerve")
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="lift_the_nerve")
    assert marks(done) == [("f1", "dismayed", 2), ("f2", "dismayed", 2)]
    assert sum(n for _, n in terms(sim, "attack")) == 10
    move(armed(sim), move="guard")  # The turn of the guard counts as one of the two (play-types-2.md).
    assert terms(sim, "attack") == []


def test_return_post_hits_back_twice_and_throws_down_once(force: Any) -> None:
    sim = pair("return_post")
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="return_post")
    assert (taken(done), taken(done, "f2")) == (1, 1)
    assert marks(done) == [("f1", "prone", 2), ("f2", "prone", 2)]
    done = move(armed(sim), move="guard")
    assert (taken(done), marks(done)) == (1, [])
    assert taken(move(armed(sim), move="guard")) == 0


def test_winded_softens_the_blow(force: Any) -> None:
    sim = stood("winded")
    force(Outcome.FAILURE)
    plain = damage(move(sim, move="attack", target="f1")["events"])
    sim.state.wounds = 0
    put(armed(sim), "winded", 3)
    assert 0 < damage(move(sim, move="attack", target="f1")["events"]) < plain


def test_leave_the_ground_climbs_and_stoop_spends_what_it_needs(force: Any) -> None:
    sim = stood("leave_the_ground", "stoop")
    assert counts(sim) == {}  # Height is climbed; no fight starts with any.
    force(Outcome.SUCCESS)
    climbed = []
    for args in ({"move": "guard", "skill": "leave_the_ground"}, *({"move": "guard"},) * 3):
        sim.state.wounds = 0
        move(armed(sim), **args)
        climbed.append(counts(sim).get("height", 0))
    assert climbed == [1, 2, 3, 3] and stance(sim) == "Aloft"
    assert sum(n for _, n in terms(sim, "defence")) == 15 and sum(n for _, n in terms(sim, "attack")) == -5
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 3
    done = move(armed(sim), move="attack", target="f1", skill="stoop")
    assert taken(done) == 3 and [p["to"] for p in of(done["events"], "count_changed")] == [1]
    assert replay(sim.events).model_dump()["skills"] == sim.state.model_dump()["skills"]


def test_from_the_air_a_flight_cannot_fail(force: Any) -> None:
    sim = stood("leave_the_ground")
    force(Outcome.FAILURE)
    move(sim, move="guard", skill="leave_the_ground")
    done = move(armed(sim), move="flee")
    assert of(done["events"], "fight_ended")[0]["result"] == "fled"


def test_the_usual_fight_of_the_spec(force: Any) -> None:
    """Garin against one elite with 3 hits: frighten it, take no blow, and Scared Stiff ends it."""
    sim = fight(character("something_behind_you", "scared_stiff", rules=CANON), "guard", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="something_behind_you")
    assert taken(done) == 0 and marks(done) == [
        ("f1", "frightened", 2)
    ]  # Its guard took the hit, not the fear.
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = "guard"  # A frightened foe's guard is gone too.
    assert taken(move(sim, move="attack", target="f1", skill="scared_stiff")) == 2


# J1: outside fights, and the offers -------------------------------------------------------------------------

PASS = {"purpose": "pass", "target": "the gate guards", "stat": "agility", "challenge_tier": 1}


@pytest.mark.parametrize("outcome", [Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST])
def test_pass_helps_one_check(force: Any, monkeypatch: pytest.MonkeyPatch, outcome: Outcome) -> None:
    sim = character("borrow_a_face", rules=CANON)
    assert no(sim, "request_check", **SEARCH, uses="pass") == "no pass spell is still with the character"
    force(outcome)
    done = do(sim, "cast", skill="borrow_a_face", **PASS)
    assert of(done["events"], "check_resolved")[0]["difficulty"] == "hard"
    assert "uses: pass" in done["result"]["summary"] and "hazard" not in done["result"]["summary"]
    assert "Lasting: Borrow a Face, the gate guards: one check to get past gets +15 (`uses: pass`)." in (
        due_material(sim.state, WORLD).splitlines()
    )
    assert lasting.rows(sim.state, DATA) == [
        {"name": "Borrow a Face", "does": "You can get past the gate guards. One roll to do it gets +15."}
    ]
    monkeypatch.setattr(tools, "resolve_check", resolve_check)  # The real roll, so its chance is real.
    plain = check_preview(sim.state, DATA, SEARCH).chance
    helped = check_preview(sim.state, DATA, {**SEARCH, "uses": "pass"}).chance
    assert plain is not None and helped == plain + 15
    done = do(sim, "request_check", **SEARCH, uses="pass")
    assert of(done["events"], "check_resolved")[0]["chance"] == helped
    assert sim.state.lasting == {} and "no pass spell" in no(sim, "request_check", **SEARCH, uses="pass")
    assert "after a full rest" in no(sim, "cast", skill="borrow_a_face", **PASS)
    assert replay(sim.events).model_dump() == sim.state.model_dump()


def test_a_failed_pass_leaves_nothing_and_is_the_skills_use(force: Any) -> None:
    sim = character("borrow_a_face", rules=CANON)
    force(Outcome.FAILURE)
    do(sim, "cast", skill="borrow_a_face", **PASS)
    assert sim.state.lasting == {} and sim.state.lasting_used == ["borrow_a_face"]


def test_the_new_outside_skills_are_named_where_they_serve() -> None:
    listed = tool_definition("cast", DATA)["input_schema"]["properties"]["purpose"]["description"]
    assert "pass (borrow_a_face)" in listed
    sim = character(rules=CANON)
    said = "pass (go by unseen or as someone else, and one roll to do it gets +15)"
    assert said in skill_words(sim.state, DATA, "borrow_a_face")
    serves = {p.id: set(p.skills) for p in DATA.purposes if p.skills}
    assert "word_on_the_wind" in serves["speak"] and "door_in_the_dark" in serves["scout"]


def test_an_older_character_gets_one_offer_for_each() -> None:
    sim = older()
    sim.state.style_offered = [a for a in ROWS if a not in NEW]  # Whatever else the rite woke.
    for affinity in NEW:
        if affinity not in sim.state.affinities:
            sim.emit("affinity_woke", {"affinity": affinity, "value": 13, "rank": 1, "reason": "test"})
    start = len(sim.events)
    rest(sim)
    shadow, wind = offers(sim, start)
    assert len(set(shadow)) == len(set(wind)) == 3
    assert set(shadow) <= set(ROWS["shadow"]) and set(wind) <= set(ROWS["wind"])
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == []  # Once ever.
