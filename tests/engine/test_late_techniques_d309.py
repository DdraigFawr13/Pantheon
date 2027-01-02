"""ChatGPT's late techniques on the rules of `main` (MF21.S7e, D-268 to D-270, D-309): three ways that only
the last growth brings, and one more trick for five skills that have grown twice, both from Tier 2 on."""

from collections import Counter
from typing import Any

import pytest

from pantheon.engine import skill_growth, techniques
from pantheon.engine.checks import Outcome
from pantheon.engine.state import WALLED, GameState, GrownSkill, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.ui.cli.growth_cards import options
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_arcane import given, spent
from tests.engine.own.test_force import on, shown, shows, use, wait
from tests.engine.own.test_joined_new import chips, ready
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_fight_tricks import call as trick
from tests.engine.test_fight_tricks import play
from tests.engine.test_fight_tricks import ready as trick_ready
from tests.engine.test_magic import force, move, of
from tests.engine.test_own import DATA, awake, facing, struck
from tests.engine.test_skill_growth import FIRE, grows, refused, with_ways
from tests.engine.test_skill_growth import facing as against
from tests.test_effects import armed
from tests.test_rules_cards import check_text

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
TABLE = DATA.skill_growth
assert TABLE is not None
LATE = {w.id for w in TABLE.rows if w.late}


def tier_2(sim: Simulation) -> Simulation:
    sim.state.level = 11
    assert sim.state.tier == 2
    return sim


def trained(sim: Simulation, skill: str) -> Simulation:
    return with_ways(tier_2(sim), skill, "stronger", "stronger")


def spent_out(sim: Simulation) -> Simulation:
    sim.state.mana_spent = sim.state.max_mana
    return sim


def cost(sim: Simulation, skill: str) -> int:
    row = skill_data(sim.state, DATA, skill)
    assert row is not None
    return skill_cost(sim.state, DATA, row)


# The last growth --------------------------------------------------------------------------------------------


def test_eng07_d269_only_the_last_growth_brings_a_late_way() -> None:
    assert {"catch_breath", "reserve", "fieldwork"} == LATE
    for level, had in ((1, 0), (1, 1), (10, 2), (11, 0), (11, 1), (11, 3)):
        sim = with_ways(awake(FIRE), FIRE, *["stronger"] * had)
        sim.state.level = level
        row = skill_data(sim.state, DATA, FIRE)
        assert row is not None and not LATE & {w.id for w in skill_growth.fitting(sim.state, DATA, row)}


@pytest.mark.parametrize(
    ("did", "offered"),
    [
        ({"half": 9, "after_block": 1}, {"catch_breath"}),
        ({"half": 9, "split": 12}, {"reserve"}),
        ({"split": 3}, {"catch_breath", "reserve"}),
    ],
)
def test_eng07_d269_one_place_is_late_and_what_was_done_says_which(
    did: dict[str, int], offered: set[str]
) -> None:
    """The affinity's own way keeps its place, and the strongest habit the third."""
    seen = set()
    for seed in range(8):
        sim = tier_2(with_ways(awake(FIRE), FIRE, "carry", "spare"))
        sim.rng = type(sim.rng).from_seed(seed)
        found = grows(sim, FIRE, 30, **did)
        assert len(found) == 3 and "burning_ground" in found and max(did, key=lambda d: did[d]) in found
        late = LATE & set(found)
        assert len(late) == 1
        seen |= late
        assert all(o["about"]["lead"] for o in options(sim.state, DATA))
        for o in options(sim.state, DATA):
            check_text(o["about"], sim.state)
    assert seen == offered


def test_eng07_d269_with_its_own_way_taken_two_habits_stay() -> None:
    sim = tier_2(with_ways(awake(FIRE), FIRE, "burning_ground", "spare"))
    assert grows(sim, FIRE, 30, split=3, carry=2, after_block=1) == ["split", "carry", "catch_breath"]
    skill_growth.choose(sim, "catch_breath")
    assert sim.state.skill_growth[FIRE].ways[-1] == "catch_breath"
    assert sim.state.growth_offer is None


def test_eng07_d269_nothing_else_gives_a_late_way() -> None:
    """Neither Rewrite It nor a level of old Insight traded in."""
    sim = tier_2(with_ways(awake(FIRE), FIRE, "carry", "spare"))
    row = skill_data(sim.state, DATA, FIRE)
    assert row is not None and LATE & {w.id for w in skill_growth.fitting(sim.state, DATA, row)}
    assert not LATE & {o.partition(":")[0] for o in skill_growth.rewrites(sim.state, DATA, FIRE)}
    assert not LATE & {w.id for w in skill_growth.fitting(sim.state, DATA, row, trade=True)}


