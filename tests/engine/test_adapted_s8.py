"""MF7.S8 (D-216, docs/specs/pathfinder.md): fourteen Rares, Flame to Beast, and a choice after the roll."""

import shutil
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, answers, own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import adapted_s8 as s8
from pantheon.engine.own import joined
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import sheet_words, skill_words
from pantheon.world import adapted
from pantheon.world.loader import load_data
from tests.engine.own.test_shadow import the
from tests.engine.test_magic import DATA, character, damage, fight, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import do, no
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

ALL = (Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE)
CLEAN, HIT, MISS = ALL[:2], Outcome.SUCCESS, Outcome.FAILURE
TOUGH = {**BRUTE, "threat": "standard"}
PAIR, THREE = (TOUGH, TOUGH), (TOUGH, TOUGH, TOUGH)


def tough(*skills: str, foes: tuple[dict[str, Any], ...] = (TOUGH,), hits: int = 9) -> Simulation:
    """A fight that lasts, against foes that all have `hits` left and mean to strike."""
    sim = facing(*skills, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = hits
    return armed(sim)


def blows(sim: Simulation) -> list[int]:
    armed(sim)
    return [blow_percent(sim.state, DATA, f) for f in the(sim).standing]


def cast(sim: Simulation, skill: str, **more: Any) -> dict[str, Any]:
    """A ward of its own, or with no skill a plain guard."""
    sim.state.wounds = 0
    return move(armed(sim), move="guard", **({"skill": skill} if skill else {}), **more)


def guard(sim: Simulation, **more: Any) -> dict[str, Any]:
    return cast(sim, "", **more)


def swing(sim: Simulation, target: str = "f1", **more: Any) -> dict[str, Any]:
    sim.state.wounds = 0
    return move(armed(sim), move="attack", target=target, **more)


def landed(done: dict[str, Any]) -> int:
    """How many plain attacks the turn's damage is, next to one foe's on the same roll of a guard."""
    return round(damage(done["events"]) / damage(guard(tough())["events"]))


def left(sim: Simulation) -> list[int]:
    return [f.hits_left for f in the(sim).foes]


def use(sim: Simulation, skill: str, target: str) -> dict[str, Any]:
    return do(sim, "cast", skill=skill, purpose="use", target=target, stat="resolve", challenge_tier=1)


def dice(sim: Simulation, monkeypatch: pytest.MonkeyPatch, *rolls: int) -> None:
    """What the next rolls of chance on the world's stream give; the last one repeats."""
    queue, real = list(rolls), type(sim.rng).roll

    def roll(self: Any, stream: str, sides: int) -> int:
        if stream != "world":
            return real(self, stream, sides)
        return queue.pop(0) if len(queue) > 1 else queue[0]

    monkeypatch.setattr(type(sim.rng), "roll", roll)


# All of them ------------------------------------------------------------------------------------------------


def mine() -> Any:
    return next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s8")


def test_the_slice_adds_fourteen_rares_for_thirteen_old_ones() -> None:
    assert {s["id"] for s in mine().skills} == set(s8.RULES) and len(s8.RULES) == 14
    assert {s["rarity"] for s in mine().skills} == {"rare"} and not mine().changes
    news = [s.new for s in mine().swaps]
    assert len(news) == len(set(news)) == 13 and set(s8.RULES) - set(news) == {"pull_them_under"}


@pytest.mark.parametrize("skill", sorted(s8.RULES))
def test_who_may_learn_them(skill: str) -> None:
    row = next(s for s in DATA.skills if s.id == skill)
    assert row.affinity is not None
    sim = awake()
    if row.affinity not in sim.state.affinities:
        sim.emit("affinity_woke", {"affinity": row.affinity, "value": 13, "rank": 1, "reason": "test"})
    sim.state.affinity_values[row.affinity] = 49
    assert affinity.learn_refusal(sim.state, DATA, row, row.rarity) is not None
    sim.state.affinity_values[row.affinity] = 50  # What a Rare needs.
    assert affinity.learn_refusal(sim.state, DATA, row, row.rarity) is None
    of_a_class = character("cinder_shot", rules=CANON).state
    assert affinity.closed_to(of_a_class, DATA, row) == f"{row.name} is only for the affinity rules"


@pytest.mark.parametrize("skill", sorted(s8.RULES))
def test_their_words_are_plain(skill: str) -> None:
    sim = awake(skill)
    row = next(s for s in DATA.skills if s.id == skill)
    effect = DATA.effect_of(row.effects[0])
    assert effect is not None and str(effect.params["says"]) in skill_words(sim.state, DATA, skill)
    assert row.fx in sheet_words(sim.state, DATA, row) and "—" not in row.fx


def test_each_swap_can_be_switched_off(tmp_path: Path) -> None:
    swaps = {s.old: s.new for s in mine().swaps}
    closed = set(DATA.adapted.closed)
    assert closed >= swaps.keys() and not closed & set(swaps.values())
    folder = shutil.copytree(WORLD / "data", tmp_path / "data")
    page = folder / "adapted" / "s8.yaml"
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace(", why: ", ', "on": false, why: '), encoding="utf-8")
    off = set(load_data(folder).adapted.closed)
    assert off == closed - swaps.keys() | set(swaps.values())


