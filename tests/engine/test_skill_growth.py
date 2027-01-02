"""Skills that grow the way they are used (MF18.S7b, D-258; docs/specs/skill-growth.md): the count, the offer,
the ways for fights, and games from before it. Each check's outcome is forced, so the tests pin the rule."""

import json
from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import foe_hp, skill_growth
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import foretell
from pantheon.engine.progression import offer_missed_picks
from pantheon.engine.state import GameState, GrownSkill, Spared, apply_event, own_copy, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import FightMove, _fight_terms, apply_tool
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import plain
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.growth_cards import naming, offer_line, options
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.test_magic import fight, force, move, of
from tests.engine.test_own import CANON, DATA, awake
from tests.test_effects import BRUTE
from tests.test_rules_cards import check_text

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
TABLE = DATA.skill_growth
assert TABLE is not None
HIT, BEST, COST, MISS = Outcome.SUCCESS, Outcome.TRIUMPH, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
# Bolts, a hold of two turns, a ward and a bolt to wait for; docs/specs/varied-skills/ leaves each as it is.
FIRE, GRIP, SHELL, MATCH = "cinder_shot", "hoarfrost_grip", "frost_shell", "last_match"
BLADE = "mana_blade"  # It has ways of its own, and is offered only those (D-325).
ROOM = 100_000  # HP that no attack brings down.


def with_ways(sim: Simulation, skill: str, *ways: str, mix: str | None = None) -> Simulation:
    sim.state.skill_growth[skill] = GrownSkill(ways=list(ways), mix=mix)
    return sim


def facing(*skills: str, foes: int = 2, intents: tuple[str, ...] = (), hp: int = ROOM) -> Simulation:
    """A fight against so many of the same foe, with no affinity and none of them blocking."""
    sim = fight(awake(*skills), *(intents or ["strike"] * foes), foes=(BRUTE,) * foes)
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hp = foe.max_hp = hp
    return sim


def lost(done: dict[str, Any], foe: str = "f1", source: str | None = "any") -> int:
    """The HP the move took from this foe, without what burning took after it."""
    hits = [h for h in of(done["events"], "foe_hit") if h["foe"] == foe and h.get("source") != "burning"]
    return sum(h["damage"] for h in hits if source == "any" or h.get("source") == source)


def shoot(sim: Simulation, skill: str = FIRE, **more: Any) -> dict[str, Any]:
    return move(sim, move="attack", target="f1", skill=skill, **more)


def refused(sim: Simulation, **args: Any) -> str:
    before = sim.state.model_dump_json()
    done = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    assert not done.accepted and sim.state.model_dump_json() == before  # Nothing of it happened.
    return str(done.reason)


# The count and the offer ------------------------------------------------------------------------------------


def test_eng07_the_fifth_success_brings_an_offer_once_the_fight_is_over(force: Any) -> None:
    sim = facing(BLADE)
    sim.state.equipped["weapon"] = "dagger"
    force(HIT)
    for _ in range(5):
        shoot(sim, BLADE)
        sim.state.stamina_spent = sim.state.wounds = 0
    assert sim.state.skill_clean_uses[BLADE] == 5 and sim.state.growth_offer is None  # Never in a fight.
    apply_tool(sim, "end_fight", {"reason": "they run"})
    offer = sim.state.growth_offer
    assert offer is not None and (offer.skill, offer.growth, len(offer.options)) == (BLADE, 1, 3)
    assert offer.did["edge_through"] == 4  # Each time but the first.
    assert replay(sim.events, GameState()).growth_offer == offer


def test_eng07_a_failure_does_not_count(force: Any) -> None:
    sim = facing(FIRE)
    force(MISS)
    shoot(sim)
    force(COST)
    shoot(sim)
    assert FIRE not in sim.state.skill_clean_uses and FIRE not in sim.state.skill_deeds


def grows(sim: Simulation, skill: str, uses: int, **deeds: int) -> list[str]:
    """What is offered after so many uses with these deeds."""
    sim.state.skill_clean_uses[skill], sim.state.skill_deeds[skill] = uses, dict(deeds)
    skill_growth.offer(sim)
    return sim.state.growth_offer.options if sim.state.growth_offer is not None else []


