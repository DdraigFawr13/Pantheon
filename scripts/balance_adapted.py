"""The balance report over all of MF7 (S10, D-216; docs/specs/pathfinder.md).

Every ability of MF7 with a use in a fight is played in the kit it joins and in the same kit without it, in
the seven fights of `FIGHTS`. A verdict is `balance_kits.py`'s own (D-199). The Talents have their own report
(`balance_talents.py --only s5` and `--only s11`).

`mixes` plays characters with one, two and three affinities. Each has the basic attack and ward of each of
its affinities, and then also those skills of MF7 that help it, each used when that skill's own kit would. One
stat serves for all, that of the affinity whose attack is the best.

A level-2 character, rank 1 skills, no armour. A Rare needs an affinity of 50, which nobody has at Level 2, so
its row says what it adds and not what is met there. Each part prints its section:
`uv run python scripts/balance_adapted.py S2 --runs 200 --jobs 4`, and so on.
"""

from __future__ import annotations

import argparse
import random
import statistics
from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import combinations

import balance_kits as kits
import balance_sim as bench
from kit_base import Kit, Move, first, guard, heavy, hit, once
from own_kits import (
    adapted_rares,
    adapted_s2,
    adapted_s3,
    adapted_s6,
    adapted_s7,
    adapted_s11,
    adapted_s12,
    adapted_weapons,
)

from pantheon.engine import answers
from pantheon.engine.state import WON, Creature
from pantheon.engine.timeline import Rules, Simulation

FIGHTS = {
    "3 minions": ("minion",) * 3,
    "1 elite": ("elite",),
    "2 standard": ("standard",) * 2,
    "3 standard": ("standard",) * 3,
    "4 minions": ("minion",) * 4,
    "1 elite, 2 minions": ("elite", "minion", "minion"),
    "2 elites": ("elite",) * 2,
}
MIXED = ("3 minions", "1 elite", "3 standard", "1 elite, 2 minions")  # Those the mixes are played in.
PAIR = "2 elites"  # The fight of the line for too strong (MF16.S17, D-251).
SLICES = {
    "S2": adapted_s2, "S3": adapted_s3, "S6": adapted_s6, "S7": adapted_s7, "S11": adapted_s11,
    "S12": adapted_s12,
}  # fmt: skip
TODAY = {k.affinity: k for k in kits.KITS if k.today}
AT_ONCE = 20  # Seeds a worker plays before it hands back.
TRIED = 10_001  # The first of the seeds on which a mix finds out which skills help it.
# Not played in a mix. Call Lightning alone is a wasted turn: it pays by the guarding afterwards, a whole way
# to play. Lend Luck's kit walks a path, and a mix walks none: Hidden alone wins about 97 %, which would hide
# what a skill adds.
LEFT_OUT = ("call_lightning", "lend_luck")

Row = dict[str, float]


# One kit ----------------------------------------------------------------------------------------------------


def _moves(kit: Kit, sim: Simulation) -> list[Move]:
    """The kit's moves, then a plain attack and a plain guard, for when the engine refuses them."""
    fight, stat = sim.state.fight, kit.stat
    assert fight is not None
    plain = [{"move": "attack", "stat": stat, "target": first(sim).id}] if fight.reachable else []
    return [*once(sim, kit.policy(sim, stat, "fight")), *plain, {"move": "guard", "stat": stat}]


def won(sim: Simulation, kit: Kit, threats: Sequence[str], affinity: str | None = None) -> bool:
    """One fight. A second move, and the answer a roll asks for, belong to the turn they come in."""
    foes = [
        {"name": f"Foe {n}", "tier": sim.state.tier, "threat": t, "affinity": affinity, "person": True}
        for n, t in enumerate(threats, 1)
    ]
    bench._start(sim, foes)
    turns = 0
    while sim.state.fight is not None and not sim.state.downed and turns < bench.EXCHANGE_CAP:
        bench._play(sim, _moves(kit, sim))
        same = sim.state.fight is not None and (sim.state.fight.extra_move or answers.asked(sim.state))
        turns += not same
    return any(t == "fight_ended" and p["result"] in WON for t, p in sim.events)


def _wins(rules: Rules, kit: Kit, seeds: Sequence[int], fights: Sequence[str], affinity: str | None) -> Row:
    row = dict.fromkeys(fights, 0.0)
    for seed in seeds:
        built = kits.build(rules, kit, seed)
        if affinity is not None:  # What Take Its Shape can turn into.
            built.state.creatures["shape"] = Creature(name="Shape", tier=1, affinity=affinity, down=1, met=1)
        fresh = bench.fresh_copies(built)
        for fight in fights:
            row[fight] += won(fresh(), kit, FIGHTS[fight], affinity)
    return row


