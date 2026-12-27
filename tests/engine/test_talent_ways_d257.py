"""What each way an older fight Talent grows does (MF18.S3b, D-257; docs/specs/new-talents.md, "How a Talent
grows"). Each is tried with the way and, where the same turn shows it, without. The offers are in
test_talent_growth_d257.py."""

import itertools
from collections.abc import Iterator
from typing import Any

import pytest

from pantheon.engine import (
    adapted_talents,
    casting,
    companion,
    limits,
    magic,
    own_talents,
    skill_growth,
    talent_ways,
    talents,
)
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.state import Ally, Fight, GameState
from pantheon.engine.talents_held import of_id
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview, check_terms
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_own_talents import give, holding, setting
from tests.engine.own.test_own_talents import held as stocks
from tests.engine.test_adapted_s5 import same
from tests.engine.test_adapted_s11 import WAITS, mixed, only
from tests.engine.test_companion import Dice as BaseDice
from tests.engine.test_companion import joined
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of
from tests.engine.test_own import attack, awake
from tests.engine.test_talent_moves_d197 import _skill, held, hurt, no_roll, refused
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS, COST = Outcome.SUCCESS, Outcome.FAILURE, Outcome.SUCCESS_AT_COST
TALENTS = {t.id: t for t in DATA.talents.talents} if DATA.talents is not None else {}
PACK = (HOUND, HOUND, HOUND)
ELITE = {**HOUND, "threat": "elite"}
TALENT = {"talent": True}


def grown(talent: str, way: int, *skills: str, seed: int = 3) -> Simulation:
    sim = held(talent, *skills, seed=seed)
    if way:
        talents.grow(sim, talent, way)
    return sim


