"""How a companion changes fights (MF.S6, D-170): the same fights alone and beside each style.

    uv run python scripts/companion_sim.py --runs 8 --jobs 4

Every class and path loadout of `balance_sim.py` at Level 5 fights six groups of foes on seeds 1 to `--runs`.
Nobody gives orders. The owner chose a near equal whose fights grow to match, so each style's win rates should
sit near fighting alone: `--check` fails when a style's mean over the six fights is below alone, or more than
`BAND` points above it.
"""

from __future__ import annotations

import argparse
import copy
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import balance_sim as solo

from pantheon.engine.state import Companion, Npc, OwnStory
from pantheon.engine.timeline import Rules, Simulation

FIGHTS: dict[str, list[tuple[str, int]]] = {  # (threat, Tiers above the character)
    "3 minions": [("minion", 0)] * 3,
    "1 elite": [("elite", 0)],
    "3 standard": [("standard", 0)] * 3,
    "1 elite, 2 minions": [("elite", 0), ("minion", 0), ("minion", 0)],
    "2 elites": [("elite", 0)] * 2,
    "2 standard, a Tier above": [("standard", 1)] * 2,
}
ALONE = "alone"
WHO = (ALONE, "blade", "shield", "mender", "blade, trusted", "blade, trusted, bonded")
BAND = 15
POLICY = "path-first"  # As the role grades play every role but Control (D-112).
type Row = tuple[str, str, bool, int, float, bool]  # who, fight, won, exchanges, HP percent left, fell


def _fresh(built: Simulation, who: str) -> Simulation:
    sim = Simulation(built.state, copy.deepcopy(built.rng), built.rules, 2)
    if who != ALONE:
        word = "trusted" if "trusted" in who else "friendly"
        friend = {"id": "ally", "name": "Ally", "role": "sim", "tier": 1, "disposition": word, "turn": 1}
        sim.state.npcs.append(Npc.model_validate(friend))
        if "bonded" in who:  # Their story ended well (MF.S6b).
            sim.state.npcs[-1].story = OwnStory(id="sim", ended=[True] * 3)
        sim.state.companion = Companion(npc="ally", style=who.split(",")[0], since_day=0)
    return sim


def fight(sim: Simulation, foes: list[tuple[str, int]], stat: str) -> tuple[bool, int, float, bool]:
    solo._start(sim, solo._foes(sim, [{"threat": t, "gap": g} for t, g in foes]))
    count = 0
    while sim.state.fight is not None and not sim.state.downed and count < solo.EXCHANGE_CAP:
        solo.exchange(sim, solo.choose_move(sim, stat, POLICY), lambda: solo.choose_move(sim, stat, POLICY))
        count += 1
    won = any(t == "fight_ended" and p["result"] == "victory" for t, p in sim.events)
    fell = any(t == "companion_hurt" for t, _ in sim.events)
    return won, count, 100 * max(sim.state.hp, 0) / sim.state.max_hp, fell


def run_loadout(work: tuple[Rules, solo.Loadout, int]) -> list[Row]:
    rules, loadout, runs = work
    cls = rules.data.class_of(loadout.class_id)
    assert cls is not None
    rows: list[Row] = []
    for seed in range(1, runs + 1):
        built = solo.build(rules, loadout, seed)
        for who in WHO:
            for name, foes in FIGHTS.items():
                rows.append((who, name, *fight(_fresh(built, who), foes, cls.primary)))
    return rows


def wins(rows: list[Row], who: str, name: str | None = None) -> float:
    return 100 * statistics.mean(r[2] for r in rows if r[0] == who and name in (None, r[1]))


def render(rows: list[Row]) -> str:
    out = ["| Fight | " + " | ".join(WHO) + " |", "|---" * (len(WHO) + 1) + "|"]
    for name in FIGHTS:
        cells = []
        for who in WHO:
            mine = [r for r in rows if r[0] == who and r[1] == name]
            fell = f", falls {100 * statistics.mean(r[5] for r in mine):.0f} %" if who != ALONE else ""
            cells.append(f"{wins(rows, who, name):.0f} %, {statistics.mean(r[4] for r in mine):.0f} HP{fell}")
        out.append(f"| {name} | " + " | ".join(cells) + " |")
    means = [
        f"{wins(rows, who):.0f} %, {statistics.mean(r[3] for r in rows if r[0] == who):.1f} exchanges"
        for who in WHO
    ]
    return "\n".join([*out, "| All six | " + " | ".join(means) + " |"])


def problems(rows: list[Row]) -> list[str]:
    alone = wins(rows, ALONE)
    found = []
    for who in WHO[1:4]:  # Trust and a bond are rewards, so their rows have no bar.
        gap = wins(rows, who) - alone
        if not 0 <= gap <= BAND:
            found.append(f"{who}: {gap:+.1f} points from alone, outside 0 to {BAND}")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=8)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--every", type=int, default=1, help="only every Nth loadout, for a quick look")
    parser.add_argument("--check", action="store_true", help="exit 1 when a style leaves the band")
    args = parser.parse_args()
    rules = solo.load_rules()
    work = [(rules, loadout, args.runs) for loadout in solo.loadouts_for(rules.data)[:: args.every]]
    with ProcessPoolExecutor(args.jobs) as pool:
        rows = [row for part in pool.map(run_loadout, work) for row in part]
    print(f"{len(work)} loadouts x {args.runs} seeds, {len(rows) // len(WHO) // len(FIGHTS)} fights a cell\n")
    print(render(rows))
    found = problems(rows)
    print("\n" + ("\n".join(found) or "Every style is in the band."))
    return 1 if args.check and found else 0


if __name__ == "__main__":
    sys.exit(main())
