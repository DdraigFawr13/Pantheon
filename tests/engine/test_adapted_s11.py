"""MF7.S11 (D-216, docs/specs/pathfinder.md): three plays for any mix of 2 or 3 affinities, each played for
every result, and what they need: each mark on a foe knows the skill that left it."""

from __future__ import annotations

import json
from typing import Any

import pytest

from pantheon.engine import affinity, limits, own, own_paths, talent_draw, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.own.adapted_s11 import left_on
from pantheon.engine.state import OWN, GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_terms
from pantheon.ui.cli import skill_cards, talent_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.world import adapted
from pantheon.world.schemas import Skill
from tests.engine import one_talent
from tests.engine.own.test_shadow import the
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, HOUND, character, fight, force, move, of
from tests.engine.test_own import awake, facing, struck
from tests.engine.test_play_types_outside import do, rest
from tests.engine.test_talent_moves_d197 import held, refused
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS, COST, BEST = Outcome.SUCCESS, Outcome.FAILURE, Outcome.SUCCESS_AT_COST, Outcome.TRIUMPH
MINE = next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s11")
ROWS = {s.id: s for s in DATA.skills}
SET: Skill = ROWS["set_them_off"]
SPARK, ROW = "moving_spark", "three_in_a_row"
THREE = (BRUTE, {**HOUND, "threat": "elite"}, {**HOUND, "threat": "elite"})


def mixed(sim: Simulation, *names: str) -> Simulation:
    """These affinities awake and the strongest, each a little weaker than the one before."""
    for n, name in enumerate(names):
        up = {"affinity": name, "value": 60 - n, "rank": 3, "reason": "test"}
        sim.emit("affinity_woke", up)
        sim.emit("affinity_value_changed", {**up, "tenths": 0, "day": sim.state.day, "grown": 0})
    return sim


def use(
    sim: Simulation, skill: str, target: str = "f1", intent: str = "strike", **more: Any
) -> dict[str, Any]:
    form = ROWS[skill].form
    how = {"bolt": "attack", "strike": "attack", "bind": "cast"}.get(str(form), "guard")
    aim = {} if how == "guard" else {"target": target}
    return move(armed(sim, intent), move=how, skill=skill, **aim, **more)


def by(sim: Simulation, foe: int = 0) -> dict[str, str]:
    return the(sim).foes[foe].left_by


def said(done: dict[str, Any]) -> str:
    return str(done["result"]["summary"])


def same(sim: Simulation) -> bool:
    """Its events, written out and read again, tell the same of every mark and turn."""
    events = [(t, json.loads(json.dumps(p))) for t, p in sim.events]
    again, now = GameState.model_validate_json(replay(events).model_dump_json()).fight, sim.state.fight
    if again is None or now is None:
        return again is now or again is not None  # A test may have set a foe's hits by hand.
    one, two = ([(f.conditions, f.own, f.left_by) for f in fight.foes] for fight in (again, now))
    return (one, again.left_by, again.used_affinities) == (two, now.left_by, now.used_affinities)


# Each mark knows its skill ----------------------------------------------------------------------------------


def test_d216_a_mark_knows_the_skill_that_left_it(force: Any) -> None:
    sim = facing("shear_the_rivets", "rime_dart")
    force(HIT)
    use(sim, "shear_the_rivets")
    assert by(sim) == {"sundered": "shear_the_rivets"}
    use(sim, "rime_dart")
    assert by(sim)["chilled"] == "rime_dart" and by(sim)["sundered"] == "shear_the_rivets"
    for _ in range(3):  # It goes as the mark does.
        move(armed(sim), move="guard")
    assert not by(sim) and not the(sim).foes[0].conditions


def test_d216_a_mark_that_an_order_brings_is_its_skills(force: Any) -> None:
    """Autumn comes ahead of the turn's own move, whose skill has no part in it."""
    sim = facing("four_seasons", "shear_the_rivets")
    force(HIT)
    move(armed(sim), move="guard", skill="four_seasons", choice="summer")
    done = move(armed(sim), move="attack", target="f1", skill="shear_the_rivets", choice="autumn")
    first = of(done["events"], "condition_applied")[0]
    assert (first["condition"], first["by"]) == ("sundered", "four_seasons")


