"""Run .venv/bin/python -m scripts.table_timing to time a disposable scripted session."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from tests.test_session import Game


def prepare(folder: Path) -> Game:
    """Create a disposable opening and its first screen, without submitting a move."""
    screen = folder / "screen.json"
    cli = [
        sys.executable,
        ".venv/bin/pantheon",
        "session",
        "--db",
        str(folder / "game.db"),
        "--config",
        str(folder / "none.toml"),
    ]

    class TimedGame(Game):
        def __call__(self, *args: str) -> tuple[int, str]:
            start = perf_counter()
            result = subprocess.run([*cli, *args], stdout=subprocess.PIPE, text=True, check=False)
            print(
                f"{args[0]:12} rc={result.returncode} {1000 * (perf_counter() - start):7.1f} ms", flush=True
            )
            return result.returncode, result.stdout

    game = TimedGame(folder, None)
    game.opening()
    assert game("screen", str(screen))[0] == 0
    return game


def measure(folder: Path) -> None:
    game = prepare(folder)
    screen = folder / "screen.json"
    print("Original poll body in bytes", len(json.dumps(json.loads(screen.read_bytes())).encode()))
    assert game("tap", "Pantheon move: 1. Ask the voice what it wants")[0] == 0
    assert json.loads(screen.read_bytes())["in_progress"]


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        measure(Path(temp))
