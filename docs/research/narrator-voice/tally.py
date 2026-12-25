"""Average the blind readers' marks per voice: python docs/research/narrator-voice/tally.py"""

import json
from pathlib import Path
from statistics import mean

DATA = json.loads(Path(__file__).with_name("scores.json").read_text(encoding="utf-8"))
MARKS = ("consistent", "keep reading", "connect", "clear")

for number, readers in DATA["rounds"].items():
    for group in ("all", "neutral", "taste"):
        chosen = [r for r in readers.values() if group in ("all", r["reader"])]
        print(f"\nRound {number}, {group} readers ({len(chosen)})")
        # The plain voice was played twice: count both runs as one voice.
        orders = [r["order"].replace("r", "p") for r in chosen]
        for letter in sorted(set(orders[0])):
            at = [order.index(letter) for order in orders]
            marks = [mean(r["scores"][i][n] for r, i in zip(chosen, at, strict=True)) for n in range(4)]
            ranks = [r["overall"].index(i + 1) + 1 for r, i in zip(chosen, at, strict=True)]
            shown = ", ".join(f"{name} {mark:.1f}" for name, mark in zip(MARKS, marks, strict=True))
            print(f"  {DATA['letters'][letter].split(',')[0]:10} {shown}; ranks {ranks}")
