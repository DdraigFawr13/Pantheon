"""Private Pantheon Table bridge. Only the reply command produces connector output."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from pantheon.ui.cli.app import main
from pantheon.ui.cli.tap import RUN_FORM


def ticket(move: dict[str, Any]) -> dict[str, Any]:
    key, revision = move.get("id"), move.get("revision")
    if not isinstance(key, str) or not key.strip() or type(revision) is not int:
        raise ValueError("Expected the Table's move id and integer revision.")
    return {"id": key, "revision": revision}


def receive(db: Path, move: dict[str, Any]) -> int:
    """Reserve before the tap. An interrupted tap needs inspection, never a blind retry."""
    key = ticket(move)
    message = move.get("message")
    if not isinstance(message, str) or not message.startswith("Pantheon "):
        raise ValueError("Expected a Table message. Use session begin for ordinary chat.")
    if RUN_FORM.fullmatch(message.strip().removeprefix("Pantheon ")):
        raise ValueError("Manage saves separately from play.")
    receipts = db.parent / ".table"
    receipts.mkdir(parents=True, exist_ok=True)
    # A single play thread owns the directory. Never put an external id into a path.
    receipt = receipts / f"{key['revision']}.jsonl"
    if receipt.exists() and any(json.loads(line) == key for line in receipt.read_text().splitlines()):
        raise ValueError("Already received. Inspect session status or retry delivery only.")
    with receipt.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(key) + "\n")
    (receipts / "current.json").write_text(json.dumps(key), encoding="utf-8")
    db.with_name("screen.json").unlink(missing_ok=True)
    return main(["session", "--db", str(db), "tap", message])


def reply(db: Path, move: dict[str, Any]) -> dict[str, Any]:
    key = ticket(move)
    current = db.parent / ".table" / "current.json"
    if json.loads(current.read_text(encoding="utf-8")) != key:
        raise ValueError("That move does not own the current screen.")
    path = db.with_name("screen.json")
    screen = json.loads(path.read_text(encoding="utf-8"))
    if "version" not in screen or "created" not in screen:
        raise ValueError("No player screen.")
    if screen.get("in_progress") and not (screen.get("preview") or screen.get("note")):
        raise ValueError("Finish narration before delivering this move.")
    return {**key, "screen": screen}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["receive", "reply"])
    parser.add_argument("--db", type=Path, default=Path("data/pantheon.db"))
    args = parser.parse_args()
    try:
        request = json.load(sys.stdin)
        if args.step == "receive":
            sys.exit(receive(args.db, request))
        print(json.dumps(reply(args.db, request), ensure_ascii=False, separators=(",", ":")))
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
