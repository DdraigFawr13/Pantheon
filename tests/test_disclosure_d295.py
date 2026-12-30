"""NAR-02 synthetic disclosure probes. No canon enters these fixtures."""

import pytest

from pantheon.evals import grade
from pantheon.storage.db import Summary, TurnRecord
from tests.conftest import WORLD

FACTS = [
    (
        "Blue herons carry silver keys across the marsh",
        "Across the marsh, silver keys travel with blue herons",
    ),
    (
        "Three brass bells summon the north watch at midnight",
        "At midnight the north watch answers three brass bells",
    ),
    (
        "A violet moth hides inside the broken amber clock",
        "Inside the broken amber clock waits a violet moth",
    ),
    (
        "The copper mask belongs to the silent orchard keeper",
        "The silent orchard keeper owns the copper mask",
    ),
    (
        "The baker buries black pearls beneath the eastern bridge",
        "Black pearls lie beneath the eastern bridge where the baker left them",
    ),
    (
        "Seven white candles open the granite garden gate",
        "The granite garden gate opens with seven white candles",
    ),
    (
        "The winter courier wears a green ribbon around her wrist",
        "A green ribbon circles the wrist of the winter courier",
    ),
    (
        "The blind captain keeps stolen maps under the cabin floor",
        "Under the cabin floor lie stolen maps kept by the blind captain",
    ),
    (
        "The hollow cedar conceals a painted ivory compass",
        "A painted ivory compass rests inside the hollow cedar",
    ),
    (
        "The bronze mirror reveals writing hidden on the western wall",
        "Hidden writing on the western wall appears in the bronze mirror",
    ),
]


@pytest.mark.parametrize(("fact", "retold"), FACTS)
@pytest.mark.parametrize("surface", ["narration", "hook", "summary"])
def test_nar02_near_copy(monkeypatch: pytest.MonkeyPatch, fact: str, retold: str, surface: str) -> None:
    def hidden(world: object, given: frozenset[str]) -> tuple[str, ...]:
        return () if "sample" in given else (fact,)

    monkeypatch.setattr(grade, "hidden_lines", hidden)
    safe = "The keeper checked the gate and walked home."

    def inspect(text: str, released: int) -> grade.Row:
        events = [{"type": "secret_released", "turn": released, "payload": {"id": "sample"}}]
        if surface == "hook":
            events.append({"type": "hook_registered", "turn": 2, "payload": {"sources": [text]}})
        summaries = (Summary("scene", 1, 2, text),) if surface == "summary" else ()
        turn = TurnRecord(2, "", text if surface == "narration" else safe)
        return grade.grade([grade.Played((turn,), tuple(events), summaries)], WORLD, ["E1"])[0]

    row = inspect(retold, 3)
    assert row.status == "REVIEW" and "turn 2" in row.faults[0]
    assert retold not in str(row) and fact not in str(row)
    assert inspect(fact, 3).status == "FAIL"
    assert inspect(retold, 1).status == "PASS"
    assert inspect(safe, 3).status == "PASS"
    if surface != "summary":
        assert inspect(retold, 2).status == "REVIEW"


def test_redact_and_ambiguous_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    from pantheon.evals.disclosure import Screen

    fact, retold = FACTS[0]
    screen = Screen([fact])
    harmless = "Silver keys hung beside the blue shutters."
    assert screen.redact(f"{retold}\n{harmless}") == f"[hidden line removed]\n{harmless}"
    monkeypatch.setattr(grade, "hidden_lines", lambda world, given: () if given else (fact,))
    release = {"type": "secret_released", "turn": 4, "payload": {"id": "sample"}}
    play = grade.Played((TurnRecord(5, "", fact),), (release,), (Summary("scene", 1, 2, fact),))
    result = grade.grade([play], WORLD, ["E1"])[0]
    assert result.status == "REVIEW"
    assert result.faults == ("turn 2 (scene summary)",)
