"""MF8.S7 (D-226): both ways a turn is saved pay for a thread's end, and the Ledger says so."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import threads
from pantheon.engine.state import GameState
from tests.narrator.test_loop import ACTIONS, call, tools
from tests.test_finish_d160 import PROSE, SUGGESTED, finish
from tests.test_m4_wayback import _due_hook, _play
from tests.test_session import Game


def test_eng09_the_api_turn_pays_for_a_thread_the_character_ended() -> None:
    state, rng, thread = _due_hook()
    hook = next(h for h in state.hooks if f"hook:{h.id}" == thread)
    hook.turn = -20
    state.xp = state.xp_bar - 161  # A major reward ends the level.

    def xp(**more: Any) -> tuple[GameState, list[dict[str, Any]]]:
        ends = call("resolve_hook", 3, hook_id=hook.id, reason="the ferryman is paid", **more)
        done = _play(state, rng, 3, tools(ends, call("suggest_actions", 3, actions=ACTIONS)))
        assert not done.is_fallback
        return done.state, [p for t, p in done.events if t == "xp_gained"]

    after, [gained] = xp()
    assert (gained["kind"], gained["amount"], after.level) == ("thread", 161, state.level + 1)
    assert xp(faded=True)[1] == []


def test_eng09_the_session_pays_for_it_and_the_ledger_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(threads, "pay_kind", lambda sim, hook: "minor")  # Old enough, without the turns.
    game = Game(tmp_path, capsys)
    game.started()
    before = game.state()[0]
    debt = next(h for h in before.hooks if h.description.startswith("Debt: "))
    game("begin", "I pay what I owe")
    settle = {"name": "resolve_hook", "args": {"hook_id": debt.id, "reason": "paid in full"}}
    code, out = finish(game, PROSE, [settle, SUGGESTED])
    assert code == 0 and "+69 XP (thread ended: Debt: A favour owed)" in out, out
    assert game.state()[0].xp == before.xp + 69