def test_eng07_d269_every_skill_has_a_last_growth_with_a_late_way() -> None:
    """Over all of the canon, whatever two shared ways it took before."""
    state = awake().state
    state.level = 11
    for skill in DATA.skills_on(True):
        if not skill.pool or not skill.form:
            continue
        state.skill_growth[skill.id] = GrownSkill(ways=["stronger", "stronger"])
        ways = {w.id for w in skill_growth.fitting(state, DATA, skill)}
        if skill_growth.own_rows(TABLE, skill):  # It has five of its own in place of all of these (D-317).
            continue
        assert LATE & ways and len(ways) >= TABLE.least, skill.id
        assert ("fieldwork" in ways) == (skill.form in ("shape", "sense")), skill.id
        assert ("catch_breath" in ways) == (skill.form != "shape"), skill.id


def test_eng07_d269_a_price_in_hp_has_no_last_reserve() -> None:
    sim = tier_2(awake())
    paid = [
        s
        for s in DATA.skills_on(True)
        if "blood_price" in {r.kind for i in s.effects if (r := DATA.effect_of(i))}
    ]
    assert paid
    for skill in paid:
        sim.state.skill_growth[skill.id] = GrownSkill(ways=["stronger", "stronger"])
        assert "reserve" not in {w.id for w in skill_growth.fitting(sim.state, DATA, skill)}, skill.id


