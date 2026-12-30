"""MF.S10 (D-178, ENG-01, ENG-02): a week the player spends on two things, settled and paid by the engine
while the world moves. Spec: docs/specs/downtime.md."""

import dataclasses
import inspect
from typing import Any

import pytest

from pantheon.engine import jobs, tools, weeks
from pantheon.engine.calendar import MINUTES_PER_DAY, day_and_month
from pantheon.engine.checks import Outcome
from pantheon.engine.commands import allocate_point, choose_profession
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.preview import chance
from pantheon.engine.progression import pick_skill, rank_cap
from pantheon.engine.state import Beast, Companion, GameState, Grudge, Home, Housemate, Job, Npc, replay
from pantheon.engine.talents import choose_talent
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_preview, tool_definitions
from pantheon.engine.traits import skill_data
from pantheon.narrator.assemble import due_material
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_trust import who

assert DATA.weeks is not None and DATA.home is not None
WEEK = DATA.weeks
BED = 700
PAY = 700
ODDS = {"stat": "vigor", "difficulty": "hard", "challenge_tier": 1, "stakes": "x"}


def settled(sim: Simulation) -> Simulation:
    """The picks a new character owes are made."""
    if sim.state.needs_profession:
        choose_profession(sim, "merchant")
    while sim.state.skill_offers:
        pick_skill(sim, sim.state.skill_offers[0][0])
    if sim.state.talent_offers:
        choose_talent(sim, sim.state.talent_offers[0])
    while sim.state.free_points:
        allocate_point(sim, "vigor")
    return sim


def ready(purse: int = 5_000, **kwargs: Any) -> Simulation:
    """In Cinder Ford with coin, at the first turn a week is open."""
    sim = settled(make(**kwargs))
    sim.emit("currency_changed", {"delta_cp": purse - sim.state.purse_cp, "reason": "savings"})
    for hook in [h for h in sim.state.hooks if not h.resolved]:
        sim.emit("hook_closed", {"hook_id": hook.id, "reason": "a clean slate"})
    sim.turn = WEEK.gap_turns
    return sim


def scene(sim: Simulation) -> Simulation:
    """The narrator's own run of the turn that tells the week."""
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn)


def of(sim: Simulation, kind: str) -> list[dict[str, Any]]:
    return [p for t, p in sim.events if t == kind]


def says(sim: Simulation, picks: str) -> str:
    """A refused week's reason; it changed nothing and rolled nothing."""
    before, rng = len(sim.events), sim.rng.state()
    with pytest.raises(Rejected) as caught:
        weeks.spend(sim, picks)
    assert len(sim.events) == before and sim.rng.state() == rng
    return str(caught.value)


def card(sim: Simulation) -> dict[str, Any]:
    before = len(sim.events)
    shown = weeks.card(sim.state, sim.rules.data, sim.turn)
    assert len(sim.events) == before and shown is not None
    return shown


def pick(sim: Simulation, pick_id: str) -> dict[str, Any]:
    return next(p for p in card(sim)["picks"] if p["id"] == pick_id)


def thread(sim: Simulation, text: str = "Senna asked about the sack") -> int:
    return int(
        call(sim, "register_hook", description=text, due_condition="later", source_choice="x")["hook_id"]
    )


def meet(sim: Simulation, name: str = "Tam", disposition: str = "friendly") -> Npc:
    call(sim, "introduce_npc", name=name, role="rifter", tier=1, disposition=disposition)
    return who(sim, name)


def grudge(sim: Simulation, comes_in: int, rift: str | None = None, number: int = 1) -> None:
    """A foe with a grudge the character has heard of, arriving in this many days."""
    held = Grudge(
        id=number, name=f"the toll man {'again' * number}", tier=1, threat="standard", person=True,
        cause="fled", day=sim.state.day, returns_on=sim.state.day, rift=rift, floor=1 if rift else None,
    )  # fmt: skip
    sim.emit("grudge_formed", {"grudge": held.model_dump(mode="json")})
    hook_id = add_engine_hook(sim, f"{held.name} is looking", "later", "x", grudge=number)
    sim.emit(
        "grudge_warned",
        {
            "grudge": number, "name": held.name, "tier": 1, "threat": "elite", "extra_hits": 0,
            "comes_on": sim.state.day + comes_in, "hook_id": hook_id,
        },
    )  # fmt: skip


def injured(sim: Simulation) -> None:
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "a fall"})


# When, and what a week is.


