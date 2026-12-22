"""`pantheon eval`: grade the played scenarios, or any save, by the narrator's rules (OPS-06, D-162)."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

from rich.console import Console

from pantheon.config import ROOT, load_config
from pantheon.evals import grade
from pantheon.evals.grade import ANY_SAVE, NAMES, PASS, Played
from pantheon.evals.scenario import Scenario, ScenarioError, load_suite, read_answers
from pantheon.memory.scenes import hidden_lines
from pantheon.storage.db import Database, SaveError
from pantheon.ui import chronicle
from pantheon.world.loader import World, load_world

_LIMITS = (
    "One play of a scene is one sample. E1 catches only a whole hidden line copied word for word, not part "
    "of one or a paraphrase."
)


def add_parser(sub: Any) -> None:
    parser = sub.add_parser("eval", help="check the narrator's rules over the played scenarios, or one save")
    parser.add_argument("--suite", help="the scenario folder (default: evals)")
    parser.add_argument("--db", help="grade this save instead, on the rules any save can show")
    parser.add_argument("--timeline", help="with --db, the start of a timeline's id (default: the latest)")
    parser.add_argument("--config", help="config file (default: config.toml)")
    parser.add_argument("--out", help="also write the table and every transcript here, as Markdown")


def run(args: argparse.Namespace, console: Console) -> int:
    config = load_config(Path(args.config) if args.config else None)
    if args.db is None and args.timeline:
        console.print("[red]--timeline needs --db.[/red]")
        return 1
    try:
        suite = () if args.db else load_suite(Path(args.suite) if args.suite else ROOT / "evals")
    except ScenarioError as exc:
        console.print(str(exc), style="red", markup=False)
        return 1
    if not args.db and not suite:
        console.print("There are no scenarios to grade. `pantheon eval --db <save>` grades one save.")
        return 1
    world = load_world(config.world_dir)
    transcripts: list[str] | None = [] if args.out else None
    if args.db:
        plays = [_read(Path(args.db), world, transcripts, prefix=args.timeline)]
        rows = grade.grade(plays, world, ANY_SAVE)
    else:
        saves = [(s, config.data_dir / "eval" / s.id / "pantheon.db") for s in suite]
        plays = [
            _read(path, world, transcripts, s) if path.exists() else Played((), (), (), s)
            for s, path in saves
        ]
        rows = grade.grade(plays, world, NAMES)
    unfinished = [
        f"{p.scenario.id} ({len(p.turns)} of {p.scenario.turns} turns)"
        for p in plays
        if p.scenario and not p.finished
    ]
    report = (f"Not finished: {', '.join(unfinished)}\n\n" if unfinished else "") + grade.table(rows)
    print(report)  # Plain, so a long row is not wrapped to the terminal's width.
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            "\n\n".join(["# Rule checks", report, _LIMITS, *(transcripts or [])]), encoding="utf-8"
        )
        console.print(f"Wrote {args.out}.", markup=False)
    return 0 if not unfinished and all(r.status == PASS for r in rows) else 1


def _read(
    path: Path,
    world: World,
    transcripts: list[str] | None,
    scenario: Scenario | None = None,
    prefix: str | None = None,
) -> Played:
    """One save, with the judge's answers beside it, and its transcript when a report is asked for."""
    if not path.exists():  # Opening it would create an empty save.
        raise SaveError(f"There is no save at {path}.")
    with Database.open(path) as db:
        tid = db.find_timeline(prefix) if prefix else db.latest_timeline()
        if tid is None:
            raise SaveError(f"{path} holds no timeline.")
        if transcripts is not None:
            transcripts.append(_transcript(db, world, tid, scenario))
        return grade.read(db, tid, scenario, read_answers(path.parent / "judge.json") if scenario else None)


def _transcript(db: Database, world: World, tid: str, scenario: Scenario | None) -> str:
    """The chronicle one heading level down, without any hidden line: the owner reads it (WLD-04)."""
    text = chronicle.render_markdown(chronicle.build(db, world, tid))
    for line in hidden_lines(world, db.load_state(tid).released):
        text = text.replace(line, "[hidden line removed]")
    text = re.sub(r"^#", "##", text, flags=re.M)
    return f"Scene: {scenario.id}. {scenario.about}\n\n{text}" if scenario else text
