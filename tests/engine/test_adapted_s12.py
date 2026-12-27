"""MF7.S12 (D-216, docs/specs/pathfinder.md): six more joined skills, each played for each result."""

import re
from typing import Any

import pytest

from pantheon.engine import own, own_paths, rare
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.magic import CLEAN, apply_condition, guarding
from pantheon.engine.own.adapted_s12 import RULES, SEASONS
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import cards, skill_cards
from pantheon.world import adapted
from tests.engine.own.test_joined_skills import healed, marks, share, wound
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_adapted_s6 import hurt, said
from tests.engine.test_magic import DATA, HOUND, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import no, rest
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS, GREAT, COST = Outcome.SUCCESS, Outcome.FAILURE, Outcome.TRIUMPH, Outcome.SUCCESS_AT_COST
TOUGH = {**HOUND, "threat": "elite"}
THREE = (*TWO, TOUGH)
SOFT = (BRUTE, HOUND, HOUND)
MINE = next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s12")
ONE = DATA.combat.hit_hp_at(1)  # HP in one hit, with `even_hits`.
SKILLS = {s.id: s for s in DATA.skills if s.id in {row["id"] for row in MINE.skills}}
HITTERS = [i for i, s in SKILLS.items() if s.form == "bolt"]


def use(
    sim: Simulation, skill: str, target: str = "f1", intent: str = "strike", season: str = "summer"
) -> dict[str, Any]:
    more = {"choice": season} if skill == "four_seasons" else {}
    if skill in HITTERS:
        return move(armed(sim, intent), move="attack", skill=skill, target=target, **more)
    return move(armed(sim, intent), move="guard", skill=skill, **more)


def wait(sim: Simulation, intent: str = "strike", **more: Any) -> dict[str, Any]:
    return move(armed(sim, intent), move="guard", **more)


