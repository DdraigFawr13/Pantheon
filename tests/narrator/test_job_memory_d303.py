"""Only synthetic labels here. Job progress, payment and expiry have different meanings."""

import pytest

from pantheon.memory.scenes import template


def summarize(kind: str, **payload: object) -> str:
    return template([{"type": kind, "turn": 4, "payload": payload}], 4, 4, 80)


@pytest.mark.parametrize("outcome,word", [("done", "paid"), ("failed", "failed"), ("lapsed", "expired")])
def test_job_closure(outcome: str, word: str) -> None:
    text = summarize("beat_recorded", job="dummy", name="Sample errand", outcome=outcome)
    assert "Sample errand" in text and word in text
    assert ("paid" in text) == (outcome == "done")


def test_proved_is_still_waiting_for_payment() -> None:
    text = summarize("job_progressed", name="Sample errand", proved=True)
    assert "Sample errand" in text and "awaiting payment" in text
    assert "paid" not in text
    assert "payment" not in summarize("job_progressed", name="Sample errand", proved=False)
    assert "paid" not in summarize("beat_recorded", name="Unrelated", outcome="done")


def test_same_chapter_closes_only_the_matching_job() -> None:
    events = [
        {"turn": 1, "type": "job_progressed", "payload": {"job": k, "proved": True, "name": k}}
        for k in ("A", "B")
    ]
    events.append(
        {
            "turn": 3,
            "type": "beat_recorded",
            "payload": {"job": "dummy", "beat": "A", "name": "A", "outcome": "done"},
        }
    )
    assert template(events, 1, 2, 80).count("awaiting payment") == 2
    result = template(events, 1, 3, 80)
    assert "A was paid" in result and "B is awaiting payment" in result
    assert result.count("awaiting payment") == 1
