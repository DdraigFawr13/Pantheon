"""The line on every skill card that says what the skill can really do (MF16.S3, D-251;
docs/specs/ability-text.md, "What it can do")."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from pantheon.engine.state import GameState
from pantheon.engine.traits import can_do
from pantheon.ui.cli import cards
from pantheon.ui.cli.app import main
from pantheon.ui.cli.skill_cards import CAN, IDEAS, skill_card
from pantheon.world import uses
from pantheon.world.loader import CanonError
from pantheon.world.schemas import Skill
from tests.test_rules_cards import BANNED, DATA, somebody
from tests.test_session import _affinity_fight
from tests.world.test_adapted import world

WAITING = Path(__file__).parent / "fixtures" / "skills_without_a_line.yaml"
WAIT: dict[str, list[str]] = yaml.safe_load(WAITING.read_text(encoding="utf-8"))
ROWS = {s.id: s for s in DATA.skills_on(True)}
SILENT = "knotted_spite"  # Retired (S9b), so no slice writes it a line; the list of those that wait is empty.


def offered(skill: Skill) -> bool:
    """Whether a character on the affinity rules can come to hold the skill, as D-251 counted them."""
    if skill.cut or skill.path or skill.evolution or skill.id in DATA.adapted.closed:
        return False
    return bool(skill.affinity) or skill.id in DATA.martial_affinities or skill.rarity == "common"


def shown(state: GameState, skill: str) -> str | None:
    card = skill_card(state, DATA, skill)
    assert card is not None, skill
    return dict(card.get("facts", [])).get(CAN)


def test_d251_every_skill_that_can_be_met_has_a_line_or_waits_for_its_slice() -> None:
    waits = [i for ids in WAIT.values() for i in ids]
    assert len(waits) == len(set(waits))
    assert [i for i, s in ROWS.items() if offered(s) and not s.can and i not in waits] == []
    assert [i for i in waits if ROWS[i].can or not offered(ROWS[i])] == [], "no longer waits: take it off"


def test_d251_a_line_is_one_short_sentence_of_its_own_with_no_number_and_no_result() -> None:
    lines = {i: s.can for i, s in ROWS.items() if s.can}
    assert len(set(lines.values())) == len(lines)
    results = re.compile(r"\d|\[\[|\b(HP|foes?|turns?|rolls?|chances?|damage|Prone|Blinded|hits? harder)\b")
    for skill, line in lines.items():
        assert line[0].isupper() and line.endswith(".") and line.count(".") == 1, (skill, line)
        assert len(line) <= 125, (skill, len(line))
        assert not (found := results.search(line) or BANNED.search(line)), (skill, found, line)


def test_d251_the_card_shows_the_line_on_the_affinity_rules_alone() -> None:
    frozen = ROWS["y_frost_lock"].can
    assert "sheath" in frozen
    assert shown(somebody(), "y_frost_lock") == frozen
    assert shown(somebody(ruleset="classes"), "y_frost_lock") is None
    # An attack, a skill with a card written by hand, and one whose rule the affinity rules changed.
    for skill in ("vent", "take_control", "spark_bolt"):
        assert shown(somebody(), skill) == ROWS[skill].can != "", skill
    assert shown(somebody(), SILENT) is None
    # What tricks read, with no card: empty for a skill that has no line, or that nobody knows.
    assert can_do(somebody(), DATA, "y_frost_lock") == frozen
    assert can_do(somebody(ruleset="classes"), DATA, "y_frost_lock") == ""
    assert [can_do(somebody(), DATA, i) for i in (SILENT, "no_such_skill", None)] == ["", "", ""]


def test_d251_the_line_reaches_the_screen_and_never_the_narrators_brief(tmp_path: Path, capsys: Any) -> None:
    """The turn's brief stays as short as it was (docs/specs/faster-turns.md, "The skill round")."""
    (base, _), page = _affinity_fight(tmp_path), tmp_path / "screen.json"
    assert main([*base, "screen", str(page)]) == 0
    screen = json.loads(page.read_text(encoding="utf-8"))
    told = [dict(c.get("facts", [])).get(CAN) for c in cards.shown_in(screen)]
    assert ROWS["y_douse"].can in told
    capsys.readouterr()
    assert main([*base, "begin", "I look around."]) == 0
    brief = capsys.readouterr().out
    assert "y_douse is Douse" in brief
    assert [s.id for s in ROWS.values() if s.can and s.can in brief] == []


def test_d251_a_slice_gives_its_lines_with_its_rules(tmp_path: Path) -> None:
    made = world(tmp_path, f"slice: t\ncan: {{{SILENT}: Does one new thing.}}\n")
    assert next(s for s in made.skills_on(True) if s.id == SILENT).can == "Does one new thing."


@pytest.mark.parametrize(
    ("text", "why"),
    [("can: {no_such_skill: A line.}", "no such skill"), ("can: {vent: A line.}", "vent: twice")],
)
def test_d251_a_line_for_no_skill_or_a_second_one_is_refused(tmp_path: Path, text: str, why: str) -> None:
    with pytest.raises(CanonError, match=why):
        world(tmp_path, f"slice: t\n{text}\n")


def test_d251_two_files_cannot_give_one_skill_a_line(tmp_path: Path) -> None:
    for name in ("a", "b"):
        (tmp_path / f"{name}.yaml").write_text("vent: A line.\n", encoding="utf-8")
    with pytest.raises(uses.UsesError, match="vent: twice"):
        uses.read(tmp_path)


def test_d254_the_when_row_does_not_forbid_the_ideas() -> None:
    """MF16.S4: a reader took "When: In a fight" to forbid the uses that the line suggests outside one."""
    state, silent = somebody(), []
    for skill in ROWS.values():
        card = skill_card(state, DATA, skill.id) if skill.can else None
        when = dict(card.get("facts", [])).get("When") if card else None
        if when is not None and not when.endswith(IDEAS):
            silent.append(skill.id)
        assert when is None or "Outside fights only" not in when
    assert len(silent) <= 1  # Only one that nobody uses: it works as long as they have it.