def ready(skill: str, *more: str, foes: tuple[dict[str, Any], ...] = THREE) -> Simulation:
    sim = facing(skill, *more, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = 9
    return sim


def tag(sim: Simulation) -> str:
    return " / ".join(own.chips(sim.state, DATA))


def mark(sim: Simulation, foe: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, the(sim).foes[foe])


def hits(sim: Simulation) -> list[int]:
    return [f.hits_left for f in the(sim).foes]


def danger(sim: Simulation, foe: int = 0) -> int:
    return blow_percent(sim.state, DATA, the(armed(sim)).foes[foe])


# All of them ------------------------------------------------------------------------------------------------


def test_each_joins_a_pair_that_had_none() -> None:
    assert len(SKILLS) == 6 and set(RULES) == set(SKILLS)
    pairs = [frozenset(s.affinities) for s in own_paths.joined_skills(DATA)]
    assert len(pairs) == len(set(pairs)) and all(len(p) == 2 for p in pairs)
    assert sum(not p & set(DATA.affinities.later) for p in pairs) == 76
    for s in SKILLS.values():
        assert (s.rarity, s.cost, s.cooldown, s.leans) == ("uncommon", 16, 3, None)


@pytest.mark.parametrize("skill", SKILLS)
def test_a_full_rest_offers_it_to_whoever_has_both(skill: str) -> None:
    row, basics = SKILLS[skill], DATA.basic_ids()
    sim = awake()
    for name in row.affinities:
        if name not in sim.state.affinities:
            sim.emit("affinity_woke", {"affinity": name, "value": 13, "rank": 1, "reason": "test"})
    one, two = (
        next(
            s.id
            for s in DATA.skills
            if s.affinity == name and s.joins is None and s.pool and s.id not in basics
        )
        for name in row.affinities
    )
    for held in [s for s in sim.state.skills if s not in basics]:
        del sim.state.skills[held]
    sim.emit("skill_gained", {"skill": one, "rank": 1, "rarity": "common"})
    assert row not in own_paths.joinable(sim.state, DATA)
    sim.emit("skill_gained", {"skill": two, "rank": 1, "rarity": "common"})
    assert row in own_paths.joinable(sim.state, DATA)
    seen: set[str] = set()
    for _ in range(12):  # Three an offer, at random among those the two sides open.
        sim.state.skill_offers.clear()
        begun = len(sim.events)
        rest(sim)
        seen |= {i for t, p in sim.events[begun:] if t == "skill_offered" for i in p["options"]}
    assert skill in seen


@pytest.mark.parametrize("outcome", list(Outcome))
@pytest.mark.parametrize("skill", SKILLS)
def test_each_plays_on_every_result_and_after_a_save(force: Any, skill: str, outcome: Outcome) -> None:
    """The rule of an attack needs a clean hit, a block's comes on any roll. Then a saved game goes on."""
    force(outcome)
    sim = ready(skill)
    done = use(sim, skill)
    assert said(done) and sim.state.cooldowns[skill] > 0
    works = skill not in HITTERS or outcome in CLEAN
    assert (skill in the(sim).own) is works
    if not works:
        assert not marks(done) and not any(mark(sim, n) for n in range(3))
    sim.state = GameState.model_validate_json(sim.state.model_dump_json())
    sim.events.clear()
    assert (tag(sim) != "") is works
    for _ in range(5):
        wait(sim, "guard")
    assert tag(sim) == ""


@pytest.mark.parametrize("skill", SKILLS)
def test_each_card_reads_plainly_and_matches_the_engine(force: Any, skill: str) -> None:
    """What the card says each result does to the foe chosen and the others at once."""
    made = skill_cards.skill_card(somebody(), DATA, skill)
    assert made is not None
    check_text(made, somebody())
    if skill not in HITTERS:
        return
    first = re.search(r"The foe you choose loses (\d+) HP\.", cards.as_text(made))
    assert first is not None and f"One other foe loses {ONE} HP." in cards.as_text(made)
    base = int(first[1]) / ONE
    for outcome, on in ((HIT, base), (GREAT, base + 1), (COST, 1), (MISS, 0)):
        force(outcome)
        sim = ready(skill)
        the(sim).foes[2].hits_left = 5  # The crows go for this one.
        done = use(sim, skill)
        crows = int(skill == "circling_crows" and outcome in CLEAN)
        assert struck(done) == on, outcome
        assert struck(done, "f2") + struck(done, "f3") == int(outcome in CLEAN) + crows, outcome


# Rust Rain --------------------------------------------------------------------------------------------------


def test_rust_rain_opens_guards_and_wears_out_whoever_attacks(force: Any) -> None:
    sim = ready("rust_rain", foes=SOFT)
    whole = danger(sim, 1)
    force(HIT, MISS)
    use(sim, "rust_rain", intent="guard")
    assert not any(mark(sim, n).get("rusted") for n in range(3))  # Nobody attacked.
    assert not any(guarding(DATA, f) for f in the(armed(sim, "guard")).foes)
    armed(sim)
    the(sim).foes[2].intent = "guard"
    move(sim, move="guard")
    assert [mark(sim, n).get("rusted") for n in range(3)] == [1, 1, None]
    assert danger(sim, 1) == whole * 90 // 100 and danger(sim, 2) == whole
    force(HIT)
    wait(sim)  # Blocked whole: it attacked all the same.
    assert danger(sim, 1) == whole * 80 // 100
    assert all(guarding(DATA, f) for f in the(armed(sim, "guard")).foes)
    wait(sim)
    assert danger(sim, 1) == whole * 80 // 100  # The rain is over; what it did stays.


def test_rust_rain_takes_half_at_most(force: Any) -> None:
    sim = ready("rust_rain", foes=SOFT)
    whole = danger(sim, 1)
    for _ in range(3):
        sim.state.cooldowns.clear()
        sim.state.mana_spent = 0
        force(HIT)
        use(sim, "rust_rain", intent="guard")
        for _ in range(2):
            wait(sim)
    assert mark(sim, 1) == {"rusted": 5} and danger(sim, 1) == whole // 2


# Buried in Sand ---------------------------------------------------------------------------------------------


def test_buried_in_sand_buries_on_the_second_attack(force: Any) -> None:
    sim = ready("buried_in_sand", foes=TWO)
    force(HIT)
    armed(sim)
    the(sim).foes[1].intent = "guard"
    move(sim, move="guard", skill="buried_in_sand")
    assert mark(sim) == {"sand": 1} and mark(sim, 1) == {}
    done = wait(sim)
    assert marks(done) == [("f1", "buried", 2)] and mark(sim) == {} and mark(sim, 1) == {"sand": 1}
    assert danger(sim) == 0 and danger(sim, 1) > 0
    assert marks(wait(sim)) == [("f2", "buried", 2)]
    assert danger(sim) == 0
    wait(sim)
    assert danger(sim) > 0 and danger(sim, 1) == 0


def test_buried_in_sand_waits_for_a_foe_stopped_too_lately(force: Any) -> None:
    sim = ready("buried_in_sand", foes=TWO)
    force(HIT)
    use(sim, "buried_in_sand", intent="guard")
    apply_condition(sim, the(sim).foes[0], "held", 1)
    wait(sim)  # Held: it doesn't attack.
    assert mark(sim) == {} and mark(sim, 1) == {"sand": 1}
    wait(sim)
    done = wait(sim)
    assert not [m for m in marks(done) if m[0] == "f1"] and mark(sim) == {"sand": 2}
    later = [m for _ in range(3) for m in marks(wait(sim)) if m[0] == "f1"]
    assert later == [("f1", "buried", 2)]


# Same Thought -----------------------------------------------------------------------------------------------


def test_same_thought_copies_an_attack_that_takes_a_hit(force: Any) -> None:
    sim = ready("same_thought", foes=TWO)
    force(HIT)
    done = use(sim, "same_thought", intent="guard")
    assert "A wolf thinks" in said(done) and not of(done["events"], "foe_hit")
    assert struck(attack(sim)) == 2
    armed(sim, "guard")
    assert struck(move(sim, move="attack", target="f1")) == 0  # Its guard took the hit.
    assert struck(attack(sim)) == 1 and tag(sim) == ""


def test_same_thought_leaves_the_others_alone_when_your_foe_falls(force: Any) -> None:
    sim = ready("same_thought", foes=TWO)
    force(HIT)
    use(sim, "same_thought", intent="guard")
    the(sim).foes[0].hits_left = 1
    done = attack(sim)
    assert struck(done) == 1 and struck(done, "f2") == 0


def test_same_thought_takes_one_attack_a_turn_when_you_block(force: Any) -> None:
    sim = ready("same_thought", foes=(BRUTE, BRUTE))
    force(MISS)
    both = hurt(use(sim, "same_thought"))  # The turn it is used in is not copied yet.
    done = wait(sim)
    assert said(done).count("for the character") == 1 and 0 < hurt(done) < both
    assert said(wait(sim)).count("for the character") == 1
    assert "for the character" not in said(wait(sim))


def test_same_thought_heals_with_you(force: Any) -> None:
    mend = next(s.id for s in DATA.skills if s.form == "mend" and s.affinity == "life" and s.joins is None)
    sim, alone = (facing(*skills, mend, foes=TWO) for skills in (("same_thought",), ()))
    force(HIT)
    use(sim, "same_thought", intent="guard")
    wait(alone, "guard")
    for each in (sim, alone):
        wound(each, 50)
    with_it, without = (healed(move(armed(s, "guard"), move="cast", skill=mend)) for s in (sim, alone))
    assert with_it == without + share(sim, 4)
    assert healed(wait(sim, "guard")) == 0


# Four Seasons -----------------------------------------------------------------------------------------------


def test_four_seasons_each_do_their_own(force: Any) -> None:
    sim = ready("four_seasons")
    wound(sim, 20)
    force(HIT)
    assert healed(use(sim, "four_seasons", season="spring")) == share(sim, 6)
    assert "choose this turn's season, summer or autumn or winter" in tag(sim)
    before = hits(sim)
    wait(sim, "guard", choice="summer")
    force(MISS)
    after = [before[0] - 1, *before[1:]]  # Summer is hard on one foe.
    assert hits(sim) == after
    done = wait(sim, "heavy", choice="winter")
    assert hurt(done) == 0 and hits(sim) == after and "in the cold" in said(done)
    force(HIT)
    armed(sim, "guard")
    done = move(sim, move="attack", target="f1", choice="autumn")
    assert struck(done) == 1  # Its guard would have taken it.
    assert tag(sim) == "" and all(guarding(DATA, f) for f in the(armed(sim, "guard")).foes)
    assert struck(move(sim, move="attack", target="f1")) == 0


def test_four_seasons_come_in_order_when_none_is_chosen(force: Any) -> None:
    sim = ready("four_seasons")
    force(HIT)
    use(sim, "four_seasons", season="summer")
    told = [said(wait(sim)) for _ in range(3)]
    assert [s for words in told for s in SEASONS if f"It is {s}." in words] == ["spring", "autumn", "winter"]
    assert "It is" not in said(wait(sim))


def test_autumn_opens_a_guard_for_this_turns_attack_when_none_is_chosen(force: Any) -> None:
    sim = ready("four_seasons")
    force(HIT)
    use(sim, "four_seasons", season="spring")
    wait(sim, choice="summer")
    armed(sim, "guard")
    done = move(sim, move="attack", target="f1")
    assert "It is autumn." in said(done) and struck(done) == 1


def test_four_seasons_refuses_a_season_it_has_not(force: Any) -> None:
    sim = ready("four_seasons", "rust_rain")
    ward = {"move": "guard", "stat": "vigor"}
    assert "needs a choice" in no(sim, "fight_move", **ward, skill="four_seasons")
    assert "nothing to choose" in no(sim, "fight_move", **ward, choice="spring")
    force(HIT)
    use(sim, "four_seasons", season="winter")
    assert "one of ['spring', 'summer', 'autumn']" in no(sim, "fight_move", **ward, choice="winter")
    done = move(armed(sim), move="attack", target="f1", skill="rust_rain", choice="summer")
    assert "It is summer." in said(done) and struck(done) == 2  # With any skill.
    sim.state.cooldowns.clear()
    assert "once a fight" in no(sim, "fight_move", **ward, skill="four_seasons", choice="spring")


def test_a_season_comes_with_an_item_too(force: Any) -> None:
    sim = ready("four_seasons")
    sim.state.inventory["healing_tonic"] = 2
    wound(sim, 30)
    args = {"move": "item", "stat": "vigor", "item": "healing_tonic"}
    assert "nothing to choose" in no(sim, "fight_move", **args, choice="winter")
    force(HIT)
    use(sim, "four_seasons")
    assert "It is winter." in said(move(armed(sim), **args, choice="winter"))


def test_a_season_comes_with_a_rarer_ability_and_a_long_spell_too(force: Any) -> None:
    sim = ready("four_seasons", "cold_wave")
    rare.learn(sim, "pocket_embers")
    ember = {"move": "rare", "rare": {"skill": "pocket_embers"}}
    assert "nothing to choose" in no(sim, "fight_move", stat="vigor", **ember, choice="winter")
    force(HIT)
    use(sim, "four_seasons", season="summer")
    assert "It is winter." in said(move(armed(sim), **ember, choice="winter"))
    long = {"move": "attack", "skill": "cold_wave"}
    assert "It is spring." in said(move(armed(sim), **long, long="begin", choice="spring"))
    armed(sim, "guard")
    done = move(sim, **long, long="finish", target="f1")
    assert said(done).index("It is autumn.") == 0 and struck(done) > 0


def test_a_season_comes_before_a_roll_that_asks_and_never_orders_the_trees(force: Any) -> None:
    sim = ready("four_seasons", "breathe_fire", "wake_the_trees")
    force(HIT)
    use(sim, "four_seasons", season="spring")
    fire = {"move": "attack", "skill": "breathe_fire", "target": "f1"}
    asked = move(armed(sim), **fire, choice="winter")
    assert said(asked).startswith("It is winter.")
    done = move(sim, **fire, choice=asked["result"]["choose"][0])
    assert "in the cold" in said(done) and "It is" not in said(done)
    move(armed(sim), move="guard", skill="wake_the_trees", choice="hit f2")
    done = wait(sim, choice="autumn")
    assert "It is autumn." in said(done) and the(sim).own_words["trees_did"] == "guard"  # Not told.


# Circling Crows ---------------------------------------------------------------------------------------------


def test_circling_crows_go_for_the_weakest_and_stay_for_each_that_falls(force: Any) -> None:
    sim = ready("circling_crows", foes=(BRUTE, HOUND, HOUND, HOUND))
    the(sim).foes[3].hits_left = 0  # Down before they came: it feeds nobody.
    force(HIT)
    wait(sim, "guard")
    the(sim).foes[2].hits_left = 2
    use(sim, "circling_crows", intent="guard")
    left = the(sim).foes[2].hits_left
    assert left < 2 and "Circling Crows: 2 turns" in tag(sim)
    wait(sim, "guard")
    if left:
        assert the(sim).foes[2].hits_left == 0
    assert "Circling Crows: 2 turns" in tag(sim)  # One less, and one more for the dead.
    the(sim).foes[1].hits_left, the(sim).foes[1].settled = 0, True  # It gave in.
    done = wait(sim, "guard")
    assert struck(done) == 1 and "Circling Crows: 1 turn" in tag(sim)
    assert struck(wait(sim, "guard")) == 1 and tag(sim) == ""
    assert struck(wait(sim, "guard")) == 0


def test_crows_count_a_foe_that_falls_as_they_come_and_never_leave_early(force: Any) -> None:
    sim = ready("circling_crows", foes=(BRUTE, HOUND, HOUND))
    the(sim).foes[1].hits_left = 1  # The bolt's second hit fells it.
    force(HIT)
    use(sim, "circling_crows", intent="guard")
    assert the(sim).foes[1].hits_left == 0 and "Circling Crows: 3 turns" in tag(sim)
    the(sim).own["circling_crows"] += 5
    sim.state.cooldowns.clear()
    use(sim, "circling_crows", intent="guard")
    assert "Circling Crows: 7 turns" in tag(sim)


# Half Light -------------------------------------------------------------------------------------------------


def test_half_light_turns_between_light_and_dark(force: Any) -> None:
    sim = ready("half_light", foes=(BRUTE,))
    force(MISS)
    assert hurt(use(sim, "half_light")) > 0
    for _ in range(2):
        assert "now light" in tag(sim)
        force(HIT)
        assert struck(attack(sim)) == 2
        assert "now dark" in tag(sim)
        assert "dark" in no(sim, "fight_move", move="attack", stat="vigor", target="f1")
        force(MISS)
        done = wait(sim, "heavy")
        assert hurt(done) == 0 and "no attack reaches" in said(done)
    sim.state.cooldowns.clear()
    assert "once a fight" in no(sim, "fight_move", move="guard", stat="vigor", skill="half_light")
    assert tag(sim) == "" and hurt(wait(sim)) > 0
