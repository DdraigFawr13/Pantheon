"""Play types for the other 16 affinities, a batch at a time, and fear and sleep that stop blows
(docs/specs/play-types-2.md J0 to J2; MP2, D-198).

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
from tests.engine.test_play_types import no as no_move
from tests.engine.test_play_types_outside import ROWS, SEARCH, do, no, offers, older, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "shadow": {"unseen", "one_clean_cut", "something_behind_you", "scared_stiff", "lights_going_out",
               "lift_the_nerve", "borrow_a_face", "door_in_the_dark"},
    "wind": {"in_and_out", "lee_side", "return_post", "winded", "stolen_breath", "leave_the_ground", "stoop",
             "word_on_the_wind"},
    "storm": {"jumping_spark", "grounding_strike", "static_coat", "discharge_all", "eyeblink",
              "before_the_thunder", "turn_the_weather"},
    "stone": {"dig_in", "not_today", "heavy_feet", "last_expression", "open_the_seam"},
    "iron": {"shear_the_rivets", "finders_keepers", "change_arms", "hanging_knife", "send_them_all",
             "drag_by_the_mail", "clash_together", "true_ring"},
    "growth": {"bristle", "deep_bark", "puffball", "dream_cap", "ask_the_oldest_tree", "set_a_table"},
    "flame": {"tinderline", "last_match", "bank_the_fire", "vent", "glowing_hilt", "slagged_plate",
              "what_the_ashes_saw"},
    "mind": {"wrong_friend", "idle_hands", "three_of_me", "crowded_room", "plant_a_doubt", "wake_screaming",
             "surface_thoughts"},
    "song": {"pick_a_verse", "bring_it_home", "hush_now", "everybody_down", "strike_the_bell", "right_note",
             "everyone_listen", "catchy_tune"},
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
        "everybody_down": 3,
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
    rows = {s.id: s for s in DATA.skills if s.id in set().union(*NEW.values())}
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


# J2: Storm, Stone, Iron and Growth (S2) ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "before", "hits", "put_on"),
    [
        ("jumping_spark", None, 1, [("f1", "held", 2), ("f2", "held", 2)]),
        ("grounding_strike", None, 1, []),
        ("grounding_strike", "held", 3, []),  # 1 of its own, and 1 as a Storm hit on a held foe conducts.
        ("before_the_thunder", None, 1, []),
        ("heavy_feet", None, 1, [("f1", "held", 2)]),
        ("last_expression", None, 2, []),  # An Uncommon Strike's 2.
        ("last_expression", "held", 4, []),
        ("shear_the_rivets", None, 1, [("f1", "sundered", 3)]),
        ("finders_keepers", None, 2, []),
        ("finders_keepers", "sundered", 3, []),
        ("drag_by_the_mail", None, 1, [("f1", "prone", 2)]),
        ("clash_together", None, 1, [("f1", "prone", 2)]),
        ("puffball", None, 1, [("f1", "poisoned", 3), ("f2", "poisoned", 3)]),
        ("dream_cap", None, 1, [("f1", "confused", 3), ("f2", "confused", 3)]),
    ],
)
def test_storm_stone_iron_and_growth_skills(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]]
) -> None:
    """What each attack does on a clean hit; the wards, the steps and the counts are below."""
    sim = pair(skill)
    if before:
        put(sim, before, 3)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill)
    assert taken(done) == hits
    second = [p["source"] for p in of(done["events"], "foe_hit") if p["foe"] == "f2"]
    assert second == (["bolt"] if skill in ("clash_together", "dream_cap") else [])  # As any Uncommon Bolt's.
    assert marks(done) == put_on
    assert sim.state.cooldowns.get(skill, 0) == next(s.cooldown for s in DATA.skills if s.id == skill)


def test_before_the_thunder_goes_through_a_guard(force: Any) -> None:
    force(Outcome.SUCCESS)
    for skill, hits in (("discharge_all", 0), ("before_the_thunder", 1)):
        assert taken(move(stood(skill, intent="guard"), move="attack", target="f1", skill=skill)) == hits


def test_clash_together_jumps_to_a_foe_that_suffers(force: Any) -> None:
    sim = pair("clash_together")
    put(sim, "poisoned", 3, "f2")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="clash_together")
    # Its reach as an Uncommon Bolt, then its own jump: the same foe may take both.
    assert [p["source"] for p in of(done["events"], "foe_hit") if p["foe"] == "f2"] == ["bolt", "chain"]


def test_static_coat_charges_and_discharge_all_spends_what_it_needs(force: Any) -> None:
    sim = stood("static_coat", "discharge_all")
    assert counts(sim) == {"static": 1}  # Both skills held: a fight starts with one.
    assert sim.state.fight is not None
    force(Outcome.FAILURE)  # A step gains its charge on any outcome.
    done = move(sim, move="flee", skill="static_coat")
    assert counts(sim) == {"static": 2} and sim.state.fight.extra_move
    assert damage(done["events"]) == 0  # The blows wait for the second move.
    force(Outcome.SUCCESS)
    sim.state.fight.foes[0].hits_left = 2
    assert taken(move(sim, move="attack", target="f1", skill="discharge_all")) == 2
    assert [p["to"] for p in of(sim.events, "count_changed")] == [1, 2, 1]
    assert counts(stood("static_coat")) == {}


def test_eyeblink_helps_two_turns_of_attacks(force: Any) -> None:
    sim = pair("eyeblink")
    force(Outcome.FAILURE)
    move(sim, move="flee", skill="eyeblink")
    assert sim.state.fight is not None and sim.state.fight.extra_move
    assert sum(n for _, n in terms(sim, "attack")) == 20
    move(sim, move="attack", target="f1")
    assert sum(n for _, n in terms(sim, "attack")) == 20
    move(armed(sim), move="attack", target="f1")
    assert terms(sim, "attack") == []


@pytest.mark.parametrize(
    ("skill", "defence", "turns"), [("dig_in", 15, 2), ("not_today", 10, 3), ("deep_bark", 10, 3)]
)
def test_a_guard_that_lasts(force: Any, skill: str, defence: int, turns: int) -> None:
    """The turn of the cast counts as one (play-types-2.md)."""
    sim = stood(skill)
    force(Outcome.SUCCESS)
    left = []
    for turn in range(turns):
        sim.state.wounds = 0
        move(armed(sim), move="guard", **({"skill": skill} if turn == 0 else {}))
        left.append(sum(n for _, n in terms(sim, "defence")))
    assert left == [defence] * (turns - 1) + [0]


def test_not_today_leaves_one_hp_once(force: Any) -> None:
    sim = stood("not_today", intent="heavy")
    force(Outcome.FAILURE)
    move(sim, move="guard", skill="not_today")
    for hp, ended in ((1, 0), (0, 1)):
        sim.state.wounds = sim.state.max_hp - 1
        done = move(armed(sim, "heavy"), move="attack", target="f1")
        assert sim.state.hp == hp and len(of(done["events"], "downed")) == ended


def test_deep_bark_heals_three_turns(force: Any) -> None:
    sim = stood("deep_bark", intent="guard")
    force(Outcome.SUCCESS)
    sim.state.wounds = sim.state.max_hp // 2
    healed = []
    for turn in range(4):
        done = move(armed(sim, "guard"), move="guard", **({"skill": "deep_bark"} if turn == 0 else {}))
        healed.append(sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "heal"))
    assert all(healed[:3]) and healed[3] == 0


def test_bristle_answers_two_turns(force: Any) -> None:
    sim = pair("bristle")
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="bristle")
    assert (taken(done), taken(done, "f2")) == (2, 2)
    assert taken(move(armed(sim), move="guard")) == 2
    assert taken(move(armed(sim), move="guard")) == 0


def test_change_arms_turns_between_long_and_heavy(force: Any) -> None:
    sim = stood("change_arms")
    force(Outcome.SUCCESS)
    move(sim, move="guard", skill="change_arms")
    assert stance(sim) == "Long" and [n for _, n in terms(sim, "defence")] == [20]
    move(armed(sim), move="guard", skill="change_arms")
    assert stance(sim) == "Heavy" and [n for _, n in terms(sim, "attack")] == [20]
    assert terms(sim, "defence") == [] and "guard" in no_move(armed(sim), move="guard")
    move(armed(sim), move="guard", skill="change_arms")  # Turning back is the one guard it allows.
    assert stance(sim) == "Long"


def test_hanging_knives_are_thrown_and_the_foe_bleeds(force: Any) -> None:
    sim = stood("hanging_knife", "send_them_all")
    force(Outcome.SUCCESS)
    held = [counts(sim)["blade"]]
    for _ in range(3):
        sim.state.wounds = 0
        move(armed(sim), move="guard", skill="hanging_knife")
        held.append(counts(sim)["blade"])
    assert held == [1, 2, 3, 3]
    done = move(armed(sim), move="attack", target="f1", skill="send_them_all")
    thrown = [p["hits"] for p in of(done["events"], "foe_hit") if p.get("source") != "bleeding"]
    assert sum(thrown) >= 4 and counts(sim).get("blade", 0) == 0
    assert marks(done) == [("f1", "bleeding", 1)]
    assert replay(sim.events).model_dump()["skills"] == sim.state.model_dump()["skills"]


@pytest.mark.parametrize("skill", ["jumping_spark", "heavy_feet"])
def test_a_hold_never_locks_a_foe_for_good(force: Any, skill: str) -> None:
    """Cast every time it is ready, with nothing else done well, blows still land between."""
    sim = pair(skill)
    assert sim.state.fight is not None
    hurt = []
    for _ in range(12):
        sim.state.wounds = sim.state.mana_spent = sim.state.stamina_spent = 0
        for foe in armed(sim).state.fight.foes:
            foe.hits_left = 30
        ready = not sim.state.cooldowns.get(skill)
        force(Outcome.SUCCESS if ready else Outcome.FAILURE)
        done = move(sim, move="attack", target="f1", **({"skill": skill} if ready else {}))
        hurt.append(damage(done["events"]) > 0)
    assert hurt.count(True) >= 3, hurt


@pytest.mark.parametrize(
    ("purpose", "skill"),
    [("endure", "turn_the_weather"), ("endure", "set_a_table"), ("scout", "open_the_seam"),
     ("speak", "true_ring"), ("speak", "ask_the_oldest_tree"), ("speak", "what_the_ashes_saw"),
     ("speak", "surface_thoughts"), ("speak", "catchy_tune"), ("pass", "everyone_listen")],
)  # fmt: skip
def test_the_outside_skills_of_a_batch_leave_their_spell(force: Any, purpose: str, skill: str) -> None:
    sim = character(skill, rules=CANON)
    force(Outcome.SUCCESS)
    do(sim, "cast", skill=skill, purpose=purpose, target="hunger", stat="resolve", challenge_tier=1)
    assert sim.state.lasting[purpose].skill == skill
    if purpose == "endure":
        why = no(sim, "apply_effect", kind="damage", reason="the road", source="hazard:hunger")
        assert "from hurting the character" in why


# J2: Flame, Mind and Song (S4) ------------------------------------------------------------------------------


def blows(done: dict[str, Any], foe: str = "f1") -> int:
    """The hits the move dealt, without what burning takes at the exchange's end."""
    found = of(done["events"], "foe_hit")
    return sum(p["hits"] for p in found if p["foe"] == foe and p.get("source") != "burning")


