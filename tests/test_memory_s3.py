"""M3 S3 (D-086, J5): the per-turn input budget and the trim order, on both play paths."""

import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.memory import budget
from pantheon.memory.budget import Memory
from pantheon.storage.db import Database, Summary
from tests.test_session import SUGGEST, Game


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


NEW_CHAPTER = Summary("chapter", 11, 40, "NEWCHAPTER " + "c" * 300)
OLD_CHAPTER = Summary("chapter", 1, 10, "OLDCHAPTER " + "o" * 300)
SCENE_A = Summary("scene", 41, 45, "SCENEA " + "a" * 300)
SCENE_B = Summary("scene", 46, 50, "SCENEB " + "b" * 300)
RECENT = [(f"said{n}", f"RECENT{n} " + "r" * 400) for n in range(6)]
FOUND = [f"FOUND{n} " + "f" * 300 for n in range(3)]
# What may go, in the order it must go (D-086): oldest recent turns down to two, retrieved sections from the
# lowest rank, then the Story so far from its least wanted end. The newest chapter, the digest and the rest
# (sheet, due material, player, reminder) never go.
ORDER = [
    "RECENT0",
    "RECENT1",
    "RECENT2",
    "RECENT3",
    "FOUND2",
    "FOUND1",
    "FOUND0",
    "OLDCHAPTER",
    "SCENEA",
    "SCENEB",
]
KEPT_ALWAYS = ["RECENT4", "RECENT5", "NEWCHAPTER", "DIGEST", "SHEETANDDUE"]


def _sent(fit: budget.Fit) -> str:
    return " ".join(f"{s} {n}" for s, n in fit.recent) + " " + fit.memory


def test_mem04_trim_order() -> None:
    """J5: each cap drops a prefix of ORDER and nothing else; past the last item the call is over budget."""
    memory = Memory(
        story=budget.chronicle_kept([OLD_CHAPTER, NEW_CHAPTER, SCENE_A, SCENE_B]),
        digests=["DIGEST " + "d" * 200],
        found=list(FOUND),
    )
    rest = "SHEETANDDUE " + "s" * 2_000
    full = budget.fit(RECENT, memory, rest, cap=10**6)
    assert not full.over and full.trimmed == [] and all(m in _sent(full) for m in ORDER)
    assert full.estimate == budget.turn_estimate(RECENT, budget.latest(full.memory, rest))
    dropped_counts = []
    for cap in range(full.estimate, 0, -40):
        fit = budget.fit(RECENT, memory, rest, cap=cap)
        sent = _sent(fit) + rest
        gone = [m for m in ORDER if m not in sent]
        assert gone == ORDER[: len(gone)], (cap, gone)  # Strictly in D-086's order.
        assert all(m in sent for m in KEPT_ALWAYS), cap
        assert fit.over == (fit.estimate > cap)
        assert fit.over == (len(gone) == len(ORDER) and fit.estimate > cap)
        dropped_counts.append(len(gone))
    assert dropped_counts[-1] == len(ORDER)  # The smallest cap trimmed everything it may.
    tight = budget.fit(RECENT, memory, rest, cap=10)
    assert tight.over and tight.trimmed == [
        "trimmed 4 recent turns",
        "trimmed 3 lore sections",
        "trimmed 3 story summaries",
    ]


def test_mem04_without_a_chapter_every_scene_may_go() -> None:
    memory = Memory(story=budget.chronicle_kept([SCENE_A, SCENE_B]), digests=["DIGEST"])
    fit = budget.fit([], memory, "rest", cap=1)
    assert fit.over and "SCENE" not in fit.memory and "DIGEST" in fit.memory


def test_mem04_session_brief_prints_the_estimate_and_commit_stores_it(game: Game) -> None:
    """J5 on session play: the brief's `Input estimate` line is the turn row's `tokens_in`."""
    game.started()
    code, out = game("begin", "[Wren looks around.]")
    assert code == 0, out
    found = re.search(r"Input estimate: (\d+) tokens \(estimate\)", out)
    assert found is not None, out
    shown = int(found.group(1))
    assert 0 < shown <= 20_000 and "over_budget" not in out
    assert game.narrate("Wren looked down the slope at the ford.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        assert db.turns(tid)[-1].tokens_in == shown


def test_mem04_session_brief_logs_over_budget(game: Game) -> None:
    game.config.write_text("[budget]\nmax_input_tokens_per_turn = 100\n", encoding="utf-8")
    game.started()
    code, out = game("begin", "[Wren looks around.]")
    assert code == 0, out
    assert "over_budget" in out and "Input estimate:" in out


def test_mandatory_input_over_real_budget() -> None:
    """Keep the move and signal overflow even if there is nothing optional left to trim."""
    exact = budget.fit([], Memory(), "x" * 80000, 20000)
    over = budget.fit([], Memory(), "x" * 80004, 20000)
    assert (exact.estimate, exact.over) == (20000, False)
    assert (over.estimate, over.over, over.trimmed) == (20001, True, [])
