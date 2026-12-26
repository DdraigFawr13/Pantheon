"""Balance report for the skills rework (docs/specs/skills-rework.md "Balance script", J7, D-108).

For each base class and each of its 3 paths it builds a fresh level-5 character, then plays each scenario
`--runs` times (seeds 1 to N) through the engine's own tools, so the engine owns every number (GAME-02). Moves
follow one fixed policy, printed at the top of the report. Prints one row per class, path and scenario, and
writes the same as Markdown to `docs/playtests/balance-<date>.md`. The date comes from `--date`; the script
reads no clock (GAME-01). It is not in CI; run it on demand.
`BALANCE_LEVEL=15` before a command plays any balance report at that level, with foes of its tier (MF9.S5).
Run: `uv run python scripts/balance_sim.py --runs 200 --date 2026-12-02`.

`--grade` (D-110) grades each class and path by role instead: Offense, Defense, Control, Sustain and Utility,
each as a score and a percentile among the loadouts, against the proposed roles in
`docs/playtests/role-proposals.yaml`. It writes `docs/playtests/roles-<date>.md` and `.json`. Run:
`uv run python scripts/balance_sim.py --grade --runs 200 --date 2026-12-02 --jobs 4`. It never changes a
number; it only flags.

`--kits` (MP.S1, D-180) plays the affinity play types of `scripts/balance_kits.py` instead, each with its own
policy, and writes `docs/playtests/kits-<date>.md`. With `--only frost` it plays that
affinity's alone, and the file's name says so.
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import statistics
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pantheon.engine import answers, effects
from pantheon.engine.commands import (
    CharacterChoices,
    choose_attunement,
    choose_class,
    choose_profession,
    create_character,
)
from pantheon.engine.magic import is_held
from pantheon.engine.paths import choose_path
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import WON, GameState
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool, resolve_offer
from pantheon.world.loader import load_world
from pantheon.world.lookup import row_of
from pantheon.world.schemas import BaseClass, GameData, Skill
from pantheon.world.yamlio import read_yaml

ROOT = Path(__file__).resolve().parents[1]


def level_of(own: int) -> int:
    """The level a report plays at: its own, or the one asked for, which its worker processes see too."""
    return int(os.environ.get("BALANCE_LEVEL", own))


LEVEL = level_of(5)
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
ROLES = ("offense", "defense", "control", "sustain", "utility")
OFFENSE_EXCHANGES = 6  # D-110 (3): exchanges measured against the sturdy foes.
OFFENSE_FOES = ({"threat": "elite", "gap": 0}, {"threat": "elite", "gap": 0})
DEFENSE_CAP = 30  # D-110 (3): a fight this long, still on its feet, scores the cap.
DEFENSE_FOES = ({"threat": "standard", "gap": 1},)  # Two tiers up, every blow is capped (D-222 S5).
SUSTAIN_AT = 12  # The "long fight": the HP left after this many exchanges of the defence fight.
CONTROL_EFFECTS = ("no_blow", "half_blow", "slowed", "weakened")
BARS = ROOT / "docs" / "playtests" / "role-bars.yaml"  # D-113: the fixed pass bar per role.
FLOOR = 0.75  # D-110 (4): every class wins at least this share of the standard fights.
PROPOSALS = ROOT / "docs" / "playtests" / "role-proposals.yaml"
GRADED = "graded"  # D-112 (owner, tune1): Control with full kit, every other role path first.
POLICIES = ("id-order", "path-first", "full-kit", GRADED)  # Path first: the owner's round 2 (2026-12-02).
PATH_FIRST = (
    " **Path first** (round 2): in every rule, the path's skills come before the class's own, then id order."
)
FULL_KIT = (  # D-111: Binds count toward Control only if the policy ever casts one.
    " **Full kit** (tuning round): path first, and in the standard fights, before attacking, cast a held Bind"
    " on the target if it is not already held."
)

KitPolicy = Callable[[Simulation, str, str], list[dict[str, Any]]]  # A kit's own moves: (sim, stat, mode).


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
    none), then the path's 2 skills, in `skills.yaml` order (D-108 (1)). If neither class skill is a Bolt or
    Strike, the class's first one replaces the second (D-112)."""
    found = []
    for cls in data.classes:
        if not isinstance(cls, BaseClass) or not cls.paths or (only and cls.id not in only):
            continue
        affinity = cls.affinity or "flame"  # The Elementalist attunes Flame.
        mine = [
            s
            for s in data.skills
            if cls.id in s.classes
            and not s.path
            and s.tier == 1
            and s.form in FIGHT_FORMS
            and s.affinity in (None, affinity)
        ]
        own = [s.id for s in mine[:2]]
        attack = next((s.id for s in mine if s.form in ATTACK_FORMS), None)
        if attack is not None and not any(s.form in ATTACK_FORMS for s in mine[:2]):
            own[-1] = attack  # D-112: every loadout holds one attack skill if its class has one.
        for path in cls.paths:
            theirs = [s.id for s in data.skills if s.path == path.id and s.tier == 1][:2]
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
    if policy in ("path-first", "full-kit"):
        return [s.id for s in sorted(held, key=lambda s: (s.path is None, s.id))]
    return [s.id for s in sorted(held, key=lambda s: s.id)]