def test_a_week_needs_a_town_and_ten_turns() -> None:
    sim = ready()
    sim.turn = WEEK.gap_turns - 1
    assert "turns" in says(sim, "train lore; work")
    assert weeks.offer(sim.state, DATA, sim.turn) is None
    sim.turn = WEEK.gap_turns
    weeks.spend(sim, "train lore; work")
    later = turn(sim)
    later.turn = sim.turn + WEEK.gap_turns - 1
    assert "turns" in says(later, "train lore; work")
    later.turn += 1
    weeks.spend(later, "train lore; work")
    away = ready()
    call(away, "travel_to", place="greywater_shrine", reason="the road")
    assert "town with a job board" in says(away, "train lore; work")


@pytest.mark.parametrize(
    ("event", "reason"),
    [
        (("downed", {"reason": "x"}), "Downed"),
        (("rift_entered", {"rift": "sunken_stair"}), "rift"),
        (("died", {}), "dead"),
        (("retired", {"name": "x"}), "retired"),
    ],
)
def test_a_week_is_not_for_the_downed_or_in_a_rift(event: tuple[str, dict[str, Any]], reason: str) -> None:
    sim = ready()
    sim.emit(*event)
    assert reason in says(sim, "train lore; work")


def test_a_week_waits_for_a_fight_and_an_open_choice() -> None:
    sim = ready()
    call(
        sim,
        "start_fight",
        foes=[{"name": "a thug", "tier": 1, "threat": "minion", "person": True}],
        reason="x",
    )
    assert "fight" in says(sim, "train lore; work")
    sim = ready()
    sim.state.lesson_offer = ["spark_bolt"]
    assert "choice" in says(sim, "train lore; work")
    sim = ready()
    sim.state.level = 0
    assert "Level 1" in says(sim, "train lore; work")


def test_d223_a_free_point_does_not_hold_up_a_week() -> None:
    sim = ready()
    sim.state.free_points = 1
    assert weeks.refusal(sim.state, sim.rules.data, sim.turn) == ""


def test_two_different_picks() -> None:
    sim = ready()
    for text in ("work", "work; work", "work; dance", "work; train lore; thread", ""):
        says(sim, text)
    assert "takes nothing" in says(sim, "work lore; train lore")


def test_the_card_and_the_week() -> None:
    sim = ready()
    shown = card(sim)
    assert shown["label"] == "Spend a week in Cinder Ford"
    assert shown["hint"] == "two things of your choice"
    assert shown["title"] == "A week in Cinder Ford"
    assert shown["cost"].startswith("Bed and board: 7 sp for the week.")
    assert shown["warns"] == []
    assert [p["name"] for p in shown["picks"]] == [
        "Train a skill", "Work for pay", "Work at your trade", "Spend time with someone",
        "Follow up a thread", "Have an Injury healed",
    ]  # fmt: skip
    assert all(set(p) == {"id", "name", "gives", "off", "ask", "targets"} for p in shown["picks"])
    assert pick(sim, "work")["gives"] == "7 sp, with no roll." and pick(sim, "work")["targets"] is None
    assert pick(sim, "heal")["off"] == "You have no Injury."
    assert pick(sim, "person")["off"] and pick(sim, "thread")["off"]
    assert "lore" in [t["id"] for t in pick(sim, "train")["targets"]]


def test_a_week_passes_exactly_its_days_and_rests_at_the_end() -> None:
    sim = ready()
    sim.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"})
    before = sim.state.minutes
    weeks.spend(sim, "train lore; work")
    assert sim.state.minutes - before == 7 * MINUTES_PER_DAY
    assert sim.state.wounds == 0
    week = sim.state.week
    assert week is not None and (week.turn, week.day, week.town, week.days) == (10, 0, "cinder_ford", 7)
    assert week.cut_by is None and week.lines
    assert_replays(sim)


# One test a pick.


def test_train_in_a_week_gives_seven_points_and_takes_a_teachers_fee() -> None:
    sim = ready()
    points = DATA.rewards.training.points_per_rank
    cap = rank_cap(sim.state, DATA, skill_data(sim.state, DATA, "lore"))
    weeks.spend(sim, "train lore; work")
    assert [(p["skill"], p["days"]) for p in of(sim, "trained")] == [("lore", 7)]
    rank, left = 0, 7
    while rank < cap and left >= points * (rank + 1):
        rank, left = rank + 1, left - points * (rank + 1)
    assert sim.state.skills.get("lore", 0) == rank and sim.state.skill_progress.get("lore", 0) == left
    assert_replays(sim)


