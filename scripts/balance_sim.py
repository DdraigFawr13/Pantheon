"""Balance report for the skills rework (docs/specs/skills-rework.md "Balance script", J7, D-108).

For each base class and each of its 3 paths it builds a fresh level-5 character, then plays each scenario
`--runs` times (seeds 1 to N) through the engine's own tools, so the engine owns every number (GAME-02). Moves
follow one fixed policy, printed at the top of the report. Prints one row per class, path and scenario, and
writes the same as Markdown to `docs/playtests/balance-<date>.md`. The date comes from `--date`; the script
reads no clock (GAME-01). It is not in CI; run it on demand.
Run: `uv run python scripts/balance_sim.py --runs 200 --date 2026-12-02`.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pantheon.engine.commands import (
    CharacterChoices,
    choose_attunement,
    choose_class,
    choose_profession,
    create_character,
)
from pantheon.engine.paths import choose_path
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool, resolve_offer
from pantheon.world.loader import load_world
from pantheon.world.schemas import BaseClass, GameData, Skill

ROOT = Path(__file__).resolve().parents[1]
LEVEL = 5
EXCHANGE_CAP = 40  # A fight this long is not a win.
MEND_BELOW_PERCENT = 40
FIGHT_FORMS = ("bolt", "strike", "ward", "guard", "wall", "mend", "bind", "move")
GUARD_FORMS = ("ward", "guard", "wall")
ATTACK_FORMS = ("bolt", "strike")
SETUP = {"people": "saltborn", "origin": "toll_ferry_orphan", "gods": ["drovash", "veshra"]}
POLICY = (
    "Moves: (1) under 40 % HP, cast a Mend if one is held and the engine allows it; (2) when a standing foe "
    "shows the heavy intent, guard with a Ward, Guard or Wall if held; (3) otherwise attack with the first "
    "Bolt or Strike in id order the engine allows; (4) otherwise a plain attack. A move the engine rejects "
    "(pool, cooldown) falls to the next rule. Target: the first standing foe. Stat: the class's primary. "
    f"A fight over {EXCHANGE_CAP} exchanges, or one that ends Downed or in flight, is not a win."
)
POLICIES = ("id-order", "path-first")  # Owner, 2026-12-02: a second round that favours path skills.
PATH_FIRST = (
    " **Path first** (round 2): in every rule, the path's skills come before the class's own, then id order."
)


@dataclass(frozen=True)
class Scenario:
    id: str
    label: str
    threat: str
    count: int
    affinity: str | None = None


def scenarios_for(data: GameData) -> list[Scenario]:
    found = [
        Scenario("standard", "1 standard foe", "standard", 1),
        Scenario("minions", "3 minions", "minion", 3),
        Scenario("elite", "1 elite foe", "elite", 1),
    ]
    return found + [Scenario(f"elite-{e}", f"1 elite {e} foe", "elite", 1, e) for e in data.affinities.basic]


@dataclass(frozen=True)
class Loadout:
    class_id: str
    path: str
    skills: tuple[str, ...]  # In skills.yaml order: the class's 2 own, then the path's 2.


def loadouts_for(data: GameData, only: Sequence[str] = ()) -> list[Loadout]:
    """Per base class and path: the class's first 2 own fight-form skills (no path, the class's affinity or
    none), then the path's 2 skills, in `skills.yaml` order (D-108 (1))."""
    found = []
    for cls in data.classes:
        if not isinstance(cls, BaseClass) or not cls.paths or (only and cls.id not in only):
            continue
        affinity = cls.affinity or "flame"  # The Elementalist attunes Flame.
        own = [
            s.id
            for s in data.skills
            if cls.id in s.classes and not s.path and s.form in FIGHT_FORMS and s.affinity in (None, affinity)
        ][:2]
        for path in cls.paths:
            theirs = [s.id for s in data.skills if s.path == path.id][:2]
            found.append(Loadout(cls.id, path.id, tuple(own + theirs)))
    return found


