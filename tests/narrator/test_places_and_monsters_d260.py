"""MV.S5b (D-260): the brief carries what a rift floor and the foes in a fight look like, and each story
summary once. Only what the character has met: never the next floor, nor a foe that has not come."""

import json
import re

from pantheon.engine.state import GameState, Location, Npc
from pantheon.engine.timeline import Simulation
from pantheon.memory import lore
from pantheon.narrator.assemble import due_material, latest_rest, state_view
from pantheon.storage.db import Summary
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, call, make, turn

STAIR = next(r for r in DATA.rifts if r.id == "sunken_stair")
TOP, BELOW = STAIR.floors[0], STAIR.floors[1]
PACK = ["mill_rats"] * (TOP.group or 2)
INDEX = lore.index_for(WORLD)


def inside() -> Simulation:
    sim = make()
    call(sim, "travel_to", place=STAIR.place, reason="the mill")
    sim = turn(sim)
    call(sim, "enter_rift", rift=STAIR.id, reason="down the steps")
    return turn(sim)


def fighting(*kinds: str) -> Simulation:
    sim = inside()
    rows = [k for name in kinds if (k := DATA.foe_of(name)) is not None]
    foes = [
        {"name": f"{k.name} {n}", "tier": k.tier, "threat": k.threat, "kind": k.id}
        for n, k in enumerate(rows, 1)
    ]
    call(sim, "start_fight", foes=foes, reason="they come")
    return turn(sim)


def brief(state: GameState) -> str:
    return latest_rest(state, WORLD, "I look around.")


def codex(kind: str) -> str:
    row = DATA.foe_of(kind)
    assert row is not None and row.codex
    return row.codex


def test_nar01_a_rift_scene_carries_the_look_of_its_floor_and_of_no_other() -> None:
    state = inside().state
    view = state_view(state, DATA)["rift"]
    assert (view["floor_text"], view["feature"]) == (TOP.text, TOP.feature)
    text = brief(state)
    assert text.count(json.dumps(TOP.text)) == 1
    assert not [f.n for f in STAIR.floors[1:] if f.text in text]  # Not seen yet.


def test_nar01_outside_the_rift_nothing_of_its_floors_is_told() -> None:
    sim = make()
    call(sim, "travel_to", place=STAIR.place, reason="the mill")
    text = brief(turn(sim).state)
    assert not [f.n for f in STAIR.floors if f.text in text]


def test_nar01_no_foe_is_described_before_it_has_come() -> None:
    text = brief(inside().state)
    assert not [k.id for k in DATA.foes if k.codex and k.codex in text]


def test_nar01_a_fight_carries_what_each_foe_is_like_once_a_kind() -> None:
    text = brief(fighting(*PACK).state)
    assert text.count(codex("mill_rats")) == 1
    [line] = [ln for ln in text.splitlines() if codex("mill_rats") in ln]
    assert line.startswith("- f1: ")
    assert not [k.id for k in DATA.foes if k.codex and k.id != "mill_rats" and k.codex in text]
    assert json.dumps(TOP.text) in text  # The place stays, in the fight too.


def test_nar01_the_next_of_a_kind_carries_the_line_when_the_first_has_fallen() -> None:
    sim = fighting(*PACK)
    fight = sim.state.fight
    assert fight is not None and len(fight.standing) > 1
    fight.standing[0].hp = 0
    text = due_material(sim.state, WORLD)
    [line] = [ln for ln in text.splitlines() if codex("mill_rats") in ln]
    assert line.startswith("- f2: ")


def test_nar02_the_narrator_is_told_to_show_only_what_can_be_seen() -> None:
    [head] = [ln for ln in due_material(fighting(*PACK).state, WORLD).splitlines() if "A fight is on" in ln]
    assert "show only what can be seen" in head


def test_nar01_a_foe_with_no_line_of_its_own_adds_nothing() -> None:
    sim = make()
    foe = {"name": "Odo", "tier": 1, "threat": "minion", "person": True}
    call(sim, "start_fight", foes=[foe], reason="a brawl")
    text = due_material(sim.state, WORLD)
    assert "is like" not in text and "can be seen" not in text


def test_nar04_no_description_holds_a_digit_the_narrator_could_quote() -> None:
    """The engine did not return these numbers this turn, so prose that repeats one would be refused."""
    texts = [f.text for r in DATA.rifts for f in r.floors] + [k.codex for k in DATA.foes]
    texts += [f.text for t in DATA.rift_themes for f in t.floors]
    assert sum(bool(re.search(r"\d", t)) for t in texts) == 0  # A count only: some of it is kept secret.


def people() -> GameState:
    def one(name: str) -> Npc:
        return Npc(id=name.lower(), name=name, role="ferryman", tier=1, disposition="friendly", turn=3)

    mill = Location(
        id="mill",
        name="Hollin Mill",
        region="hale_plains",
        region_name="Hale Plains",
        description="A burnt mill.",
        turn=4,
    )
    return GameState(npcs=[one("Marrow"), one("Tansy")], locations=[mill])


BOTH = Summary("scene", 1, 4, "Marrow and Tansy crossed the ford and slept at Hollin Mill.")
CHAPTER = Summary("chapter", 1, 8, "Marrow ferried Tansy home; Hollin Mill burned.")
ASK = "I ask Marrow and Tansy about Hollin Mill."


def test_mem03_a_summary_is_told_once_however_many_people_it_names() -> None:
    found = INDEX.retrieve(people(), [BOTH, CHAPTER], ASK)
    assert found.count(BOTH.text) == 1 and found.count(CHAPTER.text) == 1
    assert all(f"Dossier: {name}" in found for name in ("Marrow", "Tansy", "Hollin Mill"))


def test_mem03_a_summary_in_the_story_so_far_is_not_told_again_in_a_dossier() -> None:
    found = INDEX.retrieve(people(), [BOTH, CHAPTER], ASK, skip=f"- Turns 1 to 4: {BOTH.text}")
    assert BOTH.text not in found and found.count(CHAPTER.text) == 1
    assert "Dossier: Marrow" in found and "ferryman" in found


def test_mem03_a_person_is_still_found_by_what_a_told_summary_says() -> None:
    """The search reads the whole dossier; only the printing leaves the summary out."""
    state = people()
    state.npcs = state.npcs[:1]
    state.place = "mill"  # The query is the place's name; only the summary ties Marrow to it.
    found = INDEX.retrieve(state, [BOTH], "I look around.", skip=BOTH.text)
    assert "Dossier: Marrow" in found and BOTH.text not in found