def _steps(sim: Simulation, kinds: tuple[str, ...]) -> list[str]:
    """Held Move skills that are steps (D-112) with an effect of one of these kinds."""
    data = sim.rules.data
    return [
        s
        for s in _held(sim, ("move",), "path-first")
        if effects.is_step(data, _form(sim, s))
        and any(e.kind in kinds for e in data.effects if e.id in _form(sim, s).effects)
    ]


def _form(sim: Simulation, skill_id: str) -> Skill:
    found = row_of(sim.rules.data.skills, skill_id)
    assert found is not None
    return found


def _guards(sim: Simulation, policy: str) -> list[str]:
    """Held Ward, Guard and Wall skills; past id order, the ones that defend come first (D-114): a Slip,
    then a defence bonus, then the rest, each group in the policy's order."""
    held = _held(sim, GUARD_FORMS, policy)
    if policy == "id-order":
        return held
    data = sim.rules.data

    def rank(skill_id: str) -> int:
        kinds = [e for e in data.effects if e.id in _form(sim, skill_id).effects]
        if any(e.kind == "slip" for e in kinds):
            return 0
        return 1 if any(e.kind == "bonus" and e.params.get("stat") == "defence" for e in kinds) else 2

    return sorted(held, key=rank)


def choose_move(
    sim: Simulation, stat: str, policy: str | KitPolicy = "id-order", mode: str = "fight"
) -> list[dict[str, Any]]:
    """The policy's candidate moves, best first; the last is always a plain move of the mode.

    `fight` is D-108's policy. `offense` never guards or mends (the grading's sturdy foes cannot kill the
    character). `defend` mends under 40 % HP, then guards every exchange, with a Ward, Guard or Wall if held.
    """
    state = sim.state
    assert state.fight is not None
    if not isinstance(policy, str):
        return policy(sim, stat, mode)
    target = state.fight.standing[0].id
    base = {"stat": stat}
    moves: list[dict[str, Any]] = []
    if mode != "offense" and state.hp * 100 < MEND_BELOW_PERCENT * state.max_hp:
        moves += [{**base, "move": "cast", "skill": s} for s in _held(sim, ("mend",), policy)]
        if policy != "id-order" and not any(e.kind == "regrow" for e in state.fight.self_effects):
            moves += [{**base, "move": "flee", "skill": s} for s in _steps(sim, ("regrow",))]
    if mode == "defend" or (mode == "fight" and any(f.intent == "heavy" for f in state.fight.standing)):
        moves += [{**base, "move": "guard", "skill": s} for s in _guards(sim, policy)]
        if policy != "id-order":  # A Slip step guards too (D-112).
            moves += [{**base, "move": "flee", "skill": s} for s in _steps(sim, ("slip", "condition"))]
    if mode == "defend":
        return [*moves, {**base, "move": "guard"}]
    if policy != "id-order" and not state.fight.extra_move:  # A Surge step: a free second move (D-112).
        moves += [{**base, "move": "flee", "skill": s} for s in _steps(sim, ("extra_move",))]
    if policy == "full-kit" and mode == "fight" and not is_held(state.fight.standing[0]):
        moves += [
            {**base, "move": "cast", "target": target, "skill": s} for s in _held(sim, ("bind",), policy)
        ]
    moves += [
        {**base, "move": "attack", "target": target, "skill": s} for s in _held(sim, ATTACK_FORMS, policy)
    ]
    return [*moves, {**base, "move": "attack", "target": target}]


