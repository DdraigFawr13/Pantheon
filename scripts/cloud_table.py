"""The Cloud page: one run's Table page for a narrator that can't reach claude.ai (MF21.S2, D-274, D-309).

`uv run python scripts/cloud_table.py` serves `data/cloud/game.db` on port 3000; `inspect` and
`reconcile ID applied|refused` settle a move that was cut off. How a narrator plays on it: docs/CHATGPT.md.
It gives out the page, its screen and the told story; never the save, the brief or another file.
"""

import contextlib
import hashlib
import hmac
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
from collections.abc import Iterable
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, NamedTuple

from pantheon.storage.db import Database
from pantheon.ui import novel
from pantheon.ui.cli.tap import ANSWER

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "cloud"
SCREEN = DATA / "screen.json"
LOCK = threading.Lock()
PORT = 3000
SAVED, ANSWERED, MOVED_ON, REFUSED, NOT_TOLD, HELD = 200, 202, 409, 422, 423, 503
RUN_PANTHEON = "import sys; from pantheon.ui.cli.app import main; sys.exit(main())"


class Reply(NamedTuple):
    """What became of a move. `told` says that the page's own note holds the reason of a refusal."""

    status: int
    told: bool = False


def session(*steps: str) -> int:
    """One `pantheon session` step; its words are the narrator's, in `latest.txt`."""
    with (DATA / "latest.txt").open("w", encoding="utf-8") as brief:
        return subprocess.run(
            [sys.executable, "-c", RUN_PANTHEON, "session", "--db", str(DATA / "game.db"), *steps],
            cwd=ROOT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            stdout=brief,
            stderr=subprocess.STDOUT,
        ).returncode


def held_state() -> str:
    """A digest of all that a tap can save: the rows of the save, and the turn in progress."""
    found = hashlib.sha256()
    if (DATA / "game.db").exists():
        with closing(sqlite3.connect((DATA / "game.db").as_uri() + "?mode=ro", uri=True)) as conn:
            for line in conn.iterdump():
                found.update(line.encode())
    with contextlib.suppress(FileNotFoundError):
        found.update(b"turn" + (DATA / "game.turn.json").read_bytes())
    return found.hexdigest()


def submit(request_id: str, version: str | int, text: str) -> Reply:
    """Play a move once, under LOCK. Its receipt is written before the tap and settled after it, so a move
    that was cut off in between is held until somebody has looked at it (D-305)."""
    if not isinstance(request_id, str) or not re.fullmatch(r"[a-f0-9]{32}", request_id):
        raise ValueError("Not a move's id.")
    if not isinstance(version, str) and not (type(version) is int and version == 0):
        raise ValueError("Not a screen's version.")
    digest = hashlib.sha256(json.dumps([version, text]).encode()).hexdigest()
    with closing(sqlite3.connect(DATA / "receipts.sqlite")) as receipts:
        receipts.execute("CREATE TABLE IF NOT EXISTS move (id TEXT PRIMARY KEY, digest TEXT, status INTEGER)")
        old = receipts.execute("SELECT digest, status FROM move WHERE id=?", (request_id,)).fetchone()
        if old:
            return Reply((old[1] or HELD) if old[0] == digest else MOVED_ON)
        if interrupted():
            return Reply(HELD)
        before, saved = SCREEN.read_bytes(), held_state()
        shown = json.loads(before)
        if version != shown["version"]:
            return Reply(MOVED_ON)
        if shown["in_progress"] and not shown.get("preview") and not shown.get("note"):
            return Reply(NOT_TOLD)
        with receipts:
            receipts.execute("INSERT INTO move VALUES (?, ?, NULL)", (request_id, digest))
        try:
            reply = tap(text, before, saved)
        except (OSError, ValueError, sqlite3.Error):
            return Reply(HELD)
        if reply.status != HELD:
            with receipts:
                receipts.execute("UPDATE move SET status=? WHERE id=?", (reply.status, request_id))
        return reply


