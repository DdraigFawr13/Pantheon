"""`session tap "<message>"`: play a message from the Table page, whole, in one process (MF17.S1, D-252).

The page's buttons send a comment such as `Pantheon move: 2. Climb the stair; run: main`. This reads it, runs
the session steps it stands for, one after another, and writes the page's data once at the end. A refusal goes
on the page as a note, so its buttons unlock whatever happens.
"""

import argparse
import re
import shutil
import subprocess
from pathlib import Path

from rich.console import Console
from rich.markup import escape

from pantheon.config import Config
from pantheon.storage.db import Database
from pantheon.ui.cli import story_notes
from pantheon.ui.cli.session import ORDER_WORDS, ChoicesDue, Session, SessionError, add_parser, dispatch
from pantheon.world.loader import World

RUN_NAME = r"[A-Za-z0-9][A-Za-z0-9-]{0,31}"
FOR_RUN = re.compile(rf"; run: ({RUN_NAME})$")
FROM_TURN = re.compile(r"; turn: (\d+)$")
ORDER = re.compile(rf"; companion: ({'|'.join(ORDER_WORDS)})$")
ONE_WORD = "point|skill|ready|talent|swap|evolution_pick|skill_evolution|evolution_stat"
SMALL = rf"(?:(?:{ONE_WORD}) \w+|growth \w+(?::\w+)?|talent_growth \w+:[12]|paths \w+ \w+)"
ALONG = re.compile(rf"; with: ({SMALL}(?:, {SMALL})*)$")
TRAIT = re.compile(r"; ally trait: (on|off)$")
TALENT = re.compile(r"; talent: (\w+(?::\w+)*(?: \w+(?::\w+)*)*)$")
RUN_FORM = re.compile(rf"(new run|run|delete run|bring back run): ({RUN_NAME})")
STORY_NOTE = re.compile(r'feedback: (\w+) (".*")', re.S)
STORY_SWITCH = re.compile(r"story note: (stop|follow) (\d+) of (\w+)")
OPTION = re.compile(r"(\d+)\. (.+)", re.S)
REMAKE = re.compile(r"(\d+) of (\S+?)(?:; talents (\d+))?(?:; choose (.+))?")
CREATE_KEYS = (
    *("quick", "name", "age", "people", "people_stat", "affinity", "origin", "stats", "flaw", "debt"),
    *("ruleset", "fate", "rite", "second", "permadeath", "violence", "past"),
)
FIELD = re.compile(rf"({'|'.join(CREATE_KEYS)})=(.*)", re.S)

LOST = "That did not go through. Look at what the page shows now, and try again."
STILL_AT_IT = "The narrator is still on your last move. Give it a moment."
CHOOSE_FIRST = "Answer what waits below first."
ANSWER = 3  # The step's exit code when the message is the narrator's to read, so nothing was played (D-274).

Steps = list[list[str]]


class Unread(SessionError):
    """The message is the narrator's to answer, so nothing goes on the page."""

    exit_code = ANSWER


def play(message: str, db_path: Path, world: World, config: Config, console: Console) -> None:
    body = message.strip()
    if not body.startswith("Pantheon "):
        raise Unread("Not a message of the page's buttons. Play the player's words with `session begin`.")
    body = body.removeprefix("Pantheon ")
    if moved := RUN_FORM.fullmatch(body):
        move_run(moved[1], moved[2], db_path, world, config, console)
        return
    wanted = FOR_RUN.search(body)
    if wanted:
        body = body[: wanted.start()]
    sent_from = FROM_TURN.search(body)
    if sent_from:
        body = body[: sent_from.start()]
    with Database.open(db_path) as db:
        session = Session(db, db_path, world, config, console)
        loaded = loaded_run(db_path)
        if wanted:
            session.page_doc = f"game/{loaded}"
        try:
            if wanted and wanted[1].casefold() != loaded.casefold():
                raise SessionError(
                    f"Your last move was for {wanted[1]} and was not played. Open {wanted[1]} and send it "
                    "again."
                )
            session.settle_saved()
            if sent_from:
                same_turn(session, int(sent_from[1]))
            if body.startswith("feedback:"):
                keep_note(session, body, int(sent_from[1]) if sent_from else None)
                return  # Its answer is on the page already, and no step was played.
            if body.startswith("story note:"):
                switch_note(session, body)
                return
            take(session, body)
        except Unread:
            raise
        except SessionError as exc:
            refuse(session, exc)
            raise
        session.refresh_page()


