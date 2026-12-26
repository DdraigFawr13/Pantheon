"""The affinity play types' own balance report (docs/specs/play-types.md, "What it means for balance"; D-180).

The class grading never sees a skill that belongs to no class, so each play type is played here as a kit: a
level-2 character on the affinity ruleset with the kit's skills at rank 1 and no armour, and a policy written
for it. The measures and fights are `balance_sim.py`'s own. A kit fails under `FLOOR` wins in any fight, or if
it beats its affinity's "today" row in none of the seven columns; a score over twice a class bar is listed.
Run: `uv run python scripts/balance_sim.py --kits --runs 200 --date 2026-12-22 --jobs 4`.
"""

from __future__ import annotations

import statistics
import sys
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import replace

import balance_sim as bench
from kit_base import Kit, Move
from kit_base import first as _first
from kit_base import guard as _guard
from kit_base import heavy as _heavy
from kit_base import hit as _hit
from kit_base import once as _once
from kit_base import plain as _plain
from own_kits import KITS as OWN_KITS

from pantheon.engine import effects, own
from pantheon.engine.commands import CharacterChoices, choose_profession, create_character
from pantheon.engine.magic import is_held
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STATS, GameState
from pantheon.engine.timeline import Rules, Simulation
from pantheon.world.schemas import GameData

# From Level 5 a Tier 1 fight is nearly always won, which tells no two kits apart. The reports since MF9.S5
# are run with BALANCE_LEVEL=1, where the lines mean what they did before MF9 (D-222).
LEVEL = bench.level_of(2)
FIGHTS = ("standard", "minions", "elite")
SCORES = ("offense", "defense", "control", "sustain")
COLUMNS = (*SCORES, *FIGHTS)
LEADS = ("offense", "defense", "sustain")
NEAR, MEET_LOSS = 0.05, 0.02  # The band of MP3's paths (D-199).
# The line for too strong, for every hand: one elite no longer tells strong kits apart (MF16.S17, D-251).
MOST_PAIR = 0.85
PAIR = bench.Scenario("elites2", "2 elites", "elite", 2)
CROWD = bench.Scenario("crowd", "4 minions", "minion", 4)  # The three fights end too soon for such a kit.


# Policies ---------------------------------------------------------------------------------------------------


def _icebreaker(sim: Simulation, stat: str, mode: str) -> list[Move]:
    foe = _first(sim)
    if mode == "defend":
        return []
    if is_held(foe):
        return [_hit(sim, stat, "hairline")]
    freeze = [_hit(sim, stat, "locked_joints")] if foe.conditions.get("chilled", 0) else []
    return [*freeze, _hit(sim, stat, "rime_dart")]


def _long_freeze(sim: Simulation, stat: str, mode: str) -> list[Move]:
    foe = _first(sim)
    if mode == "defend":
        return []
    ready = foe.conditions.get("chilled", 0) > 0 and not is_held(foe)
    return [*([_hit(sim, stat, "locked_joints")] if ready else []), _hit(sim, stat, "numbing_air")]


def _icicle_rack(sim: Simulation, stat: str, mode: str) -> list[Move]:
    assert sim.state.fight is not None
    held = sim.state.fight.counts.get("icicle", 0)
    grow = _guard(stat, "grow_a_fang")
    if mode == "defend":
        return [grow]
    enough = held >= min(3, _first(sim).hits_left - 1)
    if not enough or (mode == "fight" and _heavy(sim) and held < 3):
        return [grow]
    return [_hit(sim, stat, "all_teeth"), _hit(sim, stat, "rime_dart")]


