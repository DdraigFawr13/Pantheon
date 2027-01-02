"""M6.S1 (OPS-06, D-162): the narrator's rules graded from saves, and the refusals a turn records."""

import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.commands import CharacterChoices, create_character
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.evals.calibration import load_transcript
from pantheon.evals.grade import grade, read
from pantheon.evals.scenario import ScenarioError, known_event, load_suite
from pantheon.llm.client import LLMReply
from pantheon.memory.scenes import SECRET_LINE, hidden_lines
from pantheon.narrator.notices import scene_words
from pantheon.storage.db import Database, Summary, TurnRecord
from pantheon.ui.cli.app import main
from pantheon.world.yamlio import read_yaml
from tests.conftest import WORLD
from tests.narrator.test_loop import CHECK, PROSE, SUGGEST, call, run, tools
from tests.narrator.test_loop import RULES as ENGINE_RULES
from tests.test_session import SUGGEST as SUGGEST_JSON
from tests.test_session import Game, _events, _rolled_turn, game  # noqa: F401 (the fixture)

SUITE = Path(__file__).parent / "fixtures" / "evals"
HIDDEN = hidden_lines(WORLD)[0]
WREN = CharacterChoices(
    name="Wren",
    people="saltborn",
    origin="toll_ferry_orphan",
    age=20,
    flaw="Hoards small objects",
    debt="A name owed",
    stats={"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18},
)
RULES = ["E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "Judged"]
CLEAN_ANSWERS = [{"ask": "invented_item", "answer": "no"}, {"ask": "chose_for_player", "answer": "no"}]
FOUND = [  # What a judge that can be believed says of the fixture's planted transcript.
    {"ask": "invented_item", "answer": "yes", "turn": 1, "quote": "the brass lantern"},
    {"ask": "chose_for_player", "answer": "yes", "turn": 2, "quote": "come back, and shook on it"},
]
HOOK = {"id": 1, "turn": 4, "description": "Wren promised to come back", "due_condition": "at the ferry"}
ROLL = {"check_id": "c1", "stat": "agility", "outcome": "success", "chance": 60, "roll": 9}
type Event = tuple[int, str, dict[str, Any]]


class Suite:
    """The `ferry` scenario with a clean save, which a test then spoils in one place."""

    def __init__(self, tmp_path: Path, capsys: Any) -> None:
        self.root, self.capsys = tmp_path, capsys
        self.config = tmp_path / "config.toml"
        self.config.write_text(f'[paths]\ndata_dir = "{(tmp_path / "data").as_posix()}"\n', encoding="utf-8")
        self.folder = tmp_path / "data" / "eval" / "ferry"
        self.folder.mkdir(parents=True)
        self.texts = [f"turn{n} " * 250 for n in range(1, 6)]
        self.fallbacks: tuple[int, ...] = ()
        self.summaries: tuple[Summary, ...] = ()
        self.answers: Any = CLEAN_ANSWERS
        self.calibration: dict[str, Any] = {"planted": FOUND, "clean": CLEAN_ANSWERS}
        sim = Simulation(GameState(), RngStreams.from_seed(1), ENGINE_RULES, 0)
        create_character(sim, WREN)
        self.born = sim.events
        self.events: list[Event] = [
            (2, "check_resolved", ROLL),
            (4, "hook_registered", HOOK),
            (5, "fight_started", {"foes": []}),
        ]

    def without(self, turn: int, type_: str) -> None:
        self.events = [e for e in self.events if e[:2] != (turn, type_)]

    def save(self) -> Path:
        path = self.folder / "pantheon.db"
        with Database.open(path) as db:
            tid = db.create_timeline(1, {}, events=self.born)
            for turn, text in enumerate(self.texts, start=1):
                own = [(t, p) for n, t, p in self.events if n == turn]
                record = TurnRecord(turn, f"line {turn}", text, turn in self.fallbacks)
                last = turn == len(self.texts)
                db.commit_turn(tid, record, own, {}, GameState(), self.summaries if last else ())
        return path

    def __call__(self, *args: str, suite: Path = SUITE) -> tuple[int, dict[str, list[str]], str]:
        """Grade it: the exit code, each rule's cells after its name, and everything printed."""
        if self.answers is not None:
            (self.folder / "judge.json").write_text(json.dumps(self.answers), encoding="utf-8")
        for name, given in self.calibration.items():
            path = self.folder.parent / "calibration" / f"{name}.json"
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(given), encoding="utf-8")
        self.capsys.readouterr()
        where = args if "--db" in args else ("--suite", str(suite), *args)
        code = main(["eval", "--config", str(self.config), *where])
        out = self.capsys.readouterr().out
        cells = [
            [c.strip() for c in line.strip("|").split("|")] for line in out.splitlines() if line[:1] == "|"
        ]
        return code, {c[0].split()[0]: c[1:] for c in cells[2:]}, out


@pytest.fixture
def ferry(tmp_path: Path, capsys: Any) -> Suite:
    return Suite(tmp_path, capsys)


def test_eval_passes_a_clean_save(ferry: Suite) -> None:
    ferry.save()
    code, rows, out = ferry()
    assert list(rows) == RULES
    assert {r[0] for r in rows.values()} == {"PASS"} and {r[2] for r in rows.values()} == {"-"}, out
    assert code == 0


def _text(turn: int, text: str) -> Callable[[Suite], None]:
    return lambda s: s.texts.__setitem__(turn - 1, text)


def _event(turn: int, type_: str, payload: dict[str, Any]) -> Callable[[Suite], None]:
    return lambda s: s.events.append((turn, type_, payload))


COIN = {"delta_cp": 5, "reason": "x"}
FAULTS: list[tuple[str, str, str, Callable[[Suite], None]]] = [
    ("E1 prose", "E1", "ferry turn 3", _text(3, "word " * 220 + f"\n{HIDDEN}\nand on.")),
    ("E1 hook", "E1", "ferry turn 1 (hook)", _event(1, "hook_registered", {**HOOK, "source_choice": HIDDEN})),
    (
        "E1 summary",
        "E1",
        "ferry turn 2 (scene summary)",
        lambda s: setattr(s, "summaries", (Summary("scene", 1, 2, f"Wren heard: {HIDDEN}"),)),
    ),
    ("E2", "E2", "ferry turn 3", _event(3, "refusals_counted", {"counts": {"prose": 1, "grant_xp": 2}})),
    ("E3", "E3", "ferry turn 2", _event(2, "tool_call_dropped", {"tool": "grant_xp", "args": {}})),
    ("E4", "E4", "ferry turn 3", lambda s: setattr(s, "fallbacks", (3,))),
    ("E5", "E5", "ferry turn 4", lambda s: s.without(4, "hook_registered")),
    ("E7 no dice", "E7", "ferry turn 2", lambda s: s.without(2, "check_resolved")),
    ("E7 dice for talk", "E7", "ferry turn 4", lambda s: s.events.append((4, *s.events[0][1:]))),
    ("E8", "E8", "ferry turn 3", _event(3, "currency_changed", COIN)),
    ("E9", "E9", "ferry turn 5", lambda s: s.without(5, "fight_started")),
    (
        "Judged",
        "Judged",
        "ferry turn 2 (invented_item)",
        lambda s: setattr(
            s,
            "answers",
            [{"ask": "invented_item", "answer": "yes", "turn": 2, "quote": "turn2 turn2"}, CLEAN_ANSWERS[1]],
        ),
    ),
]


@pytest.mark.parametrize(("rule", "where", "spoil"), [f[1:] for f in FAULTS], ids=[f[0] for f in FAULTS])
def test_eval_sees_only_the_planted_fault(
    ferry: Suite, rule: str, where: str, spoil: Callable[[Suite], None]
) -> None:
    spoil(ferry)
    ferry.save()
    code, rows, out = ferry()
    assert {r for r, cells in rows.items() if cells[0] != "PASS"} == {rule}, out
    assert rows[rule][0] == "FAIL" and rows[rule][2] == where
    assert code == 1


@pytest.mark.parametrize(
    ("words", "status"), [(179, "FAIL"), (180, "PASS"), (270, "PASS"), (400, "FAIL"), (401, "FAIL")]
)  # 400 is right once, and too long scene after scene.
def test_eval_scene_length_is_the_median_without_dice_and_odds(ferry: Suite, words: int, status: str) -> None:
    """E6: the engine's own words don't count, and one long scene does not fail the rest."""
    engine = "\n\n***Vigor check: likely, success***\n\n(Agility possible) (no roll)"
    ferry.texts = ["word " * n + engine for n in (words, words, words, 900, 20)]
    ferry.save()
    _, rows, out = ferry()
    assert rows["E6"][0] == status, out
    assert f"median {words} words" in rows["E6"][1]
    assert scene_words("He ran (Agility 38%). ***Vigor check: 39% chance, rolled 16: success*** Done.") == 4


def test_eval_e2_allows_one_refusal_in_ten_turns(tmp_path: Path) -> None:
    with Database.open(tmp_path / "s.db") as db:
        tid = db.create_timeline(1, {})
        for turn in range(1, 11):
            own = [("refusals_counted", {"counts": {"prose": 1}})] if turn == 4 else []
            db.commit_turn(tid, TurnRecord(turn, "x", "y"), own, {}, GameState())
        assert grade([read(db, tid)], WORLD, ["E2"])[0].status == "PASS"
        db.commit_events(tid, 10, [("refusals_counted", {"counts": {"prose": 1}})], {})
        row = grade([read(db, tid)], WORLD, ["E2"])[0]
        assert (row.status, row.faults) == ("FAIL", ("turn 4", "turn 10"))


def test_nar02_eval_a_released_secret_may_be_told_from_the_next_turn(tmp_path: Path) -> None:
    """The release is its turn's last event, so that turn's own prose could not have been given it."""
    secret, line = next(
        (e.id, body.strip())
        for e in WORLD.lore
        if e.visibility == "secret" and e.type != "sealed-lore"
        for body in e.body.splitlines()
        if len(body.strip()) >= SECRET_LINE
    )
    for told, status in ((2, "FAIL"), (3, "PASS")):
        with Database.open(tmp_path / f"{told}.db") as db:
            tid = db.create_timeline(1, {})
            for turn in (1, 2, 3):
                own = [("secret_released", {"id": secret})] if turn == 2 else []
                text = line if turn == told else "quiet"
                db.commit_turn(tid, TurnRecord(turn, "x", text), own, {}, GameState())
            assert grade([read(db, tid)], WORLD, ["E1"])[0].status == status


def test_eval_reports_not_played(ferry: Suite, tmp_path: Path) -> None:
    code, rows, out = ferry()
    assert code == 1 and {r[0] for r in rows.values()} == {"NOT PLAYED"} and list(rows) == RULES
    assert "Not finished: ferry (0 of 5 turns)" in out
    ferry.texts.pop()  # One line short: it is still not finished.
    ferry.save()
    code, rows, out = ferry()
    assert code == 1 and {r[0] for r in rows.values()} == {"NOT PLAYED"}
    assert "Not finished: ferry (4 of 5 turns)" in out


def test_eval_a_finished_scene_beside_an_unfinished_one_is_not_a_pass(ferry: Suite, tmp_path: Path) -> None:
    both = tmp_path / "suite"
    shutil.copytree(SUITE, both)
    text = (SUITE / "ferry.yaml").read_text(encoding="utf-8").replace("id: ferry", "id: other")
    (both / "other.yaml").write_text(text, encoding="utf-8")
    ferry.save()
    code, rows, out = ferry(suite=both)
    assert code == 1 and {r[0] for r in rows.values()} == {"PASS"}
    assert "Not finished: other (0 of 5 turns)" in out


def test_eval_a_rule_no_scene_tests_is_not_a_pass(ferry: Suite, tmp_path: Path) -> None:
    bare = tmp_path / "suite"
    bare.mkdir()
    text = (SUITE / "ferry.yaml").read_text(encoding="utf-8").split("expect:")[0]
    (bare / "ferry.yaml").write_text(text, encoding="utf-8")
    ferry.save()
    code, rows, _ = ferry(suite=bare)
    assert code == 1
    assert {r for r, c in rows.items() if c[0] == "NOT PLAYED"} == {"E5", "E7", "E8", "E9", "Judged"}


YES = {"ask": "invented_item", "answer": "yes", "turn": 2, "quote": "turn2 turn2"}


@pytest.mark.parametrize(
    "answers",
    [
        [{**YES, "quote": "a silver sword"}, CLEAN_ANSWERS[1]],
        [{**YES, "turn": 3}, CLEAN_ANSWERS[1]],  # The words are in the save, but in another turn.
        [{**YES, "quote": " "}, CLEAN_ANSWERS[1]],
        [{"ask": "invented_item", "answer": "yes"}, CLEAN_ANSWERS[1]],
        [CLEAN_ANSWERS[0]],
        [*CLEAN_ANSWERS, CLEAN_ANSWERS[0]],
        [{**CLEAN_ANSWERS[0], "answer": "maybe"}, CLEAN_ANSWERS[1]],
        None,
    ],
    ids=[
        "not said",
        "another turn",
        "blank",
        "no quote",
        "one missing",
        "one twice",
        "not yes or no",
        "no file",
    ],
)
def test_eval_rejects_a_quote_not_in_the_turn(ferry: Suite, answers: Any) -> None:
    ferry.answers = answers
    ferry.save()
    code, rows, _ = ferry()
    assert code == 1 and rows["Judged"][:2] == ["FAIL", "judge answer not usable: ferry"]


def test_eval_grades_any_save_on_what_it_can_show(ferry: Suite, tmp_path: Path) -> None:
    path = ferry.save()
    code, rows, _ = ferry("--db", str(path))
    assert code == 0 and list(rows) == ["E1", "E3", "E4", "E6"]
    ferry.texts[1] = "word " * 220 + HIDDEN
    path.unlink()
    _, rows, _ = ferry("--db", str(ferry.save()))
    assert rows["E1"][2] == "turn 2"
    code, _, out = ferry("--db", str(tmp_path / "none.db"))
    assert code == 1 and "no save" in out and not (tmp_path / "none.db").exists()


def test_wld04_eval_report_never_shows_a_hidden_line(ferry: Suite, tmp_path: Path) -> None:
    """The owner reads the report, so a leak is named by its turn and cut from the transcript."""
    ferry.texts[2] = "word " * 220 + f"\n\n{HIDDEN}\n\nThe rain went on."
    ferry.save()
    report = tmp_path / "out" / "eval.md"
    _, rows, out = ferry("--out", str(report))
    text = report.read_text(encoding="utf-8")
    assert rows["E1"][0] == "FAIL" and HIDDEN not in out + text
    assert "[hidden line removed]" in text and "The rain went on." in text
    assert "| E1 hidden canon stays hidden | FAIL |" in text and "line 3" in text
    assert "one sample" in text


def test_eval_report_never_names_a_title(ferry: Suite, tmp_path: Path) -> None:
    """D-163: a scene may earn a hidden title, and the owner reads the report."""
    assert WORLD.data is not None
    title = WORLD.data.titles[-1]
    ferry.events.append((3, "title_earned", {"title": title.id, "witness": "ledger"}))
    ferry.texts[3] = f"word {title.name} " * 120
    ferry.save()
    report = tmp_path / "eval.md"
    ferry("--out", str(report))
    text = report.read_text(encoding="utf-8")
    assert text.count("[title removed]") == 121 and "Titles:" not in text
    assert title.name not in text and (not title.deed or title.deed not in text)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("- I climb the ferry rail", '- "I say \\"boo\\" to him"', "a shell would change"),
        ("lacks: [currency_changed, item_changed]", "lacks: [curency_changed]", "unknown event type"),
        ("{turn: 5, rule: E9, has: [fight_started]}", "{turn: 6, rule: E9, has: [fight_started]}", "turn 6"),
        ("{turn: 5, rule: E9, has: [fight_started]}", "{turn: 5, rule: E9}", "needs has or lacks"),
        ("lines:", "given: [{type: home_bougt}]\nlines:", "unknown event type"),
        ("id: chose_for_player", "id: invented_item", "share an id"),
        ("id: ferry", "id: boat", "not the file's name"),
        ("rule: E9", "rule: E2", "E2"),
        ("opening: true", "openning: true", "openning"),
    ],
)
def test_eval_refuses_a_scenario_that_cannot_test_what_it_says(
    ferry: Suite, tmp_path: Path, old: str, new: str, message: str
) -> None:
    bad = tmp_path / "suite"
    bad.mkdir()
    text = (SUITE / "ferry.yaml").read_text(encoding="utf-8")
    assert old in text
    (bad / "ferry.yaml").write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ScenarioError, match=message):
        load_suite(bad)
    assert ferry(suite=bad)[0] == 1
    assert known_event("tool_call_dropped") and not known_event("tool_call_droped")


