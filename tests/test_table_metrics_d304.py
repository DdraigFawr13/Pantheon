"""Aggregate phone timing samples without collecting player data."""

from io import StringIO

import pytest

from scripts.table_metrics import report

HEADER = "kind,status,elapsed_ms\n"


def test_timing_report_keeps_samples_separate() -> None:
    rows = ["tap,ok,5000\n"] * 27 + ["tap,ok,5100\n"] * 3
    rows += ["move,ok,10000\n"] * 25 + ["move,ok,36000\n"] * 25
    rows += ["tap,failed,90000\n", "move,failed,\n"]
    stats = report(StringIO(HEADER + "".join(reversed(rows))))
    assert stats["tap"] == dict(
        successes=30, failures=1, median_ms=5000, p90_ms=5000, target_ms=5000, above_target=3, needed=0
    )
    assert stats["move"] == dict(
        successes=50, failures=1, median_ms=23000, p90_ms=36000, target_ms=35000, above_target=25, needed=0
    )


def test_timing_report_incomplete_sample() -> None:
    stats = report(StringIO(HEADER + "tap,failed,\nmove,ok,25\n"))
    assert stats["tap"]["median_ms"] is None and stats["tap"]["p90_ms"] is None
    assert stats["tap"]["needed"] == 30 and stats["move"]["needed"] == 49


@pytest.mark.parametrize(
    "row",
    [
        "tap,ok,-1",
        "tap,ok,nan",
        "move,ok,",
        "tap,ok,5,private",
        "private,ok,5",
        "tap,private,1",
        "tap,failed,private",
    ],
)
def test_reject_malformed_data_without_echo(row: str) -> None:
    with pytest.raises(ValueError) as error:
        report(StringIO(HEADER + row))
    assert "private" not in str(error.value)


def test_reject_extra_columns() -> None:
    with pytest.raises(ValueError):
        report(StringIO("kind,status,elapsed_ms,note\n"))
