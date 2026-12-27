"""The narrator's voice comes from the adventure-narration skill, off by default (D-235, MV.S1)."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from pantheon.config import ConfigError, load_config
from pantheon.engine import trials
from pantheon.engine.state import GameState
from pantheon.engine.tools import apply_tool
from pantheon.llm.mock import MockClient
from pantheon.narrator import assemble as assemble_module
from pantheon.narrator.assemble import FIGHT_LENGTH, REMINDER, VOICED_AIM, VOICED_LENGTH, assemble, reminder
from pantheon.narrator.loop import trial_notes
from pantheon.narrator.voice import SKILL, Voice, VoiceError, fill, load_voice
from pantheon.ui.cli.app import main
from tests.narrator.test_loop import WORLD, sworn_state
from tests.test_play import scripted, started_game, talk
from tests.test_session import Game
from tests.test_trial_d233 import due, sim_of
from tests.trial_scene import FOE

VOICE = load_voice()
RECENT = [("I run.", "He ran down to the water.")]
OLD = (
    "straightforward storyteller",
    "No italic thoughts",
    "An example of the voice",
    "End on something that leads on",
)
SHARED = (
    "Invent no belongings",
    "Never state the dice",
    "Gods have big personalities",
    "Violence follows the Violence line",
    "Never depict harm to children or body horror",
    "## Fairness",
    "do not depend on the character's level or stats",
)


def prompt(voice: Voice | None, state: GameState | None = None, said: str = "I hide.") -> tuple[str, str]:
    system, messages = assemble(state or sworn_state()[0], WORLD, RECENT, said, voice=voice)
    return system[0]["text"] + system[1]["text"], messages[-1]["content"]


# Off: nothing changes ---------------------------------------------------------------------------------------


def test_d235_the_voice_is_off_by_default_and_the_old_words_stand(tmp_path: Path) -> None:
    assert load_config(tmp_path / "none.toml").adventure_voice is False
    text, latest = prompt(None)
    for words in (*OLD, *SHARED):
        assert words in text
    assert VOICE.text[:60] not in text and "{{" not in text
    assert REMINDER in latest and "How they talk" not in latest


def test_d235_switched_off_the_prompt_is_the_file_without_its_tags() -> None:
    template = assemble_module._PROMPT.read_text(encoding="utf-8")
    tags = ("{{voice}}\n", "{{#old_voice}}\n", "{{/old_voice}}\n")
    told = [line for line in template.splitlines(keepends=True) if line not in tags]
    assert fill(template, None) == "".join(told) and len(told) == len(template.splitlines()) - 7


def test_d235_the_example_config_leaves_it_off() -> None:
    assert load_config(Path(__file__).parents[2] / "config.example.toml").adventure_voice is False


@pytest.mark.parametrize("value", ['"false"', "1"])
def test_d235_the_switch_takes_only_true_or_false(tmp_path: Path, value: str) -> None:
    path = tmp_path / "config.toml"
    path.write_text(f"[gameplay]\nadventure_voice = {value}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="adventure_voice"):
        load_config(path)


# On: the skill's words, and only those ----------------------------------------------------------------------


def test_d235_the_prompt_holds_the_skills_voice_in_place_of_the_old_one() -> None:
    text, latest = prompt(VOICE)
    tone = text[text.index("## Tone and style") : text.index("## Fairness")]
    assert VOICE.text in tone and tone.count("<sample ") == 3
    assert VOICE.scene_rules.split("{{")[0] in tone
    for words in OLD:
        assert words not in text + latest
    for words in SHARED:
        assert words in text
    assert (
        tone.count(VOICED_LENGTH) == tone.count(FIGHT_LENGTH) == 1 and VOICED_AIM in tone and "{{" not in text
    )
    assert "How the gods talk" not in text  # A god's line comes with the turn, not with every prompt.


def test_d235_the_reminder_says_the_voice_in_the_skills_one_sentence() -> None:
    _, latest = prompt(VOICE)
    assert VOICE.line in latest and VOICED_LENGTH in latest and VOICED_AIM in latest
    assert VOICE.line.startswith("third person, past tense") and "\n" not in VOICE.line
    assert "does only what the player typed" in latest  # D-175 holds in either voice.
    assert "[The last scene ran 6 words." in reminder(RECENT, VOICE)


def test_d235_the_cached_prompt_is_the_same_every_turn() -> None:
    state, _ = sworn_state()
    later = state.model_copy(update={"xp": 99})
    assert prompt(VOICE, state)[0] == prompt(VOICE, later, "I pray to Kaul.")[0]


# The gods ---------------------------------------------------------------------------------------------------


def test_d235_every_god_has_one_way_of_talking_and_no_two_share_it() -> None:
    assert WORLD.data is not None
    assert list(VOICE.gods) == [g.name for g in WORLD.data.gods]
    assert len(set(VOICE.gods.values())) == len(VOICE.gods)
    for line in VOICE.gods.values():
        assert 25 <= len(line.split()) <= 60 and not re.search(r"\d", line)


def quiet(monkeypatch: pytest.MonkeyPatch, due: str = "(nothing due)") -> None:
    monkeypatch.setattr(assemble_module, "due_material", lambda *_: due)


def test_d235_a_god_the_turn_names_brings_their_line(monkeypatch: pytest.MonkeyPatch) -> None:
    quiet(monkeypatch)
    state = sworn_state()[0]
    assert "How they talk" not in prompt(VOICE, state)[1]
    named = prompt(VOICE, state, "I ask Maru-Ghen what comes next.")[1]
    assert f"Maru-Ghen: {VOICE.gods['Maru-Ghen']}" in named and "Kaul: " not in named
    quiet(monkeypatch, "- Aldith (vessel:maru_ghen), wary")
    assert "Maru-Ghen: quiet" in prompt(VOICE, state)[1]
    quiet(monkeypatch, "Hurrow may send a small petition")
    assert "Hurrow: speaks seldom" in prompt(VOICE, state)[1]


def test_d235_a_god_in_the_last_scene_keeps_their_voice_and_a_weekday_is_no_god(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quiet(monkeypatch)
    spoke = [("I look.", "Drovash laughed."), ("I wait.", "It was Kaulday, and Veshra had not answered.")]
    _, messages = assemble(sworn_state()[0], WORLD, spoke, "I wait.", voice=VOICE)
    latest = messages[-1]["content"]
    assert "Veshra: courteous" in latest and "Kaul: " not in latest and "Drovash: " not in latest


def test_d235_a_god_who_judges_a_trial_is_told_how_they_talk() -> None:
    sim = sim_of(due())
    trials.begin(sim)
    judge = {"witness": "Ysmere", "witness_kind": "god", "place": "the salt gate", "foe": FOE}
    assert apply_tool(sim, "set_trial", {**judge, "asks": "to let something go"}).accepted
    assert f"Ysmere: {VOICE.gods['Ysmere']}" in trial_notes(sim, VOICE)
    assert "How they talk" not in trial_notes(sim)


# The files --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "cut", "told"),
    [
        ("voice.md", None, "voice.md"),
        ("pantheon.md", None, "pantheon.md"),
        ("voice.md", "**In one sentence:**", "In one sentence"),
        ("pantheon.md", "## In every scene", "In every scene"),
        ("pantheon.md", "## How the gods talk", "How the gods talk"),
        ("pantheon.md", "- **", "names no god"),
    ],
)
def test_d235_a_missing_part_is_an_error_that_names_it(
    tmp_path: Path, name: str, cut: str | None, told: str
) -> None:
    folder = tmp_path / "skill"
    shutil.copytree(SKILL, folder)
    path = folder / name
    if cut is None:
        path.unlink()
    else:
        path.write_text(path.read_text(encoding="utf-8").replace(cut, ""), encoding="utf-8")
    with pytest.raises(VoiceError, match=re.escape(told)):
        load_voice(folder)


def test_d235_the_general_files_name_nothing_from_the_game() -> None:
    assert WORLD.data is not None
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("## In this repository")[0]
    texts = [skill, *((SKILL / f).read_text(encoding="utf-8") for f in ("voice.md", "craft.md", "habits.md"))]
    own = [g.name for g in WORLD.data.gods]
    own += [r.name for r in WORLD.data.regions.regions]
    own += ["Pantheon", "Ledger", "Tallyhouse", "Caldrenne", "Oath", "Rifter", "Ddraig", "D-0", "D-2"]
    for text in texts:
        assert [w for w in own if w in text] == []


# Through the game -------------------------------------------------------------------------------------------


def switch_on(tmp_path: Path) -> None:
    """Both helpers' games read this file, which is otherwise not there."""
    (tmp_path / "none.toml").write_text("[gameplay]\nadventure_voice = true\n", encoding="utf-8")