def _drowner(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if mode == "defend":
        return []
    return [_hit(sim, stat, "water_lash" if mode == "fight" and _heavy(sim) else "lungful")]


def _millwheel(sim: Simulation, stat: str, mode: str) -> list[Move]:
    assert sim.state.fight is not None
    if mode == "defend":
        return [_guard(stat, "backwash"), _guard(stat, "round_again")]
    turn = [_guard(stat, "round_again"), _guard(stat, "backwash")] if mode == "fight" and _heavy(sim) else []
    return [*turn, _hit(sim, stat, "water_lash")]


def _ebb_and_flood(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    now, water, turn = effects.stance_of(fight), fight.counts.get("tide", 0), _guard(stat, "turn_the_tide")
    if now is None:
        return [turn]
    if mode == "defend":
        return []
    if now.name == "Low Water" and (water >= 2 or (water and mode == "fight" and _heavy(sim))):
        return [turn]
    return [_hit(sim, stat, "water_lash")]


def _floodmark(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    water = fight.counts.get("tide", 0)
    if effects.stance_of(fight) is None:
        return [_guard(stat, "turn_the_tide")]
    if mode == "defend":
        return []
    if mode == "fight" and _heavy(sim) and water < 3:
        return [{"move": "guard", "stat": stat}]
    enough = water and water >= min(3, _first(sim).hits_left - 1)
    return [_hit(sim, stat, "floodmark" if enough else "water_lash")]


def _exorcist(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if mode == "defend":
        return []
    named = _first(sim).conditions.get("sundered", 0) > 0
    return [_hit(sim, stat, "y_ghost_touch" if named else "name_the_guest")]


def _stepping(attack: str, step: str, *wards: str) -> Callable[[Simulation, str, str], list[Move]]:
    """One attack over and over, and a step aside from a heavy blow, then a ward while the step cools down."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        if mode == "defend" or (mode == "fight" and _heavy(sim)):
            aside: Move = {"move": "flee", "stat": stat, "skill": step}
            if step == "tideward":  # Ebb asks for how many turns (MF16.S6b): this one alone.
                aside["choice"] = "1"
            return [aside, *(_guard(stat, w) for w in wards), {"move": "guard", "stat": stat}]
        return [_hit(sim, stat, attack)]

    return moves


def _host_bear(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if effects.stance_of(sim.state.fight) is None:
        return [_guard(stat, "let_the_bear_in")]
    return [{"move": "guard", "stat": stat}] if mode == "fight" and _heavy(sim) else []


def _host_thief(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if effects.stance_of(sim.state.fight) is None:
        return [_guard(stat, "let_the_thief_in")]
    return [_hit(sim, stat, "y_ghost_touch")]


def _sealing(
    play: Callable[[Simulation, str, str], list[Move]],
) -> Callable[[Simulation, str, str], list[Move]]:
    """The same, with Binding Seal closed on a heavy attack once a foe stands on it (MF16.S9b)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = play(sim, stat, mode)
        if not _heavy(sim):
            return found
        after = [m for m in play(sim, stat, "offense") if m["move"] == "attack"]
        return [*({**m, "choice": "close the seal"} for m in after), *found]

    return moves


def _mixed(
    *attacks: str | tuple[str, str],
    wards: tuple[str, ...] = (),
    dodge: str | None = None,
    surge: str | None = None,
    stance: str | None = None,
    mend: str | None = None,
) -> Callable[[Simulation, str, str], list[Move]]:
    """The first attack that fits, where a (condition, skill) pair fits only a foe with that condition.

    A heavy blow, and the defense fight, get the `dodge`, then the `wards`; a character in a `stance` guards
    plainly. `surge` is a step taken for its second move, whenever it is ready. `mend` is cast under half HP
    (MP2, D-198)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        if stance is not None and effects.stance_of(fight) is None:
            return [_guard(stat, stance)]

        def step(skill: str) -> Move:
            form = next(s.form for s in sim.rules.data.skills if s.id == skill)
            return {"move": "flee" if form == "move" else "guard", "stat": stat, "skill": skill}

        found: list[Move] = []
        if mend is not None and mode != "offense" and sim.state.hp * 2 < sim.state.max_hp:
            found.append({"move": "cast", "stat": stat, "skill": mend})
        if mode == "defend" or (mode == "fight" and _heavy(sim)):
            found += [step(s) for s in (dodge, *wards) if s is not None]
            if mode == "defend":
                return found
            if stance is not None:
                found.append({"move": "guard", "stat": stat})
        if surge is not None and not fight.extra_move:
            found.append(step(surge))
        for attack in attacks:
            needs, skill = attack if isinstance(attack, tuple) else (None, attack)
            if needs is None or _first(sim).conditions.get(needs, 0) > 0:
                found.append(_hit(sim, stat, skill))
        return found

    return moves


def _statues(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Stone Grip on a free foe, Statue Breaker on a held one; since MF16.S7b Stone Feet holds none."""
    if mode == "defend":
        return []
    foe = _first(sim)
    grip: Move = {"move": "cast", "stat": stat, "skill": "stone_grip", "target": foe.id}
    plays = [_hit(sim, stat, "last_expression")] if foe.conditions.get("held") else [grip]
    return [*plays, _hit(sim, stat, "rock_fist")]


def _banking(attack: str, build: str, throw: str, count: str, most: int = 3) -> Callable[..., list[Move]]:
    """Build a count until it would fell the foe or holds `most`, then throw it. A ward builds for a
    heavy blow too; a step, which leaves its turn free, builds whenever it is ready (MP2, D-198)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        form = next(s.form for s in sim.rules.data.skills if s.id == build)
        step: Move = {"move": "flee" if form == "move" else "guard", "stat": stat, "skill": build}
        if mode == "defend":
            return [step] if form != "move" else []
        warding = form != "move" and mode == "fight" and _heavy(sim)
        stepping = form == "move" and not sim.state.fight.extra_move
        enough = sim.state.fight.counts.get(count, 0) >= min(most, _first(sim).hits_left - 1)
        if not enough:
            return [*([step] if stepping or form != "move" else []), _hit(sim, stat, attack)]
        return [*([step] if stepping or warding else []), _hit(sim, stat, throw), _hit(sim, stat, attack)]

    return moves


def _letting_go(attack: str, build: str, throw: str, count: str) -> Callable[..., list[Move]]:
    """Build a count while others can still strike or a heavy blow comes, and throw it as soon as it holds 2.
    The skill lab found it, and it wins more than waiting for a throw that fells (MF16.S17, D-251)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        ward = _guard(stat, build)
        if mode == "defend":
            return [ward]
        held = sim.state.fight.counts.get(count, 0) >= 2
        if mode == "fight" and _heavy(sim):
            return [ward, {"move": "guard", "stat": stat}]
        if len(sim.state.fight.standing) > 1 or not held:
            return [ward, *([_hit(sim, stat, throw)] if held else []), _hit(sim, stat, attack)]
        return [_hit(sim, stat, throw), _hit(sim, stat, attack)]

    return moves


def _turning(turn: str, off_guard: str, attack: str) -> Callable[[Simulation, str, str], list[Move]]:
    """A stance with two sides: the guarding one for a heavy blow, `off_guard` to strike from (MP2, D-198)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        now = effects.stance_of(sim.state.fight)
        off = now is not None and now.name == off_guard
        wrong = now is None or (off if mode == "defend" else mode == "offense" and not off)
        if wrong or (mode == "fight" and _heavy(sim)):
            return [_guard(stat, turn)]
        return [] if mode == "defend" else [_hit(sim, stat, attack)]

    return moves


def _bramblehide(sim: Simulation, stat: str, mode: str) -> list[Move]:
    assert sim.state.fight is not None
    wards = [_guard(stat, "bristle"), _guard(stat, "deep_bark")]
    if mode == "defend":
        return wards
    answering = bool(sim.state.fight.own.get("bristle"))  # It has thorns left (MF16.S12b).
    found = wards if mode == "fight" and _heavy(sim) else [] if answering or mode == "offense" else wards[:1]
    return [*found, _hit(sim, stat, "thorn_spray")]


def _stooping(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    if effects.stance_of(fight) is None:
        return [_guard(stat, "leave_the_ground")]
    if mode == "defend":
        return []
    if mode == "fight" and _heavy(sim):  # In the air a guard keeps the momentum.
        return [{"move": "guard", "stat": stat}]
    enough = fight.counts.get("momentum", 0) >= min(3, _first(sim).hits_left - 1) > 0
    return [_hit(sim, stat, "stoop" if enough else "hard_gust")]


def _racing(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Never stops: Dive Strike to finish, else Crashing Winds on a foe still on its feet (MP3.S1, D-199)."""
    fight = sim.state.fight
    assert fight is not None
    if mode == "defend":
        return []
    speed, foe = fight.counts.get("momentum", 0), _first(sim)
    if speed and speed + 1 >= foe.hits_left:
        return [_hit(sim, stat, "stoop"), _hit(sim, stat, "hard_gust")]
    crash = speed and not foe.conditions.get("prone", 0)
    return [*([_hit(sim, stat, "crashing_winds")] if crash else []), _hit(sim, stat, "hard_gust")]


def _resting(sim: Simulation) -> bool:
    """No foe strikes this exchange, so a turn spent on oneself costs nothing but the hit."""
    assert sim.state.fight is not None
    idle = {i.id for i in sim.rules.data.combat.intents if not i.damage_percent}
    return all(f.intent in idle for f in sim.state.fight.reachable)


def _shelled(attack: str, shell: str, throw: str | None = None) -> Callable[..., list[Move]]:
    """The shell goes up for a heavy blow, and while no foe strikes if none is up; `attack` between. With a
    `throw`, that is the attack while a shell is up (MP2.S7, D-198)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        build = _guard(stat, shell)
        if mode == "defend":
            return [build]
        if mode == "fight" and _heavy(sim):
            return [build, {"move": "guard", "stat": stat}]
        bare = fight.shell is None
        if mode == "offense":
            found = [build] if throw is not None and bare and _first(sim).hits_left >= 3 else []
        else:
            found = [build] if bare and _resting(sim) else []
        if throw is not None and not bare:
            found.append(_hit(sim, stat, throw))
        return [*found, _hit(sim, stat, attack)]

    return moves


def _brimming(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    fill: Move = {"move": "cast", "stat": stat, "skill": "overfull"}
    ward = _guard(stat, "hearthward")
    if mode == "defend":
        return [fill, ward] if _resting(sim) else [ward]
    if mode == "fight" and _heavy(sim):
        return [ward]
    return [*([fill] if mode == "fight" and _resting(sim) else []), _hit(sim, stat, "lifesear")]


def _answering(attack: str, guard: str, heavy: str | None = None) -> Callable[..., list[Move]]:
    """`guard` for a heavy blow, `attack` between; `heavy` is the attack for a foe about to land one instead,
    if it is the only foe that is (MP2.S8, D-198)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        showing = [f for f in fight.standing if f.intent == "heavy" and not is_held(f)]
        warding: Move = _guard(stat, guard) if guard != "guard" else {"move": "guard", "stat": stat}
        if mode == "defend":
            return [warding]
        if heavy is not None and showing and (mode == "offense" or len(showing) == 1):
            return [{**_hit(sim, stat, heavy), "target": showing[0].id}]
        if mode == "fight" and showing:
            return [warding]
        return [_hit(sim, stat, attack)]

    return moves


def _champion(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Heavy Parry for a heavy blow, or Perfect Parry while it waits; Perfect Parry for a plain one, too, and
    the attack while neither is ready or nothing comes (MF16.S17: it used to spend Perfect Parry first)."""
    heavy, perfect = _guard(stat, "heavy_parry"), _guard(stat, "perfect_parry")
    if mode == "defend":
        return [heavy, perfect] if _heavy(sim) else [perfect]
    if mode == "offense" or _resting(sim):
        return [_hit(sim, stat, "glare")]
    return [*([heavy] if _heavy(sim) else []), perfect, _hit(sim, stat, "glare")]


def _chess_player(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    look = _guard(stat, "think_ahead")
    if mode == "defend":
        return [look]
    if mode == "fight" and _heavy(sim):
        return [look, {"move": "guard", "stat": stat}]
    open_ = next((f for f in fight.standing if f.intent == "guard"), _first(sim))
    return [{**_hit(sim, stat, "read_the_guard"), "target": open_.id}]


def _tying(
    attack: str, tie: str, ward: str | None = None, alone: str | None = None
) -> Callable[..., list[Move]]:
    """`tie` while two foes or more stand and none are tied, and the ward for a heavy blow; `attack` between,
    or `alone` on a foe with no other beside it (MP2.S8, D-198)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        warding: list[Move] = [_guard(stat, ward)] if ward else [{"move": "guard", "stat": stat}]
        if mode == "defend":
            return warding
        found = warding if mode == "fight" and _heavy(sim) else []
        if len(fight.standing) > 1 and not effects.tied(fight):
            found = [*found, _hit(sim, stat, tie)]
        last = alone if alone is not None and len(fight.standing) == 1 else attack
        return [*found, _hit(sim, stat, last)]

    return moves


def _pending(sim: Simulation, skill: str) -> bool:
    assert sim.state.fight is not None  # An Avalanche waits on the fight itself (MF16.S12b).
    return skill in sim.state.fight.own or any(
        e.effect.endswith(skill) for e in effects.waiting(sim.state.fight)
    )


def _fuse(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The blast is set for a heavy blow, or on a foe it is worth it for, and Detonate calls it in on the next
    turn, before it burns who set it (MP2.S9, MF16.S6b)."""
    fuse, waits = _guard(stat, "delayed_blast"), _pending(sim, "delayed_blast")
    if mode == "defend":
        return [fuse]
    if mode == "fight" and _heavy(sim):
        return [fuse, {"move": "guard", "stat": stat}]
    foe = _first(sim)
    if not waits and foe.hits_left >= 3:
        return [fuse]
    return [_hit(sim, stat, "detonate" if waits else "cinder_shot")]


def _sliding(*slides: str) -> Callable[[Simulation, str, str], list[Move]]:
    """A slide is set for a heavy blow or on a foe with three hits or more, and guards feed the Rockslide
    until it lands; Rock Fist on the rest. Avalanche goes first against several foes (MP2.S9)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        many = [s for s in slides if s == "avalanche" and len(fight.reachable) > 1]
        setting = [_guard(stat, s) for s in dict.fromkeys((*many, *slides)) if not _pending(sim, s)]
        guards: list[Move] = [*setting, {"move": "guard", "stat": stat}]
        big = _first(sim).hits_left >= 3
        if mode == "defend" or big or (mode == "fight" and _heavy(sim)):
            return guards
        return [*setting[: len(many)], _hit(sim, stat, "rock_fist")]

    return moves


def _sowing(harvest: bool) -> Callable[[Simulation, str, str], list[Move]]:
    """The seed goes in for a heavy blow and while no foe strikes; Early Harvest once hurt (MP2.S9)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        waits, hurt = _pending(sim, "healing_seed"), sim.state.hp * 10 < sim.state.max_hp * 7
        found = [_guard(stat, "early_harvest")] if harvest and hurt else []
        found += [] if waits else [_guard(stat, "healing_seed")]
        if mode == "defend":
            return found
        if mode == "fight" and (_heavy(sim) or _resting(sim)):
            return [*found, *([{"move": "guard", "stat": stat}] if _heavy(sim) else []),
                    _hit(sim, stat, "thorn_spray")]  # fmt: skip
        return [_hit(sim, stat, "thorn_spray")]

    return moves


def _borrowing(attack: str, collect: str | None = None) -> Callable[[Simulation, str, str], list[Move]]:
    """Strength is borrowed whenever it can be; `collect` passes the debt on while one waits (MP2.S9)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        owed, borrow = _pending(sim, "borrow_strength"), _guard(stat, "borrow_strength")
        ward = _guard(stat, "debt_ward")
        if mode == "defend":
            return [ward]
        if mode == "fight" and _heavy(sim):
            return [ward] if owed else [borrow, ward]
        found = [] if owed or _first(sim).hits_left < 3 else [borrow]
        return [*found, *([_hit(sim, stat, collect)] if owed and collect else []), _hit(sim, stat, attack)]

    return moves


def _exiler(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """A foe with three hits or more that shows a plain strike is sent away, and struck while it is down;
    Crooked Space for a heavy blow from a foe that is not (MP2.S9)."""
    fight = sim.state.fight
    assert fight is not None
    ward = _guard(stat, "bent_path")
    if mode == "defend":
        return [ward]
    if not fight.reachable:
        return [{"move": "guard", "stat": stat}]
    down = next((f for f in fight.reachable if f.conditions.get("prone", 0)), None)
    if mode == "fight" and any(f.intent == "heavy" and f is not down for f in fight.reachable):
        return [ward]
    if down is not None:
        return [{**_hit(sim, stat, "strike_the_fallen"), "target": down.id}]
    foe = _first(sim)
    away: list[Move] = [{"move": "cast", "stat": stat, "skill": "exile", "target": foe.id}]
    worth = foe.hits_left >= 3 and foe.intent == "strike"
    return [*(away if worth else []), _hit(sim, stat, "rend")]


def _rewinding(*wards: str, undo: bool = True) -> Callable[[Simulation, str, str], list[Move]]:
    """Spread the Pain for a heavy blow, or else the `wards`; with `undo`, Turn Back Time once a turn has cost
    15 % HP or more (MP2.S10)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        lost = min(fight.lost_last, sim.state.wounds) * 100 >= sim.state.max_hp * 15
        found = [_guard(stat, "turn_back_time")] if undo and lost and not fight.undone else []
        if mode == "defend" or (mode == "fight" and _heavy(sim)):
            found += [_guard(stat, w) for w in ("spread_the_pain", *wards)]
        return found if mode == "defend" else [*found, _hit(sim, stat, "rend")]

    return moves


def _bearing(*wards: str, ease: bool = True) -> Callable[[Simulation, str, str], list[Move]]:
    """Take Their Pain for a heavy blow, or else the `wards`; with `ease`, Ease the Pain first while 10 % HP
    or more is held (MP2.S10)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        much = sum(fight.harm) * 100 >= sim.state.max_hp * 10
        found = [_guard(stat, "ease_the_pain")] if ease and much else []
        if mode == "defend" or (mode == "fight" and _heavy(sim)):
            found += [_guard(stat, w) for w in ("take_their_pain", *wards)]
        return found if mode == "defend" else [*found, _hit(sim, stat, "lifesear")]

    return moves


def _scarred(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Gather Scars for the first heavy blow, Thick Blood for the others; Avenge Scars once there are as many
    as the foe needs, Bloodletting Cut between (MP2.S10)."""
    fight = sim.state.fight
    assert fight is not None
    up = any(e.kind == "charge" for e in fight.self_effects)
    gather, ward = _guard(stat, "gather_scars"), _guard(stat, "thick_blood")
    if mode == "defend" or (mode == "fight" and _heavy(sim)):
        return [ward, gather] if up else [gather]
    held = fight.counts.get("scar", 0)
    enough = held and held >= min(3, _first(sim).hits_left - 1) > 0
    return [*([_hit(sim, stat, "avenge_scars")] if enough else []), _hit(sim, stat, "bloodletting_cut")]


def _raising(
    skill: str, attack: str, *wards: str, mend: str = "", spend: str = "", least: int = 1
) -> Callable[[Simulation, str, str], list[Move]]:
    """A body from `skill` whenever none stands (MP2.S11), and `wards` for a heavy blow while it can't be had;
    `mend` while it is one blow from falling, or `spend` on a foe with `least` hits left or more."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        found = [] if fight.body else [_guard(stat, skill)]
        if fight.body and mend and fight.body.blows == 1 and mode != "offense":
            found.append(_guard(stat, mend))
        if mode == "defend" or (mode == "fight" and _heavy(sim) and not fight.body):
            found += [_guard(stat, w) for w in wards]
        if mode == "defend":
            return found
        ready = fight.body and spend and _first(sim).hits_left >= least
        return [*found, *([_hit(sim, stat, spend)] if ready else []), _hit(sim, stat, attack)]

    return moves


def _corpse_raiser(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Raise the Dead once a foe has fallen, Corpse Burst while two foes are left, Grave Chill for the last
    one; Grave Shroud for a heavy blow with no corpse up (MP2.S11)."""
    fight = sim.state.fight
    assert fight is not None
    attack = "corpse_burst" if len(fight.reachable) > 1 else "grave_chill"
    return _raising("raise_the_dead", attack, "grave_shroud")(sim, stat, mode)


def _grounded(
    lay: str, attack: str, use: str = "", *wards: str, least: int = 1, early: bool = True, hurt: bool = False
) -> Callable[[Simulation, str, str], list[Move]]:
    """`lay` until the ground is so, unless `early` is off, and for a heavy blow after `wards`, or only for
    one that comes under half HP if `hurt`; on it `use` on a foe with `least` hits left or more, and `attack`
    between (MP2.S12)."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        to = next(e.params["to"] for e in sim.rules.data.effects if e.id == f"own_{lay}")
        laid = fight.ground is not None and fight.ground.id == to
        guards = [_guard(stat, w) for w in ((*wards, lay) if laid else (lay,))]
        heavy = mode == "fight" and _heavy(sim) and (not hurt or sim.state.hp * 2 < sim.state.max_hp)
        if mode == "defend" or (early and not laid) or heavy:
            return guards
        ready = use and (laid or not early) and _first(sim).hits_left >= least
        return [*([_hit(sim, stat, use)] if ready else []), _hit(sim, stat, attack)]

    return moves


def _herding(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Knock Together while two foes are left, else Slam to the Ground (MP2.S12)."""
    fight = sim.state.fight
    assert fight is not None
    if mode == "defend":
        return []
    two = [_hit(sim, stat, "knock_together")] if len(fight.reachable) > 1 else []
    return [*two, _hit(sim, stat, "slam_to_the_ground")]


KITS = (
    Kit("Frost today", "frost", ("rime_dart", "frost_shell"), _plain("rime_dart", "frost_shell"),
        "Icicle, and Frost Shell for a heavy blow", today=True),
    Kit("Icebreaker", "frost", ("rime_dart", "locked_joints", "hairline"), _icebreaker,
        "Icicle to chill, Freeze Solid to freeze, Crack the Ice while it is held; plain guards"),
    Kit("Icicle Rack", "frost", ("rime_dart", "grow_a_fang", "all_teeth"), _icicle_rack,
        "Grow Icicles until the icicles held would fell the foe, or for a heavy blow; then Launch Icicles"),
    Kit("Long Freeze", "frost", ("numbing_air", "locked_joints"), _long_freeze,
        "Spreading Chill to chill, Freeze Solid on a chilled foe; plain guards"),
    Kit("Water today", "tide", ("water_lash", "tideward"), _plain("water_lash"),
        "Water Lash over and over; Ebb is not used", today=True),
    Kit("Water today, dodging", "tide", ("water_lash", "tideward"), _stepping("water_lash", "tideward"),
        "Water Lash, and Ebb for a heavy blow; shown to compare, held to nothing", aside=True),
    Kit("Drowner", "tide", ("water_lash", "lungful"), _drowner,
        "Drown, and Water Lash for a heavy blow; plain guards"),
    Kit("Washer", "tide", ("water_lash", "clear_spring"), _plain("water_lash", "clear_spring"),
        "Water Lash, and Healing Spring for a heavy blow"),
    Kit("Millwheel", "tide", ("water_lash", "backwash", "round_again"), _millwheel,
        "Returning Wave for a heavy blow, else Toppling Wave, Water Lash between"),
    Kit("Ebb and Flood", "tide", ("water_lash", "turn_the_tide"), _ebb_and_flood,
        "Turn the Tide to Low Water, turn it again at 2 gathered water or for a heavy blow; Water Lash"),
    Kit("Ebb and Flood, Release the Flood", "tide", ("water_lash", "turn_the_tide", "floodmark"), _floodmark,
        "Low Water throughout, a plain guard for a heavy blow, and Release the "
        "Flood once the water held is enough"),
    Kit("Spirit today", "spirit", ("y_ghost_touch",), _plain("y_ghost_touch"),
        "Ghost Touch over and over", stat="resolve", today=True),
    Kit("Exorcist", "spirit", ("name_the_guest", "y_ghost_touch"), _exorcist,
        "Spirit Breaker, then Ghost Touch while the foe is Sundered; plain guards", stat="resolve"),
    Kit("Caller", "spirit", ("y_ghost_touch", "aunts_warning"), _plain("y_ghost_touch", "aunts_warning"),
        "Ghost Touch, and Spirit's Warning for a heavy blow", stat="resolve"),
    Kit("Ghostwalker", "spirit", ("cold_hand", "thin"), _stepping("cold_hand", "thin"),
        "Ghost Hand, and Ghost Form for a heavy blow, which takes the foe's strength", stat="resolve"),
    Kit("Caller and Ghostwalker", "spirit", ("cold_hand", "thin", "aunts_warning"),
        _stepping("cold_hand", "thin", "aunts_warning"),
        "Ghost Hand, and Ghost Form or else Spirit's Warning for a heavy blow", stat="resolve"),
    Kit("Host, the Bear", "spirit", ("let_the_bear_in",), _host_bear,
        "Bear Spirit once, then plain attacks, and a plain guard for a heavy blow", stat="resolve"),
    Kit("Host, the Thief", "spirit", ("y_ghost_touch", "let_the_thief_in"), _host_thief,
        "Thief Spirit once, then Ghost Touch", stat="resolve"),
    Kit("Shadow today", "shadow", ("pinch_of_night", "veil_of_soot"),
        _plain("pinch_of_night", "veil_of_soot"),
        "Fistful of Dusk, and Smoke Veil for a heavy blow", stat="agility", today=True),
    Kit("Backstabber", "shadow", ("pinch_of_night", "unseen", "one_clean_cut"),
        _mixed("one_clean_cut", "pinch_of_night", dodge="unseen"),
        "Clean Cut when it is ready, opened a turn later, Fistful of Dusk between, Vanish for a heavy blow",
        stat="agility"),
    Kit("Backstabber, Common", "shadow", ("pinch_of_night", "unseen"),
        _mixed("pinch_of_night", dodge="unseen"),
        "Fistful of Dusk, and Vanish for a heavy blow", stat="agility"),
    Kit("Terror", "shadow", ("something_behind_you", "scared_stiff", "lights_going_out"),
        _mixed(("frightened", "scared_stiff"), "lights_going_out", "something_behind_you", "scared_stiff"),
        "Wave of Fear or Sudden Fright to frighten, Prey on Fear while it lasts", stat="agility"),
    Kit("Terror, Common", "shadow", ("something_behind_you", "scared_stiff"),
        _mixed(("frightened", "scared_stiff"), "something_behind_you", "scared_stiff"),
        "Sudden Fright to frighten, Prey on Fear while it lasts", stat="agility"),
    Kit("Strength-thief", "shadow", ("pinch_of_night", "lift_the_nerve"),
        _mixed("pinch_of_night", wards=("lift_the_nerve",)),
        "Fistful of Dusk, and Steal Strength for a heavy blow", stat="agility"),
    Kit("Wind today", "wind", ("hard_gust",), _plain("hard_gust"),
        "Shove over and over; plain guards", stat="agility", today=True),
    Kit("Skirmisher", "wind", ("hard_gust", "in_and_out"),
        _mixed("hard_gust", dodge="in_and_out", surge="in_and_out"),
        "Wind Dash whenever it is ready, then Shove", stat="agility"),
    Kit("Arrow-turner", "wind", ("hard_gust", "lee_side", "return_post"),
        _mixed("hard_gust", dodge="lee_side", wards=("return_post",)),
        "Shove, and Wind Shield or else Rebound for a heavy blow", stat="agility"),
    Kit("Arrow-turner, Common", "wind", ("hard_gust", "lee_side"),
        _mixed("hard_gust", dodge="lee_side"),
        "Shove, and Wind Shield for a heavy blow", stat="agility"),
    Kit("Breath-taker", "wind", ("winded", "stolen_breath"),
        _mixed(("winded", "stolen_breath"), "winded"),
        "Steal Breath, then Breathless Strike while it lasts; plain guards", stat="agility"),
    Kit("Skydancer", "wind", ("hard_gust", "leave_the_ground"),
        _mixed("hard_gust", stance="leave_the_ground"),
        "Take Flight once, then Shove, and a plain guard for a heavy blow", stat="agility"),
    Kit("Skydancer, Dive Strike", "wind", ("hard_gust", "leave_the_ground", "stoop"), _stooping,
        "Take Flight once, Shove, Dive Strike once the momentum would fell the foe; plain guards",
        stat="agility"),
    Kit("Momentum", "wind", ("hard_gust", "stoop", "crashing_winds"), _racing,
        "Shove, Crashing Winds on a foe still standing up, Dive Strike to finish; never guards",
        stat="agility", path=True),
    Kit("Storm today", "storm", ("spark_bolt", "static_skin"), _plain("spark_bolt", "static_skin"),
        "Static Dart, and Static Skin for a heavy blow", stat="agility", today=True),
    Kit("Forklight", "storm", ("jumping_spark", "grounding_strike"),
        _mixed(("held", "grounding_strike"), "jumping_spark", "grounding_strike"),
        "Forked Shock to hold, Grounding Strike while it lasts; plain guards", stat="agility"),
    Kit("Stormcell", "storm", ("spark_bolt", "static_coat", "discharge_all"),
        _banking("spark_bolt", "static_coat", "discharge_all", "static", 1),
        "Build Charge whenever it is ready, then Release Charge, or Static Dart with no charge held",
        stat="agility"),
    Kit("First Strike", "storm", ("before_the_thunder", "eyeblink"),
        _mixed("before_the_thunder", surge="eyeblink"),
        "Lightning Speed whenever it is ready, then Piercing Bolt", stat="agility"),
    Kit("First Strike, Common", "storm", ("before_the_thunder",), _plain("before_the_thunder"),
        "Piercing Bolt over and over; plain guards", stat="agility"),
    Kit("Stone today", "stone", ("rock_fist", "granite_hide"), _plain("rock_fist", "granite_hide"),
        "Rock Fist, and Granite Hide for a heavy blow", stat="vigor", today=True),
    Kit("Bastion", "stone", ("rock_fist", "dig_in", "not_today"),
        _mixed("rock_fist", wards=("not_today", "dig_in")),
        "Rock Fist, and Stand Fast or else Dig In for a heavy blow", stat="vigor"),
    Kit("Bastion, Common", "stone", ("rock_fist", "dig_in"), _plain("rock_fist", "dig_in"),
        "Rock Fist, and Dig In for a heavy blow", stat="vigor"),
    Kit("Statue-maker", "stone", ("rock_fist", "stone_grip", "last_expression"), _statues,
        "Stone Grip to hold, Statue Breaker while it lasts, Rock Fist between; plain guards", stat="vigor"),
    Kit("Iron today", "iron", ("tempered_edge", "iron_skin"), _plain("tempered_edge", "iron_skin"),
        "Tempered Edge, and Iron Skin for a heavy blow", stat="vigor", today=True),
    Kit("Arms-breaker", "iron", ("shear_the_rivets", "finders_keepers"),
        _mixed(("sundered", "finders_keepers"), "shear_the_rivets"),
        "Break Guard, then Scrap Strike while the guard is broken; plain guards", stat="vigor"),
    Kit("Arms-breaker, Common", "iron", ("shear_the_rivets",), _plain("shear_the_rivets"),
        "Break Guard over and over; plain guards", stat="vigor"),
    Kit("Rack of Arms", "iron", ("tempered_edge", "change_arms"),
        _turning("change_arms", "Heavy", "tempered_edge"),
        "Switch Weapon to Long for a heavy blow, and to Heavy when next it is turned; Tempered Edge",
        stat="vigor"),
    Kit("Bladecaller", "iron", ("tempered_edge", "hanging_knife", "send_them_all"),
        _banking("tempered_edge", "hanging_knife", "send_them_all", "blade"),
        "Floating Blade until the blades held would fell the foe, then Launch Blades", stat="vigor"),
    Kit("Lodestone", "iron", ("drag_by_the_mail", "clash_together"),
        _mixed("clash_together", "drag_by_the_mail"),
        "Magnet Crash whenever it can be paid for, Magnet Pull after that; plain guards", stat="vigor"),
    Kit("Lodestone, Common", "iron", ("drag_by_the_mail",), _plain("drag_by_the_mail"),
        "Magnet Pull over and over; plain guards", stat="vigor"),
    Kit("Growth today", "growth", ("thorn_spray", "barkskin"), _plain("thorn_spray", "barkskin"),
        "Thorn Spray, and Barkskin for a heavy blow", stat="presence", today=True),
    Kit("Bramblehide", "growth", ("thorn_spray", "bristle", "deep_bark"), _bramblehide,
        "Sharp Thorns whenever it has run out, Thorn Spray between, and Healing Bark for a heavy blow",
        stat="presence"),
    Kit("Bramblehide, Common", "growth", ("thorn_spray", "deep_bark"), _plain("thorn_spray", "deep_bark"),
        "Thorn Spray, and Healing Bark for a heavy blow", stat="presence"),
    Kit("Spore-farmer", "growth", ("puffball", "dream_cap"), _mixed("dream_cap", "puffball"),
        "Dizzying Spores whenever it is ready, Poison Spores between; plain guards", stat="presence"),
    Kit("Spore-farmer, Common", "growth", ("puffball",), _plain("puffball"),
        "Poison Spores over and over; plain guards", stat="presence"),
    Kit("Beast today", "beast", ("rending_claws", "thick_hide"), _plain("rending_claws", "thick_hide"),
        "Rending Claws, and Thick Hide for a heavy blow", stat="vigor", today=True),
    Kit("Quarry-hunter", "beast", ("rending_claws", "blood_scent", "run_it_down"),
        _mixed(("bleeding", "run_it_down"), "rending_claws", surge="blood_scent"),
        "Blood Scent whenever it is ready, Rending Claws, then Hunt the Wounded "
        "while it bleeds", stat="vigor"),
    Kit("Many-shapes", "beast", ("rending_claws", "change_skin"),
        _turning("change_skin", "Wolf", "rending_claws"),
        "Shapeshift at once and at each heavy blow, plain attacks between, as Claws costs mana",
        stat="vigor"),
    Kit("Red Mist", "beast", ("rending_claws", "no_leash", "taste_of_it"),
        _mixed("taste_of_it", "rending_claws", stance="no_leash"),
        "Go Feral once, then Reckless Bite", stat="vigor"),
    Kit("Red Mist, Common", "beast", ("rending_claws", "no_leash"),
        _mixed("rending_claws", stance="no_leash"),
        "Go Feral once, then Rending Claws", stat="vigor"),
    Kit("Light today", "light", ("glare", "bright_ward"), _plain("glare", "bright_ward"),
        "Glare, and Bright Ward for a heavy blow", stat="resolve", today=True),
    Kit("Judge", "light", ("glare", "sentence", "harsh_noon"),
        _mixed(("blinded", "sentence"), "harsh_noon", "glare"),
        "Blinding Flash or Glare to blind, Strike the Blind while it lasts", stat="resolve"),
    Kit("Judge, Common", "light", ("glare", "sentence"), _mixed(("blinded", "sentence"), "glare"),
        "Glare to blind, Strike the Blind while it lasts", stat="resolve"),
    Kit("Mirror-smith", "light", ("glare", "split_beam", "bright_shield"),
        _mixed(("blinded", "split_beam"), "glare", wards=("bright_shield",)),
        "Glare, then Split Beam at a blinded foe, and Blinding Shield for a heavy blow", stat="resolve"),
    Kit("Mirror-smith, Common", "light", ("glare", "bright_shield"),
        _mixed("glare", wards=("bright_shield",)),
        "Glare, and Blinding Shield for a heavy blow", stat="resolve"),
    Kit("Dawnkeeper", "light", ("glare", "first_light", "noonfall"),
        _banking("glare", "first_light", "noonfall", "dawn"),
        "Gather Light until Sunburst would fell the foe, then Sunburst", stat="resolve"),
    Kit("Life today", "life", ("lifesear", "hearthward"), _plain("lifesear", "hearthward"),
        "Lifesear, and Hearthward for a heavy blow", stat="resolve", today=True),
    Kit("Field Healer", "life", ("lifesear", "steady_pulse", "clean_hands"),
        _mixed("lifesear", wards=("steady_pulse",), mend="clean_hands"),
        "Lifesear, Steady Healing for a heavy blow, and Cleansing Heal under half HP", stat="resolve"),
    Kit("Field Healer, Common", "life", ("lifesear", "steady_pulse"),
        _mixed("lifesear", wards=("steady_pulse",)),
        "Lifesear, and Steady Healing for a heavy blow", stat="resolve"),
    Kit("Battle-mender", "life", ("give_and_take", "bright_blow"), _mixed("bright_blow", "give_and_take"),
        "Healing Bolt over and over, Healing Strike without the mana; plain guards", stat="resolve"),
    Kit("Battle-mender, Common", "life", ("give_and_take",), _mixed("give_and_take"),
        "Healing Strike over and over; plain guards", stat="resolve"),
    Kit("Won't Stay Down", "life", ("lifesear", "one_more", "back_on_your_feet"),
        _mixed("lifesear", wards=("back_on_your_feet", "one_more")),
        "Lifesear, and Fast Recovery or else Refuse to Fall for a heavy blow", stat="resolve"),
    Kit("Won't Stay Down, Common", "life", ("lifesear", "one_more"), _mixed("lifesear", wards=("one_more",)),
        "Lifesear, and Refuse to Fall for a heavy blow", stat="resolve"),
    Kit("Death today", "death", ("grave_chill", "grave_shroud"), _plain("grave_chill", "grave_shroud"),
        "Grave Chill, and Grave Shroud for a heavy blow", stat="resolve", today=True),
    Kit("Reaper", "death", ("grave_chill", "gleaning", "call_time"),
        _mixed(("withered", "call_time"), "grave_chill"),
        "Grave Chill, then Reaping Strike while it withers; plain guards", stat="resolve"),
    Kit("Reaper, Common", "death", ("grave_chill", "gleaning"),
        _mixed(("withered", "gleaning"), "grave_chill"),
        "Grave Chill, then Drain the Withered while it withers; plain guards", stat="resolve"),
    Kit("Witherer", "death", ("grey_touch", "years_at_once"),
        _mixed(("withered", "years_at_once"), "grey_touch"),
        "Withering Touch, then Rapid Decay whenever it is ready; plain guards", stat="resolve"),
    Kit("Witherer, Common", "death", ("grey_touch",), _mixed("grey_touch"),
        "Withering Touch over and over; plain guards", stat="resolve"),
    Kit("Flame today", "flame", ("cinder_shot", "ember_mantle"), _plain("cinder_shot", "ember_mantle"),
        "Cinder Shot, and Ember Mantle for a heavy blow", today=True),
    Kit("Slow Burner", "flame", ("tinderline", "last_match"),
        _mixed(("burning", "last_match"), "tinderline"),
        "Spreading Flame, then Fan the Flames while the foe burns; plain guards"),
    Kit("Slow Burner, Common", "flame", ("tinderline",), _plain("tinderline"),
        "Spreading Flame over and over; plain guards"),
    Kit("Furnace", "flame", ("cinder_shot", "bank_the_fire", "vent"),
        _letting_go("cinder_shot", "bank_the_fire", "vent", "heat"),
        "Build Heat whenever it is ready, and Release Heat at 2 heat between; plain guards"),
    Kit("Smelter", "flame", ("glowing_hilt", "slagged_plate"),
        _mixed(("disarmed", "slagged_plate"), "glowing_hilt"),
        "Red-Hot Hilt, then Melt Armour while the foe is disarmed; plain guards"),
    Kit("Smelter, Common", "flame", ("glowing_hilt",), _plain("glowing_hilt"),
        "Red-Hot Hilt over and over; plain guards"),
    Kit("Mind today", "mind", ("dread_word", "foreseen_blow"), _plain("dread_word", "foreseen_blow"),
        "Dread Word, and Foreseen Blow for a heavy blow", today=True),
    Kit("Puppeteer", "mind", ("wrong_friend", "idle_hands"), _mixed("idle_hands", "wrong_friend"),
        "Drop Your Weapons whenever it is ready, Confuse between; plain guards"),
    Kit("Puppeteer, Common", "mind", ("wrong_friend",), _plain("wrong_friend"),
        "Confuse over and over; plain guards"),
    Kit("Illusionist", "mind", ("dread_word", "three_of_me", "crowded_room"),
        _mixed("dread_word", wards=("three_of_me", "crowded_room")),
        "Dread Word, with an image if one is there, and Mirror Images or Confusing Aura for a heavy blow"),
    Kit("Illusionist, Common", "mind", ("dread_word", "crowded_room"), _plain("dread_word", "crowded_room"),
        "Dread Word, and Confusing Aura for a heavy blow", crowd=True),
    Kit("Nightmare-weaver", "mind", ("dread_word", "plant_a_doubt", "wake_screaming"),
        _banking("dread_word", "plant_a_doubt", "wake_screaming", "dread"),
        "Build Dread until the dread held would fell the foe, then Unleash Dread"),
    Kit("Song today", "song", ("cracking_note", "steady_note"), _plain("cracking_note", "steady_note"),
        "Shatter Note, and Steady Note for a heavy blow", stat="presence", today=True),
    Kit("Versemaker", "song", ("cracking_note", "pick_a_verse", "bring_it_home"),
        _banking("cracking_note", "pick_a_verse", "bring_it_home", "verse"),
        "Sing a Verse until the verses held would fell the foe, then Sing the Chorus", stat="presence"),
    Kit("Lullabist", "song", ("cracking_note", "hush_now", "everybody_down"),
        _mixed("everybody_down", "hush_now", "cracking_note"),
        "Mass Slumber, or else Sleep Song, whenever it is ready, Shatter Note between; plain guards",
        stat="presence"),
    Kit("Lullabist, Common", "song", ("cracking_note", "hush_now"), _mixed("hush_now", "cracking_note"),
        "Sleep Song whenever it is ready, Shatter Note between; plain guards", stat="presence"),
    Kit("Bellringer", "song", ("strike_the_bell", "right_note"),
        _mixed(("shaken", "right_note"), "strike_the_bell"),
        "Strike the Bell, then Piercing Note while the foe is shaken; plain guards", stat="presence"),
    Kit("Binding today", "binding", ("knotted_spite", "debt_ward"), _plain("knotted_spite", "debt_ward"),
        "Hex Bolt, and Returned in Kind for a heavy blow", today=True),
    Kit("Jinx-layer", "binding", ("crossed_stars", "everything_at_once"),
        _mixed(("cursed", "everything_at_once"), "crossed_stars"),
        "Twin Curse, then Punish the Cursed whenever it is ready; plain guards"),
    Kit("Jinx-layer, Common", "binding", ("crossed_stars",), _mixed("crossed_stars"),
        "Twin Curse over and over; plain guards"),
    Kit("Same Rope", "binding", ("shared_skin", "pull_the_knot"),
        _mixed("shared_skin", wards=("pull_the_knot",)),
        "Shared Pain, and Tripping Rope for a heavy blow"),
    Kit("Same Rope, Common", "binding", ("shared_skin",), _mixed("shared_skin"),
        "Shared Pain over and over; plain guards"),
    Kit("Seal-setter", "binding", ("knotted_spite", "sealed_step", "written_ring"),
        _sealing(_mixed("knotted_spite", wards=("sealed_step", "written_ring"))),
        "Hex Bolt, and Binding Seal or else Cursed Circle for a heavy blow"),
    Kit("Seal-setter, Common", "binding", ("knotted_spite", "sealed_step"),
        _sealing(_mixed("knotted_spite", wards=("sealed_step",))),
        "Hex Bolt, and Binding Seal for a heavy blow"),
    Kit("Space today", "space", ("rend", "bent_path"), _plain("rend", "bent_path"),
        "Rend, and Crooked Space for a heavy blow", stat="agility", today=True),
    Kit("Blink-fighter", "space", ("rend", "half_a_step_out", "behind_you"),
        _mixed("behind_you", "rend", dodge="half_a_step_out"),
        "Strike from Behind over and over, Phase Out for a heavy blow", stat="agility"),
    Kit("Blink-fighter, Common", "space", ("rend", "half_a_step_out"),
        _mixed("rend", dodge="half_a_step_out"),
        "Rend, and Phase Out for a heavy blow", stat="agility"),
    Kit("Doorkeeper", "space", ("rend", "bad_door", "maze_of_doors"),
        _mixed("rend", wards=("maze_of_doors", "bad_door")),
        "Rend, and Maze of Doors or else Portal Guard for a heavy blow", stat="agility"),
    Kit("Doorkeeper, Common", "space", ("rend", "bad_door"), _mixed("rend", wards=("bad_door",)),
        "Rend, and Portal Guard for a heavy blow", stat="agility"),
    Kit("Blood today", "blood", ("blood_lash", "thick_blood"), _plain("blood_lash", "thick_blood"),
        "Blood Lash, and Thick Blood for a heavy blow", stat="vigor", today=True),
    Kit("Bleeder", "blood", ("paper_cuts", "pull_the_thread"),
        _mixed(("bleeding", "pull_the_thread"), "paper_cuts"),
        "Bleeding Cuts, then Tear the Wound wide whenever it is ready; plain guards", stat="vigor"),
    Kit("Bleeder, Common", "blood", ("paper_cuts",), _mixed("paper_cuts"),
        "Bleeding Cuts over and over; plain guards", stat="vigor"),
    Kit("Blood-payer", "blood", ("bloodletting_cut", "pay_up_front"),
        _mixed("pay_up_front", "bloodletting_cut"),
        "Costly Strike whenever it is ready, Bloodletting Cut between; plain guards", stat="vigor"),
    Kit("Feaster", "blood", ("bloodletting_cut", "drink_deep", "fresh_vigour"),
        _mixed(("bleeding", "drink_deep"), "bloodletting_cut", wards=("fresh_vigour",)),
        "Bloodletting Cut, then Drink Blood while it bleeds, and Blood Renewal for "
        "a heavy blow", stat="vigor"),
    Kit("Feaster, Common", "blood", ("bloodletting_cut", "drink_deep"),
        _mixed(("bleeding", "drink_deep"), "bloodletting_cut"),
        "Bloodletting Cut, then Drink Blood while it bleeds; plain guards", stat="vigor"),
    # MP2.S6 (D-198): stances that do more.
    Kit("Living Torch", "flame", ("cinder_shot", "wickskin", "gutter"),
        _mixed("gutter", "cinder_shot", stance="wickskin"),
        "Living Torch once, then Ring of Fire whenever it is ready, Cinder Shot between; plain guards"),
    Kit("Living Torch, Common", "flame", ("cinder_shot", "wickskin"),
        _mixed("cinder_shot", stance="wickskin"),
        "Living Torch once, then Cinder Shot, and a plain guard for a heavy blow"),
    Kit("Sunbearer", "light", ("glare", "raise_the_lamp"), _turning("raise_the_lamp", "Unblinking", "glare"),
        "Raise the Lamp at once and at each heavy blow, which turns it to its other side; Glare between",
        stat="resolve"),
    Kit("Cold One", "death", ("grave_chill", "hold_your_breath"),
        _mixed("grave_chill", stance="hold_your_breath"),
        "Deathly Cold once, then Grave Chill, and a plain guard for a heavy blow", stat="resolve"),
    Kit("Ballad-keeper", "song", ("cracking_note", "strike_up"),
        _turning("strike_up", "March", "cracking_note"),
        "Rising Song for the March at once, and turn at each heavy blow; Shatter "
        "Note between", stat="presence"),
    Kit("Weightless", "space", ("rend", "go_light"), _turning("go_light", "Heavy", "rend"),
        "Shift Weight at once and at each heavy blow, which turns it to its other side; Rend between",
        stat="agility"),
    # MP2.S7 (D-198): spare health.
    Kit("Cold Shell", "frost", ("rime_dart", "rimecoat", "shed_ice"),
        _shelled("rime_dart", "rimecoat", "shed_ice"),
        "Ice Armour for a heavy blow, or if none is up while no foe strikes, Shatter Ice while one is, "
        "Icicle otherwise"),
    Kit("Cold Shell, Common", "frost", ("rime_dart", "rimecoat"), _shelled("rime_dart", "rimecoat"),
        "Ice Armour for a heavy blow, or if none is up while no foe strikes, then Icicle"),
    Kit("Plate-shedder", "iron", ("tempered_edge", "layer_on", "burst_the_buckles"),
        _shelled("tempered_edge", "layer_on", "burst_the_buckles"),
        "Armour Up for a heavy blow, or if none is up while no foe strikes, Burst Armour while one is, "
        "Tempered Edge otherwise", stat="vigor"),
    Kit("Plate-shedder, Common", "iron", ("tempered_edge", "layer_on"),
        _shelled("tempered_edge", "layer_on"),
        "Armour Up for a heavy blow, or if none is up while no foe strikes, then Tempered Edge",
        stat="vigor"),
    Kit("Barkwarden", "growth", ("thorn_spray", "new_bark"), _shelled("thorn_spray", "new_bark"),
        "Bark Shell for a heavy blow, or if none is up while no foe strikes, then Thorn Spray",
        stat="presence"),
    Kit("Brimming", "life", ("lifesear", "hearthward", "overfull"), _brimming,
        "Lifesear, Hearthward for a heavy blow, and Overheal while no foe strikes", stat="resolve"),
    Kit("Bone-wearer", "death", ("grave_chill", "gather_bones", "rattle"),
        _shelled("grave_chill", "gather_bones", "rattle"),
        "Gather Bones for a heavy blow, or if none is up while no foe strikes, Throw Bones while one is, "
        "Grave Chill otherwise", stat="resolve"),
    Kit("Bone-wearer, Common", "death", ("grave_chill", "gather_bones"),
        _shelled("grave_chill", "gather_bones"),
        "Gather Bones for a heavy blow, or if none is up while no foe strikes, then Grave Chill",
        stat="resolve"),
    # MP2.S8 (D-198): answering a move, and tied foes.
    Kit("Circuit-breaker", "storm", ("interrupt", "counter_shock"),
        _answering("interrupt", "guard", "counter_shock"),
        "Interrupt, Counter Shock on a foe about to land a heavy blow, and a plain guard when two are",
        stat="agility"),
    Kit("Circuit-breaker, Common", "storm", ("interrupt",),
        _answering("interrupt", "guard", "interrupt"),
        "Interrupt, on a foe about to land a heavy blow first, and a plain guard when two are",
        stat="agility"),
    Kit("Champion", "light", ("glare", "heavy_parry", "perfect_parry"), _champion,
        "Perfect Parry whenever it is ready and a foe strikes, Heavy Parry for a heavy blow, Glare between",
        stat="resolve"),
    Kit("Champion, Common", "light", ("glare", "heavy_parry"), _answering("glare", "heavy_parry"),
        "Glare, and Heavy Parry for a heavy blow", stat="resolve"),
    Kit("Chess-player", "mind", ("read_the_guard", "think_ahead"), _chess_player,
        "Read the Guard, on a foe that guards first, and Think Ahead or a plain guard for a heavy blow"),
    Kit("Knot-maker", "binding", ("tie_together", "tie_them_all", "debt_ward"),
        _tying("tie_together", "tie_them_all", "debt_ward"),
        "Tie Them All while no foes are tied, then Tie Together, and Returned in Kind for a heavy blow"),
    Kit("Knot-maker, Common", "binding", ("tie_together", "debt_ward"),
        _tying("tie_together", "tie_together", "debt_ward"),
        "Tie Together over and over, and Returned in Kind for a heavy blow"),
    Kit("Hive", "mind", ("wrong_friend", "link_minds", "link_all_minds", "foreseen_blow"),
        _tying("wrong_friend", "link_all_minds", "foreseen_blow"),
        "Link All Minds while no foes are tied, then Confuse, and Foreseen Blow for a heavy blow"),
    Kit("Hive, Common", "mind", ("wrong_friend", "link_minds", "foreseen_blow"),
        _tying("wrong_friend", "link_minds", "foreseen_blow"),
        "Link Minds while no foes are tied, then Confuse, and Foreseen Blow for a heavy blow"),
    Kit("Blood-twin", "blood", ("blood_link", "strike_the_link", "thick_blood"),
        _tying("strike_the_link", "blood_link", "thick_blood", "blood_link"),
        "Blood Link while no foes are tied and on a foe alone, then Strike the Link, and Thick Blood for a "
        "heavy blow", stat="vigor"),
    Kit("Blood-twin, Common", "blood", ("blood_link", "thick_blood"),
        _tying("blood_link", "blood_link", "thick_blood"),
        "Blood Link over and over, and Thick Blood for a heavy blow", stat="vigor"),
    # MP2.S9 (D-198): now or later.
    Kit("Fuse-layer", "flame", ("cinder_shot", "delayed_blast", "detonate"), _fuse,
        "Delayed Blast for a heavy blow, or on a foe with three hits or more, then Cinder Shot, and Detonate "
        "once the foe burns; plain guards"),
    Kit("Slow Avalanche", "stone", ("rock_fist", "start_a_rockslide", "avalanche"),
        _sliding("start_a_rockslide", "avalanche"),
        "Start a Rockslide and Avalanche for a heavy blow or on a foe with three hits or more, and plain "
        "guards until they land; Avalanche first against several foes, Rock Fist on smaller ones",
        stat="vigor"),
    Kit("Slow Avalanche, Common", "stone", ("rock_fist", "start_a_rockslide"), _sliding("start_a_rockslide"),
        "Start a Rockslide for a heavy blow or on a foe with three hits or more, and plain guards until it "
        "lands; Rock Fist on smaller ones", stat="vigor"),
    Kit("Seed-sower", "growth", ("thorn_spray", "healing_seed", "early_harvest"), _sowing(True),
        "Healing Seed for a heavy blow or while no foe strikes, Early Harvest instead under 70 % HP, Thorn "
        "Spray between", stat="presence"),
    Kit("Seed-sower, Common", "growth", ("thorn_spray", "healing_seed"), _sowing(False),
        "Healing Seed for a heavy blow or while no foe strikes, Thorn Spray between", stat="presence"),
    Kit("Borrower", "binding", ("knotted_spite", "borrow_strength", "pass_the_debt", "debt_ward"),
        _borrowing("knotted_spite", "pass_the_debt"),
        "Borrow Strength for a heavy blow, or on a foe with three hits or more, Pass the Debt while one is "
        "owed, Hex Bolt between, and Returned in Kind for a heavy blow while one is owed"),
    Kit("Borrower, Common", "binding", ("knotted_spite", "borrow_strength", "debt_ward"),
        _borrowing("knotted_spite"),
        "Borrow Strength for a heavy blow, or on a foe with three hits or more, Hex Bolt between, and "
        "Returned in Kind for a heavy blow while a debt is owed"),
    Kit("Exiler", "space", ("rend", "exile", "strike_the_fallen", "bent_path"), _exiler,
        "Exile on a foe with three hits or more that shows a strike, Strike the Fallen while it is down, "
        "Crooked Space for another's heavy blow, Rend between, and a plain guard while none is in reach",
        stat="agility"),
    # MP2.S10 (D-198): holding harm.
    Kit("Rewinder", "space", ("rend", "spread_the_pain", "turn_back_time"), _rewinding(),
        "Rend, Spread the Pain for a heavy blow, and Turn Back Time after a turn that cost 15 % HP or more",
        stat="agility"),
    Kit("Rewinder, Common", "space", ("rend", "spread_the_pain"), _rewinding(undo=False),
        "Rend, and Spread the Pain for a heavy blow", stat="agility"),
    Kit("Burden-bearer", "life", ("lifesear", "take_their_pain", "ease_the_pain"), _bearing(),
        "Lifesear, Take Their Pain for a heavy blow, and Ease the Pain while 10 % HP or more is held",
        stat="resolve"),
    Kit("Burden-bearer, Common", "life", ("lifesear", "take_their_pain"), _bearing(ease=False),
        "Lifesear, and Take Their Pain for a heavy blow", stat="resolve"),
    Kit("Scarred", "blood", ("bloodletting_cut", "gather_scars", "avenge_scars", "thick_blood"), _scarred,
        "Bloodletting Cut, Avenge Scars once there are as many as the foe needs, Gather Scars for the first "
        "heavy blow and Thick Blood for the others", stat="vigor"),
    # MP2.S11 (D-198): a body beside you.
    Kit("Rodsetter", "storm", ("spark_bolt", "lightning_rod", "blow_up_the_rod"),
        _raising("lightning_rod", "spark_bolt", spend="blow_up_the_rod", least=3),
        "Lightning Rod whenever none stands, Blow Up the Rod on a foe with three hits or more, Spark Bolt "
        "between", stat="agility"),
    Kit("Rodsetter, Common", "storm", ("spark_bolt", "lightning_rod"),
        _raising("lightning_rod", "spark_bolt"), "Lightning Rod whenever none stands, and Spark Bolt",
        stat="agility"),
    Kit("Golem-maker", "stone", ("rock_fist", "stone_golem", "repair_golem"),
        _raising("stone_golem", "rock_fist", mend="repair_golem"),
        "Stone Golem whenever none stands, Repair Golem while it is one blow from falling, and Rock Fist",
        stat="vigor"),
    Kit("Pack-leader", "beast", ("rending_claws", "call_a_wolf", "hunt_together"),
        _raising("call_a_wolf", "rending_claws", spend="hunt_together"),
        "Call a Wolf whenever none stands, Hunt Together while it does, and Rending Claws", stat="vigor"),
    Kit("Pack-leader, Common", "beast", ("rending_claws", "call_a_wolf"),
        _raising("call_a_wolf", "rending_claws"), "Call a Wolf whenever none stands, and Rending Claws",
        stat="vigor"),
    Kit("Raiser", "death", ("grave_chill", "raise_the_dead", "corpse_burst", "grave_shroud"), _corpse_raiser,
        "Raise the Dead once a foe has fallen, Corpse Burst while two foes are left, Grave Shroud for a "
        "heavy blow, and Grave Chill", stat="resolve", crowd=True),
    Kit("Raiser, Common", "death", ("grave_chill", "raise_the_dead", "grave_shroud"),
        _raising("raise_the_dead", "grave_chill", "grave_shroud"),
        "Raise the Dead once a foe has fallen, Grave Shroud for a heavy blow, and Grave Chill",
        stat="resolve", crowd=True),
    # MP2.S12 (D-198): the ground changes.
    Kit("Rink-maker", "frost", ("rime_dart", "sheet_ice", "through_the_ice"),
        _grounded("sheet_ice", "rime_dart", "through_the_ice", least=2),
        "Sheet Ice until the ground is icy and for a heavy blow, Through the Ice on a foe with two hits or "
        "more, and Icicle"),
    Kit("Rink-maker, Common", "frost", ("rime_dart", "sheet_ice"), _grounded("sheet_ice", "rime_dart"),
        "Sheet Ice until the ground is icy and for a heavy blow, and Icicle"),
    Kit("Rain-caller", "tide", ("water_lash", "soak_the_ground", "sweep_their_feet"),
        _grounded("soak_the_ground", "water_lash", "sweep_their_feet", early=False),
        "Sweep Their Feet, and Soak the Ground for a heavy blow"),
    Kit("Rain-caller, Common", "tide", ("water_lash", "soak_the_ground"),
        _grounded("soak_the_ground", "water_lash", early=False, hurt=True),
        "Water Lash, and Soak the Ground for a heavy blow under half HP"),
    Kit("Ground-shaper", "stone", ("rock_fist", "break_the_ground", "open_a_pit"),
        _grounded("break_the_ground", "rock_fist", "", "open_a_pit"),
        "Break the Ground until it is broken, Open a Pit for a heavy blow, and Rock Fist", stat="vigor"),
    Kit("Ground-shaper, Common", "stone", ("rock_fist", "break_the_ground"),
        _grounded("break_the_ground", "rock_fist"),
        "Break the Ground until it is broken and for a heavy blow, and Rock Fist", stat="vigor"),
    Kit("Overgrower", "growth", ("thorn_spray", "tangled_ground", "strangling_vines"),
        _grounded("tangled_ground", "thorn_spray", "strangling_vines"),
        "Tangled Ground until the ground is overgrown and for a heavy blow, Strangling Vines whenever it is "
        "ready, and Thorn Spray", stat="presence"),
    Kit("Overgrower, Common", "growth", ("thorn_spray", "tangled_ground"),
        _grounded("tangled_ground", "thorn_spray"),
        "Tangled Ground until the ground is overgrown and for a heavy blow, and Thorn Spray",
        stat="presence"),
    Kit("Nightfall", "shadow", ("pinch_of_night", "put_out_the_lights", "strike_in_the_dark"),
        _grounded("put_out_the_lights", "pinch_of_night", "strike_in_the_dark"),
        "Put Out the Lights until the ground is dark and for a heavy blow, then Strike in the Dark",
        stat="agility"),
    Kit("Nightfall, Common", "shadow", ("pinch_of_night", "put_out_the_lights"),
        _grounded("put_out_the_lights", "pinch_of_night"),
        "Put Out the Lights until the ground is dark and for a heavy blow, and Fistful of Dusk",
        stat="agility"),
    Kit("Herder", "wind", ("slam_to_the_ground", "knock_together"), _herding,
        "Knock Together while two foes are left, else Slam to the Ground; plain guards", stat="agility"),
    Kit("Herder, Common", "wind", ("slam_to_the_ground",), _plain("slam_to_the_ground"),
        "Slam to the Ground over and over; plain guards", stat="agility"),
    *OWN_KITS,  # MP3 (D-199): the paths, one file for each affinity in `own_kits/`.
)  # fmt: skip


# Playing them -----------------------------------------------------------------------------------------------


def _plain_luck(rules: Rules) -> Rules:
    """The same rules with no lucky strong affinity (D-217). One stronger than the kit's own would send the
    level gains to its stat, so a row would measure the dice of the start and not the kit."""
    table = rules.data.affinity_rules
    rite = table.rite.model_copy(update={"strong_one_in": 10**9})
    return replace(
        rules, data=rules.data.model_copy(update={"affinity_rules": table.model_copy(update={"rite": rite})})
    )


_Made = tuple[GameData, Callable[[], Simulation]]
_MADE: dict[tuple[int, str, int, int], _Made] = {}  # By the tables, the first stat, the seed and the level.


def _character(rules: Rules, stat: str, seed: int, level: int) -> Simulation:
    """The character of this seed before any kit, the reader's own to change. Every kit with the same first
    stat starts from the same one, so it is made once and copied (D-241). The tables are kept with it, so no
    others can take their place in memory."""
    key = (id(rules.data), stat, seed, level)
    if key not in _MADE:
        _MADE[key] = (rules.data, bench.fresh_copies(_made(rules, stat, seed, level)))
    sim = _MADE[key][1]()
    sim.rules = rules
    return sim


def _made(rules: Rules, stat: str, seed: int, level: int) -> Simulation:
    data = rules.data
    order = [stat, *(s for s in ("vigor", "agility", "intellect", "resolve", "presence") if s != stat)]
    assert set(order) == set(STATS)
    array = sorted(data.origins.stat_array, reverse=True)
    sim = Simulation(GameState(), RngStreams.from_seed(seed), _plain_luck(rules), 1)
    create_character(
        sim,
        CharacterChoices(
            name="Sim", people=bench.SETUP["people"], origin=bench.SETUP["origin"], age=20, flaw="None",
            debt="None", stats=dict(zip(order, array, strict=True)), ruleset="affinity",
        ),
    )  # fmt: skip
    sim.rules = rules
    choose_profession(sim, "merchant")
    while sim.state.level < level:
        level_up(sim)
    sim.state.skill_offers.clear()
    return sim


def build(rules: Rules, kit: Kit, seed: int, level: int = LEVEL) -> Simulation:
    """A fresh character on the affinity ruleset who holds only the kit, at rank 1."""
    data, sim = rules.data, _character(rules, kit.stat, seed, level)
    for skill_id in kit.skills:
        rarity = next(s.rarity for s in data.skills if s.id == skill_id)
        sim.emit("skill_gained", {"skill": skill_id, "rank": 1, "rarity": rarity})
    if kit.rested:
        own.rested(sim)
    for skill in [s for s in data.skills_on(True) if s.id in kit.drawn]:
        own.use(sim, skill, "self")
    if kit.meals:
        sim.emit("meal_eaten", {"to": kit.meals, "tag": "held from the start"})
    return sim


@contextmanager
def _apart(kit: Kit) -> Iterator[None]:
    """Play a kit marked `apart` with its affinity's two paths side by side, as if they never met."""
    homes = {sys.modules[type(rule).__module__] for rule in own.RULES.values()} if kit.apart else set()
    kept = {home: home.met for home in homes if hasattr(home, "met")}
    for home in kept:
        home.met = lambda state, data, affinity: False
    try:
        yield
    finally:
        for home, met in kept.items():
            home.met = met


def measure(rules: Rules, kit: Kit, runs: int) -> dict[str, float]:
    """The kit's seven columns over seeds 1 to `runs`."""
    with _apart(kit):
        return _columns(rules, kit, runs)


def pair_wins(rules: Rules, kit: Kit, runs: int) -> float:
    """The share of fights against two elites that it wins, alone: the line for too strong. It is played at
    Level 1, where the line was set and the reports are run, whatever `LEVEL` is (D-251)."""
    with _apart(kit):
        return statistics.fmean(
            bench.fight_once(build(rules, kit, seed, 1), PAIR, kit.stat, _policy(kit))["win"]
            for seed in range(1, runs + 1)
        )


def _policy(kit: Kit) -> Callable[[Simulation, str, str], list[Move]]:

    def policy(sim: Simulation, stat: str, mode: str) -> list[Move]:
        """The kit's moves, then a plain attack and a plain guard, for when the engine refuses them."""
        attack = {"move": "attack", "stat": stat, "target": _first(sim).id}
        guard = {"move": "guard", "stat": stat}
        last = [guard, attack] if mode == "defend" else [attack, guard]  # The Thief bars guarding.
        return [*_once(sim, kit.policy(sim, stat, mode)), *last]

    return policy


def _columns(rules: Rules, kit: Kit, runs: int) -> dict[str, float]:
    policy = _policy(kit)
    fights = [s for s in bench.scenarios_for(rules.data) if s.id in FIGHTS]
    if any(k.crowd for k in KITS if k is kit or (kit.today and k.affinity == kit.affinity)):
        fights.append(CROWD)
    fights.append(PAIR)
    wins: dict[str, list[bool]] = {s.id: [] for s in fights}
    cut = exchanges = 0
    offense, survived, healed, left = [], [], [], []
    for seed in range(1, runs + 1):
        fresh = bench.fresh_copies(build(rules, kit, seed))
        for scenario in fights:
            got = bench.fight_once(fresh(), scenario, kit.stat, policy)
            wins[scenario.id].append(got["win"])
            if scenario not in (CROWD, PAIR):  # Control stays the three fights' own.
                cut, exchanges = cut + got["cut"], exchanges + got["exchanges"]
        offense.append(bench.offense_fight(fresh(), kit.stat, policy))
        defended = bench.defense_fight(fresh(), kit.stat, policy)
        survived.append(defended["survived"])
        healed.append(defended["healed"])
        left.append(defended["left"])
    return {
        "offense": statistics.fmean(offense),
        "defense": statistics.fmean(survived),
        "control": cut / exchanges,
        "sustain": statistics.fmean(healed) + statistics.fmean(left) / bench.SUSTAIN_AT,
        **{f: statistics.fmean(won) for f, won in wins.items()},
    }


def _measure(args: tuple[Rules, str, int]) -> dict[str, float]:
    rules, name, runs = args
    return measure(rules, next(k for k in KITS if k.name == name), runs)


def problems(kit: Kit, row: dict[str, float], today: dict[str, float]) -> list[str]:
    """Why a kit fails; empty when it holds. A `today` row, or one set aside, is held to the line alone, and
    one whose paths are kept from meeting to nothing, as nobody can play it."""
    if kit.apart:
        return []
    most = f"wins {row[PAIR.id]:.1%} of {PAIR.label}, over {MOST_PAIR:.0%}"
    strong = [most] if row[PAIR.id] > MOST_PAIR else []
    if kit.today or kit.aside:
        return strong
    found = [f"wins {row[f]:.0%} of {f}, under {bench.FLOOR:.0%}" for f in FIGHTS if row[f] < bench.FLOOR]
    if not any(row[c] > today[c] for c in (*COLUMNS, *([CROWD.id] if kit.crowd else []))):
        found.append("beats its affinity's today row in nothing")
    return found + strong + (_out_of_band(kit, row, today) if kit.path else [])


def _out_of_band(kit: Kit, row: dict[str, float], today: dict[str, float]) -> list[str]:
    """Rules 3 and 4 of the band a path's kits are held to (docs/specs/affinity-own.md, Strength; D-199)."""
    found = []
    near = abs(row["elite"] - today["elite"]) <= NEAR + 1e-9
    if not near and not any(row[c] > today[c] and row[c] >= 1.1 * today[c] for c in LEADS):
        found.append(f"wins {row['elite']:.1%} of elite, far from today's, and leads by a tenth in nothing")
    bars = bench.load_bars()
    for c in SCORES:
        if row[c] > 2 * bars[c] >= today[c] and c not in kit.point:
            found.append(f"{c} {row[c]:.2f}, over twice the class bar of {bars[c]}, which today is not")
    return found


def met_worse(row: dict[str, float], apart: dict[str, float]) -> list[str]:
    """The fights in which what two paths do together loses to the same kit without it."""
    lost = [f for f in FIGHTS if apart[f] - row[f] > MEET_LOSS + 1e-9]
    return [f"wins {row[f]:.1%} of {f}, and {apart[f]:.1%} with the paths apart" for f in lost]


def adds_nothing(kit: Kit, row: dict[str, float], without: dict[str, float]) -> list[str]:
    """Why a joined skill's kit fails beside the same kit without the skill; empty when it adds something."""
    if any(row[c] > without[c] for c in (*COLUMNS, *([CROWD.id] if kit.crowd else []))):
        return []
    return ["beats the same kit without its joined skill in nothing"]


def chosen(only: Sequence[str]) -> list[Kit]:
    """The kits of these affinities, names or skills; every kit when none is named."""
    asked = set(only)
    known = {i for k in KITS for i in (k.affinity, k.name, *k.skills)}
    if unknown := sorted(asked - known):
        raise SystemExit(f"no kit has: {', '.join(unknown)}")
    return [k for k in KITS if not asked or asked & {k.affinity, k.name, *k.skills}]


def _with_those_held_against(kits: Sequence[Kit]) -> list[Kit]:
    """The kits and every row a verdict on one of them reads, in the order of `KITS`."""
    names = {n for k in kits for n in (k.name, k.against, k.without) if n}
    homes = {k.affinity for k in kits}
    return [k for k in KITS if k.name in names or k.apart in names or (k.today and k.affinity in homes)]


def report(
    rules: Rules, runs: int, date: str, jobs: int = 1, note: str = "", only: Sequence[str] = ()
) -> str:
    kits = chosen(only)
    played = _with_those_held_against(kits)
    work = [(rules, k.name, runs) for k in played]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            rows = list(pool.map(_measure, work))
    else:
        rows = [_measure(w) for w in work]
    today = {k.affinity: row for k, row in zip(played, rows, strict=True) if k.today}
    apart = {k.apart: row for k, row in zip(played, rows, strict=True) if k.apart}
    named = {k.name: row for k, row in zip(played, rows, strict=True)}
    plain = {k.name: named[k.against] for k in kits if k.against}
    bars = bench.load_bars()
    lines = [
        f"# Affinity play types, {date}",
        "",
        f"Written by `scripts/balance_sim.py --kits` (MP, D-180), rules {bench._version()}: {runs} seeds "
        f"a row, a level-{LEVEL} character on the affinity ruleset, no armour, rank 1 skills.",
        *(["", f"Only {len(kits)} of {len(KITS)} kits: {', '.join(only)}."] if only else []),
        *(["", note] if note else []),
        "",
        "| Kit | Offense | Defense | Control | Sustain "
        "| 1 standard foe | 3 minions | 1 elite | 2 elites | Holds |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    high: list[str] = []
    crowds: list[str] = []
    for kit in kits:
        row = named[kit.name]
        wrong = problems(kit, row, plain.get(kit.name, today[kit.affinity]))
        wrong += met_worse(row, apart[kit.name]) if kit.name in apart else []
        wrong += adds_nothing(kit, row, named[kit.without]) if kit.without else []
        held = "baseline" if kit.today else "to compare" if kit.aside else "yes"
        verdict = "; ".join(wrong) or held
        if kit.crowd:
            crowds.append(
                f"- {kit.name}: wins {row[CROWD.id]:.0%} against {CROWD.label}, its affinity's today row "
                f"{today[kit.affinity][CROWD.id]:.0%}"
            )
        lines.append(
            f"| {kit.name} | {row['offense']:.2f} | {row['defense']:.1f} | {row['control']:.2f} "
            f"| {row['sustain']:.2f} | "
            + " | ".join(f"{row[f]:.0%}" for f in (*FIGHTS, PAIR.id))
            + f" | {verdict} |"
        )
        high += [
            f"- {kit.name}: {c} {row[c]:.2f}, over twice the class bar of {bars[c]}"
            for c in SCORES
            if row[c] > 2 * bars[c]
        ]
    lines += [
        "",
        f"A kit holds if it wins at least {bench.FLOOR:.0%} of each fight and beats its affinity's today row "
        "in at least one column, or against four minions if it needs several foes or a fallen one:",
        "",
        *crowds,
        "",
        f"Every kit wins at most {MOST_PAIR:.0%} against two elites, the ones to compare too (MF16.S17, "
        "D-251). A path's kit (MP3, D-199) is also "
        f"within {NEAR * 100:.0f} points of today or leads by a tenth in offense, "
        "defense or sustain; and passes twice a class bar only where today does or where that is the path's "
        f"point. With both paths it loses at most {MEET_LOSS * 100:.0f} points in any fight to the same kit "
        "with the paths apart. One with a rod or a wolf is held against the rod or the wolf alone, "
        "which wins far more by itself, and Blood's against Bleeding Cuts, which wins more than Blood Lash. "
        "A joined skill's kit is held to the same band, and beats the same kit without it in at least one "
        "column.",
        "",
        "**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense "
        "fight.",
        "",
    ]
    lines += [f"- {k.name}: {k.says}." for k in kits]
    if high:
        lines += ["", "**Over twice a class bar** (listed, not failed):", "", *high]
    return "\n".join(lines) + "\n"
