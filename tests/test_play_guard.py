"""The play guard (D-041) keeps secret and sealed canon out of the narrator session (NAR-02, WLD-04)."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "play-guard.mjs"
SETTINGS = Path(__file__).resolve().parents[1] / ".claude" / "settings.json"

if shutil.which("node") is None:
    if os.environ.get("CI"):
        pytest.fail("node is required in CI: the play guard is a node hook", pytrace=False)
    pytest.skip("the play guard is a node hook and node is not installed", allow_module_level=True)


class Guard:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.home = root / "home"
        self.home.mkdir()

    def decision(self, tool: str, raw: str | None = None, **tool_input: object) -> str | None:
        event = raw if raw is not None else json.dumps({"tool_name": tool, "tool_input": tool_input})
        env = {
            **os.environ,
            "CLAUDE_PROJECT_DIR": str(self.root),
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
        }
        result = subprocess.run(
            ["node", str(HOOK)], input=event, capture_output=True, text=True, env=env, check=True
        )
        if not result.stdout.strip():
            return None
        out = json.loads(result.stdout)["hookSpecificOutput"]
        assert out["hookEventName"] == "PreToolUse"
        return str(out["permissionDecision"])

    def denied(self, tool: str, **tool_input: object) -> bool:
        return self.decision(tool, **tool_input) == "deny"

    def play(self) -> None:
        (self.root / "data").mkdir(exist_ok=True)
        (self.root / "data" / ".playing").touch()


@pytest.fixture
def guard(tmp_path: Path) -> Guard:
    return Guard(tmp_path)


def test_wld04_the_guard_runs_on_every_tool() -> None:
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    entries = [e for e in settings["hooks"]["PreToolUse"] if "play-guard" in e["hooks"][0]["command"]]
    assert [e["matcher"] for e in entries] == ["*"]


def test_nar02_the_guard_is_off_while_nobody_plays(guard: Guard) -> None:
    assert not guard.denied("Grep", pattern="x")
    assert not guard.denied("Bash", command="cat world/secret/a.md")


def test_nar02_reads_stay_on_public_files(guard: Guard) -> None:
    guard.play()
    root = guard.root
    assert guard.denied("Read", file_path=str(root / "world" / "secret" / "a.md"))
    assert guard.denied("Read", file_path=str(root / "world" / "sealed" / "a.md"))
    assert guard.denied("Read", file_path=str(root / "src" / "pantheon" / "sealed" / "x.py"))
    assert guard.denied("Read", file_path=str(root / "world" / "data" / "flags.yaml"))
    assert guard.denied("Read", file_path=str(root / "data" / ".." / "world" / "secret" / "a.md"))
    assert not guard.denied("Read", file_path=str(root / "world" / "pantheon.md"))
    assert not guard.denied("Read", file_path=str(root / "data" / "narration.md"))


def test_nar02_saved_command_output_is_readable_only_in_its_own_folder(guard: Guard) -> None:
    guard.play()
    projects = guard.home / ".claude" / "projects"
    saved = projects / "-home-user-Pantheon" / "abc" / "tool-results" / "b1.txt"
    assert not guard.denied("Read", file_path=str(saved))
    escape = projects / "x" / "abc" / "tool-results" / ".." / ".." / ".." / ".." / "etc" / "a.txt"
    assert guard.denied("Read", file_path=str(escape))
    elsewhere = guard.root / "world" / "secret" / "p" / "s" / "tool-results" / "a.txt"
    assert guard.denied("Read", file_path=str(elsewhere))  # The same shape outside ~/.claude/projects.


@pytest.mark.skipif(os.name == "nt", reason="symlinks need extra rights on Windows")
def test_nar02_a_symlink_in_the_save_folder_cannot_reach_secret_canon(guard: Guard) -> None:
    guard.play()
    secret = guard.root / "world" / "secret"
    secret.mkdir(parents=True)
    (secret / "a.md").write_text("x", encoding="utf-8")
    (guard.root / "data" / "link.md").symlink_to(secret / "a.md")
    assert guard.denied("Read", file_path=str(guard.root / "data" / "link.md"))


@pytest.mark.parametrize(
    "command",
    [
        'uv run -q pantheon session begin "I climb the stair, don\'t I?"',
        'uv run pantheon session tool request_check \'{"stat": "agility", "stakes": "a fall?"}\'',
        "uv run -q pantheon session narrate data/narration.md",
        "uv run -q pantheon session screen data/screen.json",
        "uv run -q pantheon session choose offer veshra",
        "uv run -q pantheon session swear held_line shield",
        "uv run -q pantheon session refuse turning_tide",
        "uv run -q pantheon session go",
        "uv run -q pantheon session set violence low",  # ENG-14.
        "uv run -q pantheon session use tonic",
        "uv run -q pantheon session equip iron_sword",
        "uv run -q pantheon session unequip weapon",
        "uv run -q pantheon session tune dagger:0:stamina",
        "uv run -q pantheon session tool request_check --file data/tool.json",
        "uv run -q pantheon session backfill",  # M3 (D-086 (4)).
        "uv run -q pantheon session backfill --file data/summary.json",
        'uv run -q pantheon session begin "I look for a secret door in the sealed hall"',  # D-158.
        'uv run -q pantheon session note "Which one: the secret door or the stair?"',  # D-232.
        'uv run -q pantheon session create --name Wren --debt "A secret"',
        "uv run -q pantheon session tool request_check --file=data/tool.json",
        "uv run -q pantheon session finish data/narration.md data/calls.json",  # D-160.
        "uv run -q pantheon session tap 'Pantheon move: 2. Climb the stair; run: main'",  # MF17.S1.
        "uv run pantheon session tap 'Pantheon move: I won'\\''t open the \"secret\" door; $5 & `x`? <a>'",
        "scripts/saves.sh pull",
        "scripts/saves.sh push",
        "scripts/saves.sh pull --run tier2",  # Named runs (D-149).
        "scripts/saves.sh push --run tier2",
        "scripts/saves.sh pull --run Tier-Two",  # D-205.
        "scripts/saves.sh delete --run tier2",  # D-192: only when the owner asks (the play skill).
        "scripts/saves.sh restore --run tier2",
        "scripts/saves.sh list",
    ],
)
def test_nar02_bash_runs_the_session_steps(guard: Guard, command: str) -> None:
    guard.play()
    assert not guard.denied("Bash", command=command)


@pytest.mark.parametrize(
    "command",
    [
        "cd x;cat${IFS}world/s?cret/f&&uv run -q pantheon session",  # Audit 2026-11-06 repo F1.
        "cd data && uv run -q pantheon session status",
        "uv run pantheon session status; cat world/secret/a.md",
        "uv run pantheon session status && cat world/x.md",
        "uv run pantheon session status | tee x",
        "uv run pantheon session status $(cat world/x.md)",
        'uv run pantheon session begin "$(cat world/x.md)"',
        "uv run pantheon session begin `id`",
        "uv run pantheon session tap 'Pantheon go'\\''; cat world/x.md",  # The quote opens nothing here.
        "uv run pantheon session tap 'Pantheon go' \\'; cat world/x.md \\'",
        "uv run pantheon session tap \"it's \\'$(id)\"",
        "uv run pantheon session tap 'Pantheon go' \\; id",
        "uv run pantheon session tap 'Pantheon go' \\",
        "uv run pantheon session narrate world/s?cret/a.md",
        "uv run pantheon session narrate world/pantheon.md",
        "uv run pantheon session narrate data/../world/x.md",
        "uv run pantheon session finish world/secret/a.md data/calls.json",  # D-160: both files.
        "uv run pantheon session finish data/narration.md world/x.md",
        "uv run pantheon session finish data/narration.md data/calls.json world/x.md",
        "uv run pantheon session export data/x.sql",
        "uv run pantheon session tool request_check --file world/secret/a.md",
        "uv run pantheon session tool request_check --file data/../world/x.md",
        "uv run pantheon session backfill --file world/secret/a.md",
        "uv run pantheon session backfill --file=world/x.md",  # D-158: every way argparse takes the flag.
        "uv run pantheon session backfill --fi world/x.md",
        "uv run pantheon session backfill --fil=world/x.md",
        "uv run pantheon session backfill --file data/a.json --file world/x.md",
        "uv run pantheon session inspect secret",
        "scripts/saves.sh pull --discard",  # Only the owner gives up turns.
        "uv run pantheon session import data/x.sql",
        "uv run pantheon play",
        "cat world/pantheon.md",
        "scripts/saves.sh pull extra",
        "scripts/saves.sh pull --run ../x",
        "scripts/saves.sh pull --run a b",
        "scripts/saves.sh push --run",
        "scripts/saves.sh list --run x",
        "scripts/saves.sh delete",
        "scripts/saves.sh delete --run ../x",
        "scripts/saves.sh pull --db data/x",
        "uv run pantheon session status > data/x",
        "uv run pantheon session status\ncat world/x.md",
    ],
)
def test_nar02_bash_refuses_anything_else(guard: Guard, command: str) -> None:
    guard.play()
    assert guard.denied("Bash", command=command)


def test_nar02_writes_stay_in_the_save_folder(guard: Guard) -> None:
    guard.play()
    assert not guard.denied("Write", file_path=str(guard.root / "data" / "narration.md"))
    assert not guard.denied("Edit", file_path=str(guard.root / "data" / "narration.md"))
    assert guard.denied("Write", file_path=str(guard.root / "src" / "x.py"))
    assert guard.denied("Edit", file_path=str(guard.root / "data" / ".." / "AGENTS.md"))


@pytest.mark.parametrize(
    "tool",
    [
        "Grep",
        "Glob",
        "Agent",
        "Task",
        "NotebookEdit",
        "MultiEdit",
        "WebFetch",
        "Skill",
        "Artifact",
        "mcp__github__get_file_contents",
        "mcp__Google_Drive__read_file_content",
        "SendUserFile",
    ],
)
def test_wld04_every_other_tool_is_off_during_play(guard: Guard, tool: str) -> None:
    guard.play()
    assert guard.denied(tool, path="world/secret/a.md")


def test_nar02_the_game_page_takes_files_only_from_the_save_folder(guard: Guard) -> None:
    guard.play()
    data = guard.root / "data" / "screen.json"
    assert not guard.denied("ArtifactData", action="set", file_path=str(data))
    assert not guard.denied("ArtifactData", action="get", collection="game", doc_id="screen")
    assert guard.denied("ArtifactData", action="set", file_path=str(guard.root / "world" / "secret" / "a.md"))
    assert guard.denied(
        "ArtifactData", action="batch", writes=[{"op": "set", "file_path": "world/sealed/a.md"}]
    )
    assert not guard.denied("ArtifactComments", action="reply")


def test_nar02_a_call_the_guard_cannot_read_is_refused(guard: Guard) -> None:
    guard.play()
    assert guard.decision("Bash", raw="not json") == "deny"


def test_d158_every_session_step_is_allowed_or_refused_on_purpose(guard: Guard) -> None:
    """A step added later must be put on the guard's list or named here."""
    import argparse

    from pantheon.ui.cli.session import add_parser

    sub = argparse.ArgumentParser().add_subparsers()
    add_parser(sub)
    session = sub.choices["session"]
    steps = next(a for a in session._actions if isinstance(a, argparse._SubParsersAction)).choices
    guard.play()
    args = {"narrate": " data/a.md", "screen": " data/a.json", "finish": " data/a.md data/a.json"}
    refused = {
        s for s in steps if guard.denied("Bash", command=f"uv run pantheon session {s}{args.get(s, '')}")
    }
    assert refused == {"export", "import", "invented", "ended"}