def test_eng07_two_ways_come_from_the_deeds_and_one_is_drawn() -> None:
    drawn = set()
    for seed in range(12):
        sim = awake(BLADE)
        sim.rng = type(sim.rng).from_seed(seed)
        found = grows(sim, BLADE, 5, half=4, blocking_near=9, again=1, after_block=20)
        assert found[:2] == ["drink_the_block", "thirsty_edge"]
        drawn.add(found[2])
    assert drawn == {"edge_through", "drain_strength", "overflow"}


def test_eng07_the_third_growth_waits_for_tier_2() -> None:
    sim = with_ways(awake(BLADE), BLADE, "overflow", "edge_through")
    assert grows(sim, BLADE, 30) == []
    sim.emit("level_up", {"level": 11, "xp_spent": 0, "gains": {}, "free_points": 0})
    assert len(grows(sim, BLADE, 30)) == 3
    skill_growth.choose(sim, sim.state.growth_offer.options[0])  # type: ignore[union-attr]
    assert len(sim.state.skill_growth[BLADE].ways) == 3 and sim.state.growth_offer is None


@pytest.mark.parametrize(("least", "offered"), [(2, ["drain_strength", "overflow"]), (3, [])])
def test_eng07_a_skill_with_too_few_ways_waits_and_its_uses_go_on_counting(
    least: int, offered: list[str]
) -> None:
    """Two of its ways are left for it: enough to choose from, unless an offer needs three."""
    fewer = tuple(w for w in TABLE.rows if w.id != "drink_the_block")
    table = TABLE.model_copy(update={"rows": fewer, "least": least})
    sim = with_ways(awake(BLADE), BLADE, "edge_through", "thirsty_edge")
    sim.rules = replace(sim.rules, data=DATA.model_copy(update={"skill_growth": table}))
    sim.emit("level_up", {"level": 11, "xp_spent": 0, "gains": {}, "free_points": 0})
    assert sorted(grows(sim, BLADE, 30)) == offered
    assert sim.state.skill_clean_uses[BLADE] == 30


def test_eng07_only_three_uses_a_day_count_outside_a_fight(force: Any) -> None:
    scry = next(s for s in DATA.skills_on(True) if s.form == "sense" and s.pool and not s.limit)
    sim = awake(scry.id)
    sim.emit("affinity_raised", {"affinity": scry.affinity, "rank": 1})
    for day in (0, 1):
        for _ in range(5):
            skill_uses = skill_growth.outside(sim, scry)
            sim.emit(
                "skill_resolved",
                {"skill": scry.id, "affinity": scry.affinity, "form": "sense", "clean": True, **skill_uses},
            )
        assert sim.state.skill_clean_uses[scry.id] == 3 * (day + 1)
        sim.state.minutes += 1440


def test_eng07_choosing_a_way_is_for_good_and_a_wrong_one_is_refused() -> None:
    sim = awake(BLADE)
    first = grows(sim, BLADE, 5, half=1, again=1)
    with pytest.raises(Rejected, match="choose one of"):
        skill_growth.choose(sim, "keep")
    skill_growth.choose(sim, first[0].upper())
    assert sim.state.skill_growth[BLADE].ways == [first[0]] and sim.state.growth_offer is None
    assert first[0] not in grows(sim, BLADE, 15, half=9, again=9)


def test_eng07_every_skill_that_rewrite_it_gives_a_way_can_use_it() -> None:
    """A shared way fits by form and rule, over all of the canon."""
    state = awake().state
    for skill in DATA.skills_on(True):
        ways = {w.id for w in skill_growth.shared(state, DATA, skill)}
        assert not ways or skill.pool, skill.id
        assert ("strike_back" in ways) <= (skill.form in ("ward", "guard", "wall")), skill.id
        assert ("carry" in ways) == ("spare" in ways) == ("after_block" in ways), skill.id
        assert ("sooner" in ways) == (skill.cooldown > 1 and bool(skill.pool) and bool(skill.form)), skill.id


# The ways ---------------------------------------------------------------------------------------------------


