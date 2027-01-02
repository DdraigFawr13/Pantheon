"""How a companion changes fights (MF.S6, D-170; beasts and ally skills MF.S6c, D-181): the same fights alone
and beside each style of person and each way of beast.

    uv run python scripts/companion_sim.py --runs 8 --jobs 4

Every class and path loadout of `balance_sim.py` at Level 5 fights six groups of foes on seeds 1 to `--runs`.
Nobody gives orders, but for the rival's two affinities (D-297), whose every order has a row of its own, kept
for the whole fight: no order may pass the top of the band, and what they do unasked stays in it. The owner
chose a near equal whose fights grow to match, so each style's win rates should
sit near fighting alone: `--check` fails when a style's mean over the six fights is below alone, or more than
`BAND` points above it.

In the rows "+ skills" a loadout that holds a skill or class trait for a companion uses it: the trait whenever
it may be, and at most every second move on a skill. The other loadouts have nothing to use, so their fights
count as they were. "Skills add" is the difference over the holders alone.

    uv run python scripts/companion_sim.py --line --every 5 --runs 20 --jobs 4

    uv run python scripts/companion_sim.py --allies --every 8 --jobs 4

`--allies` plays the same six fights beside people who are there for that fight alone (MF22.S14): one, a
companion and one more, three, and one who joins after the second exchange, each against fighting alone.

`--line` plays every Nth kit of `balance_kits.py` at Level 1 against two elites, where the line for too strong
stands (D-251), alone and beside someone Trusted, and counts the kits past it.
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

import balance_kits as kits
import balance_sim as solo

from pantheon.engine import ally_parts, companion
from pantheon.engine.state import Beast, Companion, Npc, OwnStory
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import apply_tool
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
PAIRS = ("stone_life", "wind_growth", "iron_light")  # Each as it fights unasked.
ORDERED = (  # And told one thing for the whole fight.
    *("stone_life, cover", "stone_life, tend", "stone_life, trusted, combine"),
    *("wind_growth, tend", "wind_growth, trusted, combine"),
    *("iron_light, cover", "iron_light, trusted, combine"),
)
EVERYONE = (ALONE, *PEOPLE, *REWARDS, *PAIRS, *ORDERED, *WAYS, *TRICKED)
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
    sim: Simulation, foes: list[tuple[str, int]], stat: str, skills: bool = False, order: str = ""
) -> tuple[bool, int, float, bool]:
    solo._start(sim, solo._foes(sim, [{"threat": t, "gap": g} for t, g in foes]))
    if order:
        companion.order(sim, order)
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


def order_of(who: str) -> str:
    return who.split(", ")[-1] if who in ORDERED else ""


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
                result = fight(_fresh(built, who), foes, cls.primary, who in SKILLED, order_of(who))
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
    barred = _shown(rows, (*PEOPLE, *PAIRS, *WAYS, *TRICKED, *SKILLED))
    too_strong = [
        f"{who}: {gap(rows, who):+.1f} points from alone, over {BAND}"
        for who in _shown(rows, ORDERED)
        if gap(rows, who) > BAND
    ]
    return too_strong + [
        f"{who}: {gap(rows, who):+.1f} points from alone, outside 0 to {BAND}"
        for who in barred
        if not 0 <= gap(rows, who) <= BAND
    ]


# Who is there, by style; the first of "companion, ..." travels with the character.
GUESTS = {
    "one ally": ("blade",),
    "companion, ally": ("blade", "shield"),
    "three allies": ("blade", "shield", "mender"),
}
LATE = "joins late"


def _with_guests(built: Simulation, who: str) -> tuple[Simulation, list[dict[str, str]]]:
    styles = GUESTS.get(who, ("blade",) if who == LATE else ())
    sim = _fresh(built, "blade" if who.startswith("companion") else ALONE)
    for n, _ in enumerate(styles):
        card = {"id": f"guest{n}", "name": f"Guest {n}", "role": "sim", "tier": 1, "turn": 1}
        sim.state.npcs.append(Npc.model_validate({**card, "disposition": "friendly"}))
    rows = [{"name": f"Guest {n}", "style": style} for n, style in enumerate(styles)]
    return sim, rows[1:] if who.startswith("companion") else rows


def guests_loadout(work: tuple[Rules, solo.Loadout, int]) -> list[Row]:
    rules, loadout, runs = work
    cls = rules.data.class_of(loadout.class_id)
    assert cls is not None
    rows: list[Row] = []
    for seed in range(1, runs + 1):
        built = solo.build(rules, loadout, seed)
        for who in (ALONE, *GUESTS, LATE):
            for name, foes in FIGHTS.items():
                sim, beside = _with_guests(built, who)
                listed = solo._foes(sim, [{"threat": t, "gap": g} for t, g in foes])
                now = {"beside": beside} if beside and who != LATE else {}
                begun = apply_tool(sim, "start_fight", {"foes": listed, "reason": "sim", **now})
                assert begun.accepted, begun.reason
                count = 0
                while sim.state.fight is not None and not sim.state.downed and count < solo.EXCHANGE_CAP:
                    if who == LATE and count == 2:
                        assert apply_tool(sim, "join_fight", beside[0]).accepted
                    policy = lambda: solo.choose_move(sim, cls.primary, POLICY)  # noqa: B023, E731
                    solo.exchange(sim, policy(), policy)
                    count += 1
                won = any(t == "fight_ended" and p["result"] == "victory" for t, p in sim.events)
                left = 100 * max(sim.state.hp, 0) / sim.state.max_hp
                rows.append((who, name, won, count, left, False, False))
    return rows


def guests(rules: Rules, runs: int, every: int, jobs: int) -> str:
    work = [(rules, loadout, runs) for loadout in solo.loadouts_for(rules.data)[::every]]
    with ProcessPoolExecutor(jobs) as pool:
        rows = [row for part in pool.map(guests_loadout, work) for row in part]
    out = [f"{len(work)} loadouts x {runs} seeds"]
    for who in (ALONE, *GUESTS, LATE):
        long = statistics.mean(r[3] for r in rows if r[0] == who)
        each = ", ".join(f"{name} {wins(rows, who, name):.0f} %" for name in FIGHTS)
        out.append(f"{who}: {wins(rows, who):.1f} % ({gap(rows, who):+.1f}), {long:.1f} exchanges; {each}")
    return "\n".join(out)


LINED = (ALONE, *PEOPLE, *PAIRS, *(f"{pair}, trusted, combine" for pair in PAIRS))


def line_wins(work: tuple[Rules, int, str, int]) -> float:
    """The share of its fights against two elites that one kit wins beside `who`, over seeds 1 to `runs`."""
    rules, n, who, runs = work
    kit = kits.KITS[n]
    plain = kits._policy(kit)

    def policy(sim: Simulation, stat: str, mode: str) -> list[dict[str, object]]:
        ally = sim.state.fight.ally if sim.state.fight is not None else None
        if ally is not None and ally.hits_left and order_of(who):
            companion.order(sim, order_of(who))
        return plain(sim, stat, mode)

    won = []
    with kits._apart(kit):
        for seed in range(1, runs + 1):
            beside = who if who == ALONE or "trusted" in who else f"{who}, trusted"
            sim = _fresh(kits.build(rules, kit, seed, 1), beside)
            won.append(solo.fight_once(sim, kits.PAIR, kit.stat, policy)["win"])
    return statistics.fmean(won)


def line(rules: Rules, runs: int, every: int, jobs: int) -> str:
    out = []
    with ProcessPoolExecutor(jobs) as pool:
        for who in LINED:
            work = [(rules, n, who, runs) for n in range(0, len(kits.KITS), every)]
            won = list(pool.map(line_wins, work, chunksize=4))
            over = sum(w > kits.MOST_PAIR for w in won)
            out.append(f"{who}: mean {statistics.fmean(won):.1%}, {over} of {len(won)} kits over the line")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=8)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--every", type=int, default=1, help="only every Nth loadout, for a quick look")
    parser.add_argument("--who", action="append", choices=WHO, help="only these rows, and alone")
    parser.add_argument("--check", action="store_true", help="exit 1 when a style leaves the band")
    parser.add_argument("--allies", action="store_true", help="people there for one fight alone instead")
    parser.add_argument("--line", action="store_true", help="the kits against two elites at Level 1 instead")
    args = parser.parse_args()
    rules = solo.load_rules()
    if args.allies:
        print(guests(rules, args.runs, args.every, args.jobs))
        return 0
    if args.line:
        print(line(rules, args.runs, args.every, args.jobs))
        return 0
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
