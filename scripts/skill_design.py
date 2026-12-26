"""Design an affinity's skills from one file (docs/specs/skill-design.md has the steps).

    uv run python scripts/skill_design.py brief sand --near stone,wind     # everything to read, in one go
    uv run python scripts/skill_design.py new sand                         # a design file to fill in
    uv run python scripts/skill_design.py check docs/specs/designs/sand.yaml
    uv run python scripts/skill_design.py rows docs/specs/designs/sand.yaml > /tmp/sand.yaml  # the fight test
    uv run python scripts/skill_design.py fight docs/specs/designs/sand.yaml --out /tmp/sand   # its paths
    uv run python scripts/skill_design.py write docs/specs/designs/sand.yaml --out /tmp/sand

`write` checks first, then makes the form's round, the spec, the reader's card and a phone picture.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import yaml
from designing import page
from designing.brief import brief, plain, reader, says
from designing.check import check
from designing.draft import ROOT, load, rows

from pantheon.world.loader import load_world
from pantheon.world.schemas import GameData

DESIGNS = ROOT / "docs/specs/designs"
INBOX = ROOT / ".claude/skills/planning-interview/assets/inbox.html"
FORM_CHECK = ROOT / ".claude/hooks/guards/forms/form-check.mjs"


def world() -> GameData:
    data = load_world(ROOT / "world").data
    assert data is not None, "the world does not load"
    return data


def _new(affinity: str) -> int:
    file = DESIGNS / f"{affinity}.yaml"
    if file.exists():
        print(f"{file} is there already")
        return 1
    file.parent.mkdir(parents=True, exist_ok=True)
    blank = (Path(__file__).parent / "designing/blank.yaml").read_text(encoding="utf-8")
    file.write_text(blank.replace("ID", affinity).replace("NAME", affinity.capitalize()), encoding="utf-8")
    print(file)
    return 0


def _check(file: Path) -> int:
    found = check(load(file), world())
    wrong = [line for line in found if line.startswith("ERROR")]
    print("\n".join([*found, f"{len(wrong)} errors, {len(found) - len(wrong)} to look at"]))
    return bool(wrong)


def _write(file: Path, out: Path, shots: bool) -> int:
    if _check(file):
        return 1
    design, data = load(file), world()
    state = reader()
    today = {s.id: plain(says(state, data, s)) for s in data.skills}
    out.mkdir(parents=True, exist_ok=True)
    form = out / f"{design['round']}.json"
    form.write_text(json.dumps(page.form(design, today), ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "reader.md").write_text(page.reader(design), encoding="utf-8")
    (ROOT / f"docs/specs/affinity-{design['id']}.md").write_text(page.spec(design), encoding="utf-8")
    print(f"{form}\n{out / 'reader.md'}\ndocs/specs/affinity-{design['id']}.md", flush=True)
    runs = [["node", str(FORM_CHECK), str(form)]]
    if shots:
        runs.append(
            [
                "node",
                str(Path(__file__).parent / "designing/shots.cjs"),
                str(form),
                str(INBOX),
                str(out / "phone.png"),
            ]
        )
    return max(subprocess.run(run).returncode for run in runs)


def _fight(file: Path, out: Path, runs: int) -> int:
    os.environ.setdefault("BALANCE_LEVEL", "1")  # As the reports are run (`balance_kits.LEVEL`).
    from designing import fight  # It loads every kit, which the other commands don't need.

    made = fight.paths_file(file, out)
    lab = subprocess.Popen(
        fight.lab_command(made), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    print(fight.fight(file, out, fight.near_of(load(file), world()), runs, jobs=4), flush=True)
    print(lab.communicate()[0])
    return lab.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    todo = parser.add_subparsers(dest="todo", required=True)
    one = todo.add_parser("brief")
    one.add_argument("affinity")
    one.add_argument("--near", default="", help="the affinities it must stay apart from, by id")
    todo.add_parser("new").add_argument("affinity")
    todo.add_parser("check").add_argument("file", type=Path)
    todo.add_parser("rows").add_argument("file", type=Path)
    make = todo.add_parser("write")
    make.add_argument("file", type=Path)
    make.add_argument("--out", type=Path, required=True)
    make.add_argument("--no-shots", action="store_true", help="skip the picture of the form")
    test = todo.add_parser("fight")
    test.add_argument("file", type=Path)
    test.add_argument("--out", type=Path, required=True)
    test.add_argument("--runs", type=int, default=200, help="fights of each kind")
    args = parser.parse_args(argv)
    if args.todo == "brief":
        near = [a for a in args.near.split(",") if a]
        print(brief(world(), args.affinity, args.affinity.capitalize(), near))
        return 0
    if args.todo == "new":
        return _new(args.affinity)
    if args.todo == "rows":
        print(yaml.safe_dump(rows(load(args.file)), sort_keys=False, allow_unicode=True, width=1000), end="")
        return 0
    if args.todo == "check":
        return _check(args.file)
    if args.todo == "fight":
        return _fight(args.file, args.out, args.runs)
    return _write(args.file, args.out, not args.no_shots)


if __name__ == "__main__":
    sys.exit(main())
