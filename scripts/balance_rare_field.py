"""The fight strength of the rarer abilities about time and ground (rare-abilities.md, MF4.S3; D-208).

Each is used on the first turn of every fight of `balance_talents.py`, on its kits and in both ways of playing
(as the kit does, and never guarding), against the same kit without it. The last columns share what it
adds over the fights from one use to the next. Nobody has measured how many fights a day holds, so they count
one a day, which flatters no ability. Under 800 runs, chance alone can carry a row over the line.
Run: `uv run python scripts/balance_rare_field.py --runs 800 --date 2026-12-24 --jobs 4 > <report>.md`.
"""

from __future__ import annotations

import argparse
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Any

import balance_kits as kits
import balance_sim as bench
import balance_talents as talents

from pantheon.engine import rare, rare_field
from pantheon.engine.rare import RareUse
from pantheon.engine.timeline import Rules, Simulation

KITS = ("Mind", "Death")
OLDER = tuple(r for r in talents.ROWS if r.older)


@dataclass(frozen=True)
class Row:
    ability: str | None
    kit: str
    bold: bool
    before: bool = False  # Used before the fight: a tie or the weather.
    args: tuple[tuple[str, str], ...] = ()
    says: str = ""


ABILITIES: tuple[tuple[str, bool, dict[str, str], str], ...] = (
    ("gathering_storm", False, {}, "used on the first turn"),
    ("fall_upward", False, {}, "the same, and guards as everyone falls"),
    ("falling_star", False, {}, "the same, and guards as it lands"),
    ("longest_night", False, {}, "the same, and never does the same thing twice while it lasts"),
    ("stop_time", False, {}, "the same: a guard, then two plain guards more"),
    ("wake_the_giant", False, {}, "the same"),
    ("spell_trigger", True, {"target": "hurt"}, "the kit's guard, tied to the first blow that hurts"),
    ("small_wish", False, {"choice": "chain_lightning"}, "Chain Lightning, on the first attack"),
    ("choose_the_weather", True, {"choice": "frost"}, "a hard frost: icy ground"),
    ("choose_the_weather", True, {"choice": "fog"}, "a thick fog: dark ground"),
    ("your_later_self", False, {}, "used on the first turn"),
    ("boundless_mana", False, {}, "used on the second turn, when some mana is spent"),
)


def policy(row: Row) -> talents.Policy:
    usual = talents.policy_of(talents.Row(None, row.kit, "", bold=row.bold))

    def moves(sim: Simulation, stat: str, mode: str) -> list[talents.Move]:
        fight = sim.state.fight
        assert fight is not None
        guard = [
            {"move": "guard", "stat": stat, "skill": talents.SKILLS[row.kit][1]},
            {"move": "guard", "stat": stat},
        ]
        found = usual(sim, stat, mode)
        if rare_field.still(sim.state) or rare_field.out_of_reach(sim.state):
            return guard
        if rare_field.falls_now(sim.state, sim.rules.data):
            return guard
        if (last := rare_field.last_act(sim.state)) is not None:
            other = [m for m in found if m["move"] != last]
            return [*other, *(guard if last != "guard" else found)]
        if sim.state.wish is not None:
            hit = {"move": "attack", "stat": stat, "target": fight.standing[0].id}
            return [hit | {"skill": sim.state.wish}, *found]
        return found

    return moves


def measure(rules: Rules, row: Row, runs: int) -> dict[str, float]:
    kit = kits.Kit(row.kit, row.kit.lower(), talents.SKILLS[row.kit], policy(row), row.says)
    found: dict[str, float] = {}
    left: list[float] = []
    for scenario in talents.FIGHTS:
        wins = 0
        for seed in range(1, runs + 1):
            sim = kits.build(rules, kit, seed)
            args = dict(row.args)
            if row.ability == "spell_trigger":
                args["choice"] = kit.skills[1]
            if row.ability is not None and row.before:
                use_free(sim, row.ability, **args)
            used = row.ability is None or row.before

            def play(
                sim: Simulation, stat: str, mode: str, args: dict[str, Any] = args
            ) -> list[talents.Move]:
                nonlocal used
                if not used and (row.ability != rare_field.MANA or sim.state.mana_spent):
                    used = True
                    assert row.ability is not None
                    use_free(sim, row.ability, **args)
                return kit.policy(sim, stat, mode)

            got = fight_once(sim, scenario, kit.stat, play)
            wins += got["win"] and not sim.state.downed
            left.append(got["hp"] / sim.state.max_hp)
        found[scenario.id] = wins / runs
    return {**found, "all": statistics.fmean(found.values()), "hp": statistics.fmean(left)}


