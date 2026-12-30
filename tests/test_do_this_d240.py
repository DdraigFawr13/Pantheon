"""D-240, MF13.S2: the "Do this" button in the box under an idea, and a level's card below the scene."""

import re
from pathlib import Path
from typing import Any

from pantheon.engine.preview import shown_event, stamp_odds
from pantheon.engine.state import Action
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import phone, tier_cards
from tests.engine.test_rest_skills_regions import make
from tests.test_rules_cards import DATA
from tests.test_session import SUGGEST, Game, _screen, game
from tests.test_table_page import TABLE_PAGE, _page_function

__all__ = ["game"]  # A fixture.

CLIMB = {"stat": "agility", "difficulty": "hard", "challenge_tier": 0, "stakes": "a fall"}
GONE = {**CLIMB, "job": "h9"}  # The job it belonged to is over.


def test_d240_an_idea_is_done_as_it_was_offered_with_a_roll_or_without(game: Game, tmp_path: Path) -> None:
    game.started()
    assert game("begin", "I look around")[0] == 0
    scene = "The stair was there to climb <<ODDS 3>>. Or Wren could ask the voice what it wanted <<ODDS 1>>."
    assert game.narrate(scene)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0 and game("commit")[0] == 0
    shown = _screen(game, tmp_path)
    assert [(o["n"], o["label"]) for o in shown["odds"]] == [
        (3, "Climb the broken stair"),
        (1, "Ask the voice what it wants"),
    ]
    climb, ask = shown["odds"]
    assert re.fullmatch(r"Agility \+\d+", climb["mark"]) and climb["sum"] == climb["mark"]
    assert ask == {
        "n": 1,
        "mark": "no roll",
        "label": "Ask the voice what it wants",
        "text": "No roll needed",
        "sum": "",
        "parts": [],
        "says": [],
    }
    code, out = game("begin", "--option", str(ask["n"]))
    assert code == 0 and "The player: Ask the voice what it wants" in out
    asked = _screen(game, tmp_path)
    assert asked["in_progress"] and asked["preview"] is None
    assert game("abandon")[0] == 0
    code, out = game("begin", "--option", str(climb["n"]))  # It was on the page, so it rolls at once.
    assert code == 0 and "Engine check" in out and "Preview" not in out
    assert _screen(game, tmp_path)["preview"] is None


def _rows(prose: str, *checks: dict[str, Any] | None) -> list[dict[str, Any]]:
    sim, text = _offered(prose, *checks)
    return phone.shown_odds(text, sim.state, DATA)


def _offered(prose: str, *checks: dict[str, Any] | None) -> tuple[Simulation, str]:
    sim = make()
    sim.state.stats["presence"] = 60
    sim.state.suggested = [Action(label=f"Idea {n}", check=c) for n, c in enumerate(checks, 1)]
    text, shown, _ = stamp_odds(prose, sim.state, DATA)
    sim.emit("odds_shown", shown_event(sim.state, DATA, shown, text))
    return sim, text


SURE = {"stat": "presence", "difficulty": "routine", "challenge_tier": 0}  # No roll, for who is good at it.


def test_d263_an_idea_that_cannot_fail_leaves_every_other_one_its_button() -> None:
    scene = "She could climb <<ODDS 1>>, talk them round <<ODDS 2>>, or wait <<ODDS 3>>."
    rows = _rows(scene, CLIMB, SURE, None)
    assert [r["n"] for r in rows] == [1, 2, 3]
    assert [r["mark"] for r in rows][1:] == ["no roll", "no roll"] and rows[0]["mark"].startswith("Agility ")


def test_d263_a_mark_of_the_narrators_own_still_costs_only_the_unrolled_ones_theirs() -> None:
    sim, text = _offered("She could climb <<ODDS 1>> or talk <<ODDS 2>>.", CLIMB, SURE)
    assert [r["n"] for r in phone.shown_odds(text, sim.state, DATA)] == [1, 2]
    [row] = phone.shown_odds(f"Sit (no roll). {text}", sim.state, DATA)  # A scene from before D-242.
    assert row["n"] == 1