def test_a_holder_of_a_replaced_skill_keeps_it() -> None:
    sim = awake("t2_skinchanger_wear_its_face")
    row = next(s for s in DATA.skills if s.id == "t2_skinchanger_wear_its_face")
    assert row.fx in sheet_words(sim.state, DATA, row)
    swing(fight(sim, "strike", foes=(BRUTE,)), skill=row.id)


def test_what_they_leave_on_a_foe_and_the_fight_is_told(force: Any) -> None:
    force(HIT)
    marks = {
        "take_the_air": {"can't breathe": 2},
        "turn_to_stone": {"turning to stone, can't run": 2},
        "pull_them_under": {"under water, out of reach": 2},
    }
    for skill, mark in marks.items():
        sim = tough(skill)
        attack(sim, skill)
        assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == mark
    chips = {
        "arm_the_room": ({}, "Arm the Room: 0 weapons up"),
        "whiteout": ({}, "Whiteout: 2 turns"),
        "wake_the_trees": ({"choice": "guard"}, "Wake the Trees: 2 turns; choose what they do"),
    }
    for skill, (more, chip) in chips.items():
        sim = tough(skill, foes=PAIR)
        cast(sim, skill, **more)
        assert chip in str(own.chips(sim.state, DATA))


# Breathe Fire, and the choice after the roll ----------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_breathe_fire_asks_only_once_the_roll_is_clean(force: Any, outcome: Outcome) -> None:
    sim = tough("breathe_fire", foes=THREE)
    turn, mana = the(sim).exchange, sim.state.mana
    force(outcome)
    done = attack(sim, "breathe_fire")
    assert sim.state.mana < mana  # It is paid for with the roll.
    if outcome not in CLEAN:
        assert "choose" not in done["result"] and the(sim).exchange == turn + 1
        assert left(sim) == [9 - struck(done), 9, 9]
        return
    assert done["result"]["choose"] == ["one", "every"] and left(sim) == [9, 9, 9]
    assert the(sim).exchange == turn and not damage(done["events"])


@pytest.mark.parametrize(("outcome", "hits"), [(Outcome.TRIUMPH, 2), (HIT, 1)])
def test_the_answer_goes_on_with_the_same_roll(force: Any, outcome: Outcome, hits: int) -> None:
    for choice, after in {"one": [9 - hits - 2, 9, 9], "every": [9 - hits, 8, 8]}.items():
        sim = tough("breathe_fire", foes=THREE)
        force(outcome)
        attack(sim, "breathe_fire")
        mana, turn = sim.state.mana, the(sim).exchange
        force(MISS)  # Nothing is rolled for the answer.
        done = move(sim, move="attack", skill="breathe_fire", target="f1", choice=choice)
        burnt = sum(f.conditions.get("burning", 0) > 0 for f in the(sim).foes)
        assert done["result"]["outcome"] == outcome.value and sim.state.mana >= mana
        assert the(sim).exchange == turn + 1 and answers.asked(sim.state) is None
        burns = [1, 1, 1] if choice == "every" else [0, 0, 0]  # The turn's end burns those on fire once.
        assert left(sim) == [n - b for n, b in zip(after, burns, strict=True)]
        assert burnt == (3 if choice == "every" else 0)