def _blows(sim: Simulation) -> dict[str, tuple[bool, dict[str, int]]]:
    """Before a move: each standing foe, whether its intent strikes, and its conditions."""
    data = sim.rules.data.combat
    assert sim.state.fight is not None
    strikes = {i.id: i.damage_percent > 0 for i in data.intents}
    return {f.id: (strikes[f.intent], dict(f.conditions)) for f in sim.state.fight.standing}


def _cut_blows(
    sim: Simulation, before: dict[str, tuple[bool, dict[str, int]]], fresh: list[tuple[str, Any]], said: str
) -> int:
    """Foe blows stopped or cut in the exchange just played, from the engine's own events (D-110 (3)): a
    striking foe counts once if it strayed (`blow_strayed`), had or got a condition whose effect is no-blow,
    half-blow, slowed or weakened (`condition_applied`), or the character slipped every blow (the summary's
    "slide off")."""
    data = sim.rules.data
    strayed = {p["foe"] for t, p in fresh if t == "blow_strayed"}
    gained: dict[str, set[str]] = {}
    for t, p in fresh:
        if t == "condition_applied" and p["exchanges"] > 0:
            gained.setdefault(p["foe"], set()).add(p["condition"])
    slid = "slide off" in said
    total = 0
    for foe_id, (strikes, held) in before.items():
        if not strikes:
            continue
        names = {c for c, left in held.items() if left > 0} | gained.get(foe_id, set())
        cut = any((k := data.condition_of(c)) is not None and k.effect in CONTROL_EFFECTS for c in names)
        total += 1 if (foe_id in strayed or cut or slid) else 0
    return total


def _healed(fresh: list[tuple[str, Any]]) -> int:
    """HP healed in the new events: every `heal` effect, and an Oath's end-of-exchange regeneration."""
    total = 0
    for t, p in fresh:
        if t == "effect_applied" and p["kind"] == "heal":
            total += p["amount"]
        elif t == "exchange_ended":
            total += p.get("oath_regen", {}).get("hp", 0)
    return total


def _play(sim: Simulation, moves: list[dict[str, Any]]) -> Any:
    for move in moves:
        result = apply_tool(sim, "fight_move", move)
        if result.accepted:
            return result
    raise AssertionError("no move was accepted")  # pragma: no cover  (a plain move is always allowed)


def _answer(sim: Simulation, result: Any, again: Any) -> Any:
    """What an attack asks once it has hit is answered in the exchange it came in (MF15.S2)."""
    while again is not None and answers.asked(sim.state) is not None:
        result = _play(sim, again())
    return result


def exchange(sim: Simulation, moves: list[dict[str, Any]], again: Any = None) -> dict[str, Any]:
    """Play the first move the engine accepts; after a Surge, `again()` gives the second move of the same
    exchange (D-111). Returns the exchange's hits removed, blows stopped or cut, and HP healed, all read from
    the engine's events."""
    before, mark = _blows(sim), len(sim.events)
    result = _play(sim, moves)
    result = _answer(sim, result, again)
    if again is not None and sim.state.fight is not None and sim.state.fight.extra_move:
        result = _answer(sim, _play(sim, again()), again)
    fresh = sim.events[mark:]
    # D-112: hits with overkill; a Triumph's carried hit is already in its target's overkill.
    hits = sum(
        p.get("overkill", 0) + (0 if p.get("source") == "carry" else p["hits"])
        for t, p in fresh
        if t == "foe_hit"
    )
    cut = _cut_blows(sim, before, fresh, str(result.data.get("summary", "")))
    return {"hits": hits, "cut": cut, "healed": _healed(fresh)}