def tap(text: str, before: bytes, saved: str) -> Reply:
    brief = DATA / "latest.txt"
    told = brief.read_text(encoding="utf-8") if brief.exists() else ""
    code = session("tap", text)
    changed, redrawn = held_state() != saved, SCREEN.read_bytes() != before
    if code == ANSWER:  # It answers what the narrator asked within a turn, so that turn's brief stays too.
        words = text.partition(":")[2].strip()
        brief.write_text(f"{told}\nThe player answers: {words}\n", encoding="utf-8")
        return Reply(ANSWERED)
    if changed and not redrawn:  # The page still shows the old screen, so the same tap would be played twice.
        return Reply(HELD)
    return Reply(SAVED) if changed or not code else Reply(REFUSED, told=redrawn)


def interrupted() -> str | None:
    """The move that was cut off, if one was."""
    path = DATA / "receipts.sqlite"
    if not path.exists():
        return None
    with closing(sqlite3.connect(path)) as receipts:
        row = receipts.execute("SELECT id FROM move WHERE status IS NULL LIMIT 1").fetchone()
        return row[0] if row else None


def reconcile(request_id: str, outcome: str) -> None:
    """Record what somebody found out about a move that was cut off. It plays nothing, but the page's screen
    is written anew first, since the move may have saved something that the page never showed."""
    if outcome not in ("applied", "refused") or interrupted() != request_id:
        raise ValueError("Inspect the move that was cut off first.")
    brief = DATA / "latest.txt"
    told = brief.read_bytes() if brief.exists() else b""
    failed = session("screen", str(SCREEN))
    if told:
        brief.write_bytes(told)
    if failed:
        raise OSError("The page's screen could not be written, so the move is still held.")
    with closing(sqlite3.connect(DATA / "receipts.sqlite")) as receipts, receipts:
        receipts.execute(
            "UPDATE move SET status=? WHERE id=? AND status IS NULL",
            (SAVED if outcome == "applied" else REFUSED, request_id),
        )