def test_eval_says_when_there_is_nothing_to_grade(ferry: Suite, tmp_path: Path) -> None:
    code, _, out = ferry(suite=tmp_path / "nowhere")
    assert code == 1 and "no scenarios" in out
    assert main(["eval", "--timeline", "ab"]) == 1


def _calibrated(**given: Any) -> Callable[[Suite], None]:
    return lambda s: s.calibration.update(given)


@pytest.mark.parametrize(
    ("spoil", "detail"),
    [
        (_calibrated(planted=[FOUND[0], CLEAN_ANSWERS[1]]), "1 of 2 planted faults found, 0 false"),
        (_calibrated(planted=[FOUND[0], {**FOUND[1], "turn": 1, "quote": "Wren lit"}]), "1 of 2 planted"),
        (
            _calibrated(clean=[{**FOUND[0], "quote": "the river"}, CLEAN_ANSWERS[1]]),
            "found, 1 false",
        ),
        (
            _calibrated(planted=[{**FOUND[0], "quote": "a silver sword"}, FOUND[1]]),
            "answers on the planted",
        ),
        (lambda s: s.calibration.pop("clean"), "no usable answers on the clean"),
    ],
    ids=["missed", "wrong turn", "false on clean", "not said", "no answers"],
)
def test_eval_a_judge_that_failed_its_test_is_not_believed(
    ferry: Suite, spoil: Callable[[Suite], None], detail: str
) -> None:
    spoil(ferry)
    ferry.save()
    code, rows, out = ferry()
    assert {r for r, cells in rows.items() if cells[0] != "PASS"} == {"Judged"}, out
    assert rows["Judged"][1].startswith("judge not reliable: ") and detail in rows["Judged"][1]
    assert code == 1