def _named(work: tuple[Rules, str, Sequence[int], Sequence[str], str | None]) -> Row:
    """A policy can't be sent to a worker, which finds or makes the kit again by its name."""
    rules, name, *rest = work
    return _wins(rules, find(name), *rest)


def play(
    pool: ProcessPoolExecutor,
    rules: Rules,
    names: Iterable[str],
    runs: int,
    fights: Sequence[str] = tuple(FIGHTS),
    affinity: str | None = None,
    start: int = 1,
) -> dict[str, Row]:
    """The share of each fight that each kit wins over `runs` seeds."""
    rows = {name: dict.fromkeys(fights, 0.0) for name in names}
    chunks = [range(s, min(s + AT_ONCE, start + runs)) for s in range(start, start + runs, AT_ONCE)]
    work = [(rules, name, c, fights, affinity) for name in rows for c in chunks]
    for (_, name, *_), got in zip(work, pool.map(_named, work), strict=True):
        for fight, n in got.items():
            rows[name][fight] += n / runs
    return rows


def _columns(work: tuple[Rules, str, int]) -> Row:
    rules, name, runs = work
    return kits.measure(rules, find(name), runs)


def find(name: str) -> Kit:
    if name.startswith(MIX):
        names, _, used = name.removeprefix(MIX).partition(USING)
        return mix(names.split(" + "), used.split(", ") if used else [])
    return EVERY[name]


EVERY = {
    k.name: k
    for k in (
        *kits.KITS, *adapted_weapons.BASES, *adapted_weapons.KITS, *adapted_rares.KITS,
    )
}  # fmt: skip


def base_of(kit: Kit) -> Kit:
    return EVERY[kit.against] if kit.against else TODAY[kit.affinity]


# Two and three affinities -----------------------------------------------------------------------------------

MIX, USING = "Mix of ", ", using "


def _added(kit: Kit) -> str:
    """The one skill of MF7 that the kit has and the kit it joins has not."""
    return next(s for s in reversed(kit.skills) if s not in base_of(kit).skills)


def _plays() -> dict[str, tuple[Kit, frozenset[str]]]:
    """Each MF7 skill below Rare: the first kit that plays it, and the affinities it needs."""
    needs = {s.id: frozenset(a for a in (s.affinity, s.joins) if a) for s in bench.load_rules().data.skills}
    found: dict[str, tuple[Kit, frozenset[str]]] = {}
    for module in SLICES.values():
        for kit in module.KITS:
            if kit.aside and not kit.against:
                continue
            skill = _added(kit)
            if skill not in LEFT_OUT:
                found.setdefault(skill, (kit, needs[skill]))
    return found


PLAYS = _plays()
BEST = (  # By the wins of their rows of today over the fights of `MIXED`; a mix attacks with its first.
    "growth", "binding", "flame", "iron", "stone", "beast", "blood", "spirit", "light", "storm", "mind",
    "shadow", "death", "tide", "frost", "wind", "space", "life", "song",
)  # fmt: skip


def opens(affinities: Sequence[str]) -> list[str]:
    """The skills of MF7 that a character with these affinities can learn."""
    several = len(affinities) > 1
    return [s for s, (_, needs) in PLAYS.items() if needs <= set(affinities) and (needs or several)]


def mix(affinities: Sequence[str], used: Sequence[str]) -> Kit:
    """A character with these affinities and their basic skills, who uses these of MF7."""
    mine = sorted(affinities, key=BEST.index)
    today, lead = [TODAY[a] for a in mine], TODAY[mine[0]]
    wards = [w for k in today for w in k.skills[1:]]

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        asked = [(s, PLAYS[s][0]) for s in used if s != "four_seasons"]
        plays = [m for s, k in asked for m in k.policy(sim, stat, mode) if m.get("skill") == s]
        blows = [m for m in plays if m["move"] == "attack"]
        stops = [m for m in plays if m["move"] != "attack"]
        if heavy(sim):
            stops += [guard(stat, w) for w in wards]
        elif sim.state.fight.exchange % 2 == 0:  # With many wards to choose from it would never attack.
            stops = []
        return [*stops, *blows, *(hit(sim, stat, k.skills[0]) for k in today)]

    name = f"{MIX}{' + '.join(mine)}{USING * bool(used)}{', '.join(used)}"
    skills = tuple(dict.fromkeys((*(s for k in today for s in k.skills), *used)))
    made = replace(
        lead, name=name, skills=skills, policy=moves, today=False, rested="healing_berries" in used
    )
    return replace(adapted_s12._seasons(made), name=name) if "four_seasons" in used else made


