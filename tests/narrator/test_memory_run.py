"""M3 J4 (D-086): a scripted 60-turn `MockClient` run on the API path, through the save.

Each turn computes what the save owes and the memory layers exactly as `pantheon play` does, plays one
`take_turn` and commits it. S3 runs it again with long scenes to hold every turn to the budget (J5).
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pantheon import memory
from pantheon.engine.state import GameState
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.memory import scenes
from pantheon.narrator.assemble import history_window
from pantheon.narrator.loop import take_turn
from pantheon.storage.db import Database, TurnRecord
from tests.conftest import WORLD
from tests.narrator.test_loop import RULES, SUGGEST, call, sworn_state, tools

MARROW_TURN = 3
MARROW = {"name": "Marrow", "role": "ferryman", "tier": 1, "disposition": "friendly"}
MARROW_PROSE = (
    "At the landing a broad man in a tarred coat waved Wren over. He gave his name as Marrow the ferryman, "
    "and he swore on the river that he owed her a crossing for the rope she had mended."
)
MARROW_SCENE = "Wren met Marrow the ferryman at the landing. Marrow owes Wren a crossing for the mended rope."


def _code(turn: int) -> str:
    """A word unique to each turn, with no digits, so the prose never repeats and states no number."""
    return "".join(chr(97 + (turn // 26**k) % 26) for k in range(3))


def _prose(turn: int) -> str:
    if turn == MARROW_TURN:
        return MARROW_PROSE
    return (
        f"Wren passed the milestone carved {_code(turn)} and kept walking toward the {_code(turn + 7)} hills."
    )


def _summary(owed: scenes.Owed) -> str:
    if owed.span_start <= MARROW_TURN <= owed.span_end:
        return MARROW_SCENE
    first, last = _code(owed.span_start), _code(owed.span_end)
    return f"Wren walked the road past the milestones carved {first} and {last}."


@dataclass
class Run:
    """The run's save and the model's input at every turn."""

    db: Database
    tid: str
    state: GameState
    sent: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    logs: dict[int, list[str]] = field(default_factory=dict)


def play(
    tmp_path: Path,
    turns: int,
    player: Callable[[int], str] = lambda t: f"I walk on ({_code(t)}).",
    prose: Callable[[int], str] = _prose,
) -> Run:
    state, rng = sworn_state()
    db = Database.open(tmp_path / "run.db")
    run = Run(db, db.create_timeline(11, rng), state)
    for turn in range(1, turns + 1):
        owed = scenes.owed(db, run.tid, WORLD, 10)
        said = player(turn)
        scribe: list[Any] = []
        if turn == MARROW_TURN:
            scribe.append(ToolCall("call_npc", "introduce_npc", MARROW))
        if owed is not None:
            scribe.append(
                call(owed.tool, turn, span_start=owed.span_start, span_end=owed.span_end, text=_summary(owed))
            )
        script = [
            LLMReply(text="NONE"),
            LLMReply(text=prose(turn)),
            *([tools(*scribe)] if scribe else []),
            SUGGEST,
        ]
        client = MockClient(script)
        outcome = take_turn(
            client,
            WORLD,
            RULES,
            run.state,
            db.rng_state(run.tid),
            db.recent_turns(run.tid, history_window(turn - 1, 6)),
            said,
            turn,
            owed=owed,
            memory=memory.layers(run.state, WORLD, db, run.tid, said),
        )
        assert not outcome.is_fallback, (turn, outcome.log)
        db.commit_turn(
            run.tid,
            TurnRecord(turn, said, outcome.narration),
            outcome.events,
            outcome.rng_state,
            outcome.state,
            outcome.summaries,
        )
        run.state = outcome.state
        run.sent[turn] = client.calls[0]["messages"]  # The referee step: the assembled input.
        run.logs[turn] = outcome.log
    return run


def test_mem_recall_turn3_at_55(tmp_path: Path) -> None:
    """J4: a fact first written at turn 3 is in the narrator's input at turn 55, through its dossier."""
    run = play(
        tmp_path, 55, lambda t: "I look for Marrow at the ferry." if t == 55 else f"I walk on ({_code(t)})."
    )
    latest = next(str(m["content"]) for m in run.sent[55] if "[Character sheet" in str(m["content"]))
    assert "Marrow" in latest and "crossing" in latest
    sent_turns = " ".join(
        str(m["content"]) for m in run.sent[55] if "[Character sheet" not in str(m["content"])
    )
    assert "Marrow" not in sent_turns  # Turn 3 is long out of the recent turns; memory carried it.
    lore = latest.split("[Lore and dossiers for this turn:\n", 1)[1]
    dossier = next(line for line in lore.splitlines() if line.startswith("Dossier: Marrow"))
    assert "ferryman" in dossier
    assert "Marrow owes Wren a crossing" in lore  # The scene summary that names him rides in the dossier.
    run.db.close()


def _long_prose(turn: int) -> str:
    """A rambling narrator: about 2,000 estimated tokens a turn, every sentence new (no repeat refusals)."""
    if turn == MARROW_TURN:
        return MARROW_PROSE
    return " ".join(
        f"Wren passed the stone carved {_code(turn * 90 + n)} beside the {_code(turn * 90 + n + 9_000)} "
        "reeds and kept on along the river road."
        for n in range(90)
    )


def input_estimate(messages: list[dict[str, Any]]) -> int:
    """The budget's own measure (D-086) over what was actually sent: every message's text, a quarter of it."""
    return math.ceil(sum(len(str(m["content"])) for m in messages) / 4)


def test_mem04_sixty_turns_in_budget(tmp_path: Path) -> None:
    """J5: long scenes take untrimmed history past 20,000 tokens; every turn's input stays at or under it."""
    run = play(tmp_path, 60, prose=_long_prose)
    sizes = {turn: input_estimate(sent) for turn, sent in run.sent.items()}
    assert max(sizes.values()) <= 20_000, sizes
    trimmed = [t for t, log in run.logs.items() if any(line.startswith("trimmed") for line in log)]
    assert trimmed, "the run never reached the cap, so it proves nothing about the trim"
    assert not any("over_budget" in line for log in run.logs.values() for line in log)
    latest = next(str(m["content"]) for m in run.sent[60] if "[Character sheet" in str(m["content"]))
    assert "[Story so far:" in latest and "Marrow" in latest  # Memory survives the trim.
    run.db.close()