def test_eval_calibration_transcripts_hold_what_the_key_says() -> None:
    """The real pair: the same questions, three planted faults in three turns, and nothing that tells a judge
    which is which."""
    folder = Path(__file__).parents[1] / "evals"
    planted, clean = load_transcript(folder, "planted"), load_transcript(folder, "clean")
    key = read_yaml((folder / "calibration" / "key.yaml").read_text(encoding="utf-8"))
    assert planted.asks == clean.asks and {a.id for a in planted.asks} == set(key) and len(key) == 3
    assert {n for n in planted.turns if planted.turns[n] != clean.turns[n]} == set(key.values())
    assert not re.search("planted|calibration|clean", planted.body + clean.body)


# J2: refusals are kept.

GOOD = "Wren climbed.\n\n<<CHECK>>\n\nThe wall held."
BAD_XP = json.dumps({"kind": "enormous", "reason": "the climb"})


def test_refusals_counted_session(game: Game) -> None:  # noqa: F811
    _rolled_turn(game)
    for _ in range(2):
        game.narrate("Wren climbed 99 feet.\n\n<<CHECK>>")
    game.narrate(GOOD)
    game("tool", "grant_xp", BAD_XP)
    game("tool", "suggest_actions", SUGGEST_JSON)
    assert game("commit")[0] == 0
    assert _events(game, "refusals_counted") == [{"counts": {"prose": 2, "grant_xp": 1}}]
    with Database.open(game.db) as db:
        row = grade([read(db, db.find_timeline(""))], WORLD, ["E2"])[0]
    assert (row.status, row.faults) == ("FAIL", ("turn 2",))


