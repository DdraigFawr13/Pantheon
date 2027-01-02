"""Check a save from ChatGPT's version of the game and make the one that `main` plays on (MF21.S7b, D-309).

`uv run python scripts/chatgpt_save.py <zip or folder> --turn 45 --other <checkout> --out data/moved/game.db`

It works on copies: the files given are never changed, and nothing is written unless every check passes.
`--other` is a checkout of `codex/chatgpt-table` with a `.venv` of its own (`uv sync` in it): that version
reads the save too, and both must come to the same character. More: docs/CHATGPT.md, "Bring a game here".
"""

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Any, NamedTuple

from pantheon.engine import rival
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import plain_skill
from pantheon.evals.scenario import known_event
from pantheon.storage.db import Database, SaveError
from pantheon.ui.cli.app import rules_for
from pantheon.ui.cli.story_notes import LONGEST, MOST
from pantheon.world.loader import World, load_world
from pantheon.world.schemas import GameData

ROOT = Path(__file__).resolve().parents[1]
SAVE, NOTES, RECEIPTS, IN_PROGRESS = "game.db", "game.story-notes.db", "receipts.sqlite", "game.turn.json"
BESIDE = ("", "-wal", "-shm")  # SQLite keeps its latest rows in the second until it tidies up.
WANTED = {IN_PROGRESS, *(name + end for name in (SAVE, NOTES, RECEIPTS) for end in BESIDE)}
# What only ChatGPT's version keeps in its state. The words are told below; the count is of no use here.
THEIRS_ALONE = {".scene_need", ".aside_count"}
READ = (
    "import json, sys; from pathlib import Path; from pantheon.storage.db import Database\n"
    "with Database.open(Path(sys.argv[1])) as db:\n"
    "    print(json.dumps({t[0]: json.loads(db.load_state(t[0]).model_dump_json()) for t in db.timelines()}))"
)


class Refused(Exception):
    """The files can't be read as what they should be."""


class Report(NamedTuple):
    problems: list[str]  # Any one of them stops the move.
    told: list[str]


def unpack(source: Path, folder: Path) -> None:
    """Copy the files that matter into an empty folder, by name, wherever they lie in the zip or folder."""
    if source.is_dir():
        found = [(p.name, p) for p in sorted(source.rglob("*")) if p.name in WANTED and p.is_file()]
        for name, path in _once(found):
            shutil.copyfile(path, folder / name)
        return
    try:
        with zipfile.ZipFile(source) as packed:
            members = [(Path(m.filename).name, m) for m in packed.infolist() if not m.is_dir()]
            for name, member in _once([(n, m) for n, m in members if n in WANTED]):
                with packed.open(member) as inside, (folder / name).open("wb") as out:
                    shutil.copyfileobj(inside, out)
    except (OSError, zipfile.BadZipFile) as exc:
        raise Refused(f"{source} can't be opened: {exc}") from exc


def _once[T](found: list[tuple[str, T]]) -> list[tuple[str, T]]:
    names = [name for name, _ in found]
    if twice := sorted({n for n in names if names.count(n) > 1}):
        raise Refused(f"more than one {', '.join(twice)}: give only the live game's folder or zip")
    if SAVE not in names:
        raise Refused(f"there is no {SAVE} in it")
    return found


def broken(path: Path) -> str:
    """What SQLite finds wrong with a file, or nothing."""
    try:
        with closing(sqlite3.connect(path)) as conn:
            said = [str(row[0]) for row in conn.execute("PRAGMA integrity_check")]
    except sqlite3.DatabaseError as exc:
        return f"{path.name} can't be read: {exc}"
    return "" if said == ["ok"] else f"{path.name} is damaged: {'; '.join(said[:3])}"


def gaps(db: Database, tid: str) -> Iterator[str]:
    """Turns or events that are missing from the row."""
    for what, table, column, first in (("turn", "turn", "turn", 1), ("event", "event", "seq", 0)):
        rows = db.conn.execute(f"SELECT {column} FROM {table} WHERE timeline_id = ? ORDER BY 1", (tid,))
        held = [int(row[0]) for row in rows]
        if held != list(range(first, first + len(held))):
            missing = sorted({*range(first, held[-1] + 1)} - {*held})
            yield f"{what} {', '.join(map(str, missing[:5]))} is missing from timeline {tid[:8]}"


