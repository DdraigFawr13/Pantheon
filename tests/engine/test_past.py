"""MF.S11 (D-179, ENG-01, ENG-02): retiring a character, the record an ended one leaves, and the word, the
meeting and the one gift it means in a later game."""

import json
from typing import Any

import pytest

from pantheon.engine import companion, home, past
from pantheon.engine.leftoff import left_off
from pantheon.engine.state import GameState, PastCharacter, PastRecord, RiftRun
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_preview, tool_definitions
from pantheon.engine.traits import bonuses
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import _past_problems
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

assert DATA.past is not None
RULES = DATA.past


def someone(**changes: Any) -> PastRecord:
    row: dict[str, Any] = {
        "name": "Ddraig Fawr",
        "people": "humans",
        "ended": "retired",
        "age": 24,
        "flaw": "Trusts nobody",
        "class_id": "elementalist",
        "level": 8,
        "tier": 1,
        "town": "cinder_ford",
        "skill": "lore",
    }
    return PastRecord.model_validate({**row, **changes})


def with_past(who: PastRecord | None = None, at: int | None = None, **kwargs: Any) -> Simulation:
    """A new game that was given someone, on the first turn word of them may come."""
    sim = make(**kwargs)
    past.begin(sim, who or someone())
    later = turn(sim)
    later.turn = RULES.word_turn if at is None else at
    return later


def heard(who: PastRecord | None = None, **kwargs: Any) -> Simulation:
    sim = with_past(who, **kwargs)
    past.settle(sim)
    assert past.waiting(sim.state)
    return turn(sim)


def meet(sim: Simulation) -> dict[str, Any]:
    return call(sim, "meet_past_character", reason="The character knocked at the door.")


def of(sim: Simulation, kind: str) -> list[dict[str, Any]]:
    return [p for t, p in sim.events if t == kind]


def says(step: Any, *args: Any) -> str:
    with pytest.raises(Rejected) as caught:
        step(*args)
    return str(caught.value)


def told(sim: Simulation) -> str:
    return "\n".join(past.lines(sim.state, DATA))


# Retiring.


def test_eng01_retire_and_undo() -> None:
    sim = turn(make())
    past.retire(sim)
    assert sim.state.retired
    assert any("Wren" in line and "Retired" in line for line in ledger_lines(sim.events, DATA))
    assert "already retired" in says(past.retire, sim)
    past.unretire(sim)
    assert not sim.state.retired
    assert "not retired" in says(past.unretire, sim)
    assert_replays(sim)


def test_eng02_nobody_retires_in_a_fight_dead_or_before_they_exist() -> None:
    sim = turn(make())
    call(
        sim, "start_fight", foes=[{"name": "Thug", "tier": 1, "threat": "minion", "person": True}], reason="x"
    )
    assert "fight" in says(past.retire, sim)
    dead = turn(make())
    dead.state.dead = True
    assert "dead" in says(past.retire, dead)
    assert "no character" in says(past.refuse_retiring, GameState())


def test_eng02_only_the_player_retires() -> None:
    """No narrator tool can end a story or pick who came before."""
    names = {t["name"] for t in tool_definitions(DATA)}
    assert "meet_past_character" in names and not any("retire" in n for n in names)
    sim = turn(make())
    refused(sim, "retire")
    refused(sim, "past_character_set")
    assert not sim.state.retired and sim.state.past is None


def test_retiring_says_what_a_new_character_gets() -> None:
    sim = turn(make())
    assert "Below Level 5" in past.retire_terms(sim.state, DATA)
    sim.state.level = 5
    best = past.record(sim.state, DATA, ended="retired").skill
    assert best is not None and f"one lesson in {best.capitalize()}" in past.retire_terms(sim.state, DATA)


# The record.


def test_nar02_the_record_holds_only_listed_fields() -> None:
    sim = turn(make())
    state = sim.state
    call(sim, "register_hook", description="HOOKWORD waits", due_condition="soon", source_choice="HOOKWORD")
    call(sim, "introduce_npc", name="Nosuch Person", role="rifter", tier=1, disposition="friendly")
    state.released, state.closed_rifts, state.rumours = ["SECRETWORD"], ["RIFTWORD"], ["RUMOURWORD"]
    state.clocks, state.retired = {"CLOCKWORD": 3}, True
    row = past.record(state, DATA).model_dump(mode="json")
    assert set(row) == {
        "name", "people", "ended", "age", "flaw", "class_id", "path", "affinities", "mix", "unwritten",
        "level", "renown", "tier", "titles", "vows_kept", "town", "skill",
    }  # fmt: skip
    text = json.dumps(row)
    assert not [w for w in ("SECRET", "RIFT", "RUMOUR", "CLOCK", "HOOK", "Nosuch", "debt") if w in text]
    with pytest.raises(ValueError):
        PastRecord.model_validate({**row, "released": ["x"]})


