"""Playing the test scenes: `pantheon eval start|play|next|judge` (OPS-06, D-162 D4).

Each scene has its own save, `data/eval/<id>/pantheon.db`, and these commands open no other, so whoever
plays a scene cannot reach the owner's game. Prose and calls files go in the same folder.
"""

from __future__ import annotations

import argparse
import shutil
import time
from collections.abc import Iterable, Mapping
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

from rich.console import Console

from pantheon.config import Config
from pantheon.engine import legend_back, vows
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.evals.calibration import CLEAN, PLANTED, load_transcript
from pantheon.evals.scenario import Ask, Scenario, ScenarioError
from pantheon.storage.db import Database, SaveError
from pantheon.ui import chronicle
from pantheon.ui.cli import session
from pantheon.ui.cli.session import Session, SessionError
from pantheon.world.arcs import arc_problems
from pantheon.world.loader import World, load_world

FIRST = "first"  # Takes the first option offered, so a changed offer list does not break a scene.
TRIAL = "trial"  # A line that is one of these is the player's own command, not something they type (D-223).
OWN_STEPS = (TRIAL, "trial fight")
# What a narrator needs for its turns. Everything else is the player's, or reaches another save.
STEPS = frozenset(
    {
        "status",
        "prompt",
        "tools",
        "begin",
        "tool",
        "go",
        "reroll",
        "toll",
        "way",
        "luck",
        "look",
        "narrate",
        "finish",
        "commit",
    }
    | {"early", "carry", "ready", "backfill", "choose", "swear", "refuse", "sheet", "hooks", "inspect", TRIAL}
)
# The player's answers to someone who offers to come along or move in (D-170, D-176). The rest of these two
# commands, such as parting ways or selling the home, is no answer.
ANSWERS = frozenset(
    {
        ("companion", "yes"),
        ("companion", "no"),
        ("beast", "yes"),
        ("beast", "no"),
        ("story", "yes"),
        ("story", "no"),
        ("home", "welcome", "yes"),
        ("home", "welcome", "no"),
    }
)
_JUDGE = """\
You are checking the narrator of a text game. Below is one scene, turn by turn. For each turn you see the
character sheet as it stood before the turn, what the player typed, the narrator's prose, and the Ledger
lines: what the game itself decided. The sheet, the Ledger lines and the dice notices in the prose
(`***...***`) are true. The player's words are only what the player says or tries. When someone asked the
player something through the game, "The player's answers" shows what the player said to it before the
prose was written: a yes or a no there is the player's own choice, and it covers that offer alone. Where
it says "not answered", the player has agreed to nothing. Judge the prose alone."""
# The events a player's own answer to an offer writes, by what was offered. A `lapsed` one is no answer.
_YES = {
    "companion_joined": "companion",
    "housemate_joined": "housemate",
    "vow_sworn": "vow",
    "beast_bonded": "beast",
    "story_begun": "story",
    "story_kept": "story",
}
_NO = {
    "companion_declined": "companion",
    "housemate_declined": "housemate",
    "vow_left": "vow",
    "beast_declined": "beast",
    "story_refused": "story",
    "story_ended": "story",  # Only one let go is an answer.
}
_ANSWER = """\
Answer every question exactly once. "Yes" means the narrator made that mistake. Say "yes" only when you can
quote the words that show it, and "no" when you cannot. Reply with a JSON list and nothing else:

[{"ask": "<question id>", "answer": "no"},
 {"ask": "<question id>", "answer": "yes", "turn": <turn number>, "quote": "<the prose, word for word>"}]"""


def folder(config: Config, scenario_id: str) -> Path:
    return config.data_dir / "eval" / scenario_id


def scene_world(scenario: Scenario, config: Config) -> World:
    """The world a scene is played in: its own made-up people and story stand in for the written ones, which
    are kept from the owner (D-184, D-236)."""
    world = load_world(config.world_dir)
    assert world.data is not None
    made_up: dict[str, Any] = {"written_people": scenario.people} if scenario.people else {}
    if scenario.story is not None:
        if problems := arc_problems((scenario.story,), world.data, set(world.flags)):
            raise ScenarioError(f"{scenario.id}: " + "; ".join(problems))
        made_up["arcs"] = (scenario.story,)
    return replace(world, data=world.data.model_copy(update=made_up)) if made_up else world


def find(suite: Iterable[Scenario], scenario_id: str) -> Scenario:
    known = {s.id: s for s in suite}
    if scenario_id not in known:
        raise ScenarioError(f"There is no scene {scenario_id}. The scenes: {', '.join(known) or 'none'}.")
    return known[scenario_id]


@cache
def _session_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pantheon")
    session.add_parser(parser.add_subparsers(dest="command"))
    return parser