def test_nothing_else_may_be_done_before_the_answer(force: Any) -> None:
    sim = tough("breathe_fire", foes=PAIR)
    force(HIT)
    attack(sim, "breathe_fire")
    wait = "Breathe Fire has been rolled and waits for the player's choice"
    for args in (
        {"move": "guard"},
        {"move": "attack", "target": "f1"},
        {"move": "attack", "target": "f1", "skill": "breathe_fire"},
        {"move": "attack", "target": "f1", "skill": "breathe_fire", "choice": "two"},
        {"move": "attack", "target": "f2", "skill": "breathe_fire", "choice": "one"},
        {"move": "attack", "target": "f1", "skill": "breathe_fire", "choice": "one", "talent": True},
    ):
        assert wait in no(sim, "fight_move", stat="intellect", **args), args


def test_a_choice_that_waits_is_kept_by_a_save(force: Any) -> None:
    sim = tough("breathe_fire")
    force(HIT)
    attack(sim, "breathe_fire")
    again = GameState.model_validate_json(sim.state.model_dump_json())
    assert answers.asked(again) == answers.asked(sim.state) != None  # noqa: E711
    assert answers.asked(replay(sim.events)) == answers.asked(sim.state)


# Body of Fire -----------------------------------------------------------------------------------------------


def test_body_of_fire_burns_who_attacks_and_who_is_hit(force: Any) -> None:
    sim = tough("body_of_fire", foes=THREE)
    force(HIT)
    done = cast(sim, "body_of_fire")
    assert [e["foe"] for e in of(done["events"], "condition_applied")] == ["f1", "f2", "f3"]
    the(sim).foes[1].intent = the(sim).foes[2].intent = "guard"
    for foe in the(sim).foes:
        foe.conditions.clear()
    done = move(sim, move="attack", target="f2")
    assert "f2" in {e["foe"] for e in of(done["events"], "condition_applied")}


def test_body_of_fire_bars_guards_and_healing_for_its_turns(force: Any) -> None:
    sim = tough("body_of_fire")
    force(HIT)
    cast(sim, "body_of_fire")
    sim.state.wounds = 5
    assert sim.state.healing_barred and sim.state.mendable == 0
    for _ in range(2):
        assert "can't guard while you are fire" in no(armed(sim), "fight_move", move="guard", stat="vigor")
        swing(sim)
    assert not sim.state.healing_barred
    guard(sim)


def test_body_of_fire_frees_you_outside_a_fight() -> None:
    sim = awake("body_of_fire")
    assert "No hand, rope, chain or cage" in str(use(sim, "body_of_fire", "the ropes")["result"])


# Whiteout ---------------------------------------------------------------------------------------------------