@pytest.mark.parametrize(
    ("skill", "before", "hits", "put_on"),
    [
        ("tinderline", None, 1, [("f1", "burning", 2), ("f2", "burning", 2)]),
        ("last_match", None, 1, []),
        ("last_match", "burning", 3, []),
        ("vent", None, 1, [("f1", "burning", 1)]),
        ("glowing_hilt", None, 1, [("f1", "disarmed", 2)]),
        (
            "slagged_plate",
            None,
            2,
            [("f1", "sundered", effects.FIGHT), ("f1", "burning", 1)],
        ),  # An Uncommon Strike's 2.
        ("wrong_friend", None, 1, [("f1", "confused", 2)]),
        ("idle_hands", None, 1, [("f1", "disarmed", 3), ("f2", "disarmed", 3)]),
        ("wake_screaming", None, 1, []),
        ("bring_it_home", None, 1, []),
        ("hush_now", None, 1, [("f1", "lulled", 3)]),
        ("everybody_down", None, 1, [("f1", "lulled", 3), ("f2", "lulled", 3)]),
        ("strike_the_bell", None, 1, [("f1", "shaken", 3)]),
        ("right_note", None, 1, []),
        ("right_note", "shaken", 2, []),
    ],
)
def test_flame_mind_and_song_skills(
    force: Any, skill: str, before: str | None, hits: int, put_on: list[tuple[str, str, int]]
) -> None:
    """What each attack does on a clean hit; the wards and the counts are below."""
    sim = pair(skill)
    if before:
        put(sim, before, 3)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill)
    assert blows(done) == hits
    row = next(s for s in DATA.skills if s.id == skill)
    reaches = row.form == "bolt" and row.rarity == "uncommon"
    assert blows(done, "f2") == int(reaches)  # As any Uncommon Bolt's.
    assert marks(done) == put_on
    assert sim.state.cooldowns.get(skill, 0) == row.cooldown


