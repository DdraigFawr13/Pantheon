"""Exercise the actual input assembly with scripted summaries and long disposable turns."""

from pathlib import Path
from tempfile import TemporaryDirectory

from tests.narrator.test_memory_run import _long_prose, input_estimate, play

CHECKPOINTS = (60, 100, 150)


def player(turn: int) -> str:
    return "I ask Marrow about the rope." if turn in CHECKPOINTS else f"I walk on, day {turn}."


def main() -> None:
    with TemporaryDirectory() as folder:
        run = play(Path(folder), max(CHECKPOINTS), player=player, prose=_long_prose)
        try:
            for turn in CHECKPOINTS:
                messages = run.sent[turn]
                sheet = next(str(m["content"]) for m in messages if "[Character sheet" in str(m["content"]))
                assert sheet.count("Marrow owes Wren a crossing") == 1, turn
                assert "Dossier: Marrow" in sheet, turn
                assert all(
                    "crossing" not in str(m["content"])
                    for m in messages
                    if "[Character sheet" not in str(m["content"])
                ), turn
                print(turn, "one promise and dossier, estimated message tokens", input_estimate(messages))
            peak = max(map(input_estimate, run.sent.values()))
            trims = sum(any(line.startswith("trimmed") for line in log) for log in run.logs.values())
            print("peak", peak, "turns trimmed", trims)
            assert peak <= 20_000 and trims
        finally:
            run.db.close()


if __name__ == "__main__":
    main()
