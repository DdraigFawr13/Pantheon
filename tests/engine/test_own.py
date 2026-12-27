"""What each affinity has that no other does (docs/specs/affinity-own.md J1, J2, J3, J6; MP3, D-199).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import affinity, own, progression, usable
from pantheon.engine.checks import Outcome
from pantheon.engine.progression import pick_skill, random_skill_shard
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import sheet_words, skill_words
from pantheon.world.loader import _effect_problems, _magic_problems
from pantheon.world.schemas import GameData, OwnThing
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_play_types import counts
from tests.engine.test_play_types_outside import no, offers, older, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
NAMES, CLASSES = set(DATA.affinities.all_named()), {c.id for c in DATA.classes}
WIND = ("leave_the_ground", "stoop", "crashing_winds")


def awake(*skills: str, data: GameData = DATA) -> Simulation:
    """A character on the affinity rules who holds these skills besides the rite's."""
    sim = made()
    sim.rules = replace(CANON, data=data)
    for skill in skills:
        rarity = next(s.rarity for s in data.skills if s.id == skill)
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": rarity})
    return sim


def facing(
    *skills: str, foes: tuple[dict[str, Any], ...] = (BRUTE,), speed: int = 0, hits: int = 9
) -> Simulation:
    """A fight, with `speed` momentum held, whose first foe has `hits` left."""
    sim = fight(awake(*skills), *["strike"] * len(foes), foes=foes)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = hits
    if speed:
        sim.emit("count_changed", {"count": "momentum", "to": speed, "tag": "set by the test"})
    return sim


def momentum(sim: Simulation) -> int:
    return counts(sim).get("momentum", 0)


def struck(done: dict[str, Any], foe: str = "f1") -> int:
    return sum(h["hits"] for h in of(done["events"], "foe_hit") if h["foe"] == foe)


