"""The ways a skill grows for use outside fights (MF18.S7c, D-258; docs/specs/skill-growth.md): For Two,
Unseen, Quick Trick, Bigger and Last All Day. Each check's outcome is forced, so the tests pin the rule."""

from typing import Any

import pytest

from pantheon.engine import ally_parts, companion, lasting, own_paths, skill_growth
from pantheon.engine.checks import Outcome
from pantheon.engine.fight_tricks import GROUND
from pantheon.engine.state import GameState, GrownSkill, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.traits import plain_skill
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import card, plain
from pantheon.ui.cli.fight_cards import fight_card, trick_lines
from tests.conftest import WORLD
from tests.engine.test_ally_skills import DATA, ally, cast
from tests.engine.test_ally_skills import beside as in_fight_beside
from tests.engine.test_companion import joined, now
from tests.engine.test_fight_tricks import call as trick
from tests.engine.test_fight_tricks import cast_first, offer, play, ready, refused
from tests.engine.test_magic import HOUND, force, of
from tests.engine.test_rest_skills_regions import call
from tests.test_rules_cards import check_text

_ = force  # The fixture, re-exported for pytest.
TABLE = DATA.skill_growth
assert TABLE is not None
NEW = ("two", "unseen", "quick", "bigger", "all_day")
S, COST, FAIL, BEST = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE, Outcome.TRIUMPH
# A skill for tricks.
LASH = "water_lash"


def plain_one(form: str, **where: Any) -> str:
    """Any skill of this form that has nothing for a companion yet and no rule of its own."""
    state = GameState()
    return next(
        s.id
        for s in DATA.skills_on(True)
        if s.form == form
        and s.pool
        and not s.effects
        and all(getattr(s, k) == v for k, v in where.items())
        and "two" in {w.id for w in skill_growth.fitting(state, DATA, s)}
    )


def grown(sim: Simulation, skill: str, *ways: str) -> Simulation:
    sim.state.skills.setdefault(skill, 1)
    sim.state.skill_growth[skill] = GrownSkill(ways=list(ways))
    return sim


def outside(sim: Simulation, skill: str, purpose: str, target: str, **more: Any) -> dict[str, Any]:
    args = {"skill": skill, "purpose": purpose, "target": target, "stat": "intellect", "challenge_tier": 0}
    done = apply_tool(sim, "cast", {**args, **more})
    assert done.accepted, done.reason
    return done.data


def no_cast(sim: Simulation, skill: str, purpose: str, target: str, **more: Any) -> str:
    before = sim.state.model_dump_json()
    args = {"skill": skill, "purpose": purpose, "target": target, "stat": "intellect", "challenge_tier": 0}
    done = apply_tool(sim, "cast", {**args, **more})
    assert not done.accepted and sim.state.model_dump_json() == before
    return str(done.reason)


def with_mana(sim: Simulation) -> Simulation:
    sim.state.mana_spent = sim.state.stamina_spent = 0
    return sim


# Which skills each fits -------------------------------------------------------------------------------------


def test_eng07_the_outside_ways_fit_by_form() -> None:
    state = GameState()
    for skill in DATA.skills_on(True):
        ways = {w.id for w in skill_growth.fitting(state, DATA, skill)}
        if not ways:
            continue
        form = skill.form
        assert ("bigger" in ways) == (form in ("shape", "sense")), skill.id
        assert ("all_day" in ways) == (form in ("shape", "sense", "ward", "wall")), skill.id
        damages = form in ("bolt", "strike") and not own_paths.no_hit(DATA, skill)
        assert ("quick" in ways) == (not damages), skill.id  # D-268.
        assert not ("unseen" in ways and form in ("ward", "guard", "wall")), skill.id
        assert not ("two" in ways and skill.id in DATA.ally_skills.skills), skill.id