def test_eng07_split_it_aims_at_two_foes_for_seventy_percent_each(force: Any) -> None:
    plain_hit = facing(FIRE)
    force(HIT)
    whole = lost(shoot(plain_hit))
    sim = with_ways(facing(FIRE), FIRE, "split")
    assert lost(shoot(sim)) == whole  # The player says when.
    done = shoot(sim, grown={"split": "f2"})
    part = skill_growth.part(whole, 70)
    assert (lost(done), lost(done, "f2")) == (part, part)
    assert sim.state.fight is not None and sim.state.fight.way_use is None
    marked = [c["foe"] for c in of(done["events"], "condition_applied") if c["condition"] == "burning"]
    assert marked == ["f1"]  # Its effects are for the foe aimed at.


def test_eng07_split_it_holds_two_foes_for_a_turn_less(force: Any) -> None:
    sim = with_ways(facing(GRIP), GRIP, "split")
    force(HIT)
    whole = skill_growth.hold_turns(sim.state, DATA, DATA_SKILL(GRIP))
    done = move(sim, move="cast", target="f1", skill=GRIP, grown={"split": "f2"})
    held = {
        c["foe"]: c["exchanges"] for c in of(done["events"], "condition_applied") if c["condition"] == "held"
    }
    assert held == {"f1": whole - 1, "f2": whole - 1}


def DATA_SKILL(skill_id: str) -> Any:
    return next(s for s in DATA.skills if s.id == skill_id)


def test_eng07_after_a_block_does_half_again_as_much(force: Any) -> None:
    sim = with_ways(facing(FIRE), FIRE, "after_block")
    force(HIT)
    whole = lost(shoot(sim))
    move(sim, move="guard")
    assert sim.state.fight is not None and sim.state.fight.blocked
    sim.state.wounds = 0
    assert lost(shoot(sim)) == skill_growth.part(whole, 150)
    assert lost(shoot(sim)) == whole  # Only on the turn after.
    force(MISS)
    sim.state.wounds = 0
    move(sim, move="guard")  # A block that stopped nothing is none.
    sim.state.wounds = 0
    force(HIT)
    assert lost(shoot(sim)) == whole


def test_eng07_carry_through_takes_what_the_foe_did_not_need_to_the_next(force: Any) -> None:
    sim = with_ways(facing(FIRE), FIRE, "carry")
    force(HIT)
    whole = lost(shoot(sim))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hp = 7
    done = shoot(sim)
    assert lost(done, "f2") == whole - 7 and lost(done, "f2", "carry_through") == whole - 7
    assert sim.state.skill_deeds[FIRE]["carry"] == 1


def test_eng07_carry_through_takes_the_place_of_the_triumphs_carried_hit(force: Any) -> None:
    sim = with_ways(facing(FIRE), FIRE, "carry")
    force(BEST)
    whole = lost(shoot(sim))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hp = 7
    done = shoot(sim)
    assert lost(done, "f2") == whole - 7
    assert not [h for h in of(done["events"], "foe_hit") if h.get("source") == "carry"]


def test_eng07_stop_short_leaves_the_foe_alive_and_owing_an_answer(force: Any) -> None:
    sim = with_ways(facing(FIRE, foes=1), FIRE, "spare")
    force(HIT)
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    foe.hp = 1
    done = shoot(sim, grown={"spare": True})
    assert done["result"]["fight_over"] and of(done["events"], "foe_spared")
    assert of(done["events"], "xp_gained")  # It pays as any beaten foe does.
    assert [s.name for s in sim.state.spared] == [foe.name]
    ask = {"npc": foe.name, "question": "who sent you", "answered": True, "answer": "The miller did"}
    told = apply_tool(sim, "ask_truth", ask)
    assert told.accepted, told.reason
    assert sim.state.truths[-1].answer == "The miller did" and not sim.state.spared
    assert not apply_tool(sim, "ask_truth", ask).accepted  # One question.