def turn_to(sim: Simulation) -> Simulation:
    """The next turn a week is open."""
    after = settled(turn(sim))
    after.turn = sim.turn + WEEK.gap_turns
    return after


def test_train_refusals() -> None:
    sim = ready()
    assert "not on the sheet" in says(sim, "train fireball; work")
    sim.state.skills["lore"] = 99
    assert "cap" in says(sim, "train lore; work")
    assert "lore" not in [t["id"] for t in pick(sim, "train")["targets"]]
    assert "which" in says(sim, "train; work")


def test_a_teacher_is_paid_for_the_days() -> None:
    from tests.engine.test_affinity_learning import COMMON_FLAME, _with_teacher

    sim = settled(_with_teacher([COMMON_FLAME]))
    sim.turn = WEEK.gap_turns
    sim.emit("currency_changed", {"delta_cp": 5_000 - sim.state.purse_cp, "reason": "savings"})
    target = f"{COMMON_FLAME}@ilse_varrow"
    assert target in [t["id"] for t in pick(sim, "train")["targets"]]
    weeks.spend(sim, f"train {target}; work")
    fee = -next(p["delta_cp"] for p in of(sim, "currency_changed") if "Ilse Varrow" in p["reason"])
    assert fee == 7 * 2 * 100  # Seven days at 2 sp.
    assert sim.state.purse_cp == 5_000 + PAY - BED - fee
    assert of(sim, "trained")[-1]["days"] == 7
    named = settled(_with_teacher([COMMON_FLAME]))
    named.turn = WEEK.gap_turns
    named.emit("currency_changed", {"delta_cp": 5_000, "reason": "savings"})
    weeks.spend(named, f"train {COMMON_FLAME}@Ilse Varrow; work")
    assert named.state.week is not None and "with Ilse Varrow" in named.state.week.lines[0]


def test_work_pays_by_tier() -> None:
    sim = ready()
    weeks.spend(sim, "work; train lore")
    assert sim.state.purse_cp == 5_000 + PAY - BED
    richer = ready()
    richer.state.level = 11
    weeks.spend(richer, "work; train lore")
    assert richer.state.purse_cp > 5_000 + PAY - BED


def crafter(profession: str = "alchemist", herbs: int = 8) -> Simulation:
    sim = ready(profession=profession)
    sim.emit("item_changed", {"item": "healing_herbs", "quantity": herbs, "reason": "bought"})
    return sim


def test_trade_crafts_twice_and_pays_profession_xp_a_try() -> None:
    sim = crafter()
    assert "healing_tonic" in [t["id"] for t in pick(sim, "trade")["targets"]]
    weeks.spend(sim, "trade healing_tonic; work")
    assert len(of(sim, "crafted")) == 2 and len(of(sim, "profession_xp_gained")) == 2
    assert len(of(sim, "check_resolved")) == 2
    assert [p["span"] for p in of(sim, "time_advanced")] == ["days", "rest"]  # The hours are in the week.
    assert_replays(sim)


def test_trade_skips_the_second_try_when_the_materials_ran_out() -> None:
    recipe = DATA.crafts.recipe_of("healing_tonic")
    assert recipe is not None
    sim = crafter(herbs=0)
    # Work for pay is not taken, and all the coin goes on bed and board: nothing can be bought (D-238).
    sim.emit("currency_changed", {"delta_cp": BED - sim.state.purse_cp, "reason": "spent"})
    train = next(t["id"] for t in pick(sim, "train")["targets"])
    assert "6 lcp 6 cp short" in says(sim, f"trade healing_tonic; train {train}")
    for item, n in recipe.inputs.items():
        sim.emit(
            "item_changed", {"item": item, "quantity": n - sim.state.inventory.get(item, 0), "reason": "x"}
        )
    weeks.spend(sim, f"trade healing_tonic; train {train}")
    assert len(of(sim, "crafted")) == 1


def test_a_gathering_trade_gathers_twice_with_no_target() -> None:
    sim = ready(profession="herbalist")
    assert pick(sim, "trade")["targets"] is None
    weeks.spend(sim, "trade; work")
    assert len(of(sim, "gathered")) == 2


def test_time_with_someone_warms_them_on_the_last_day() -> None:
    sim = ready()
    person = meet(sim)
    before = person.trust
    assert person.id in [t["id"] for t in pick(sim, "person")["targets"]]
    weeks.spend(sim, "person Tam; work")
    after = who(sim)
    assert after.trust == before + 10
    assert after.deeds[-1].text == f"You spent the week of {day_and_month(0)} with them in Cinder Ford."
    assert after.deeds[-1].day == 7 and sim.state.week is not None and sim.state.week.npc == after.id
    assert_replays(sim)