def test_d216_the_last_skill_to_leave_a_mark_has_it(force: Any) -> None:
    sim = facing("shear_the_rivets", "slagged_plate")
    force(HIT)
    use(sim, "shear_the_rivets")
    use(sim, "slagged_plate")
    assert by(sim)["sundered"] == "slagged_plate"
    apply_condition(sim, the(sim).foes[0], "sundered", 5)  # What is no skill's doing takes it from nobody.
    assert by(sim)["sundered"] == "slagged_plate"


def test_d216_a_mark_no_skill_left_has_none(force: Any) -> None:
    sim = facing("shear_the_rivets")
    apply_condition(sim, the(sim).foes[0], "burning", 3)
    assert not by(sim)
    assert not left_on(sim.state, DATA, the(sim).foes[0]).marks
    force(HIT)
    move(armed(sim), move="attack", target="f1")
    assert not by(sim)


@pytest.mark.parametrize(
    ("skill", "mark"),
    [
        ("wickskin", "burning"),  # On who strikes; a stance does it each turn.
        ("backwash", "prone"),
    ],
)
def test_d216_a_guards_mark_is_its_skills(force: Any, skill: str, mark: str) -> None:
    sim = facing(skill)
    force(HIT)
    done = use(sim, skill)
    put = [p for p in of(done["events"], "condition_applied") if p["condition"] == mark]
    assert put and all(p["by"] == skill for p in put)
    if skill == "wickskin":
        later = move(armed(sim), move="guard")
        assert [p["by"] for p in of(later["events"], "condition_applied")] == [skill]


def test_d216_a_broken_shells_mark_is_its_skills(force: Any) -> None:
    sim = facing("rimecoat")
    force(HIT)
    use(sim, "rimecoat")
    for _ in range(8):
        if by(sim):
            break
        force(MISS)
        move(armed(sim), move="attack", target="f1")
    assert by(sim) == {"chilled": "rimecoat"}


@pytest.mark.parametrize("skill", ["break_the_ground", "tangled_ground"])
def test_d216_what_the_ground_leaves_is_the_skills_that_laid_it(force: Any, skill: str) -> None:
    sim = facing(skill)
    force(HIT)
    seen = of(use(sim, skill)["events"], "condition_applied")
    for _ in range(4):
        seen += of(move(armed(sim), move="guard")["events"], "condition_applied")
    assert seen and {p.get("by") for p in seen} == {skill}


def test_d216_a_joined_skills_late_mark_is_its_own(force: Any) -> None:
    """Wall of Roots holds who strikes at the turn's end, when no skill is in use any more."""
    sim = facing("wall_of_roots")
    force(HIT)
    use(sim, "wall_of_roots")
    assert set(by(sim).values()) == {"wall_of_roots"}
    assert left_on(sim.state, DATA, the(sim).foes[0]).affinities == {*ROWS["wall_of_roots"].affinities}


def test_d216_what_a_path_leaves_is_the_skills_that_hit(force: Any) -> None:
    sim = facing("deep_chill")
    force(HIT)
    use(sim, "deep_chill")
    left = left_on(sim.state, DATA, the(sim).foes[0])
    assert any(m.startswith("own:") for m in left.marks) and left.affinities == {"frost"}
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0])


def test_d216_class_characters_events_are_as_they_were(force: Any) -> None:
    sim = fight(character("frost_bolt"), "strike", foes=(BRUTE,))
    force(HIT)
    done = move(sim, move="attack", target="f1", skill="frost_bolt")
    assert of(done["events"], "condition_applied")
    assert all("by" not in p for _, p in done["events"])
    assert not by(sim)