def build(rules: Rules, loadout: Loadout, seed: int) -> Simulation:
    """A fresh level-5 character of the class on the path, holding the loadout at rank 1."""
    data = rules.data
    cls = data.class_of(loadout.class_id)
    assert isinstance(cls, BaseClass)
    others = [
        s
        for s in ("vigor", "agility", "intellect", "resolve", "presence")
        if s not in (cls.primary, cls.secondary)
    ]
    array = sorted(data.origins.stat_array, reverse=True)
    stats = dict(zip([cls.primary, cls.secondary, *others], array, strict=True))
    choices = CharacterChoices(
        name="Sim",
        people=SETUP["people"],
        origin=SETUP["origin"],
        age=20,
        flaw="None",
        debt="None",
        stats=stats,
    )
    sim = Simulation(GameState(), RngStreams.from_seed(seed), rules, 1)
    sim.emit("opening_gods_drawn", {"gods": SETUP["gods"]})
    create_character(sim, choices)
    resolve_offer(sim, SETUP["gods"][0])
    choose_class(sim, cls.id)
    choose_profession(sim, "merchant")
    if cls.affinity is None:  # Attuned: the Elementalist picks Flame.
        choose_attunement(sim, "flame")
    while sim.state.level < LEVEL:
        level_up(sim)
    choose_path(sim, loadout.path)
    sim.state.skill_offers.clear()
    for skill_id in loadout.skills:
        rarity = next(s.rarity for s in data.skills if s.id == skill_id)
        sim.emit("skill_gained", {"skill": skill_id, "rank": 1, "rarity": rarity})
    return sim


def _held(sim: Simulation, forms: tuple[str, ...], policy: str = "id-order") -> list[str]:
    held = [s for s in sim.rules.data.skills if s.id in sim.state.skills and s.form in forms]
    if policy == "path-first":
        return [s.id for s in sorted(held, key=lambda s: (s.path is None, s.id))]
    return [s.id for s in sorted(held, key=lambda s: s.id)]


def _form(sim: Simulation, skill_id: str) -> Skill:
    return next(s for s in sim.rules.data.skills if s.id == skill_id)


def choose_move(sim: Simulation, stat: str, policy: str = "id-order") -> list[dict[str, Any]]:
    """The policy's candidate moves, best first; the last is always a plain attack."""
    state = sim.state
    assert state.fight is not None
    target = state.fight.standing[0].id
    base = {"stat": stat}
    moves: list[dict[str, Any]] = []
    if state.hp * 100 < MEND_BELOW_PERCENT * state.max_hp:
        moves += [{**base, "move": "cast", "skill": s} for s in _held(sim, ("mend",), policy)]
    if any(f.intent == "heavy" for f in state.fight.standing):
        moves += [{**base, "move": "guard", "skill": s} for s in _held(sim, GUARD_FORMS, policy)]
    moves += [
        {**base, "move": "attack", "target": target, "skill": s} for s in _held(sim, ATTACK_FORMS, policy)
    ]
    return [*moves, {**base, "move": "attack", "target": target}]


def fight_once(sim: Simulation, scenario: Scenario, stat: str, policy: str = "id-order") -> dict[str, Any]:
    foes = [
        {"name": f"Foe {n}", "tier": 1, "threat": scenario.threat, "affinity": scenario.affinity}
        for n in range(1, scenario.count + 1)
    ]
    started = apply_tool(sim, "start_fight", {"foes": foes, "reason": "balance sim"})
    assert started.accepted, started.reason
    exchanges = 0
    while sim.state.fight is not None and not sim.state.downed and exchanges < EXCHANGE_CAP:
        for move in choose_move(sim, stat, policy):
            if apply_tool(sim, "fight_move", move).accepted:
                break
        else:  # pragma: no cover  (a plain attack is always allowed)
            raise AssertionError("no move was accepted")
        exchanges += 1
    ended = [p["result"] for t, p in sim.events if t == "fight_ended"]
    return {
        "win": bool(ended) and ended[-1] == "victory",
        "exchanges": exchanges,
        "hp": max(sim.state.hp, 0),
        "mana": sim.state.mana,
        "stamina": sim.state.stamina,
    }


