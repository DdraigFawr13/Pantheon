"""How much the rare skills that act on foes add to a fight (docs/specs/rare-abilities.md, MF4.S2, D-208).

Each is used once in every fight, at its best moment, on the kits and fights of `balance_talents.py`, both as
the kit plays and never guarding, against the same kit without it. The line is the one the Legendary Talents
are held to (`--line`, in points). One that works once a day or once a week is held to it all the same.
Run: `uv run python scripts/balance_rare_foes.py --runs 200 --date 2026-12-24 --jobs 4 > <report>.md`.
"""

from __future__ import annotations

import argparse
import statistics
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from typing import Any

import balance_kits as kits
import balance_sim as bench
import balance_talents as talents

from pantheon.engine import rare, rare_foes
from pantheon.engine.magic import guarding
from pantheon.engine.rare import RareUse
from pantheon.engine.state import WON, Foe
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool

LINE = 0.118  # `docs/playtests/talents-2026-12-24-legendary.md`.
MIXED = "mixed"  # Beside the four: an elite with two minions, for the skills that act on minions.
KITS = ("Mind", "Death")


Asked = dict[str, Any]  # What a use names beside the skill (`rare.RareUse`).


def _blow(sim: Simulation, foe: Foe) -> int:
    return next(i.damage_percent for i in sim.rules.data.combat.intents if i.id == foe.intent)


def _worst(sim: Simulation, foes: list[Foe]) -> Foe:
    return max(foes, key=lambda f: (f.threat == "elite", f.hits_left, _blow(sim, f)))


def _sweep(sim: Simulation, near: list[Foe]) -> Asked | None:
    return {} if any(f.threat == "minion" for f in near) else None


def _split(sim: Simulation, near: list[Foe]) -> Asked | None:
    return {"target": min(near, key=lambda f: f.hits_left).id} if len(near) > 1 else None


def _hare(sim: Simulation, near: list[Foe]) -> Asked | None:
    """At once: it wins against one foe, and buys turns against more."""
    return {"target": _worst(sim, near).id}


def _stop(sim: Simulation, near: list[Foe]) -> Asked | None:
    """On top of the kit's own move, once the worst foe is about to attack."""
    worst = _worst(sim, near)
    return {"target": worst.id} if _blow(sim, worst) else None


def _swing(sim: Simulation, near: list[Foe]) -> Asked | None:
    if len(near) < 2:
        return None
    held = max(near, key=lambda f: _blow(sim, f))
    return {"target": held.id, "other": _worst(sim, [f for f in near if f is not held]).id}


def _dance(sim: Simulation, near: list[Foe]) -> Asked | None:
    return {} if any(f.intent == "heavy" for f in near) else None


def _law(word: str) -> Callable[[Simulation, list[Foe]], Asked | None]:
    def wants(sim: Simulation, near: list[Foe]) -> Asked | None:
        doing = [f for f in near if (guarding(sim.rules.data, f) if word == "guarding" else _blow(sim, f))]
        return {"choice": word} if doing else None

    return wants


def _borrow(sim: Simulation, near: list[Foe]) -> Asked | None:
    worn = max(near, key=lambda f: (f.threat == "elite", _blow(sim, f)))
    others = [f for f in near if f is not worn]
    return {"target": worn.id, "other": min(others, key=lambda f: f.hits_left).id if others else ""}


def _borrow_on(sim: Simulation, near: list[Foe]) -> Asked:
    worn = next(f for f in near if f.own.get("rare_mine"))
    others = [f for f in near if f is not worn]
    return {"other": min(others, key=lambda f: f.hits_left).id if others else ""}


def _kneel(sim: Simulation, near: list[Foe]) -> Asked | None:
    return {}


ROWS: dict[str, tuple[str, Callable[[Simulation, list[Foe]], Asked | None], str]] = {
    "Sweep Away": ("sweep_away", _sweep, "at once, if there is a minion"),
    "Split the Field": ("split_the_field", _split, "at once, one foe on its own side"),
    "Turn into a Hare": ("turn_into_a_hare", _hare, "at once, on the worst foe, which it then leaves alone"),
    "Stop Anything": ("stop_anything", _stop, "on top of the first move that the worst foe attacks in"),
    "Swing a Foe": ("swing_a_foe", _swing, "at once, the foe with the worst blow"),
    "Lead the Dance": ("lead_the_dance", _dance, "at the first heavy blow shown"),
    "One Law (striking)": ("one_law", _law("striking"), "at the first blow shown; then it guards"),
    "One Law (guarding)": ("one_law", _law("guarding"), "at the first guard shown"),
    "Borrow a Body": ("borrow_a_body", _borrow, "at once, both turns"),
    "Kneel": ("kneel", _kneel, "at once"),
}


def _use(sim: Simulation, skill: str, asked: Asked) -> None:
    """Through the narrator's own tool, so what is measured is what is played."""
    done = apply_tool(
        sim, "fight_move", {"move": "rare", "stat": "resolve", "rare": {"skill": skill, **asked}}
    )
    assert done.accepted, done.reason


