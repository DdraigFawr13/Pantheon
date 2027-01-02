"""MF21.S7c (D-309): the Journal's jump buttons and deadlines, the week's review, the skill filter and the
links to the told story. The engine sends every fact; the page only draws it."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import weeks
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.leftoff import commitments, deadlines
from pantheon.engine.state import STATS, Beast, Companion, GameState, Job
from pantheon.ui.cli import phone
from pantheon.ui.cli.skill_cards import ENDS_ALL, list_text, skill_uses
from tests.engine.test_rest_skills_regions import DATA, call
from tests.engine.test_weeks import card, meet, ready
from tests.test_home_commands import TAM, record
from tests.test_session import Game
from tests.test_table_page import TABLE_PAGE, _page_function, game  # noqa: F401

STORY = "https://claude.ai/artifact/AbC123"


def job(**more: Any) -> Job:
    return Job(id="j1", template="x", kind="hunt", rank="copper", tier=1, name="The wolf run", task="x",
               client="x", days=6, pay_cp=1, foes=1, rumour_done="x", rumour_failed="x", deadline_day=6,
               **more)  # fmt: skip


def dated_game() -> Any:
    sim = ready()
    meet(sim)
    call(sim, "register_hook", description="the rope", due_condition="x", source_choice="x",
         who="Tam", wants="rope", promise="bring the rope", days=3)  # fmt: skip
    add_engine_hook(sim, "Copper hunt: The wolf run", "x", "x", job="j1", deadline_day=6, who="Hobb")
    sim.state.jobs.append(job())
    oath = DATA.oaths[0]
    sim.state.offered_on[oath.id] = -DATA.rewards.oath.offer_days + 5
    sim.state.companion = Companion(npc="tam", style="blade", since_day=0, search_until=4)
    return sim


def test_deadlines_hold_what_a_week_warns_of_the_soonest_first() -> None:
    sim = dated_game()
    found = deadlines(sim.state, DATA)
    assert [d.day for d in found] == [3, 4, 5, 6]
    assert "rope" in found[0].text and found[1].text == "Find Tam, who was left behind"
    assert found[2].text.endswith(f"offer of the {DATA.oaths[0].name}") and "wolf run" in found[3].text
    warned = [w for w in card(sim)["warns"] if w != weeks.HIDDEN]
    assert len(warned) == len(found)  # One line for each, and nothing that only one of the two knows.
    rows = phone.deadline_rows(sim.state, DATA)
    assert [(r["left"], r["soon"]) for r in rows[:2]] == [("in 3 days", False), ("in 4 days", False)]
    sim.state.minutes += 2 * 1440
    assert [(r["left"], r["soon"]) for r in phone.deadline_rows(sim.state, DATA)][:3] == [
        ("tomorrow", True),
        ("in 2 days", True),
        ("in 3 days", False),
    ]
    sim.state.minutes += 1440
    assert phone.deadline_rows(sim.state, DATA)[0]["left"] == "today"
    sim.state.minutes += 1440
    assert all("rope" not in d.text for d in deadlines(sim.state, DATA))  # Over, so nobody's last day.


def test_deadlines_leave_out_the_unknown_the_settled_and_a_job_that_is_done() -> None:
    sim = ready()
    add_engine_hook(sim, "Settled", "x", "x", deadline_day=3)
    for known in ("Unknown", "Known"):
        call(sim, "register_hook", description=f"{known} thing", due_condition="x", known=known, days=3)
    sim.state.hooks[-3].resolved, sim.state.hooks[-2].known = True, ""
    add_engine_hook(sim, "The wolf run", "x", "x", job="j1", deadline_day=6, who="Hobb")
    sim.state.jobs.append(job(fallen=1))
    assert [d.text for d in deadlines(sim.state, DATA)] == ["Known"]
    waiting = phone.undated(sim.state, DATA)["waiting"]  # The finished job still waits to be paid.
    assert any("board pays it" in w["why"] for w in waiting) and all(w["why"] != "Known" for w in waiting)


def test_a_beast_that_finds_its_way_has_no_last_day() -> None:
    sim = ready()
    sim.state.beast = Beast(kind="a grey wolf", way="x", since_day=0, name="Ash")
    sim.state.companion = Companion(beast=True, style="x", since_day=0, search_until=6)
    assert [d.text for d in deadlines(sim.state, DATA)] == ["Find Ash, who was left behind"]
    assert DATA.companions is not None
    sim.state.beast.tricks = [n for n, trick in DATA.companions.tricks.items() if trick.returns]
    assert deadlines(sim.state, DATA) == []


def test_only_open_promises_to_them_stand_under_a_name() -> None:
    sim = dated_game()
    call(sim, "register_hook", description="Tam waits", due_condition="x", who="Tam", wants="a word")
    assert commitments(sim.state, "tam") == [f"{sim.state.hooks[-3].shown} (by 4 Seedtide)"]
    assert commitments(sim.state, "Osk") == []
    sim.state.hooks[-3].resolved = True
    assert commitments(sim.state, "Tam") == []


def test_every_use_has_its_words_on_the_page_and_a_skill_that_has_it() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    words = re.findall(r'(\w+): "', html[html.index("const USES = {") :].split("}")[0])
    found = {s.id: skill_uses(DATA, s) for s in DATA.skills}
    assert {use for uses in found.values() for use in uses} == set(words)
    assert found["clean_hands"][0] == "Heal" and "Cleanse" in found["clean_hands"]
    assert all("Cleanse" in found[s] for s in ENDS_ALL)
    assert "Attack" in found["glare"] and all(len(u) == len(set(u)) for u in found.values())


@pytest.mark.parametrize("skill", ["clean_hands", "freshen", "end_all_curses"])
def test_a_cleansing_skill_says_what_it_would_end_now(skill: str) -> None:
    row = next(s for s in DATA.skills if s.id == skill)

    def last(**state: Any) -> str:
        return str(
            list_text(GameState(ruleset="affinity", stats=dict.fromkeys(STATS, 20), **state), DATA, row)[
                "about"
            ]["does"][-1]
        )

    assert "Right now" not in last()
    assert last(strains={"vigor": -5}) == "Right now it would end: Strained Vigor."
    said = last(exhausted=True, strains={"vigor": -5, "agility": -5})
    both = "Right now it would end: Exhausted and Strained Agility."
    every = "Right now it would end: Exhausted, Strained Agility and Strained Vigor."
    assert said == (both if skill == "clean_hands" else every)


def test_the_screen_sends_the_parts(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.started()
    path = tmp_path / "screen.json"

    def shown() -> Any:
        assert game("screen", str(path))[0] == 0
        return json.loads(path.read_text(encoding="utf-8"))

    bare = shown()
    assert bare["deadlines"] == [] and "undated" not in bare["left_off"] and bare["story_page"] == ""
    assert all(k["uses"] for k in bare["skill_list"] if "about" in k)
    hook = {"id": 90, "turn": 4, "description": "the rope", "due_condition": "x", "who": "Tam",
            "promise": "bring the rope", "deadline_day": 3}  # fmt: skip
    came = {"npc": "tam", "name": "Tam", "style": "blade", "label": "Blade", "since_day": 0}
    record(game.db, TAM, ("hook_registered", hook), ("companion_joined", came))
    game.db.with_name("story.url").write_text(f"{STORY}\n", encoding="utf-8")
    full = shown()
    assert [(d["left"], d["date"]) for d in full["deadlines"]] == [("in 3 days", "4 Seedtide")]
    assert full["left_off"]["waiting"][0]["who"] == "Tam"  # The Story tab's card keeps it.
    assert all(w["who"] != "Tam" for w in full["left_off"]["undated"]["waiting"])
    tam = next(n for n in full["cast"] if n["name"] == "Tam")
    assert tam["commitments"] == ["the rope (by 4 Seedtide)"] and "left_behind" not in tam
    assert full["story_page"] == STORY
    record(game.db, ("companion_left_behind", {"name": "Tam", "npc": "tam", "until": 5}))
    game.db.with_name("story.url").write_text("https://example.invalid/x\n", encoding="utf-8")
    lost = shown()
    assert next(n for n in lost["cast"] if n["name"] == "Tam")["left_behind"] is True
    assert lost["story_page"] == "" and len(lost["deadlines"]) == 2


def test_the_page_links_only_to_the_games_own_story() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "38YWQkoJp5EMmx7UDXVU2W" not in html and "#mock" not in html
    assert "if (cloud || !s.story_page) return;" in _page_function(html, "renderEarlier")
    assert "else if (s.story_page) [[" in _page_function(html, "renderJournal")


def test_the_week_fills_nothing_in_and_waits_for_every_choice() -> None:
    box = _page_function(TABLE_PAGE.read_text(encoding="utf-8"), "renderWeek")
    assert "go.disabled = !ready;" in box and "b.disabled = !!p.off || full;" in box
    assert "chosen.length === 2 && chosen.every((p) => !p.targets || weekFor[p.id])" in box
    assert "slice(-2)" not in box  # A third tap drops nothing.