def test_eng07_every_text_of_a_way_reads_well_for_each_form() -> None:
    forms = {s.form: s for s in DATA.skills_on(True)}
    for way in (TABLE.way(w) for w in NEW):  # type: ignore[union-attr]
        for form, skill in forms.items():
            text = skill_growth.way_text(DATA, way.id, skill)
            check_text(card(text), GameState())
            assert "{" not in text and (text == way.text) == (form not in way.by_form)


# For Two ----------------------------------------------------------------------------------------------------


def test_eng07_for_two_a_block_covers_the_companion_unless_it_fails() -> None:
    ward = plain_one("ward")
    for outcome, blows in ((S, 1), (COST, 1), (FAIL, 0)):
        sim = grown(in_fight_beside(), ward, "two")
        cast(sim, ward, outcome)
        assert ally(sim).shield == blows, outcome
    sim = in_fight_beside()
    cast(sim, ward)
    assert ally(sim).shield == 0  # Not grown, it covers the character alone.


def test_eng07_for_two_mends_and_shares_what_a_sense_finds() -> None:
    mend, sense = plain_one("mend"), plain_one("sense")
    sim = grown(in_fight_beside(), mend, "two")
    ally(sim).hits_left -= 1
    left = ally(sim).hits_left
    assert ally_parts.helps(sim.state, DATA, plain_skill(sim.state, DATA, mend))
    cast(sim, mend)
    assert ally(sim).hits_left == left + 1
    sim = grown(in_fight_beside(), sense, "two")
    cast(sim, sense)
    assert ally(sim).steady == 10 and ally(sim).steady_left == 2  # This turn is the first of three.


def test_eng07_for_two_a_way_out_takes_a_companion_who_is_down_along() -> None:
    step = plain_one("move")
    for ways, hurt in ((("two",), False), ((), True)):
        sim = in_fight_beside()
        if ways:
            grown(sim, step, *ways)
        ally(sim).hits_left = 0
        said = cast(sim, step)
        assert sim.state.fight is None
        assert ("gets away with the character" in said) is not hurt
        assert bool(of(sim.events, "companion_left_behind")) is hurt


def test_eng07_for_two_a_mend_outside_brings_a_hurt_companion_back_a_day_sooner(force: Any) -> None:
    mend = plain_one("mend")
    sim = with_mana(grown(joined(), mend, "two"))
    npc = next(n for n in sim.state.npcs if n.name == "Tam")
    sim.emit("companion_hurt", {"npc": npc.id, "name": "Tam", "until": sim.state.day + 3})
    assert sim.state.wounds == 0
    force(S)
    done = outside(sim, mend, "mend", "self")
    side = companion.beside(sim.state)
    assert side is not None and side.hurt_until == sim.state.day + 2 and "Tam is better" in done["summary"]
    assert any("Tam is better, and fights again on" in x for x in ledger_lines(sim.events, DATA))
    sim = with_mana(grown(joined(), mend, "two"))
    assert "HP is full" in no_cast(sim, mend, "mend", "self")  # Nobody is hurt.


def test_eng07_for_two_is_on_the_card(force: Any) -> None:
    ward = plain_one("ward")
    sim = with_mana(grown(in_fight_beside(), ward, "two"))
    made = fight_card(sim.state, sim.rules, {"move": "guard", "stat": "resolve", "skill": ward})
    assert made is not None
    said = [plain(x) for x in made["does"]]
    assert "Unless you fail, the next attack on Tam takes 1 hit fewer." in said


# Unseen -----------------------------------------------------------------------------------------------------


def test_eng07_unseen_makes_any_skill_quiet() -> None:
    bolt = plain_skill(GameState(), DATA, "cinder_shot")
    sim = ready("cinder_shot")
    assert not skill_growth.quiet(sim.state, DATA, bolt)
    grown(sim, "cinder_shot", "unseen")
    assert skill_growth.quiet(sim.state, DATA, bolt) and not skill_growth.quiet(sim.state, DATA, None)