def attack(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    return move(armed(sim), move="attack", target="f1", **({"skill": skill} if skill else {}))


def told(done: dict[str, Any]) -> list[str]:
    """What the Ledger says of the counts, which the turn's words say too."""
    tags = [e["tag"] for e in of(done["events"], "count_changed")]
    assert all(t in ledger_lines(done["events"], DATA) for t in tags)
    assert all(f"{t}." in done["result"]["summary"] for t in tags)
    return tags


# J1: the offer ----------------------------------------------------------------------------------------------

MOMENTUM = next(t for t in DATA.own_things if t.id == "momentum")
DARK = MOMENTUM.model_copy(  # A thing only the tests have, of an affinity that has none yet.
    update={
        "id": "dark",
        "affinity": "shadow",
        "stock": None,
        "skills": ("unseen",),
        "offer": ("unseen",),
        "older": (),
    }
)
GALE = MOMENTUM.model_copy(  # And a second one for Wind.
    update={
        "id": "gale",
        "order": 2,
        "older": (),
        "name": "Gale",
        "stock": None,
        "skills": ("winded",),
        "offer": ("winded",),
        "text": "It blows.",
    }
)


# The data with no joined skill, whose offers and paths these tests are not about (`own/test_joined.py`).
ALONE = DATA.model_copy(update={"skills": tuple(s for s in DATA.skills if s.joins is None)})


def saved(*things: OwnThing) -> Simulation:
    """A character from before MP3: Shadow and Wind have made their first offers, and none waits. The Water
    it was born to has made its own path's offer already, so the tests read Shadow's and Wind's alone."""
    sim = older(innate_affinity="tide")
    for name in ("shadow", "wind"):
        if name not in sim.state.affinities:
            sim.emit("affinity_woke", {"affinity": name, "value": 13, "rank": 1, "reason": "test"})
    data = ALONE.model_copy(update={"own_things": things or DATA.own_things})
    sim.rules = replace(sim.rules, data=data)
    sim.state.style_offered = [*sorted(DATA.affinity_rules.style_offer), "own:tide"]
    sim.state.style_offered += [f"{a}:2" for a in DATA.affinity_rules.second_offer]
    return sim


def rested(sim: Simulation) -> list[list[str]]:
    """What a full rest offers of the paths. The one for life outside fights that stands beside them is left
    out here: `test_skill_offers_d242.py` has it."""
    start = len(sim.events)
    rest(sim)
    data = sim.rules.data
    beside = {s.id for s in data.skills_on(True) if usable.outside(data, s)}
    return [[s for s in offer if s not in beside] for offer in offers(sim, start)]


def test_a_saved_character_gets_one_own_offer_each() -> None:
    sim = saved(DARK, MOMENTUM)
    dark, sky = rested(sim)
    assert dark == ["unseen"] and sorted(sky) == ["leave_the_ground", "stoop"]
    assert {"own:dark", "own:momentum"} <= set(sim.state.style_offered)
    pick_skill(sim, "unseen")
    pick_skill(sim, "stoop")
    assert rested(sim) == []  # Once ever.


def test_an_affinity_may_have_several_own_things(force: Any) -> None:
    sim = saved(MOMENTUM, GALE)  # One offer holds what both paths offer, as neither is started.
    (offer,) = rested(sim)  # Two of the three: the third place is for life outside fights (D-242).
    assert len(offer) == 2 and set(offer) < {"leave_the_ground", "stoop", "winded"}
    assert "own:momentum" in sim.state.style_offered and "own:gale" not in sim.state.style_offered
    data = ALONE.model_copy(update={"own_things": (GALE, MOMENTUM)})
    assert _magic_problems(data, NAMES, CLASSES) == []
    sim = awake("stoop", "winded", data=data)
    rows = {s.id: s for s in DATA.skills}
    assert "Momentum (carried): Each turn" in sheet_words(sim.state, data, rows["stoop"])
    assert sheet_words(sim.state, data, rows["winded"]).endswith(". Gale (carried): It blows.")
    fight(sim, "strike", foes=(BRUTE,))
    force(HIT)
    attack(sim)
    assert momentum(sim) == 1  # Each runs for itself.


def test_the_own_offer_waits_for_an_open_offer_that_holds_its_skills() -> None:
    sim = saved(DARK, MOMENTUM)
    sim.emit("skill_offered", {"level": 0, "options": ["hard_gust", "stoop", "winded"], "taught": True})
    assert rested(sim) == [["unseen"]] and "own:momentum" not in sim.state.style_offered
    pick_skill(sim, "stoop")
    assert rested(sim) == [["leave_the_ground"]] and "own:momentum" in sim.state.style_offered


def test_one_with_nothing_left_to_learn_gets_no_own_offer() -> None:
    sim = saved(MOMENTUM)
    for skill in ("leave_the_ground", "stoop"):
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    assert rested(sim) == [] and "own:momentum" in sim.state.style_offered


def watch(monkeypatch: pytest.MonkeyPatch, sim: Simulation) -> list[tuple[str, ...]]:
    """The pools the next draws pick from."""
    seen: list[tuple[str, ...]] = []

    def watched(stream: str, pool: tuple[str, ...], n: int) -> tuple[str, ...]:
        seen.append(pool)
        return pool[:n]

    monkeypatch.setattr(sim.rng, "choose_distinct", watched)
    return seen


def test_a_skill_that_needs_another_waits_for_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """As if Crashing Winds needed Dive Strike."""
    rows = tuple(
        s.model_copy(update={"needs": "stoop"}) if s.id == "crashing_winds" else s for s in DATA.skills
    )
    data = DATA.model_copy(update={"skills": rows})
    sim = awake(data=data)
    crashing = next(s for s in rows if s.id == "crashing_winds")
    why = "Crashing Winds needs Dive Strike first"
    assert affinity.closed_to(sim.state, data, crashing) == why
    assert affinity.learn_refusal(sim.state, data, crashing, "uncommon") == why
    seen = watch(monkeypatch, sim)
    random_skill_shard(sim, "wind", "uncommon", "test")
    sim.emit("skill_gained", {"skill": "stoop", "rank": 1, "rarity": "common"})
    random_skill_shard(sim, "wind", "uncommon", "test")
    assert ["crashing_winds" in pool for pool in seen] == [False, True]


def test_no_class_character_is_given_an_own_skill(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = character(rules=CANON)
    kept = [s for s in DATA.skills if s.affinity_only]
    assert {s.id for s in kept} >= {"stoop", "crashing_winds", "wind_catch", "slip_away"}
    for skill in kept:
        assert affinity.closed_to(sim.state, DATA, skill) == f"{skill.name} is only for the affinity rules"
        assert skill.id not in affinity.shard_skills(sim.state, DATA, str(skill.affinity), skill.rarity)
    assert "only for the affinity rules" in no(sim, "buy_shard", skill="stoop", reason="a shard")
    seen = watch(monkeypatch, sim)
    progression.offer_taught_skill(sim, "wind")
    assert "winded" in seen[0] and "stoop" not in seen[0]


# J2: Wind's momentum ----------------------------------------------------------------------------------------


def test_wind_own_thing(force: Any) -> None:
    force(HIT)
    sim = facing("stoop")
    assert momentum(sim) == 0
    said = [told(attack(sim)) for _ in range(4)]  # Fills: a turn with an attack in it adds 1, up to 3.
    assert said == [["Momentum: 1 of 3"], ["Momentum: 2 of 3"], ["Momentum: 3 of 3"], []]
    assert "Momentum 3 of 3" in _panel(sim.state)["effects"]
    guarded = move(armed(sim), move="guard")  # Lost: on guard, all of it.
    assert told(guarded) == ["You lose your speed. Momentum: 0 of 3"]


def test_a_miss_adds_too_and_a_blow_that_hurts_costs_1(force: Any) -> None:
    force(MISS)
    sim = facing("stoop", speed=3)
    assert told(attack(sim)) == ["The blow slows you. Momentum: 2 of 3"]
    assert told(attack(sim)) == []  # 1 gained and 1 lost.
    sim = facing("stoop")
    done = move(armed(sim, "guard"), move="attack", target="f1")  # A miss that no blow answers.
    assert told(done) == ["Momentum: 1 of 3"]


@pytest.mark.parametrize(("speed", "less"), [(0, 0), (1, 10), (2, 20), (3, 30)])
def test_each_momentum_takes_10_percent_off_the_blows(force: Any, speed: int, less: int) -> None:
    force(MISS)
    whole = move(armed(facing("hard_gust"), "heavy"), move="attack", target="f1")
    done = move(armed(facing("stoop", speed=speed), "heavy"), move="attack", target="f1")
    paid, full = damage(done["events"]), damage(whole["events"])
    assert abs(paid - full * (100 - less) / 100) <= 1 and (paid < full) == bool(less)
    assert (f"Momentum: blows hurt {less} % less." in done["result"]["summary"]) == bool(less)


def test_a_step_is_motion_and_a_turn_adds_once(force: Any) -> None:
    force(HIT)
    sim = facing("stoop", "in_and_out", speed=1)
    move(armed(sim), move="flee", skill="in_and_out")  # Wind Dash leaves a second move.
    assert momentum(sim) == 1  # The turn is not over.
    move(sim, move="guard")
    assert momentum(sim) == 2  # A step, then a guard: it moved.
    assert sim.state.fight is not None and sim.state.fight.first_act == ""
    sim.state.cooldowns.clear()
    move(armed(sim), move="flee", skill="in_and_out")
    attack(sim)
    assert momentum(sim) == 3


def test_standing_still_loses_it_and_a_flight_that_fails_does_not(force: Any) -> None:
    force(HIT)
    sim = facing("stoop", "lee_side", speed=3)
    move(armed(sim), move="guard", skill="lee_side")  # A ward is a guard.
    assert momentum(sim) == 0
    still = [own.act_of(m, None) for m in ("cast", "item", "study", "settle")]
    assert still == ["still"] * 4
    sim = facing("stoop", speed=2)
    assert sim.state.fight is not None
    own.end(sim, "still", 0)
    assert momentum(sim) == 0
    force(MISS)
    sim = facing("stoop", speed=2)
    move(armed(sim, "guard"), move="flee")
    assert momentum(sim) == 2


def test_in_the_air_a_guard_keeps_it(force: Any) -> None:
    force(HIT)
    sim = facing(*WIND, speed=2)
    move(armed(sim), move="guard", skill="leave_the_ground")
    move(armed(sim), move="guard")
    assert momentum(sim) == 2
    force(MISS)
    assert told(move(armed(sim), move="guard")) == ["The blow slows you. Momentum: 1 of 3"]


def test_wind_own_skills(force: Any) -> None:
    # Dive Strike spends what the foe needs, and the turn still adds its 1.
    force(HIT)
    done = attack(facing(*WIND, speed=3, hits=3), "stoop")
    assert struck(done) == 3 and of(done["events"], "count_changed")[0]["to"] == 1
    # Crashing Winds: all of it, for 1 hit more, and every foe falls.
    sim = facing(*WIND, foes=(BRUTE, {**BRUTE, "name": "Cur"}, HOUND), speed=3)
    done = attack(sim, "crashing_winds")
    assert struck(done) == 2 and of(done["events"], "count_changed")[0]["to"] == 0
    assert of(done["events"], "skill_spent")[0]["cost"] == 16
    assert sim.state.fight is not None
    assert all(f.conditions["prone"] >= 1 for f in sim.state.fight.standing)
    # With none it is a plain hit, not refused; a miss spends none.
    done = attack(facing(*WIND), "crashing_winds")
    assert struck(done) == 1 and of(done["events"], "condition_applied") == []
    force(MISS)
    sim = facing(*WIND, speed=2)
    done = attack(sim, "crashing_winds")
    assert struck(done) == 0 and of(done["events"], "condition_applied") == [] and momentum(sim) == 2


def test_a_hit_a_guard_takes_spends_none(force: Any) -> None:
    force(HIT)
    sim = facing(*WIND, speed=1)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="crashing_winds")
    assert struck(done) == 0 and of(done["events"], "condition_applied") == [] and momentum(sim) == 2


def test_no_momentum_moves_once_downed_or_away(force: Any) -> None:
    force(MISS)
    sim = facing(*WIND, speed=3)
    sim.state.wounds = sim.state.max_hp - 1
    done = attack(sim)
    assert sim.state.downed and of(done["events"], "count_changed") == []
    force(HIT)
    done = move(armed(facing(*WIND, speed=3)), move="flee")
    assert of(done["events"], "fight_ended") and of(done["events"], "count_changed") == []


# J3: off for everyone else ----------------------------------------------------------------------------------


def on_class_rules() -> Simulation:
    return character("in_and_out", *WIND, rules=CANON)


def without_one() -> Simulation:
    return awake("in_and_out", "hard_gust")


@pytest.mark.parametrize("who", [on_class_rules, without_one])
def test_own_things_stay_off(force: Any, who: Callable[[], Simulation]) -> None:
    def played(data: GameData) -> list[tuple[str, dict[str, Any]]]:
        sim = who()
        sim.rules = replace(CANON, data=data)
        fight(sim, "strike", foes=(BRUTE,))
        start = len(sim.events)
        force(HIT)
        move(armed(sim), move="flee", skill="in_and_out")
        move(sim, move="guard")
        force(MISS)
        attack(sim)
        return sim.events[start:]

    now, before = played(DATA), played(DATA.model_copy(update={"own_things": ()}))
    assert now == before and of(now, "count_changed") == []
    assert ["act" in e for e in of(now, "extra_move_granted")] == [False]


# J6: saves --------------------------------------------------------------------------------------------------


def test_old_fights_have_no_own_state(force: Any) -> None:
    sim = facing(*WIND)
    assert sim.state.fight is not None
    old = sim.state.fight.model_dump()
    del old["first_act"]
    old["counts"] = {"height": 2}  # The count Take Flight built before MP3.S1.
    sim.state.fight = Fight.model_validate(old)
    assert sim.state.fight.first_act == ""
    assert not any("eight" in chip for chip in _panel(sim.state)["effects"])
    force(HIT)
    attack(sim, "stoop")  # It plays on from there.
    assert momentum(sim) == 1


# What the player reads --------------------------------------------------------------------------------------


def test_the_rule_is_said_once_on_the_sheet_and_at_a_pick() -> None:
    sim = awake("stoop", "crashing_winds")
    rule = "Each turn you attack or use a Move skill, hit or miss, you gain 1 momentum, up to 3."
    assert f"Momentum: {rule}" in skill_words(sim.state, DATA, "stoop")
    said = [sheet_words(sim.state, DATA, s) for s in DATA.skills if s.id in ("stoop", "crashing_winds")]
    assert [rule in words for words in said] == [True, False]
    assert rule not in skill_words(character("stoop", rules=CANON).state, DATA, "stoop")
    words = skill_words(sim.state, DATA, "crashing_winds")
    assert "spends all your momentum for +1 hit and every foe is prone (2)" in words
    assert "guarding costs you no momentum" in skill_words(awake(*WIND).state, DATA, "leave_the_ground")


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"affinity": "fog"}, "own thing momentum: unknown affinity fog"),
        ({"stock": "fog"}, "own thing momentum: unknown count fog"),
        ({"short": ""}, "own thing momentum: short must be one line without numbers"),
        ({"short": "Gain 1."}, "own thing momentum: short must be one line without numbers"),
        ({"skills": ("unseen",)}, "own thing momentum: unseen is not a wind skill"),
        ({"offer": ("winded",)}, "own thing momentum: offers winded, which is not a Common skill of its own"),
        ({"offer": ("crashing_winds",)}, "own thing momentum: offers crashing_winds, which is not a Common"),
    ],
)
def test_the_loader_checks_the_own_things(change: dict[str, Any], why: str) -> None:
    assert _magic_problems(DATA, NAMES, CLASSES) == []
    bad = DATA.model_copy(update={"own_things": (MOMENTUM.model_copy(update=change),)})
    assert any(p.startswith(why) for p in _magic_problems(bad, NAMES, CLASSES))


def test_the_loader_checks_a_thing_named_twice_a_need_and_the_counts() -> None:
    twice = DATA.model_copy(update={"own_things": DATA.own_things * 2})
    assert "own thing ids must be unique" in _magic_problems(twice, NAMES, CLASSES)
    rows = tuple(s.model_copy(update={"needs": "unseen"}) if s.id == "stoop" else s for s in DATA.skills)
    lost = _magic_problems(DATA.model_copy(update={"skills": rows}), NAMES, CLASSES)
    assert "skill stoop: needs unseen, which is not another wind skill" in lost
    counted = {k: c for k, c in DATA.counts.items() if k != "momentum"}
    problems = _effect_problems(DATA.model_copy(update={"counts": counted}), NAMES)
    assert {f"effect own_{s}: unknown count momentum" for s in WIND} <= set(problems)