def _foes(
    sim: Simulation, spec: Sequence[dict[str, Any]], scenario: Scenario | None = None
) -> list[dict[str, Any]]:
    if scenario is not None:
        return [
            {
                "name": f"Foe {n}",
                "tier": max(1, sim.state.tier),
                "threat": scenario.threat,
                "affinity": scenario.affinity,
                "person": True,
            }
            for n in range(1, scenario.count + 1)
        ]
    return [
        {
            "name": f"Foe {n}",
            "tier": sim.state.tier + f["gap"],
            "threat": f["threat"],
            "affinity": None,
            "person": True,
        }
        for n, f in enumerate(spec, 1)
    ]


def _start(sim: Simulation, foes: list[dict[str, Any]]) -> None:
    started = apply_tool(sim, "start_fight", {"foes": foes, "reason": "balance sim"})
    assert started.accepted, started.reason


def fight_once(
    sim: Simulation, scenario: Scenario, stat: str, policy: str | KitPolicy = "id-order"
) -> dict[str, Any]:
    _start(sim, _foes(sim, (), scenario))
    exchanges = cut = healed = 0
    while sim.state.fight is not None and not sim.state.downed and exchanges < EXCHANGE_CAP:
        got = exchange(sim, choose_move(sim, stat, policy), lambda: choose_move(sim, stat, policy))
        cut, healed, exchanges = cut + got["cut"], healed + got["healed"], exchanges + 1
    ended = [p["result"] for t, p in sim.events if t == "fight_ended"]
    return {
        "win": bool(ended) and ended[-1] in WON,
        "exchanges": exchanges,
        "hp": max(sim.state.hp, 0),
        "mana": sim.state.mana,
        "stamina": sim.state.stamina,
        "cut": cut,
        "healed": healed,
    }


def offense_fight(sim: Simulation, stat: str, policy: str | KitPolicy) -> float:
    """Hits removed per exchange over OFFENSE_EXCHANGES against two elite foes that cannot kill the
    character (D-110 (3)). The script sets two state fields directly, so no foe can kill the character and
    no level comes mid-measure: `wounds` to 0 before each exchange, and `xp` far below zero at the start.
    A cleared fight starts again with fresh foes."""
    hits = 0
    sim.state.xp = -(10**9)
    for _ in range(OFFENSE_EXCHANGES):
        if sim.state.fight is None:
            _start(sim, _foes(sim, OFFENSE_FOES))
        sim.state.wounds = 0
        offense = lambda: choose_move(sim, stat, policy, "offense")  # noqa: E731
        hits += exchange(sim, offense(), offense)["hits"]
        if sim.state.downed:  # One exchange can take it all from a character who is left open (Wild Swing).
            sim.state.downed, sim.state.fight = False, None
    return hits / OFFENSE_EXCHANGES


def defense_fight(sim: Simulation, stat: str, policy: str | KitPolicy) -> dict[str, float]:
    """Defend against one standard foe a tier up, who is never attacked, until Downed or DEFENSE_CAP
    exchanges (D-110 (3)); a foe that falls anyway (Thorns) is replaced by a fresh one, and `xp` is set far
    below zero as in the offense fight (D-111). Also the long fight Sustain reads: HP healed per exchange, and
    HP left after SUSTAIN_AT exchanges (0 if Downed before)."""
    sim.state.xp = -(10**9)
    exchanges = healed = 0
    left = 0
    while not sim.state.downed and exchanges < DEFENSE_CAP:
        if sim.state.fight is None:  # D-111: a foe that falls to Thorns or the like is replaced.
            ended = [p["result"] for t, p in sim.events if t == "fight_ended"]
            if ended and ended[-1] not in WON:
                break  # Fled: the measure ends.
            _start(sim, _foes(sim, DEFENSE_FOES))
        defend = lambda: choose_move(sim, stat, policy, "defend")  # noqa: E731
        healed += exchange(sim, defend(), defend)["healed"]
        exchanges += 1
        if exchanges == SUSTAIN_AT:
            left = max(sim.state.hp, 0)
    return {"survived": exchanges - sim.state.downed, "healed": healed / exchanges, "left": left}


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