def test_eng07_stop_short_never_spares_a_rifts_last_guardian(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = with_ways(facing(FIRE, foes=1), FIRE, "spare")
    monkeypatch.setattr("pantheon.engine.settle.last_guardian", lambda state, data: True)
    assert "last guardian" in refused(sim, move="attack", target="f1", skill=FIRE, grown={"spare": True})


def test_eng07_a_spared_foe_answers_on_the_same_day_only() -> None:
    state = awake().state
    state.spared = [Spared(name="Old Tom", day=state.day)]
    assert skill_growth.owes_answer(state, "old tom") == "Old Tom"
    state.minutes += 1440
    assert skill_growth.owes_answer(state, "old tom") is None


def test_eng07_half_price_does_half_the_damage_and_leaves_its_mark(force: Any) -> None:
    sim = with_ways(facing(FIRE), FIRE, "half")
    force(HIT)
    whole, row = lost(shoot(sim)), DATA_SKILL(FIRE)
    full = of(sim.events, "skill_spent")[-1]["cost"]
    done = shoot(sim, grown={"small": True})
    assert lost(done) == skill_growth.part(whole, 50)
    assert of(done["events"], "skill_spent")[-1]["cost"] == -(-full // 2)
    assert "burning" in {c["condition"] for c in of(done["events"], "condition_applied")}
    assert skill_cost(sim.state, DATA, row) == full  # The next one is whole again.


def hurt(done: dict[str, Any]) -> int:
    return sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "damage")


def test_eng07_a_small_block_stops_the_one_attack_it_names(force: Any) -> None:
    force(MISS)
    both = hurt(shoot(facing(FIRE)))  # The same foe twice.
    one = hurt(shoot(facing(FIRE, foes=1)))
    force(HIT)
    assert both and hurt(move(facing(SHELL), move="guard", skill=SHELL)) == 0
    sim = with_ways(facing(SHELL), SHELL, "half")
    done = move(sim, move="guard", target="f1", skill=SHELL, grown={"small": True})
    assert 0 < hurt(done) == one < both
    assert not of(done["events"], "condition_applied")  # Nor does its chill come.
    assert "needs target" in refused(sim, move="guard", skill=SHELL, grown={"small": True})


def test_eng07_strike_back_costs_the_foe_whose_heavy_attack_it_stopped(force: Any) -> None:
    sim = with_ways(facing(SHELL, intents=("heavy", "strike")), SHELL, "strike_back")
    force(HIT)
    done = move(sim, move="guard", skill=SHELL)
    size = foe_hp.hit(sim.state, DATA, "intellect")
    assert lost(done, "f1", "strike_back") == skill_growth.part(size, 35) and not lost(done, "f2")
    assert sim.state.skill_deeds[SHELL]["strike_back"] == 1
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = "heavy"
    force(COST)  # Half of it comes through: it did not stop it.
    assert not lost(move(sim, move="guard", skill=SHELL), source="strike_back")


def test_eng07_mix_in_counts_as_the_affinity_the_player_says(force: Any) -> None:
    sim = with_ways(facing(FIRE), FIRE, "mix", mix="frost")
    force(HIT)
    whole = lost(shoot(sim))
    assert sim.state.fight is not None and DATA.elements is not None
    kinds = DATA.elements.affinities
    hates_frost = next(a for a, row in kinds.items() if "frost" in row.weak_to and "flame" not in row.weak_to)
    for foe in sim.state.fight.foes:
        foe.affinity = hates_frost
        foe.conditions.clear()
    assert lost(shoot(sim, grown={"counts_as": "frost"})) > whole
    assert "counts as one of" in refused(
        sim, move="attack", target="f1", skill=FIRE, grown={"counts_as": "mind"}
    )


def test_eng07_sooner_waits_a_turn_less_and_costs_more() -> None:
    sim, row = awake(MATCH), DATA_SKILL(MATCH)
    before = skill_cost(sim.state, DATA, row)
    grown = skill_data(with_ways(sim, MATCH, "sooner").state, DATA, MATCH)
    assert grown is not None and grown.cooldown == row.cooldown - 1
    assert skill_cost(sim.state, DATA, grown) == skill_growth.part(before, 150)


def test_eng07_stronger_is_a_step_of_the_numbers_that_grow() -> None:
    sim = awake(FIRE)
    sim.emit("growth_chosen", {"skill": FIRE, "way": "stronger"})
    assert sim.state.insight == {FIRE: 1} and sim.state.skill_growth[FIRE].ways == ["stronger"]


@pytest.mark.parametrize(
    ("args", "why"),
    [
        ({"grown": {"split": "f2"}}, "has not grown that way"),
        ({"grown": {"small": True}, "skill": GRIP, "move": "cast"}, "has not grown that way"),
        ({"grown": {"spare": True}, "skill": None}, "has grown"),
        ({"grown": {"small": True}, "move": "study", "skill": None}, "has grown"),
    ],
)
def test_eng02_a_way_the_skill_has_not_taken_is_refused(args: dict[str, Any], why: str) -> None:
    sim = facing(FIRE, GRIP)
    call = {k: v for k, v in ({"move": "attack", "target": "f1", "skill": FIRE} | args).items() if v}
    assert why in refused(sim, **call)


def test_eng02_a_split_needs_a_second_foe_within_reach() -> None:
    sim = with_ways(facing(FIRE), FIRE, "split")
    for second in ("f1", "f9"):
        assert "second foe" in refused(sim, move="attack", target="f1", skill=FIRE, grown={"split": second})


def test_eng07_the_preview_reads_the_way_as_the_commit_does(force: Any) -> None:
    ways = ("split", "half", "after_block")
    sim = with_ways(facing(FIRE), FIRE, *ways)
    args = {"move": "attack", "target": "f1", "skill": FIRE, "stat": "intellect"}
    call = FightMove.model_validate({**args, "grown": {"split": "f2", "small": True}})
    state = skill_growth.using(sim.state, DATA, call)
    after, _ = foretell(state, sim.rules, "f1", HIT, skill_data(state, DATA, FIRE), "intellect")
    assert sim.state.fight is not None and sim.state.fight.way_use is None  # A copy.
    force(HIT)
    shoot(sim, grown={"split": "f2", "small": True})
    assert after.fight is not None
    burnt = sum(h["damage"] for h in of(sim.events, "foe_hit") if h.get("source") == "burning")
    assert sum(f.hp for f in after.fight.foes) == sum(f.hp for f in sim.state.fight.foes) + burnt
    _fight_terms(sim.state, DATA, call)


def test_eng07_a_fight_where_the_foe_was_talked_to_or_two_affinities_were_used(force: Any) -> None:
    sim = facing(FIRE, GRIP)
    force(HIT)
    shoot(sim)
    move(sim, move="cast", target="f1", skill=GRIP)
    move(sim, move="settle", target="f1", stat="presence")
    apply_tool(sim, "end_fight", {"reason": "they run"})
    assert sim.state.skill_deeds[FIRE]["spare"] == sim.state.skill_deeds[FIRE]["mix"] == 1


# Games from before ------------------------------------------------------------------------------------------


def from_before(*skills: str, insight: dict[str, int] | None = None) -> Simulation:
    """A character made before D-258, rebuilt from events that say nothing of growth."""
    sim = awake(*skills)
    state = GameState()
    for kind, payload in sim.events:
        apply_event(state, kind, {k: v for k, v in payload.items() if k != "growth"})
    for skill, level in (insight or {}).items():
        for n in range(1, level + 1):
            apply_event(state, "insight_gained", {"skill": skill, "level": n})
        state.skill_clean_uses[skill] = 10 * level
    sim.state = state
    return sim


def given_ways(sim: Simulation) -> Simulation:
    """As if Mana Blade's ways had been written for Cinder Shot, whose numbers grew with Insight."""
    assert TABLE is not None
    rows = tuple(w.model_copy(update={"skill": FIRE}) if w.skill == BLADE else w for w in TABLE.rows)
    table = TABLE.model_copy(update={"rows": rows})
    sim.rules = replace(sim.rules, data=DATA.model_copy(update={"skill_growth": table}))
    return sim


def test_eng08_an_older_game_is_told_once_and_keeps_its_insight() -> None:
    idle = next(
        s.id
        for s in DATA.skills_on(True)
        if s.pool and s.effects and not skill_growth._numbers(GameState(), DATA, s)
    )
    sim = from_before(FIRE, idle, insight={FIRE: 2, idle: 1})
    start = len(sim.events)
    offer_missed_picks(given_ways(sim))
    told = of(sim.events[start:], "growth_told")
    assert len(told) == 1 and "Cinder Shot" in told[0]["text"]
    assert any("Skills grow" in line for line in ledger_lines(sim.events[start:], DATA))
    assert sim.state.insight == {FIRE: 2} and sim.state.skill_growth[FIRE].trades == 2
    assert sim.state.growth_offer is not None and sim.state.growth_offer.trade
    offer_missed_picks(sim)
    assert len(of(sim.events[start:], "growth_told")) == 1


def test_eng08_each_level_of_insight_is_kept_or_traded_once() -> None:
    sim = from_before(FIRE, insight={FIRE: 2})
    offer_missed_picks(given_ways(sim))
    offer = sim.state.growth_offer
    assert offer is not None and "stronger" not in offer.options
    way = next(o for o in offer.options if ":" not in o)
    skill_growth.choose(sim, way)
    assert sim.state.insight == {FIRE: 1} and sim.state.skill_growth[FIRE].ways == [way, "stronger"]
    skill_growth.choose(sim, "keep")
    assert sim.state.skill_growth[FIRE].trades == 0 and sim.state.insight == {FIRE: 1}
    assert sim.state.growth_offer is None  # Two growths, and 20 uses bring no third at Tier 1.


def test_eng08_a_save_without_the_fields_loads() -> None:
    sim = awake(FIRE)
    old = json.loads(sim.state.model_dump_json())
    for name in ("skill_growth", "skill_deeds", "growth_offer", "old_growth", "spared", "counted_today"):
        del old[name]
    assert GameState.model_validate(old).skill_growth == {}


# Its name, and what the player reads ------------------------------------------------------------------------


def test_eng07_a_skill_that_grew_twice_may_have_a_name() -> None:
    sim = with_ways(awake(FIRE), FIRE, "split")
    with pytest.raises(Rejected, match="grown twice"):
        skill_growth.name_skill(sim, f"{FIRE}: Two Suns")
    with_ways(sim, FIRE, "split", "carry")
    named = naming(sim.state, DATA)
    assert named is not None and named["skill"] == FIRE
    skill_growth.name_skill(sim, f"{FIRE}: Two Suns")
    row = skill_data(sim.state, DATA, FIRE)
    assert row is not None and row.name == "Two Suns" and naming(sim.state, DATA) is None


@pytest.mark.parametrize("way", [w.id for w in TABLE.rows])
def test_d211_the_words_of_every_way_are_plain(way: str) -> None:
    sim = awake(FIRE)
    option = f"{way}:frost" if way == "mix" else way
    sim.emit("growth_offered", {"skill": FIRE, "growth": 1, "options": [option], "did": {way: 2}})
    for found in options(sim.state, DATA):
        check_text(found["about"], sim.state)
    assert plain(options(sim.state, DATA)[0]["about"]["lead"]) in offer_line(sim.state, DATA)
    sim.state.growth_offer = None
    with_ways(sim, FIRE, way, mix="frost" if way == "mix" else None)
    made = skill_card(sim.state, DATA, FIRE)
    assert made is not None
    check_text(made, sim.state)
    assert any(TABLE.way(way).name in line for line in made["does"])  # type: ignore[union-attr]


def test_eng07_a_choice_in_a_fight_says_what_the_use_does() -> None:
    sim = with_ways(facing(FIRE, SHELL, intents=("heavy", "strike")), FIRE, "split", "half", "spare")
    with_ways(sim, SHELL, "half", "strike_back")
    assert sim.state.fight is not None
    sim.state.fight.foes[1].name = "Second Brute"
    shot = {"move": "attack", "target": "f1", "skill": FIRE, "stat": "intellect"}
    grown = {"split": "f2", "small": True, "spare": True}
    made = fight_card(sim.state, sim.rules, {**shot, "grown": grown})
    assert made is not None
    check_text({**made, "lead": "Now."}, sim.state)
    text = " ".join([*made["does"], *(t for _, t in made["rolls"]["rows"])])
    assert "small version" in text and "Second Brute loses" in plain(text) and "stays alive" in text
    block = {"move": "guard", "target": "f1", "skill": SHELL, "stat": "resolve", "grown": {"small": True}}
    made = fight_card(sim.state, sim.rules, block)
    assert made is not None
    check_text({**made, "lead": "Now."}, sim.state)
    assert any("Strike Back" in line for line in made["does"])
    assert any("Second Brute still attacks you" in line for line in made["does"])
    assert "Chilled" not in str(made["does"]) and "Brute's attack does no damage" in str(made["rolls"])
    assert fight_card(sim.state, sim.rules, {**shot, "grown": {"counts_as": "frost"}}) is None


def test_eng08_the_offer_survives_a_copy() -> None:
    sim = awake(BLADE)
    sim.rules = replace(CANON)
    assert grows(sim, BLADE, 5)
    assert own_copy(sim.state).growth_offer == sim.state.growth_offer