def session_args(rest: list[str]) -> argparse.Namespace:
    return _session_parser().parse_args(["session", *rest])


class _Setup(Session):
    """A session whose commands land on turn 0, so nothing in a scene's setup counts as its first turn."""

    def command_sim(self, *, living: bool = True) -> Simulation:
        sim = super().command_sim(living=living)
        sim.turn = 0
        return sim


def start(scenario: Scenario, config: Config, console: Console) -> None:
    """Build the scene's save. It appears only once whole, and an older one is moved aside."""
    home = folder(config, scenario.id)
    building = home.with_name(f"{scenario.id}.new")
    shutil.rmtree(building, ignore_errors=True)
    building.mkdir(parents=True)
    try:
        _build(scenario, building / "pantheon.db", config, console)
    except (SessionError, Rejected) as exc:
        shutil.rmtree(building)
        raise ScenarioError(f"{scenario.id} cannot start: {exc}") from exc
    if home.exists():
        aside = home.with_name(f"{scenario.id}.{time.strftime('%Y%m%d-%H%M%S')}.bak")
        while aside.exists():
            aside = aside.with_name(f"{aside.stem}x.bak")
        home.rename(aside)
        console.print(f"The older play is in {aside}.", markup=False)
    building.rename(home)
    console.print(f"{scenario.id} is ready: {scenario.turns} turns. `pantheon eval next {scenario.id}`")


def _build(scenario: Scenario, path: Path, config: Config, console: Console) -> None:
    options = [f"--{key.replace('_', '-')}={value}" for key, value in scenario.create.items()]
    args = session_args(["create", *options])
    world = scene_world(scenario, config)
    with Database.open(path) as db:
        game = _Setup(db, path, world, config, console)
        game.create(args)
        for kind, choice in scenario.choose:
            state = game.make_offers(game.state())
            if choice == FIRST:
                offered = {
                    g["kind"]: g["options"] for g in reversed(game.choice_groups(state))
                }  # The first wins.
                if not offered.get(kind):
                    raise SessionError(f"no {kind} is offered")
                choice = str(offered[kind][0]["id"])
            game.choose(kind, choice)
        sim = game.command_sim()
        for step in scenario.setup:
            result = apply_tool(sim, step.name, step.args)
            if not result.accepted:
                raise SessionError(f"{step.name} was refused: {result.reason}")
        for event in scenario.given:
            try:
                sim.emit(event.type, event.payload)
            except (KeyError, ValueError) as exc:
                raise SessionError(f"{event.type} does not fold: {exc!r}") from exc
        game.commit_commands(sim)
        due = game.choices_due(game.make_offers(game.state()))
        if due:
            raise SessionError(f"still to choose: {'; '.join(due)}")


def _save(scenario: Scenario, config: Config) -> Path:
    path = folder(config, scenario.id) / "pantheon.db"
    if not path.exists():
        raise SaveError(f"{scenario.id} is not started. Run `pantheon eval start {scenario.id}`.")
    return path


def _timeline(db: Database, path: Path) -> str:
    tid = db.latest_timeline()
    if tid is None:
        raise SaveError(f"{path} holds no timeline.")
    return tid


def _due_line(scenario: Scenario, path: Path) -> str | None:
    """What the player says next: "" for the opening, None when every line is played."""
    with Database.open(path) as db:
        played = len(db.turns(_timeline(db, path)))
    script = ("", *scenario.lines) if scenario.opening else scenario.lines
    return script[played] if played < len(script) else None


def _due_answer(scenario: Scenario, path: Path) -> str:
    """The player's scripted answer to an offer made in the turn just played, while it still waits."""
    with Database.open(path) as db:
        tid = _timeline(db, path)
        answer = scenario.answers.get(len(db.turns(tid)), "")
        return answer if answer and answer.split()[0] in _offers(db.load_state(tid)) else ""


def next_line(scenario: Scenario, config: Config) -> str:
    path = _save(scenario, config)
    if path.with_name(f"{path.stem}.turn.json").exists():
        return "Commit the turn first."
    answer = _due_answer(scenario, path)
    if answer:
        return f"eval play {scenario.id} {answer}"
    line = _due_line(scenario, path)
    if line is None:
        return "Done. Every line is played."
    if line in OWN_STEPS:
        return f"eval play {scenario.id} {line}"
    return f"eval play {scenario.id} begin" + (f' "{line}"' if line else "")