def unknown(state: GameState, data: GameData) -> Iterator[str]:
    """Each skill, growth, Talent and item that the character has or may pick, and that has no rules here."""
    offers = [*state.skill_offers, state.lesson_offer, state.rare_offer]
    plain = {*data.everyday_ids(), *(p.skill.id for p in data.peoples), *(s.id for s in data.specialities)}
    rare = {r.id for r in data.rare_skills.skills} if data.rare_skills else set()
    for held, ids in (("has", list(state.skills)), ("may pick", [i for offer in offers for i in offer])):
        for skill in dict.fromkeys(ids):
            if skill not in plain | rare and plain_skill(state, data, skill) is None:
                yield f"the character {held} the skill {skill}, which has no rules here"
    ways = {w.id for w in data.skill_growth.rows} if data.skill_growth else set()
    grown = {way: skill for skill, g in state.skill_growth.items() for way in [*g.ways, g.rewritten] if way}
    if state.growth_offer is not None and not state.growth_offer.ask:
        grown |= dict.fromkeys(state.growth_offer.options, state.growth_offer.skill)
    for way, skill in grown.items():
        if way.partition(":")[0] not in ways:
            yield f"{skill} has grown, or may grow, by {way}, which has no rules here"
    for talent in [*(t.id for t in state.talents), *state.talent_offers]:
        if data.talent_of(talent) is None:
            yield f"the character has or may pick the Talent {talent}, which has no rules here"
    for item in state.inventory:
        if data.item_of(item) is None:
            yield f"the character carries {item}, which has no rules here"


def differences(theirs: Any, ours: Any, at: str = "") -> Iterator[str]:
    """Where the two versions come to something else. What only `main` keeps is new and no difference."""
    if at in THEIRS_ALONE:
        return
    if isinstance(theirs, dict) and isinstance(ours, dict):
        for key, value in theirs.items():
            yield from differences(value, ours.get(key, "nothing"), f"{at}.{key}")
    elif isinstance(theirs, list) and isinstance(ours, list) and len(theirs) == len(ours):
        for n, (one, other) in enumerate(zip(theirs, ours, strict=True)):
            yield from differences(one, other, f"{at}[{n}]")
    elif theirs != ours:
        yield f"{at.lstrip('.')}: {str(theirs)[:80]} there, {str(ours)[:80]} here"