def percentile(value: float, everyone: Sequence[float]) -> float:
    """Where a score sits among all the loadouts' scores, 0 to 100; ties take the middle of their ranks."""
    below = sum(1 for v in everyone if v < value)
    same = sum(1 for v in everyone if v == value)
    return 100 * (below + same / 2) / len(everyone)


def load_bars() -> dict[str, float]:
    """D-113 (owner, kit1): the fixed pass score per role, set again on MF9's rules (D-222)."""
    raw = read_yaml(BARS.read_text(encoding="utf-8"))
    return {r: float(raw[r]) for r in ROLES}


def load_proposals() -> dict[str, dict[str, tuple[str, str]]]:
    """Claude's proposed (primary, secondary) role per class (key `class`) and per path id (D-110 (2))."""
    raw = read_yaml(PROPOSALS.read_text(encoding="utf-8"))
    return {
        cid: {"class": tuple(v["class"]), **{pid: tuple(r) for pid, r in v["paths"].items()}}  # type: ignore[misc]
        for cid, v in raw.items()
    }


def utility_of(data: GameData, loadout: Loadout) -> dict[str, Any]:
    """Out-of-fight reach, no simulation (D-110 (3)): the purposes the loadout's skills can serve
    (`purposes.yaml`), plus its skills' `story` signatures."""
    held = [s for s in data.skills if s.id in loadout.skills]
    purposes = sorted(p.id for p in data.purposes if any(p.serves(s) for s in held))
    stories = sorted(
        e for s in held for e in s.effects if (fx := data.effect_of(e)) is not None and fx.kind == "story"
    )
    return {"purposes": purposes, "story": stories, "score": len(purposes) + len(stories)}


def fresh_copies(built: Simulation) -> Callable[[], Simulation]:
    """Gives the character `build` made as often as asked, each one unplayed and its own to change. The rules
    never change, so all share them."""
    rules, built.rules = built.rules, None  # type: ignore[assignment]
    saved = pickle.dumps(built)

    def one() -> Simulation:
        sim: Simulation = pickle.loads(saved)
        sim.rules = rules
        return sim

    return one


def grade_loadout(args: tuple[Rules, Loadout, int, str]) -> dict[str, Any]:
    """One loadout over seeds 1 to `runs`: raw means for every role, and the win rate per scenario."""
    rules, loadout, runs, chosen = args
    policy = "path-first" if chosen == GRADED else chosen
    control = "full-kit" if chosen == GRADED else chosen  # D-112: Binds count only where Control is graded.
    stat = rules.data.class_of(loadout.class_id).primary  # type: ignore[union-attr]
    scenarios = scenarios_for(rules.data)
    wins: dict[str, list[bool]] = {sc.id: [] for sc in scenarios}
    cut = exchanges = 0
    offense, survived, healed, left = [], [], [], []
    for seed in range(1, runs + 1):
        fresh = fresh_copies(build(rules, loadout, seed))
        for sc in scenarios:
            got = fight_once(fresh(), sc, stat, policy)
            wins[sc.id].append(got["win"])
            if control != policy:
                got = fight_once(fresh(), sc, stat, control)
            cut, exchanges = cut + got["cut"], exchanges + got["exchanges"]
        offense.append(offense_fight(fresh(), stat, policy))
        long = defense_fight(fresh(), stat, policy)
        survived.append(long["survived"])
        healed.append(long["healed"])
        left.append(long["left"])
    sustain = statistics.fmean(healed) + statistics.fmean(left) / SUSTAIN_AT
    return {
        "class": loadout.class_id,
        "path": loadout.path,
        "scores": {
            "offense": statistics.fmean(offense),
            "defense": statistics.fmean(survived),
            "control": cut / exchanges,
            "sustain": sustain,
            "utility": float(utility_of(rules.data, loadout)["score"]),
        },
        "parts": {"healed_per_exchange": statistics.fmean(healed), "hp_left": statistics.fmean(left)},
        "utility": utility_of(rules.data, loadout),
        "win_by_scenario": {k: statistics.fmean(v) for k, v in wins.items()},
    }