def test_d240_an_idea_that_is_no_longer_open_has_no_number() -> None:
    sim = make()
    sim.state.suggested = [Action(label="Climb", check=CLIMB)]
    text, sim.state.odds_shown, _ = stamp_odds("He could climb <<ODDS 1>>.", sim.state, DATA)
    assert phone.shown_odds(text, sim.state, DATA)[0]["n"] == 1
    sim.state.suggested = [Action(label="Climb", check=GONE)]
    (row,) = phone.shown_odds(text, sim.state, DATA)
    assert "n" not in row and row["text"] == "No longer open to you"


def test_d240_the_narrators_own_no_roll_never_takes_an_ideas_place() -> None:
    marked = _rows("Ask <<ODDS 1>>, or climb <<ODDS 2>>.", None, CLIMB)
    assert [row["n"] for row in marked] == [1, 2]
    own_words = _rows("Sit (no roll), ask <<ODDS 1>>, or climb <<ODDS 2>>.", None, CLIMB)
    assert [row["n"] for row in own_words] == [1, 2]  # Its own mark goes when the scene is saved (D-242).
    sim = make()  # A scene saved before that still has it.
    sim.state.suggested = [Action(label=f"Idea {n}", check=c) for n, c in enumerate((None, CLIMB), 1)]
    text, sim.state.odds_shown, _ = stamp_odds("Ask <<ODDS 1>>, or climb <<ODDS 2>>.", sim.state, DATA)
    old = phone.shown_odds(f"Sit (no roll). {text}", sim.state, DATA)
    assert [(row["n"], row["label"]) for row in old] == [(2, "Idea 2")]


def test_d240_the_level_card_says_how_max_hp_grew() -> None:
    sim = make()
    two = [("level_up", {"level": 8, "max_hp": [170, 184]}), ("level_up", {"level": 9, "max_hp": [184, 198]})]
    assert tier_cards.moment(sim.state, DATA, two)["grown"] == "Max HP 170 to 198."
    old = [("level_up", {"level": 8})]  # Saved before the game kept it (D-222).
    assert "grown" not in tier_cards.moment(sim.state, DATA, old)


def test_d240_the_page_sends_an_idea_as_the_skill_reads_it() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    button = _page_function(html, "doThis")
    assert "act.dataset.msg = `Pantheon move: ${o.n}. ${o.label}`;" in button
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "`Pantheon move: N. label` (\u2192 `session begin --option N`)" in skill
    # No button for a closed idea, in a fight, or in the middle of a turn; what waits below comes first.
    off = "if (!o.n || screen.fight || screen.retired || screen.dead) return null;"
    waits = 'if (held || screen.preview) return el("div", "first", "First answer what waits below.");'
    middle = "if (screen.in_progress) return null;"
    assert -1 < button.index(off) < button.index(waits) < button.index(middle) < button.index('"Do this"')
    # All move controls must share the lock, including both preview decisions.
    assert '"button.go, .dothis, #ownBtn, #due .confirm, #preview button[data-msg]"' in _page_function(
        html, "status"
    )


def test_d240_the_card_stands_below_the_scene_and_opens_nothing() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    ids = ["story", "trialend", "storyend", "awoke", "levelup", "fight", "due"]
    places = [html.index(f'id="{i}"') for i in ids]
    assert places == sorted(places)
    drawn = "renderStoryEnd(s.story_end); renderAwoke(s.awoke || []); renderLevelUp(s);"
    assert f"renderTrialEnd(s.trial_end); {drawn}" in html
    assert 'showTab("character")' not in _page_function(html, "render")
    assert all(f"      {name}: [" in _page_function(html, "momentCard") for _, name in phone.MOMENTS)
    assert 'holdHeader(box); box.after($("waits"));' in _page_function(html, "renderLevelUp")
    assert '"levelup"' in _page_function(html, "clearCharacter")