def loaded_run(db_path: Path) -> str:
    """The run `scripts/saves.sh` last loaded here."""
    file = db_path.with_name(".run")
    return (file.read_text(encoding="utf-8").strip() if file.exists() else "") or "main"


def same_turn(session: Session, sent_from: int) -> None:
    """Refuse a move of a turn that is over, so one that arrives twice is played once (D-262). The page counts
    by the scene it shows. A message with no turn, from a page not yet published again, plays as before."""
    if (tid := session.db.latest_timeline()) is None:
        return
    rows = session.db.recent_turn_rows(tid, 1)
    if sent_from != (rows[-1][0] if rows else session.db.last_turn(tid)):
        raise SessionError(
            f"That was sent from turn {sent_from}, and the story has moved on, so nothing new was played. "
            "Choose from what the page shows now."
        )


def refuse(session: Session, exc: SessionError) -> None:
    """Say on the page why nothing happened. A reason that names a command is not the player's to read."""
    reason = LOST if "`" in str(exc) else str(exc)
    words = CHOOSE_FIRST if isinstance(exc, ChoicesDue) else reason
    session.console.print(f"On the page: {words}", markup=False, highlight=False)
    session.note(words)


def keep_note(session: Session, body: str, turn: int | None) -> None:
    """A story note (D-291): kept beside the story, with no turn and no step."""
    found, tid = STORY_NOTE.fullmatch(body), session.timeline()
    if found is None or turn is None or found[1] != tid[:8]:
        raise SessionError("That note was for another scene. Look at the turn, and send it again.")
    between_moves(session)
    try:
        story_notes.keep(session.db, tid, turn, found[2])
    except story_notes.NotKept as exc:
        raise SessionError(str(exc)) from exc
    session.note(f"Story note saved for turn {turn}. No turn passed.")


def switch_note(session: Session, body: str) -> None:
    """The list's button (MF21.S1c): stop a story note or follow it again, with no turn and no step."""
    found = STORY_SWITCH.fullmatch(body)
    if found is None or found[3] != session.timeline()[:8]:
        raise SessionError("That note was for another scene. Look at the list, and tap it again.")
    between_moves(session)
    on = found[1] == "follow"
    note = session.follow_story_note(int(found[2]), on)
    told = "Followed again from now on" if on else "Stopped, so no longer follow it"
    session.console.print(f"{told}: {story_notes.listed([note])[0]}", markup=False, highlight=False)
    words = (
        "The narrator follows that story note again."
        if on
        else "The narrator no longer follows that story note."
    )
    session.note(f"{words} No turn passed.")


def between_moves(session: Session) -> None:
    """Refuse while the narrator is telling a move."""
    pending = session.load_pending()
    if pending is not None and not pending.waiting:
        raise SessionError(STILL_AT_IT)


def take(session: Session, body: str) -> None:
    """Run the steps a message stands for, and begin the turn they lead into."""
    kind, _, rest = body.partition(":")
    rest = rest.strip()
    word = kind.split(" ")[0]
    pending = session.load_pending()
    if pending is not None and not pending.waiting:
        if kind == "move":
            raise Unread(
                "A turn is open, so this may answer something you asked: go on with that turn by its own "
                f'steps. If you asked nothing, send `session note "{STILL_AT_IT}"`.'
            )
        raise SessionError(STILL_AT_IT)
    if pending is not None and (kind == "move" or word == "trial"):  # Something else than what waited.
        session.abandon()
        if session.pending_path.exists():
            raise SessionError("Your last roll stands, so that turn is told first. Send this again after it.")
    told = ""
    for step in read(session, kind, rest):
        told = run_step(session, step) or told
    if told:
        run_step(session, ["begin", "--", told])
    elif (kind in ("create", "choose") or "; choose " in body) and not session.begun():
        try:  # The last choice before the story: it opens now. The page shows any that are left.
            run_step(session, ["begin"])
        except ChoicesDue as exc:
            session.console.print(escape(str(exc)))