def test_d216_a_fight_saved_before_the_slice_loads_and_goes_on(force: Any) -> None:
    """Its marks are no skill's: they stay, and count for nothing, until a skill leaves them again."""
    sim = mixed(facing("set_them_off", "shear_the_rivets", "rime_dart"), "iron", "frost")
    force(HIT)
    use(sim, "shear_the_rivets")
    old = [(t, {k: v for k, v in p.items() if k != "by"}) for t, p in sim.events]
    raw = replay(old).model_dump()
    for foe in raw["fight"]["foes"]:
        del foe["left_by"]
    del raw["fight"]["left_by"], raw["fight"]["used_affinities"]
    sim.state = GameState.model_validate(raw)
    assert the(sim).foes[0].conditions["sundered"] and not by(sim)
    assert "no foe has a mark" in refused(sim, move="attack", target="f1", skill="set_them_off")
    use(sim, "rime_dart")
    assert struck(use(sim, "set_them_off")) == 1


# Set Them Off -----------------------------------------------------------------------------------------------


def marked(*foes: dict[str, Any]) -> Simulation:
    """Sundered by an Iron skill and chilled by a Frost one, both on the first foe."""
    sim = facing("set_them_off", "shear_the_rivets", "rime_dart", "water_lash", foes=foes or (BRUTE,))
    mixed(sim, "iron", "frost", "tide")
    use(sim, "shear_the_rivets")
    use(sim, "rime_dart")
    return sim


def test_d216_set_them_off_is_a_play_for_a_mix() -> None:
    assert (SET.affinities, SET.mix, SET.rarity, SET.cost, SET.cooldown) == ((), 2, "uncommon", 16, 4)
    assert SET.affinity_only and not own_paths.no_hit(DATA, SET) and own_paths.needs_another(DATA, SET)


@pytest.mark.parametrize("outcome", [HIT, BEST])
def test_d216_set_them_off_costs_a_hit_for_each_affinity(force: Any, outcome: Outcome) -> None:
    force(HIT)
    sim = marked()
    force(outcome)
    done = use(sim, "set_them_off")
    usual = 2 if outcome is BEST else 1  # An attack skill's own.
    assert struck(done) == usual + 2 and "Frost, Iron" in said(done)
    assert not the(sim).foes[0].conditions and not by(sim)
    assert "Set Them Off" in " ".join(ledger_lines(done["events"], DATA))
    assert same(sim)
    use(sim, "shear_the_rivets")
    assert "cooling down" in refused(sim, move="attack", target="f1", skill="set_them_off")


@pytest.mark.parametrize("outcome", [COST, MISS])
def test_d216_set_them_off_that_goes_wrong_leaves_the_marks(force: Any, outcome: Outcome) -> None:
    force(HIT)
    sim = marked()
    apply_condition(sim, the(sim).foes[0], "sundered", 5)
    force(outcome)
    done = use(sim, "set_them_off")
    assert struck(done) == (outcome is COST) and by(sim)["sundered"] == "shear_the_rivets"


def test_d216_set_them_off_reaches_every_foe_and_stops_at_three(force: Any) -> None:
    force(HIT)
    sim = marked(*THREE)
    one, two, three = the(sim).foes
    with sim.done_by("ember_brand"):
        apply_condition(sim, one, "burning", 3)
        apply_condition(sim, two, "burning", 3)
    with sim.done_by("something_behind_you"):
        apply_condition(sim, one, "frightened", 3)
    assert len(left_on(sim.state, DATA, one).affinities) == 4
    done = use(sim, "set_them_off", target="f3")  # Whichever is aimed at.
    assert (struck(done, "f1"), struck(done, "f2"), struck(done, "f3")) == (
        1 + 3,
        1,
        1,
    )  # The attack does 1 to f3 and, as an Uncommon one, to one other
    assert not one.conditions and not two.conditions and not three.conditions