def grade(
    rules: Rules, runs: int, classes: Sequence[str] = (), policy: str = GRADED, jobs: int = 1
) -> dict[str, Any]:
    """Score every loadout, then rank them (D-110): percentiles among the loadouts graded, the proposed and
    measured roles, the balance rule, the win-rate floor and the flags. Returns the JSON-ready table."""
    loadouts = loadouts_for(rules.data, classes)
    work = [(rules, lo, runs, policy) for lo in loadouts]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            rows = list(pool.map(grade_loadout, work))
    else:
        rows = [grade_loadout(w) for w in work]
    proposals = load_proposals()
    bars = load_bars()
    everyone = {r: [row["scores"][r] for row in rows] for r in ROLES}
    for row in rows:
        row["percentiles"] = {r: percentile(row["scores"][r], everyone[r]) for r in ROLES}
        primary, secondary = proposals[row["class"]][row["path"]]
        row["proposed"] = {"primary": primary, "secondary": secondary}
        row["measured_best"] = max(ROLES, key=lambda r: (row["percentiles"][r], r == primary))
        row["win_rate"] = statistics.fmean(row["win_by_scenario"].values())
        row["in_play"] = primary == "utility"  # D-112: Utility-first is judged in play, not flagged.
        row["bar"] = bars[primary]
        row["balanced"] = row["in_play"] or row["scores"][primary] >= bars[primary]  # D-113: a fixed bar.
    classes_out = []
    for cid in dict.fromkeys(r["class"] for r in rows):
        mine = [r for r in rows if r["class"] == cid]
        primary, secondary = proposals[cid]["class"]
        scores = {r: statistics.fmean(m["scores"][r] for m in mine) for r in ROLES}
        win = statistics.fmean(m["win_rate"] for m in mine)
        classes_out.append(
            {
                "class": cid,
                "scores": scores,
                "proposed": {"primary": primary, "secondary": secondary},
                "primary_percentile": statistics.fmean(m["percentiles"][primary] for m in mine),
                "win_rate": win,
                "worst_scenario": min(
                    (statistics.fmean(m["win_by_scenario"][k] for m in mine), k)
                    for k in mine[0]["win_by_scenario"]
                ),
                "win_floor_ok": win >= FLOOR,
            }
        )
    leaders = {r: max(classes_out, key=lambda c: c["scores"][r])["class"] for r in ROLES}
    sweep = [c for c in dict.fromkeys(leaders.values()) if all(v == c for v in leaders.values())]
    for c in classes_out:
        c["measured_best"] = max(
            ROLES, key=lambda r: (_class_pct(classes_out, c, r), r == c["proposed"]["primary"])
        )
        in_play = c["proposed"]["primary"] == "utility"  # D-112.
        c["in_play"] = in_play
        c["bar"] = bars[c["proposed"]["primary"]]
        mine = [r for r in rows if r["class"] == c["class"]]  # D-114: one path reaching the bar is enough.
        passed = in_play or max(r["scores"][c["proposed"]["primary"]] for r in mine) >= c["bar"]
        c["balanced"] = passed and c["class"] not in sweep
    for row in rows:
        row["balanced"] = row["balanced"] and row["class"] not in sweep
    return {
        "runs": runs,
        "policy": policy,
        "rules_version": _version(),
        "roles": list(ROLES),
        "loadouts": rows,
        "classes": classes_out,
        "leaders": leaders,
        "sweep": sweep,
        "bars": bars,
        "flags": _flags(rows, classes_out, leaders, sweep),
    }


