"""M4.S5 (spec branching.md D6, D-135 (4), mock-up approved 2026-12-14, D-147): two sworn Oaths clash; the
player keeps one and the other is breached, by today's Breach.
No third way, no clash in a fight, once a turn."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.oaths import clash_choices, swear
from pantheon.engine.state import Fight, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.storage.db import Database
from pantheon.ui.cli.app import ledger_lines, offer_choices, settle_offer
from tests.conftest import WORLD
from tests.engine.test_oaths import _character, _deed, _turn
from tests.test_session import SUGGEST, Game

SITUATION = "The landing she swore to hold, or the word she gave the reeve's boy."
RAISE = {"kept_a": "held_line", "kept_b": "open_hand", "situation": SITUATION}


def _two_oaths() -> GameState:
    """Held Line (Kaul, main Oath) and Open Hand (Veshra, second Oath), both Sworn."""
    sim = _turn(_character({"kaul": 18, "veshra": 18}))
    _deed(sim, "kaul")
    swear(sim, "held_line", "shield")
    _deed(sim, "veshra")
    swear(sim, "open_hand")
    return sim.state


TWO = _two_oaths()


def _sim(state: GameState = TWO, turn: int = 6) -> Simulation:
    return _turn(state, turn=turn)


def test_m4_oath_conflict_forced_choice() -> None:
    """Roadmap M4: an Oath conflict produces a forced choice: keep one Oath and breach the other."""
    sim = _sim()
    raised = apply_tool(sim, "raise_oath_conflict", RAISE)
    assert raised.accepted, raised.reason
    assert (
        "oath_conflict_raised",
        {"oaths": ["held_line", "open_hand"], "situation": SITUATION},
    ) in sim.events
    assert sim.state.clash == ["held_line", "open_hand"]
    # The choices are exactly the two Oaths, each priced with the other's Breach: no third way.
    assert [c for c, _ in offer_choices(sim.state, WORLD)] == ["clash:held_line", "clash:open_hand"]
    assert [c["id"] for c in clash_choices(sim.state, WORLD.data)] == ["held_line", "open_hand"]
    first = clash_choices(sim.state, WORLD.data)[0]
    assert first["rule"] == "Breaks the Open Hand: gifts suspended, Standing with Veshra -20"

    kept = _sim(sim.state, turn=7)
    text = settle_offer(kept, "clash:held_line")
    assert text.startswith("[I honour the Held Line over the Open Hand.")
    resolved = [p for t, p in kept.events if t == "oath_conflict_resolved"]
    assert resolved == [{"kept": "held_line", "breached": "open_hand"}]
    assert ("oath_breached", {"oath": "open_hand", "god": "veshra", "by": "conflict"}) in kept.events
    assert kept.state.clash is None
    assert kept.state.breached == ["open_hand"]
    assert kept.state.standing["veshra"] == sim.state.standing["veshra"] - 20
    assert kept.state.hooks[-1].atones == "open_hand"
    lines = ledger_lines(kept.events, WORLD.data)
    assert lines[0] == "Clash: you honoured the Held Line over the Open Hand."


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({**RAISE, "kept_b": "held_line"}, "two different Oaths"),
        ({**RAISE, "kept_b": "turning_tide"}, "not a sworn Oath"),
        ({**RAISE, "kept_b": "nonsense"}, "not a sworn Oath"),
    ],
)
def test_m4_oath_conflict_needs_two_sworn_oaths(args: dict[str, str], message: str) -> None:
    result = apply_tool(_sim(), "raise_oath_conflict", args)
    assert not result.accepted and message in (result.reason or "")


def test_m4_oath_conflict_refusals() -> None:
    """Not with a breached Oath, not in a fight, at most once a turn, and never while one is open."""
    breached = _sim()
    assert apply_tool(
        breached, "test_burden", {"oath_id": "open_hand", "situation": "a lie to a guard", "kept": False}
    ).accepted
    result = apply_tool(breached, "raise_oath_conflict", RAISE)
    assert not result.accepted and "breached" in (result.reason or "")

    fighting = _sim(TWO.model_copy(update={"fight": Fight(foes=[])}))
    result = apply_tool(fighting, "raise_oath_conflict", RAISE)
    assert not result.accepted and "fight" in (result.reason or "")

    twice = _sim()
    assert apply_tool(twice, "raise_oath_conflict", RAISE).accepted
    result = apply_tool(twice, "raise_oath_conflict", RAISE)
    assert not result.accepted and "once a turn" in (result.reason or "")

    still_open = _sim(twice.state, turn=7)
    result = apply_tool(still_open, "raise_oath_conflict", RAISE)
    assert not result.accepted and "already open" in (result.reason or "")


def test_m4_oath_conflict_settle_refusals() -> None:
    with pytest.raises(Rejected, match="no Oath clash is open"):
        settle_offer(_sim(), "clash:held_line")
    sim = _sim()
    assert apply_tool(sim, "raise_oath_conflict", RAISE).accepted
    with pytest.raises(Rejected, match="the clash is between"):
        settle_offer(_sim(sim.state, turn=7), "clash:turning_tide")


def _inject(db_path: Path, events: list[tuple[str, dict[str, Any]]]) -> None:
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_m4_oath_conflict_in_session_play(game: Game) -> None:
    """Session play: the clash blocks the next turn until `session choose clash <oath>`; the page shows it."""
    game.started()
    for god, oath in (("kaul", "held_line"), ("veshra", "open_hand")):
        _inject(
            game.db,
            [("god_noticed", {"god": god, "day": 0}), ("oath_offered", {"god": god, "oath": oath, "day": 0})],
        )
        assert game("swear", oath, *(["shield"] if oath == "held_line" else []))[0] == 0
    assert game("begin", "I wait at the landing as I swore.")[0] == 0
    assert game.narrate("The barge slipped its rope while the landing was hers to hold.")[0] == 0
    code, out = game("tool", "raise_oath_conflict", json.dumps(RAISE))
    assert code == 0, out
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    assert "session choose clash" in out

    code, out = game("begin", "I try a third way.")
    assert code != 0 and "clash" in out

    screen_path = game.db.parent / "screen.json"
    assert game("screen", str(screen_path))[0] == 0
    screen = json.loads(screen_path.read_text(encoding="utf-8"))
    clash = screen["oath_clash"]
    assert clash["situation"] == SITUATION
    assert [c["label"] for c in clash["choices"]] == [
        "Honour the Held Line (Kaul)",
        "Honour the Open Hand (Veshra)",
    ]
    assert not [o for o in screen["offers"] if o["id"].startswith("clash:")]  # The box, not the offer rows.

    code, out = game("choose", "clash", "open_hand")
    assert code == 0, out
    assert "Clash: you honoured the Open Hand over the Held Line." in out
    assert "I honour the Open Hand over the Held Line." in out
    state, _ = game.state()
    assert state.clash is None and state.breached == ["held_line"]
