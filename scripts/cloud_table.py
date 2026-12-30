"""Single-player Cloud preview. Expose the Table, public screen and cleaned chapters."""

import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from pantheon.storage.db import Database
from pantheon.ui import novel

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/cloud"
SCREEN = DATA / "screen.json"
LOCK = threading.Lock()


def session(*steps: str) -> int:
    with (DATA / "latest.txt").open("w") as brief:
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / ".venv/bin/pantheon"),
                "session",
                "--db",
                str(DATA / "game.db"),
                *steps,
            ],
            cwd=ROOT,
            stdout=brief,
            stderr=subprocess.STDOUT,
        ).returncode


def submit(request_id: str, version: str | int, text: str) -> int:
    """Under LOCK, reserve once before tap. An interrupted tap must be inspected privately."""
    if not isinstance(request_id, str) or not re.fullmatch(r"[a-f0-9]{32}", request_id):
        raise ValueError("Invalid move ID")
    if not isinstance(version, str) and not (type(version) is int and version == 0):
        raise ValueError("Invalid screen version")
    digest = hashlib.sha256(json.dumps([version, text]).encode()).hexdigest()
    with closing(sqlite3.connect(DATA / "receipts.sqlite")) as receipts:
        receipts.execute("CREATE TABLE IF NOT EXISTS move (id TEXT PRIMARY KEY, digest TEXT, status INTEGER)")
        old = receipts.execute("SELECT digest, status FROM move WHERE id=?", (request_id,)).fetchone()
        if old:
            return (old[1] or 503) if old[0] == digest else 409
        if receipts.execute("SELECT 1 FROM move WHERE status IS NULL LIMIT 1").fetchone():
            return 503
        state = json.loads(SCREEN.read_bytes())
        if version != state["version"] or (
            state["in_progress"] and not state.get("preview") and not state.get("note")
        ):
            return 409
        with receipts:
            receipts.execute("INSERT INTO move VALUES (?, ?, NULL)", (request_id, digest))
        try:
            error = session("tap", text)
            after = json.loads(SCREEN.read_bytes())
        except (OSError, ValueError):
            return 503
        status = 422 if error and after == state else 200
        with receipts:
            receipts.execute("UPDATE move SET status=? WHERE id=?", (status, request_id))
        return status


def interrupted() -> str | None:
    path = DATA / "receipts.sqlite"
    if not path.exists():
        return None
    with closing(sqlite3.connect(path)) as receipts:
        row = receipts.execute("SELECT id FROM move WHERE status IS NULL LIMIT 1").fetchone()
        return row[0] if row else None


def reconcile(request_id: str, outcome: str) -> None:
    """Offline only. Confirm the inspected outcome without executing another tap."""
    if outcome not in ("applied", "refused") or interrupted() != request_id:
        raise ValueError("Inspect the interrupted move first.")
    with closing(sqlite3.connect(DATA / "receipts.sqlite")) as receipts, receipts:
        receipts.execute(
            "UPDATE move SET status=? WHERE id=? AND status IS NULL",
            (200 if outcome == "applied" else 422, request_id),
        )


def chapters(version: str) -> dict[str, Any] | None:
    """Read only the settled story on this screen. A stale tab cannot select another run."""
    original = SCREEN.read_bytes()
    screen = json.loads(original)
    if not version or screen["version"] != version or screen.get("in_progress") or interrupted():
        return None
    uri = (DATA / "game.db").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")
        db = Database(conn)
        tid = db.latest_timeline()
        if not tid or tid[:8] != screen.get("timeline"):
            return None
        rows = db.recent_turn_rows(tid, 1)
        turn = rows[-1][0] if rows else db.last_turn(tid)
        if turn != screen.get("turn") or not version.startswith(f"{tid[:8]}:{db.count_events(tid)}:"):
            return None
        book = novel.build(db, tid)
    if SCREEN.read_bytes() != original:
        return None
    return {
        "markdown": novel.render(book),
        "chapters": [{"date": c.date, "words": c.words, "paragraphs": c.paragraphs} for c in book.chapters],
    }


class Table(BaseHTTPRequestHandler):
    def send(
        self, body: bytes, mime: str = "application/json", code: int = 200, *, etag: str | None = None
    ) -> None:
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        if etag:
            self.send_header("ETag", etag)
        if code != 304:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.split("?")[0] == "/":
            page = (ROOT / "docs/play/pantheon-table.html").read_text()
            adapter = (ROOT / "scripts/cloud_table.js").read_text()
            self.send(
                page.replace(
                    "<title>",
                    '<meta name="viewport" content="width=device-width, initial-scale=1"><title>',
                    1,
                )
                .replace("<script>", "<script>" + adapter + "</script><script>", 1)
                .encode(),
                "text/html",
            )
        elif self.path == "/screen":
            with LOCK:
                body = SCREEN.read_bytes()
                if interrupted():
                    screen = json.loads(body)
                    screen["check_move"] = True
                    body = json.dumps(screen).encode()
            # Corrections and receipt recovery can change the display within one move version.
            tag = '"' + hashlib.sha256(body).hexdigest() + '"'
            if self.headers.get("If-None-Match") == tag:
                self.send(b"", code=304, etag=tag)
            else:
                self.send(body, etag=tag)
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if self.path not in ("/move", "/chapters") or self.headers.get("X-Table") != "play":
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError
            move = json.loads(self.rfile.read(size))
            if self.path == "/chapters":
                if (
                    not isinstance(move, dict)
                    or set(move) != {"version"}
                    or not isinstance(move["version"], str)
                ):
                    raise ValueError
                try:
                    with LOCK:
                        book = chapters(move["version"])
                except (OSError, sqlite3.Error):
                    self.send(b"{}", code=503)
                    return
                self.send(json.dumps(book).encode(), code=200 if book else 409)
                return
            text = move["text"]
            if not isinstance(text, str) or not text.startswith("Pantheon ") or "\0" in text:
                raise ValueError
            if "run:" in text.partition(":")[0] + ":":
                raise ValueError
            with LOCK:
                code = submit(move["id"], move["version"], text)
            self.send(json.dumps({"id": move["id"]}).encode(), code=code)
        except (ValueError, KeyError, TypeError):
            self.send_error(400)


if __name__ == "__main__":
    if sys.argv[1:] == ["inspect"]:
        print(interrupted() or "No interrupted move.")
        sys.exit()
    if len(sys.argv) == 4 and sys.argv[1] == "reconcile":
        reconcile(sys.argv[2], sys.argv[3])
        sys.exit()
    if len(sys.argv) > 1:
        sys.exit("Use inspect or reconcile ID applied|refused")
    DATA.mkdir(parents=True, exist_ok=True)
    if not SCREEN.exists() and session("screen", str(SCREEN)):
        sys.exit("Could not prepare the screen.")
    ThreadingHTTPServer(("0.0.0.0", 3000), Table).serve_forever()