def test_a_third_week_with_the_same_person() -> None:
    sim = ready()
    meet(sim)
    for _ in range(3):
        weeks.spend(sim, "person tam; work")
        sim = turn_to(sim)
    deeds = who(sim).deeds
    assert len(deeds) == 3 and len({d.text for d in deeds}) == 3


@pytest.mark.parametrize("why", ["gone", "left", "hostile", "rival", "grudge", "elsewhere"])
def test_person_refusals(why: str) -> None:
    sim = ready()
    name = DATA.rival.name if why == "rival" and DATA.rival else "Tam"
    if why == "rival":
        assert DATA.rival is not None
        sim.emit("npc_introduced", {"id": DATA.rival.id, "name": name, "role": "rival", "tier": 1,
                                    "disposition": "friendly", "turn": 0})  # fmt: skip
    else:
        meet(sim, disposition="hostile" if why == "hostile" else "friendly")
    person = who(sim, name)
    if why == "gone":
        person.gone = True
    if why == "left":
        sim.state.companion = Companion(npc=person.id, style="blade", since_day=0, search_until=40)
    if why == "grudge":
        grudge(sim, 40)
        sim.state.grudges[0].name = name
    if why == "elsewhere":
        person.region = "somewhere_else"
    says(sim, f"person {person.id}; work")
    assert pick(sim, "person")["off"] == "Nobody you know is here to spend it with."


def test_a_companion_and_a_housemate_at_home_are_here_wherever_they_were_met() -> None:
    sim = ready()
    person = meet(sim)
    person.region = "somewhere_else"
    sim.state.companion = Companion(npc=person.id, style="blade", since_day=0)
    assert person.id in [t["id"] for t in pick(sim, "person")["targets"]]
    sim.state.companion = None
    assert pick(sim, "person")["off"]
    town = jobs.town_of(sim.state, DATA)
    assert town is not None
    sim.state.home = Home(town=town, housemates=[Housemate(npc=person.id, room="yard")])
    assert person.id in [t["id"] for t in pick(sim, "person")["targets"]]


def test_old_people_count_as_here_and_new_ones_keep_where_they_were_met() -> None:
    sim = ready()
    sim.emit("npc_introduced", {"id": "old", "name": "Old Hand", "role": "x", "tier": 1,
                                "disposition": "neutral", "turn": 0})  # fmt: skip
    assert who(sim, "Old Hand").region is None
    assert meet(sim).region == "ford_reaches"
    weeks.spend(sim, "person old; work")
    canon = next(n for n in DATA.regions.notables)
    card_ = call(sim, "introduce_npc", name=canon.name, role="guess", tier=1, disposition="neutral")
    assert card_["canon"] and card_["region"] == "ford_reaches"


def test_follow_a_thread_rolls_the_best_stat_with_no_skill() -> None:
    sim = ready()
    hook_id = thread(sim)
    assert [t["id"] for t in pick(sim, "thread")["targets"]] == [str(hook_id)]
    sim.rng.roll("checks", 100)
    weeks.spend(sim, f"thread {hook_id}; work")
    rolled = of(sim, "check_resolved")[0]
    assert rolled["stat"] == "vigor" and rolled["skill"] is None and rolled["difficulty"] == "routine"
    assert rolled["challenge_tier"] == 1
    found = rolled["outcome"] != Outcome.FAILURE.value
    assert sim.state.hooks[-1].lead is found
    assert_replays(sim)


def led(seed_rolls: int = 0) -> Simulation:
    """A week that followed a thread and came back with a lead."""
    for extra in range(seed_rolls, 40):
        sim = ready()
        thread(sim)
        for _ in range(extra):
            sim.rng.roll("checks", 100)
        weeks.spend(sim, "thread; work")
        if sim.state.hooks[-1].lead:
            return turn(sim)
    raise AssertionError("no seed led anywhere")


def test_a_failed_follow_up_leaves_no_lead() -> None:
    for extra in range(80):
        sim = ready()
        thread(sim)
        for _ in range(extra):
            sim.rng.roll("checks", 100)
        weeks.spend(sim, "thread; work")
        if of(sim, "check_resolved")[0]["outcome"] == Outcome.FAILURE.value:
            assert not sim.state.hooks[-1].lead and not of(sim, "lead_found")
            return
    raise AssertionError("no roll failed")


