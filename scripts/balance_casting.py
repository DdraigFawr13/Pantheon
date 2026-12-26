"""The fight strength of spells cast over two turns (docs/specs/casting-times.md, MF5; D-210).

Each spell is played in a small kit: an attack, a guard for a heavy blow, and the spell, cast whenever the
engine allows it (a wall once a fight). The kit without the long version is what the others are held against.
The long version is begun always, or only when it is worth it (`worth`), and a heavy blow shown while it
builds is met with a guard, or ignored. The target (D-210): when worth it, in the better of those two ways,
within 5 points of wins of the short one in every fight; it may win by more only from an ambush.
Run: `uv run python scripts/balance_casting.py --runs 400 --date 2026-12-24 --jobs 4 > <report>.md`.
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

from pantheon.engine import casting
from pantheon.engine.state import WON
from pantheon.engine.timeline import Rules, Simulation

LIMIT = 0.05
CAP = 40
SPELLS = {  # The kit's attack, and its guard: those of the affinity's first kit in `balance_kits.py`.
    "cold_wave": ("rime_dart", "frost_shell"),
    "rolling_thunder": ("spark_bolt", "static_skin"),
    "crashing_winds": ("hard_gust", "lee_side"),
    "grasping_roots": ("thorn_spray", "barkskin"),
    "circling_pack": ("rending_claws", "thick_hide"),
    "noonfall": ("glare", "bright_ward"),
    "gutter": ("cinder_shot", "ember_mantle"),
    "floodmark": ("water_lash", "tideward"),
    "earthen_rampart": ("rock_fist", "granite_hide"),
    "send_them_all": ("tempered_edge", "iron_skin"),
    "lights_going_out": ("pinch_of_night", "veil_of_soot"),
    "sanctuary": ("lifesear", "hearthward"),
    "hands_of_the_dead": ("grave_chill", "grave_shroud"),
    "waking_dream": ("dread_word", "foreseen_blow"),
    "everybody_down": ("cracking_note", "steady_note"),
    "written_ring": ("knotted_spite", "debt_ward"),
    "maze_of_doors": ("rend", "bent_path"),
    "bloodbind": ("blood_lash", "thick_blood"),
    "name_the_guest": ("y_ghost_touch", None),
    "stand_still": ("slow_motion", "slow_air"),
}
# Their short version, cast whenever it can be, wins less than the attack does, so these kits never cast it:
# they are held against the kit without the spell.
LEFT_OUT = ("sanctuary", "hands_of_the_dead", "waking_dream", "maze_of_doors", "bloodbind")
# When it is worth it, beyond two foes in reach and no heavy blow shown (`worth`).
FOES = {"hands_of_the_dead": 3, "waking_dream": 3, "maze_of_doors": 3, "bloodbind": 3}  # A crowd.
HEALS = {"sanctuary": 30}  # The percent of HP lost that makes it worth it.
SCARES = ("lights_going_out",)  # It needs a foe that can be scared off: no elite.
WALLS = ("earthen_rampart",)  # Two turns of shelter pay against an elite; weaker foes fall sooner to attacks.
TOUGH = ("maze_of_doors",)  # The same, against foes that are all minions.
FIGHTS = {
    "1 standard": ("standard",),
    "3 minions": ("minion",) * 3,
    "1 elite": ("elite",),
    "2 standard": ("standard",) * 2,
    "3 standard": ("standard",) * 3,
    "elite, 2 standard": ("elite", "standard", "standard"),
    "2 elites": ("elite",) * 2,
    "elite, a tier up": ("elite+",),
}


@dataclass(frozen=True)
class Way:
    name: str
    long: str = ""  # When the long version is begun: "", "always" or "worth".
    hold: bool = True  # Guard while it builds and a heavy blow is shown.
    ambush: bool = False


WAYS = (
    Way("Short"),
    Way("Long, always", "always"),
    Way("Long when worth it, held", "worth"),
    Way("Long when worth it, not held", "worth", hold=False),
    Way("Short, from an ambush", ambush=True),
    Way("Long, from an ambush", "always", ambush=True),
)


def worth(sim: Simulation, spell: str) -> bool:
    """No heavy blow about to land on the caster, and foes enough: two, or three where a spell needs a
    crowd. The constants above say what more some of them wait for."""
    fight = sim.state.fight
    assert fight is not None
    if spell in HEALS and sim.state.wounds * 100 < HEALS[spell] * sim.state.max_hp:
        return False
    threats = {f.threat for f in fight.reachable}
    if spell in SCARES and threats == {"elite"}:
        return False
    if (spell in WALLS and "elite" not in threats) or (spell in TOUGH and threats == {"minion"}):
        return False
    enough = len(fight.reachable) >= FOES.get(spell, 2)
    return enough and not any(f.intent == "heavy" for f in fight.reachable)


def moves(sim: Simulation, spell: str, stat: str, way: Way, used: bool) -> list[dict[str, Any]]:
    """The kit's moves for this turn, best first; the engine takes the first it does not refuse."""
    fight, (attack, ward) = sim.state.fight, SPELLS[spell]
    assert fight is not None
    form = next(s.form for s in sim.rules.data.skills if s.id == spell)
    rule = sim.rules.data.form_rule(form)
    assert rule is not None
    target = {"target": [*fight.reachable, *fight.standing][0].id, "stat": stat}
    plain = {"move": "guard", "stat": stat}
    guard = [*([{**plain, "skill": ward}] if ward else []), plain]
    hits = [{"move": "attack", "skill": attack, **target}, {"move": "attack", **target}]
    big = {"move": rule.move, "skill": spell, **target}
    heavy = any(f.intent == "heavy" for f in fight.reachable)
    if casting.building(sim.state) is not None:
        held = guard if heavy and way.hold and casting.holds_left(sim.state) else []
        return [*held, big | {"long": "finish"}, *guard]
    done = spell in fight.long_used
    begins = not done and (way.long == "always" or (way.long == "worth" and worth(sim, spell)))
    if begins:
        return [big | {"long": "begin"}, *hits, *guard]
    if heavy:
        return [*guard, *hits]
    casts = spell not in LEFT_OUT and (form != "wall" or not used)
    first = [big] if casts else []  # A second wall would only be more guarding.
    return [*first, *hits, *guard]