def _class_pct(classes_out: list[dict[str, Any]], cls: dict[str, Any], role: str) -> float:
    return percentile(cls["scores"][role], [c["scores"][role] for c in classes_out])


def _flags(
    rows: list[dict[str, Any]], classes_out: list[dict[str, Any]], leaders: dict[str, str], sweep: list[str]
) -> list[str]:
    """The report only flags; no number changes by itself (D-110 (5))."""
    flags = [f"{c} leads every role." for c in sweep]
    flags += [
        f"{c['class']}: win rate {c['win_rate'] * 100:.0f} % is under the {FLOOR * 100:.0f} % floor "
        f"(worst: {c['worst_scenario'][1]} at {c['worst_scenario'][0] * 100:.0f} %)."
        for c in classes_out
        if not c["win_floor_ok"]
    ]
    flags += [
        f"{r['class']}/{r['path']}: proposed {r['proposed']['primary']} scores "
        f"{r['scores'][r['proposed']['primary']]:.2f}, under the bar {r['bar']:g} "
        f"(p{r['percentiles'][r['proposed']['primary']]:.0f}; measured best: {r['measured_best']})."
        for r in rows
        if not r["balanced"] and not r.get("in_play")
    ]
    flags += [f"{r} leader: {c}." for r, c in leaders.items()]
    return flags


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
        f"**Policy.** {POLICY}" + {"path-first": PATH_FIRST, "full-kit": FULL_KIT}.get(policy, ""),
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


def _verdict(row: dict[str, Any]) -> str:
    return "in play" if row["in_play"] else "pass" if row["balanced"] else "FAIL"


