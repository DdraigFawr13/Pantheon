"""M6.S3 (MEM-05, D-162): a timeline exported as a novel in chapters, with no dice, odds or commands."""

import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.calendar import date_of, format_date
from pantheon.engine.checks import ODDS_BANDS
from pantheon.engine.state import STATS, GameState, replay
from pantheon.narrator.notices import NOTICE, ODDS_MARK, check_notice, reroll_notice
from pantheon.storage.db import Database, Summary, TurnRecord
from pantheon.ui.cli.app import main
from pantheon.ui.novel import CHAPTER_MIN_WORDS, Novel, build, prose, render

NOTICE_LINE = "***Vigor check: likely, success***"
CHOICES = "He could climb (Agility possible). Or he could wait (no roll)."


def save(
    tmp_path: Path,
    texts: list[str],
    events: list[tuple[int, str, dict[str, Any]]] | None = None,
    fallbacks: tuple[int, ...] = (),
    summaries: tuple[Summary, ...] = (),
) -> tuple[Database, str]:
    """A save whose turn n holds texts[n - 1]."""
    db = Database.open(tmp_path / "novel.db")
    tid = db.create_timeline(1, {})
    state = GameState()
    for turn, text in enumerate(texts, start=1):
        own = [(t, p) for n, t, p in events or [] if n == turn]
        state = replay(own, state)
        record = TurnRecord(turn, f"typed line {turn}", text, is_fallback=turn in fallbacks)
        db.commit_turn(tid, record, own, {}, state, summaries if turn == len(texts) else ())
    return db, tid


def words(turn: int, count: int) -> str:
    return " ".join([f"turn{turn}word"] * (count - 1) + [f"end{turn}."])


def spans(novel: Novel) -> list[tuple[int, int]]:
    return [(c.first_turn, c.last_turn) for c in novel.chapters]


def test_novel_sixty_turns_in_chapters(tmp_path: Path) -> None:
    """J5: every turn is in exactly one chapter, whole scenes to 1,500 words, and only the prose is left."""
    texts = [f"{words(n, 200)}\n\n{NOTICE_LINE}\n\nIt held.\n\n{CHOICES}" for n in range(1, 61)]
    xp = [(n, "xp_gained", {"amount": 7, "reason": "a ledger reason"}) for n in range(1, 61)]
    db, tid = save(tmp_path, texts, xp)
    with db:
        novel = build(db, tid)
    text = render(novel)
    # Eight-turn scenes of 202 words a turn: one scene fills a chapter; turns 57 to 60 join the last one.
    assert spans(novel) == [(1, 8), (9, 16), (17, 24), (25, 32), (33, 40), (41, 48), (49, 60)]
    for n in range(1, 61):
        assert text.count(f"end{n}.") == 1
    for chapter in novel.chapters:
        assert chapter.words >= CHAPTER_MIN_WORDS
    assert re.findall(r"^## Chapter (\d+)$", text, re.M) == [str(n) for n in range(1, 8)]
    assert text.count("It held.") == 60
    for gone in ("***", "check:", "possible", "no roll", "typed line", "ledger reason", "▸"):
        assert gone not in text


def test_novel_chapters_use_stored_scenes_and_whole_scenes(tmp_path: Path) -> None:
    """A stored scene summary's span wins over the eight-turn rule, and the rest are cut from its end."""
    stored = (Summary("scene", 1, 3, "x"), Summary("scene", 4, 5, "x"), Summary("chapter", 1, 5, "x"))
    db, tid = save(tmp_path, [words(n, 400) for n in range(1, 18)], summaries=stored)
    with db:
        # 1 to 3 is 1,200 words, so 4 to 5 joins it; 6 to 13 is the next scene, 14 to 17 the open turns.
        assert spans(build(db, tid)) == [(1, 5), (6, 13), (14, 17)]


def test_novel_a_short_story_is_one_chapter(tmp_path: Path) -> None:
    db, tid = save(tmp_path, [words(1, 30)])
    with db:
        novel = build(db, tid)
    assert spans(novel) == [(1, 1)] and novel.chapters[0].words == 30


def test_novel_counts_words_after_the_cut(tmp_path: Path) -> None:
    """A scene that reaches 1,500 words only with its odds sentences does not fill a chapter."""
    odds = " ".join(["maybe"] * 300) + " (no roll)."
    db, tid = save(tmp_path, [f"{words(n, 180)}\n\n{odds}" for n in range(1, 25)])
    with db:
        assert spans(build(db, tid)) == [(1, 24)]  # 1,440 a scene: two make a chapter, the third joins it.