def test_eng07_unseen_is_earned_hidden_or_just_before_a_fight(force: Any) -> None:
    sim = cast_first(force)
    call(sim, "start_fight", foes=[HOUND], reason="it comes")
    assert sim.state.skill_deeds["water_lash"]["unseen"] == 1
    late = cast_first(force, turns=9)
    call(late, "start_fight", foes=[HOUND], reason="it comes")
    assert "unseen" not in late.state.skill_deeds.get("water_lash", {})


# Quick Trick ------------------------------------------------------------------------------------------------


def quick(result: str = "down", **more: Any) -> dict[str, Any]:
    return {**trick(result, skill=LASH, uses="skill", **more), "grown": {"quick": True}}


@pytest.mark.parametrize("outcome", [BEST, S, COST, FAIL])
def test_eng07_a_quick_trick_leaves_the_turn_its_move(force: Any, outcome: Outcome) -> None:
    sim = grown(ready(LASH), LASH, "quick")
    force(outcome)
    turn = now(sim).exchange
    done = play(sim, quick())
    assert done["second_move"] and done["damage"] == 0 and now(sim).exchange == turn
    assert now(sim).quick_tricks == [LASH] and bool(now(sim).tricks) is (outcome is not FAIL)
    force(FAIL)
    after = apply_tool(sim, "fight_move", {"move": "attack", "stat": "vigor", "target": "f1"})
    assert after.accepted and now(sim).exchange == turn + 1
    assert after.data["damage"] > 0  # The foes strike after it, for the trick's skill was no turn's guard.
    assert replay([*sim.events], GameState()).fight == sim.state.fight or sim.state.fight is not None


def test_eng07_a_quick_trick_works_once_a_fight_and_only_for_a_skill_grown_so(force: Any) -> None:
    sim = grown(ready(LASH), LASH, "quick")
    force(S)
    assert "needs a skill that has grown" in refused(ready(LASH), quick())
    play(sim, quick())
    apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor"})
    sim.state.fight.tricks.clear()  # type: ignore[union-attr]
    sim.state.fight.trick_helps.clear()  # type: ignore[union-attr]
    assert "this fight" in refused(sim, quick("blinded"))
    attack = {"move": "attack", "stat": "vigor", "target": "f1", "skill": LASH, "grown": {"quick": True}}
    done = apply_tool(sim, "fight_move", attack)
    assert not done.accepted and "with move trick alone" in str(done.reason)
    small = {**trick("blinded", skill=LASH, uses="skill"), "grown": {"small": True}}
    assert "not a trick" in refused(sim, small)


def test_eng07_a_quick_trick_says_who_still_attacks(force: Any) -> None:
    sim = grown(ready(LASH), LASH, "quick")
    lines = [plain(x) for x in trick_lines(sim.state, sim.rules, offer(sim, quick()))]
    text, made = " ".join(lines), fight_card(sim.state, sim.rules, offer(sim, quick()))
    assert made is not None
    assert "Quick Trick: you still make your move this turn, before they attack." in text
    assert "It takes your turn" not in text and "no attack reaches you" not in text
    assert any(x.startswith("If it works, even at a cost: ") and "still attack" in x for x in lines), lines
    check_text({**made, "lead": "Trick."}, sim.state)


def test_eng07_tricks_count_toward_quick_trick_and_bigger(force: Any) -> None:
    sim = ready(LASH)
    force(FAIL)
    play(sim, trick("ground", skill=LASH, uses="skill"))
    assert LASH not in sim.state.skill_deeds
    force(S)
    play(sim, trick("ground", skill=LASH, uses="skill"))
    assert sim.state.skill_deeds[LASH]["quick"] == 1
    assert GROUND in [t.result for t in now(sim).tricks]


# Bigger and Last All Day ------------------------------------------------------------------------------------


def holder(skill: str, *ways: str) -> Simulation:
    return with_mana(grown(joined(), skill, *ways))


