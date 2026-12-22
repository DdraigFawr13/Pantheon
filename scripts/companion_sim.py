"""How a companion changes fights (MF.S6, D-170; beasts and ally skills MF.S6c, D-181): the same fights alone
and beside each style of person and each way of beast.

    uv run python scripts/companion_sim.py --runs 8 --jobs 4

Every class and path loadout of `balance_sim.py` at Level 5 fights six groups of foes on seeds 1 to `--runs`.
Nobody gives orders. The owner chose a near equal whose fights grow to match, so each style's win rates should
sit near fighting alone: `--check` fails when a style's mean over the six fights is below alone, or more than
`BAND` points above it.

In the rows "+ skills" a loadout that holds a skill or class trait for a companion uses it: the trait whenever
it may be, and at most every second move on a skill. The other loadouts have nothing to use, so their fights
count as they were. "Skills add" is the difference over the holders alone.
"""

from __future__ import annotations

import argparse
import copy
import statistics
import sys
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import balance_sim as solo

from pantheon.engine import ally_parts, companion
from pantheon.engine.state import Beast, Companion, Npc, OwnStory
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.traits import skill_data

FIGHTS: dict[str, list[tuple[str, int]]] = {  # (threat, Tiers above the character)
    "3 minions": [("minion", 0)] * 3,
    "1 elite": [("elite", 0)],
    "3 standard": [("standard", 0)] * 3,
    "1 elite, 2 minions": [("elite", 0), ("minion", 0), ("minion", 0)],
    "2 elites": [("elite", 0)] * 2,
    "2 standard, a Tier above": [("standard", 1)] * 2,
}
ALONE = "alone"
PEOPLE = ("blade", "shield", "mender")
WAYS = ("fang", "hide")
TRICKS = ("sure_bite", "tough", "quick")  # The three that help most in a fight.
TRICKED = tuple(f"{way}, tricks" for way in WAYS)
SKILLED = tuple(f"{who} + skills" for who in (*PEOPLE, *TRICKED))
REWARDS = ("blade, trusted", "blade, trusted, bonded")  # Rewards, so they have no bar.
EVERYONE = (ALONE, *PEOPLE, *REWARDS, *WAYS, *TRICKED)
WHO = (*EVERYONE, *SKILLED)
BAND = 15
MOVES = {"bolt": "attack", "strike": "attack", "ward": "guard", "guard": "guard", "wall": "guard"}
POLICY = "path-first"  # As the role grades play every role but Control (D-112).
# who, fight, won, exchanges, HP percent left, fell, whether the loadout holds something for a companion
type Row = tuple[str, str, bool, int, float, bool, bool]


def _fresh(built: Simulation, who: str) -> Simulation:
    sim = Simulation(built.state, copy.deepcopy(built.rng), built.rules, 2)
    if who == ALONE:
        return sim
    style = who.split(",")[0].split(" ")[0]
    if style in WAYS:
        tricks = list(TRICKS) if "tricks" in who else []
        sim.state.beast = Beast(kind="wolf", way=style, since_day=0, tricks=tricks)
        sim.state.companion = Companion(beast=True, style=style, since_day=0)
        return sim
    word = "trusted" if "trusted" in who else "friendly"
    friend = {"id": "ally", "name": "Ally", "role": "sim", "tier": 1, "disposition": word, "turn": 1}
    sim.state.npcs.append(Npc.model_validate(friend))
    if "bonded" in who:  # Their story ended well (MF.S6b).
        sim.state.npcs[-1].story = OwnStory(id="sim", ended=[True] * 3)
    sim.state.companion = Companion(npc="ally", style=style, since_day=0)
    return sim


def holds(sim: Simulation) -> bool:
    """Whether this loadout can do anything for a companion."""
    rules = sim.rules.data.ally_skills.skills
    held = any((rule := rules.get(s)) is not None and rule.part is not None for s in sim.state.skills)
    return held or companion.ally_trait(sim.state, sim.rules.data) is not None


def _up(sim: Simulation, part: str) -> bool:
    """Whether a part that lasts is still up, so casting it again would waste the move."""
    ally = sim.state.fight.ally if sim.state.fight is not None else None
    left = {"shield": "shield", "take": "take_blows", "steady": "steady_left", "sharpen": "sharpen_left"}
    return ally is not None and part in left and getattr(ally, left[part]) > 0


def for_companion(sim: Simulation, stat: str) -> list[dict[str, object]]:
    """The moves that would do something for the companion now."""
    state, data = sim.state, sim.rules.data
    assert state.fight is not None
    moves: list[dict[str, object]] = []
    for skill_id in state.skills:
        skill = skill_data(state, data, skill_id)
        rule = data.ally_skills.skills.get(skill_id)
        if skill is None or rule is None or skill.form == "move":
            continue
        if _up(sim, rule.part or "") or not ally_parts.helps(state, data, skill):
            continue
        move = MOVES.get(skill.form or "", "cast")
        aim = {} if move == "guard" or skill.form == "mend" else {"target": state.fight.standing[0].id}
        moves.append({"stat": stat, "move": move, "skill": skill_id, **aim})
    return moves