def test_d216_set_them_off_counts_affinities_not_marks(force: Any) -> None:
    sim = mixed(facing("set_them_off", "slagged_plate"), "flame", "frost")
    force(HIT)
    use(sim, "slagged_plate")
    with sim.done_by("ember_brand"):
        apply_condition(sim, the(sim).foes[0], "burning", 3)
    assert set(by(sim)) >= {"sundered", "burning"}
    assert struck(use(sim, "set_them_off")) == 1 + 1 + 1  # Its soft metal costs it 1 more (MF16.S11b).


def test_d216_set_them_off_leaves_what_no_skill_put_there(force: Any) -> None:
    force(HIT)
    sim = marked()
    foe = the(sim).foes[0]
    apply_condition(sim, foe, "frightened", 5)
    assert struck(use(sim, "set_them_off")) == 1 + 2
    assert set(foe.conditions) == {"frightened"}


def test_d216_a_joined_skills_mark_counts_as_both(force: Any) -> None:
    sim = mixed(facing("set_them_off", "molten_blade"), "flame", "iron")
    force(HIT)
    use(sim, "molten_blade")
    assert struck(use(sim, "set_them_off")) == 1 + 2


def test_d216_set_them_off_takes_a_paths_number_too(force: Any) -> None:
    sim = mixed(facing("set_them_off", "deep_chill"), "frost", "flame")
    force(HIT)
    use(sim, "deep_chill")
    foe = the(sim).foes[0]
    assert own.foe_marks(sim.state, DATA, foe)
    assert struck(use(sim, "set_them_off")) == 1 + 1
    assert not own.foe_marks(sim.state, DATA, foe) and not by(sim)


@pytest.mark.parametrize("left", [1, 3])  # The attack's own hit does it, or the marks do.
def test_d216_set_them_off_can_win_the_fight(force: Any, left: int) -> None:
    force(HIT)
    sim = marked()
    the(sim).foes[0].hits_left = left
    use(sim, "set_them_off")
    assert sim.state.fight is None


def test_d216_set_them_off_is_refused_with_nothing_to_set_off(force: Any) -> None:
    sim = mixed(facing("set_them_off", "shear_the_rivets"), "iron", "frost")
    before = sim.state.mana
    apply_condition(sim, the(sim).foes[0], "burning", 3)
    assert "no foe has a mark" in refused(sim, move="attack", target="f1", skill="set_them_off")
    assert sim.state.mana == before


def test_d216_a_full_rest_offers_set_them_off_to_whoever_has_two_affinities() -> None:
    sim, basics = awake(), DATA.basic_ids()
    mixed(sim, "iron", "frost")
    for skill in [s for s in sim.state.skills if s not in basics]:
        del sim.state.skills[skill]
    sim.emit("skill_gained", {"skill": "shear_the_rivets", "rank": 1, "rarity": "common"})
    sim.emit("skill_gained", {"skill": "cold_shell", "rank": 1, "rarity": "common"})  # It leaves no mark.
    assert SET not in own_paths.joinable(sim.state, DATA)
    sim.emit("skill_gained", {"skill": "rime_dart", "rank": 1, "rarity": "common"})
    assert SET in own_paths.joinable(sim.state, DATA)
    seen: set[str] = set()
    for _ in range(12):
        sim.state.skill_offers.clear()
        begun = len(sim.events)
        rest(sim)
        seen |= {i for t, p in sim.events[begun:] if t == "skill_offered" for i in p["options"]}
    assert SET.id in seen
    assert "full rest" in str(affinity.closed_to(sim.state, DATA, SET))
    assert "affinity rules" in str(affinity.closed_to(character().state, DATA, SET))


def test_d216_set_them_off_opens_a_way_outside_a_fight(force: Any) -> None:
    """As any attack skill does, with no mark needed."""
    force(HIT)
    sim = mixed(awake("set_them_off"), "iron", "frost")
    done = do(sim, "cast", skill="set_them_off", purpose="open", target="the door", stat="intellect",
              difficulty="hard", challenge_tier=1)  # fmt: skip
    assert done["result"]["outcome"] == "success"