def test_the_waits_of_s4() -> None:
    mine = NEW["flame"] | NEW["mind"] | NEW["song"]
    assert {s.id: s.cooldown for s in DATA.skills if s.id in mine and s.cooldown} == {
        "last_match": 2, "idle_hands": 2, "three_of_me": 3, "hush_now": 2, "everybody_down": 3,
    }  # fmt: skip


def test_tinderline_catches_only_one_more_foe(force: Any) -> None:
    sim = fight(character("tinderline", rules=CANON), *["strike"] * 3, foes=(TITAN,) * 3)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="tinderline")
    assert marks(done) == [("f1", "burning", 2), ("f2", "burning", 2)]


def test_tinderline_costs_each_burning_foe_two_hits(force: Any) -> None:
    sim = pair("tinderline")
    force(Outcome.SUCCESS)
    done = [move(sim, move="attack", target="f1", skill="tinderline")]
    force(Outcome.FAILURE)
    done += [move(armed(sim), move="attack", target="f1") for _ in range(2)]
    assert [taken(d) - blows(d) for d in done] == [1, 1, 0]
    assert [taken(d, "f2") for d in done] == [1, 1, 0]


def test_a_count_of_s4_is_built_and_thrown(force: Any) -> None:
    for build, throw, count, held in (
        ("bank_the_fire", "vent", "heat", [1, 3, 3]),  # Two at a time.
        ("plant_a_doubt", "wake_screaming", "dread", [1, 2, 3]),
        ("pick_a_verse", "bring_it_home", "verse", [1, 2, 3]),
    ):
        assert counts(stood(build)) == {}  # Both skills held: only then does a fight start with one.
        sim = stood(build, throw)
        force(Outcome.SUCCESS)
        seen = [counts(sim)[count]]
        for _ in range(2):
            sim.state.wounds = 0
            move(armed(sim), move="guard", skill=build)
            seen.append(counts(sim)[count])
        assert seen == held
        assert sim.state.fight is not None
        sim.state.fight.foes[0].hits_left = 3
        done = move(armed(sim), move="attack", target="f1", skill=throw)
        assert blows(done) == 3
        assert of(sim.events, "count_changed")[-1]["to"] == held[-1] - 2  # It spends only what it needs.
        assert replay(sim.events).model_dump()["skills"] == sim.state.model_dump()["skills"]