def test_novel_dates_each_chapter_by_the_turn_before(tmp_path: Path) -> None:
    """The heading is the date the chapter began on, so a day that passes in its first turn is not in it."""
    day = {"minutes": 24 * 60, "span": "days", "reason": "the road"}
    db, tid = save(
        tmp_path,
        [words(n, 200) for n in range(1, 17)],
        [(8, "time_advanced", day), (9, "time_advanced", day)],
    )
    with db:
        novel = build(db, tid)
    dates = [format_date(date_of(d)) for d in range(3)]
    # Turn 8 and turn 9 each end a scene: 1 to 8, then 9 alone, which the open turns join.
    assert [(c.first_turn, c.date) for c in novel.chapters] == [(1, dates[0]), (9, dates[1])]
    assert (novel.first_date, novel.last_date) == (dates[0], dates[2])
    head = render(novel).split("## Chapter 1")[0]
    assert head.startswith("# ") and dates[0] in head and dates[2] in head


def test_novel_drops_odds_sentences() -> None:
    """Each sentence with an odds mark goes, whatever its style; every other word stays."""
    text = "The rope was wet. He could climb it (Agility 38%), or wait (no roll). Rain fell!"
    assert prose(text) == ["The rope was wet. Rain fell!"]
    assert prose(f"She breathed.\n\n{CHOICES}\n\nThe bell rang.") == ["She breathed.", "The bell rang."]
    assert prose("*He could run (Vigor no chance).* *Or not.*") == ["*Or not.*"]
    kept = "He paid 3 gp (no small sum). It was possible (barely)."
    assert prose(kept) == [kept]


def test_novel_knows_every_odds_mark_the_engine_prints() -> None:
    bands = [word for _, word in ODDS_BANDS] + ["no chance", "39%"]
    for mark in ["(no roll)"] + [f"({stat.capitalize()} {band})" for stat in STATS for band in bands]:
        assert ODDS_MARK.fullmatch(mark), mark


def test_novel_knows_every_notice_the_engine_prints() -> None:
    rolled = {"stat": "vigor", "outcome": "success_at_cost", "chance": 59, "complication": True}
    notices = [
        check_notice({**rolled, "bonuses": [["Giant's Grip", 5]]}),
        check_notice({"stat": "resolve", "outcome": "failure", "automatic": True}),
        reroll_notice({"outcome": "triumph"}),
        "***Vigor check: 39% chance, rolled 16: success***",  # Before D-080 the roll was shown.
    ]
    for notice in notices:
        assert NOTICE.fullmatch(notice), notice
        assert prose(f"He pulled. {notice} It gave.") == ["He pulled. It gave."]
    assert prose(f"He pulled.\n\n{notices[0]} {notices[2]}\n\nIt gave.") == ["He pulled.", "It gave."]
    assert prose("***Run!*** she said.") == ["***Run!*** she said."]


def test_novel_keeps_a_quote_before_an_odds_sentence() -> None:
    """The quote ends its own sentence, so only the choice after it goes."""
    assert prose('"Get up." He could stand (Vigor likely).') == ['"Get up."']
    assert prose("“Who sent you?” She could lie (Presence possible). Nobody spoke.") == [
        "“Who sent you?” Nobody spoke."
    ]


def test_novel_breaks_at_a_fallback_turn(tmp_path: Path) -> None:
    """The engine's stand-in text is a scene break, never story: one for a run of them, none at an edge."""
    texts = [
        "Stand-in one.",
        "Rain fell.",
        "Stand-in three.",
        "Stand-in four.",
        "It stopped.",
        "Stand-in six.",
    ]
    db, tid = save(tmp_path, texts, fallbacks=(1, 3, 4, 6))
    with db:
        text = render(build(db, tid))
    assert "Stand-in" not in text
    assert "Rain fell.\n\n* * *\n\nIt stopped." in text and text.count("* * *") == 1


def run(capsys: Any, *args: str) -> tuple[int, str]:
    capsys.readouterr()
    code = main(["chronicle", "--format", "novel", *args])
    return code, capsys.readouterr().out


def test_novel_command_prints_and_writes(tmp_path: Path, capsys: Any) -> None:
    db, _ = save(tmp_path, [f"Rain fell.\n\n{CHOICES}"])
    db.close()
    base = ("--db", str(tmp_path / "novel.db"), "--config", str(tmp_path / "none.toml"))
    code, out = run(capsys, *base)
    assert code == 0 and out.startswith("# ") and "## Chapter 1" in out and "Rain fell." in out
    path = tmp_path / "out" / "novel.md"
    code, said = run(capsys, *base, "--out", str(path))
    assert code == 0 and "1 chapter of" in " ".join(said.split())  # The console wraps long paths.
    assert path.read_text(encoding="utf-8") == out.rstrip("\n") + "\n"


@pytest.mark.parametrize("texts", [[], ["Stand-in."]])
def test_novel_with_nothing_to_tell(tmp_path: Path, capsys: Any, texts: list[str]) -> None:
    db, _ = save(tmp_path, texts, fallbacks=(1,))
    db.close()
    path = tmp_path / "novel.md"
    code, out = run(
        capsys, "--db", str(tmp_path / "novel.db"), "--config", str(tmp_path / "x.toml"), "--out", str(path)
    )
    assert code == 1 and "Nothing to tell yet." in out and not path.exists()