def test_d216_no_skill_breaks_when_its_marks_are_set_off(force: Any) -> None:
    """Every skill of a fight that leaves a mark, followed by Set Them Off, then two more turns."""
    force(HIT)
    tried = 0
    for skill in DATA.skills_on(True):
        rule = DATA.form_rule(skill.form)
        if rule is None or rule.move == "none" or skill.pool is None or skill.cut or skill.classes:
            continue
        if not skill.affinities or own.joined.rule_of(skill).choices(skill):
            continue
        sim = mixed(facing(skill.id, "set_them_off", foes=THREE), *skill.affinities)
        path = own_paths.path_of(DATA, skill)
        if path is not None:
            sim.state.own_carried = [path.id]
        try:
            use(sim, skill.id)
        except AssertionError:
            continue  # It needs something else first.
        if sim.state.fight is None or not any(
            left_on(sim.state, DATA, f).affinities for f in the(sim).reachable
        ):
            continue
        had = {(f.id, m) for f in the(sim).reachable for m in left_on(sim.state, DATA, f).marks}
        done = use(sim, "set_them_off")
        tried += 1
        ended = {(e["foe"], e["condition"]) for e in of(done["events"], "condition_ended")}
        ended |= {
            (e["foe"], OWN + e["key"])
            for e in of(done["events"], "own_changed")
            if "foe" in e and not e["to"]
        }
        up = {f.id for f in (sim.state.fight.foes if sim.state.fight else ()) if f.hits_left}
        assert {(f, m) for f, m in had if f in up} <= ended, (
            skill.id
        )  # Some come back: a ball of water that still has turns to go.
        for _ in range(2):
            if sim.state.fight is not None:
                move(armed(sim), move="guard")
        assert same(sim), skill.id
    assert tried > 80  # 86 when this was written.


# Moving Spark -----------------------------------------------------------------------------------------------

WAITS = ("t2_hexer_dusk_chains", "hoarfrost_grip")  # Shadow and Frost, each with a wait of 2 turns.


def sparked(*names: str) -> Simulation:
    return fight(mixed(held(SPARK, *WAITS), *names), "guard", "guard", foes=(BRUTE, BRUTE))


def only(sim: Simulation, *names: str) -> Simulation:
    """No other affinity than these, the first the strongest."""
    for name in [a for a in sim.state.affinities if a not in names]:
        for held_by in (sim.state.affinities, sim.state.affinity_values):
            held_by.pop(name, None)
    return sim


def test_d216_moving_spark_skips_a_wait_and_moves_on(force: Any) -> None:
    sim = only(sparked("shadow", "frost"), "shadow", "frost")
    force(HIT)
    snare = {"move": "cast", "target": "f1", "skill": "t2_hexer_dusk_chains"}
    assert "still waiting" in refused(sim, **snare, talent=True)
    move(sim, **snare)
    assert "cooling down" in refused(sim, **snare)
    done = move(sim, **{**snare, "target": "f2"}, talent=True)
    assert of(done["events"], "condition_applied") and "the spark goes to Frost" in said(done)
    assert "The spark is in Frost" in str(one_talent.summary(sim.state, DATA))
    assert "the spark is in Frost now" in " ".join(ledger_lines(done["events"], DATA))
    assert "sits in Frost" in refused(sim, **snare, talent=True)
    grip = {"move": "cast", "target": "f1", "skill": "hoarfrost_grip"}
    move(sim, **grip)
    move(sim, **grip, talent=True)
    assert sim.state.skill_notes[SPARK]["at"] == "shadow"
    move(armed(sim, "guard"), **snare)
    move(armed(sim, "guard"), **snare, talent=True)
    assert "spent for this fight" in refused(sim, **grip, talent=True)  # Three times.


