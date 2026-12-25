"""When written beats came due and closed, and how fast days passed, in playtest saves (read only).

Usage: uv run python scripts/adventure_ideas/measure_saves.py <save.db> [<save.db> ...]
"""

import json
import sqlite3
import sys

KINDS = ("beat_due", "beat_recorded", "beat_missed", "week_spent")


def report(path: str) -> None:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    columns = [row[1] for row in db.execute("pragma table_info(event)")]
    kind = next(c for c in columns if c in ("type", "kind"))
    turn = next(c for c in columns if "turn" in c)
    payload = next(c for c in columns if "payload" in c)
    print("==", path)
    minutes, marks = 0, []
    for at, name, text in db.execute(f"select {turn}, {kind}, {payload} from event order by seq"):
        data = json.loads(text)
        if name in KINDS:
            print("  turn", at, name, {k: data[k] for k in ("beat", "result", "outcome", "way") if k in data})
        elif name == "time_advanced":
            minutes += data.get("minutes", 0)
            if not marks or minutes // 1440 - marks[-1][1] >= 5:
                marks.append((at, minutes // 1440))
    last = db.execute(f"select max({turn}) from event").fetchone()[0]
    print("  (turn, day):", marks, "last turn", last, "day", minutes // 1440)
    db.close()


for save in sys.argv[1:]:
    report(save)
