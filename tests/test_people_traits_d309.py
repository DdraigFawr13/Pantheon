"""MF21.S6b (D-309): the trait of each of the eight peoples is a rule, outside fights and Trials."""

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from pantheon.engine import tools
from pantheon.engine.commands import choose_class
from pantheon.engine.preview import modifier
from pantheon.engine.progression import (
    can_decline,
    is_extra_pick,
    missed_skill_offers,
    offer_missed_picks,
    pick_skill,
    rested,
    start_deals,
    start_pool,
)
from pantheon.engine.state import GameState, RiftRun, own_copy, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli import start_picks
from pantheon.ui.cli.app import skill_offer_title
from pantheon.world.loader import _people_skill_problems
from pantheon.world.schemas import PeopleTrait
from tests.engine.test_affinity_rite import DATA, _made
from tests.engine.test_rest_skills_regions import assert_replays, call
from tests.test_session import Game
from tests.test_table_page import _screen

ROOT = Path(__file__).resolve().parents[1]
PEOPLES = {p.id: p for p in DATA.peoples}
CHECK: dict[str, Any] = {
    "stat": "vigor",
    "difficulty": "hard",
    "challenge_tier": 1,
    "stakes": "lost time",
}
# The name, what a check it helps may be, and one it may not (None: it helps any such check).
MARKED = {
    "fenfolk": ("Fenwise", ("survival", "medicine"), "athletics"),
    "saltborn": ("Sea-legs", ("athletics",), "survival"),
    "stonekin": ("Deepsight", (None, "survival"), None),
    "galecrest": ("Wind-sense", ("perception",), "stealth"),
    "duskkin": ("Lamp-eyes", ("perception",), "persuasion"),
    "kilnborn": ("Kiln-hands", (None, "craft"), None),
}
FOE = {"name": "Guard", "person": True, "tier": 1, "threat": "standard"}