def use_free(sim: Simulation, ability: str, **args: Any) -> None:
    """Use it whether or not the character knows it, right after a full rest."""
    if sim.state.fight is None:
        sim.emit("rare_swap_opened", {"spare": False})
    rare_field.HANDLERS[ability].use(sim, RareUse(skill=ability, **args))


def fight_once(sim: Simulation, scenario: bench.Scenario, stat: str, play: Any) -> dict[str, Any]:
    return bench.fight_once(sim, scenario, stat, play)


def _measure(args: tuple[Rules, Any, int]) -> dict[str, float]:
    rules, row, runs = args
    return talents.measure(rules, row, runs) if isinstance(row, talents.Row) else measure(rules, row, runs)


def every(rules: Rules, ability: str | None) -> int:
    """Fights from one use to the next, at one fight a day: the fewest, and so the harshest, count."""
    if ability is None:
        return 1
    row = rare.row(rules.data, ability)
    return row.every_days if row is not None and row.every_days else 1


def report(rules: Rules, runs: int, date: str, jobs: int = 1) -> str:
    plain = [Row(None, kit, bold) for kit in KITS for bold in (False, True)]
    mine = [
        Row(ability, kit, bold, before, tuple(args.items()), says)
        for ability, before, args, says in ABILITIES
        for kit in KITS
        for bold in (False, True)
    ]
    older = [*(talents.Row(None, k, "") for k in dict.fromkeys(r.kit for r in OLDER)), *OLDER]
    work = [(rules, row, runs) for row in (*plain, *mine, *older)]
    with ProcessPoolExecutor(jobs) as pool:
        got = list(pool.map(_measure, work))
    base = {(r.kit, r.bold): g for r, g in zip(plain, got, strict=False)}
    old = got[len(plain) + len(mine) :]
    old_base = {r.kit: g["all"] for r, g in zip(older, old, strict=True) if r.talent is None}
    best = max(g["all"] - old_base[r.kit] for r, g in zip(older, old, strict=True) if r.talent)
    names = {s.id: s.name for s in rules.data.rare_skills.skills} if rules.data.rare_skills else {}
    line = best + talents.MARGIN
    lines = [
        f"# Rarer abilities, time and ground, {date}",
        "",
        f"Written by `scripts/balance_rare_field.py` (MF4.S3, D-208), rules {bench._version()}: {runs} seeds "
        f"a fight, a level-{kits.LEVEL} character on the affinity ruleset, no armour, rank 1 "
        "skills. The limit is the "
        f"Talents': {line:+.1%} wins, {talents.MARGIN:.0%} past the best older Talent. A win that leaves the "
        "character Downed is not counted. At its limit shares what one adds over the fights from one use to "
        "the next, at one fight a day: nobody has measured the real count, and more fights only lower it.",
        "",
        "| Ability | Kit | "
        + " | ".join(s.label for s in talents.FIGHTS)
        + " | All | Wins added | HP left | At its limit | Verdict |",
        "|---|---|" + "---|" * (len(talents.FIGHTS) + 5),
    ]
    for row, g in zip([*plain, *mine], got, strict=False):
        added = g["all"] - base[row.kit, row.bold]["all"]
        share = added / every(rules, row.ability)
        verdict = "" if row.ability is None else "wins too much" if share > line else "ok"
        note = f" ({row.args[0][1]})" if row.args and row.ability == "choose_the_weather" else ""
        bold = ", never guards" if row.bold else ""
        lines.append(
            f"| {names.get(row.ability or '', 'None')}{note} | {row.kit}{bold} | "
            + " | ".join(f"{g[s.id]:.0%}" for s in talents.FIGHTS)
            + f" | {g['all']:.1%} | {added:+.1%} | {g['hp']:.0%} | {share:+.1%} | {verdict} |"
        )
    lines += ["", "**Policies.** The kit's own, and then:", ""]
    lines += [f"- {names.get(a, a)}: {says}." for a, _, _, says in ABILITIES]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--date", required=True)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args(argv)
    print(report(bench.load_rules(), args.runs, args.date, args.jobs), end="")


if __name__ == "__main__":
    main()