def test_d216_with_three_affinities_the_player_says_where_it_goes(force: Any) -> None:
    sim = only(sparked("shadow", "frost", "flame"), "shadow", "frost", "flame")
    force(HIT)
    snare = {"move": "cast", "target": "f1", "skill": "t2_hexer_dusk_chains", "talent": True}
    move(sim, **{**snare, "talent": False})
    why = refused(sim, **snare)
    assert "where the spark goes next" in why and "frost" in why and "flame" in why and "shadow" not in why
    assert "where the spark goes next" in refused(sim, **snare, talent_affinity="shadow")
    move(sim, **snare, talent_affinity="Flame")
    assert sim.state.skill_notes[SPARK]["at"] == "flame"


def test_d216_the_spark_is_in_either_side_of_a_joined_skill(force: Any) -> None:
    sim = only(mixed(held(SPARK, "burning_gale"), "wind", "flame"), "wind", "flame")
    fight(sim, "guard", "guard", foes=(BRUTE, BRUTE))
    the(sim).foes[0].hits_left = 9
    force(HIT)
    gale = {"move": "attack", "target": "f1", "skill": "burning_gale"}
    move(sim, **gale)
    move(sim, **gale, talent=True)
    move(sim, **gale, talent=True)
    assert sim.state.skill_notes[SPARK]["at"] == "wind"


def test_d216_the_spark_does_not_give_back_a_skill_that_is_used_up(force: Any) -> None:
    row = ROWS["dream_pollen"]
    sim = only(mixed(held(SPARK, row.id), "growth", "mind"), "growth", "mind")
    fight(sim, "guard", "guard", foes=(BRUTE, BRUTE))
    limits.use(sim, row, "f1")
    sim.state.cooldowns[row.id] = 2
    rule = DATA.form_rule(row.form)
    assert rule is not None
    why = refused(sim, move=rule.move, target="f1", skill=row.id, talent=True)
    assert "once" in why or "already" in why


# Three in a Row ---------------------------------------------------------------------------------------------

FIRST = ("ember_brand", "frostbite_cut", "tempered_edge")  # Flame, Frost, Iron.


def rowed(*more: str) -> Simulation:
    sim = fight(held(ROW, *FIRST, *more), "strike", foes=(BRUTE,))
    the(sim).foes[0].hits_left = 20
    return sim


def test_d216_the_third_of_three_affinities_gets_its_best_result(force: Any) -> None:
    sim = rowed()
    force(MISS)  # It does not matter what comes of the first two, and the third would fail too.
    for skill in FIRST[:2]:
        assert use(sim, skill)["result"]["outcome"] == "failure"
    assert "In the row: Flame, then Frost" in str(one_talent.summary(sim.state, DATA))
    third = {"stat": "vigor", "move": "attack", "target": "f1", "skill": FIRST[2]}
    terms = check_terms(sim.state, DATA, third)
    assert terms.odds.outcome is BEST and "third affinity" in terms.sure
    done = use(sim, FIRST[2])
    assert (done["result"]["outcome"], done["result"]["check_id"]) == ("triumph", None)
    assert not of(done["events"], "check_resolved")
    assert "the third gets its best result" in " ".join(ledger_lines(done["events"], DATA))
    for skill in FIRST:  # Once a fight.
        assert use(sim, skill)["result"]["outcome"] == "failure"
    assert "Spent for this fight" in str(one_talent.summary(sim.state, DATA))
    assert same(sim)


@pytest.mark.parametrize(
    "turns",
    [
        ("ember_brand", "frostbite_cut", "ember_brand"),  # Twice the same.
        ("ember_brand", None, "frostbite_cut", "tempered_edge"),  # A turn with none.
        ("ember_brand", "cinder_shot", "frostbite_cut"),
    ],
)
def test_d216_a_row_that_is_broken_gives_nothing(force: Any, turns: tuple[str | None, ...]) -> None:
    sim = rowed("cinder_shot")
    force(MISS)
    for skill in turns:
        done = use(sim, skill) if skill else move(armed(sim), move="guard")
        assert done["result"]["outcome"] == "failure"


def test_d216_the_row_slides_on(force: Any) -> None:
    sim = rowed()
    force(MISS)
    for skill in ("ember_brand", "ember_brand", "frostbite_cut"):
        assert use(sim, skill)["result"]["outcome"] == "failure"
    assert use(sim, "tempered_edge")["result"]["outcome"] == "triumph"


