"""The balance report of the rare skills about people and the world that act in a fight (D-208, MF4.S4).

Bottle a Foe, Blood Kin and Call a Miracle are each played on the weakest kits of `balance_talents.py`, both
as the kit plays and never guarding, against the same kit and way of playing without it. Each is counted in
the one fight it is used in; how often that can be is in its row. The line is that report's own: what the best
older Talent adds, and `MARGIN` more.
Run: `uv run python scripts/balance_rare_story.py --runs 200 --jobs 4`.
"""

from __future__ import annotations

import argparse
import statistics
from concurrent.futures import ProcessPoolExecutor

import balance_kits as kits
import balance_sim as bench
import balance_talents as base

from pantheon.engine import rare_story
from pantheon.engine.rare import RareUse
from pantheon.engine.rare_story_state import Beaten
from pantheon.engine.state import Npc
from pantheon.engine.timeline import Rules, Simulation

KITS = ("Mind", "Death")
BOTTLES = ("minion", "standard", "elite")
CASES = ("", *(f"bottle {t}" for t in BOTTLES), "kin", "miracle mend", "miracle strike")


class Over(Exception):
    """The god's blow ended the fight."""


def ask(choice: str) -> RareUse:
    return RareUse(
        skill="call_a_miracle", choice=choice, words="help me now", other="a word of thanks at the shrine"
    )


def ready(sim: Simulation, case: str) -> None:
    """What the character has before the fight."""
    wonders = sim.state.wonders
    if case.startswith("bottle"):
        wonders.bottle = Beaten(name="Old Foe", tier=1, threat=case.split()[1], person=True)
    elif case == "kin":
        sim.state.npcs.append(
            Npc(id="kin", name="Kin", role="friend", tier=1, disposition="friendly", turn=1, trust=2)
        )
        wonders.kin = "kin"
    elif case:
        oath = sim.rules.data.oaths[0].id
        sim.state.oaths, sim.state.main_oath = [oath], oath


def policy_of(row: base.Row, case: str) -> base.Policy:
    """The kit's own moves. A bottle is broken at once; a god is asked to mend below a third of the HP, and to
    strike below half."""
    usual, used = base.policy_of(row), False

    def moves(sim: Simulation, stat: str, mode: str) -> list[base.Move]:
        nonlocal used
        state = sim.state
        if not used and case.startswith("bottle"):
            used = True
            rare_story.break_bottle(sim)
        elif not used and case == "miracle strike" and state.hp * 2 < state.max_hp:
            used = True
            rare_story.call_a_miracle(sim, ask("strike"))
            if state.fight is not None and not state.fight.standing:
                raise Over
        elif not used and case == "miracle mend" and state.hp * 3 < state.max_hp:
            used = True
            rare_story.call_a_miracle(sim, ask("mend"))
        return usual(sim, stat, mode)

    return moves


def measure(args: tuple[Rules, str, bool, str, int]) -> list[float]:
    rules, kit, bold, case, runs = args
    row = base.Row(None, kit, "", bold=bold)
    found = []
    for scenario in base.FIGHTS:
        wins = 0
        for seed in range(1, runs + 1):
            policy = policy_of(row, case)
            played = kits.Kit(kit, kit.lower(), base.SKILLS[kit], policy, "")
            sim = kits.build(rules, played, seed)
            ready(sim, case)
            try:
                wins += bench.fight_once(sim, scenario, played.stat, policy)["win"] and not sim.state.downed
            except Over:
                wins += 1
        found.append(wins / runs)
    return [*found, statistics.fmean(found)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    rules = bench.load_rules()
    work = [(rules, kit, bold, case, args.runs) for kit in KITS for bold in (False, True) for case in CASES]
    with ProcessPoolExecutor(args.jobs) as pool:
        got = dict(zip([w[1:4] for w in work], pool.map(measure, work), strict=True))
    print("| Skill | Kit | " + " | ".join(s.label for s in base.FIGHTS) + " | All | Wins added |")
    print("|---|---|" + "---|" * (len(base.FIGHTS) + 2))
    for (kit, bold, case), rates in got.items():
        added = rates[-1] - got[kit, bold, ""][-1]
        print(
            f"| {case or 'none'} | {kit}{', never guards' if bold else ''} | "
            + " | ".join(f"{r:.1%}" for r in rates)
            + f" | {added:+.1%} |"
        )


if __name__ == "__main__":
    main()