def play(sim: Simulation, threats: Sequence[str], spell: str, stat: str, way: Way) -> dict[str, float]:
    foes = [
        {"name": f"Foe {n}", "tier": 1 + t.endswith("+"), "threat": t.rstrip("+"), "person": True}
        for n, t in enumerate(threats, 1)
    ]
    bench.apply_tool(sim, "start_fight", {"foes": foes, "reason": "balance sim", "ambush": way.ambush})
    turns, begun = 0, len(sim.events)
    while sim.state.fight is not None and not sim.state.downed and turns < CAP:
        used = any(t == "skill_spent" and p["skill"] == spell for t, p in sim.events[begun:])
        bench._play(sim, moves(sim, spell, stat, way, used))
        turns += 1
    won = any(t == "fight_ended" and p["result"] in WON for t, p in sim.events)
    ends = [p["why"] for t, p in sim.events if t == "casting_ended"]
    return {
        "win": float(won and not sim.state.downed),
        "hp": max(sim.state.hp, 0) / sim.state.max_hp,
        "turns": turns,
        "landed": ends.count("landed"),
        "broken": ends.count("broken"),
    }


def measure(rules: Rules, spell: str, runs: int, ways: Sequence[Way] = WAYS) -> dict[str, Any]:
    """{way: {fight: the mean of each number}} for one spell, every way on the same seeds."""
    affinity = next(s.affinity for s in rules.data.skills if s.id == spell)
    stat = rules.data.affinity_rules.stat_of[affinity or ""]
    skills = tuple(s for s in (*SPELLS[spell], spell) if s is not None)
    kit = kits.Kit(spell, affinity or "", skills, lambda *_: [], "", stat=stat)
    got: dict[str, dict[str, list[dict[str, float]]]] = {w.name: {f: [] for f in FIGHTS} for w in ways}
    for seed in range(1, runs + 1):
        fresh = bench.fresh_copies(kits.build(rules, kit, seed))
        for way in ways:
            for name, threats in FIGHTS.items():
                got[way.name][name].append(play(fresh(), threats, spell, stat, way))
    return {
        way: {f: {k: statistics.fmean(r[k] for r in rows) for k in rows[0]} for f, rows in fights.items()}
        for way, fights in got.items()
    }