def test_d216_a_joined_skill_is_either_one_in_a_row(force: Any) -> None:
    sim = rowed("molten_blade")  # Iron and Flame.
    force(MISS)
    use(sim, "ember_brand")
    use(sim, "molten_blade")  # So it counts as Iron.
    assert use(sim, "frostbite_cut")["result"]["outcome"] == "triumph"
    other = rowed("molten_blade")
    use(other, "ember_brand")
    use(other, "tempered_edge")
    assert use(other, "molten_blade")["result"]["outcome"] == "failure"  # Both are in the row already.


def test_d216_a_guard_and_a_hold_count_too(force: Any) -> None:
    sim = rowed("ember_mantle", "t2_hexer_dusk_chains")
    force(MISS)
    use(sim, "ember_mantle")
    use(sim, "frostbite_cut")
    done = use(sim, "t2_hexer_dusk_chains")
    assert done["result"]["outcome"] == "triumph" and by(sim).get("held") == "t2_hexer_dusk_chains"


def test_d216_a_long_spell_counts_in_the_turn_it_is_finished(force: Any) -> None:
    long = next(s for s in DATA.skills if s.long and s.affinity == "frost" and s.form == "bolt")
    sim = rowed(long.id)
    sim.state.own_carried = [p.id for p in [own_paths.path_of(DATA, long)] if p is not None]
    force(MISS)
    spell = {"move": "attack", "target": "f1", "skill": long.id}
    use(sim, "ember_brand")
    move(armed(sim, "guard"), **spell, long="begin")
    assert not the(sim).used_affinities.get(2)
    move(armed(sim, "guard"), **spell, long="finish")
    assert the(sim).used_affinities[3] == ["frost"]


# Who is offered them ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(("talent", "mix"), [(SPARK, 2), (ROW, 3)])
def test_d216_a_mix_talent_is_offered_only_to_who_has_the_mix(talent: str, mix: int) -> None:
    names = ("frost", "shadow", "flame")
    sim = made()
    mixed(sim, *names)
    for skill in (*WAITS, "ember_brand"):
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    for n in (3, 2, 1):  # One less each time.
        only(sim, *names[:n])
        assert (talent in {t.id for t in talent_draw.eligible(sim.state, DATA)}) == (n >= mix), n
    assert talent not in {t.id for t in talent_draw.eligible(character("frost_bolt").state, DATA)}


def test_d216_the_row_is_not_offered_without_a_skill_of_each() -> None:
    sim = only(mixed(made(), "frost", "shadow", "flame"), "frost", "shadow", "flame")
    sim.state.skill_offers.clear()
    for skill in list(sim.state.skills):
        del sim.state.skills[skill]
    sim.emit("skill_gained", {"skill": "frostbite_cut", "rank": 1, "rarity": "common"})
    drawn = {t.id for t in talent_draw.eligible(sim.state, DATA)}
    assert ROW not in drawn and SPARK not in drawn  # Nothing it holds has a wait.


# The cards --------------------------------------------------------------------------------------------------


def test_d216_each_play_has_a_card_in_plain_words() -> None:
    sim = mixed(awake("set_them_off"), "iron", "frost")
    card = skill_cards.skill_card(sim.state, DATA, SET.id)
    assert card is not None
    check_text(card, sim.state)
    assert [name for name, _ in card["facts"] if name == "Needs"] == ["Needs"]
    for talent in (SPARK, ROW):
        state = held(talent).state
        row = DATA.talent_of(talent)
        assert row is not None and talents.rule(row.kind, dict(row.params))
        check_text(talent_cards.talent_card(state, DATA, row), state)


def test_d216_the_slice_has_three_plays() -> None:
    assert {s["id"] for s in MINE.skills} == {SET.id}
    assert {t["id"] for t in MINE.talents} == {SPARK, ROW}
