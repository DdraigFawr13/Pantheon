"""MF2.S2 (D-189): clever and peaceful wins pay. The rules come from the owner's round `questions-peace-1`: a
foe gives in after as many passed rolls as the hits it has left, pays the same experience as beating it with
no body to search, and teaches as much of its kind; a grudge talked round pays half. Outcomes are forced."""

from typing import Any

import pytest

from pantheon.engine import bestiary, vows
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _end_exchange
from pantheon.engine.loot import foe_xp
from pantheon.engine.preview import modifier
from pantheon.engine.state import Creature, GameState, Job
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_preview
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.glossary import words
from pantheon.ui.cli.session import creature_entry
from pantheon.ui.cli.words import move_rule
from tests.engine.test_grudges import arrived, rematch, warned
from tests.engine.test_magic import force, of  # noqa: F401
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_rifts import RAT_ARG, inside
from tests.engine.test_vows import commit, swear

WOLF = {"name": "Split-Ear", "tier": 1, "threat": "standard", "creature": "wolf"}
PUP = {"name": "Pup", "tier": 1, "threat": "minion", "creature": "wolf"}
MARA = {"name": "Mara Voss", "tier": 1, "threat": "standard", "person": True}
TALK = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1}


def fight(*foes: dict[str, Any], sim: Simulation | None = None) -> Simulation:
    sim = sim or make()
    call(sim, "start_fight", foes=list(foes), reason="x")
    return calm(sim)


def calm(sim: Simulation) -> Simulation:
    """No blow lands, so only the settling moves."""
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.intent = "guard"
    return sim


def settle(sim: Simulation, target: str = "f1", **more: Any) -> dict[str, Any]:
    return call(sim, "fight_move", move="settle", stat="presence", target=target, **more)


def paid(sim: Simulation) -> list[int]:
    return [p["amount"] for p in of(sim.events, "xp_gained")]


# What it takes.


@pytest.mark.parametrize("passed", [Outcome.SUCCESS, Outcome.SUCCESS_AT_COST])
def test_eng09_mf2_s2_a_foe_gives_in_after_as_many_passes_as_its_hits(force: Any, passed: Outcome) -> None:  # noqa: F811
    force(passed)
    sim = fight(WOLF)
    worth = foe_xp(sim.state, DATA, sim.state.fight.foes[0])  # type: ignore[union-attr]
    settle(sim)
    assert sim.state.fight is not None and sim.state.fight.foes[0].hits_left == 1 and not paid(sim)
    calm(sim)
    assert "gives in" in settle(sim)["summary"]
    assert paid(sim) == [worth]
    assert sim.state.fight is None
    assert of(sim.events, "fight_ended") == [{"result": "settled"}]
    lines = "\n".join(ledger_lines(sim.events, DATA))
    assert "Split-Ear gives in" in lines and f"+{worth} XP (settled Split-Ear)" in lines
    assert_replays(sim)


def test_eng09_mf2_s2_a_failure_moves_nothing_and_the_blow_lands(force: Any) -> None:  # noqa: F811
    force(Outcome.FAILURE)
    sim = fight(WOLF)
    sim.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
    hp = sim.state.hp
    settle(sim)
    assert sim.state.fight is not None and sim.state.fight.foes[0].hits_left == 2
    assert sim.state.hp < hp and not of(sim.events, "foe_settled")