def run_step(session: Session, words: list[str]) -> str:
    """One `pantheon session` step, read by the same parser as when it is typed."""
    parser = argparse.ArgumentParser(prog="pantheon")
    add_parser(parser.add_subparsers())
    try:
        args = parser.parse_args(["session", *words])
    except SystemExit as exc:  # argparse has printed why.
        raise SessionError(f"`session {words[0]}` does not take that.") from exc
    return dispatch(session, args)


def read(session: Session, kind: str, rest: str) -> Steps:
    """The steps of one message. The player's own words come after `--`, so none is read as a flag."""
    match kind, rest:
        case "move", said if said:
            before: Steps = []
            if found := ALONG.search(said):
                before, said = along(found[1]), said[: found.start()]
            return [*before, move(session, said)]
        case "with", _ if found := ALONG.fullmatch(f"; with: {rest}"):
            return along(found[1])
        case "go", "":
            return [["go"]]
        case "back off", "":
            return [["abandon"]]
        case "choose", picks if picks.startswith("offer ") and (found := ALONG.search(picks)):
            return [*along(found[1]), *choices(picks[: found.start()])]
        case "choose", picks if picks:
            return choices(picks)
        case "create", fields if fields:
            return [create(fields)]
        case "remake", which if found := REMAKE.fullmatch(which):
            taken = ["remake", found[1], found[2], *(["--talents", found[3]] if found[3] else [])]
            return [taken, *(choices(found[4]) if found[4] else [])]
        case "week", picks if picks:
            return [["week", "--go", "--", picks]]
        case "paths", paths if paths:
            return [["carry", "--", *paths.split()]]
        case "learn" | "ready", what if what:
            return [[kind, "--", what]]
        case "beast", said if said.startswith("name "):
            return [["beast", "name", "--", unquoted(said.removeprefix("name "))]]
        case "beast" | "home", what if what:
            return [[kind, "--", *what.split()]]
        case "gear", what if what.split()[0:1] in (["use"], ["equip"], ["unequip"], ["tune"]):
            return [what.split()]
        case "set violence", level if level:
            return [["set", "violence", level]]
    step = kind.split()
    if not rest and (step[0] in ("trial", "foresee") or step in (["retire", "yes"], ["retire", "undo"])):
        return [step]
    raise SessionError(f"`session tap` knows no message of the page such as `{kind}`.")


def move(session: Session, said: str) -> list[str]:
    """A move with what the page put behind it. It is an option only while the page's label is that option's:
    a player's own words may begin with a number too."""
    flags = []
    if words := TALENT.search(said):
        flags += ["--talent", words[1]]
        said = said[: words.start()]
    if trait := TRAIT.search(said):
        flags += ["--ally-trait", trait[1]]
        said = said[: trait.start()]
    while order := ORDER.search(said):  # One for each who fights beside the character (MF22.S14).
        flags += ["--companion", order[1]]
        said = said[: order.start()]
    if (picked := OPTION.fullmatch(said)) and session.db.latest_timeline():
        shown = session.state().suggested
        number = int(picked[1])
        if 1 <= number <= len(shown) and shown[number - 1].label.split() == picked[2].split():
            return ["begin", *flags, "--option", str(number)]
    return ["begin", *flags, "--", said]


def along(items: str) -> Steps:
    """Small choices that take no turn, sent with the next move or on their own (MF17.S2)."""
    steps = {
        "point": ["choose", "--"],
        "skill": ["choose", "--"],
        "growth": ["choose", "--"],
        "evolution_pick": ["choose", "--"],  # D-327.
        "skill_evolution": ["choose", "--"],
        "evolution_stat": ["choose", "--"],
        "talent": ["choose", "--"],
        "swap": ["choose", "--"],  # A small task of the Ledger for another (D-256).
        "talent_growth": ["choose", "--"],
        "ready": ["ready", "--"],
        "paths": ["carry", "--"],
    }
    found = []
    for item in items.split(", "):
        kind, *ids = item.split()
        found.append([*steps[kind], *([kind] if steps[kind][0] == "choose" else []), *ids])
    return found