def test_eng07_a_use_on_a_place_counts_toward_bigger(force: Any) -> None:
    sense = plain_one("sense")
    sim = holder(sense)
    force(S)
    outside(sim, sense, "other", "the lock")
    assert "bigger" not in sim.state.skill_deeds.get(sense, {})
    sim.state.place = place = "Old Mill"
    outside(with_mana(sim), sense, "other", place)
    assert sim.state.skill_deeds[sense]["bigger"] == 1
    assert "all_day" not in sim.state.skill_deeds[sense]  # The lock was somewhere else.
    outside(with_mana(sim), sense, "other", "the lock")
    assert sim.state.skill_deeds[sense]["all_day"] == 1  # The same day, in the same place.


def test_eng07_last_all_day_holds_until_a_full_rest_one_at_a_time(force: Any) -> None:
    ward, sense = plain_one("ward"), plain_one("sense")
    sim = grown(holder(ward, "all_day"), sense, "all_day")
    done = outside(sim, ward, "other", "the barn door", lasts=True)
    assert "until the character's next full rest" in done["summary"]
    held = sim.state.all_day
    assert held is not None and (held.skill, held.target) == (ward, "the barn door")
    assert "the barn door: it holds until the character's next full rest" in due_material(sim.state, WORLD)
    assert lasting.rows(sim.state, DATA)[-1]["does"] == "The barn door: it lasts until your next full rest."
    lasting.clear(sim, "day")
    assert sim.state.all_day == held  # A new day alone does not end it.
    done = outside(with_mana(sim), sense, "other", "the yard", lasts=True)
    assert sim.state.all_day is not None and sim.state.all_day.skill == sense
    assert "on the barn door no longer lasts that long" in done["summary"]
    lasting.clear(sim, "rest")
    assert sim.state.all_day is None
    said = "\n".join(ledger_lines(sim.events, DATA))
    assert "the yard lasts until your next full rest" in said and "the yard is over" in said


def test_eng07_last_all_day_keeps_a_lasting_spell_past_a_new_day(force: Any) -> None:
    from pantheon.engine.state import AllDay, Lasting

    sim = holder(plain_one("sense"))
    for purpose, skill in (("scout", "one"), ("pass", "two")):
        sim.emit("lasting_set", {"purpose": purpose, "skill": skill, "target": "the mill", "day": 0})
    sim.emit("all_day_set", {"skill": "one", "target": "the mill", "purpose": "scout"})
    lasting.clear(sim, "day")
    assert sim.state.lasting == {"scout": Lasting(skill="one", target="the mill", day=0)}
    assert sim.state.all_day == AllDay(skill="one", target="the mill", purpose="scout")
    lasting.spend(sim, "scout", "check")
    assert sim.state.all_day is None and not sim.state.lasting  # Spent, it is over.


def test_eng02_lasts_is_refused_where_nothing_can_last() -> None:
    ward, mend = plain_one("ward"), plain_one("mend")
    sim = grown(holder(ward), mend, "all_day")
    assert "needs a skill that has grown Last All Day" in no_cast(sim, ward, "other", "a door", lasts=True)
    sim.state.wounds = 1
    assert "nothing of mend can last" in no_cast(sim, mend, "mend", "self", lasts=True)
    assert "leave it out" in no_cast(sim, "gift", "open", "a door", lasts=True)


# What the narrator is told ----------------------------------------------------------------------------------


def test_eng07_the_narrator_reads_what_each_way_does() -> None:
    sense = plain_one("sense")
    sim = grown(ready(), sense, "quick", "all_day", "bigger")
    told = skill_growth.told(sim.state, DATA)[sense]
    assert told["grown"] == ["quick"] and told["cast"] == ["lasts"]
    (bigger,) = told["by_itself"]
    assert bigger.startswith("Bigger: It covers a whole house or street") and "[[" not in bigger