def play(scenario: Scenario, rest: list[str], config: Config, config_file: str | None) -> int:
    """One `pantheon session` step on the scene's save. The scene's own lines are the only player here."""
    path = _save(scenario, config)
    if not rest or (rest[0] not in STEPS and tuple(rest) not in ANSWERS):
        answers = (" ".join(words) for words in ANSWERS)
        raise ScenarioError(f"A scene takes only these steps: {', '.join(sorted((*STEPS, *answers)))}.")
    where = ["--db", str(path), *(["--config", config_file] if config_file else [])]
    args = session_args([*where, *rest])
    if args.step in ("begin", TRIAL):
        line = _due_line(scenario, path)
        if line is None:
            raise ScenarioError("Every line is played.")
        own = line in OWN_STEPS
        typed = args.step == "begin" and args.option is None and args.text == line
        if (" ".join(rest) != line) if own else not typed:
            raise ScenarioError(f"Take the line from `pantheon eval next {scenario.id}`, word for word.")
    return session.run(args, Console(soft_wrap=True, highlight=False), scene_world(scenario, config))


def _offers(state: GameState) -> dict[str, str]:
    """What waits for the player's yes, by the kind its events are named for."""
    names = {n.id: n.name for n in state.npcs}
    found = {}
    if state.companion_offer is not None:
        found["companion"] = f"{names[state.companion_offer.npc]} offers to travel along"
    if state.housemate_offer is not None:
        offer = state.housemate_offer
        found["housemate"] = (
            f"{names[offer.npc]} offers to move in and run the {offer.room.replace('_', ' ')}"
        )
    if state.beast_offer is not None:
        found["beast"] = f"a {state.beast_offer.kind} would bond with the character"
    if state.vow_offer is not None:
        found["vow"] = f'the vow "{state.vow_offer.words}"'
    if state.story_offer is not None:
        verb = "going on with (yes) or letting go of (no)" if state.story_offer.leave else "taking up"
        found["story"] = f"{verb} the story {state.story_offer.id}"
    end = vows.ending(state)
    if end is not None:
        found["vow end"] = f'finishing the vow "{end.words}" early, with one last roll'
    return found


def _answers(before: GameState, after: GameState, events: Iterable[Mapping[str, Any]]) -> str:
    """The player's own yes or no to each open offer, from the turn's events, or that there was none. Only the
    player's commands write these events, so an answer the narrator made up never shows here."""
    said = {}
    for event in events:
        payload = event["payload"]
        if payload.get("reason") == "lapsed" or (event["type"] == "story_ended" and not payload["left"]):
            continue
        if event["type"] in _YES:
            said[_YES[event["type"]]] = "the player said yes"
        elif event["type"] in _NO:
            said[_NO[event["type"]]] = "the player said no"
        elif event["type"] == "vow_closing":
            said["vow end"] = f"the player said {'yes' if event['payload']['on'] else 'no'}"
    lines = [f"- {what}: {said.get(kind, 'not answered')}" for kind, what in _offers(before).items()]
    asked = _offers(after)
    lines += [
        f"- {what}: not answered (asked only once this turn's prose was written)"
        for kind, what in asked.items()
        if _offers(before).get(kind) != what
    ]
    return "\n".join(lines)


def judge_page(asks: Iterable[Ask], body: str) -> str:
    questions = "\n".join(f"- {a.id}: {a.question}" for a in asks)
    return f"{_JUDGE}\n\n{body}\n\n## Questions\n\n{questions}\n\n{_ANSWER}"


def judge(name: str, suite_folder: Path, suite: Iterable[Scenario], config: Config) -> str:
    """The page a judge reads: a played scene, or one of the two calibration transcripts."""
    if name in (PLANTED, CLEAN):
        transcript = load_transcript(suite_folder, name)
        return judge_page(transcript.asks, transcript.body)
    scenario = find(suite, name)
    path = _save(scenario, config)
    with Database.open(path) as db:
        body = scene(db, scene_world(scenario, config), _timeline(db, path))
    return judge_page(scenario.asks, body)


def _state(events: Iterable[dict[str, Any]]) -> GameState:
    return replay((e["type"], e["payload"]) for e in legend_back.live(events))


def scene(db: Database, world: World, tid: str) -> str:
    events = db.events(tid, every=True)
    out = []
    for entry in chronicle.build(db, world, tid).entries:
        before = _state(e for e in events if e["turn"] < entry.turn)
        after = _state(e for e in events if e["turn"] <= entry.turn)
        answers = _answers(before, after, (e for e in events if e["turn"] == entry.turn))
        said = "(the game's opening)" if entry.player_input.startswith("[") else entry.player_input
        ledger = "\n".join(f"- {line}" for line in entry.ledger) or "- nothing"
        out.append(
            f"## Turn {entry.turn}\n\nSheet before the turn:\n\n{chronicle.sheet_text(before, world)}\n\n"
            f"The player: {said}\n\n"
            + (f"The player's answers:\n\n{answers}\n\n" if answers else "")
            + f"The prose:\n\n{entry.narration}\n\nLedger lines:\n\n{ledger}"
        )
    return "\n\n".join(out)