def choices(picks: str) -> Steps:
    for named in ("talent_name", "skill_name"):  # A name may hold a semicolon.
        if picks.startswith(f"{named} "):
            return [["choose", "--", named, unquoted(picks.removeprefix(f"{named} "))]]
    pairs = [pick.split(maxsplit=1) for pick in picks.split(";") if pick.strip()]
    if any(len(pair) != 2 for pair in pairs):
        raise SessionError("`session choose` takes a kind and an id.")
    return [["choose", "--", kind, choice.strip()] for kind, choice in pairs]


def create(fields: str) -> list[str]:
    """`name=... | age=...`. A part that names no field belongs to the one before: a debt may hold a bar."""
    given: list[tuple[str, str]] = []
    for part in fields.split(" | "):
        if field := FIELD.fullmatch(part):
            given.append((field[1], field[2]))
        elif given:
            given[-1] = (given[-1][0], f"{given[-1][1]} | {part}")
        else:
            raise SessionError(f"`session create` has no such field: {part}.")
    return ["create", *(f"--{key.replace('_', '-')}={value}" for key, value in given)]


def unquoted(text: str) -> str:
    text = text.strip()
    return text[1:-1] if len(text) > 1 and text[0] == text[-1] == '"' else text


def move_run(what: str, name: str, db_path: Path, world: World, config: Config, console: Console) -> None:
    """Load another run, or put one away or bring it back, through `scripts/saves.sh`. If that fails, the run
    loaded here stays, with a note that takes the page back to it."""
    loaded, runs = loaded_run(db_path), db_path.with_name("runs.json")
    opens = what in ("run", "new run")
    try:
        if db_path.exists():
            with Database.open(db_path) as db:
                session = Session(db, db_path, world, config, console)
                session.settle_saved()
                if session.pending_path.exists():
                    raise SessionError("Finish this turn first.")
        if not opens:
            saves(db_path, console, "delete" if what == "delete run" else "restore", "--run", name)
        elif name.casefold() != loaded.casefold() or not runs.exists():
            if db_path.exists():
                saves(db_path, console, "push")
            saves(db_path, console, "pull", "--run", name)
    except SessionError as exc:
        with Database.open(db_path) as db:
            session = Session(db, db_path, world, config, console)
            session.page_doc = f"game/{loaded}"
            refuse(session, exc)
        raise
    if opens:
        with Database.open(db_path) as db:
            session = Session(db, db_path, world, config, console)
            session.page_doc = f"game/{loaded_run(db_path)}"
            dealt = session.refresh_offer()
            link = db_path.with_name("page.url")
            where = link.read_text(encoding="utf-8").strip() if link.exists() else "none yet"
            console.print(f"Page link of this run: {where}", markup=False, highlight=False, soft_wrap=True)
            session.refresh_page()
            if db.latest_timeline() and session.sitting(session.timeline()).on:
                console.print(
                    "Then run `session recap`, before a turn: it tells what lasts in this run (D-252)."
                )
        if dealt:  # Kept in the saves at once, so that this offer stays as it is (D-261).
            try:
                saves(db_path, console, "push")
            except SessionError as exc:
                console.print(f"[red]{escape(str(exc))}[/red] The Talent offer just dealt is not pushed yet.")
    console.print(f"Runs: {runs.name} is ready to send to game/runs{', after the screen' if opens else ''}.")


def saves(db_path: Path, console: Console, *words: str) -> None:
    """One step of `scripts/saves.sh`, which knows only the save of the folder it stands in."""
    root = db_path.resolve().parent.parent
    script, bash = root / "scripts" / "saves.sh", shutil.which("bash")
    if db_path.resolve() != root / "data" / "pantheon.db" or not script.exists() or bash is None:
        raise SessionError("Runs are kept by `scripts/saves.sh`, which cannot run for this save.")
    done = subprocess.run(
        [bash, "scripts/saves.sh", *words], cwd=root, capture_output=True, text=True, encoding="utf-8"
    )
    said = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    for line in said:
        console.print(line, markup=False, highlight=False, soft_wrap=True)
    if done.returncode:
        raise SessionError(said[-1] if said else LOST)