def test_only_an_ended_character_leaves_a_record() -> None:
    sim = turn(make())
    assert "died for good or was retired" in says(past.record, sim.state, DATA)
    sim.state.dead = True
    assert past.record(sim.state, DATA).ended == "dead"


def test_the_record_takes_the_home_town_and_the_best_everyday_skill() -> None:
    sim = turn(make())
    sim.state.retired = True
    sim.state.skills = {"medicine": 2, "athletics": 2, "lore": 1, "cinder_bolt": 4}
    assert past.record(sim.state, DATA).skill == "athletics"  # A tie: the canon order.
    sim.state.skill_progress = {"medicine": 3}
    assert past.record(sim.state, DATA).skill == "medicine"  # The nearer to its next rank.
    assert past.record(sim.state, DATA).town == "cinder_ford"
    call(sim, "travel_to", place="halewick", reason="the road")
    assert past.record(sim.state, DATA).town == "halewick"
    sim.emit("home_bought", {"town": "saltmere", "name": "Saltmere", "cost_cp": 0})
    assert past.record(sim.state, DATA).town == "saltmere"


def test_outside_a_town_the_record_names_one_of_the_region() -> None:
    assert DATA.jobs is not None
    for place in DATA.regions.places:
        sim = make()
        sim.state.place, sim.state.region, sim.state.retired = place.id, place.region, True
        assert past.record(sim.state, DATA).town in DATA.jobs.towns


# A new game.


def test_eng01_a_past_character_is_picked_once_and_only_at_creation() -> None:
    sim = make()
    past.begin(sim, someone())
    assert sim.state.past is not None and sim.state.past.name == "Ddraig Fawr"
    assert "once" in says(past.begin, sim, someone())
    assert "once" in says(past.begin, turn(make()), someone())
    assert "does not know" in says(past.begin, make(), someone(town="nowhere"))
    assert_replays(sim)


def test_old_saves_load_unchanged() -> None:
    row = make().state.model_dump(mode="json")
    del row["retired"], row["past"]
    old = GameState.model_validate(row)
    assert old.past is None and not old.retired
    assert old == make().state


def test_nobody_changes_nothing() -> None:
    """With nobody picked, a turn's end adds no event and the narrator reads no line about it."""
    sim = turn(make())
    sim.turn = RULES.word_turn
    past.settle(sim)
    assert sim.events == [] and past.lines(sim.state, DATA) == [] and not past.waiting(sim.state)
    assert "meet_past_character" not in turn_tools(sim.state, "I look around.", narrated=True)
    assert "no past character" in refused(sim, "meet_past_character", reason="x")


def test_word_comes_from_the_tenth_turn_as_a_thread_that_never_presses() -> None:
    early = with_past(at=RULES.word_turn - 1)
    past.settle(early)
    assert early.events == [] and past.lines(early.state, DATA) == []
    sim = with_past()
    past.settle(sim)
    [hook] = [h for h in sim.state.hooks if h.past]
    assert "Ddraig Fawr" in hook.description and "Cinder Ford" in hook.description
    assert hook.due is None and hook.due_day is None and not hook.deadline_day
    count = len(sim.events)
    past.settle(sim)
    assert len(sim.events) == count  # Once.
    assert "meet_past_character closes it" in refused(turn(sim), "resolve_hook", hook_id=hook.id, reason="x")
    card = next(w for w in left_off(sim.state, DATA).waiting if w.who == "Ddraig Fawr")
    assert card.when == "" and card.after == ""
    assert_replays(sim)


@pytest.mark.parametrize("busy", ["fight", "rift", "downed"])
def test_word_never_comes_in_a_fight_a_rift_or_downed(busy: str) -> None:
    sim = with_past()
    if busy == "fight":
        call(
            sim,
            "start_fight",
            foes=[{"name": "Thug", "tier": 1, "threat": "minion", "person": True}],
            reason="x",
        )
    elif busy == "rift":
        sim.state.rift = RiftRun(rift="sunken_stair", floor=1)
    else:
        sim.state.downed = True
    past.settle(sim)
    assert not of(sim, "past_word_came")


@pytest.mark.parametrize(
    ("tier", "town", "comes"),
    [
        (1, "cinder_ford", True),
        (1, "halewick", False),
        (2, "tallyhouse_of_brannock", None),
        (2, "halewick", False),
        (3, "halewick", True),
    ],
)
def test_how_far_they_are_known_follows_their_tier(tier: int, town: str, comes: bool | None) -> None:
    place = DATA.regions.place_of(town)
    assert place is not None
    sim = with_past(someone(tier=tier, town=town))
    past.settle(sim)
    assert bool(of(sim, "past_word_came")) is (place.region == sim.state.region if comes is None else comes)


# The lesson.