@pytest.fixture
def game(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Game:
    return Game(tmp_path, capsys)


def born(people: str, seed: int = 9, **changes: Any) -> Simulation:
    options = PEOPLES[people].innate_affinity
    first = "wind" if people in ("humans", "riftborn") else options[0]
    return _made(seed, **{"people": people, "people_stat": "resolve", "innate_affinity": first, **changes})


def in_rift(state: GameState) -> GameState:
    there = own_copy(state)
    there.rift = RiftRun(rift="sunken_stair")
    return there


def chance(state: GameState, **more: Any) -> int:
    found = tools.check_preview(state, DATA, {**CHECK, **more}).chance
    assert found is not None
    return found


# --- what adds to a roll ------------------------------------------------------------------------------------


@pytest.mark.parametrize("people", MARKED)
def test_each_trait_adds_two_to_what_it_is_for_and_says_so(people: str) -> None:
    name, kinds, other = MARKED[people]
    sim = born(people)
    for kind in kinds:
        args = {**CHECK, "category": kind, "people_trait": True}
        before = chance(sim.state, category=kind)
        assert chance(sim.state, category=kind, people_trait=True) == before + 10
        assert f"{name} +2" in modifier(sim.state, DATA, args).parts_line  # What the player reads.
        call(sim, "request_check", **args)
        event = sim.events[-1][1]
        assert event["chance"] == before + 10 and [name, 10] in event["bonuses"]
    if other is not None:
        with pytest.raises(Rejected, match=" or ".join(k for k in kinds if k)):
            chance(sim.state, category=other, people_trait=True)
    assert_replays(sim)


@pytest.mark.parametrize("people", MARKED)
def test_a_trait_never_counts_in_a_fight_or_a_trial(people: str) -> None:
    sim = born(people)
    kind = MARKED[people][1][0]
    for trial in ({"trial": True}, {"trial_hook": 1}):
        args = tools.RequestCheck.model_validate({**CHECK, "category": kind, "people_trait": True, **trial})
        with pytest.raises(Rejected, match="outside fights and Trials"):
            tools._people_bonus(sim.state, DATA, args, kind)
    call(sim, "start_fight", foes=[FOE], reason="test")
    with pytest.raises(Rejected, match="outside fights and Trials"):
        chance(sim.state, category=kind, people_trait=True)


def test_rift_sense_counts_on_every_roll_inside_a_rift_and_nowhere_else() -> None:
    sim = born("riftborn")
    there = in_rift(sim.state)
    for kind in (None, "stealth", "lore"):
        assert chance(there, category=kind) == chance(sim.state, category=kind) + 10
        assert chance(there, category=kind, people_trait=True) == chance(there, category=kind)  # Never twice.
    with pytest.raises(Rejected, match="inside a rift"):
        chance(sim.state, people_trait=True)
    other = born("stonekin").state
    assert chance(in_rift(other)) == chance(other)
    call(sim, "start_fight", foes=[FOE], reason="test")
    sim.state.rift = RiftRun(rift="sunken_stair")
    terms = tools.check_terms(sim.state, DATA, {"move": "attack", "stat": "vigor", "target": "f1"})
    assert terms.found is not None and "Rift-sense" not in dict(terms.found)


def test_a_human_has_no_trait_for_a_roll() -> None:
    with pytest.raises(Rejected, match="no trait"):
        chance(born("humans").state, people_trait=True)


def test_someone_helped_by_their_trait_just_does_a_basic_thing() -> None:
    """As with any bonus to this kind of check (D-239)."""
    state = born("kilnborn").state
    state.stats["vigor"] = 5
    easy = {**CHECK, "difficulty": "routine", "challenge_tier": 0}
    plain = tools._basic(state, DATA, tools.RequestCheck.model_validate(easy), False)
    helped = tools._basic(
        state, DATA, tools.RequestCheck.model_validate({**easy, "people_trait": True}), False
    )
    assert plain == (False, True) and helped == (True, False)


# --- Versatile ----------------------------------------------------------------------------------------------


def settle(sim: Simulation) -> list[str]:
    """Take the first of every open offer, and name the titles in order."""
    titles = []
    while sim.state.skill_offers:
        titles.append(skill_offer_title(sim.state, DATA))
        pick_skill(sim, sim.state.skill_offers[0][0])
    return titles


@pytest.mark.parametrize("ruleset", ["affinity", "classes", "unwritten"])
def test_versatile_gives_one_more_starting_skill_on_every_road(ruleset: str) -> None:
    made = {}
    for people in ("humans", "riftborn"):
        sim = born(
            people,
            ruleset="affinity" if ruleset == "affinity" else "classes",
            unwritten=ruleset == "unwritten",
        )
        if ruleset == "classes":
            choose_class(sim, DATA.classes[0].id)
        before = len(sim.state.skills)
        titles = settle(sim)
        made[people] = (len(sim.state.skills) - before, titles)
        assert sum("Versatile" in t for t in titles) == (people == "humans")
        assert "Versatile" not in "".join(titles[:-1])  # After the others, so no skill is offered twice.
        rested(sim)
        assert not is_extra_pick(sim.state)
        assert replay(sim.events) == sim.state
    assert made["humans"][0] == made["riftborn"][0] + 1


@pytest.mark.parametrize("seed", range(1, 9))
def test_no_starting_pick_or_reroll_shows_what_the_extra_pick_offers(seed: int) -> None:
    """The page takes every pick in one message (D-252), so no two of them can be the same skill."""
    state = born("humans", 100 + seed).state
    views = start_picks.one_by_one(state, begun=False)
    assert [is_extra_pick(v) for v in views] == [*(False for _ in views[1:]), True]
    hands = [[*v.skill_offers[0], *(s for h in start_deals(v, DATA, seed) for s in h)] for v in views]
    shown = [s for hand in hands for s in hand]
    assert len(shown) == len(set(shown)) and len(hands[-1]) == 3 and not can_decline(views[-1])


def test_a_human_from_before_gets_it_at_the_next_full_rest_once() -> None:
    sim = born("humans")
    settle(sim)
    sim.state.people_offer = None  # As a save from before this was a rule reads.
    sim.state.minutes = 600
    rested(sim)
    while sim.state.skill_offers[0] != sim.state.people_offer:  # That rest offers a path's skills too.
        pick_skill(sim, "decline")
    assert is_extra_pick(sim.state) and can_decline(sim.state)
    assert not start_pool(sim.state, DATA)
    pick_skill(sim, "decline")
    told = sim.state.people_offer
    sim.events.clear()
    rested(sim)
    assert sim.state.people_offer == told and not any(p.get("people") for _, p in sim.events)


def test_a_class_character_from_before_gets_one_class_skill_and_no_more() -> None:
    sim = born("humans", ruleset="classes")
    choose_class(sim, DATA.classes[0].id)
    settle(sim)
    sim.state.people_offer = None
    sim.state.skills.pop(next(reversed(sim.state.skills)))
    sim.state.minutes = 600
    assert missed_skill_offers(sim.state, DATA) == 0
    rested(sim)
    assert is_extra_pick(sim.state) and missed_skill_offers(sim.state, DATA) == 0
    settle(sim)
    offer_missed_picks(sim)
    assert not sim.state.skill_offers


# --- what the narrator and the player read ------------------------------------------------------------------


@pytest.mark.parametrize("people", PEOPLES)
def test_the_sheet_tells_the_narrator_what_it_does(people: str) -> None:
    told = state_view(born(people).state, DATA)["trait_of_their_people"]
    trait = PEOPLES[people].trait
    assert told["name"] == trait.name
    assert told.get("can_simply_do_with_no_roll", "") == trait.can
    assert ("set_people_trait_true_on_a_check" in told) == (people in MARKED)
    assert all(k in told["set_people_trait_true_on_a_check"] for k in trait.kinds)
    assert ("counts" in told) == (people == "riftborn")


def test_the_page_names_the_trait_before_and_after(game: Game, tmp_path: Path) -> None:
    rows = {p["id"]: p for p in _screen(game, tmp_path)["setup"]["peoples"]}
    for people, row in rows.items():
        trait = PEOPLES[people].trait
        assert row["trait"].startswith(f"{trait.name}: ") and "{" not in row["trait"]
        assert ("+2" in row["trait"]) == (people != "humans") and "+10" not in row["trait"]
        assert ("never counts in a fight" in row["trait"]) == (people != "humans")
    code, out = game(
        "tap",
        "Pantheon create: name=Wren | age=18 | people=humans | people_stat=vigor | affinity=flame"
        " | origin=ledger_clerk | stats=a p v i r | flaw=Impatient | debt=A coat"
        " | ruleset=affinity | rite=twin | second=space | permadeath=off | violence=low",
    )
    assert code == 0, out
    screen = _screen(game, tmp_path)
    assert screen["people_trait"] == {
        "name": "Versatile",
        "text": "You pick one more starting skill than others do.",
        "note": "",
    }
    assert next(p for p in screen["codex"]["peoples"] if p["current"])["trait"] == rows["humans"]["trait"]
    while groups := [g for g in _screen(game, tmp_path)["choice_groups"] if g["kind"] == "skill"]:
        last = groups[0]
        version = _screen(game, tmp_path)["version"]
        assert game("choose", "skill", last["options"][0]["id"])[0] == 0
        assert _screen(game, tmp_path)["version"] != version
    assert last["title"].startswith("Versatile, your people's trait")
    state, _ = game.state()
    assert len(state.skills) == 4  # The origin's, one for each affinity, and one more.


def test_the_canon_page_and_the_rules_say_the_same() -> None:
    page = (ROOT / "world" / "peoples.md").read_text(encoding="utf-8")
    for people in DATA.peoples:
        line = next(
            x for x in page.splitlines() if x.startswith(f"- **{people.name}:** {people.trait.name}. ")
        )
        assert (f"+{people.trait.bonus} " in line) == (people.trait.bonus > 0)
    assert "breath ten times" not in page  # The owner's change to Fenwise.


@pytest.mark.parametrize(
    "broken",
    [
        {"bonus": 10},
        {"bonus": 10, "where": "rift", "about": "this"},
        {"about": "this"},
        {"picks": 1, "bonus": 10},
        {"picks": 1, "kinds": ("lore",)},
    ],
)
def test_a_trait_with_no_clear_rule_is_refused(broken: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        PeopleTrait(name="Odd", text="{adds} now", **broken)


def test_a_trait_names_real_everyday_skills() -> None:
    first = DATA.peoples[2]
    trait = first.trait.model_copy(update={"kinds": ("herbs",)})
    data = DATA.model_copy(update={"peoples": (first.model_copy(update={"trait": trait}), *DATA.peoples)})
    assert any(
        "unknown everyday skill herbs" in p for p in _people_skill_problems(data, set(DATA.everyday_ids()))
    )