def render_grade(result: dict[str, Any], date: str, note: str = "") -> str:
    rows, classes_out = result["loadouts"], result["classes"]
    cell = lambda r, role: f"{r['scores'][role]:.2f} (p{r['percentiles'][role]:.0f})"  # noqa: E731
    lines = [
        f"# Role grading {date}",
        "",
        f"Level {LEVEL} characters, {result['runs']} runs per measure (seeds 1 to {result['runs']}), "
        f"policy `{result['policy']}`, rules version `{result['rules_version']}`. Every number comes from "
        "the engine's own tools (D-110). Policy `graded` (D-112): Control with the full kit (Binds cast), "
        "every other role path first; Offense counts hits past a foe's last; Utility-first paths and "
        "classes are judged in play, not flagged. Percentiles (p) rank a loadout among the "
        f"{len(rows)} graded. A path passes when its primary role's score reaches that role's fixed bar "
        "(D-113, `docs/playtests/role-bars.yaml`, set again in MF9.S5, D-222); a class passes when "
        "at least one of its paths reaches the bar for the class's primary role (D-114): "
        + ", ".join(f"{r} {b:g}" for r, b in result["bars"].items())
        + ". The proposed roles are Claude's "
        "proposal from each blurb and style text (`docs/playtests/role-proposals.yaml`), for the owner to "
        "approve. The report only flags; no number changes by itself.",
        *([note] if note else []),
        "",
        "**Measures.** "
        f"Offense: foe hits removed per exchange over {OFFENSE_EXCHANGES} exchanges against two elite "
        "foes that cannot kill the character (HP reset each exchange). "
        f"Defense: exchanges survived defending against one standard foe a tier up, cap {DEFENSE_CAP}. "
        "Control: foe blows stopped or cut per exchange across the standard fights (held, strays, "
        "half-blow, slowed, weakened, slipped). "
        f"Sustain: HP healed per exchange in the Defense fight plus HP left after {SUSTAIN_AT} "
        f"exchanges divided by {SUSTAIN_AT}. Utility: out-of-fight purposes the skills can serve plus "
        "story signatures; no simulation.",
        "",
        "## Paths",
        "",
        "| Class | Path | Offense | Defense | Control | Sustain | Utility | Proposed | Measured best | "
        "Primary p | Balanced | Win % |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        pr = r["proposed"]
        lines.append(
            f"| {r['class']} | {r['path']} | "
            + " | ".join(cell(r, role) for role in ROLES)
            + f" | {pr['primary']} / {pr['secondary']} | {r['measured_best']} "
            f"| {r['percentiles'][pr['primary']]:.0f} | {_verdict(r)} "
            f"| {r['win_rate'] * 100:.0f} |"
        )
    lines += [
        "",
        "## Classes",
        "",
        "Class score is the mean of its paths' scores; its primary percentile is the mean of its paths' "
        "percentiles in the class's proposed primary role.",
        "",
        "| Class | " + " | ".join(r.capitalize() for r in ROLES) + " | Proposed | Measured best | Primary p "
        "| Balanced | Win % | Floor | Worst scenario |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in classes_out:
        pr = c["proposed"]
        lines.append(
            f"| {c['class']} | "
            + " | ".join(f"{c['scores'][role]:.2f}" for role in ROLES)
            + f" | {pr['primary']} / {pr['secondary']} | {c['measured_best']} "
            f"| {c['primary_percentile']:.0f} | {_verdict(c)} "
            f"| {c['win_rate'] * 100:.0f} "
            f"| {'pass' if c['win_floor_ok'] else 'FAIL'} "
            f"| {c['worst_scenario'][1]} {c['worst_scenario'][0] * 100:.0f} % |"
        )
    lines += ["", "## Flags", ""]
    lines += [f"- {f}" for f in result["flags"]] or ["- None."]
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
        "--policy",
        choices=POLICIES,
        default=None,
        help="path-first favours path skills (default for --grade)",
    )
    parser.add_argument("--grade", action="store_true", help="grade classes and paths by role (D-110)")
    parser.add_argument("--kits", action="store_true", help="play the affinity play types (MP.S1, D-180)")
    parser.add_argument(
        "--only", nargs="+", default=[], help="--kits: only those of these affinities, skill ids or kit names"
    )
    parser.add_argument("--jobs", type=int, default=1, help="--grade, --kits: rows measured in parallel")
    parser.add_argument("--note", default="", help="a line for the report header, such as why the run count")
    return parser.parse_args(argv)


def load_rules() -> Rules:
    world = load_world(ROOT / "world")
    assert world.data is not None
    return Rules(world.data, {k: f.set_by for k, f in world.flags.items()})


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    rules = load_rules()
    if args.kits:
        import balance_kits  # Beside this script; it imports this module, so only when asked for.

        text = balance_kits.report(rules, args.runs, args.date, args.jobs, args.note, args.only)
        sys.stdout.write(text)
        args.out.mkdir(parents=True, exist_ok=True)
        part = "".join(f"-{o}" for o in args.only).lower().replace(" ", "-")
        (args.out / f"kits-{args.date}{part}.md").write_text(text, encoding="utf-8")
        return
    if args.grade:
        result = grade(rules, args.runs, args.classes, args.policy or GRADED, args.jobs)
        text = render_grade(result, args.date, args.note)
        sys.stdout.write(text)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"roles-{args.date}.md").write_text(text, encoding="utf-8")
        (args.out / f"roles-{args.date}.json").write_text(
            json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8"
        )
        return
    args.policy = args.policy or "id-order"
    rows = simulate(rules, args.runs, args.classes, args.scenarios, args.policy)
    text = render(rows, rules, args.runs, args.date, args.note, args.policy)
    sys.stdout.write(text)
    args.out.mkdir(parents=True, exist_ok=True)
    suffix = "" if args.policy == "id-order" else f"-{args.policy}"
    (args.out / f"balance-{args.date}{suffix}.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