def test_eng01_a_retired_one_is_met_and_teaches_one_rank() -> None:
    sim = heard()
    before = sim.state.skills.get("lore", 0)
    assert "meet_past_character" in turn_tools(sim.state, "I knock.", narrated=True)
    assert meet(sim) == {"met": "Ddraig Fawr", "lesson": "lore", "rank": before + 1}
    [person] = [n for n in sim.state.npcs if n.name == "Ddraig Fawr"]
    assert (person.disposition, person.tier, person.role) == ("neutral", 1, "retired Elementalist")
    assert sim.state.skills["lore"] == before + 1
    shown = ledger_lines(sim.events, DATA)
    assert any("lore" in line.lower() and "one lesson from Ddraig Fawr" in line for line in shown)
    assert "Taught you one lesson in Lore" in past.person_line(sim.state, DATA, person)
    assert_replays(sim)


@pytest.mark.parametrize("ended", ["retired", "dead"])
def test_the_gift_comes_once(ended: str) -> None:
    sim = heard(someone(ended=ended))
    meet(sim)
    assert not past.waiting(sim.state)
    after = turn(sim)
    assert "no past character" in refused(after, "meet_past_character", reason="again")
    after.turn = RULES.word_turn + 5
    past.settle(after)
    assert not after.events
    assert "meet_past_character" not in turn_tools(after.state, "I knock.", narrated=True)


def test_at_the_cap_the_lesson_waits() -> None:
    sim = heard()
    sim.state.skills["lore"] = 2  # Tier 1's cap.
    assert "waits" in meet(sim)["note"]
    person = sim.state.npcs[-1]
    assert sim.state.skills["lore"] == 2 and past.waiting(sim.state)
    assert "once your own rank in it can rise" in past.person_line(sim.state, DATA, person)
    later = turn(sim)
    assert "cannot rise yet" in refused(later, "meet_past_character", reason="again")
    later.state.level = 11
    assert meet(later)["rank"] == 3
    assert [n.name for n in later.state.npcs].count("Ddraig Fawr") == 1
    assert not past.waiting(later.state)


def test_someone_wary_of_the_character_does_not_teach() -> None:
    sim = heard()
    sim.state.skills["lore"] = 2
    meet(sim)
    later = turn(sim)
    later.state.level, later.state.npcs[-1].disposition = 11, "wary"
    assert "wary" in refused(later, "meet_past_character", reason="again")


@pytest.mark.parametrize("ended", ["retired", "dead"])
@pytest.mark.parametrize(
    "changes", [{"level": 4}, {"level": 0, "renown": 4, "unwritten": True}, {"skill": None}]
)
def test_below_level_five_leaves_a_name(changes: dict[str, Any], ended: str) -> None:
    who = someone(ended=ended, **changes)
    assert past.summary(who, DATA).endswith("Leaves a name and a story.")
    sim = heard(who)
    skills, pack = dict(sim.state.skills), dict(sim.state.inventory)
    result = meet(sim)
    assert "lesson" not in result and "keepsake" not in result
    assert (sim.state.skills, sim.state.inventory) == (skills, pack)
    assert not past.waiting(sim.state) and sim.state.past is not None and sim.state.past.gift is None


def test_renown_five_leaves_a_lesson() -> None:
    who = someone(level=0, renown=5, unwritten=True, class_id=None, tier=0)
    assert past.summary(who, DATA) == "Human adventurer, Renown 5. Retired. Can teach one lesson in Lore."


def test_eng02_they_are_met_only_in_their_own_town_and_out_of_danger() -> None:
    sim = heard(someone(tier=3, town="halewick"))
    assert "Halewick" in refused(sim, "meet_past_character", reason="x")
    call(sim, "travel_to", place="halewick", reason="the road")
    sim = turn(sim)
    assert "how" in refused(sim, "meet_past_character", reason=" ")
    call(
        sim, "start_fight", foes=[{"name": "Thug", "tier": 1, "threat": "minion", "person": True}], reason="x"
    )
    assert "fight" in refused(sim, "meet_past_character", reason="x")


def test_eng02_the_narrator_cannot_make_them_up_early() -> None:
    sim = with_past()
    args = {"name": "Ddraig Fawr", "role": "sage", "tier": 1, "disposition": "friendly"}
    assert "meet_past_character" in refused(sim, "introduce_npc", **args)
    assert "meet_past_character" in refused(sim, "introduce_npc", **{**args, "name": "Ddraig"})
    call(sim, "introduce_npc", **{**args, "name": "Ddraig Holloway"})  # Someone else who shares a name.
    dead = with_past(someone(ended="dead"))
    assert "died years ago" in refused(dead, "introduce_npc", **args)