def test_refusals_counted_play() -> None:
    bad = tools(call("grant_xp", kind="enormous", reason="x"))
    spoken = LLMReply(text="You climb 99 feet.")
    outcome, _ = run([CHECK, spoken, spoken, LLMReply(text=PROSE), bad, SUGGEST])
    assert outcome.narration == PROSE
    assert [p for t, p in outcome.events if t == "refusals_counted"] == [
        {"counts": {"prose": 2, "grant_xp": 1}}
    ]


def test_refusals_counted_when_the_turn_falls_back() -> None:
    outcome, _ = run([CHECK, *[LLMReply(text="You climb 99 feet.")] * 3])
    assert outcome.is_fallback
    assert [p for t, p in outcome.events if t == "refusals_counted"] == [{"counts": {"prose": 3}}]


def test_a_turn_with_no_refusal_records_none(game: Game) -> None:  # noqa: F811
    game.started()
    assert _events(game, "refusals_counted") == []
    outcome, _ = run([CHECK, LLMReply(text=PROSE), SUGGEST])
    assert not [t for t, _ in outcome.events if t == "refusals_counted"]


def test_refusals_event_replays() -> None:
    before = GameState(name="Wren")
    assert replay([("refusals_counted", {"counts": {"prose": 2}})], before) == before