def test_eng07_d269_catch_your_breath_halves_the_price_for_the_turn_after_a_block(force: Any) -> None:
    force(HIT)
    sim = with_ways(against(FIRE), FIRE, "catch_breath")
    whole = cost(sim, FIRE)
    move(sim, move="guard")
    half = cost(sim, FIRE)
    assert half == -(-whole // 2)
    assert f"{half} mana" in str(skill_card(sim.state, DATA, FIRE)).replace("[[mana|mana]]", "mana")
    before = sim.state.mana
    done = move(sim, move="attack", target="f1", skill=FIRE)
    assert before - sim.state.mana == half and struck(done)  # The whole skill, not the small one.
    assert cost(sim, FIRE) == whole


@pytest.mark.parametrize(("skill", "pool"), [(FIRE, "mana"), ("mana_blade", "stamina")])
def test_eng07_d269_last_reserve_reads_the_pool_the_skill_uses(skill: str, pool: str) -> None:
    sim = with_ways(awake(skill), skill, "reserve")
    while getattr(sim.state, f"max_{pool}") % 4:  # A quarter to the point counts.
        sim.state.level += 1
    whole, most = cost(sim, skill), getattr(sim.state, f"max_{pool}")
    other = "stamina" if pool == "mana" else "mana"
    setattr(sim.state, f"{other}_spent", getattr(sim.state, f"max_{other}"))
    setattr(sim.state, f"{pool}_spent", most - most // 4 - 1)
    assert cost(sim, skill) == whole
    setattr(sim.state, f"{pool}_spent", most - most // 4)
    assert cost(sim, skill) == -(-whole // 2)


@pytest.mark.parametrize(("way", "left"), [("reserve", 4), ("fieldwork", 6)])
def test_eng07_d269_a_cheaper_price_is_rounded_up(way: str, left: int) -> None:
    sim = spent_out(with_ways(awake(FIRE), FIRE, way))
    row = skill_data(sim.state, DATA, FIRE)
    assert row is not None and skill_growth.price(sim.state, DATA, row, 7) == left


def test_eng07_d269_only_the_best_of_the_cheaper_prices_counts(force: Any) -> None:
    force(HIT)
    sim = with_ways(against(FIRE), FIRE, "catch_breath", "reserve", "half")
    whole = cost(sim, FIRE)
    move(sim, move="guard")
    spent(sim, sim.state.mana - 12)
    before = sim.state.mana
    move(sim, move="attack", target="f1", skill=FIRE, grown={"small": True})
    assert before - sim.state.mana == -(-whole // 2)


def test_eng07_d269_field_practice_works_outside_a_fight_alone(force: Any) -> None:
    sense = next(
        s for s in DATA.skills_on(True) if s.form == "sense" and s.pool and not s.limit and s.cost > 6
    )
    sim = with_ways(awake(sense.id), sense.id, "fieldwork")
    assert cost(sim, sense.id) == -(-sense.cost * 3 // 4)
    fought = with_ways(against(sense.id), sense.id, "fieldwork")
    assert cost(fought, sense.id) == sense.cost


# Attacks that do no damage of their own ---------------------------------------------------------------------


def test_eng07_d268_an_attack_without_damage_may_learn_quick_trick(force: Any) -> None:
    force(HIT)
    skill = "false_attack"
    sim = against(skill)
    row = skill_data(sim.state, DATA, skill)
    assert row is not None
    assert "quick" in {w.id for w in skill_growth.fitting(sim.state, DATA, row)}
    more = {"grown": {"quick": True}}
    fought = with_ways(trick_ready(skill), skill, "quick")
    done = play(fought, {**trick("down", skill=skill, uses="skill"), **more})
    assert done["second_move"] and the(fought).quick_tricks == [skill]
    attack = skill_data(sim.state, DATA, FIRE)
    assert attack is not None
    assert "quick" not in {w.id for w in skill_growth.fitting(sim.state, DATA, attack)}


def test_eng07_d268_a_weapon_skill_without_damage_takes_the_way_of_what_it_trains(force: Any) -> None:
    """Last Warning has no affinity; its uses train one."""
    force(HIT)
    skill = "last_warning"
    state = awake(skill).state
    row = skill_data(state, DATA, skill)
    assert row is not None and row.affinity is None
    for affinity in DATA.martial_affinities[skill]:
        state.affinities = {affinity: 1}
        assert affinity in [w.affinity for w in skill_growth.fitting(state, DATA, row)]
    state.affinities = {}
    assert not [w for w in skill_growth.fitting(state, DATA, row) if w.affinity]  # None awake, none offered.


# One more trick for five skills -----------------------------------------------------------------------------


@pytest.mark.parametrize("skill", [t.skill for t in TABLE.techniques])
def test_eng07_d268_a_trick_waits_for_tier_2_and_two_growths_for_good(skill: str) -> None:
    sim = awake(skill)
    made = techniques.of(DATA, skill)
    assert skill in {s.id for s in DATA.skills}
    assert made is not None and techniques.ready(sim.state, DATA, skill) is None
    cases = ((10, 2, None, 0), (11, 1, None, 0), (11, 1, "unseen", 0), (11, 2, None, 1))
    for level, ways, lent, works in cases:
        sim.state.level = level
        sim.state.skill_growth[skill] = GrownSkill(ways=["stronger"] * ways, rewritten=lent)
        assert (techniques.ready(sim.state, DATA, skill) is made) == bool(works)
        card = skill_card(sim.state, DATA, skill)
        line = next(d for d in card["does"] if made.name in d)
        assert line.startswith("From Tier 2, once it has grown twice") != bool(works)
        check_text({"lead": "A skill.", "does": [line]}, sim.state)
        told = skill_growth.told(sim.state, DATA)[skill].get("by_itself", [])
        assert bool([t for t in told if made.name in t]) == bool(works)
    assert Counter(t.skill for t in TABLE.techniques).most_common(1)[0][1] == 1


def test_eng01_d270_crossfire_takes_a_plain_attack_past_a_block(force: Any) -> None:
    for grown in (False, True):
        sim = ready("arcane_bolt", "mana_blade")
        if grown:
            trained(sim, "arcane_bolt")
        force(MISS)
        use(sim, "arcane_bolt", "attack")
        assert ("gets past a block" in chips(sim)) == grown
        force(HIT)
        done = move(armed(sim, "guard"), move="attack", target="f1")
        # 1 hit and 1 of the bolt: the block takes both, and with Crossfire neither.
        assert struck(done) == (2 if grown else 0)
        assert ("circles" in chips(sim)) != grown  # A bolt that got past is spent.
        assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 0


def test_eng01_d270_crossfire_is_for_a_plain_attack_that_hits(force: Any) -> None:
    sim = trained(ready("arcane_bolt", "falling_anvil"), "arcane_bolt")
    force(MISS)
    use(sim, "arcane_bolt", "attack")
    move(armed(sim, "guard"), move="attack", target="f1")
    assert "circles" in chips(sim)  # A miss leaves it.
    force(HIT)
    assert struck(use(sim, "falling_anvil", "attack", "guard")) == 0  # No plain attack: the block held.


def anvil(grown: bool, first: str = "heavy", hits: int = 1, foes: Any = TWO) -> Simulation:
    sim = facing("falling_anvil", foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = 40
    the(sim).foes[0].hits_left = hits
    if grown:
        trained(sim, "falling_anvil")
    shows(sim, 0, first)
    use_args = {"move": "attack", "target": "f1", "skill": "falling_anvil"}
    move(sim, **use_args)
    return sim


def test_eng01_d270_aftershock_floors_the_next_foe_when_a_heavy_attacker_falls(force: Any) -> None:
    force(HIT)
    assert on(anvil(True), 1) == {"prone": 1}
    assert on(anvil(False), 1) == {}
    assert on(anvil(True, first="strike"), 1) == {}  # It was not about to make a heavy attack.
    alive = anvil(True, hits=20)
    assert on(alive, 1) == {} and on(alive, 0) == {"prone": 1}
    force(MISS)
    assert on(anvil(True), 1) == {}


def test_eng01_d270_aftershock_reaches_nobody_behind_a_wall(force: Any) -> None:
    force(HIT)
    sim = facing("falling_anvil", "wall_from_nothing", foes=TWO)
    trained(sim, "falling_anvil")
    use(sim, "wall_from_nothing", target="f1")
    the(sim).foes[0].hits_left, the(sim).foes[1].hits_left = 1, 40
    the(sim).foes[1].own[WALLED] = 9
    assert [f.id for f in the(sim).reachable] == ["f1"]
    shows(sim, 0, "heavy")
    move(sim, move="attack", target="f1", skill="falling_anvil")
    assert not the(sim).foes[0].hp and on(sim, 1) == {}


def test_eng01_d268_a_staff_gives_stamina_back_hit_or_miss(force: Any) -> None:
    sim = trained(ready("conjure_weapon", "every_weapon"), "conjure_weapon")
    for roll in (MISS, HIT):
        force(roll)
        sim.emit("pool_paid", {"pool": "stamina", "amount": 20, "reason": "test"})
        before = sim.state.stamina_spent
        done = use(sim, "conjure_weapon", "attack", "guard", choice="staff")
        back = [
            p["stamina"] for p in of(done["events"], "pools_restored") if p.get("reason") == "Walking Staff"
        ]
        assert back == [5] and sim.state.stamina_spent <= before - 5
        assert struck(done) == 0  # The block holds against a staff.
        why = refused(sim, move="attack", target="f1", skill="conjure_weapon", choice="staff")
        assert "one of ['axe', 'hammer', 'spear', 'sword', 'shield']" in why
        assert sim.state.conjured == "staff"
        use(sim, "conjure_weapon", "attack", choice="axe")
    assert replay(sim.events, GameState()).conjured == "axe"


def test_ui_d268_the_staff_has_its_words_before_the_roll() -> None:
    sim = armed(trained(ready("conjure_weapon", "every_weapon"), "conjure_weapon"), "strike")
    assert "You use a staff: you get up to 5 stamina back" in shown(
        sim, "attack", "conjure_weapon", target="f1", choice="staff"
    )


@pytest.mark.parametrize("grown", [True, False])
def test_eng01_d268_a_staff_can_be_made_outside_a_fight_too(grown: bool) -> None:
    sim = awake("conjure_weapon")
    if grown:
        trained(sim, "conjure_weapon")
    args = {"skill": "conjure_weapon", "purpose": "other", "target": "a walking staff", "stat": "intellect"}
    args |= {"challenge_tier": 1}
    done = apply_tool(sim, "cast", args)
    assert done.accepted == grown, done.reason
    assert sim.state.conjured == ("staff" if grown else None)


def test_eng01_d268_deep_draw_gives_more_when_mana_is_low(force: Any) -> None:
    force(HIT)
    for grown, left, more in ((True, 4, 4), (False, 4, 0), (True, 2, 0)):
        sim = ready("mana_blade")
        if grown:
            trained(sim, "mana_blade")
        most = sim.state.max_mana
        spent(sim, most - most // left)
        done = use(sim, "mana_blade", "attack")
        assert (given(done, "Mana Blade"), given(done, "Deep Draw")) == (8, more)
    sim = trained(ready("mana_blade"), "mana_blade")
    spent(sim, sim.state.max_mana)
    force(MISS)
    assert given(use(sim, "mana_blade", "attack"), "Deep Draw") == 0


def test_eng01_d268_recall_gives_mana_back_when_the_blade_misses(force: Any) -> None:
    for grown, roll, back in (
        (True, MISS, 4),
        (False, MISS, 0),
        (True, HIT, 0),
        (True, Outcome.SUCCESS_AT_COST, 0),
    ):
        sim = ready("held_edge")
        if grown:
            trained(sim, "held_edge")
        force(HIT)
        use(sim, "held_edge")
        force(roll)
        done = move(armed(sim, "guard"), move="attack", target="f1")
        assert (given(done, "Recall"), given(done, "Held Edge")) == (back, 0)
    force(HIT)
    sim = trained(ready("held_edge"), "held_edge")
    use(sim, "held_edge")
    done = wait(sim)
    assert (given(done, "Recall"), given(done, "Held Edge")) == (0, 8)


def test_eng08_d268_a_fight_from_before_prices_doubled_gives_half(force: Any) -> None:
    force(HIT)
    sim = trained(ready("mana_blade"), "mana_blade")
    sim.state.old_prices = True
    spent(sim, sim.state.max_mana)
    done = use(sim, "mana_blade", "attack")
    assert (given(done, "Mana Blade"), given(done, "Deep Draw")) == (4, 2)
