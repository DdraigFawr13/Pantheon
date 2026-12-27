"""MF7.S2 (D-216, docs/specs/pathfinder.md): the ten new plays of Flame, Frost, Water, Storm, Wind, Stone,
Iron, Growth and Beast."""

import shutil
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.companion import full_hits
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import skill_cards
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.words import sheet_words, skill_words
from pantheon.world import adapted
from pantheon.world.loader import load_data
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_companion import battle
from tests.engine.test_magic import DATA, character, damage, fight, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text
from tests.test_skills_rework_s3 import CANON
from tests.world.test_data import WORLD

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

ALL = (Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE)
CLEAN, BEST, HIT, MISS = ALL[:2], Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.FAILURE
NEW = {
    "smoke_burst", "slow_down", "water_ball", "call_lightning", "lift_and_drop", "step_into_stone",
    "razor_edge", "healing_berries", "animal_gift",
}  # fmt: skip
TOUGH = {**BRUTE, "threat": "standard"}  # A foe the elite's shorter times don't touch.
SWAPS = {
    "t2_spellblade_hot_steel": "smoke_burst",
    "t2_gearwright_ratchet": "call_lightning",
    "t2_warden_mire": "step_into_stone",
    "t2_runesmith_inscribe": "razor_edge",
}


def tough(*skills: str, foes: tuple[dict[str, Any], ...] = (TOUGH,), hits: int = 9) -> Simulation:
    sim = facing(*skills, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = hits
    return sim


def blows(sim: Simulation) -> list[int]:
    armed(sim)
    return [blow_percent(sim.state, DATA, f) for f in the(sim).standing]


def guard(sim: Simulation, skill: str | None = None, target: str = "f1") -> dict[str, Any]:
    sim.state.wounds = 0  # Long enough to see every turn.
    return move(armed(sim), move="guard", **({"skill": skill, "target": target} if skill else {}))


def use(sim: Simulation, skill: str, target: str) -> dict[str, Any]:
    return do(sim, "cast", skill=skill, purpose="use", target=target, stat="resolve", challenge_tier=1)


def said(sim: Simulation, skill: str) -> str:
    return sheet_words(sim.state, DATA, next(s for s in DATA.skills if s.id == skill))


def refused_use(sim: Simulation, skill: str, target: str) -> str:
    args = {"skill": skill, "purpose": "use", "target": target, "stat": "resolve", "challenge_tier": 1}
    return no(sim, "cast", **args)


# All of them ------------------------------------------------------------------------------------------------


def test_the_slice_adds_nine_skills_and_changes_one() -> None:
    (mine,) = (f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s2")
    assert {s["id"] for s in mine.skills} == NEW and [c.id for c in mine.changes] == ["y_snowball"]
    assert {s.old: s.new for s in mine.swaps} == SWAPS


@pytest.mark.parametrize("skill", sorted(NEW))
def test_who_may_learn_them(skill: str) -> None:
    row = next(s for s in DATA.skills if s.id == skill)
    assert row.affinity is not None
    sim = awake()
    if row.affinity not in sim.state.affinities:
        sim.emit("affinity_woke", {"affinity": row.affinity, "value": 13, "rank": 1, "reason": "test"})
    sim.state.affinity_values[row.affinity] = 25  # What an Uncommon needs.
    assert affinity.learn_refusal(sim.state, DATA, row, row.rarity) is None
    of_a_class = character("cinder_shot", rules=CANON).state
    assert affinity.closed_to(of_a_class, DATA, row) == f"{row.name} is only for the affinity rules"


@pytest.mark.parametrize("skill", sorted(NEW | {"y_snowball"}))
def test_their_words_are_plain(skill: str) -> None:
    sim = awake(skill)
    words = skill_words(sim.state, DATA, skill)
    row = next(s for s in (*DATA.adapted.changed, *DATA.skills) if s.id == skill)
    effect = DATA.effect_of(row.effects[0])
    assert effect is not None and (row.form == "shape" or str(effect.params["says"]) in words)
    assert row.fx in sheet_words(sim.state, DATA, row) and "—" not in row.fx


def test_each_swap_can_be_switched_off(tmp_path: Path) -> None:
    closed = set(DATA.adapted.closed)
    assert closed >= SWAPS.keys() and not closed & set(SWAPS.values())
    folder = shutil.copytree(WORLD / "data", tmp_path / "data")
    page = folder / "adapted" / "s2.yaml"
    text = page.read_text(encoding="utf-8")
    page.write_text(text.replace(", why: ", ', "on": false, why: '), encoding="utf-8")
    off = set(load_data(folder).adapted.closed)
    assert off == closed - SWAPS.keys() | set(SWAPS.values())


# Smoke Burst ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_smoke_burst_trades_the_fire_for_smoke(force: Any, outcome: Outcome) -> None:
    sim = tough("smoke_burst", foes=(TOUGH, TOUGH))
    whole = blows(sim)
    the(sim).foes[0].conditions["burning"] = 3
    force(outcome)
    done = attack(sim, "smoke_burst")
    clean = outcome in CLEAN
    assert not done["result"]["hits"]
    assert ("burning" in the(sim).foes[0].conditions) != clean
    assert blows(sim) == ([w // 2 for w in whole] if clean else whole)
    guard(sim)
    assert blows(sim) == whole


def test_smoke_burst_needs_a_burning_foe(force: Any) -> None:
    sim = facing("smoke_burst")
    mana = sim.state.mana
    said = no(armed(sim), "fight_move", move="attack", target="f1", skill="smoke_burst", stat="intellect")
    assert "Smoke Burst needs a burning foe" in said and sim.state.mana == mana


# Slow Down --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_slow_down_stops_every_other_attack(force: Any, outcome: Outcome) -> None:
    sim = tough("slow_down", foes=(TOUGH, TOUGH))
    whole = blows(sim)[0]
    force(outcome)
    done = attack(sim, "slow_down")
    assert (struck(done) > 0) == (outcome is not MISS)  # An attack's usual hits.
    seen = []
    for _ in range(5):
        seen.append(blows(sim))
        guard(sim)
    slow = [0, whole, 0, whole, whole] if outcome in CLEAN else [whole] * 5
    assert seen == [[s, whole] for s in slow]


def test_an_elite_shakes_slow_down_off(force: Any) -> None:
    sim = facing("slow_down")
    whole = blows(sim)[0]
    force(HIT)
    attack(sim, "slow_down")
    seen = [blows(sim)[0], *(guard(sim) and blows(sim)[0] for _ in range(3))]
    assert seen == [0, whole, whole, whole]


def test_slow_down_is_told(force: Any) -> None:
    sim = tough("slow_down")
    force(HIT)
    attack(sim, "slow_down")
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"slowed down, can't attack this turn": 4}
    assert "is too slow to attack" in guard(sim)["result"]["summary"]
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"slowed down, can attack this turn": 3}


# Snowball ---------------------------------------------------------------------------------------------------


def test_snowball_makes_one_foe_miss(force: Any) -> None:
    sim = tough("y_snowball", foes=(TOUGH, TOUGH))
    force(MISS)  # It has no roll, so this fixes nothing of it.
    done = move(armed(sim), move="flee", target="f1", skill="y_snowball")
    assert {e["name"] for e in of(done["events"], "foe_struck")} <= {the(sim).foes[1].name}
    assert "the snowball in the face" in done["result"]["summary"]
    alone = tough("y_snowball")
    done = move(armed(alone), move="flee", target="f1", skill="y_snowball")
    assert not damage(done["events"]) and alone.state.fight is not None
    assert all(blows(alone))  # Only this turn.


def test_snowball_is_once_on_each_foe(force: Any) -> None:
    sim = tough("y_snowball", foes=(TOUGH, TOUGH))
    move(armed(sim), move="flee", target="f1", skill="y_snowball")
    args = {"move": "flee", "skill": "y_snowball", "stat": "intellect"}
    assert no(armed(sim), "fight_move", target="f1", **args)
    move(armed(sim), target="f2", **args)


def test_snowball_outside_a_fight(force: Any) -> None:
    sim = awake("y_snowball")
    assert "laugh" in str(use(sim, "y_snowball", "the miller")["result"])


def test_a_class_characters_snowball_is_the_old_one(force: Any) -> None:
    sim = fight(character("y_snowball", rules=CANON), "strike", foes=(BRUTE,))
    assert "Chill" in skill_words(sim.state, DATA, "y_snowball")
    force(HIT)
    done = move(armed(sim), move="attack", target="f1", skill="y_snowball")
    assert struck(done) and not the(sim).foes[0].own


# Water Ball -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_water_ball_takes_turns_between_two_foes(force: Any, outcome: Outcome) -> None:
    sim = tough("water_ball", foes=(TOUGH, TOUGH))
    whole = blows(sim)[0]
    force(outcome)
    done = attack(sim, "water_ball")
    assert (struck(done) > 0) == (outcome is not MISS)
    seen = []
    for _ in range(4):
        seen.append([b == 0 for b in blows(sim)])
        guard(sim)
    if outcome in CLEAN:
        first = seen[0]  # Whom it takes first is a roll: the one about to do more.
        assert sorted(first) == [False, True] and seen == [first, first[::-1], first, [False, False]]
    else:
        assert seen == [[False, False]] * 4 and whole


def test_water_ball_leaves_a_lone_foe_every_other_turn(force: Any) -> None:
    sim = tough("water_ball")
    force(HIT)
    attack(sim, "water_ball")
    seen = [blows(sim)[0] == 0, *(guard(sim) and blows(sim)[0] == 0 for _ in range(3))]
    assert seen == [True, False, True, False]


def test_water_ball_picks_the_worst_blow(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = facing("water_ball", foes=TWO)  # An elite brute and an elite hound.
    the(sim).foes[1].threat = "minion"
    force(HIT)
    move(armed(sim), move="attack", target="f2", skill="water_ball")
    marked = [f.id for f in the(sim).foes if own.foe_marks(sim.state, DATA, f)]
    shown = {f.id: f.intent for f in the(sim).foes}
    strikes = {i.id for i in DATA.combat.intents if i.damage_percent}
    assert marked == (["f1"] if shown["f1"] in strikes or shown["f2"] not in strikes else ["f2"])


# Call Lightning ---------------------------------------------------------------------------------------------


def call(sim: Simulation, target: str = "f1") -> dict[str, Any]:
    return move(armed(sim), move="flee", skill="call_lightning", target=target)


@pytest.mark.parametrize("outcome", ALL)
def test_call_lightning_strikes_on_the_second_and_fourth_turn(force: Any, outcome: Outcome) -> None:
    sim = tough("call_lightning", foes=(TOUGH, TOUGH))
    force(outcome)
    lost = [struck(call(sim)), *(struck(guard(sim)) for _ in range(5))]
    assert lost == [0, 1, 0, 1, 0, 0]
    args = {"move": "flee", "skill": "call_lightning", "target": "f1", "stat": "agility"}
    assert "once a fight" in no(armed(sim), "fight_move", **args)


def test_call_lightning_does_not_block(force: Any) -> None:
    sim, plain = tough("call_lightning"), tough()
    force(HIT)
    hurt, less = damage(call(sim)["events"]), damage(guard(plain)["events"])
    assert not hurt or hurt > less


def test_call_lightning_rests_while_you_attack_and_goes_where_you_point(force: Any) -> None:
    sim = tough("call_lightning", foes=(TOUGH, TOUGH))
    force(HIT)
    call(sim, "f2")
    done = guard(sim)
    assert (struck(done), struck(done, "f2")) == (0, 1)
    assert struck(attack(sim)) == 1  # It chooses f1.
    assert struck(guard(sim)) == 1
    again = tough("call_lightning", foes=(TOUGH, TOUGH))
    call(again, "f2")
    done = attack(again)  # The attack's own hit, and no lightning.
    assert (struck(done), struck(done, "f2")) == (1, 0)


def test_call_lightning_is_told_beforehand(force: Any) -> None:
    sim = tough("call_lightning")
    call(sim)
    name = the(sim).foes[0].name
    assert f"Call Lightning: 3 turns, lightning at {name} this turn if you don't attack" in own.chips(
        sim.state, DATA
    )
    guard(sim)
    assert "Call Lightning: 2 turns" in own.chips(sim.state, DATA)


def test_call_lightning_goes_on_to_the_next_foe_and_can_win(force: Any) -> None:
    sim = tough("call_lightning", foes=(TOUGH, TOUGH), hits=1)
    force(HIT)
    call(sim)
    guard(sim)
    assert [f.id for f in the(sim).standing] == ["f2"]
    guard(sim)
    guard(sim)
    assert sim.state.fight is None


# Lift and Drop ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_lift_and_drop(force: Any, outcome: Outcome) -> None:
    sim = tough("lift_and_drop")
    whole = blows(sim)[0]
    force(outcome)
    done = attack(sim, "lift_and_drop")
    clean = outcome in CLEAN
    assert not struck(done) and blows(sim) == [0 if clean else whole]
    done = guard(sim)
    assert struck(done) == (1 if clean else 0)
    assert blows(sim) == [whole // 2 if clean else whole]
    assert not struck(guard(sim)) and blows(sim) == [whole]


def test_lift_and_drop_never_locks_a_foe(force: Any) -> None:
    sim = tough("lift_and_drop", hits=20)
    whole = blows(sim)[0]
    force(HIT)
    attack(sim, "lift_and_drop")
    guard(sim)
    sim.state.cooldowns.clear()
    done = attack(sim, "lift_and_drop")  # Too soon after the last time: it falls at once.
    assert struck(done) == 1 and blows(sim) == [whole // 2]


def test_only_the_foe_it_lifted_falls_hard(force: Any) -> None:
    """Tornado (MF7.S6) lifts foes too; they land without this skill's hit."""
    sim = tough("lift_and_drop", "tornado", foes=(TOUGH, TOUGH))
    force(HIT)
    attack(sim, "tornado")
    sim.state.cooldowns.clear()
    assert not of(move(armed(sim), move="flee")["events"], "foe_hit")


def test_a_foe_that_dies_in_the_fall_wins_the_fight(force: Any) -> None:
    sim = facing("lift_and_drop", hits=1)
    force(HIT)
    attack(sim, "lift_and_drop")
    assert sim.state.fight is not None
    guard(sim)
    assert sim.state.fight is None


# Step into Stone --------------------------------------------------------------------------------------------


def stone(sim: Simulation) -> dict[str, Any]:
    return move(armed(sim), move="flee", skill="step_into_stone")


@pytest.mark.parametrize("outcome", ALL)
def test_step_into_stone_then_a_harder_blow(force: Any, outcome: Outcome) -> None:
    sim, plain = tough("step_into_stone", foes=(TOUGH, TOUGH)), tough()
    force(outcome)
    assert not damage(stone(sim)["events"]) and the(sim).standing
    bare = struck(attack(plain))
    assert struck(attack(sim)) == bare + (outcome in CLEAN)  # As any more hits do, on a clean hit.
    assert struck(attack(sim)) == struck(attack(plain))


def test_step_into_stone_can_last_two_turns_once_a_fight(force: Any) -> None:
    sim = tough("step_into_stone")
    first, second = stone(sim), stone(sim)
    assert not damage(first["events"]) and not damage(second["events"])
    assert [of(d["events"], "skill_spent")[0]["cost"] for d in (first, second)] == [16, 16]
    args = {"move": "flee", "skill": "step_into_stone", "stat": "vigor"}
    assert "once a fight" in no(armed(sim), "fight_move", **args)


def test_step_into_stone_cannot_be_split(force: Any) -> None:
    sim = tough("step_into_stone")
    stone(sim)
    guard(sim)
    args = {"move": "flee", "skill": "step_into_stone", "stat": "vigor"}
    assert "once a fight" in no(armed(sim), "fight_move", **args)


def test_step_into_stone_outside_a_fight(force: Any) -> None:
    assert "up to an hour" in str(use(awake("step_into_stone"), "step_into_stone", "the cliff")["result"])


# Razor Edge -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_razor_edge_sharpens_the_best_result(force: Any, outcome: Outcome) -> None:
    sim, plain = tough("razor_edge"), tough()
    force(HIT)
    guard(sim, "razor_edge")
    force(outcome)
    more = 1 if outcome is BEST else 0
    for _ in range(2):
        assert struck(attack(sim)) == struck(attack(plain)) + more
    assert no(armed(sim), "fight_move", move="guard", skill="razor_edge", stat="vigor")


# Healing Berries --------------------------------------------------------------------------------------------


def grown() -> Simulation:
    sim = awake("healing_berries")
    rest(sim)
    return sim


def test_healing_berries_grow_at_a_rest_and_heal(force: Any) -> None:
    sim = awake("healing_berries")
    sim.state.wounds = sim.state.max_hp // 2
    assert "no berries are left" in refused_use(sim, "healing_berries", "self")
    rest(sim)
    assert "Berries left: 3." in said(sim, "healing_berries")
    sim.state.wounds = sim.state.max_hp // 2
    hp, mana = sim.state.hp, sim.state.mana
    for left in (2, 1, 0):
        sim.call_counts.clear()
        assert f"{left} left" in str(use(sim, "healing_berries", "self")["result"])
    assert sim.state.hp - hp == 3 * -(-sim.state.max_hp * 6 // 100) and sim.state.mana == mana
    assert "no berries are left" in refused_use(sim, "healing_berries", "self")
    rest(sim)
    assert "Berries left: 3." in said(sim, "healing_berries")


def test_a_berry_in_a_fight_is_on_top_of_the_move(force: Any) -> None:
    sim = fight(grown(), "strike", foes=(TOUGH,))
    sim.state.wounds = sim.state.max_hp // 2
    turn, hp = the(sim).exchange, sim.state.hp
    use(sim, "healing_berries", "self")
    assert the(sim).exchange == turn and sim.state.hp > hp
    assert "one berry has been eaten this turn" in refused_use(sim, "healing_berries", "self")
    force(HIT)
    guard(sim)
    guard(sim)
    assert "in a fight, target self or the companion" in refused_use(sim, "healing_berries", "a guard")


def test_a_full_character_keeps_the_berry() -> None:
    sim = grown()
    assert "HP is full" in refused_use(sim, "healing_berries", "self")


def test_a_berry_mends_the_companion(force: Any) -> None:
    sim = battle("shield", {"name": "Toll Captain", "tier": 1, "threat": "elite", "person": True})
    sim.rules, sim.state.ruleset = CANON, "affinity"
    sim.emit("skill_gained", {"skill": "healing_berries", "rank": 1, "rarity": "common"})
    sim.state.skill_notes["healing_berries"] = {"berries": 2}
    ally = the(sim).ally
    assert ally is not None
    assert "has every hit" in refused_use(sim, "healing_berries", ally.name)
    ally.hits_left = full_hits(DATA, ally) - 1
    use(sim, "healing_berries", ally.name)
    after = the(sim).ally
    assert after is not None and after.hits_left == full_hits(DATA, ally)


# Animal Gift ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("animal", "kind"),
    [("cat", "stealth"), ("hawk", "perception"), ("goat", "athletics"), ("dog", "survival")],
)
def test_animal_gift_helps_one_kind_of_roll(animal: str, kind: str) -> None:
    sim = awake("animal_gift")

    def helped(of_kind: str) -> list[tuple[str, int]]:
        return own.check_bonuses(sim.state, DATA, own.Check(None, None, None, of_kind))

    assert not helped(kind)
    mana = sim.state.mana
    use(sim, "animal_gift", animal)
    assert helped(kind) == [("Animal Gift", 10)] and mana - sim.state.mana == 10
    assert all(not helped(k) for k in ("stealth", "perception", "athletics", "survival") if k != kind)
    assert f"Animal now: {animal}" in said(sim, "animal_gift")
    assert "after the next full rest" in refused_use(sim, "animal_gift", "cat")
    rest(sim)
    assert helped(kind)  # It lasts until another is chosen.
    use(sim, "animal_gift", "dog" if animal != "dog" else "cat")
    assert not helped(kind)


def test_animal_gift_knows_four_animals() -> None:
    said = refused_use(awake("animal_gift"), "animal_gift", "bear")
    assert "cat, hawk, goat, dog" in said


# Older saves ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("old", sorted(SWAPS))
def test_who_holds_an_old_one_keeps_it(force: Any, old: str) -> None:
    sim = tough(old)
    form = next(s.form for s in DATA.skills if s.id == old)
    force(HIT)
    how = {"bolt": "attack", "strike": "attack", "bind": "cast", "ward": "guard", "guard": "guard"}[form]
    done = move(armed(sim), move=how, skill=old, target="f1")
    assert of(done["events"], "skill_resolved") or of(done["events"], "resource_spent")


def test_a_save_from_before_the_slice_loads() -> None:
    sim = awake("healing_berries", "animal_gift")
    assert not sim.state.skill_notes
    sim.state = type(sim.state).model_validate(sim.state.model_dump(mode="json", exclude={"skill_notes"}))
    assert "Berries left: 0." in said(sim, "healing_berries")
    assert "No animal chosen yet." in said(sim, "animal_gift")


# Their cards (D-211) ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("skill", sorted(NEW | {"y_snowball"}))
def test_each_has_a_card(skill: str) -> None:
    state = awake(skill).state
    made = skill_cards.skill_card(state, DATA, skill)
    assert made is not None
    check_text(made, state)
    row = next(s for s in DATA.skills_on(True) if s.id == skill)
    said = as_text(made)
    assert not row.cooldown or f"{row.cooldown} turns" in said
    assert row.limit is None or "Once" in said


def test_a_class_character_reads_the_old_snowball_card() -> None:
    made = skill_cards.skill_card(character("y_snowball", rules=CANON).state, DATA, "y_snowball")
    assert made is not None and "Chilled" in as_text(made)


def test_a_fight_choice_never_says_a_stopped_foe_still_attacks() -> None:
    for skill, words in (("step_into_stone", ""), ("y_snowball", "The other foes still attack you.")):
        sim = armed(facing(skill, foes=TWO))
        target = {"target": "f1"} if skill == "y_snowball" else {}
        card = fight_card(sim.state, sim.rules, {"move": "flee", "skill": skill, **target})
        assert card is not None and words in as_text(card) and "Brute" not in as_text(card)
        assert skill == "y_snowball" or "still attack" not in as_text(card)