def test_bank_the_fire_burns_whoever_strikes(force: Any) -> None:
    sim = pair("bank_the_fire")
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="bank_the_fire")
    assert counts(sim) == {"heat": 2}  # Two at once, from none.
    assert marks(done) == [("f1", "burning", 1), ("f2", "burning", 1)]


def test_pick_a_verse_helps_the_next_attack(force: Any) -> None:
    sim = pair("pick_a_verse")
    force(Outcome.SUCCESS)
    move(sim, move="guard", skill="pick_a_verse")
    assert sum(n for _, n in terms(sim, "attack")) == 10
    move(armed(sim), move="attack", target="f1")
    assert terms(sim, "attack") == []


def test_three_of_me_takes_every_blow_for_two_turns(force: Any) -> None:
    sim = pair("three_of_me")
    force(Outcome.FAILURE)
    hurt = [damage(move(sim, move="guard", skill="three_of_me")["events"])]
    hurt += [damage(move(armed(sim), move="attack", target="f1")["events"]) for _ in range(2)]
    assert hurt[:2] == [0, 0] and hurt[2] > 0


def test_crowded_room_confuses_whoever_strikes(force: Any) -> None:
    sim = pair("crowded_room")
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="crowded_room")
    assert marks(done) == [("f1", "confused", 2), ("f2", "confused", 2)]


def test_a_sleeper_wakes_when_it_is_hit(force: Any) -> None:
    sim = pair("everybody_down")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="everybody_down")
    assert damage(done["events"]) == 0  # Neither foe strikes.
    move(armed(sim), move="attack", target="f1")
    assert sim.state.fight is not None
    awake = [not f.conditions.get("lulled", 0) for f in sim.state.fight.foes]
    assert awake == [True, False]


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
    assert "pass (borrow_a_face, deep_pocket, everyone_listen)" in listed
    sim = character(rules=CANON)
    said = "pass (go by unseen, as someone else or with a thing hidden, and one roll to do it gets +15)"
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
    made = offers(sim, start)
    assert [len(set(options)) for options in made] == [3] * len(NEW)
    assert {a for a in NEW for options in made if set(options) <= set(ROWS[a])} == set(NEW)
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == []  # Once ever.