def test_threads_that_do_not_count() -> None:
    sim = ready()
    god = DATA.gods[0].id
    for n, extra in enumerate(
        ({"petition_god": god}, {"burden_test": "x"}, {"oath_request": "favour"}, {"bounty": "x"},
         {"job": "j1"}, {"grudge": 9}, {"companion_step": 1}, {"past": True})
    ):  # fmt: skip
        add_engine_hook(sim, f"thread {n}", "later", "x", **extra)
    assert pick(sim, "thread")["off"] == "No thread is open to follow."
    for hook in sim.state.hooks:
        says(sim, f"thread {hook.id}; work")
    closed = thread(sim)
    sim.emit("hook_closed", {"hook_id": closed, "reason": "x"})
    says(sim, f"thread {closed}; work")
    mine = thread(sim, "another")
    sim.state.hooks[-1].lead = True
    says(sim, f"thread {mine}; work")


def test_a_lead_counts_once_in_odds_and_roll() -> None:
    sim = led()
    hook_id = sim.state.hooks[-1].id
    plain = check_preview(sim.state, DATA, ODDS).percent
    shown = check_preview(sim.state, DATA, {**ODDS, "follows": hook_id}).percent
    assert plain is not None and shown == plain + WEEK.lead_bonus
    assert sim.state.hooks[-1].lead  # A preview spends nothing.
    assert f"follows: {hook_id}" in due_material(sim.state, WORLD)
    call(sim, "request_check", **ODDS, follows=hook_id)
    rolled = of(sim, "check_resolved")[0]
    assert rolled["chance"] == shown and ["Your lead", WEEK.lead_bonus] in rolled["bonuses"]
    assert not sim.state.hooks[-1].lead and of(sim, "lead_spent")
    assert "no lead" in refused(sim, "request_check", **ODDS, follows=hook_id)
    with pytest.raises(Rejected):
        chance(sim.state, DATA, {**ODDS, "follows": hook_id})
    assert_replays(sim)


@pytest.mark.parametrize("other", [{"trial_hook": 1}, {"job": "j1"}, {"grudge": 1}])
def test_a_lead_goes_with_no_trial_job_or_grudge(other: dict[str, Any]) -> None:
    sim = led()
    with pytest.raises(Rejected, match="follows"):
        check_preview(sim.state, DATA, {**ODDS, "follows": sim.state.hooks[-1].id, **other})


@pytest.mark.parametrize("hour", [0, 9, 17, 18, 21, 23])
def test_a_week_ends_on_the_morning_of_its_last_date_from_any_hour(hour: int) -> None:
    sim = ready()
    if hour:
        sim.emit("time_advanced", {"minutes": hour * 60, "span": "hours", "reason": "the day"})
    weeks.spend(sim, "train lore; work")
    assert sim.state.minutes == 7 * MINUTES_PER_DAY
    assert_replays(sim)


def test_a_week_cut_to_one_day_late_at_night_is_only_the_sleep() -> None:
    sim = ready()
    grudge(sim, 1)
    sim.emit("time_advanced", {"minutes": 23 * 60, "span": "hours", "reason": "the day"})
    before = len(of(sim, "time_advanced"))
    weeks.spend(sim, "train lore; work")
    assert [p["span"] for p in of(sim, "time_advanced")][before:] == ["rest"]
    assert sim.state.day == 1


def test_a_missed_thread_is_told_in_the_players_words() -> None:
    sim = ready()
    call(
        sim,
        "register_hook",
        description="Hask sells her",
        due_condition="soon",
        known="A ship leaves",
        days=3,
    )
    said = " ".join(weeks.warnings(sim.state, DATA, 7))
    assert "A ship leaves. It closes after 4 Seedtide" in said and "Hask" not in said


def test_a_healer_cures_in_the_week() -> None:
    sim = ready(purse=20_000)
    injured(sim)
    agility = sim.state.stats["agility"]
    assert "0:shrine_priest" in [t["id"] for t in pick(sim, "heal")["targets"]]
    before = sim.state.minutes
    weeks.spend(sim, "heal 0:shrine_priest; work")
    assert sim.state.injuries == [] and sim.state.stats["agility"] == agility + 10
    assert sim.state.purse_cp == 20_000 + PAY - BED - DATA.rewards.healer_cure.cost_cp
    assert sim.state.minutes - before == 7 * MINUTES_PER_DAY  # The healer's days are in the week.
    assert_replays(sim)


