"""Summarize one timing sample from stdin. No access to the Table or campaign files."""

import csv
import json
import sys
from collections.abc import Iterable
from statistics import median

# Successful observations requested, provisional target in milliseconds.
SAMPLES = {"tap": (30, 5000), "move": (50, 35000)}


def report(lines: Iterable[str]) -> dict[str, dict[str, int | float | None]]:
    reader = csv.reader(lines, strict=True)
    if next(reader, None) != ["kind", "status", "elapsed_ms"]:
        raise ValueError("Expected kind,status,elapsed_ms")
    times: dict[str, list[int]] = {key: [] for key in SAMPLES}
    failures = dict.fromkeys(SAMPLES, 0)
    for row in reader:
        error = ValueError(f"Invalid timing on line {reader.line_num}")
        if len(row) != 3:
            raise error
        kind, status, raw = row
        if kind not in SAMPLES or status not in {"ok", "failed"}:
            raise error
        if (raw or status == "ok") and (not raw.isascii() or not raw.isdecimal() or len(raw) > 12):
            raise error
        if status == "failed":
            failures[kind] += 1
        else:
            times[kind].append(int(raw))

    result = {}
    for kind, (required, target) in SAMPLES.items():
        values = sorted(times[kind])
        count = len(values)
        result[kind] = {
            "successes": count,
            "failures": failures[kind],
            "median_ms": median(values) if values else None,
            "p90_ms": values[(9 * count - 1) // 10] if values else None,
            "target_ms": target,
            "above_target": sum(v > target for v in values),
            "needed": max(required - count, 0),
        }
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(report(sys.stdin), indent=2))
    except (ValueError, csv.Error):
        sys.exit("Invalid timing CSV. See docs/TESTING.md for the accepted fields.")