def _measure(args: tuple[Rules, str, int]) -> dict[str, Any]:
    return measure(*args)


def over(found: dict[str, Any]) -> list[str]:
    """The fights in which the long version, when worth it, is over the limit from the short one."""
    ways = [found[w.name] for w in WAYS if w.long == "worth"]
    short = found[WAYS[0].name]
    best = {f: max(w[f]["win"] for w in ways) - short[f]["win"] for f in FIGHTS}
    return [f"{f} {gap:+.0%}" for f, gap in best.items() if abs(gap) > LIMIT]


def _rules_of_use(names: dict[str, str]) -> str:
    """What more than two foes some spells wait for, and which short versions are never cast."""

    def said(spells: Sequence[str]) -> str:
        return ", ".join(names[s] for s in spells)

    return (
        f"Three foes or more: {said(list(FOES))}. After losing {HEALS['sanctuary']} % HP: "
        f"{said(list(HEALS))}. With a foe that is no elite: {said(SCARES)}. With an elite: {said(WALLS)}. "
        f"Not against minions alone: {said(TOUGH)}. The short version of {said(LEFT_OUT)} wins less than "
        "plain attacks when it is cast whenever it can be, so `Short` there is the kit without the spell. "
    )


def report(rules: Rules, runs: int, date: str, jobs: int = 1) -> str:
    with ProcessPoolExecutor(jobs) as pool:
        got = dict(zip(SPELLS, pool.map(_measure, [(rules, s, runs) for s in SPELLS]), strict=True))
    names = {s.id: s.name for s in rules.data.skills}
    lines = [
        f"# Spells cast over two turns, {date}",
        "",
        f"Written by `scripts/balance_casting.py` (MF5, D-210), rules {bench._version()}: {runs} seeds a "
        f"fight, a level-{kits.LEVEL} character on the affinity ruleset, no armour, rank 1 "
        "skills. Wins; a win that "
        "leaves the character Downed is not counted. `When worth it` begins the long version with two foes "
        "or more and no heavy blow shown, and else uses the short one. "
        + _rules_of_use(names)
        + "`Held` meets a heavy blow with a "
        f"guard while the spell builds. The target is the better of the two within {LIMIT:.0%} of the short "
        "one in every fight. HP, turns, and the share of fights in which the long version landed or was "
        "broken are means over the eight fights.",
    ]
    for spell, found in got.items():
        wrong = over(found)
        verdict = "outside the target in " + ", ".join(wrong) if wrong else "within the target"
        lines += [
            "",
            f"## {names[spell]}: {verdict}",
            "",
            "| Way | " + " | ".join(FIGHTS) + " | HP left | Turns | Landed | Broken |",
            "|---|" + "---|" * (len(FIGHTS) + 4),
        ]
        for way, fights in found.items():
            mean = {
                k: statistics.fmean(f[k] for f in fights.values())
                for k in ("hp", "turns", "landed", "broken")
            }
            lines.append(
                f"| {way} | "
                + " | ".join(f"{f['win']:.0%}" for f in fights.values())
                + f" | {mean['hp']:.0%} | {mean['turns']:.1f} | {mean['landed']:.0%} | {mean['broken']:.0%} |"
            )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--date", required=True)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args(argv)
    print(report(bench.load_rules(), args.runs, args.date, args.jobs), end="")


if __name__ == "__main__":
    main()
