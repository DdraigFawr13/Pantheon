"""M3 slice S2 (D-086): lore and dossiers retrieved by FTS5 per turn, with a floor (J6, MEM-03, NAR-02)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon import memory
from pantheon.engine.state import GameState, Location, Npc
from pantheon.memory import lore
from pantheon.memory.budget import estimate
from pantheon.narrator.assemble import assemble
from pantheon.storage.db import Database, Summary, TurnRecord
from tests.conftest import WORLD
from tests.narrator.test_loop import sworn_state
from tests.test_session import SUGGEST as SESSION_SUGGEST
from tests.test_session import Game

INDEX = lore.index_for(WORLD)
HEADINGS = {s.heading: s for s in INDEX.sections}


def _sections(text: str) -> set[str]:
    return {h for h in HEADINGS if f"## {h} (" in text}


def _digests() -> list[str]:
    return [
        e.body.split("\n## ", 1)[0].strip()
        for e in WORLD.lore
        if e.id in ("peoples", "geography", "factions", "economy")
    ]


def test_mem03_lore_by_place_and_name() -> None:
    """J6: at Cinder Ford, naming the Tallyhouse brings the sections that match and nothing else."""
    state = GameState(place="cinder_ford")
    found = INDEX.retrieve(state, [], "Wren walks over to the Tallyhouse to ask for work.")
    assert {"Starting area: Cinder Ford", "Key locations", "Realms and orders"} <= _sections(found)
    assert "How they look and are seen" not in _sections(found)  # Peoples' looks match nothing here.
    quiet = INDEX.retrieve(GameState(place="cinder_ford"), [], "Wren sits down.")
    assert "Realms and orders" not in _sections(quiet)  # Without the name, the realms stay out.
    assert "Starting area: Cinder Ford" in _sections(quiet)  # The place alone still brings its own section.


def test_mem03_known_names_come_from_the_last_scene_and_open_hooks() -> None:
    state, _ = sworn_state()
    state.place = None
    state.region = "southern_coast"
    found = INDEX.retrieve(state, [], "I keep going.", "A rider from Kaulgard passed them on the road.")
    assert "Key locations" in _sections(found)  # Kaulgard, named in the last scene.
    assert "Realms and orders" not in INDEX.retrieve(GameState(region="nowhere"), [], "I wait.")


def test_mem03_core_digest_always_sent() -> None:
    """Each public lore file's opening is sent whatever matches, even when the cap leaves room for no more."""
    for text in ("Wren sits down.", "Tallyhouse Saltmere Kaulgard Hale Plains"):
        found = INDEX.retrieve(GameState(), [], text)
        assert all(d in found for d in _digests())
    tight = INDEX.retrieve(
        GameState(place="cinder_ford"), [], "Tallyhouse", cap=sum(estimate(d) + 1 for d in _digests())
    )
    assert all(d in tight for d in _digests()) and not _sections(tight)
    full = INDEX.retrieve(GameState(place="cinder_ford"), [], "Tallyhouse Saltmere Kaulgard Antler Wilds")
    assert estimate(full) <= lore.LORE_CAP


def test_mem03_dossiers_carry_what_the_summaries_say_about_a_person_or_place() -> None:
    state = GameState(
        npcs=[Npc(id="marrow", name="Marrow", role="ferryman", tier=1, disposition="friendly", turn=3)],
        locations=[
            Location(
                id="mill",
                name="Hollin Mill",
                region="hale_plains",
                region_name="Hale Plains",
                description="A burnt mill.",
                turn=4,
            )
        ],
    )
    rows = [
        Summary("scene", 1, 4, "Wren met Marrow, who owes her a crossing."),
        Summary("scene", 5, 8, "Wren slept at Hollin Mill."),
        Summary("chapter", 1, 8, "Marrow ferried the caravan; the mill burned."),
    ]
    found = INDEX.retrieve(state, rows, "Where is marrow now?")
    dossier = next(p for p in found.split("\n\n") if p.startswith("Dossier: Marrow"))
    assert "ferryman" in dossier and "owes her a crossing" in dossier and "Hollin Mill" not in dossier
    assert "Chapter, turns 1 to 8: Marrow ferried" in found  # An old chapter is reachable by retrieval.
    sent = INDEX.retrieve(
        state, rows, "Where is marrow now?", skip="Marrow ferried the caravan; the mill burned."
    )
    assert "Chapter, turns 1 to 8" not in sent  # Already in the Story so far: not sent twice.
    assert "Hollin Mill" not in INDEX.retrieve(state, rows, "I wait.")


def test_nar02_only_public_or_released_lore_is_indexed() -> None:
    """Asserts keep hidden text out of failure output: they compare counts and flags, never bodies."""
    hidden = [e for e in WORLD.lore if e.visibility != "public"]
    assert hidden
    ask = " ".join(" ".join(e.body.split()[:20]) for e in hidden)
    found = INDEX.retrieve(GameState(), [], ask)
    lines = [ln.strip() for e in hidden for ln in e.body.splitlines() if len(ln.strip()) >= 40]
    leaked = sum(ln in found for ln in lines)
    assert leaked == 0, "hidden canon reached the lore layer"
    secret = next(e for e in hidden if e.visibility == "secret" and e.type != "sealed-lore")
    released = INDEX.retrieve(GameState(released=[secret.id]), [], " ".join(secret.tags))
    served = secret.body.strip() in released
    assert served, "a released secret is served (S4 sets `released`)"
    sealed = next(e for e in hidden if e.type == "sealed-lore")
    kept = sealed.body.strip() in INDEX.retrieve(GameState(released=[sealed.id]), [], " ".join(sealed.tags))
    assert not kept, "sealed canon is never served"


def test_mem03_context_is_layers_4_and_5_in_the_latest_message(tmp_path: Path) -> None:
    state, _ = sworn_state()
    with Database.open(tmp_path / "s.db") as db:
        tid = db.create_timeline(1, {})
        db.commit_turn(
            tid,
            TurnRecord(1, "x", "Wren saw the Tallyhouse sign."),
            [],
            {},
            state,
            [Summary("scene", 1, 1, "Wren looked about.")],
        )
        made = memory.context(state, WORLD, db, tid, "I go in.")
    assert made.startswith(
        "[Story so far:\n- Turns 1 to 1: Wren looked about.]\n[Lore and dossiers for this turn:\n"
    )
    assert "Realms and orders" in _sections(made)  # From the last scene's words.
    system, messages = assemble(state, WORLD, [("a", "b")], "I go in.", memory=made)
    assert "Realms and orders" not in str(system) and "## Key locations" not in str(system)
    assert messages[-1]["content"].startswith(made + "\n[Character sheet")


def test_mem03_the_index_builds_once_per_process() -> None:
    assert lore.index_for(WORLD) is INDEX


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_mem03_session_brief_prints_the_lore_layer(game: Game) -> None:
    game.started()
    code, out = game("begin", "[Wren asks the way to the Tallyhouse.]")
    assert code == 0
    assert "[Lore and dossiers for this turn:" in out and "## Realms and orders (factions)" in out
    code, out = game("prompt")
    fixed, lasting = out.split("## Where this game stands")
    assert "## Realms and orders" not in fixed  # The cached instructions hold no per-turn lore.
    assert "Realms and orders" in lasting
    assert json.loads(SESSION_SUGGEST)
