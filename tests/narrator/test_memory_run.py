"""M3 J4 (D-086): a scripted 60-turn `MockClient` run on the API path, through the save.

Each turn computes what the save owes and the memory layers exactly as `pantheon play` does, plays one
`take_turn` and commits it. S3 runs it again with long scenes to hold every turn to the budget (J5).
"""

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from pantheon import memory
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Rules
from pantheon.engine.wayback import way_back
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.memory import scenes
from pantheon.narrator.assemble import history_window
from pantheon.narrator.loop import take_turn
from pantheon.storage.db import Database, TurnRecord
from pantheon.ui.cli.app import rules_for
from tests.conftest import WORLD
from tests.narrator.test_loop import ACTIONS, RULES, SUGGEST, call, sworn_state, tools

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
    system: dict[int, Any] = field(default_factory=dict)
    logs: dict[int, list[str]] = field(default_factory=dict)


def play(
    tmp_path: Path,
    turns: int,
    player: Callable[[int], str] = lambda t: f"I walk on ({_code(t)}).",
    prose: Callable[[int], str] = _prose,
    rules: Rules = RULES,
    before: Callable[[Run, int], None] | None = None,
) -> Run:
    state, rng = sworn_state()
    db = Database.open(tmp_path / "run.db")
    run = Run(db, db.create_timeline(11, rng), state)
    for turn in range(1, turns + 1):
        if before is not None:
            before(run, turn)
        owed = scenes.owed(db, run.tid, WORLD, 10)
        said = player(turn)
        scribe: list[Any] = []
        if turn == MARROW_TURN:
            scribe.append(ToolCall("call_npc", "introduce_npc", MARROW))
        if owed is not None:
            scribe.append(
                call(owed.tool, turn, span_start=owed.span_start, span_end=owed.span_end, text=_summary(owed))
            )
        menu = SUGGEST
        if thread := way_back(run.state, rules.data):
            actions = [{"label": thread.label, "leads_to": thread.id}, *ACTIONS[1:]]
            menu = tools(call("suggest_actions", actions=actions))
        script = [
            LLMReply(text="NONE"),
            LLMReply(text=prose(turn)),
            *([tools(*scribe)] if scribe else []),
            menu,
        ]
        client = MockClient(script)
        outcome = take_turn(
            client,
            WORLD,
            rules,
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
        run.system[turn] = client.calls[0]["system"]
        run.logs[turn] = outcome.log
    return run


RELEASE_TURN = 30
RIFTS = "secret_foreshadow_rifts"


def _open_rifts_gate(run: Run, turn: int) -> None:
    """A built state (D-086 non-goals: no rift setter yet): Level 11 from the start, a Rift closed at 30."""
    if turn == 1:
        run.state = run.state.model_copy(update={"level": 11})
    if turn == RELEASE_TURN:
        event = ("flag_set", {"key": "rifts_closed", "value": 1})
        apply_event(run.state, *event)
        run.db.commit_events(run.tid, turn, [event], run.db.rng_state(run.tid))


def _story_player(turn: int) -> str:
    """Asks after the secrets' subjects every turn, so retrieval would find them if they were indexed."""
    if turn == 55:
        return "I look for Marrow at the ferry."
    return f"I ask about the rifts, the ledger, Drovash and Ilvane ({_code(turn)})."


@pytest.fixture(scope="module")
def story(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Run]:
    """One 60-turn run for J4 and J7 (the time budget): the rifts gate opens at turn 30."""
    run = play(
        tmp_path_factory.mktemp("story"), 60, _story_player, rules=rules_for(WORLD), before=_open_rifts_gate
    )
    yield run
    run.db.close()


def test_mem_recall_turn3_at_55(story: Run) -> None:
    """J4: a fact first written at turn 3 is in the narrator's input at turn 55, through its dossier."""
    run = story
    latest = next(str(m["content"]) for m in run.sent[55] if "[Character sheet" in str(m["content"]))
    assert "Marrow" in latest and "crossing" in latest
    sent_turns = " ".join(
        str(m["content"]) for m in run.sent[55] if "[Character sheet" not in str(m["content"])
    )
    assert "Marrow" not in sent_turns  # Turn 3 is long out of the recent turns; memory carried it.
    lore = latest.split("[Lore and dossiers for this turn:\n", 1)[1]
    dossier = next(line for line in lore.splitlines() if line.startswith("Dossier: Marrow"))
    assert "ferryman" in dossier
    # The scene summary that names him is told once: in the Story so far, else in his dossier (D-260).
    assert latest.count("Marrow owes Wren a crossing") == 1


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


def _hidden_lines(entry_id: str) -> list[str]:
    return [s for line in WORLD.by_id(entry_id).body.splitlines() if len(s := line.strip()) >= 40]


def test_nar02_sixty_turns_no_unreleased_text(story: Run) -> None:
    """J7: in a 60-turn run that keeps naming the secrets' subjects, no prompt or stored summary holds a
    40-character line of an unreleased secret or any sealed file; the rifts secret is released once at
    turn 30 and served from the next turn. Failures name ids only (WLD-04)."""
    gated = [e.id for e in WORLD.lore if e.visibility == "secret" or e.type == "sealed-lore"]
    run = story
    released = [e for e in run.db.events(run.tid) if e["type"] == "secret_released"]
    assert [(e["turn"], e["payload"]["id"]) for e in released] == [(RELEASE_TURN, RIFTS)]
    summaries = " ".join(s.text for s in run.db.summaries(run.tid))
    leaks = []
    for turn in run.sent:
        sent = str(run.system[turn]) + str(run.sent[turn])
        allowed = {RIFTS} if turn > RELEASE_TURN else set()
        leaks += [(turn, i) for i in gated if i not in allowed and any(x in sent for x in _hidden_lines(i))]
    leaks += [("summary", i) for i in gated if i != RIFTS and any(x in summaries for x in _hidden_lines(i))]
    assert leaks == []
    served = [t for t in run.sent if any(x in str(run.sent[t]) for x in _hidden_lines(RIFTS))]
    assert served and min(served) == RELEASE_TURN + 1
