"""The whole balance report of the rarer abilities (docs/specs/rare-abilities.md, MF4.S5; D-208).

The other rare scripts each measure their own slice's; this one plays all that act in a fight with one set of
kits, fights and seeds, and reads each result both ways: used in every fight, and at its real limit, which
shares what one use adds over the fights until the next, at one fight a day. Real use is the rule (D-208).
Run: `uv run python scripts/balance_rare.py --runs 800 --date 2026-12-24 --jobs 4 > <report>.md`.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from typing import NamedTuple

import balance_rare_field as field
import balance_rare_foes as foes
import balance_rare_story as story
import balance_sim as bench
import balance_talents as talents

from pantheon.engine.timeline import Rules
from pantheon.world.schemas import RareSkill

LINE = foes.LINE
KITS = ("Mind", "Death")
WAYS = tuple((kit, bold) for kit in KITS for bold in (False, True))


class Case(NamedTuple):
    ability: str
    part: str  # Which script plays it.
    key: str = ""  # What that script calls it.
    says: str = ""  # Which of its choices, if it is played more than one way.


CASES = (
    Case("pocket_embers", "talents"),
    Case("sweep_away", "foes", "Sweep Away"),
    Case("split_the_field", "foes", "Split the Field"),
    Case("turn_into_a_hare", "foes", "Turn into a Hare"),
    Case("stop_anything", "foes", "Stop Anything"),
    Case("swing_a_foe", "foes", "Swing a Foe"),
    Case("lead_the_dance", "foes", "Lead the Dance"),
    Case("one_law", "foes", "One Law (striking)", "striking"),
    Case("one_law", "foes", "One Law (guarding)", "guarding"),
    Case("borrow_a_body", "foes", "Borrow a Body"),
    Case("kneel", "foes", "Kneel"),
    *(
        Case(ability, "field", str(n), args.get("choice", "") if ability == "choose_the_weather" else "")
        for n, (ability, _, args, _) in enumerate(field.ABILITIES)
    ),
    Case("blood_kin", "story", "kin"),
    Case("bottle_a_foe", "story", "bottle elite", "an elite"),
    Case("call_a_miracle", "story", "miracle mend", "mend"),
    Case("call_a_miracle", "story", "miracle strike", "strike"),
)
# What the fights here cannot measure, and why.
APART = {
    "tree_road": "leaves the fight; a flight is no win",
    "false_death": "ends the fight with nobody beaten; no XP and no loot",
    "frozen_sleep": "works outside fights",
    "uncover_the_past": "works outside fights",
    "false_place": "works outside fights",
    "summon_colossus": "works outside fights",
    "ride_the_wind": "works outside fights",
    "send_your_shadow": "works outside fights",
    "move_a_wound": "works outside fights; it moves an Injury and never removes one",
    "take_a_memory": "works outside fights",
    "one_more_day": "works outside fights",
    "everyone_believes": "works outside fights",
    "perfect_poison": "works outside fights",
    "castle_until_dawn": "works outside fights",
}


def measure(args: tuple[Rules, Case | None, str, bool, int]) -> dict[str, float]:
    """Wins in each fight, over all four, and, where it was played, against an elite with two minions."""
    rules, case, kit, bold, runs = args
    if case is None or case.part == "foes":
        got = foes.measure((rules, kit, bold, case.key if case else None, runs))
    elif case.part == "talents":
        got = talents.measure(rules, talents.Row(case.ability, kit, "", bold=bold, rare=True), runs)
    elif case.part == "field":
        ability, before, args_, says = field.ABILITIES[int(case.key)]
        row = field.Row(ability, kit, bold, before, tuple(args_.items()), says)
        got = field.measure(rules, row, runs)
    else:
        rates = story.measure((rules, kit, bold, case.key, runs))
        got = dict(zip([*(s.id for s in talents.FIGHTS), "all"], rates, strict=True))
    return got


def share(skill: RareSkill) -> int:
    """The fights from one use to the next, at one fight a day. One that a full rest, a fight or its own rule
    brings back may be used in every fight."""
    return skill.every_days or 1


def report(rules: Rules, runs: int, date: str, jobs: int) -> str:
    assert rules.data.rare_skills is not None
    listed = {s.id: s for s in rules.data.rare_skills.skills}
    missing = set(listed) - {c.ability for c in CASES} - set(APART)
    assert not missing, missing
    work = [(rules, case, kit, bold, runs) for case in (None, *CASES) for kit, bold in WAYS]
    with ProcessPoolExecutor(jobs) as pool:
        got = {w[1:4]: g for w, g in zip(work, pool.map(measure, work), strict=True)}
    lines = [
        f"# All {len(listed)} rarer abilities, {date}",
        "",
        f"Written by `scripts/balance_rare.py` (MF4.S5, D-208), rules {bench._version()}: {runs} seeds a "
        f"fight, a level-{talents.kits.LEVEL} character on the affinity ruleset, no armour, rank 1 "
        "skills, two kits each played "
        "its own way and never guarding. A win that leaves the character Downed is not counted. The limit "
        f"is the Talents': {LINE:+.1%} wins over the four fights.",
        "",
        "- **In every fight**: what it adds to the fight it is used in.",
        "- **At its real limit**: the same, shared over the fights until it can be used again, at one fight "
        "a day. More fights a day only lower it.",
        "",
        "| Ability | Limit | " + " | ".join(f"{k}{', never guards' if b else ''}" for k, b in WAYS)
        + " | In every fight, most | At its real limit, most | Verdict |",
        "|---|---|" + "---|" * (len(WAYS) + 3),
    ]  # fmt: skip
    for case in CASES:
        skill = listed[case.ability]
        added = [got[case, k, b]["all"] - got[None, k, b]["all"] for k, b in WAYS]
        most, real = max(added), max(added) / share(skill)
        verdict = "too strong" if real > LINE else "ok" if most <= LINE else "ok at its limit only"
        lines.append(
            f"| {skill.name}{f' ({case.says})' if case.says else ''} | {skill.limit} | "
            + " | ".join(f"{a:+.1%}" for a in added)
            + f" | {most:+.1%} | {real:+.1%} | {verdict} |"
        )
    lines += ["", "**Not measured here**", ""]
    lines += [f"- {listed[i].name}: {why}." for i, why in APART.items()]
    mixed = [c for c in CASES if c.part == "foes"]
    lines += [
        "",
        "**One elite with two minions** (wins; not held to the limit)",
        "",
        "| Ability | " + " | ".join(f"{k}{', never guards' if b else ''}" for k, b in WAYS) + " |",
        "|---|" + "---|" * len(WAYS),
    ]
    for case in (None, *mixed):
        name = case.key if case else "None"
        rates = [f"{got[case, k, b][foes.MIXED]:.0%}" for k, b in WAYS]
        lines.append(f"| {name} | " + " | ".join(rates) + " |")
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=800)
    parser.add_argument("--date", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args(argv)
    print(report(bench.load_rules(), args.runs, args.date, args.jobs), end="")


if __name__ == "__main__":
    main()