def read_by(other: Path, save: Path) -> dict[str, Any]:
    """Every timeline's state, as the version in `other` reads it."""
    places = (other / ".venv/bin/python", other / ".venv/Scripts/python.exe")
    python = next((p for p in places if p.exists()), None)
    if python is None:
        raise Refused(f"{other} has no .venv: run `uv sync` in it first")
    done = subprocess.run(
        [str(python), "-c", READ, str(save)],
        cwd=other,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if done.returncode:
        raise Refused(f"the version in {other} can't read the save: {done.stderr.strip()[-300:]}")
    found: dict[str, Any] = json.loads(done.stdout)
    return found


def add_notes(db: Database, path: Path) -> Report:
    """The player's notes, oldest first. This game follows each until it is stopped, but only `MOST` at once:
    of more than that, the oldest come along stopped."""
    with closing(sqlite3.connect(path)) as conn:
        rows = conn.execute("SELECT timeline, turn, body FROM feedback ORDER BY turn, rowid").fetchall()
    known = {t[0] for t in db.timelines()}
    problems = [f"a story note of turn {n} is for another game" for tid, n, _ in rows if tid not in known]
    for tid, turn, body in rows:
        if tid not in known:
            continue
        if not 0 < len(body) <= LONGEST or turn > db.last_turn(tid):
            problems.append(f"a story note of turn {turn} can't be one of this game")
            continue
        db.add_story_note(tid, turn, body)
    stopped = 0
    for tid in known:
        for note in db.story_notes(tid)[:-MOST]:
            stopped += db.follow_story_note(tid, note.n, False)
    told = [f"{len(rows)} story notes came along, and the narrator follows them until they are stopped"]
    if stopped:
        told.append(f"the oldest {stopped} of them are stopped, since {MOST} can be followed at once")
    return Report(problems, told)


def check_story(db: Database, world: World, theirs: dict[str, Any] | None, turn: int | None) -> Report:
    assert world.data is not None
    problems: list[str] = []
    told: list[str] = []
    live = db.latest_timeline()
    if live is None:
        raise Refused("the save holds no game")
    if turn is not None and db.last_turn(live) != turn:
        problems.append(f"the last turn is {db.last_turn(live)}, not {turn}")
    for tid, _, _ in db.timelines():
        problems += gaps(db, tid)
        events = db.events(tid, every=True)
        if new := sorted({e["type"] for e in events if not known_event(e["type"])}):
            problems += [f"the event {kind} is not known here, so the save can't be opened" for kind in new]
            continue
        try:
            state = db.load_state(tid)
        except SaveError as exc:
            problems.append(str(exc))
            continue
        problems += unknown(state, world.data)
        if theirs is not None:
            sim = Simulation(state, RngStreams.from_seed(0), rules_for(world), 0)
            rival.settle(sim)  # As the next turn does: this game writes the rival's two affinities down.
            ours = json.loads(sim.state.model_dump_json())
            problems += [f"not the same as there: {d}" for d in differences(theirs.get(tid), ours)]
        if tid == live:
            where = " in the middle of a fight" if state.fight is not None else ""
            told.append(f"{state.name}, Level {state.level}, after turn {db.last_turn(tid)}{where}")
            needs = [e["payload"]["scene_need"] for e in events if "scene_need" in e["payload"]]
            if needs and needs[-1]:
                told.append(f"for the narrator's first scene, and not for the player: {needs[-1]}")
    return Report(problems, told)


def check(source: Path, out: Path, other: Path | None = None, turn: int | None = None) -> Report:
    """Check the files and, if nothing is wrong, write the save with its notes to `out`."""
    if out.exists():
        raise Refused(f"{out} is there already, and it is never replaced")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        folder = Path(scratch)
        unpack(source, folder)
        problems = [b for n in (SAVE, NOTES, RECEIPTS) if (folder / n).exists() and (b := broken(folder / n))]
        if problems:
            return Report(problems, [])
        told = []
        if (folder / IN_PROGRESS).exists():
            problems.append("a turn is in progress: finish it in ChatGPT, then ask for the files again")
        if not (folder / RECEIPTS).exists():
            told.append(f"no {RECEIPTS} came along, so it can't be told whether a move was cut off")
        else:
            with closing(sqlite3.connect(folder / RECEIPTS)) as conn:
                (cut,) = conn.execute("SELECT COUNT(*) FROM move WHERE status IS NULL").fetchone()
            if cut:
                problems.append("a move was cut off and nobody has looked at it: settle it in ChatGPT first")
        theirs = None
        if other is not None:
            (folder / "there").mkdir()
            for end in BESIDE:
                if (folder / (SAVE + end)).exists():
                    shutil.copyfile(folder / (SAVE + end), folder / "there" / (SAVE + end))
            theirs = read_by(other.resolve(), folder / "there" / SAVE)
        else:
            told.append("not compared with ChatGPT's version: give its checkout with --other")
        with closing(Database.open(folder / SAVE)) as db:
            story = check_story(db, load_world(ROOT / "world"), theirs, turn)
            if (folder / NOTES).exists():
                notes = add_notes(db, folder / NOTES)
            else:
                notes = Report([], [f"no {NOTES} came along: ask whether any story notes were written"])
            report = Report(problems + story.problems + notes.problems, story.told + notes.told + told)
            if not report.problems:
                out.parent.mkdir(parents=True, exist_ok=True)
                with closing(sqlite3.connect(out)) as conn:
                    db.conn.backup(conn)
        return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a save from ChatGPT's version, and bring it here.")
    parser.add_argument("source", type=Path, help="the zip or folder that ChatGPT gave")
    parser.add_argument("--out", type=Path, required=True, help="where the checked save goes; never replaced")
    parser.add_argument("--other", type=Path, help="a checkout of ChatGPT's version, to compare with")
    parser.add_argument("--turn", type=int, help="the last turn's number, as ChatGPT told it")
    args = parser.parse_args(argv)
    try:
        report = check(args.source, args.out, args.other, args.turn)
    except (Refused, SaveError, sqlite3.Error) as exc:
        print(f"Nothing was written: {exc}.")
        return 1
    for line in report.told:
        print(f"{line[0].upper()}{line[1:].rstrip('.')}.")
    for line in report.problems:
        print(f"STOP: {line}.")
    print("Nothing was written." if report.problems else f"All checks passed. The save is {args.out}.")
    return int(bool(report.problems))


if __name__ == "__main__":
    sys.exit(main())