def take_away(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(load_voice, "__defaults__", (tmp_path / "gone",))


def test_d235_session_play_reads_the_same_voice(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.create()
    game.choose_start()
    assert VOICE.text not in game("prompt")[1]
    switch_on(tmp_path)
    text = game("prompt")[1]
    assert VOICE.text in text and "straightforward storyteller" not in text
    code, brief = game("begin", "I ask Hurrow for a sign.")
    assert code == 0, brief
    assert VOICE.line in brief and f"Hurrow: {VOICE.gods['Hurrow']}" in brief


def test_d235_a_missing_file_stops_the_step_that_narrates_and_no_other(
    tmp_path: Path, capsys: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    game = Game(tmp_path, capsys)
    game.create()
    take_away(monkeypatch, tmp_path)
    assert game("prompt")[0] == 0  # Off: the files are not read.
    switch_on(tmp_path)
    code, text = game("prompt")
    assert code == 1 and "voice cannot be read: voice.md" in text
    code, text = game("begin", "I look around.")
    assert code == 1 and "voice.md" in text
    assert not list(tmp_path.glob("*.turn.json"))  # No turn is left half open.
    assert game("sheet")[0] == 0 and game("status")[0] == 0


def test_d235_the_terminal_game_sends_the_voice(tmp_path: Path) -> None:
    switch_on(tmp_path)
    client = MockClient(talk())
    argv = ["play", "--seed", "42", "--db", str(tmp_path / "g.db"), "--config", str(tmp_path / "none.toml")]
    assert main(argv, ask=scripted([*started_game(), "/quit"]), client=client) == 0
    assert client.calls
    for call in client.calls:
        assert VOICE.text in call["system"][0]["text"]
        assert VOICE.line in str(call["messages"])


def test_d235_the_terminal_game_says_which_file_is_missing(
    tmp_path: Path, capsys: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    switch_on(tmp_path)
    take_away(monkeypatch, tmp_path)
    argv = ["play", "--seed", "42", "--db", str(tmp_path / "g.db"), "--config", str(tmp_path / "none.toml")]
    assert main(argv, ask=scripted([*started_game(), "/quit"]), client=MockClient([])) == 1
    assert "voice.md" in capsys.readouterr().out


# One run's own choice (MV.S3) -------------------------------------------------------------------------------


def test_mvs3_one_run_can_take_the_new_voice_and_give_it_back(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    assert "voice here is today's" in game("start")[1]
    code, out = game("set", "voice", "new")
    assert code == 0 and "session prompt" in out, out
    assert "voice here is the new one" in game("start")[1]
    assert VOICE.text in game("prompt")[1]
    code, brief = game("begin", "I ask Hurrow for a sign.")
    assert code == 0 and VOICE.line in brief, brief
    code, out = game("set", "voice", "today")
    assert code == 1 and "in progress" in out
    assert game("abandon")[0] == 0
    assert game("set", "voice", "today")[0] == 0
    assert VOICE.text not in game("prompt")[1]


def test_mvs3_a_runs_own_voice_beats_the_config(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    switch_on(tmp_path)
    assert VOICE.text in game("prompt")[1]  # A run that never chose follows the config.
    assert game("set", "voice", "today")[0] == 0
    assert VOICE.text not in game("prompt")[1]


def test_mvs3_a_setting_takes_only_its_own_values(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    for wrong in (("voice", "low"), ("violence", "new")):
        assert game("set", *wrong)[0] == 1
    state, _ = game.state()
    assert state.voice is None and state.violence == "moderate"


def test_mvs3_a_fork_keeps_the_voice_and_the_violence_chosen_last(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    assert game("set", "voice", "new")[0] == 0
    assert game("set", "violence", "low")[0] == 0
    assert game("fork", "1")[0] == 0
    state, _ = game.state()
    assert state.voice == "new" and state.violence == "low"


def test_mvs3_a_voice_that_cannot_be_read_is_not_switched_on(
    tmp_path: Path, capsys: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    take_away(monkeypatch, tmp_path)
    assert game("set", "voice", "new")[0] == 1
    assert game.state()[0].voice is None


def test_mvs3_a_new_character_can_begin_in_the_new_voice_and_a_reroll_keeps_it(
    tmp_path: Path, capsys: Any
) -> None:
    game = Game(tmp_path, capsys)
    wren = ("--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", "--seed", "42")
    code, out = game("create", *wren, "--voice", "new")
    assert code == 0 and "voice here is the new one" in out, out
    assert game("create", *wren, "--fresh")[0] == 0
    assert game.state()[0].voice == "new"
    assert game("create", *wren, "--fresh", "--voice", "today")[0] == 0
    assert game.state()[0].voice == "today"


@pytest.mark.parametrize("voice", ["today", "new"])
def test_d235_the_opening_starts_on_what_the_character_feels(tmp_path: Path, capsys: Any, voice: str) -> None:
    """The owner asked what a first sentence was for, and then found the explained one without passion."""
    game = Game(tmp_path, capsys)
    game.create()
    game.choose_start()
    assert game("set", "voice", voice)[0] == 0
    code, brief = game("begin")
    brief = " ".join(brief.split())
    assert code == 0, brief
    felt = [
        brief.find(words)
        for words in ("what the character feels about this morning", "every sentence makes sense by itself")
    ]
    assert -1 not in felt and max(felt) < brief.find("Tell the collapse")
    assert "do not stop to explain" in brief
