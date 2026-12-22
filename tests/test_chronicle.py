"""`pantheon chronicle`: the story so far, read from the save (GAME-03: it reports, never decides)."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.loot import format_cp
from pantheon.ui.cli.app import main
from tests.test_session import Game


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def run(capsys: Any, *args: str) -> tuple[int, str]:
    capsys.readouterr()
    code = main(list(args))
    return code, capsys.readouterr().out


def test_chronicle_needs_a_timeline(capsys: Any, tmp_path: Path) -> None:
    code, out = run(capsys, "chronicle", "--db", str(tmp_path / "g.db"), "--config", str(tmp_path / "x.toml"))
    assert code == 1 and "no timeline" in out


def test_chronicle_markdown_matches_the_playtest_shape(game: Game, capsys: Any) -> None:
    game.aftermath()
    code, out = run(capsys, "chronicle", "--db", str(game.db), "--config", str(game.config))
    assert code == 0, out
    assert out.startswith("# The chronicle of Wren")
    assert "Wayfinder" in out and "Hunter" in out and "sworn to" not in out  # No Oath yet (D-059).
    assert "### Turn 1" in out and "### Turn 2" in out
    assert "**Player:** [Narrate the aftermath.]" in out
    assert "The Ledger opened in Wren's head." in out
    assert "Oath sworn" not in out  # A new character swears none; the Ledger shows only engine events.
    assert "## Threads" in out and "- Open: Complication:" in out
    assert "## The tally" in out and "- Turns: 2" in out and "- XP earned:" in out
    assert "## The Ledger now" in out and "Purse:" in out


def test_chronicle_tally_counts_only_recorded_events() -> None:
    from pantheon.ui.chronicle import tally

    events = [
        {
            "type": "check_resolved",
            "payload": {"outcome": "triumph", "roll": 3, "stat": "intellect", "chance": 58},
        },
        {
            "type": "check_resolved",
            "payload": {"outcome": "failure", "roll": 90, "stat": "vigor", "chance": 40},
        },
        {"type": "check_resolved", "payload": {"outcome": "success", "stat": "vigor", "automatic": True}},
        {"type": "xp_gained", "payload": {"amount": 10, "reason": "the climb"}},
        {"type": "xp_gained", "payload": {"amount": 5, "reason": "the sack"}},
        {"type": "effect_applied", "payload": {"kind": "damage", "amount": 4, "reason": "a bite"}},
        {"type": "effect_applied", "payload": {"kind": "heal", "amount": 2, "reason": "a tonic"}},
        {"type": "fight_ended", "payload": {"result": "victory"}},
        {"type": "currency_changed", "payload": {"delta_cp": -14, "reason": "the toll"}},
    ]
    rows = dict(tally(events, 7))
    assert rows["Turns"] == "7" and rows["XP earned"] == "15" and rows["HP lost"] == "4"
    assert rows["Checks"] == "3 (1 triumph, 1 failure, 1 success)"
    assert rows["Best roll"] == "3 (intellect check at 58%)"
    assert rows["Fights"] == "1, 1 won" and rows["Coin"] == "-" + format_cp(14)
    assert dict(tally([], 0)) == {"Turns": "0", "XP earned": "0"}


def test_chronicle_html_is_a_page_written_to_a_file(game: Game, capsys: Any, tmp_path: Path) -> None:
    game.opening()
    out_path = tmp_path / "pages" / "chronicle.html"
    code, out = run(
        capsys,
        "chronicle",
        "--db",
        str(game.db),
        "--config",
        str(game.config),
        "--format",
        "html",
        "--out",
        str(out_path),
    )
    assert code == 0 and "1 turns of Wren" in out
    page = out_path.read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>") and "<title>Wren Chronicle</title>" in page
    assert 'id="t1"' in page and "The dark took her." in page
    # D-174: one script, which only turns chapters and keeps the reader's place. Nothing fetches or decides.
    assert page.count("<script") == 1 and "fetch(" not in page and "Math.random" not in page


def test_chronicle_page_opens_with_the_novel(tmp_path: Path) -> None:
    """MEM-05, D-174: chapters first, without dice, odds or typed lines; the turn record folds below, shut."""
    from pantheon.ui.chronicle import Chronicle, Entry
    from pantheon.ui.chronicle_page import render_html
    from pantheon.ui.novel import SCENE_BREAK, Chapter, Novel

    built = Chronicle(
        "abcd1234",
        "Wren",
        "Hunter",
        ["Debt: a favour"],
        [
            Entry(1, "[The game begins. Open with the fall.]", "She fell.", []),
            Entry(2, "I <climb>", "***Vigor check: likely, success***\n\nShe climbed.", ["10 XP"]),
        ],
        ["Find the rope"],
        [],
        "Purse: 3 sp",
        [("Turns", "2")],
    )
    told = ("She *fell* <far>.", SCENE_BREAK, "**Wren. Human.**\n**HP 70/70.**")
    story = Novel(
        "Wren",
        "1 Seedtide",
        "3 Seedtide",
        (Chapter(1, 1, "1 Seedtide", told, 1500), Chapter(2, 2, "3 Seedtide", ("She climbed.",), 1500)),
    )
    page = render_html(built, story)
    novel, record = page.split('id="record"')
    assert "1 Seedtide to 3 Seedtide" in novel
    assert "<p>She <em>fell</em> &lt;far&gt;.</p>" in novel
    assert "<strong>Wren. Human.</strong><br><strong>HP 70/70.</strong>" in novel
    assert SCENE_BREAK not in novel and novel.index('id="chapter-1"') < novel.index('id="chapter-2"')
    assert " hidden" not in novel.split("<main>")[1]  # With no script, every chapter still reads in order.
    for kept_below in ("check:", "I &lt;climb&gt;", "10 XP", "Purse:"):
        assert kept_below not in novel and kept_below in record
    assert "The game begins" not in page  # The game's own direction to the narrator is not the player's line.
    for fold in ("turns", "threads", "tally", "sheet"):
        assert f'<details id="{fold}">' in record


def test_chronicle_page_before_any_story(tmp_path: Path) -> None:
    from pantheon.ui.chronicle import Chronicle
    from pantheon.ui.chronicle_page import render_html
    from pantheon.ui.novel import Novel

    page = render_html(Chronicle("abcd", "Wren", "", [], [], [], [], ""), Novel("Wren", "1 S", "1 S", ()))
    assert "Nothing to tell yet." in page and "<select" not in page and 'id="turns"' in page
    assert 'class="chapter"' not in page  # The script takes any chapter to have a menu entry.


def test_chronicle_escapes_prose_and_keeps_notices() -> None:
    from pantheon.ui.chronicle import _paragraphs

    page = _paragraphs("Wren <thought> of the sea.\n\n***Nothing rolled.***")
    assert page == '<p>Wren &lt;thought&gt; of the sea.</p>\n<p class="notice">Nothing rolled.</p>'