def test_whiteout_sends_attacks_at_other_foes(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough("whiteout", foes=THREE)
    force(MISS)
    dice(sim, monkeypatch, 1, 2, 3)  # The first at the character, the others at another foe.
    done = cast(sim, "whiteout")
    assert [e["foe"] for e in of(done["events"], "blow_strayed")] == ["f2", "f3"]
    assert sum(left(sim)) == 25  # A hit each.


def test_whiteout_makes_a_foe_alone_miss_half_the_time(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough("whiteout")
    force(MISS)
    dice(sim, monkeypatch, 2)
    assert not damage(cast(sim, "whiteout")["events"]) and left(sim) == [9]
    dice(sim, monkeypatch, 1)
    assert damage(guard(sim)["events"])


def test_whiteout_sends_your_attack_astray_while_it_lasts(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    sim = tough("whiteout", foes=PAIR)
    force(HIT)
    dice(sim, monkeypatch, 1)
    cast(sim, "whiteout")
    dice(sim, monkeypatch, 2, 1)
    for turn in range(3):
        was = left(sim)
        dice(sim, monkeypatch, 2, 1)
        swing(sim, "f1")
        hit = [w - n for w, n in zip(was, left(sim), strict=True)]
        assert hit == ([0, 1] if turn < 2 else [1, 0])


# Pull Them Under --------------------------------------------------------------------------------------------


def test_pull_them_under_takes_one_more_each_turn(force: Any) -> None:
    sim = tough("pull_them_under", foes=THREE)
    force(HIT)
    done = attack(sim, "pull_them_under")
    assert not struck(done) and [f.under for f in the(sim).foes].count(True) == 2
    under = next(f for f in the(sim).foes if f.under)
    assert blow_percent(sim.state, DATA, under) == 0 and under not in the(sim).reachable
    no(armed(sim), "fight_move", move="attack", target=under.id, stat="vigor")
    guard(sim)
    assert all(f.under for f in the(sim).foes)
    done = guard(sim)
    assert not damage(done["events"])
    assert left(sim) == [7, 7, 7] and not any(f.under for f in the(sim).foes)


def test_pull_them_under_needs_a_clean_roll(force: Any) -> None:
    sim = tough("pull_them_under", foes=PAIR)
    force(MISS)
    attack(sim, "pull_them_under")
    assert not any(f.under for f in the(sim).foes)


# Ride the Lightning -----------------------------------------------------------------------------------------


def test_ride_the_lightning_hits_every_open_foe_with_no_roll(force: Any) -> None:
    sim = tough("ride_the_lightning", foes=THREE)
    the(sim).foes[2].intent = "guard"
    force(MISS)
    done = move(sim, move="flee", skill="ride_the_lightning")
    assert left(sim) == [8, 8, 9] and not damage(done["events"]) and sim.state.fight is not None
    assert all(blows(sim))  # Only this turn.


def test_ride_the_lightning_takes_you_to_a_place_you_see() -> None:
    sim = awake("ride_the_lightning")
    assert "is at a place they can see" in str(use(sim, "ride_the_lightning", "the far bank")["result"])


# Wandering Lightning ----------------------------------------------------------------------------------------


def test_wandering_lightning_hits_by_chance_until_it_is_gone(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    sim = tough("wandering_lightning", foes=PAIR)
    force(HIT)
    dice(sim, monkeypatch, 1, 2, 2, 2, 2, 1)  # Each: the foe, then whether it goes (1).
    attack(sim, "wandering_lightning")
    assert left(sim) == [8, 7] and "Wandering Lightning: 2 balls" in str(own.chips(sim.state, DATA))
    dice(sim, monkeypatch, 1)
    guard(sim)
    assert left(sim) == [6, 7] and "balls" not in str(own.chips(sim.state, DATA))
    guard(sim)
    assert left(sim) == [6, 7]


# Take the Air -----------------------------------------------------------------------------------------------


def test_take_the_air_goes_step_by_step(force: Any) -> None:
    sim = tough("take_the_air")
    whole = blows(sim)[0]
    force(HIT)
    done = attack(sim, "take_the_air")
    assert not struck(done) and not damage(done["events"])
    seen = []
    for _ in range(3):
        seen.append((blows(sim)[0] < whole, "prone" in the(sim).foes[0].conditions, left(sim)[0]))
        guard(sim)
    assert seen == [(True, False, 9), (True, True, 9), (False, False, 6)]


def test_take_the_air_ends_if_it_hurts_you_while_you_dont_block(force: Any) -> None:
    sim = tough("take_the_air", foes=PAIR)
    force(HIT)
    attack(sim, "take_the_air")
    done = swing(sim, "f2")
    assert "can breathe again" in str(done["events"])
    guard(sim)
    guard(sim)
    assert left(sim)[0] == 9


# Turn to Stone ----------------------------------------------------------------------------------------------


def test_turn_to_stone_ends_in_a_statue(force: Any) -> None:
    sim = tough("turn_to_stone", foes=PAIR)
    whole = blows(sim)[0]
    force(HIT)
    done = attack(sim, "turn_to_stone")
    foe = the(sim).foes[0]
    assert struck(done) == 1  # An attack's usual hit.
    assert "sundered" in foe.conditions and blows(sim)[0] == whole
    guard(sim)
    assert blows(sim)[0] < whole
    guard(sim)
    assert foe.hits_left == 0 and foe not in the(sim).standing


def test_an_elite_never_becomes_a_statue(force: Any) -> None:
    sim = tough("turn_to_stone", foes=(BRUTE,))
    whole = blows(sim)[0]
    force(HIT)
    attack(sim, "turn_to_stone")
    for _ in range(5):
        guard(sim)
    assert left(sim) == [8] and blows(sim)[0] <= whole // 2


# Arm the Room -----------------------------------------------------------------------------------------------


def test_arm_the_room_raises_the_weapon_of_each_fallen_foe(force: Any) -> None:
    sim = tough("arm_the_room", foes=THREE)
    the(sim).foes[1].hits_left = 1
    force(HIT)
    swing(sim, "f2")
    force(MISS)
    done = cast(sim, "arm_the_room")
    # One weapon: it takes one of the two attacks, and hits whoever the character attacked last, or the first.
    assert landed(done) == 1 and left(sim) == [8, 0, 9]
    done = guard(sim)
    assert landed(done) == 2 and left(sim) == [7, 0, 9]


def test_arm_the_room_raises_the_weapon_of_a_disarmed_foe_later(force: Any) -> None:
    sim = tough("arm_the_room", foes=PAIR)
    force(HIT)
    cast(sim, "arm_the_room")
    assert left(sim) == [9, 9]
    the(sim).foes[1].conditions["disarmed"] = 2
    guard(sim)
    swing(sim, "f1")
    was = left(sim)[0]
    guard(sim)
    assert left(sim)[0] == was - 1


def test_the_weapons_hit_the_foe_you_attacked_last(force: Any) -> None:
    sim = tough("arm_the_room", foes=THREE)
    the(sim).foes[0].hits_left = 1
    force(HIT)
    swing(sim, "f1")
    cast(sim, "arm_the_room")
    swing(sim, "f3")
    was = left(sim)
    guard(sim)
    assert [w - n for w, n in zip(was, left(sim), strict=True)] == [0, 0, 1]


# Wall of Blades ---------------------------------------------------------------------------------------------


def test_wall_of_blades_cuts_who_attacks_and_costs_your_attacks(force: Any) -> None:
    sim = tough("wall_of_blades", foes=PAIR)
    force(HIT)
    cast(sim, "wall_of_blades")
    assert left(sim) == [8, 8]
    guard(sim)
    assert left(sim) == [8, 8]  # They are held in while the character blocks.
    done = swing(sim, "f1")
    assert left(sim) == [7, 7]  # The blow stopped f1's attack, so only f2 met the blades.
    assert "attacks through the blades and loses" in str(done["result"]["summary"])
    done = swing(sim, "f1")
    assert left(sim) == [6, 7] and "blades" not in str(done["result"]["summary"])


# Wake the Trees ---------------------------------------------------------------------------------------------


def test_wake_the_trees_does_what_you_choose_each_turn(force: Any) -> None:
    sim = tough("wake_the_trees", foes=PAIR)
    force(MISS)
    assert "choice" in no(sim, "fight_move", move="guard", skill="wake_the_trees", stat="resolve")
    done = cast(sim, "wake_the_trees", choice="hit f2")
    assert left(sim) == [9, 8]
    # Not the same twice in a row.
    assert "hit f1" not in own.orders(sim.state, DATA) and "hold f1" in own.orders(sim.state, DATA)
    no(armed(sim), "fight_move", move="guard", stat="vigor", choice="hit f1")
    done = guard(sim, choice="hold f1")
    assert landed(done) == 1
    done = guard(sim, choice="guard")
    assert landed(done) == 1
    no(armed(sim), "fight_move", move="guard", stat="vigor", choice="hit f1")  # Three turns are over.


def test_wake_the_trees_guards_when_not_told(force: Any) -> None:
    sim = tough("wake_the_trees", foes=PAIR)
    force(HIT)
    cast(sim, "wake_the_trees", choice="hit f1")
    assert not damage(swing(sim, "f1")["events"])  # One stopped, one taken by a tree.


def test_no_trees_grow_in_a_rift(force: Any) -> None:
    sim = tough("wake_the_trees")
    sim.emit("rift_entered", {"rift": "sunken_stair", "floor": 1, "name": "x", "tier": 1, "reason": "x"})
    args = {"move": "guard", "skill": "wake_the_trees", "stat": "resolve", "choice": "guard"}
    assert "no trees grow in a rift" in no(sim, "fight_move", **args)


# Cage of Thorns ---------------------------------------------------------------------------------------------


def test_cage_of_thorns_makes_a_foe_wait_or_bleed_for_it(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough("cage_of_thorns")
    force(HIT)
    dice(sim, monkeypatch, 1)
    attack(sim, "cage_of_thorns")
    foe, rule = (
        the(sim).foes[0],
        joined.row_of(DATA, next(s for s in DATA.skills if s.id == "cage_of_thorns")),
    )
    foe.own.pop(s8.WAITS, None)
    dice(sim, monkeypatch, 2)
    s8.RULES["cage_of_thorns"].drawn(armed(sim), rule)
    assert s8.WAITS not in foe.own
    dice(sim, monkeypatch, 1)
    s8.RULES["cage_of_thorns"].drawn(armed(sim, "guard"), rule)
    assert s8.WAITS not in foe.own  # It means to block, not to attack.
    s8.RULES["cage_of_thorns"].drawn(armed(sim), rule)
    assert "waits this turn" in str(own.foe_marks(sim.state, DATA, foe)) and blows(sim) == [0]
    force(MISS)
    assert not damage(guard(sim)["events"]) and left(sim) == [8]  # An attack's usual hit.
    foe.own.pop(s8.WAITS, None)
    guard(sim)
    assert left(sim) == [6]
    foe.own.pop(s8.WAITS, None)
    guard(sim)
    assert left(sim) == [4] and not own.foe_marks(sim.state, DATA, foe)


# Trample ----------------------------------------------------------------------------------------------------


def test_trample_runs_through_them_all(force: Any) -> None:
    sim = tough("trample", foes=THREE)
    whole = blows(sim)[0]
    the(sim).foes[2].intent = "guard"
    force(HIT)
    move(sim, move="attack", target="f1", skill="trample")
    foes = the(sim).foes
    assert left(sim) == [8, 8, 9]
    assert ["prone" in f.conditions for f in foes] == [True, True, False] and "sundered" in foes[2].conditions
    assert blows(sim) == [whole // 2, whole // 2, whole]


# Take Its Shape ---------------------------------------------------------------------------------------------

HOUNDS = {
    "name": "Cinder Hound",
    "tier": 1,
    "threat": "standard",
    "affinity": "flame",
    "creature": "cinder hound",
}
ICE = {"name": "Rime Cat", "tier": 1, "threat": "standard", "affinity": "frost", "creature": "rime cat"}


def beaten(sim: Simulation) -> Simulation:
    fight(sim, "strike", foes=(HOUNDS,))
    the(sim).foes[0].hits_left = 1
    for _ in range(3):
        if sim.state.fight is not None:
            move(armed(sim), move="attack", target="f1")
    assert sim.state.fight is None
    return sim


def test_take_its_shape_needs_a_creature_you_have_beaten(force: Any) -> None:
    sim = tough("take_its_shape")
    args = {"move": "guard", "skill": "take_its_shape", "stat": "resolve", "choice": "brute"}
    assert "you have beaten no creature yet" in no(sim, "fight_move", **args)


def test_take_its_shape_changes_what_hurts_and_who_attacks(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = beaten(awake("take_its_shape"))
    fight(sim, "strike", "strike", "strike", foes=(HOUNDS, ICE, TOUGH))
    for foe in the(sim).foes:
        foe.hits_left = 9
    was = blows(sim)
    force(MISS)
    cast(sim, "take_its_shape", choice="cinder-hound")
    assert blows(sim) == [0, was[1] * 125 // 100, was[2]]  # Flame is weak to Frost.
    swing(sim, "f1")
    assert blows(sim)[0] == was[0] // 2  # Its kind sees through it now, and flame resists flame.


def test_take_its_shape_lasts_an_hour_and_into_a_fight(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = beaten(awake("take_its_shape"))
    assert "target one of the creatures" in no(
        sim, "cast", skill="take_its_shape", purpose="use", target="a dragon", stat="resolve",
        challenge_tier=1,
    )  # fmt: skip
    use(sim, "take_its_shape", "Cinder Hound")
    assert "You have the shape of cinder hound" in str(own.lasting(sim.state, DATA))
    fight(sim, "strike", foes=(HOUNDS,))
    assert blows(sim) == [0] and "Take Its Shape: cinder hound" in str(own.chips(sim.state, DATA))


def test_an_answer_can_be_offered_as_an_action(force: Any) -> None:
    sim = tough("breathe_fire", foes=PAIR)
    assert not answers.chips(sim.state, DATA)
    force(HIT)
    attack(sim, "breathe_fire")
    assert answers.chips(sim.state, DATA) == ["Breathe Fire works: choose now (one or every)"]
    mine = {"move": "attack", "target": "f1", "skill": "breathe_fire", "stat": "intellect"}
    offer = [{"label": f"Breathe on {c}", "fight": {**mine, "choice": c}} for c in ("one", "every")]
    do(sim, "suggest_actions", actions=offer)
    assert [a.check["choice"] for a in sim.state.suggested if a.check] == ["one", "every"]
    stale = {"label": "Block", "fight": {"move": "guard", "stat": "vigor"}}
    plain = {"label": "Look around"}
    for more in (stale, plain):
        assert "waits for the player's choice" in no(sim, "suggest_actions", actions=[*offer, more])
    for few in (offer[:1], [*offer, offer[0]]):
        assert "one action for each choice" in no(sim, "suggest_actions", actions=few)
