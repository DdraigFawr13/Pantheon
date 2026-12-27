"""D-207, MF3.S2.3 (docs/specs/legendary-talents.md): Saved Luck, Always Another Way, Master for a Day and
Learn What Hurts You. A test gives one by its id."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import checks, legend_rolls, oaths, talent_draw, talent_limits, tools, weeks
from pantheon.engine.checks import CheckRequest, Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.talents_held import every
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import check_preview
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import ledger_lines
from tests.engine import one_talent
from tests.engine.test_legendary_d207 import DATA, LEGENDS, SKILLS, days, fight, held
from tests.engine.test_magic import force, move, of
from tests.engine.test_professions import FIXTURE
from tests.engine.test_talent_days_d197 import check, done, no

_ = force  # The fixture, re-exported for pytest.


def rolls(monkeypatch: pytest.MonkeyPatch, *values: int) -> None:
    """The next d100s of the `checks` stream, in place of the dice."""
    queue = list(values)
    real = tools.resolve_check

    def fixed(rng: Any, request: CheckRequest, kept: int | None = None) -> Any:
        return real(rng, request, queue.pop(0) if kept is None else kept)

    monkeypatch.setattr(tools, "resolve_check", fixed)


def put_away(sim: Simulation, tool: str, **args: Any) -> Any:
    """Make a call, put its good roll away, and make it again as the game does."""
    mark = sim.mark()
    done(sim, tool, **args)
    check_id = legend_rolls.check_keep(sim)
    sim.rewind(mark)
    sim.put_away = {check_id}
    return done(sim, tool, **args)


EASY = {"stat": "vigor", "difficulty": "routine", "stakes": "x"}


# Saved Luck -------------------------------------------------------------------------------------------------


def test_d207_saved_luck_fails_now_and_decides_a_later_check(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = held("saved_luck")
    rolls(monkeypatch, 20, 20, 99)
    tier = sim.state.tier
    first = put_away(sim, "request_check", challenge_tier=tier, **EASY)
    assert first.data["outcome"] == "failure" and sim.state.kept_roll == 20
    rule = one_talent.summary(sim.state, DATA)["rule"]  # type: ignore[index]
    assert "Put away now: it passes any check that is possible or better." in rule
    assert state_view(sim.state, DATA)["talent"]["roll_put_away"] is True
    assert "the roll put away with Mine" in " ".join(ledger_lines(sim.events, DATA))
    assert check(sim, difficulty="routine").data["outcome"] == "failure"  # A 99: the kept one is not used
    assert sim.state.kept_roll == 20  # unless it is called for.
    legend_rolls.call_luck(sim)
    before = sim.rng.state()
    used = check(sim, difficulty="routine").data
    assert used["outcome"] in ("success", "triumph") and sim.rng.state() == before  # No dice fell.
    assert sim.state.kept_roll == 0 and not sim.state.kept_called
    assert "the roll you kept with Mine" in " ".join(ledger_lines(sim.events, DATA))
    assert legend_rolls.keepable(sim) is None  # A roll that was kept does not go back.
    assert replay(sim.events) == sim.state


def test_d207_a_kept_roll_can_still_be_too_poor_for_a_hard_check(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = held("saved_luck")
    rolls(monkeypatch, 40, 40)
    put_away(sim, "request_check", challenge_tier=sim.state.tier, **EASY)
    legend_rolls.call_luck(sim)
    assert check(sim, difficulty="heroic").data["outcome"] == "failure"


def test_d207_a_put_away_blow_never_lands(monkeypatch: pytest.MonkeyPatch) -> None:
    plain = fight(held("saved_luck"), "strike", "strike")
    rolls(monkeypatch, 5, 5, 5)
    assert move(plain, move="attack", target="f1")["result"]["hits"] >= 1
    sim = fight(held("saved_luck"), "strike", "strike")
    start = len(sim.events)
    failed = put_away(sim, "fight_move", move="attack", target="f1", stat="intellect")
    assert failed.data["outcome"] == "failure" and not of(sim.events[start:], "foe_hit")
    assert sim.state.kept_roll == 5
    legend_rolls.call_luck(sim)
    landed = move(sim, move="attack", target="f1")
    assert landed["result"]["outcome"] == "triumph" and of(landed["events"], "foe_hit")


def test_d207_only_a_good_roll_of_the_dice_is_kept_and_one_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = held("saved_luck")
    with pytest.raises(Rejected, match="no roll is put away"):
        legend_rolls.call_luck(sim)
    rolls(monkeypatch, 99, 20, 20, 20, 20, 20)
    check(sim, difficulty="routine")
    with pytest.raises(Rejected, match="just succeeded"):
        legend_rolls.check_keep(sim)
    check(sim, difficulty="routine", challenge_tier=0)
    done(sim, "advance_time", span="minutes", minutes=10, reason="x")  # Something else came after it.
    assert legend_rolls.keepable(sim) is None
    put_away(sim, "request_check", challenge_tier=sim.state.tier, **EASY)
    sim.put_away = set()
    check(sim, difficulty="routine")
    with pytest.raises(Rejected, match="already"):
        legend_rolls.check_keep(sim)
    other = held("far_eye")
    check(other)
    with pytest.raises(Rejected, match="no Talent"):
        legend_rolls.check_keep(other)
    with pytest.raises(Rejected, match="no Talent"):
        legend_rolls.call_luck(other)


def test_d207_a_roll_that_brings_trouble_is_not_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = held("saved_luck")
    queue, real = [96, 95], tools.resolve_check  # With enough bonuses even a 96 succeeds.
    monkeypatch.setattr(
        tools, "resolve_check", lambda rng, r, kept=None: real(rng, replace(r, bonus=100), queue.pop(0))
    )
    done(sim, "request_check", challenge_tier=sim.state.tier, **EASY)
    rolled = sim.events[-1][1]
    assert rolled["complication"] and rolled["outcome"] == "triumph"
    assert legend_rolls.keepable(sim) is None
    done(sim, "request_check", challenge_tier=sim.state.tier, **EASY)
    assert legend_rolls.keepable(sim) is not None


def test_d207_the_kept_roll_can_be_taken_back_and_waits_out_a_sure_thing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sim = held("saved_luck")
    rolls(monkeypatch, 20, 20, 20)
    put_away(sim, "request_check", challenge_tier=sim.state.tier, **EASY)
    legend_rolls.call_luck(sim)
    legend_rolls.call_luck(sim)
    assert sim.state.kept_roll and not sim.state.kept_called
    legend_rolls.call_luck(sim)
    sim.state.level = 31
    assert check(sim, challenge_tier=0).data["automatic"]  # The tier gap decides it, not a roll.
    assert sim.state.kept_roll == 20 and sim.state.kept_called


def test_d207_an_oaths_reroll_does_not_undo_what_was_put_away(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = held("saved_luck")
    monkeypatch.setattr(oaths, "rerolls_left", lambda *_: 1)
    rolls(monkeypatch, 20, 20, 99)
    put_away(sim, "request_check", challenge_tier=sim.state.tier, **EASY)
    assert oaths.rerollable(sim) is None
    check(sim)
    assert oaths.rerollable(sim) == sim.last_check


def test_d207_a_rewound_turn_is_as_it_was() -> None:
    sim = held("saved_luck")
    events, state, dice = list(sim.events), sim.state.model_copy(deep=True), sim.rng.state()
    mark = sim.mark()
    check(sim, flags=["search"])
    sim.rng.roll("world", 6)
    sim.rewind(mark)
    assert (sim.events, sim.state, sim.rng.state()) == (events, state, dice)
    assert not sim.checks and not sim.plain_checks and not sim.flagged_check and sim.last_roll is None


@pytest.mark.parametrize(
    ("roll", "words"),
    [(5, "any check the dice"), (6, "possible or"), (36, "fair or"), (65, "likely or"), (66, "is certain")],
)
def test_d207_a_kept_roll_is_told_in_the_words_of_the_odds(roll: int, words: str) -> None:
    assert words in legend_rolls.worth(roll)
    for floor, word in checks.ODDS_BANDS:  # What it promises holds at the bottom of the band it names.
        if f"is {word}" in legend_rolls.worth(roll):
            assert checks.outcome_for(floor, roll) in (Outcome.SUCCESS, Outcome.TRIUMPH)


# Always Another Way -----------------------------------------------------------------------------------------


def test_d207_another_way_passes_a_failed_check_once_a_day(force: Any) -> None:
    sim = held("always_another_way")
    force(Outcome.FAILURE)
    first = check(sim).data["check_id"]
    taken = legend_rolls.take_way(sim, first)
    assert taken["outcome"] == "success" and sim.checks[first] is Outcome.SUCCESS
    assert DATA.talents is not None and any(w in taken["way"] for w in DATA.talents.ways)
    assert sim.state.rerolls_on == {} and "Mine: success; it comes out" in " ".join(
        ledger_lines(sim.events, DATA)
    )
    second = check(sim).data["check_id"]
    with pytest.raises(Rejected, match="has been used"):
        legend_rolls.take_way(sim, second)
    days(sim, 1)
    assert legend_rolls.take_way(sim, check(sim).data["check_id"])["outcome"] == "success"
    assert replay(sim.events) == sim.state


def test_d207_a_shut_way_needs_no_check(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: Any) -> Any:
        raise AssertionError("another way does not roll")

    sim = held("always_another_way")
    monkeypatch.setattr(tools, "resolve_check", boom)
    args = {"skill": "way", "target": "the mill door", "stat": "vigor", "challenge_tier": 5}
    assert "open or cross" in no(sim, "cast", purpose="persuade", **args)
    odds = check_preview(sim.state, DATA, {"purpose": "open", **args})
    assert odds.outcome is Outcome.SUCCESS
    way = done(sim, "cast", purpose="open", **args).data
    assert way["outcome"] == "success" and "it comes out" in way["summary"]
    assert any("another way past the mill door" in line for line in ledger_lines(sim.events, DATA))
    assert "has been used" in no(sim, "cast", purpose="open", **args)
    assert replay(sim.events) == sim.state
    assert "no Talent" in no(held("far_eye"), "cast", purpose="open", **args)


def test_d207_another_way_comes_out_in_more_than_one_place() -> None:
    assert DATA.talents is not None
    sim, seen = held("always_another_way"), set()
    for _ in range(40):
        seen.add(legend_rolls.open_way(sim, "cross", "the river")["summary"])
        days(sim, 1)
    assert len(seen) == len(DATA.talents.ways) >= 6


def test_d207_another_way_is_only_for_getting_past_something(force: Any) -> None:
    sim = held("always_another_way")
    force(Outcome.SUCCESS)
    check(sim)
    with pytest.raises(Rejected, match="just failed"):
        legend_rolls.take_way(sim, sim.last_roll or "")
    force(Outcome.FAILURE)
    check_id = check(sim).data["check_id"]
    sim.studies[check_id] = ("x", 1)  # It was rolled to learn something, not to get anywhere.
    assert legend_rolls.passable(sim) is None
    caster = held("always_another_way", "frost_shell")
    fought = fight(caster, "strike", "strike")
    move(fought, move="attack", target="f1")
    assert legend_rolls.passable(fought) is None
    with pytest.raises(Rejected, match="outside a fight"):
        legend_rolls.open_way(fought, "open", "a door")


@pytest.mark.parametrize(("purpose", "passes"), [("open", True), ("find", False)])
def test_d207_another_way_passes_a_spell_cast_to_open_only(force: Any, purpose: str, passes: bool) -> None:
    row = next(p for p in DATA.purposes if p.id == purpose)
    spell = next(s for s in DATA.skills if s.affinity and s.rarity == "common" and row.serves(s))
    sim = held("always_another_way", spell.id)
    force(Outcome.FAILURE)
    failed = done(sim, "cast", skill=spell.id, purpose=purpose, target="x", stat="vigor", challenge_tier=1)
    assert (legend_rolls.passable(sim) == failed.data["check_id"]) is passes


# Master for a Day -------------------------------------------------------------------------------------------


def worker(trade: str, talent: str = "master_for_a_day") -> Simulation:
    sim = held(talent)
    sim.rules = Rules(FIXTURE, sim.rules.flag_setters)
    sim.emit("profession_chosen", {"profession": trade})
    sim.emit("item_changed", {"item": "test_herb", "quantity": 9, "reason": "bought"})
    return sim


def test_d207_a_master_makes_what_is_above_their_level_once_a_week(force: Any) -> None:
    sim = worker("alchemist")
    force(Outcome.SUCCESS)
    draught = {"recipe": "test_draught", "reason": "x"}
    assert "level 5" in no(sim, "craft", **draught)
    assert done(sim, "craft", talent=True, **draught).data["made"] == "healing_tonic"
    assert ["Alchemist level 5", 10] in of(sim.events, "check_resolved")[-1]["bonuses"]
    assert sim.state.profession_level < 5  # Only as if.
    sim.call_counts.clear()
    assert "has been used" in no(sim, "craft", talent=True, **draught)
    assert "level 5" in no(sim, "craft", **draught)
    days(sim, 7)
    assert done(sim, "craft", talent=True, **draught).accepted
    assert replay(sim.events) == sim.state


def test_d207_a_masters_clean_result_is_the_fine_version(force: Any) -> None:
    tonic = {"recipe": "test_tonic", "reason": "x"}
    for outcome, made, plain in (
        (Outcome.SUCCESS, "fine_healing_tonic", "healing_tonic"),
        (Outcome.SUCCESS_AT_COST, "healing_tonic", "healing_tonic"),
        (Outcome.FAILURE, None, None),
    ):
        force(outcome)
        assert done(worker("alchemist"), "craft", talent=True, **tonic).data["made"] == made
        assert done(worker("alchemist"), "craft", **tonic).data["made"] == plain


def test_d207_a_master_finds_what_is_above_their_level(force: Any) -> None:
    force(Outcome.TRIUMPH)
    found: dict[bool, set[str]] = {True: set(), False: set()}
    for called in found:
        sim = worker("herbalist")
        for _ in range(8):
            found[called] |= set(done(sim, "gather", talent=called, reason="x").data["found"])
            sim.call_counts.clear()
            sim.state.profession_level, sim.state.profession_xp = 1, 0
            days(sim, 7)
    assert "test_rare_herb" in found[True] and found[False] == {"test_herb"}


def test_d207_a_masters_day_is_never_wasted(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = worker("alchemist")
    sim.emit("item_changed", {"item": "test_herb", "quantity": -9, "reason": "sold"})
    assert "missing" in no(sim, "craft", recipe="test_draught", reason="x", talent=True)
    skilled = worker("alchemist")
    skilled.state.profession_level = 5
    assert "as well without" in no(skilled, "craft", recipe="test_draught", reason="x", talent=True)
    for one in (sim, skilled):
        assert one_talent.held(one.state).spent_on is None
    other = worker("alchemist", "far_eye")
    assert "no Talent" in no(other, "craft", recipe="test_draught", reason="x", talent=True)


def test_d207_a_master_fits_a_trade_that_makes_or_finds() -> None:
    row, state = LEGENDS["master_for_a_day"], held("far_eye").state
    assert not talent_draw.fits(state, DATA, row)  # A merchant.
    for trade in DATA.crafts.trades:
        state.profession = trade
        assert talent_draw.fits(state, DATA, row)
    state.profession = None
    assert talent_draw.fits(state, DATA, row)


# Learn What Hurts You ---------------------------------------------------------------------------------------


def hurt_by(sim: Simulation, *affinities: str) -> Simulation:
    """A fight in which a foe of each affinity has landed a blow."""
    sim = fight(sim, "strike", "strike")
    assert sim.state.fight is not None
    for foe, name in zip(sim.state.fight.foes, (*affinities, "", ""), strict=False):
        foe.affinity = name or None
    move(sim, move="settle", target="f1", stat="presence")
    return sim


def win(sim: Simulation) -> None:
    assert sim.state.fight is not None
    sim.state.wounds = 0
    for foe in sim.state.fight.foes:
        foe.hits_left = 0 if foe.id != "f1" else 1
    move(sim, move="attack", target="f1")
    assert sim.state.fight is None


def asleep(sim: Simulation) -> str:
    return next(a for a in ("frost", "iron", "storm", "flame") if not sim.state.affinities.get(a))


def test_d207_a_foe_that_hurt_you_teaches_one_of_three(force: Any) -> None:
    sim = held("learn_what_hurts_you")
    name = asleep(sim)
    force(Outcome.FAILURE)
    sim = hurt_by(sim, name)
    assert sim.state.fight is not None and sim.state.fight.hurt_by == [name]
    force(Outcome.TRIUMPH)
    win(sim)
    offer = list(sim.state.lesson_offer)
    assert len(offer) == 3 and {(SKILLS[s].affinity, SKILLS[s].rarity) for s in offer} == {(name, "common")}
    assert weeks._choice_open(sim.state, DATA, begun=True)
    with pytest.raises(Rejected, match="choose"):
        legend_rolls.choose_lesson(sim, "sword_dance")
    legend_rolls.choose_lesson(sim, offer[0])
    assert sim.state.skills[offer[0]] == 1 and not sim.state.lesson_offer
    assert not sim.state.affinities.get(name)  # It is still asleep.
    assert talent_limits.wait(sim.state, every(sim.state, DATA)[0]) == 7
    assert any("can teach you a skill" in line for line in ledger_lines(sim.events, DATA))


def test_d207_a_lesson_works_with_its_affinity_asleep(force: Any) -> None:
    sim = held("learn_what_hurts_you")
    name = asleep(sim)
    bolt = next(s for s in legend_rolls.lessons(sim.state, DATA, name) if s.form in ("bolt", "strike"))
    sim.emit("lesson_offered", {"affinity": name, "options": [bolt.id], "name": "Mine"})
    legend_rolls.choose_lesson(sim, bolt.id)
    assert replay(sim.events) == sim.state
    force(Outcome.SUCCESS)
    landed = move(fight(sim, "strike", "strike"), move="attack", target="f1", skill=bolt.id)
    assert landed["result"]["hits"] >= 1 and of(landed["events"], "skill_resolved")


def test_d207_nothing_is_taught_without_a_wound_a_win_or_an_affinity(force: Any) -> None:
    force(Outcome.TRIUMPH)
    unhurt = fight(held("learn_what_hurts_you"), "strike", "strike")
    assert unhurt.state.fight is not None
    unhurt.state.fight.foes[0].affinity = "iron"
    win(unhurt)
    force(Outcome.FAILURE)
    fled, plain = (hurt_by(held("learn_what_hurts_you"), a) for a in ("iron", ""))
    other = hurt_by(held("far_eye"), "iron")
    done(fled, "end_fight", reason="x")
    force(Outcome.TRIUMPH)
    win(plain)
    win(other)
    for sim in (unhurt, fled, plain, other):
        assert sim.state.fight is None and not sim.state.lesson_offer


def test_d207_declining_a_lesson_keeps_the_week(force: Any) -> None:
    sim = held("learn_what_hurts_you")
    for _ in range(2):
        force(Outcome.FAILURE)
        sim = hurt_by(sim, "iron")
        force(Outcome.TRIUMPH)
        win(sim)
        assert sim.state.lesson_offer
        legend_rolls.choose_lesson(sim, "decline")
        assert not sim.state.lesson_offer and one_talent.held(sim.state).spent_on is None
    talent_limits.spend(sim, every(sim.state, DATA)[0])
    force(Outcome.FAILURE)
    sim = hurt_by(sim, "iron")
    force(Outcome.TRIUMPH)
    win(sim)
    assert not sim.state.lesson_offer
    with pytest.raises(Rejected, match="no lesson"):
        legend_rolls.choose_lesson(sim, "decline")


def test_d207_every_affinity_has_three_lessons_for_a_new_character() -> None:
    state = held("learn_what_hurts_you").state
    for name in DATA.affinities.all_named():
        assert len(legend_rolls.lessons(state, DATA, name)) >= 3, name


# All four ---------------------------------------------------------------------------------------------------


def test_d207_a_save_from_before_these_reads_the_same() -> None:
    old = GameState().model_dump()
    for name in ("kept_roll", "kept_called", "lesson_offer"):
        del old[name]
    assert GameState.model_validate(old) == GameState()


def test_d207_a_swap_leaves_nothing_of_them_behind() -> None:
    sim = held("saved_luck")
    sim.state.kept_roll, sim.state.kept_called, sim.state.lesson_offer = 20, True, ["iron_hail"]
    sim.emit("talent_swapped", {"from": "saved_luck", "to": "far_eye"})
    assert (sim.state.kept_roll, sim.state.kept_called, sim.state.lesson_offer) == (0, False, [])