def _call_on_trait(sim: Simulation) -> None:
    trait = companion.ally_trait(sim.state, sim.rules.data)
    ally = sim.state.fight.ally if sim.state.fight is not None else None
    if trait is None or ally is None or (trait.kind == "bulwark" and ally.guarded):
        return
    try:
        ally_parts.use_trait(sim)
    except Rejected:
        return


def fight(
    sim: Simulation, foes: list[tuple[str, int]], stat: str, skills: bool = False
) -> tuple[bool, int, float, bool]:
    solo._start(sim, solo._foes(sim, [{"threat": t, "gap": g} for t, g in foes]))
    count, helped = 0, False
    while sim.state.fight is not None and not sim.state.downed and count < solo.EXCHANGE_CAP:
        moves = solo.choose_move(sim, stat, POLICY)
        if skills:
            _call_on_trait(sim)
            extra = [] if helped else for_companion(sim, stat)
            helped, moves = bool(extra), [*extra, *moves]
        solo.exchange(sim, moves, lambda: solo.choose_move(sim, stat, POLICY))
        count += 1
    won = any(t == "fight_ended" and p["result"] == "victory" for t, p in sim.events)
    fell = any(t == "companion_hurt" for t, _ in sim.events)
    return won, count, 100 * max(sim.state.hp, 0) / sim.state.max_hp, fell


def plain_of(who: str) -> str:
    return who.removesuffix(" + skills")


def run_loadout(work: tuple[Rules, solo.Loadout, int, tuple[str, ...]]) -> list[Row]:
    rules, loadout, runs, chosen = work
    cls = rules.data.class_of(loadout.class_id)
    assert cls is not None
    rows: list[Row] = []
    for seed in range(1, runs + 1):
        built = solo.build(rules, loadout, seed)
        holder = holds(built)
        for who in chosen:
            for name, foes in FIGHTS.items():
                if who in SKILLED and not holder:
                    plain = next(r for r in rows[::-1] if r[:2] == (plain_of(who), name))
                    rows.append((who, *plain[1:]))
                    continue
                result = fight(_fresh(built, who), foes, cls.primary, who in SKILLED)
                rows.append((who, name, *result, holder))
    return rows


def wins(rows: list[Row], who: str, name: str | None = None) -> float:
    return 100 * statistics.mean(r[2] for r in rows if r[0] == who and name in (None, r[1]))


def _shown(rows: list[Row], chosen: Iterable[str]) -> list[str]:
    played = {r[0] for r in rows}
    return [who for who in chosen if who in played]


def gap(rows: list[Row], who: str) -> float:
    return wins(rows, who) - wins(rows, ALONE)


def skills_add(rows: list[Row], who: str) -> float:
    """What the skills and traits change for the loadouts that hold them."""
    mine = [r for r in rows if r[6]]
    return wins(mine, who) - wins(mine, plain_of(who)) if mine else 0.0


def render(rows: list[Row]) -> str:
    heads = ["Beside", *FIGHTS, "All six", "Above alone", "Skills add"]
    out = ["| " + " | ".join(heads) + " |", "|---" * len(heads) + "|"]
    for who in _shown(rows, WHO):
        mine = [r for r in rows if r[0] == who]
        cells = [f"{wins(rows, who, name):.0f} %" for name in FIGHTS]
        fell = "" if who == ALONE else f", falls {100 * statistics.mean(r[5] for r in mine):.0f} %"
        long, left = statistics.mean(r[3] for r in mine), statistics.mean(r[4] for r in mine)
        cells += [f"{wins(rows, who):.1f} %, {long:.1f} exchanges, {left:.0f} HP{fell}"]
        cells += ["" if who == ALONE else f"{gap(rows, who):+.1f}"]
        cells += [f"{skills_add(rows, who):+.1f}" if who in SKILLED else ""]
        out.append(f"| {who} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def problems(rows: list[Row]) -> list[str]:
    barred = _shown(rows, (*PEOPLE, *WAYS, *TRICKED, *SKILLED))
    return [
        f"{who}: {gap(rows, who):+.1f} points from alone, outside 0 to {BAND}"
        for who in barred
        if not 0 <= gap(rows, who) <= BAND
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=8)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--every", type=int, default=1, help="only every Nth loadout, for a quick look")
    parser.add_argument("--who", action="append", choices=WHO, help="only these rows, and alone")
    parser.add_argument("--check", action="store_true", help="exit 1 when a style leaves the band")
    args = parser.parse_args()
    rules = solo.load_rules()
    wanted = {ALONE, *(args.who or WHO)}
    chosen = tuple(w for w in WHO if w in wanted | {plain_of(w) for w in wanted})
    work = [(rules, loadout, args.runs, chosen) for loadout in solo.loadouts_for(rules.data)[:: args.every]]
    with ProcessPoolExecutor(args.jobs) as pool:
        rows = [row for part in pool.map(run_loadout, work) for row in part]
    print(f"{len(work)} loadouts x {args.runs} seeds, {len(rows) // len(chosen)} fights a row\n")
    print(render(rows))
    found = problems(rows)
    print("\n" + ("\n".join(found) or "Every style is in the band."))
    return 1 if args.check and found else 0


if __name__ == "__main__":
    sys.exit(main())