def chosen(pool: ProcessPoolExecutor, rules: Rules, drawn: Sequence[Sequence[str]], runs: int) -> list[Kit]:
    """Each mix with those skills of MF7 that help it: each is tried alone, on seeds of its own."""
    plain = {tuple(m): mix(m, []).name for m in drawn}
    alone = {(tuple(m), s): mix(m, [s]).name for m in drawn for s in opens(m)}
    rows = play(pool, rules, [*plain.values(), *alone.values()], runs, MIXED, start=TRIED)
    total = {name: sum(row.values()) for name, row in rows.items()}
    return [
        mix(m, [s for s in opens(m) if total[alone[tuple(m), s]] > total[plain[tuple(m)]]]) for m in drawn
    ]


# The report -------------------------------------------------------------------------------------------------


def _changes(without: Row, row: Row) -> str:
    return " | ".join(f"{100 * without[f]:.0f} to {100 * row[f]:.0f}" for f in row)


def abilities(
    pool: ProcessPoolExecutor, rules: Rules, several: Sequence[Kit], runs: int, affinity: str | None = None
) -> list[str]:
    """One row an ability: its wins without it and with it, and whether its kit holds."""
    names = dict.fromkeys(n for k in several for n in (base_of(k).name, k.name))
    rows = play(pool, rules, names, runs, affinity=affinity)
    held = dict(zip(names, pool.map(_columns, [(rules, n, runs) for n in names]), strict=True))
    lines = [f"| Ability | {' | '.join(FIGHTS)} | Holds |", f"|{'---|' * (len(FIGHTS) + 2)}"]
    for k in several:
        base = base_of(k)
        wrong = kits.problems(replace(k, aside=False), held[k.name], held[base.name])
        lines.append(
            f"| {k.name} | {_changes(rows[base.name], rows[k.name])} | {'; '.join(wrong) or 'yes'} |"
        )
    return lines


def some_mixes(size: int, most: int) -> list[tuple[str, ...]]:
    """All mixes of this many affinities, or `most` of them drawn with a fixed seed."""
    every = list(combinations(BEST, size))
    return every if len(every) <= most else random.Random(size).sample(every, most)


def mixes(pool: ProcessPoolExecutor, rules: Rules, size: int, most: int, runs: int) -> list[str]:
    """Mixes of this size, with basic skills alone and with those of MF7 that help; then the ends."""
    drawn = some_mixes(size, most)
    pairs = [
        (mix(k, []).name, new.name) for k, new in zip(drawn, chosen(pool, rules, drawn, 40), strict=True)
    ]
    shown = (*MIXED, PAIR)
    rows = play(pool, rules, [name for pair in pairs for name in pair], runs, shown)
    lines = [f"**{size} affinit{'y' if size == 1 else 'ies'}**, {len(drawn)} drawn, {runs} seeds each.", ""]
    lines += [f"| | {' | '.join(shown)} |", f"|{'---|' * (len(shown) + 1)}"]
    for n, label in enumerate(("Basic skills", "With MF7's too")):
        mean = [statistics.fmean(rows[p[n]][f] for p in pairs) for f in shown]
        lines.append(f"| {label} | {' | '.join(f'{m:.1%}' for m in mean)} |")
    gain = {new: sum(rows[new].values()) - sum(rows[old].values()) for old, new in pairs}
    top = sorted(pairs, key=lambda p: -gain[p[1]])
    over = [p for p in top if rows[p[1]][PAIR] > max(kits.MOST_PAIR, rows[p[0]][PAIR])]
    too_strong = f"Over {kits.MOST_PAIR:.0%} against {PAIR}, by MF7"
    for title, some in (("The 6 that gain most", top[:6]), (too_strong, over)):
        if not some:
            lines += ["", f"{title}: none."]
            continue
        lines += ["", f"{title}:", "", f"| Mix | {' | '.join(shown)} |", f"|{'---|' * (len(shown) + 1)}"]
        lines += [f"| {new.removeprefix(MIX)} | {_changes(rows[old], rows[new])} |" for old, new in some]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=[*SLICES, "rares", "weapons", "shape", "mixes"])
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--size", type=int, default=2, help="affinities in a mix")
    parser.add_argument("--most", type=int, default=40, help="mixes drawn")
    parser.add_argument("--only", default="", help="these rows alone, by name, with | between")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    rules = bench.load_rules()
    with ProcessPoolExecutor(args.jobs) as pool:
        if args.part == "mixes":
            lines = mixes(pool, rules, args.size, args.most, args.runs)
        elif args.part == "shape":
            lines = abilities(pool, rules, [EVERY["Take Its Shape"]], args.runs, "flame")
        else:
            some = {"rares": adapted_rares, "weapons": adapted_weapons, **SLICES}[args.part].KITS
            only = args.only.split("|") if args.only else [k.name for k in some]
            lines = abilities(
                pool, rules, [k for k in some if k.name in only and (k.against or not k.aside)], args.runs
            )
    print("\n".join(lines))


if __name__ == "__main__":
    main()