@dataclass(frozen=True)
class Row:
    class_id: str
    path: str
    scenario: str
    win_rate: float
    exchanges: float
    hp: float
    mana: float
    stamina: float


def simulate(
    rules: Rules,
    runs: int,
    classes: Sequence[str] = (),
    scenario_ids: Sequence[str] = (),
    policy: str = "id-order",
) -> list[Row]:
    scenarios = [s for s in scenarios_for(rules.data) if not scenario_ids or s.id in scenario_ids]
    rows = []
    for loadout in loadouts_for(rules.data, classes):
        stat = rules.data.class_of(loadout.class_id).primary  # type: ignore[union-attr]
        for scenario in scenarios:
            results = [
                fight_once(build(rules, loadout, seed), scenario, stat, policy) for seed in range(1, runs + 1)
            ]

            def mean(key: str, results: list[dict[str, Any]] = results) -> float:
                return statistics.fmean(r[key] for r in results)

            rows.append(
                Row(
                    loadout.class_id,
                    loadout.path,
                    scenario.id,
                    mean("win"),
                    mean("exchanges"),
                    mean("hp"),
                    mean("mana"),
                    mean("stamina"),
                )
            )
    return rows


def render(
    rows: list[Row], rules: Rules, runs: int, date: str, note: str = "", policy: str = "id-order"
) -> str:
    lines = [
        f"# Balance report {date}",
        "",
        f"Level {LEVEL} characters, {runs} runs per row (seeds 1 to {runs}), rules version `{_version()}`. "
        "Every number comes from the engine's own tools; the loadouts and policy are in "
        "`scripts/balance_sim.py` and D-108. First-guess numbers, for the owner to read.",
        *([note] if note else []),
        "",
        f"**Policy.** {POLICY}" + (PATH_FIRST if policy == "path-first" else ""),
        "",
        "Columns: win rate, mean exchanges, mean HP, mana and stamina left at the fight's end "
        "(a loss counts as 0 HP).",
    ]
    for scenario in scenarios_for(rules.data):
        group = [r for r in rows if r.scenario == scenario.id]
        if not group:
            continue
        lines += [
            "",
            f"## {scenario.label}",
            "",
            "| Class | Path | Win % | Exchanges | HP | Mana | Stamina |",
        ]
        lines.append("|---|---|---|---|---|---|---|")
        lines += [
            f"| {r.class_id} | {r.path} | {r.win_rate * 100:.0f} | {r.exchanges:.1f} | {r.hp:.0f} "
            f"| {r.mana:.0f} | {r.stamina:.0f} |"
            for r in group
        ]
    return "\n".join(lines) + "\n"


def _version() -> str:
    from pantheon.engine.version import RULES_VERSION

    return RULES_VERSION


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument(
        "--date", required=True, help="YYYY-MM-DD, for the file name; the script reads no clock"
    )
    parser.add_argument("--classes", nargs="*", default=[], help="only these class ids")
    parser.add_argument("--scenarios", nargs="*", default=[], help="only these scenario ids")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "playtests", help="folder for the report")
    parser.add_argument(
        "--policy", choices=POLICIES, default="id-order", help="path-first favours path skills"
    )
    parser.add_argument("--note", default="", help="a line for the report header, such as why the run count")
    return parser.parse_args(argv)


def load_rules() -> Rules:
    world = load_world(ROOT / "world")
    assert world.data is not None
    return Rules(world.data, {k: f.set_by for k, f in world.flags.items()})


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    rules = load_rules()
    rows = simulate(rules, args.runs, args.classes, args.scenarios, args.policy)
    text = render(rows, rules, args.runs, args.date, args.note, args.policy)
    sys.stdout.write(text)
    args.out.mkdir(parents=True, exist_ok=True)
    suffix = "" if args.policy == "id-order" else f"-{args.policy}"
    (args.out / f"balance-{args.date}{suffix}.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
