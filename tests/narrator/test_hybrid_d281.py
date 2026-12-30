"""Hybrid handoffs in disposable scenes. Never print story text or hidden endings."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import stories
from pantheon.engine.checks import Outcome
from pantheon.engine.story_foes import strongest_first
from pantheon.narrator import loop
from pantheon.narrator.assemble import assemble, due_lines
from tests import test_villain_d263 as v
from tests.engine.test_magic import force  # noqa: F401
from tests.engine.test_settle import WOLF, calm, fight, settle
from tests.narrator.test_voice_d235 import prompt


def test_quiet_and_travel_leave_the_next_decision_open() -> None:
    text, latest = prompt(said="I take the agreed road to the ferry.")
    assert "Compress agreed travel" in latest
    assert "A change of route, risk or price" in text
    assert "Let an ordinary answer stand" in text
    assert "What still needs doing here?" in latest


def test_settlement_progress_is_not_surrender(force: Any) -> None:  # noqa: F811
    sim = fight(WOLF)
    assert not loop.scene_notes(sim)
    force(Outcome.SUCCESS)
    settle(sim)
    assert "still resisting" in loop.scene_notes(sim)
    calm(sim)
    settle(sim)
    assert "alive and out" in loop.scene_notes(sim)
    assert "still resisting" not in loop.scene_notes(sim)


@pytest.mark.parametrize("index", [7, 8])
def test_fresh_brief_after_a_loss_needs_no_previous_messages(index: int) -> None:
    last, ending = v.LAST[index]
    sim = v._on(v._begun(v.TRUTHS), v.FIRST + v.SECOND + last[:-1])
    if stories.to_come(sim.state, sim.rules.data, sim.turn):
        sim = v._next(sim)
    group = strongest_first(sim.state, sim.rules.data, v.STORY, v.LEAD)
    foes = [
        v.person(v.HIM if not i else f"Guard {i}", threat) | {"tier": tier}
        for i, (threat, tier) in enumerate(group)
    ]
    assert not v.fight(sim, *foes)
    v.over(sim, "reckoning")
    assert "lost this fight" in loop.scene_notes(sim)
    sim = v._next(sim)
    assert "record_beat" in loop.turn_tools(sim.state, "I look around.", narrated=True)
    before = sim.state.model_copy(deep=True)
    cues = [line for line in due_lines(sim.state, v.WORLD, sim.turn) if "After a loss" in line]
    assert len(cues) == 1
    assert "record_beat" in cues[0] and "still possible" in cues[0]
    _, messages = assemble(sim.state, v.WORLD, [], "I look around.", turn=sim.turn)
    assert len(messages) == 1
    assert cues[0] in messages[0]["content"] and v.LEAD.lost in cues[0]
    assert before == sim.state
    # A scripted scribe supplies the adjudication. The brief itself cannot settle an objective.
    assert v._call(sim, *last[-1]).accepted
    sim = v._next(sim)
    assert sim.state.stories[v.STORY.id].ending == ending
    assert stories.done_lines(sim.state, v.STORY).count(v.LEAD.lost) == 1
    assert not any("After a loss" in line for line in due_lines(sim.state, v.WORLD, sim.turn))


def test_settlement_reaches_session_before_prose(tmp_path: Path, capsys: Any, force: Any) -> None:  # noqa: F811
    from tests.test_session import Game, _start_a_fight

    game = Game(tmp_path, capsys)
    _start_a_fight(game, tmp_path)
    assert game("begin", "I offer a clear path out.")[0] == 0
    force(Outcome.SUCCESS)
    move = tmp_path / "move.json"
    move.write_text('{"move":"settle","target":"f1","stat":"presence"}')
    code, out = game("tool", "fight_move", "--file", str(move))
    assert code == 0
    assert "Settlement for" in out and "still resisting" in " ".join(out.split())


def test_a_retryable_loop_does_not_invite_failure() -> None:
    from pantheon.engine.state import StoryFight
    from tests.test_strange_rift_d264 import evening, inside, told

    sim = evening(inside())
    story = sim.state.story
    assert story is not None
    steps = sum(b.id in sim.state.beats for b in sim.rules.data.arcs[0].beats)
    story.fought.append(StoryFight(foe="test", won=False, after=steps))
    assert "After a loss" not in told(sim)