def test_a_retired_one_never_joins_or_moves_in() -> None:
    sim = heard()
    meet(sim)
    person = sim.state.npcs[-1]
    person.disposition, person.trust = "trusted", 80
    assert "retired and stays" in says(companion._check_offer, sim, person)
    sim.emit("home_bought", {"town": "cinder_ford", "name": "Cinder Ford", "cost_cp": 0})
    for room in ("workshop", "guest_room"):
        sim.emit("home_built", {"room": room, "name": room, "cost_cp": 0})
    assert "retired and stays" in says(home._check_housemate, sim, person, "workshop")


# The keepsake.


def test_eng01_a_grave_holds_one_charm_that_helps_outside_fights_only() -> None:
    sim = heard(someone(ended="dead"))
    assert "lies buried in Cinder Ford" in next(h for h in sim.state.hooks if h.past).description
    assert meet(sim) == {"grave": "Ddraig Fawr", "keepsake": "Lore keepsake"}
    assert sim.state.inventory["lore_keepsake"] == 1
    assert not any(n.name == "Ddraig Fawr" for n in sim.state.npcs)
    sim.emit("item_equipped", {"slot": "charm", "item": "lore_keepsake"})
    check = {
        "stat": "intellect",
        "difficulty": "hard",
        "challenge_tier": 1,
        "stakes": "x",
        "category": "lore",
    }
    worn = check_preview(sim.state, DATA, check).chance
    sim.emit("item_unequipped", {"slot": "charm"})
    assert worn - check_preview(sim.state, DATA, check).chance == 5
    sim.emit("item_equipped", {"slot": "charm", "item": "lore_keepsake"})
    assert ("Your lore keepsake", 5) in bonuses(sim.state, DATA, "intellect", None, category="lore")
    call(
        sim, "start_fight", foes=[{"name": "Thug", "tier": 1, "threat": "minion", "person": True}], reason="x"
    )
    in_fight = bonuses(sim.state, DATA, "intellect", "lore", "attack", "f1", category="lore")
    assert "Lore keepsake" not in [name for name, _ in in_fight]
    assert_replays(sim)


def test_eng02_a_keepsake_is_never_handed_out_or_sold() -> None:
    sim = heard(someone(ended="dead"))
    assert "grave" in refused(sim, "adjust_inventory", item="lore_keepsake", quantity=1, reason="x")
    meet(sim)
    assert "never sold" in refused(sim, "adjust_inventory", item="lore_keepsake", quantity=-1, reason="x")
    assert "lore_keepsake" not in due_material(sim.state, WORLD)
    loot = json.dumps(DATA.rewards.model_dump(mode="json")) + json.dumps(DATA.crafts.model_dump(mode="json"))
    assert not [i.id for i in DATA.items if i.keepsake and f'"{i.id}"' in loot]


def test_every_everyday_skill_has_one_keepsake() -> None:
    assert _past_problems(DATA) == []
    fewer = DATA.model_copy(update={"items": tuple(i for i in DATA.items if i.id != "craft_keepsake")})
    assert _past_problems(fewer) == ["past: craft needs one keepsake, not 0"]


# What the narrator reads.


def test_nar02_the_narrator_reads_of_them_only_where_they_matter() -> None:
    sim = with_past(someone(vows_kept=1))
    assert told(sim) == ""
    past.settle(sim)
    line = told(sim)
    assert "about 44 years old" in line and "meet_past_character" in line and "Trusts nobody" in line
    assert "keeping their vows" in line and "Past character: Ddraig Fawr" in due_material(sim.state, WORLD)
    hook = next(h for h in sim.state.hooks if h.past)
    assert f"Hook {hook.id} " not in due_material(sim.state, WORLD)  # One line, not two.
    assert "when they next appear" not in due_material(sim.state, WORLD)  # Only meet_past_character does.
    sim = turn(sim)
    call(sim, "travel_to", place="halewick", reason="the road")
    assert told(sim) == ""  # Known in one town only.


def test_someone_known_everywhere_is_only_spoken_of_elsewhere() -> None:
    sim = heard(someone(tier=3, town="halewick"))
    assert "may speak of them" in told(sim) and "call meet_past_character" not in told(sim)


def test_after_the_lesson_the_line_stays_only_in_their_town() -> None:
    sim = heard()
    meet(sim)
    assert "Past character" in told(sim) and "call meet_past_character" not in told(sim)
    grave = heard(someone(ended="dead"))
    meet(grave)
    assert told(grave) == ""


def test_a_namesake_was_named_after_them() -> None:
    assert "named after them" in told(heard(someone(name="wren")))
    assert "named after them" not in told(heard())


# Determinism (GAME-06): nothing here rolls.


def test_eng06_the_same_game_twice_is_the_same_game() -> None:
    def played() -> tuple[PastCharacter | None, list[Any], Any]:
        sim = heard()
        meet(sim)
        return sim.state.past, sim.events, sim.rng.state()

    assert played() == played()
    assert played()[2] == make().rng.state()
