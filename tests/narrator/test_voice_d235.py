"""One voice tells every game: `prompts/narrator.md`, and each god's way of talking (D-235)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import trials
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.tools import apply_tool
from pantheon.narrator import assemble as assemble_module
from pantheon.narrator.assemble import REMINDER, assemble
from pantheon.narrator.loop import trial_notes
from pantheon.narrator.voice import gods
from tests.narrator.test_loop import WORLD, sworn_state
from tests.test_session import Game
from tests.test_trial_d233 import due, sim_of
from tests.trial_scene import FOE

RECENT = [("I run.", "He ran down to the water.")]
TOLD = (
    "straightforward storyteller",
    "No italic thoughts",
    "People talk to each other",
    "The reader sees people while they talk",  # The owner's pick of 2027-01-02 (D-313).
    "The teller never tries to be clever",
    "Friends are warm with each other",  # The owner's pick of 2027-01-01 (D-309), from here to "Let a scene".
    "Name a feeling outright only where it matters most",
    "What somebody wants is said once",
    "Every few scenes something small from earlier comes back",
    "Let a scene finish",
    "The reader is never left to guess",
    "An example of the voice",
    "Invent no belongings",
    "Never state the dice",
    "Gods have big personalities",
    "Violence follows the Violence line",
    "Never depict harm to children or body horror",
    "## Fairness",
    "do not depend on the character's level or stats",
)


def prompt(state: GameState | None = None, said: str = "I hide.") -> tuple[str, str]:
    system, messages = assemble(state or sworn_state()[0], WORLD, RECENT, said)
    return system[0]["text"] + system[1]["text"], messages[-1]["content"]


def test_d235_the_prompt_holds_the_voice_and_no_placeholder() -> None:
    text, latest = prompt()
    for words in TOLD:
        assert words in text
    assert "{{" not in text and "How the gods talk" not in text  # A god's line comes with the turn.
    assert REMINDER in latest and "[The last scene ran 6 words." in latest


def test_d235_the_cached_prompt_is_the_same_every_turn() -> None:
    state, _ = sworn_state()
    later = state.model_copy(update={"xp": 99})
    assert prompt(state)[0] == prompt(later, "I pray to Kaul.")[0]


# The gods ---------------------------------------------------------------------------------------------------


def test_d235_every_god_has_one_way_of_talking_and_no_two_share_it() -> None:
    assert WORLD.data is not None
    assert list(gods()) == [g.name for g in WORLD.data.gods]
    assert len(set(gods().values())) == len(gods())
    for line in gods().values():
        assert 25 <= len(line.split()) <= 60 and not re.search(r"\d", line)


def quiet(monkeypatch: pytest.MonkeyPatch, due: str = "(nothing due)") -> None:
    monkeypatch.setattr(assemble_module, "due_material", lambda *_: due)


def test_d235_a_god_the_turn_names_brings_their_line(monkeypatch: pytest.MonkeyPatch) -> None:
    quiet(monkeypatch)
    state = sworn_state()[0]
    assert "How they talk" not in prompt(state)[1]
    named = prompt(state, "I ask Maru-Ghen what comes next.")[1]
    assert f"Maru-Ghen: {gods()['Maru-Ghen']}" in named and "Kaul: " not in named
    quiet(monkeypatch, "- Aldith (vessel:maru_ghen), wary")
    assert "Maru-Ghen: quiet" in prompt(state)[1]
    quiet(monkeypatch, "Hurrow may send a small petition")
    assert "Hurrow: speaks seldom" in prompt(state)[1]


def test_d235_a_god_in_the_last_scene_keeps_their_voice_and_a_weekday_is_no_god(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quiet(monkeypatch)
    spoke = [("I look.", "Drovash laughed."), ("I wait.", "It was Kaulday, and Veshra had not answered.")]
    _, messages = assemble(sworn_state()[0], WORLD, spoke, "I wait.")
    latest = messages[-1]["content"]
    assert "Veshra: courteous" in latest and "Kaul: " not in latest and "Drovash: " not in latest


def test_d235_a_god_who_judges_a_trial_is_told_how_they_talk() -> None:
    sim = sim_of(due())
    trials.begin(sim)
    judge = {"witness": "Ysmere", "witness_kind": "god", "place": "the salt gate", "foe": FOE}
    assert apply_tool(sim, "set_trial", {**judge, "asks": "to let something go"}).accepted
    assert f"Ysmere: {gods()['Ysmere']}" in trial_notes(sim)


# Through the game -------------------------------------------------------------------------------------------


def test_d235_session_play_brings_a_gods_line(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.create()
    game.choose_start()
    code, brief = game("begin", "I ask Hurrow for a sign.")
    assert code == 0 and f"Hurrow: {gods()['Hurrow']}" in brief, brief


def test_mvs3_a_save_that_chose_the_dropped_voice_is_told_as_any_other() -> None:
    """Run `MainF` was made with `settings_set` `voice: new`, which its log and its snapshots still hold."""
    state = sworn_state()[0]
    before = state.model_copy(deep=True)
    apply_event(state, "settings_set", {"voice": "new", "violence": "low"})
    assert state == before.model_copy(update={"violence": "low"})
    held = GameState.model_validate({**before.model_dump(), "voice": "new"})
    assert held == before and prompt(held) == prompt(before)


def test_mvs3_a_setting_takes_only_its_own_values(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    for wrong in (("voice", "new"), ("violence", "new")):
        with pytest.raises(SystemExit):
            game("set", *wrong)
    assert game.state()[0].violence == "moderate"


def test_mvs3_a_fork_keeps_the_violence_chosen_last(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    assert game("set", "violence", "low")[0] == 0
    assert game("fork", "1")[0] == 0
    assert game.state()[0].violence == "low"


def test_d235_the_opening_starts_on_what_the_character_feels(tmp_path: Path, capsys: Any) -> None:
    """The owner asked what a first sentence was for, and then found the explained one without passion."""
    game = Game(tmp_path, capsys)
    game.create()
    game.choose_start()
    code, brief = game("begin")
    brief = " ".join(brief.split())
    assert code == 0, brief
    felt = [
        brief.find(words)
        for words in ("what the character feels about this morning", "every sentence makes sense by itself")
    ]
    assert -1 not in felt and max(felt) < brief.find("End on a small real choice about the work")
    assert "do not stop to explain" in brief
    assert "Tell the collapse" not in brief  # The morning comes first, and the fall in a later scene (F13).


def test_d309_the_prompts_own_examples_close_as_briefly_as_it_asks() -> None:
    """Players skip a long ending, and a narrator copies the examples before it follows a rule."""
    text = (Path(__file__).parents[2] / "prompts" / "narrator.md").read_text(encoding="utf-8")
    assert "about 40 words altogether" in text and "about 40 words altogether" in REMINDER
    quoted = [line for line in text.splitlines() if line.startswith("> ")]
    last = [line for line in quoted if re.search(r"(Wren|She) could .*[,.] [Oo]r ", line)]
    assert len(last) == 3
    for line in last:
        ways = re.split(r"(?=(?:Wren|She) could )", line, maxsplit=1)[1]
        assert len(ways.split()) <= 55, ways