def test_eng09_mf2_s2_a_clean_pass_stops_that_foes_blow_and_a_triumph_counts_twice(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = fight(WOLF, PUP)
    sim.state.fight.foes[0].intent = "heavy"  # type: ignore[union-attr]
    hp = sim.state.hp
    settle(sim)
    fight_on = sim.state.fight
    assert fight_on is not None and [f.id for f in fight_on.standing] == ["f2"]  # Nothing carries on.
    assert sim.state.hp == hp and len(paid(sim)) == 1


def test_eng09_mf2_s2_wounding_first_makes_it_easier_and_a_later_kill_is_a_kill(force: Any) -> None:  # noqa: F811
    force(Outcome.SUCCESS)
    sim = fight(MARA)
    sim.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
    call(sim, "fight_move", move="attack", stat="vigor", target="f1")
    settle(sim)
    assert sim.state.fight is None and len(paid(sim)) == 1 and not of(sim.events, "loot_granted")
    other = fight(MARA)
    settle(other)
    other.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
    call(other, "fight_move", move="attack", stat="vigor", target="f1")
    assert of(other.events, "fight_ended") == [{"result": "victory"}] and of(other.events, "loot_granted")


def test_gm02_mf2_s2_the_odds_are_an_attacks_without_the_weapon() -> None:
    sim = fight(MARA)
    sim.state.equipped.clear()
    checks = [{"move": m, "stat": "presence", "target": "f1"} for m in ("attack", "settle")]
    attack, talk = (check_preview(sim.state, DATA, c).chance for c in checks)
    assert attack == talk
    assert "pass" in move_rule(sim.state, DATA, checks[1])


def test_eng02_mf2_s2_it_takes_no_skill_or_trait_and_needs_a_foe() -> None:
    sim = fight(MARA)
    skill = next(iter(sim.state.skills), "lore")
    base = {"move": "settle", "stat": "presence", "target": "f1"}
    assert "no skill" in refused(sim, "fight_move", **base, skill=skill)
    assert "trait" in refused(sim, "fight_move", **base, trait=True)
    assert "target" in refused(sim, "fight_move", **{**base, "target": "f9"})


# What it pays.


def test_eng09_mf2_s2_only_the_fallen_are_searched_in_a_mixed_fight(force: Any) -> None:  # noqa: F811
    force(Outcome.SUCCESS)
    sim = fight(PUP, MARA)
    call(sim, "fight_move", move="attack", stat="vigor", target="f1")
    while sim.state.fight is not None:
        calm(sim)
        if sim.state.fight.standing[0].id == "f1":
            sim.state.fight.foes[0].intent = "strike"
            call(sim, "fight_move", move="attack", stat="vigor", target="f1")
        else:
            settle(sim, "f2")
    sources = {p["source"] for p in of(sim.events, "loot_granted")}
    assert sources and not any("Mara" in s for s in sources) and len(paid(sim)) == 2
    assert of(sim.events, "fight_ended")[-1]["result"] == "settled"


def test_eng09_mf2_s2_a_person_never_pays_for_settling_twice(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = fight(MARA)
    settle(sim)
    assert len(paid(sim)) == 1
    sim = fight({**MARA, "name": "mara voss"}, sim=turn(sim))
    settle(sim)
    assert not paid(sim) and any("before" in line for line in ledger_lines(sim.events, DATA))
    assert_replays(sim)
    pack = fight(PUP, sim=turn(sim))
    settle(pack)
    pack = fight(PUP, sim=turn(pack))
    settle(pack)
    assert len(paid(pack)) == 1  # Beasts of one name are not one beast.


def test_eng09_mf2_s2_two_of_one_name_in_a_fight_both_pay(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = fight(MARA, MARA)
    settle(sim)
    settle(sim, "f2")
    assert len(paid(sim)) == 2


def test_eng09_mf2_s2_no_story_experience_on_top_and_none_without_a_roll(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = fight(PUP, MARA)
    settle(sim)
    assert sim.state.fight is not None
    assert "gave in" in refused(sim, "grant_xp", kind="minor", reason="x")
    other = fight(MARA)
    call(other, "end_fight", reason="she yields")
    assert not paid(other)


def test_eng09_mf2_s2_no_grudge_is_left_and_running_leaves_the_others(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = fight(MARA, PUP)
    settle(sim)
    call(sim, "end_fight", reason="it bolts", got_away=True)
    assert [g.name for g in sim.state.grudges] == ["Pup"]


# What it teaches.


def test_eng09_mf2_s2_a_settled_creature_gives_a_point_and_the_edge_helps(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = make()
    sim.state.creatures["wolf"] = Creature(name="wolf", tier=1, down=1, settled=1)
    fight(PUP, sim=sim)
    check = {"move": "settle", "stat": "presence", "target": "f1"}
    before = check_preview(sim.state, DATA, check).chance
    settle(sim)
    known = sim.state.creatures["wolf"]
    assert (known.down, known.settled, bestiary.points(known)) == (1, 2, 3)
    fight(PUP, sim=sim)
    after = check_preview(sim.state, DATA, check).chance
    assert before is not None and after is not None and after - before == 5
    entry = creature_entry(DATA, known)
    assert (entry["down"], entry["settled"]) == (1, 2)


# What it does not count for.


def test_eng09_mf2_s2_a_hunt_and_a_vow_to_bring_down_are_not_moved(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    quarry = DATA.foes[0]
    sim = swear(make(), "I vow to bring down three", kind="foes", target=quarry.name)
    sim.state.jobs.append(
        Job.model_construct(id="job_9", foe=quarry.id, foes=3, fallen=0)  # type: ignore[call-arg]
    )
    arg = {"name": quarry.name, "tier": quarry.tier, "threat": quarry.threat, "creature": quarry.name}
    fight(arg, sim=sim)
    while sim.state.fight is not None:
        settle(calm(sim))
    assert sim.state.vows[0].done == 0 and sim.state.jobs[0].fallen == 0


def test_eng09_mf2_s2_a_vow_to_spare_people_counts_it(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = swear(make(), "I swear to spare them", kind="rule", target="people")
    settle(fight(MARA, sim=sim))
    assert sim.state.vows[0].done == 1


def test_eng09_mf2_s2_a_rift_floor_is_won_but_the_last_guardian_must_fall(force: Any) -> None:  # noqa: F811
    force(Outcome.TRIUMPH)
    sim = inside()
    call(sim, "start_fight", foes=[RAT_ARG], reason="x")
    while sim.state.fight is not None:
        settle(calm(sim))
    call(sim, "clear_floor", reason="quiet")
    assert sim.state.rift is not None
    call(sim, "descend", reason="on")
    rift = next(r for r in sim.rules.data.rifts if r.id == sim.state.rift.rift)
    while sim.state.rift.floor != rift.floors[-1].n:
        sim.state.rift.floor += 1
    sim.state.fight = fight(MARA).state.fight
    assert "guardian" in refused(sim, "fight_move", move="settle", stat="presence", target="f1")


# A grudge.


def test_eng09_mf2_s2_a_grudge_talked_round_pays_half_of_beating_it() -> None:
    sim = warned(MARA)
    grudge = sim.state.grudges[0]
    whole = DATA.rewards.foe_xp[grudge.threat]
    check_id = call(sim, "request_check", grudge=1, **TALK)["check_id"]
    sim.checks[check_id] = Outcome.SUCCESS
    assert "grudge" in refused(sim, "grant_xp", kind="minor", reason="x")
    sim = commit(sim)
    history = sim.history  # type: ignore[attr-defined]
    assert [p["amount"] for t, p in history if t == "xp_gained"] == [whole // 2]
    assert_replays(sim)
    fight(MARA, sim=sim)
    assert "mara voss" in sim.state.settled_people


def test_eng09_mf2_s2_a_grudge_that_will_not_listen_pays_nothing() -> None:
    sim = warned(MARA)
    sim.checks[call(sim, "request_check", grudge=1, **TALK)["check_id"]] = Outcome.FAILURE
    call(sim, "grant_xp", kind="minor", reason="learned something")
    sim = commit(sim)
    assert sim.state.grudges


def test_eng09_mf2_s2_settling_a_rematch_pays_in_full_and_ends_it(force: Any) -> None:  # noqa: F811
    sim = rematch(arrived(PUP))
    force(Outcome.SUCCESS)
    worth = foe_xp(sim.state, DATA, sim.state.fight.foes[0])  # type: ignore[union-attr]
    while sim.state.fight is not None:
        settle(calm(sim))
    assert paid(sim) == [worth] and not sim.state.grudges
    assert of(sim.events, "grudge_ended")[0]["how"] == "peace"
    assert sim.state.creatures["wolf"].settled == 1


def test_eng09_mf2_s2_one_roll_never_pays_twice() -> None:
    sim = warned(MARA)
    sim = swear(sim, "I vow to find who sold my sister")
    vow = sim.state.vows[0]
    vow.roll_ready = True  # type: ignore[misc]
    assert "one roll" in refused(sim, "request_check", grudge=1, vow=vow.id, **TALK)
    assert "one roll" in refused(sim, "request_check", grudge=1, job="job_9", **TALK)
    assert vows.find(sim.state, vow.id) is not None


# Around it.


def test_eng09_mf2_s2_a_companion_holds_back_while_the_character_talks(
    force: Any,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from pantheon.engine import companion

    seen: list[bool] = []
    monkeypatch.setattr(companion, "act", lambda sim, target, strike=True: seen.append(strike))
    force(Outcome.SUCCESS)
    sim = fight(MARA)
    settle(sim)
    call(calm(sim), "fight_move", move="guard", stat="vigor")
    assert seen == [False, True]


def test_ops_mf2_s2_older_saves_load_and_a_win_is_still_a_win() -> None:
    old = GameState.model_validate_json(GameState().model_dump_json(exclude={"settled_people"}))
    assert old.settled_people == []
    sim = fight(MARA)
    sim.state.fight.foes[0].hits_left = 0  # type: ignore[union-attr]
    _end_exchange(sim, None)
    assert of(sim.events, "fight_ended") == [{"result": "victory"}]


def test_gam02_mf2_s2_the_reasons_beside_a_settle_name_what_the_character_knows() -> None:
    sim = fight(WOLF)
    sim.state.creatures["wolf"] = Creature(name="wolf", tier=1, down=10)
    check = {"move": "settle", "stat": "presence", "target": "f1"}
    assert "Mastered foe" in dict(modifier(sim.state, DATA, check).parts)


# What makes it easier (MF16.S18, D-251).


TOLD = ["Mara Voss sways on her feet. She has not eaten in three days, she says, and her hands shake."]
SAID = "I hold out my bread and tell her it is hers if she walks away."
OFFER = {"gives": "my bread", "wants": "she has not eaten in three days"}
SETTLE = {"move": "settle", "stat": "presence", "target": "f1"}


def hungry(*foes: dict[str, Any], said: str = SAID) -> Simulation:
    sim = fight(*(foes or (MARA,)))
    sim.told, sim.said = [*TOLD], said
    return sim


def percent(sim: Simulation, **check: Any) -> int:
    return check_preview(sim.state, DATA, {**SETTLE, **check}).percent


@pytest.mark.parametrize("conditions", [("pinned",), ("disarmed",), ("pinned", "disarmed")])
def test_eng01_mf16_s18_a_pinned_or_disarmed_foe_is_easier_to_talk_down(conditions: tuple[str, ...]) -> None:
    sim = hungry(MARA, PUP)
    before, other = percent(sim), percent(sim, target="f2")
    sim.state.fight.foes[0].conditions = dict.fromkeys(conditions, 2)  # type: ignore[union-attr]
    assert percent(sim) == before + 10  # Both together count once.
    assert percent(sim, target="f2") == other
    named = max(conditions).capitalize()
    assert f"{named} foe" in dict(modifier(sim.state, DATA, SETTLE).parts)
    sim.state.fight.foes[0].conditions = dict.fromkeys(conditions, 0)  # type: ignore[union-attr]
    assert percent(sim) == before


@pytest.mark.parametrize("move", ["attack", "guard", "flee", "study"])
def test_eng01_mf16_s18_no_other_move_gains(move: str) -> None:
    sim = hungry(WOLF)
    check = {"move": move, "stat": "vigor", "target": "f1" if move in ("attack", "study") else None}
    before = percent(sim, **check)
    sim.state.fight.foes[0].conditions = {"pinned": 2, "disarmed": 2}  # type: ignore[union-attr]
    assert percent(sim, **check) == before
    assert "offer goes only with" in refused(sim, "fight_move", **check, offer=OFFER)


def test_eng01_mf16_s18_a_really_good_offer_adds_ten_and_says_why() -> None:
    sim = hungry()
    before = percent(sim)
    assert percent(sim, offer=OFFER) == before + 10
    assert "Really good offer" in dict(modifier(sim.state, DATA, {**SETTLE, "offer": OFFER}).parts)
    card = str(fight_card(sim.state, sim.rules, {**SETTLE, "offer": OFFER}))
    assert OFFER["wants"] in card and "+2" in card
    assert "wants what you offer" not in str(fight_card(sim.state, sim.rules, SETTLE))
    sim.state.fight.foes[0].conditions = {"pinned": 2}  # type: ignore[union-attr]
    assert percent(sim, offer=OFFER) == before + 20
    shown = check_preview(sim.state, DATA, {**SETTLE, "offer": OFFER}).chance
    settle(sim, offer=OFFER)
    (rolled,) = of(sim.events, "check_resolved")
    assert rolled["chance"] == shown  # The odds and the roll agree (GAME-02).
    assert_replays(sim)


@pytest.mark.parametrize(
    ("offer", "why"),
    [
        ({**OFFER, "gives": "a bag of gold"}, "offer.gives"),
        ({**OFFER, "gives": ""}, "offer.gives"),
        ({**OFFER, "wants": "she longs for the sea"}, "offer.wants"),
        ({**OFFER, "wants": "eaten"}, "offer.wants"),
    ],
)
def test_eng02_mf16_s18_an_offer_nobody_made_or_wants_is_refused(offer: dict[str, str], why: str) -> None:
    sim = hungry()
    assert why in refused(sim, "fight_move", **SETTLE, offer=offer)


def test_eng02_mf16_s18_a_suggested_offer_is_in_its_label_and_rolls_when_picked(force: Any) -> None:  # noqa: F811
    force(Outcome.SUCCESS)
    sim = hungry(said="I wait.")

    def suggest(label: str) -> dict[str, Any]:
        rows = [
            {
                "label": label,
                "violent": False,
                "cost": "The bread is gone.",
                "fight": {**SETTLE, "offer": OFFER},
            },
            {"label": "Strike at her", "violent": True, "fight": {**SETTLE, "move": "attack"}},
            {"label": "Hold your ground", "violent": False, "fight": {"move": "guard", "stat": "vigor"}},
        ]
        return {"actions": rows}

    assert "offer.gives" in refused(sim, "suggest_actions", **suggest("Beg her to stop"))
    call(sim, "suggest_actions", **suggest("Offer her my bread"))
    check = sim.state.suggested[0].check
    assert check is not None and check["offer"] == OFFER
    sim.told, sim.said = [], "Offer her my bread (presence)"  # The scene it quotes may be long past.
    call(sim, "fight_move", **check)
    assert of(sim.events, "foe_settled")


def test_eng02_mf16_s18_a_trick_takes_no_offer() -> None:
    sim = hungry()
    trick = {"result": "down", "uses": "ground"}
    said = refused(sim, "fight_move", move="trick", stat="agility", target="f1", trick=trick, offer=OFFER)
    assert "offer" in said


def test_eng01_mf16_s18_the_popups_of_pinned_and_disarmed_say_so() -> None:
    sim = hungry()
    for word in ("pinned", "disarmed"):
        assert "to give up get +2." in " ".join(words(DATA)[word][1](sim.state, DATA))
    assert "to give up get" not in " ".join(words(DATA)["prone"][1](sim.state, DATA))


def test_guard_and_settlement_replay_old_and_new_damage_units() -> None:
    from pantheon.engine.settle import give_in
    from pantheon.engine.state import own_copy, replay

    sim = fight(MARA)
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    before = own_copy(sim.state)
    ref = {"foe": foe.id, "name": foe.name}
    assert replay([("guard_stopped", ref)], before) == before
    old = replay([("foe_settled", {**ref, "hits": 1})], before)
    assert old.fight and old.fight.foes[0].hp == foe.hp - 1
    hp, hits = foe.hp, foe.hits_left
    start = len(sim.events)
    give_in(sim, foe)
    events = sim.events[start:]
    assert events == [("foe_settled", {**ref, "hits": hits, "damage": hp, "left": 0})]
    assert replay(events, before) == sim.state