def test_heal_refusals() -> None:
    sim = ready()
    assert "Injury" in says(sim, "heal 0:shrine_priest; work")
    injured(sim)
    assert "Tallyhouse" in says(sim, "heal 0:physician; work")
    says(sim, "heal 3:shrine_priest; work")
    says(sim, "heal 0:barber; work")
    assert "short" in says(sim, "heal 0:shrine_priest; work")
    assert pick(sim, "heal")["off"].startswith("You are ")


# Coin.


def test_bed_and_board() -> None:
    sim = ready()
    person = meet(sim)
    weeks.spend(sim, f"person {person.id}; train lore")
    assert sim.state.purse_cp == 5_000 - BED


def test_free_at_home() -> None:
    sim = ready(purse=100_000)
    sim.emit("home_bought", {"town": "cinder_ford", "name": "Cinder Ford", "cost_cp": 0})
    sim.emit("home_built", {"room": "herb_bed", "name": "Herb bed", "cost_cp": 0})
    assert card(sim)["cost"].startswith("Bed and board: nothing, you are home.")
    weeks.spend(sim, "work; train lore")
    assert sim.state.purse_cp == 100_000 + PAY
    assert len(of(sim, "home_rested")) == 1 and sim.state.inventory["healing_tonic"] >= 1


def test_short_of_coin_must_work() -> None:
    sim = ready(purse=300)
    person = meet(sim)
    assert "one of the two must be Work for pay" in card(sim)["cost"]
    assert "Work for pay" in says(sim, f"person {person.id}; train lore")
    weeks.spend(sim, f"person {person.id}; work")
    assert sim.state.purse_cp == 300 + PAY - BED


def test_the_whole_sum_is_checked_first() -> None:
    cost = DATA.rewards.healer_cure.cost_cp
    sim = ready(purse=cost + BED - PAY - 1)
    injured(sim)
    assert "1 cp short" in says(sim, "heal 0:shrine_priest; work")
    assert "short" in says(sim, "heal 0:shrine_priest; train lore")
    enough = ready(purse=cost + BED - PAY)
    injured(enough)
    weeks.spend(enough, "heal 0:shrine_priest; work")
    assert enough.state.purse_cp == 0


# What it pays, and what may not be paid twice.


def test_one_minor_reward_a_week() -> None:
    sim = ready()
    weeks.spend(sim, "train lore; work")
    assert [(p["kind"], p["amount"]) for p in of(sim, "xp_gained")] == [("minor", DATA.rewards.xp["minor"])]


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("train", {"skill": "lore", "days": 1, "reason": "x"}),
        ("craft", {"recipe": "healing_tonic", "reason": "x"}),
        ("gather", {"reason": "x"}),
        ("grant_xp", {"kind": "minor", "reason": "x"}),
        ("cure_injury", {"healer": "shrine_priest", "reason": "x"}),
        ("advance_time", {"span": "rest", "reason": "x"}),
        ("advance_time", {"span": "short_rest", "reason": "x"}),
        ("advance_time", {"span": "day", "reason": "x"}),
        ("advance_time", {"span": "days", "count": 2, "reason": "x"}),
        ("apply_effect", {"kind": "heal", "source": "rest", "reason": "x"}),
        ("adjust_currency", {"amount_cp": 1, "reason": "x"}),
        ("remember_deed", {"npc": "Tam", "kind": "help", "deed": "You mended the roof", "how": "saw"}),
        ("remember_deed", {"npc": "Tam", "kind": "kindness", "deed": "You shared your bread", "how": "saw"}),
    ],
)
def test_the_scene_pays_nothing_twice(tool: str, args: dict[str, Any]) -> None:
    sim = ready(profession="alchemist")
    meet(sim)
    weeks.spend(sim, "person Tam; work")
    assert "settled" in refused(scene(sim), tool, **args)


def test_the_scene_still_takes_what_the_week_did_not_pay() -> None:
    sim = ready()
    meet(sim)
    meet(sim, "Bel")
    weeks.spend(sim, "person Tam; work")
    sim = scene(sim)
    call(sim, "advance_time", span="hours", count=2, reason="the evening")
    call(sim, "adjust_currency", amount_cp=-5, reason="a drink")
    call(sim, "remember_deed", npc="Tam", kind="slight", deed="You mocked their coat", how="saw")
    call(sim, "remember_deed", npc="Bel", kind="help", deed="You mended the roof", how="saw")
    later = turn(sim)
    call(later, "grant_xp", kind="minor", reason="the next turn")


def test_the_scene_turn_reaches_the_narrator() -> None:
    sim = ready()
    weeks.spend(sim, "work; train lore")
    assert any(line.startswith("Week: ") for line in due_material(sim.state, WORLD, sim.turn).split("\n"))
    assert "Week: " not in due_material(sim.state, WORLD, sim.turn + 1)