def play(sim: Simulation, scenario: bench.Scenario, kit: kits.Kit, row: str | None) -> tuple[bool, float]:
    if scenario.id == MIXED:
        foes = [
            {"name": n, "tier": max(1, sim.state.tier), "threat": t, "affinity": None, "person": True}
            for n, t in (("Foe 1", "minion"), ("Foe 2", "minion"), ("Foe 3", "elite"))
        ]
    else:
        foes = bench._foes(sim, (), scenario)
    bench._start(sim, foes)
    ready, turns = row is not None, 0
    if row is not None:
        sim.emit("rare_learned", {"skill": ROWS[row][0], "name": row, "rarity": "epic", "ready": True})
    while (fight := sim.state.fight) is not None and not sim.state.downed and turns < bench.EXCHANGE_CAP:
        turns += 1
        near = fight.reachable
        if row is not None and near:
            skill, wants, _ = ROWS[row]
            if skill == "borrow_a_body" and rare_foes.goes_on(sim.state, RareUse(skill=skill)):
                _use(sim, skill, _borrow_on(sim, near))
                continue
            wanted = wants(sim, near) if ready else None
            if wanted is not None:
                ready = False
                if (found := rare.row(sim.rules.data, skill)) is not None and found.takes == "free":
                    asked = {"rare": {"skill": skill, **wanted}}
                    bench.exchange(sim, [{**m, **asked} for m in _moves(sim, kit)], lambda: _moves(sim, kit))
                else:
                    _use(sim, skill, wanted)
                continue
        bench.exchange(sim, _moves(sim, kit), lambda: _moves(sim, kit))
    ended = [p["result"] for t, p in sim.events if t == "fight_ended"]
    return bool(ended) and ended[-1] in WON and not sim.state.downed, max(sim.state.hp, 0) / sim.state.max_hp


def _moves(sim: Simulation, kit: kits.Kit) -> list[dict[str, Any]]:
    """The kit's own moves, aimed at a foe within reach and not at a hare, and kept inside the law."""
    fight = sim.state.fight
    assert fight is not None
    found = [dict(m) for m in kit.policy(sim, kit.stat, "fight")]
    aims = [f.id for f in fight.reachable if not f.conditions.get("hare")] or [f.id for f in fight.reachable]
    for move in found:
        if "target" in move and move["target"] not in aims and aims:
            move["target"] = aims[0]
    guard = [
        {"move": "guard", "stat": kit.stat, "skill": kit.skills[1]},
        {"move": "guard", "stat": kit.stat},
    ]
    banned = fight.own_words.get("rare_law_on") if fight.own.get("rare_law") else None
    if not aims or banned == "striking":
        return guard
    if banned == "guarding":
        return [m for m in found if m["move"] != "guard"]
    return found


def measure(args: tuple[Rules, str, bool, str | None, int]) -> dict[str, float]:
    rules, name, bold, row, runs = args
    policy = talents.policy_of(talents.Row(None, name, "", bold=bold))
    kit = kits.Kit(name, name.lower(), talents.SKILLS[name], policy, "")
    found: dict[str, float] = {}
    left: list[float] = []
    for scenario in (*talents.FIGHTS, replace(talents.FIGHTS[1], id=MIXED)):
        wins = 0
        for seed in range(1, runs + 1):
            won, hp = play(kits.build(rules, kit, seed), scenario, kit, row)
            wins += won
            left.append(hp)
        found[scenario.id] = wins / runs
    return {
        **found,
        "all": statistics.fmean(found[s.id] for s in talents.FIGHTS),
        "hp": statistics.fmean(left),
    }


def report(rules: Rules, runs: int, date: str, jobs: int) -> str:
    work = [(rules, kit, bold, row, runs) for kit in KITS for bold in (False, True) for row in (None, *ROWS)]
    with ProcessPoolExecutor(jobs) as pool:
        got = list(pool.map(measure, work))
    base = {w[1:3]: g for w, g in zip(work, got, strict=True) if w[3] is None}
    lines = [
        f"# Rare skills that act on foes, {date}",
        "",
        f"Written by `scripts/balance_rare_foes.py` (MF4.S2, D-208), rules {bench._version()}: {runs} seeds "
        f"a fight, a level-{kits.LEVEL} character on the affinity ruleset, no armour, rank 1 "
        "skills. Each skill is used "
        f"once in every fight. One adds too much past {LINE:+.1%} wins over the four fights; the fight of an "
        "elite with two minions is shown beside them and not counted.",
        "",
        "| Skill | Kit | "
        + " | ".join(s.label for s in talents.FIGHTS)
        + " | All | Wins added | Elite and 2 minions | HP left | Verdict |",
        "|---|---|" + "---|" * (len(talents.FIGHTS) + 5),
    ]
    for (_, kit, bold, row, _), g in zip(work, got, strict=True):
        added = g["all"] - base[kit, bold]["all"]
        says = "" if row is None else "too much" if added > LINE else "ok"
        lines.append(
            f"| {row or 'None'} | {kit}{', never guards' if bold else ''} | "
            + " | ".join(f"{g[s.id]:.0%}" for s in talents.FIGHTS)
            + f" | {g['all']:.1%} | {added:+.1%} | {g[MIXED]:.0%} | {g['hp']:.0%} | {says} |"
        )
    lines += ["", "**When each is used.**", "", *(f"- {n}: {says}." for n, (_, _, says) in ROWS.items())]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--date", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args(argv)
    print(report(bench.load_rules(), args.runs, args.date, args.jobs), end="")


if __name__ == "__main__":
    main()