def now(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


class Dice(BaseDice):
    """As theirs, and it can be copied with the state, as a tool call does."""

    def __getattr__(self, name: str) -> Any:
        if name in ("inner", "fixed") or name.startswith("__"):
            raise AttributeError(name)
        return super().__getattr__(name)


def tough(sim: Simulation, hits: int = 9) -> Simulation:
    for foe in now(sim).foes:
        foe.hits_left = hits
    return sim


def aided(sim: Simulation, hits: int = 3, act: str = "strike", roll: int = 100) -> Ally:
    """A companion in the running fight; 100 fails every roll of theirs, 1 makes each one work."""
    ally = Ally(npc="tam", name="Tam", style="shield", tier=1, hits_left=hits, act=act)
    now(sim).ally = ally
    sim.rng = Dice(sim, roll)  # type: ignore[assignment]
    return ally


def with_tam(talent: str, way: int) -> Simulation:
    """Someone who travels with Tam and has this Talent."""
    sim = give(joined("shield"), talent)
    if way:
        talents.grow(sim, talent, way)
    return sim


def beside(sim: Simulation, hits: int, act: str = "strike", roll: int = 100) -> Ally:
    """Tam, in the running fight, with these hits left."""
    ally = now(sim).ally
    assert ally is not None and companion.full_hits(DATA, ally) >= hits
    ally.hits_left, ally.act = hits, act
    sim.rng = Dice(sim, roll)  # type: ignore[assignment]
    return ally


def ended(sim: Simulation) -> Simulation:
    assert apply_tool(sim, "end_fight", {"reason": "they are called away"}).accepted
    return sim


def rested(sim: Simulation, span: str) -> None:
    result = apply_tool(sim, "advance_time", {"span": span, "reason": "a rest"})
    assert result.accepted, result.reason


def blows(done: dict[str, Any]) -> dict[str, int]:
    """By foe, the hits it took in this move."""
    found: dict[str, int] = {}
    for hit in of(done["events"], "foe_hit"):
        found[hit["foe"]] = found.get(hit["foe"], 0) + hit["hits"]
    return found


def marks(done: dict[str, Any]) -> list[tuple[str, str]]:
    return [(p["foe"], p["condition"]) for p in of(done["events"], "condition_applied")]


def burn(sim: Simulation, foe: str, turns: int) -> None:
    sim.emit("condition_applied", {"foe": foe, "name": "x", "condition": "burning", "exchanges": turns})


def spent(done: dict[str, Any], pool: str = "mana") -> int:
    return sum(p["cost"] for p in of(done["events"], "skill_spent") if p["pool"] == pool)


BOLT, FROST = _skill("flame", "bolt"), _skill("frost", "bolt")


# What is said with a move -----------------------------------------------------------------------------------


def test_d257_a_word_is_refused_before_anything_is_paid() -> None:
    sim = fight(grown("ember_thrift", 0, BOLT), "strike", "strike")
    say = {"move": "attack", "target": "f1", "skill": BOLT}
    before = len(sim.events)
    assert "takes a choice" in refused(sim, **say, talent_says={"ember_thrift": "f2"})
    talents.grow(sim, "ember_thrift", 2)
    assert "takes: f1, f2" in refused(sim, **say, talent_says={"ember_thrift": "f9"})
    assert "a Talent at work" in refused(sim, **say, talent_says={"far_eye": "f2"})
    assert [t for t, _ in sim.events[before:]] == ["talent_grown"]
    alone = fight(grown("grave_gleaner", 1), "strike", "strike")
    assert "no companion up" in refused(alone, move="guard", talent_says={"grave_gleaner": "companion"})


def test_d257_the_narrator_is_told_the_words(force: Any) -> None:
    sim = fight(grown("ember_thrift", 2), "strike", "strike")
    told = state_view(sim.state, DATA)["grown_talents"]["ember_thrift"]
    assert set(told["talent_says"]) == {"f1", "f2"} and "You choose the foe" in told["grown"][0]


def test_d257_what_is_said_holds_for_its_turn_alone(force: Any) -> None:
    force(MISS)
    sim = fight(grown("ember_thrift", 2), "strike", "strike")
    move(sim, move="guard", talent_says={"ember_thrift": "f2"})
    assert now(sim).says == {} and same(sim)


# Marks ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("way", [0, 1])
def test_d257_a_mark_that_runs_out_jumps(force: Any, way: int) -> None:
    force(MISS)
    sim = tough(fight(grown("ember_thrift", way), "guard", "guard"))
    burn(sim, "f1", 1)
    done = move(sim, move="guard")
    assert marks(done) == ([("f2", "burning")] if way else [])


def test_d257_the_player_chooses_where_it_jumps_and_the_turns_add_up(force: Any) -> None:
    force(HIT)
    for way, wanted in ((0, "f2"), (2, "f3")):
        sim = fight(grown("ember_thrift", way), *["guard"] * 3, foes=PACK)
        burn(sim, "f1", 3)
        burn(sim, "f3", 2)
        now(sim).foes[0].hits_left, now(sim).foes[0].intent = 1, "strike"
        now(sim).foes[2].hits_left = 9
        says = {"talent_says": {"ember_thrift": "f3"}} if way else {}
        done = move(sim, move="attack", target="f1", **says)
        assert marks(done) == [(wanted, "burning")]
    assert now(sim).foes[2].conditions["burning"] == 1 + magic.hit_length(DATA, "burning")


@pytest.mark.parametrize("way", [0, 1])
def test_d257_a_foe_that_got_away_still_has_its_marks(way: int) -> None:
    sim = fight(grown("long_hold", way), "guard", "guard")
    burn(sim, "f1", 3)
    fight(ended(sim), "guard", "guard")
    assert now(sim).foes[0].conditions == ({"burning": 3} if way else {})
    ended(sim)
    rested(sim, "rest")
    fight(sim, "guard", "guard")
    assert not now(sim).foes[0].conditions  # Until the next full rest.


@pytest.mark.parametrize("way", [0, 2])
def test_d257_a_mark_is_not_shaken_off_once_a_fight(way: int) -> None:
    sim = fight(grown("long_hold", way), "guard", "guard")
    for n in range(2):
        now(sim).held_last = ["f1", "f2"]
        said = magic.apply_condition(sim, now(sim).foes[n], "held", 1)
        assert ("shakes off" in str(said)) == (not way or n > 0)


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_a_fork_at_a_cost_and_its_mark(force: Any, way: int) -> None:
    for outcome in (HIT, COST):
        force(outcome)
        sim = tough(fight(grown("forked_path", way, BOLT), "strike", "strike"))
        done = move(sim, move="attack", target="f1", skill=BOLT)
        assert ("f2" in blows(done)) == (outcome is HIT or way == 1)
        assert (("f2", "burning") in marks(done)) == (outcome is HIT and way == 2)


@pytest.mark.parametrize("way", [0, 1])
def test_d257_the_second_affinity_works_both_ways(way: int) -> None:
    sim = grown("cold_fire", way, FROST)
    row = next(s for s in DATA.skills if s.id == FROST)
    assert magic.skill_affinities(sim.state, DATA, row) == (["frost", "flame"] if way else ["frost"])


# Prices -----------------------------------------------------------------------------------------------------


def _other_bolt(*not_these: str) -> str:
    return next(
        s.id
        for s in DATA.skills
        if s.form == "bolt" and s.rarity == "common" and s.pool == "mana" and s.affinity not in not_these
    )


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_a_failed_skill_pays_back(force: Any, way: int) -> None:
    force(MISS)
    own, other = _skill("tide", "bolt"), _other_bolt("tide")
    sim = tough(fight(grown("tide_thrift", way, own, other), "guard", "guard"))
    done = move(sim, move="attack", target="f1", skill=other)
    assert bool(of(done["events"], "skill_refunded")) == (way == 1)
    if way == 2:
        hurt(sim, 50)
        done = move(
            armed(sim, "guard"), move="attack", target="f1", skill=own, talent_says={"tide_thrift": "hp"}
        )
        (healed,) = [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]
        assert healed["amount"] == spent(done) and not of(done["events"], "skill_refunded")


@pytest.mark.parametrize("way", [0, 1])
def test_d257_after_a_free_skill_that_failed_the_next_is_free(force: Any, way: int) -> None:
    sim = tough(fight(grown("opening_spark", way, BOLT, FROST), "guard", "guard"))
    force(MISS)
    prices = [
        spent(move(sim, move="attack", target="f1", skill=skill))
        for skill in itertools.islice(_turns(sim), 3)
    ]
    assert [p > 0 for p in prices] == [False, not way, True]


def _turns(sim: Simulation) -> Iterator[str]:
    for skill in itertools.cycle((BOLT, FROST)):
        sim.state.cooldowns = {}
        yield skill


def test_d257_a_free_skill_that_worked_brings_no_second(force: Any) -> None:
    sim = tough(fight(grown("opening_spark", 1, BOLT, FROST), "guard", "guard"))
    force(HIT)
    assert spent(move(sim, move="attack", target="f1", skill=BOLT)) == 0
    assert spent(move(sim, move="attack", target="f1", skill=FROST)) > 0


def _stamina_skill() -> str:
    return next(
        s.id
        for s in DATA.skills
        if s.pool == "stamina" and s.form == "strike" and s.rarity == "common" and s.cost and not s.classes
    )


def test_d257_a_stamina_price_paid_with_mana(force: Any) -> None:
    force(HIT)
    swing = _stamina_skill()
    say = {"move": "attack", "target": "f1", "skill": swing, "talent_says": {"iron_breath": "mana"}}
    assert "takes a choice" in refused(fight(grown("iron_breath", 0, swing), "guard", "guard"), **say)
    sim = tough(fight(grown("iron_breath", 1, swing), "guard", "guard"))
    mana, stamina = sim.state.mana, sim.state.stamina
    done = move(sim, **say)
    assert spent(done) > 0 and spent(done, "stamina") == 0
    assert sim.state.mana < mana and sim.state.stamina == stamina


def test_d257_a_price_split_between_both_pools(force: Any) -> None:
    force(HIT)
    sim = tough(fight(grown("iron_breath", 2, BOLT), "guard", "guard"))
    price = check_preview(
        sim.state, DATA, {"stat": "intellect", "move": "attack", "target": "f1", "skill": BOLT}
    )
    sim.state.mana_spent = sim.state.max_mana - 3
    stamina = sim.state.stamina
    before = len(sim.events)
    result = apply_tool(
        sim,
        "fight_move",
        {
            "stat": "intellect",
            "move": "attack",
            "target": "f1",
            "skill": BOLT,
            "talent_says": {"iron_breath": "split"},
        },
    )
    assert result.accepted, result.reason
    row = next(s for s in DATA.skills if s.id == BOLT)
    assert price is not None and stamina - sim.state.stamina == row.cost - 3
    assert any("the rest" in line for line in ledger_lines(sim.events[before:], DATA))


def test_d257_a_stamina_price_paid_in_hp(force: Any) -> None:
    force(HIT)
    swing = _stamina_skill()
    say = {"move": "attack", "target": "f1", "skill": swing, "pay_with_hp": True}
    assert "no mana cost" in refused(fight(grown("red_ink", 0, swing), "guard", "guard"), **say)
    sim = tough(fight(grown("red_ink", 1, swing), "guard", "guard"))
    hp, stamina = sim.state.hp, sim.state.stamina
    move(sim, **say)
    assert sim.state.hp < hp and sim.state.stamina == stamina


@pytest.mark.parametrize("way", [0, 1, 2])
def test_d257_the_cheaper_skill_of_any_form_or_kept(force: Any, way: int) -> None:
    force(HIT)
    guard = next(
        s
        for s in DATA.skills
        if s.form == "ward" and s.rarity == "common" and s.pool == "mana" and not s.classes
    )
    sim = tough(fight(grown("practised_form", way, BOLT, FROST, guard.id), "guard", "guard"), 30)
    move(sim, move="attack", target="f1", skill=BOLT)
    if way == 2:  # A turn without a skill, and the end of the fight, leave it.
        move(armed(sim, "guard"), move="guard")
        tough(fight(ended(sim), "guard", "guard"))
        price = next(s for s in DATA.skills if s.id == FROST).cost
        assert spent(move(sim, move="attack", target="f1", skill=FROST)) == price * 75 // 100
        return
    paid = spent(move(armed(sim, "guard"), move="guard", skill=guard.id))
    assert paid == (guard.cost * 75 // 100 if way else guard.cost)


# Called on --------------------------------------------------------------------------------------------------


def test_d257_the_foe_that_takes_the_turned_hit(force: Any) -> None:
    force(HIT)
    for way, struck in ((0, "f2"), (1, "f1")):
        sim = tough(fight(grown("spare_motion", way), "strike", "heavy"))
        says = {"talent_says": {"spare_motion": "f1"}} if way else {}
        assert blows(move(sim, move="guard", talent=True, **says)) == {struck: 1}


def test_d257_a_blow_the_companion_took_is_turned(force: Any) -> None:
    force(MISS)
    ask = {"move": "attack", "target": "f1", "talent": True}
    assert "goes with guard" in refused(fight(grown("spare_motion", 0), "guard", "strike"), **ask)
    sim = tough(fight(grown("spare_motion", 2), "guard", "strike"))
    assert "a companion who covers" in refused(sim, **ask)
    aided(sim, act="cover", roll=1)
    done = move(sim, **ask)
    assert blows(done).get("f2") == 1 and of(done["events"], "talent_used")[0]["act"] == "turn"


def test_d257_a_sure_attack_when_the_companion_is_down_or_with_any_skill(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ask = {"move": "attack", "target": "f1", "talent": True}
    for way in (0, 1):
        sim = tough(fight(grown("cornered_wolf", way), "guard", "guard"))
        assert "below half HP" in refused(sim, **ask)
        aided(sim, hits=0)
        if not way:
            assert "below half HP" in refused(sim, **ask)
    no_roll(monkeypatch)
    assert move(sim, **ask)["result"]["outcome"] == "success"
    ward = _skill("frost", "ward")
    for way in (0, 2):
        sim = tough(fight(grown("cornered_wolf", way, ward), "strike", "strike"))
        hurt(sim, 60)
        ask = {"move": "guard", "skill": ward, "talent": True}
        if way:
            assert move(sim, **ask)["result"]["outcome"] == "success"
        else:
            assert "goes with attack" in refused(sim, **ask)


def test_d257_a_skill_the_wrong_way_round_does_half_of_both(force: Any) -> None:
    force(HIT)
    got = []
    for way in (0, 1):
        sim = tough(fight(grown("wrong_way_round", way, BOLT), "strike", "strike"), 9)
        full = [f.hp for f in now(sim).foes]
        move(sim, move="guard", skill=BOLT, talent=True)
        got.append(sum(full) - sum(f.hp for f in now(sim).foes))
    assert got[1] > got[0]
    ward = _skill("frost", "ward")
    stopped = []
    for way in (0, 1):
        sim = tough(fight(grown("wrong_way_round", way, ward), "strike", "strike"))
        stopped.append(
            move(sim, move="attack", target="f1", skill=ward, talent=True)["result"]["block_percent"]
        )
    assert stopped[1] >= 50 > stopped[0]


def test_d257_it_turns_a_skill_of_any_affinity_and_one_that_waits(force: Any) -> None:
    force(HIT)
    for way in (0, 2):
        sim = tough(fight(grown("iron_thrift", way, BOLT), "strike", "strike"))
        sim.state.cooldowns[BOLT] = 2
        ask = {"move": "guard", "skill": BOLT, "talent": True}
        if way:
            assert move(sim, **ask)["result"]["block_percent"] == 100
        else:
            assert refused(sim, **ask)


def test_d257_a_trick_every_foe_sees(force: Any) -> None:
    force(HIT)
    trick = _skill("flame", "shape")
    for way in (0, 1):
        sim = fight(grown("party_tricks", way, trick), *["strike"] * 3, foes=PACK)
        done = move(sim, move="cast", target="f1", skill=trick, talent=True)
        assert len(marks(done)) == (3 if way else 1)


def test_d257_the_move_a_foe_makes_instead(force: Any) -> None:
    force(MISS)
    ask = {"move": "guard", "talent": True, "talent_target": "f1"}
    for seed in range(1, 7):
        sim = fight(grown("second_thoughts", 1, seed=seed), "heavy", "guard")
        done = move(sim, **ask, talent_says={"second_thoughts": "guard"})
        assert of(done["events"], "talent_used")[0]["intent"] == "guard" and done["result"]["damage"] == 0
    sim = fight(grown("second_thoughts", 1), "heavy", "guard")
    assert "do that already" in refused(sim, **ask, talent_says={"second_thoughts": "heavy"})


def test_d257_its_attack_hits_another_foe(force: Any) -> None:
    force(MISS)
    ask = {"move": "guard", "talent": True, "talent_target": "f1"}
    turned = 0
    for seed in range(1, 12):
        sim = tough(fight(grown("second_thoughts", 2, seed=seed), "guard", "guard"))
        assert "can't be made to hit itself" in refused(sim, **ask, talent_says={"second_thoughts": "f1"})
        done = move(sim, **ask, talent_says={"second_thoughts": "f2"})
        if blows(done):
            turned += 1
            assert blows(done) == {"f2": 1} and done["result"]["damage"] == 0
    assert turned


def test_d257_only_the_foe_attacked_hits_back(force: Any) -> None:
    hurts = []
    for way in (0, 1):
        sim = tough(fight(grown("take_the_hit", way), *["strike"] * 3, foes=PACK))
        hurts.append(move(sim, move="attack", target="f1", talent=True)["result"]["damage"])
    assert hurts[0] > hurts[1] > 0


def test_d257_the_spell_that_hits_every_foe_works_with_no_roll(monkeypatch: pytest.MonkeyPatch) -> None:
    long = next(s for s in DATA.skills if s.id == "cold_wave")
    spell = {"move": "attack", "target": "f1", "skill": long.id}
    for way in (0, 2):
        sim = tough(fight(grown("take_the_hit", way, long.id), "guard", "guard"))
        move(sim, **spell, long="begin")
        armed(sim)
        if not way:
            assert "goes with an attack" in refused(sim, **spell, long="finish", talent=True)
            continue
        no_roll(monkeypatch)
        done = move(sim, **spell, long="finish", talent=True)
        assert done["result"]["outcome"] == "success" and set(blows(done)) == {"f1", "f2"}
        assert "spent" in refused(sim, move="attack", target="f1", talent=True)


def test_d257_every_weaker_foe_guards_too(force: Any) -> None:
    force(MISS)
    for way in (0, 2):
        sim = fight(grown("stare_down", way), "strike", "strike", foes=(ELITE, HOUND))
        done = move(sim, move="guard", talent=True, talent_target="f1")
        assert (done["result"]["damage"] == 0) == bool(way)
        assert len(of(done["events"], "foe_turns")) == bool(way)


def test_d257_the_weakest_first_and_it_works_again() -> None:
    for way, target, again in ((0, "f2", False), (1, "f2", True), (1, "f1", False)):
        sim = fight(grown("open_hand", way), "guard", "guard", foes=(ELITE, HOUND))
        move(sim, move="settle", target=target, talent=True)
        other = next(f.id for f in now(sim).standing)
        ask = {"move": "settle", "target": other, "talent": True}
        if not again:
            assert "spent" in refused(sim, **ask)
            continue
        move(sim, **ask)
        if sim.state.fight is not None:
            assert "spent" in refused(sim, move="settle", target=now(sim).standing[0].id, talent=True)


def test_d257_the_foe_it_settles_owes_an_answer(force: Any) -> None:
    for way in (0, 2):
        sim = fight(grown("open_hand", way), "guard", foes=(HOUND,))
        move(sim, move="settle", target="f1", talent=True)
        force(HIT)
        done = move(sim, move="settle", target="f1")
        assert done["result"]["fight_over"]
        assert skill_growth.owing(sim.state) == (["Ash Hound"] if way else [])
    assert any("owes you one true answer" in line for line in ledger_lines(done["events"], DATA))


def test_d257_the_companion_gets_away_too() -> None:
    for way in (0, 1):
        sim = fight(with_tam("quiet_exit", way), "guard", "guard")
        beside(sim, hits=0)
        done = move(sim, move="flee", talent=True)
        assert bool(of(done["events"], "companion_left_behind")) == (not way)


def test_d257_a_way_back_to_the_fight_that_was_left() -> None:
    for way in (0, 2):
        sim = fight(grown("quiet_exit", way), "guard", "guard")
        move(sim, move="flee", talent=True)
        assert (sim.state.left_fight is not None) == bool(way)


# By themselves ----------------------------------------------------------------------------------------------


def test_d257_the_extra_effect_for_the_companion_or_at_a_cost(force: Any) -> None:
    say = {"move": "attack", "target": "f1", "skill": BOLT}
    for way in (0, 2):
        force(COST)
        sim = tough(fight(grown("warding_hand", way, BOLT), "heavy", "guard"))
        done = move(sim, **say)
        assert bool([p for p in of(done["events"], "form_applied") if p.get("rider")]) == bool(way)
    force(HIT)
    sim = tough(fight(grown("warding_hand", 1, BOLT), "heavy", "guard"))
    aided(sim)
    done = move(sim, **say, talent_says={"warding_hand": "companion"})
    assert of(done["events"], "ally_part") and done["result"]["block_percent"] == 0


STORM = {**HOUND, "affinity": "storm"}


def test_d257_a_borrowed_affinity_kept_or_taken(force: Any) -> None:
    force(HIT)
    hit = {"move": "attack", "target": "f1", "skill": BOLT}
    sim = tough(fight(grown("thief_of_weather", 1, BOLT), "guard", "guard", foes=(STORM, HOUND)))
    sim.emit("element_lent", {"element": "storm", "foe": "f1", "skills": 1})
    done = move(sim, **hit, talent_says={"thief_of_weather": "keep"})
    assert ("f1", "burning") in marks(done) and now(sim).stolen_element == "storm"
    move(armed(sim, "guard"), **hit)
    assert not now(sim).stolen_left
    sim = tough(fight(grown("thief_of_weather", 2, BOLT), "guard", "guard", foes=(STORM, HOUND)))
    done = move(sim, **hit, talent_says={"thief_of_weather": "f1"})
    assert ("f1", "held") in marks(done) and of(done["events"], "element_spent")
    assert "takes a choice" in refused(sim, **hit, talent_says={"thief_of_weather": "f1"})  # Once a fight.


def test_d257_it_saves_the_companion_instead(force: Any) -> None:
    force(MISS)
    for way in (0, 1):
        sim = tough(fight(with_tam("stubborn_heart", way), "heavy", "guard"))
        ally = beside(sim, hits=1, act="cover", roll=1)
        says = {"talent_says": {"stubborn_heart": "companion"}} if way else {}
        done = move(sim, move="guard", **says)
        assert ally.hits_left == way and len(of(done["events"], "last_stand")) == way
    hurt(sim, 100 - 100 * 2 // sim.state.max_hp)
    armed(sim, "heavy")
    now(sim).ally = None
    assert not of(move(sim, move="guard")["events"], "last_stand")  # One use for both.


def test_d257_the_extra_move_goes_to_the_companion_or_comes_with_their_wounds(force: Any) -> None:
    sim = tough(fight(grown("second_wind", 1), "strike", "strike"))
    hurt(sim, 40)
    force(MISS)
    move(sim, move="guard")
    assert now(sim).free_move
    aided(sim, act="strike", roll=1)
    tough(sim)
    armed(sim)
    done = move(sim, move="attack", target="f1", talent_says={"second_wind": "companion"})
    assert "second_move" not in done["result"] and of(done["events"], "companion_hit")  # The foes strike.
    assert blows(done) == {"f1": 2} and not now(sim).free_move  # Their own hit and one more.
    for way in (0, 2):
        sim = tough(fight(grown("second_wind", way), "guard", "guard"))
        aided(sim, hits=1)
        assert bool(of(move(sim, move="guard")["events"], "wind_caught")) == bool(way)


def test_d257_a_miss_takes_one_step_and_the_bonus_lasts(force: Any) -> None:
    for way in (0, 1, 2):
        sim = tough(fight(grown("follow_through", way), "guard", "guard"), 30)
        force(HIT)
        for _ in range(2):
            move(armed(sim, "guard"), move="attack", target="f1")
        assert streak(sim.state) == 10
        if way == 2:
            tough(fight(ended(sim), "guard", "guard"))
            assert streak(sim.state) == 10
            ended(sim)
            rested(sim, "short_rest")
            fight(sim, "guard", "guard")
            assert streak(sim.state) == 0
            continue
        force(MISS)
        move(armed(sim, "guard"), move="attack", target="f1")
        assert streak(sim.state) == (5 if way else 0)


def streak(state: GameState) -> int:
    assert state.fight is not None
    return state.fight.of_talent(state.talents[0].id).streak


def test_d257_a_guards_bonus_for_the_companion_or_after_part_of_a_block(force: Any) -> None:
    for way in (0, 2):
        sim = tough(fight(grown("turned_edge", way), "heavy", "strike"))
        force(COST)
        done = move(sim, move="guard")
        assert done["result"]["damage"] and 0 < done["result"]["block_percent"] < 100
        assert now(sim).of_talent("turned_edge").riposte == bool(way)
    sim = tough(fight(grown("turned_edge", 1), "strike", "strike"))
    aided(sim)
    say = {"move": "attack", "target": "f1", "talent_says": {"turned_edge": "companion"}}
    assert "no bonus ready" in refused(sim, **say)
    force(HIT)
    now(sim).ally = None
    move(sim, move="guard")
    aided(sim)
    asked = {"stat": "vigor", "move": "attack", "target": "f1"}
    assert "Mine" in dict(check_terms(sim.state, DATA, asked).found)
    assert "Mine" not in dict(
        check_terms(sim.state, DATA, {**asked, "talent_says": say["talent_says"]}).found
    )
    done = move(armed(sim), **say)
    assert of(done["events"], "ally_part")[0]["amount"] == 10


def test_d257_the_shade_guards_the_companion(force: Any) -> None:
    force(MISS)
    for way in (0, 1):
        sim = tough(fight(grown("grave_gleaner", way), "strike", "guard"))
        sim.emit("shade_raised", {"name": "Mine"})
        ally = aided(sim, hits=3, act="cover", roll=1)
        now(sim).shades = 1
        says = {"talent_says": {"grave_gleaner": "companion"}} if way else {}
        done = move(sim, move="attack", target="f2", **says)
        if way:
            assert ally.hits_left == 3 and done["result"]["damage"] == 0 and not now(sim).shades


def test_d257_the_bad_result_hits_a_foe(force: Any) -> None:
    force(HIT)
    bad = 0
    for seed in range(1, 40):
        sim = tough(fight(grown("loose_magic", 1, BOLT, seed=seed), "guard", "guard"))
        done = move(sim, move="attack", target="f1", skill=BOLT)
        if of(done["events"], "wild_rolled")[0]["bad"]:
            bad += 1
            assert not of(done["events"], "effect_applied")
            size = -(-sim.state.max_hp * 15 // 100)  # What the character would have lost.
            assert [h["damage"] for h in of(done["events"], "foe_hit") if h["foe"] == "f2"] == [size]
    assert bad


def test_d257_the_next_wild_result_is_seen(force: Any) -> None:
    force(HIT)
    sim = grown("loose_magic", 2, BOLT)
    with pytest.raises(Rejected, match="in a fight"):
        adapted_talents.command(sim, "magic")
    tough(fight(sim, "guard", "guard"))
    before = len(sim.events)
    adapted_talents.command(sim, "magic")
    shown = " ".join(ledger_lines(sim.events[before:], DATA))
    with pytest.raises(Rejected, match="once"):
        adapted_talents.command(sim, "magic")
    done = move(sim, move="attack", target="f1", skill=BOLT)
    assert of(done["events"], "wild_rolled")[0]["text"] in shown


def test_d257_the_two_rivers_are_chosen_once_a_rest() -> None:
    sim = grown("two_rivers", 1, "cinder_shot")
    sim.state.affinities = {"flame": 1, "frost": 1, "iron": 1}
    sim.state.affinity_values = {"flame": 9, "frost": 5, "iron": 1}
    row = next(s for s in DATA.skills if s.id == "cinder_shot")
    assert set(magic.skill_affinities(sim.state, DATA, row)) == {"flame", "frost"}
    with pytest.raises(Rejected, match="name two"):
        adapted_talents.command(sim, "iron")
    adapted_talents.command(sim, "iron and flame")
    assert set(magic.skill_affinities(sim.state, DATA, row)) == {"flame", "iron"}
    with pytest.raises(Rejected, match="since the last full rest"):
        adapted_talents.command(sim, "iron and frost")
    rested(sim, "rest")
    adapted_talents.command(sim, "iron and frost")
    assert magic.skill_affinities(sim.state, DATA, row) == ["flame"]


def test_d257_a_held_attack_leaves_its_mark(force: Any) -> None:
    force(HIT)
    for way in (0, 1):
        sim = grown("spell_in_hand", way, FROST)
        sim.emit("spell_held", {"skill": FROST})
        tough(fight(sim, "guard", "guard"))
        done = move(sim, move="attack", target="f1", skill=FROST, talent=True)
        assert bool(marks(done)) == bool(way)


def test_d257_the_companion_lets_the_held_spell_go(force: Any) -> None:
    force(HIT)
    long = next(s for s in DATA.skills if s.id == "cold_wave")
    for way in (1, 2):
        sim = grown("spell_in_hand", way, FROST, long.id)
        sim.emit("spell_held", {"skill": FROST})
        tough(fight(sim, "guard", "guard"))
        aided(sim)
        move(sim, move="attack", target="f1", skill=long.id, long="begin")
        ask = {"move": "attack", "target": "f1", "skill": FROST, "talent": True}
        move(sim, **ask, **({"talent_says": {"spell_in_hand": "companion"}} if way == 2 else {}))
        assert (casting.building(sim.state) is not None) == (way == 2)


# The affinities' own things ---------------------------------------------------------------------------------


def ways(sim: Simulation, talent: str, way: int) -> Simulation:
    if way:
        talents.grow(sim, talent, way)
    return sim


def test_d257_which_affinity_starts_a_step_in() -> None:
    sim = ways(give(awake("heat_burst", "deep_chill"), "head_start"), "head_start", 2)
    sim.emit("own_carried", {"paths": ["fire", "cold"]})
    with pytest.raises(Rejected, match="name one of"):
        adapted_talents.command(sim, "song")
    adapted_talents.command(sim, "frost")
    fight(sim, "strike", "strike")
    assert stocks(sim) == {"cold": 1}


@pytest.mark.parametrize("way", [0, 2])
def test_d257_the_free_joined_skill_has_no_wait(force: Any, way: int) -> None:
    force(HIT)
    sim = ways(holding("free_combination", "molten_blade", "cinder_shot"), "free_combination", way)
    attack(sim, "molten_blade")
    assert bool(sim.state.cooldowns.get("molten_blade")) == (not way)


@pytest.mark.parametrize("way", [0, 2])
def test_d257_any_skill_again(force: Any, way: int) -> None:
    force(HIT)
    sim = ways(holding("repeat_combination", "molten_blade", "cinder_shot"), "repeat_combination", way)
    sim.state.cooldowns["cinder_shot"] = 2
    ask = {"move": "attack", "target": "f1", "stat": "vigor", "skill": "cinder_shot", "talent": True}
    if way:
        assert blows(move(armed(sim), **ask))
    else:
        assert "uses a joined skill" in refused(sim, **ask)


@pytest.mark.parametrize("way", [0, 1])
def test_d257_a_foes_miss_moves_it_a_step(force: Any, way: int, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    sim = ways(holding("learn_from_misses", "heat_burst"), "learn_from_misses", way)
    monkeypatch.setattr("pantheon.engine.effects.missing", lambda *_: [now(sim).foes[1]], raising=False)
    said = own_talents.dodged(sim)
    assert bool(said) == bool(way) and stocks(sim) == ({"heat": 1} if way else {})


@pytest.mark.parametrize("way", [0, 2])
def test_d257_a_failed_attack_still_leaves_its_mark_once(force: Any, way: int) -> None:
    force(MISS)
    sim = ways(holding("learn_from_misses", "heat_burst", FROST), "learn_from_misses", way)
    seen = []
    for _ in range(2):
        sim.state.cooldowns = {}
        seen.append(bool(marks(attack(sim, FROST))))
    assert seen == [bool(way), False]


def test_d257_empty_reserves_last_a_turn_more_and_help_tricks(force: Any) -> None:
    force(HIT)
    asked = {"move": "attack", "target": "f1", "stat": "vigor"}
    for way in (0, 1):
        sim = ways(holding("empty_reserves", "heat_burst", "cinder_shot"), "empty_reserves", way)
        attack(sim, "cinder_shot")
        assert stocks(sim)["heat"] == 1  # Building again.
        assert ("Mine" in dict(check_terms(sim.state, DATA, asked).found)) == bool(way)
        attack(sim)
        setting(sim, "heat", 1)
        assert "Mine" not in dict(check_terms(sim.state, DATA, asked).found)
    for way in (0, 2):
        sim = ways(holding("empty_reserves", "heat_burst"), "empty_reserves", way)
        found = dict(check_terms(sim.state, DATA, {**asked, "move": "settle", "stat": "presence"}).found)
        assert ("Mine" in found) == bool(way)


def test_d257_plain_attacks_and_harmless_skills_feed_it(force: Any) -> None:
    force(HIT)
    ward = _skill("frost", "ward")
    for way in (0, 1, 2):
        sim = ways(holding("shared_power", "heat_burst", ward), "shared_power", way)
        attack(sim)
        assert stocks(sim).get("heat", 0) == (way == 1)
        sim = ways(holding("shared_power", "heat_burst", ward), "shared_power", way)
        move(armed(sim), move="guard", skill=ward)
        assert stocks(sim).get("heat", 0) == (way == 2)


def test_d257_heal_the_companion_instead(force: Any) -> None:
    from pantheon.engine.own.parts import note
    from tests.engine.own.test_own_talents import starts

    force(HIT)
    sim = ways(holding("heal_instead", starts("hidden")), "heal_instead", 1)
    note(sim, "hidden", 1)
    ask = {"move": "attack", "target": "f1", "stat": "vigor", "talent": True}
    say = {**ask, "talent_says": {"heal_instead": "companion"}}
    ally = aided(sim, hits=1)
    assert "HP is full" in refused(sim, **ask)
    done = move(armed(sim), **say)
    assert ally.hits_left == 2 and "gets back 1 hit" in done["result"]["summary"]


@pytest.mark.parametrize("way", [0, 2])
def test_d257_what_is_held_heals_as_a_fight_is_won(force: Any, way: int) -> None:
    force(HIT)
    sim = ways(holding("heal_instead", "heat_burst", foes=(HOUND,), hits=1), "heal_instead", way)
    setting(sim, "heat", 2)
    hurt(sim, 50)
    done = attack(sim)
    assert done["result"]["fight_over"]
    healed = [
        p for p in of(done["events"], "effect_applied") if p["kind"] == "heal" and p["reason"] == "Mine"
    ]
    assert len(healed) == bool(way)


@pytest.mark.parametrize("way", [0, 2])
def test_d257_all_of_it_carries_over_once_a_day(way: int) -> None:
    sim = ways(holding("carry_over", "heat_burst"), "carry_over", way)
    kept = []
    for _ in range(2):
        setting(sim, "heat", 3)
        fight(ended(sim), "strike", "strike")
        kept.append(stocks(sim)["heat"])
    assert kept == ([3, 1] if way else [1, 1])


# The adapted ones -------------------------------------------------------------------------------------------


def test_d257_the_spark_is_placed_and_may_stay(force: Any) -> None:
    force(HIT)
    snare = {"move": "cast", "target": "f1", "skill": WAITS[0], "talent": True}
    sim = only(mixed(grown("moving_spark", 1, *WAITS), "shadow", "frost"), "shadow", "frost")
    adapted_talents.command(sim, "frost")
    tough(fight(sim, "guard", "guard"))
    sim.state.cooldowns[WAITS[0]] = 2
    assert "sits in Frost" in refused(sim, **snare)
    with pytest.raises(Rejected, match="outside a fight"):
        adapted_talents.command(sim, "shadow")
    sim = only(mixed(grown("moving_spark", 2, *WAITS), "shadow", "frost"), "shadow", "frost")
    tough(fight(sim, "guard", "guard"))
    for stays in (True, False):
        sim.state.cooldowns[WAITS[0]] = 2
        where = "shadow" if stays else "frost"
        if stays:
            assert "where the spark goes next" in refused(sim, **snare)
        move(armed(sim, "guard"), **snare, talent_affinity=where)
        assert sim.state.skill_notes.get("moving_spark", {}).get("at", "shadow") == where


FIRST = ("ember_brand", "frostbite_cut", "tempered_edge")


def _row(way: int) -> Simulation:
    return tough(fight(grown("three_in_a_row", way, *FIRST), "guard", "guard"), 40)


def _use(sim: Simulation, skill: str | None) -> str:
    sim.state.cooldowns = {}
    more = {"move": "attack", "target": "f1", "skill": skill} if skill else {"move": "guard"}
    return str(move(armed(sim, "guard"), stat="vigor", **more)["result"]["outcome"])


def test_d257_a_plain_turn_may_stand_in_the_row(force: Any) -> None:
    force(MISS)
    for way in (0, 1):
        sim = _row(way)
        for skill in (FIRST[0], None, FIRST[1]):
            _use(sim, skill)
        assert _use(sim, FIRST[2]) == ("triumph" if way else "failure")
    sim = _row(1)
    for skill in (FIRST[0], None, None, FIRST[1]):
        _use(sim, skill)
    assert _use(sim, FIRST[2]) == "failure"  # One turn, not two.


def test_d257_the_third_begins_the_next_row(force: Any) -> None:
    force(MISS)
    for way in (0, 2):
        sim = _row(way)
        got = [_use(sim, skill) for skill in (*FIRST, *FIRST, *FIRST)]
        assert [n for n, o in enumerate(got) if o == "triumph"] == ([2, 4] if way else [2])


def test_d257_battle_medic_on_top_and_against_strain(force: Any) -> None:
    force(MISS)
    sim = tough(fight(grown("battle_medic", 0), "guard", "guard"))
    hurt(sim, 60)
    assert "goes with talent" in refused(sim, move="guard", talent=True)
    sim = tough(fight(grown("battle_medic", 1), "guard", "guard"))
    hurt(sim, 60)
    before = sim.state.hp
    done = move(sim, move="attack", target="f1", talent=True)
    assert sim.state.hp - before == -(-sim.state.max_hp * 9 // 100) and of(done["events"], "check_resolved")
    sim = fight(grown("battle_medic", 2), "guard", "guard")
    sim.state.exhausted = True
    done = move(sim, move="talent", talent=True)
    assert not sim.state.exhausted and "ends the exhaustion" in done["result"]["summary"]


def test_d257_cutting_words_for_all_or_at_once(force: Any) -> None:
    force(MISS)
    ask = {"move": "guard", "talent": True, "talent_target": "f1"}
    sim = fight(grown("cutting_words", 1), "strike", "strike")
    move(sim, **ask)
    assert all(adapted_talents.goaded(sim.state, f) for f in now(sim).foes)
    for way in (0, 2):
        sim = fight(grown("cutting_words", way), "heavy", "guard")
        done = move(sim, **ask)
        plain = next(i for i in DATA.combat.intents if i.id == "strike")
        assert len(of(done["events"], "foe_turns")) == bool(way)
        if way:
            assert of(done["events"], "foe_turns")[0]["intent"] == plain.id


def test_d257_second_targets_mark_and_the_companions_miss(force: Any) -> None:
    force(MISS)
    for way in (0, 1):
        sim = tough(fight(grown("second_target", way, "water_lash", FROST), "guard", "strike"))
        done = move(sim, move="attack", target="f1", skill=FROST)
        assert ("f2" in {f for f, _ in marks(done)}) == bool(way)
    for way in (0, 2):
        sim = tough(fight(grown("second_target", way), "strike", "strike"))
        aided(sim)
        done = move(sim, move="guard")
        assert len(blows(done)) == bool(way) and len(of(done["events"], "talent_used")) == bool(way)


def test_d257_a_burnt_skill_after_a_short_rest_and_a_push_on_empty(force: Any) -> None:
    row = next(s for s in DATA.skills if s.id == BOLT)
    for way in (0, 1):
        sim = grown("push_your_luck", way, BOLT)
        limits.burn(sim, row, "x")
        rested(sim, "short_rest")
        assert limits.burnt(sim.state) == ([] if way else [BOLT])
    force(HIT)
    sim = tough(fight(grown("push_your_luck", 2, BOLT), "guard", "guard"))
    sim.state.mana_spent = sim.state.max_mana - 2
    ask = {"move": "attack", "target": "f1", "skill": BOLT}
    assert "than is left" in refused(sim, **ask) or "too little" in refused(sim, **ask)
    done = move(sim, **ask, talent=True)
    assert spent(done) == 2 and sim.state.mana == 0


def test_d257_the_rolls_change_places() -> None:
    sim = tough(fight(grown("know_the_outcome", 2), "guard", "guard"))
    ally = Ally(npc="tam", name="Tam", style="shield", tier=1, hits_left=3, act="strike")
    now(sim).ally = ally
    adapted_talents.command(sim, "look")
    mine, theirs = adapted_talents.next_roll(sim.state), now(sim).talent_marks[adapted_talents.ALLY_NEXT]
    adapted_talents.command(sim, "swap")
    done = move(sim, move="attack", target="f1")
    (rolled,) = of(done["events"], "check_resolved")
    assert mine and rolled["roll"] == theirs and not now(sim).talent_marks.get(adapted_talents.ALLY_NEXT)
    with pytest.raises(Rejected, match="must have been seen"):
        adapted_talents.command(sim, "swap")


def test_d257_a_weakness_of_the_whole_kind_until_a_full_rest(force: Any) -> None:
    force(HIT)
    for way in (0, 1):
        sim = tough(fight(grown("make_a_weakness", way, BOLT), *["guard"] * 2, foes=(HOUND, HOUND)))
        flame = next(iter(sim.state.affinities))
        ask = {"move": "guard", "talent": True, "talent_target": "f1", "talent_affinity": flame}
        move(sim, **ask)
        weak = [bool(f.own.get(magic.WEAK + flame)) for f in now(sim).foes]
        assert weak == [True, bool(way)]
        fight(ended(sim), "guard", "guard", foes=(HOUND, HOUND))
        assert [bool(f.own.get(magic.WEAK + flame)) for f in now(sim).foes] == [bool(way)] * 2
        ended(sim)
        rested(sim, "rest")
        fight(sim, "guard", "guard")
        assert not now(sim).foes[0].own


def test_d257_magic_hurts_the_companion_less_and_healing_heals_all(force: Any) -> None:
    force(MISS)
    for way in (0, 1):
        sim = tough(fight(grown("distrust_magic", way), "heavy", "guard", foes=(STORM, HOUND)))
        ally = aided(sim, hits=3, act="cover", roll=1)
        move(sim, move="attack", target="f2")
        assert 3 - ally.hits_left == 2 - way
    healed = []
    mend = next(s for s in DATA.skills if s.form == "mend" and s.rarity == "common" and s.pool == "mana")
    force(HIT)
    for way in (0, 2):
        sim = tough(fight(grown("distrust_magic", way, mend.id), "guard", "guard"))
        hurt(sim, 80)
        done = move(sim, move="cast", target="self", skill=mend.id)
        healed.append(sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "heal"))
    assert healed[1] > healed[0]


def test_d257_a_second_flaws_gift_without_the_flaw() -> None:
    sim = grown("a_useful_curse", 2)
    adapted_talents.command(sim, "limp")
    assert not adapted_talents.gives(sim.state, DATA, "loud")
    adapted_talents.command(sim, "loud")
    assert adapted_talents.gives(sim.state, DATA, "loud") and adapted_talents.gives(sim.state, DATA, "limp")
    assert adapted_talents.curse(sim.state, DATA) == "limp"
    with pytest.raises(Rejected, match="for good"):
        adapted_talents.command(sim, "pale")
    fight(sim, "guard", "guard")
    assert all("frightened" in f.conditions for f in now(sim).foes)


# All of them ------------------------------------------------------------------------------------------------


def test_d257_every_built_way_is_tried_here() -> None:
    """A way that is offered and does nothing would cheat the player. They name each Talent tried."""
    from pathlib import Path

    assert DATA.talent_growth is not None
    names = ("test_new_talents_d257.py", "test_outside_feats_d257.py")
    files = [Path(__file__), *(Path(__file__).with_name(n) for n in names)]
    text = "".join(f.read_text(encoding="utf-8") for f in files)
    for key, pair in DATA.talent_growth.ways.items():
        if any(w.built for w in pair):
            assert any(t.id in text for t in TALENTS.values() if t.rule_key == key), key


def test_d257_no_way_gives_a_second_use_of_what_saves_a_fight() -> None:
    assert not [t for t in TALENTS.values() if t.kind == "last_stand" and t.params["saves"] > 1]
    sim = fight(grown("stubborn_heart", 1), "guard")
    assert talent_ways.options(sim.state, DATA, of_id(sim.state, DATA, "stubborn_heart")) == {
        "companion": "this turn it saves the companion, not the character"
    }
    assert blow_percent(sim.state, DATA, now(sim).foes[0]) == 0