def test_only_the_player_takes_a_week() -> None:
    sim = ready()
    weeks.spend(sim, "work; train lore")
    assert len(of(sim, "week_spent")) == 1
    assert not [d for d in tool_definitions(DATA) if "week" in d["name"]]
    assert "week_spent" not in inspect.getsource(tools)


def test_narrator_training_is_three_days_a_call() -> None:
    assert DATA.rewards.training.max_days == 3
    assert "3 days" in refused(ready(), "train", skill="lore", days=4, reason="x")
    assert hasattr(tools, "train_days")


# Grudges and deadlines.


def test_no_week_while_a_grudge_waits() -> None:
    sim = ready()
    grudge(sim, 0)
    assert "found you" in says(sim, "work; train lore")
    assert weeks.offer(sim.state, DATA, sim.turn) is None


def test_a_grudge_cuts_it_short() -> None:
    sim = ready()
    person = meet(sim)
    grudge(sim, 2)
    grudge(sim, 40, number=2)
    shown = card(sim)
    assert "your week would end after 2 days" in shown["warns"][0]
    assert shown["cost"].startswith("Bed and board: 2 sp for the 2 days.")
    before = sim.state.minutes
    weeks.spend(sim, f"person {person.id}; work")
    assert sim.state.minutes - before == 2 * MINUTES_PER_DAY
    assert sim.state.purse_cp == 5_000 + 200 - 200
    assert who(sim).trust == 35  # A kindness, not a help.
    assert (
        who(sim).deeds[-1].text == f"You spent a few days with them in Cinder Ford, from {day_and_month(0)}."
    )
    assert sim.state.week is not None and sim.state.week.days == 2 and sim.state.week.cut_by
    assert [p["kind"] for p in of(sim, "xp_gained")] == ["minor"]
    assert_replays(sim)


def test_a_cut_week_trains_fewer_days_tries_the_trade_once_and_heals_nothing() -> None:
    sim = crafter()
    injured(sim)
    grudge(sim, 2)
    assert pick(sim, "heal")["off"] == "Healing takes 3 days; your week would be too short."
    assert "3 days" in says(sim, "heal 0:shrine_priest; work")
    weeks.spend(sim, "trade healing_tonic; train lore")
    assert len(of(sim, "crafted")) == 1 and of(sim, "trained")[0]["days"] == 2


def test_a_grudge_in_a_rift_and_one_past_the_week_cut_nothing() -> None:
    sim = ready()
    grudge(sim, 0, rift="sunken_stair")
    grudge(sim, 7, number=2)
    assert card(sim)["warns"] == []
    weeks.spend(sim, "work; train lore")
    assert sim.state.week is not None and sim.state.week.days == 7


def test_warnings_name_what_the_week_would_miss() -> None:
    sim = ready()
    meet(sim)
    call(sim, "register_hook", description="the rope", due_condition="x", source_choice="x",
         who="Tam", wants="rope", promise="bring the rope", days=3)  # fmt: skip
    bounty = DATA.bounties[0]
    add_engine_hook(sim, "a bounty", "x", "x", bounty=bounty.id, deadline_day=6)
    god = DATA.gods[0]
    add_engine_hook(sim, "a small favour", "x", "x", petition_god=god.id, deadline_day=2)
    oath = next(o for o in DATA.oaths if o.god == god.id)
    add_engine_hook(sim, f"{god.name} tests your {oath.name}", "x", "x", burden_test=oath.id, deadline_day=1)
    add_engine_hook(sim, "atonement", "x", "x", petition_god=god.id, atones=oath.id, deadline_day=4)
    sim.state.offered_on[oath.id] = -DATA.rewards.oath.offer_days + 5
    sim.state.jobs.append(
        Job(id="j1", template="x", kind="hunt", rank="copper", tier=1, name="The wolf run", task="x",
            client="x", days=6, pay_cp=1, foes=1, rumour_done="x", rumour_failed="x", deadline_day=6)
    )  # fmt: skip
    sim.state.companion = Companion(npc="tam", style="blade", since_day=0, search_until=6)
    lines = card(sim)["warns"]
    expected = [
        "The wolf run is due by", bounty.name, "a small favour", "tests your", "Atone", "You promised Tam",
        f"offer of the {oath.name}", "Tam can be found until",
    ]  # fmt: skip
    for words in expected:
        assert any(words.lower() in line.lower() for line in lines), words
    assert weeks.HIDDEN not in lines
    weeks.spend(sim, "work; train lore")  # Taking it anyway is allowed.


