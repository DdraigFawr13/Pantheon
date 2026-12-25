"""MF.S9 (D-177): the player's own vows. The rules come from the owner's round `questions-vows-1`: almost any
goal that has to be worked for can be sworn, the engine alone counts the proof, a kept vow pays experience and
the trust of whoever heard it, and a broken one shuts its place until the next level."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import grudges, titles, trust, vows
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _end_exchange
from pantheon.engine.due import mark_due
from pantheon.engine.loot import scaled_xp
from pantheon.engine.oaths import reroll
from pantheon.engine.state import GameState, Job, Npc, Vow
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import tool_definitions
from pantheon.engine.wayback import way_back
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines, offer_choices, settle_offer
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

assert DATA.vows is not None
RULES = DATA.vows
FIND = "I vow to find who sold my sister"
WOLF = {"name": "Grey wolf", "tier": 1, "threat": "minion", "creature": "wolf"}
MARA = {"name": "Mara Voss", "tier": 1, "threat": "standard", "person": True}
BOAR = {"name": "Boar", "tier": 1, "threat": "standard", "creature": "boar"}
HARD = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1}


def commit(sim: Simulation, story: bool = True) -> Simulation:
    """As both play paths do it."""
    vows.settle(sim, story=story)
    titles.settle(sim, award=story)
    mark_due(sim)
    if story:
        return turn(sim)
    after = turn(sim)
    after.turn -= 1  # A player command is no turn of its own.
    return after


def wait(sim: Simulation, turns: int) -> Simulation:
    for _ in range(turns):
        sim = commit(sim)
    return sim


def propose(sim: Simulation, said: str = FIND, **args: Any) -> dict[str, Any]:
    sim.said = f'I set the cup down. "{said}," I tell the table.'
    return call(sim, "propose_vow", **{"words": said, "kind": "rolls", **args})


def swear(sim: Simulation, said: str = FIND, **args: Any) -> Simulation:
    propose(sim, said, **args)
    sim = commit(sim)
    vows.answer(sim, True)
    return commit(sim, story=False)


def tam(sim: Simulation) -> Simulation:
    call(
        sim,
        "introduce_npc",
        name="Tam",
        region="ford_reaches",
        tier=1,
        role="ferryman",
        disposition="neutral",
        reason="x",
    )
    return sim


def roll(sim: Simulation, outcome: Outcome, vow: int = 1, **more: Any) -> Simulation:
    call(sim, "request_check", **{**HARD, **more}, vow=vow)
    sim.checks[next(reversed(sim.checks))] = outcome
    return commit(sim)


def fight(sim: Simulation, *foes: dict[str, Any], fall: int | None = None, low: bool = False) -> Simulation:
    """A won fight, or one the story ends with only the first `fall` foes down."""
    call(sim, "start_fight", foes=list(foes), reason="x")
    assert sim.state.fight is not None
    if low:
        hurt = sim.state.hp - sim.state.max_hp // 3
        sim.emit("effect_applied", {"kind": "damage", "amount": hurt, "source": "exchange", "reason": "x"})
    listed = sim.state.fight.foes
    for foe in listed if fall is None else listed[:fall]:
        sim.emit("foe_hit", {"foe": foe.id, "hits": foe.hits_left, "damage": foe.hp})
    if fall is None:
        _end_exchange(sim, None)
    else:
        call(sim, "end_fight", reason="it breaks off")
    if low:
        sim.emit("effect_applied", {"kind": "heal", "amount": sim.state.wounds, "source": "x", "reason": "x"})
    return commit(sim)


def person(sim: Simulation, name: str = "Tam") -> Npc:
    found = trust.find(sim.state, name)
    assert found is not None
    return found


def only(sim: Simulation) -> Vow:
    assert len(sim.state.vows) == 1
    return sim.state.vows[0]


def all_events(sim: Simulation) -> list[tuple[str, dict[str, Any]]]:
    return [*getattr(sim, "history", []), *sim.events]


def kinds(sim: Simulation) -> list[str]:
    return [t for t, _ in all_events(sim)]


# Whose words they are.


def test_eng01_mf_s9_only_the_players_words_make_a_vow() -> None:
    sim = make()
    assert "swore nothing" in refused(sim, "propose_vow", words=FIND, kind="rolls")
    sim.said = f'I set the cup down. "{FIND}, whatever it costs," I tell Tam.'
    for changed in (
        "I vow to find my sister",
        FIND,  # The rest of the sentence was left out.
        f"{FIND}, whatever it costs, by winter",
        "find who sold my sister, whatever it costs",
    ):
        assert "words" in refused(sim, "propose_vow", words=changed, kind="rolls")
    call(sim, "propose_vow", words=f"{FIND}, whatever it costs", kind="rolls")
    assert sim.state.vow_offer is not None and not sim.state.vows  # Offered, not sworn.
    assert sim.state.vow_offer.words == f"{FIND}, whatever it costs"
    made = {t["name"] for t in tool_definitions(DATA)}
    assert {n for n in made if "vow" in n} == {"propose_vow", "offer_vow_end"}


def test_mf_s9_the_typed_vow_is_matched_through_quotes_case_and_apostrophes() -> None:
    sim = make()
    sim.said = "*I\u2019ll swear I won\u2019t rest.* Then I go."
    call(sim, "propose_vow", words="i'll swear I won't rest", kind="rolls")
    assert sim.state.vow_offer is not None
    assert sim.state.vow_offer.words == "I\u2019ll swear I won\u2019t rest"


def test_mf_s9_the_tool_is_offered_only_when_the_player_swears_something() -> None:
    state = make().state
    assert "propose_vow" in turn_tools(state, f"{FIND}.", narrated=True)
    for said in ("I look for my sister", "[I swear the Oath. Narrate it.]", "He made me swear"):
        assert "propose_vow" not in turn_tools(state, said, narrated=True)


def test_mf_s9_the_story_never_suggests_a_vow() -> None:
    actions = [{"label": label, "cost": "time"} for label in ("I vow to come back", "Wait", "Leave")]
    assert "player's own" in refused(make(), "suggest_actions", actions=actions)


# What may be sworn.


@pytest.mark.parametrize(
    "said",
    [
        "I vow to reach the next level",
        "I swear I will become a tier above him",
        "I vow to survive ten days",
        "I vow to save up a hundred silver",
    ],
)
def test_eng01_mf_s9_goals_that_come_anyway_are_refused(said: str) -> None:
    sim = make()
    sim.said = said
    assert "comes with time" in refused(sim, "propose_vow", words=said, kind="rolls")


def test_mf_s9_a_name_with_silver_in_it_is_no_coin_goal() -> None:
    propose(make(), "I swear to save the Silver Lady")


@pytest.mark.parametrize("bare", ["I swear", "I swear it", "I vow to do so"])
def test_eng01_mf_s9_a_vow_names_its_goal(bare: str) -> None:
    sim = make()
    sim.said = f"I will reach level five, {bare}."
    assert "names no goal" in refused(sim, "propose_vow", words=bare, kind="rolls")


def test_eng02_mf_s9_a_target_must_fit_its_kind() -> None:
    sim = tam(make())
    sim.said = FIND
    for kind, target, why in (
        ("foes", "", "name the creature"),
        ("foes", "Tam", "holds no grudge"),
        ("rule", "eat", "one of the rules"),
        ("rift", "nowhere", "names a rift"),
        ("jobs", "wolf", "no target"),
        ("rolls", "wolf", "no target"),
    ):
        assert why in refused(sim, "propose_vow", words=FIND, kind=kind, target=target)
    assert "not someone" in refused(sim, "propose_vow", words=FIND, kind="rolls", heard_by="Nobody")
    assert "sworn Oath" in refused(sim, "propose_vow", words=FIND, kind="rolls", against_oath="kept_light")


def test_mf_s9_no_vow_is_weighed_in_a_fight() -> None:
    sim = make()
    call(sim, "start_fight", foes=[WOLF], reason="x")
    sim.said = FIND
    assert "fight" in refused(sim, "propose_vow", words=FIND, kind="rolls")


def test_mf_s9_two_places_and_one_great_vow() -> None:
    sim = swear(make(), kind="rolls", size="great")
    sim.said = "I vow to end this"
    assert "one great" in refused(sim, "propose_vow", words=sim.said, kind="jobs", size="great")
    sim = swear(sim, "I vow to work for the house", kind="jobs")
    sim.said = "I vow to end this"
    assert "none is free" in refused(sim, "propose_vow", words=sim.said, kind="rift")


def test_mf_s9_a_goal_already_open_is_not_sworn_twice() -> None:
    sim = swear(make(), kind="foes", target="wolf")
    sim.said = "I vow to end the wolves"
    assert "already open" in refused(sim, "propose_vow", words=sim.said, kind="foes", target="the wolf")


# The player's answer.


def test_mf_s9_the_card_shows_the_terms_and_leaving_is_free() -> None:
    sim = tam(make())
    propose(sim, heard_by="Tam")
    sim = commit(sim)
    card = vows.card(sim.state, DATA)
    assert card is not None and card["vow"] == f"“{FIND}.”"
    terms = dict(card["terms"])
    assert "three hard rolls" in terms["Kept when"] and "161 XP" in terms["Pays"] and "Tam" in terms["Pays"]
    assert "until your next level" in terms["If broken"]
    assert [c for c, _ in offer_choices(sim.state, WORLD)] == ["vow:swear", "vow:leave"]
    assert settle_offer(sim, "vow:leave") == ""
    sim = commit(sim, story=False)
    assert sim.state.vow_offer is None and not sim.state.vows and not sim.state.vow_shut
    assert not person(sim).deeds
    assert_replays(sim)


def test_mf_s9_an_offer_left_open_closes_with_the_next_turn() -> None:
    sim = make()
    propose(sim)
    sim = commit(commit(sim), story=False)
    assert sim.state.vow_offer is not None  # A command in between is no turn.
    sim = commit(sim)
    assert sim.state.vow_offer is None and "vow_left" in kinds(sim)
    with pytest.raises(Rejected):
        vows.answer(sim, True)


def test_mf_s9_an_oath_offer_goes_first() -> None:
    sim = make()
    propose(sim)
    sim.state.offered_on["kept_light"] = sim.state.day
    sim = commit(commit(sim))
    assert vows.card(sim.state, DATA) is None and sim.state.vow_offer is not None
    with pytest.raises(Rejected):
        vows.answer(sim, True)
    del sim.state.offered_on["kept_light"]
    assert vows.card(sim.state, DATA) is not None


def test_mf_s9_an_offer_to_move_in_goes_first() -> None:
    sim = tam(make())
    propose(sim)
    assert vows.waiting(sim.state) is not None
    sim.emit(
        "housemate_offered",
        {"npc": person(sim).id, "name": "Tam", "room": "kitchen", "room_name": "Kitchen", "turn": sim.turn},
    )
    assert vows.waiting(sim.state) is None


def test_mf_s9_a_vow_against_an_oath_says_so() -> None:
    sim = make()
    oath = DATA.oaths[0]
    sim.state.oaths.append(oath.id)
    propose(sim, against_oath=oath.id)
    card = vows.card(sim.state, DATA)
    assert card is not None and ["Take care", f"This goes against your {oath.name}."] in card["terms"]


# What proves one. Each kind with its near miss.


def test_eng01_mf_s9_foes_of_the_kind_and_tier_count() -> None:
    sim = swear(make(), "I vow to clear the wolves", kind="foes", target="Wolf")
    sim = fight(sim, {**WOLF, "tier": 0}, BOAR)  # Too weak, and another kind.
    assert only(sim).done == 0
    sim = fight(
        sim, WOLF, {**WOLF, "threat": "standard"}, fall=1
    )  # The one that got away counts for nothing.
    assert only(sim).done == 1
    sim = fight(sim, WOLF, WOLF)
    assert not sim.state.vows and "vow_kept" in kinds(sim)
    assert_replays(sim)


def test_eng01_mf_s9_an_elite_is_worth_three_to_a_great_vow_only() -> None:
    elite = {**WOLF, "threat": "elite"}
    great = fight(swear(make(), kind="foes", target="wolf", size="great"), elite)
    assert (only(great).done, only(great).need) == (3, 6)
    assert only(fight(swear(make(), kind="foes", target="wolf"), elite)).done == 1


def test_eng01_mf_s9_the_extra_foe_a_companion_brings_does_not_count() -> None:
    sim = swear(make(), kind="foes", target="wolf")
    call(sim, "start_fight", foes=[WOLF, WOLF], reason="x")
    assert sim.state.fight is not None
    sim.state.fight.foes[1].extra = True
    for foe in sim.state.fight.foes:
        foe.hits_left = 0
    _end_exchange(sim, None)
    assert only(sim).done == 1


def sworn_on_mara() -> Simulation:
    sim = make()
    call(sim, "start_fight", foes=[MARA], reason="x")
    call(sim, "end_fight", reason="she slips off", got_away=True)
    return swear(commit(sim), "I swear I will bring Mara Voss down", kind="foes", target="Mara Voss")


def test_eng01_mf_s9_a_person_who_holds_a_grudge_is_proof() -> None:
    sim = sworn_on_mara()
    assert (only(sim).target, only(sim).need) == ("1", 1)
    sim = fight(sim, {**MARA, "name": "Another"})
    assert only(sim).done == 0
    while sim.state.grudges[0].hook_id is None:
        call(sim, "advance_time", span="days", count=1, reason="x")
        sim = commit(sim)
    call(sim, "start_fight", grudge=1, reason="she comes")
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 0
    _end_exchange(sim, None)
    assert not sim.state.vows and "vow_kept" in kinds(sim)


def test_eng01_mf_s9_an_impossible_vow_is_released() -> None:
    sim = sworn_on_mara()
    grudges._end(sim, sim.state.grudges[0], "peace")
    before = (sim.state.xp, len(person(sim, "Mara Voss").deeds))
    sim = commit(sim)
    assert not sim.state.vows and not sim.state.vow_shut and "vow_released" in kinds(sim)
    assert (sim.state.xp, len(person(sim, "Mara Voss").deeds)) == before


def test_eng01_mf_s9_closing_a_rift_counts() -> None:
    sim = swear(make(), "I vow to close a rift", kind="rift")
    rift = next(r for r in DATA.rifts if r.core is not None)
    low = rift.model_copy(
        update={"id": "low", "floors": tuple(f.model_copy(update={"tier": 0}) for f in rift.floors)}
    )
    vows.rift_closed(sim, low)
    assert only(sim).done == 0
    small = rift.model_copy(update={"id": "small_rift_9"})
    great = swear(make(), "I vow to close a great rift", kind="rift", size="great")
    vows.rift_closed(great, small)
    assert only(great).done == 0  # Only one written into canon.
    vows.rift_closed(sim, small)
    assert not sim.state.vows


def test_eng01_mf_s9_the_rift_and_job_tools_tell_the_vows(monkeypatch: pytest.MonkeyPatch) -> None:
    """The counting is called where the game itself closes a rift or pays a job."""
    from tests.engine import test_jobs, test_small_rifts

    play = test_jobs.Play()
    play.sim.said = "I vow to work for the house"
    play.do("propose_vow", words=play.sim.said, kind="jobs", size="great")
    vows.answer(play.sim, True)
    play.commit()
    job = test_jobs.give(play, "find")
    test_jobs.prove(play, job)
    play.do("record_beat", beat_id=job.id, outcome="done", reason="paid")
    assert play.state.vows[0].done == 1
    closed: list[str] = []
    monkeypatch.setattr(vows, "rift_closed", lambda _sim, rift: closed.append(rift.id))
    small = test_small_rifts.opened(play)
    test_small_rifts.close(play, small)
    assert closed == [small.rift.id]


def test_eng01_mf_s9_the_core_of_a_named_rift_keeps_a_great_vow() -> None:
    from tests.engine.test_sunken_stair import _on_core_floor

    sim = _on_core_floor()
    sworn = {"words": "I vow to end the Stair", "kind": "rift", "size": "great", "target": "sunken_stair"}
    sim.said = sworn["words"]
    assert call(sim, "propose_vow", **sworn)["kept_when"].startswith("you destroy the core of")
    vows.answer(sim, True)
    sim.checks["c1"] = Outcome.SUCCESS
    call(sim, "close_core", reason="strike the column")
    assert not sim.state.vows and ("vow_kept" in kinds(sim))


def test_eng01_mf_s9_a_kind_never_met_can_be_let_go_free() -> None:
    """People have no creature name, so a vow against a kind of them would never count."""
    sim = swear(
        tam(make()), "I vow to bring down the enforcers", kind="foes", target="enforcer", heard_by="Tam"
    )
    assert "nothing" in vows.drop_price(sim.state, only(sim))
    vows.drop(sim, 1)
    assert "vow_released" in kinds(sim) and not person(sim).deeds and not sim.state.vow_shut
    sim = swear(commit(sim, story=False), "I vow to clear the wolves", kind="foes", target="wolves")
    sim = fight(sim, WOLF)
    assert only(sim).done == 1  # Wolves are the wolf the fight names.
    vows.drop(sim, only(sim).id)
    assert "vow_broken" in kinds(sim)


def test_eng01_mf_s9_the_companions_extra_person_still_breaks_the_rule() -> None:
    sim = swear(make(), "I vow I will kill no one", kind="rule", target="people")
    call(sim, "start_fight", foes=[BOAR, MARA], reason="x")
    assert sim.state.fight is not None
    sim.state.fight.foes[1].extra = True
    for foe in sim.state.fight.foes:
        foe.hits_left = 0
    _end_exchange(sim, None)
    assert "vow_broken" in kinds(sim)


def test_eng01_mf_s9_the_tier_is_the_one_at_swearing() -> None:
    sim = make()
    propose(sim, "I vow to clear the wolves", kind="foes", target="wolf")
    sim.state.level = 11  # Tier 2.
    shown = vows.card(sim.state, DATA)
    assert shown is not None and "Tier 2" in str(shown["terms"])
    vows.answer(sim, True)
    assert only(sim).tier == 2


def test_eng01_mf_s9_walking_in_hurt_tries_no_rule() -> None:
    sim = swear(make(), "I vow I will never run", kind="rule", target="run")
    hurt = {"kind": "damage", "amount": sim.state.max_hp * 2 // 3, "source": "exchange", "reason": "x"}
    sim.emit("effect_applied", hurt)
    call(sim, "start_fight", foes=[BOAR], reason="x")
    sim.emit("effect_applied", {**hurt, "amount": 1})
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 0
    _end_exchange(sim, None)
    assert only(sim).done == 0


def test_eng01_mf_s9_every_vow_kept_moves_the_one_who_heard() -> None:
    """Two vows the listener remembers in the same words."""
    sim = tam(make())
    for number, target in ((1, "wolf"), (2, "boar")):
        said = f"I vow to bring down 3 of the {target}s"
        sim = swear(sim, said, kind="foes", target=target, heard_by="Tam")
        before = len(person(sim).deeds)
        for _ in range(3):
            sim = fight(sim, WOLF if number == 1 else BOAR)
        assert len(person(sim).deeds) == before + 1


def test_mf_s9_brackets_in_a_vow_stay_plain_text() -> None:
    from rich.text import Text

    line = ledger_lines([("vow_sworn", {"vow": {}, "words": "I vow to end [/bold] this"})], DATA)[0]
    assert "I vow to end [/bold] this" in Text.from_markup(line).plain


def job(**more: Any) -> Job:
    row = {"id": "job_1", "template": "t", "kind": "find", "rank": "D", "tier": 1, "name": "n", "task": "t"}
    row |= {"client": "c", "days": 7, "pay_cp": 100, "rumour_done": "d", "rumour_failed": "f"}
    return Job(**{**row, **more})


def test_eng01_mf_s9_jobs_count_at_the_tier_and_not_if_proved_before() -> None:
    sim = make()
    sim.state.jobs = [job(id="job_1"), job(id="job_2", steps=["look"])]
    sim = swear(sim, "I vow to work for the house", kind="jobs")
    vows.job_done(sim, job(id="job_1"))  # Nothing was left to do on it when the vow was sworn.
    vows.job_done(sim, job(id="job_3", tier=0))
    assert only(sim).done == 0
    vows.job_done(sim, job(id="job_2"))
    assert only(sim).done == 1


def test_eng01_mf_s9_the_running_rule_counts_only_hard_fights_that_went_badly() -> None:
    sim = swear(make(), "I vow I will never run", kind="rule", target="run")
    sim = fight(sim, BOAR)  # Never in danger: the rule was not tried.
    sim = fight(sim, WOLF, low=True)  # Only a minion.
    sim = fight(sim, BOAR, fall=0, low=True)  # Not won.
    assert only(sim).done == 0
    sim = fight(sim, BOAR, low=True)
    assert only(sim).done == 1
    call(sim, "start_fight", foes=[BOAR], reason="x")
    while sim.state.fight is not None:
        call(sim, "fight_move", move="flee", stat="agility")
    assert not sim.state.vows and sim.state.vow_shut == [sim.state.steps]


def test_eng01_mf_s9_a_drink_in_a_fight_breaks_the_tonic_rule() -> None:
    sim = swear(make(), "I vow to fight dry", kind="rule", target="tonics")
    sim.state.inventory["healing_tonic"] = 2
    call(sim, "start_fight", foes=[BOAR], reason="x")
    sim.emit("effect_applied", {"kind": "damage", "amount": 5, "source": "exchange", "reason": "x"})
    call(sim, "fight_move", move="item", item="healing_tonic", stat="vigor")
    assert not sim.state.vows and "vow_broken" in kinds(sim)


def test_eng01_mf_s9_sparing_people_counts_only_once_they_are_worn_down() -> None:
    sim = swear(make(), "I swear to spare them", kind="rule", target="people")
    sim = fight(sim, BOAR)  # A beast is no person.
    sim = fight(sim, MARA, fall=0)  # Talk before a blow landed.
    assert only(sim).done == 0
    call(sim, "start_fight", foes=[MARA], reason="x")
    sim.emit("foe_hit", {"foe": "f1", "hits": 1, "damage": 32})
    call(sim, "end_fight", reason="she yields")
    sim = commit(sim)
    assert only(sim).done == 1
    sim = fight(sim, MARA)
    assert not sim.state.vows and sim.state.vow_shut


# Rolls made for a vow.


def test_eng01_mf_s9_rolls_count_when_passed_and_not_too_close() -> None:
    sim = swear(make())
    assert "at least hard" in refused(sim, "request_check", **{**HARD, "difficulty": "routine"}, vow=1)
    assert "at least hard" in refused(sim, "request_check", **{**HARD, "challenge_tier": 0}, vow=1)
    assert "no vow 9" in refused(sim, "request_check", **HARD, vow=9)
    sim = roll(sim, Outcome.FAILURE)
    assert only(sim).done == 0
    sim = roll(sim, Outcome.SUCCESS_AT_COST)
    assert only(sim).done == 1
    counted = sim.turn - 1
    while "moved on lately" in (apply(sim) or ""):
        sim = commit(sim)
    assert sim.turn - counted == RULES.roll_gap


def apply(sim: Simulation) -> str | None:
    try:
        vows.check_terms(sim.state, DATA, 1, vows.Difficulty.HARD, 1)
    except Rejected as exc:
        return str(exc)
    return None


def nearly(size: str = "ordinary") -> Simulation:
    sim = swear(tam(make()), size=size, heard_by="Tam")
    while only(sim).done < only(sim).need - 1:
        sim = wait(roll(sim, Outcome.SUCCESS), RULES.roll_gap - 1)
    return sim


def test_eng01_mf_s9_a_failed_last_roll_takes_a_step_back() -> None:
    sim = nearly()
    sim = wait(roll(sim, Outcome.FAILURE), RULES.roll_gap - 1)
    assert only(sim).done == only(sim).need - 2
    sim = wait(roll(sim, Outcome.SUCCESS), RULES.roll_gap - 1)
    sim = roll(sim, Outcome.TRIUMPH)
    assert not sim.state.vows
    assert_replays(sim)


def test_eng01_mf_s9_a_great_vows_last_roll_is_severe() -> None:
    sim = nearly("great")
    assert "at least severe" in refused(sim, "request_check", **HARD, vow=1)
    sim = roll(sim, Outcome.SUCCESS, difficulty="severe")
    kept = next(p for t, p in all_events(sim) if t == "vow_kept")
    assert kept["xp"] == scaled_xp(DATA.rewards.xp["milestone"], make().state, DATA)


def test_eng01_mf_s9_a_reroll_replaces_the_roll(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = swear(make())
    call(sim, "request_check", **HARD, vow=1)
    check = next(reversed(sim.checks))
    sim.checks[check] = Outcome.FAILURE
    monkeypatch.setattr("pantheon.engine.oaths.rerollable", lambda _sim: check)
    data = reroll(sim, check)
    assert "vow" in data["summary"]
    sim.checks[check] = Outcome.SUCCESS  # The second roll stands, whatever the seed gave.
    assert only(commit(sim)).done == 1


def test_mf_s9_one_roll_a_turn_for_a_vow() -> None:
    sim = swear(make())
    call(sim, "request_check", **HARD, vow=1)
    assert "one roll a turn" in refused(sim, "request_check", **HARD, vow=1)


# The payoff.


def test_eng01_mf_s9_kept_pays_once_and_the_one_who_heard_remembers() -> None:
    sim = nearly()
    trust_before = person(sim).trust
    call(sim, "request_check", **HARD, vow=1)
    sim.checks[next(reversed(sim.checks))] = Outcome.SUCCESS
    assert "engine pays" in refused(sim, "grant_xp", kind="major", reason="kept the vow")
    sim = commit(sim)
    assert not sim.state.vows
    paid = [p for t, p in all_events(sim) if t == "xp_gained" and p["kind"] == "vow"]
    assert [p["amount"] for p in paid] == [scaled_xp(DATA.rewards.xp["major"], make().state, DATA)]
    assert person(sim).trust == trust_before + 10
    assert person(sim).deeds[-1].text == "You swore to find who sold your sister, and kept your word."
    told = ledger_lines(all_events(sim), DATA)
    assert any(line.startswith("[bold]Vow kept:[/bold]") and "+161 XP" in line for line in told)
    assert not any("(vow kept" in line for line in told)
    assert_replays(sim)
    sim.said = "I vow to find another way"  # Any other goal settled by rolls has to wait too.
    assert "until the next level" in refused(sim, "propose_vow", words=sim.said, kind="rolls")
    sim.state.level += 1
    call(sim, "propose_vow", words=sim.said, kind="rolls")


def test_mf_s9_no_listener_pays_xp_only() -> None:
    sim = swear(tam(make()), kind="foes", target="wolf")
    sim = fight(sim, WOLF, WOLF, WOLF)
    assert "vow_kept" in kinds(sim) and not person(sim).deeds


def test_eng01_mf_s9_broken_shuts_the_place_until_the_next_level() -> None:
    sim = swear(tam(make()), heard_by="Tam")
    xp = sim.state.xp
    vows.drop(sim, 1)
    sim = commit(sim, story=False)
    assert sim.state.xp == xp and person(sim).trust == -10
    assert person(sim).deeds[-1].text == "You swore to find who sold your sister, and gave it up."
    assert any(line.startswith("[bold]Vow given up:[/bold]") for line in ledger_lines(all_events(sim), DATA))
    sim = swear(sim, "I vow to work for the house", kind="jobs")
    sim.said = "I vow to end this"
    assert "1 shut" in refused(sim, "propose_vow", words=sim.said, kind="rift")
    sim.state.level += 1
    call(sim, "propose_vow", words=sim.said, kind="rift")


def test_eng01_mf_s9_nothing_before_swearing_counts() -> None:
    sim = make()
    propose(sim, "I vow to clear the wolves", kind="foes", target="wolf")
    sim = commit(sim)
    call(sim, "start_fight", foes=[WOLF, WOLF], reason="x")
    assert sim.state.fight is not None
    sim.emit("foe_hit", {"foe": "f1", "hits": 1, "damage": 32})
    _end_exchange(sim, None)
    with pytest.raises(Rejected, match="finish the fight"):
        vows.answer(sim, True)
    sim = make()
    sim = fight(sim, WOLF, WOLF)
    sim = swear(sim, "I vow to clear the wolves", kind="foes", target="wolf")
    assert only(sim).done == 0


# The story tests it.


def test_mf_s9_a_test_can_be_turned_down_at_no_cost() -> None:
    sim = swear(tam(make()), heard_by="Tam")
    sworn = only(sim).turn
    hook = {"description": "A dealer offers a name for a price", "due_condition": "soon", "tests_vow": 1}
    assert "too soon" in refused(sim, "register_hook", **hook)
    while "may be tested" not in due_material(sim.state, WORLD):
        sim = commit(sim)
    assert sim.turn - sworn == RULES.test_gap
    assert "no due" in refused(sim, "register_hook", **hook, due="day >= 9")
    hook_id = call(sim, "register_hook", **hook)["hook_id"]
    assert "one test" in refused(sim, "register_hook", **{**hook, "description": "Another"})
    sim = commit(sim)
    back = way_back(sim.state, DATA)
    assert back is None or back.id != f"hook:{hook_id}"
    before = (person(sim).trust, only(sim).done)
    call(sim, "resolve_hook", hook_id=hook_id, reason="walked on")
    sim = commit(sim)
    assert (person(sim).trust, only(sim).done) == before
    assert "too soon" in refused(sim, "register_hook", **{**hook, "description": "A second dealer"})


def test_mf_s9_a_settled_vow_closes_its_test() -> None:
    sim = wait(swear(make()), RULES.test_gap)
    call(sim, "register_hook", description="A dealer", due_condition="soon", tests_vow=1)
    vows.drop(sim, 1)
    assert all(h.resolved for h in sim.state.hooks if h.tests_vow)


# The rest of the game.


def test_mf_s9_the_narrator_reads_each_vow_and_what_moves_it() -> None:
    sim = swear(tam(make()), heard_by="Tam")
    told = due_material(sim.state, WORLD)
    assert f"“{FIND}.”" in told and "Tam heard it" in told and "request_check with vow 1, hard" in told
    assert "no roll for it yet" in due_material(roll(sim, Outcome.SUCCESS).state, WORLD)


def test_mf_s9_a_reckoning_leaves_vows_open() -> None:
    from tests.engine.test_grudges import beat

    sim = swear(make(), "I vow I will never run", kind="rule", target="run")
    call(sim, "start_fight", foes=[BOAR], reason="x")
    beat(sim)
    sim = swear(commit(sim), "I vow to clear the wolves", kind="foes", target="wolf")
    call(sim, "start_fight", foes=[WOLF, WOLF], reason="x")
    sim.emit("foe_hit", {"foe": "f1", "hits": 1, "damage": 32})
    beat(sim)
    assert [v.done for v in commit(sim).state.vows] == [0, 1]  # What fell before it still counts.


def test_game05_mf_s9_old_saves_have_no_vows() -> None:
    old = make().state.model_dump(mode="json")
    for name in ("vows", "vow_offer", "vows_made", "vow_shut", "vows_kept"):
        del old[name]
    state = GameState.model_validate(old)
    assert not state.vows and state.vow_offer is None and vows.card(state, DATA) is None


def test_eng06_mf_s9_the_same_seed_gives_the_same_vow() -> None:
    first, second = (fight(swear(make(), kind="foes", target="wolf"), WOLF, WOLF, WOLF) for _ in range(2))
    assert all_events(first) == all_events(second)