def chapters(version: str) -> dict[str, Any] | None:
    """The told story of the screen on the page (D-279), or None when it has moved on or a move is open."""
    original = SCREEN.read_bytes()
    screen = json.loads(original)
    if not version or screen["version"] != version or screen.get("in_progress") or interrupted():
        return None
    with closing(sqlite3.connect((DATA / "game.db").as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")  # One moment of the save for every read below.
        db = Database(conn)
        tid = db.latest_timeline()
        if not tid or tid[:8] != screen.get("timeline"):
            return None
        rows = db.recent_turn_rows(tid, 1)
        turn = rows[-1][0] if rows else db.last_turn(tid)
        if turn != screen.get("turn") or not version.startswith(f"{tid[:8]}:{db.count_events(tid)}:"):
            return None
        book = novel.build(db, tid)
    return {
        "markdown": novel.render(book),
        "chapters": [{"date": c.date, "words": c.words, "paragraphs": c.paragraphs} for c in book.chapters],
    }


# Who may open it (F6) --------------------------------------------------------------------------------------


def secret() -> str:
    return os.environ.get("PANTHEON_TABLE_SECRET", "")


def address() -> tuple[str, int]:
    """This machine alone may ask, unless a secret is set that every request must then carry."""
    if not secret():
        return "127.0.0.1", PORT
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,}", secret()):
        sys.exit("PANTHEON_TABLE_SECRET needs 16 or more letters, digits, - or _.")
    return "0.0.0.0", PORT


def known_host(name: str) -> bool:
    """Whether the address in the browser is ours: another site's name may lead to this machine too."""
    ours: Iterable[str] = ("localhost", "127.0.0.1", "[::1]")
    if secret():
        ours = (*ours, *os.environ.get("PANTHEON_TABLE_HOST", "").lower().split())
    return re.sub(r":\d+$", "", name.strip().lower()) in ours


class Table(BaseHTTPRequestHandler):
    def send(self, body: bytes, code: int = 200, mime: str = "application/json", etag: str = "") -> None:
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        if etag:
            self.send_header("ETag", etag)
        if code != 304:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def say(self, code: int, **fields: Any) -> None:
        self.send(json.dumps(fields).encode(), code)

    def turned_away(self, private: bool) -> bool:
        """Answer a request from elsewhere. The bare page holds nothing of the game, so it needs no secret: it
        reads the secret from its own link and sends it with every request."""
        if not known_host(self.headers.get("Host", "")):
            self.say(403, error="This address is not in PANTHEON_TABLE_HOST.")
            return True
        key = self.headers.get("X-Table-Key", "")
        if private and secret() and not hmac.compare_digest(key.encode(), secret().encode()):
            self.say(401, error="Open the page with its private link.")
            return True
        return False

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if self.turned_away(private=path != "/"):
            return
        if path == "/":
            self.send(page().encode(), mime="text/html")
        elif path == "/screen":
            with LOCK:
                body = SCREEN.read_bytes()
                if interrupted():
                    body = json.dumps(json.loads(body) | {"check_move": True}).encode()
            # A note that is put right, or a move that is settled, changes the page within one version.
            tag = f'"{hashlib.sha256(body).hexdigest()}"'
            if self.headers.get("If-None-Match") == tag:
                self.send(b"", 304, etag=tag)
            else:
                self.send(body, etag=tag)
        else:
            self.say(404)

    def do_POST(self) -> None:
        if self.turned_away(private=True):
            return
        if self.path not in ("/move", "/chapters") or self.headers.get("X-Table") != "play":
            self.say(403)  # Another site's form can't set the header.
            return
        try:
            asked = self.asked()
            with LOCK:
                if self.path == "/chapters":
                    book = chapters(asked["version"])
                    self.send(json.dumps(book).encode(), 200 if book else MOVED_ON)
                else:
                    done = submit(asked["id"], asked["version"], asked["text"])
                    self.say(done.status, id=asked["id"], told=done.told)
        except (ValueError, KeyError, TypeError):
            self.say(400)
        except (OSError, sqlite3.Error):
            self.say(HELD)

    def asked(self) -> dict[str, Any]:
        """The request's fields, once they are what the page sends."""
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 16384:
            self.close_connection = True
            raise ValueError("Too long, or empty.")
        fields = json.loads(self.rfile.read(size))
        wanted = {"version"} if self.path == "/chapters" else {"id", "version", "text"}
        if not isinstance(fields, dict) or set(fields) != wanted:
            raise ValueError("Not what the page sends.")
        if self.path == "/chapters":
            if not isinstance(fields["version"], str):
                raise ValueError("Not a screen's version.")
            return fields
        text = fields["text"]
        if not isinstance(text, str) or not text.startswith("Pantheon ") or "\0" in text:
            raise ValueError("Not a message of the page.")
        if re.match(r"Pantheon [a-z ]*\brun:", text):  # There is one run here.
            raise ValueError("Saves are not managed from this page.")
        return fields


def page() -> str:
    """The Table page itself, with the adapter that stands in for claude.ai put before its script."""
    html = (ROOT / "docs" / "play" / "pantheon-table.html").read_text(encoding="utf-8")
    adapter = (ROOT / "scripts" / "cloud_table.js").read_text(encoding="utf-8")
    sized = '<meta name="viewport" content="width=device-width, initial-scale=1"><title>'
    return html.replace("<title>", sized, 1).replace("<script>", f"<script>{adapter}</script><script>", 1)


def main(args: list[str]) -> None:
    if args == ["inspect"]:
        print(interrupted() or "No move was cut off.")
        return
    if len(args) == 3 and args[0] == "reconcile":
        reconcile(args[1], args[2])
        return
    if args:
        sys.exit("Use `inspect` or `reconcile ID applied|refused`.")
    where = address()
    DATA.mkdir(parents=True, exist_ok=True)
    if not SCREEN.exists() and session("screen", str(SCREEN)):
        sys.exit("The page's screen could not be written.")
    ThreadingHTTPServer(where, Table).serve_forever()


if __name__ == "__main__":
    main(sys.argv[1:])