def test_a_lost_beast_is_named_unless_it_finds_its_own_way() -> None:
    sim = ready()
    sim.state.beast = Beast(kind="a grey wolf", way="x", since_day=0, name="Ash")
    sim.state.companion = Companion(beast=True, style="x", since_day=0, search_until=6)
    assert any("Ash can be found until" in w for w in card(sim)["warns"])
    assert DATA.companions is not None
    sim.state.beast.tricks = [n for n, trick in DATA.companions.tricks.items() if trick.returns]
    assert sim.state.beast.tricks and card(sim)["warns"] == []


def test_a_deadline_on_the_last_day_is_not_missed() -> None:
    sim = ready()
    add_engine_hook(sim, "a bounty", "x", "x", bounty=DATA.bounties[0].id, deadline_day=7)
    assert card(sim)["warns"] == []


def test_a_clock_the_page_shows_is_named_and_one_it_does_not_is_not() -> None:
    clock = DATA.clocks[0]
    for value, named in ((clock.segments - 1, True), (clock.start, False)):
        sim = ready()
        sim.state.minutes = 88 * MINUTES_PER_DAY
        for other in DATA.clocks:
            sim.state.clocks[other.id] = 0
            sim.state.clocks_engaged[other.id] = 88
        sim.state.clocks[clock.id] = value
        if not named:  # Make one season enough to fill a clock still at its start.
            sim.state.clocks[clock.id] = clock.segments - 1
            sim.rules = rules_with_start(clock.segments - 1)
        lines = card(sim)["warns"]
        assert lines == ([f"{clock.name} would fill during this week."] if named else [weeks.HIDDEN])


def rules_with_start(value: int) -> Any:
    from tests.engine.test_rest_skills_regions import rules

    clock = DATA.clocks[0].model_copy(update={"start": value})
    return rules(DATA.model_copy(update={"clocks": (clock, *DATA.clocks[1:])}))


def test_warnings_name_no_hidden_beat() -> None:
    """No story in canon has a step that runs out, so the first one is given a last day (D-236)."""
    arc = DATA.arcs[0]
    beat = arc.beats[0].model_copy(update={"expires": 3})
    arc = arc.model_copy(update={"beats": (beat, *arc.beats[1:])})
    sim = ready()
    sim.rules = dataclasses.replace(sim.rules, data=DATA.model_copy(update={"arcs": (arc,)}))
    due = {"beat": beat.id, "arc": arc.id, "day": -1, "turn": sim.turn}
    sim.emit("beat_due", due)
    assert card(sim)["warns"] == []  # No story is under way, so nothing of it can run out.
    sim.emit("story_begun", {"story": arc.id, "name": arc.name, "adopted": False, "turn": sim.turn})
    sim.emit("beat_due", due)
    lines = card(sim)["warns"]
    assert lines == ["Something in the story will not wait a week."]
    assert beat.id not in str(card(sim)) and arc.name not in str(card(sim))


# Old saves, and the seed.


def test_old_saves_load() -> None:
    sim = ready()
    meet(sim)
    thread(sim)
    dump = sim.state.model_dump(mode="json")
    del dump["week"]
    for npc in dump["npcs"]:
        del npc["region"]
    for hook in dump["hooks"]:
        del hook["lead"]
    old = GameState.model_validate(dump)
    assert old.week is None and old.npcs[0].region is None and old.hooks[0].lead is False
    events = [
        (t, {k: v for k, v in p.items() if not (t == "npc_introduced" and k == "region")})
        for t, p in sim.events
    ]
    assert replay(events).npcs[0].region is None


def test_the_same_seed_gives_the_same_week() -> None:
    runs = []
    for _ in range(2):
        sim = crafter()
        thread(sim)
        weeks.spend(sim, "trade healing_tonic; thread")
        runs.append((sim.events, sim.rng.state()))
    assert runs[0] == runs[1]


def test_week_hides_unknown_promises_and_their_dates() -> None:
    from pantheon.engine.state import Hook

    sim = ready()
    sim.state.hooks.append(
        Hook(
            id=90,
            turn=1,
            who="Secret",
            description="Hidden",
            known="",
            promise="private",
            deadline_day=3,
            due_condition="x",
        )
    )
    lines = weeks.warnings(sim.state, DATA, 7)
    assert weeks.HIDDEN in lines and "Secret" not in str(lines) and "4 Seedtide" not in str(lines)
