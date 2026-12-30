"""Offline first-Tier rehearsal. Run python -m scripts.tier_playtest. No campaign files."""

import json
from collections import Counter
from functools import partial
from typing import Any

from pantheon.engine import combat, loot, progression, trials, weeks
from pantheon.engine.branches import choose_branch
from pantheon.engine.paths import choose_path
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_terms
from tests.engine.test_rest_skills_regions import assert_replays, call, make, turn
from tests.engine.test_weeks import settled
from tests.trial_scene import face, open_trial

Row = dict[str, Any]


def checkpoint(sim: Simulation, stage: str, **details: Any) -> Row:
    assert_replays(sim)
    s = sim.state
    return dict(
        stage=stage,
        day=s.day,
        level=s.level,
        tier=s.tier,
        hp=s.hp,
        max_hp=s.max_hp,
        xp=s.xp,
        balance=s.purse_cp,
        **details,
    )


def advance(sim: Simulation, level: int, *, gate: bool = False) -> tuple[Simulation, Row]:
    """Compress intervening quests with scaled milestones. No coin, free gear or direct level edits."""
    for n in range(100):
        if sim.state.level >= level and (not gate or sim.state.trial_ready):
            return sim, checkpoint(sim, "milestones", count=n)
        sim = turn(sim)
        data = sim.rules.data
        xp = loot.scaled_xp(data.rewards.xp["milestone"], sim.state, data)
        progression.gain_xp(sim, xp, "milestone", "scenario checkpoint")
        settled(sim)
        if sim.state.path_offers:
            choose_path(sim, sim.state.path_offers[0])
    raise AssertionError("gate was never reached")


def camp(sim: Simulation) -> Simulation:
    sim = turn(sim)
    call(sim, "advance_time", span="rest", reason="camp")
    return sim


def encounter(sim: Simulation, move: str, name: str, tier: int, threat: str) -> tuple[Simulation, Row]:
    sim = turn(sim)
    foe = dict(name=name, tier=tier, threat=threat, person=True)
    call(sim, "start_fight", foes=[foe], reason="bar the bridge")
    stat = {"settle": "presence", "flee": "agility", "attack": "vigor"}[move]
    marks = 0
    for i in range(1, 41):
        sim = turn(sim)
        if sim.state.downed:
            marks += 1
            combat.downed_exchange(sim)
        else:
            target = {} if move == "flee" else {"target": "f1"}
            call(sim, "fight_move", move=move, stat=stat, **target)
        if not sim.state.fight:
            result = next(p["result"] for t, p in sim.events if t == "fight_ended")
            return sim, checkpoint(sim, "fight", move=move, choices=i - marks, marks=marks, result=result)
    raise AssertionError("unresolved fight")


def week(sim: Simulation) -> tuple[Simulation, Row]:
    sim = turn(sim)
    weeks.spend(sim, "train lore; work")
    coin = [p["delta_cp"] for t, p in sim.events if t == "currency_changed"]
    return sim, checkpoint(sim, "week", transactions=coin)


def journey(*, snapshots: dict[int, Simulation] | None = None) -> tuple[list[Row], Simulation]:
    sim = settled(make(class_id="sellsword"))
    rows = [checkpoint(sim, "start")]
    sim, row = advance(sim, 8)
    rows.append(row)
    sim, row = week(sim)
    rows.append(row)
    for move, name, tier, threat in (
        ("flee", "Bridge Guard", 1, "standard"),
        ("settle", "Ferry Watch", 1, "minion"),
        ("attack", "Iron Captain", 2, "elite"),
    ):
        if move == "attack":
            sim, row = advance(sim, 9)
            rows.append(row)
        if snapshots is not None and move == "attack":
            snapshots[sim.state.level] = Simulation(
                sim.state, RngStreams.from_state(sim.rng.state()), sim.rules, sim.turn
            )
        sim, row = encounter(sim, move, name, tier, threat)
        rows.append(row)
        sim = camp(sim)
    sim, row = advance(sim, 10, gate=True)
    rows.append(row)
    gate = Simulation(sim.state, RngStreams.from_state(sim.rng.state()), sim.rules, sim.turn)
    for _ in range(10):
        sim = turn(sim)
        result = face(sim)
        steps = [p["stat"] for t, p in sim.events if t == "trial_step"]
        rows.append(checkpoint(sim, "trial", result=result, steps=steps))
        if sim.state.tier == 2:
            break
        sim, row = advance(camp(sim), 10, gate=True)
        rows.append(row)
    else:
        raise AssertionError("no ascension")
    state = sim.state
    if state.needs_evolution:
        progression.choose_evolution(sim, progression.evolution_options(state, sim.rules.data)[0].id)
    if state.branch_offers:
        choose_branch(sim, state.branch_offers[0])
    settled(sim)
    rows.append(checkpoint(sim, "picks", vigor=state.stats["vigor"]))
    sim, row = week(sim)
    rows.append(row)
    if snapshots is not None:
        snapshots[sim.state.level] = Simulation(
            sim.state, RngStreams.from_state(sim.rng.state()), sim.rules, sim.turn
        )
    return rows, gate


def act(sim: Simulation, trained: bool) -> None:
    fight = sim.state.fight
    assert fight
    if fight.standing[0].intent == "heavy":
        call(sim, "fight_move", move="guard", stat="vigor")
    else:
        attack = {"move": "attack", "stat": "vigor", "target": fight.standing[0].id}
        if trained:
            assert "shoulder_in" in sim.state.skills
            try:
                check_terms(sim.state, sim.rules.data, attack | {"skill": "shoulder_in"})
            except Rejected:
                pass
            else:
                attack["skill"] = "shoulder_in"
        call(sim, "fight_move", **attack)


def field_sample(start: Simulation, runs: int) -> dict[str, int]:
    """Replay the same level-nine Sellsword against both groups, before her loss."""
    from pantheon.engine.turns_up import foes_in, from_level
    from tests.test_strange_rift_story_d264 import FOE

    wins = {}
    for profile in (8, 9):
        group = foes_in(from_level(FOE.strength, profile), start.state.tier)
        members = [(a, t) for a, t, n in group for _ in range(n)]
        foes = [
            dict(name=f"Foe {i}", tier=t, threat=a, creature=FOE.creature) for i, (a, t) in enumerate(members)
        ]
        for trained in (False, True):
            count = 0
            for seed in range(1, runs + 1):
                sim = Simulation(start.state, RngStreams.from_seed(seed), start.rules, start.turn + 1)
                call(sim, "start_fight", foes=foes, reason="field sample")
                for _ in range(40):
                    if not sim.state.fight or sim.state.downed:
                        break
                    act(sim, trained)
                assert not sim.state.fight or sim.state.downed
                count += any(t == "fight_ended" and p["result"] == "victory" for t, p in sim.events)
                assert replay(sim.events, start.state.model_copy(deep=True)) == sim.state
            wins[f"{profile}-{'trained' if trained else 'plain'}"] = count
    return wins


def fight_trial(sim: Simulation, *, trained: bool = False) -> str:
    open_trial(sim)
    trials.fight(sim)
    for _ in range(40):
        fight = sim.state.fight
        if not fight:
            return next(str(p["result"]) for t, p in sim.events if t == "trial_resolved")
        act(sim, trained)
    raise AssertionError("trial exceeded exchange cap")


def trial_sample(gate: Simulation, runs: int) -> dict[str, Counter[str]]:
    results = {}
    for name, resolve in (
        ("scene", face),
        ("plain_fight", fight_trial),
        ("trained_fight", partial(fight_trial, trained=True)),
    ):
        counts: Counter[str] = Counter()
        for seed in range(1, runs + 1):
            sim = Simulation(gate.state, RngStreams.from_seed(seed), gate.rules, gate.turn + 1)
            counts[resolve(sim)] += 1
            assert replay(sim.events, gate.state.model_copy(deep=True)) == sim.state
        results[name] = counts
    return results


def teacher(balance: int) -> Row:
    """Separate affinity character. Compare the same named teacher one copper either side of the fee."""
    from tests.engine.test_affinity_learning import COMMON_FLAME, _with_teacher
    from tests.engine.test_weeks import WEEK

    sim = settled(_with_teacher([COMMON_FLAME]))
    sim.turn = WEEK.gap_turns
    sim.emit("currency_changed", {"delta_cp": balance - sim.state.purse_cp, "reason": "test balance"})
    before = sim.state.model_copy(deep=True)
    try:
        weeks.spend(sim, f"train {COMMON_FLAME}@ilse_varrow; work")
    except Rejected as error:
        assert "short" in str(error) and sim.state == before
        return {"accepted": False, "balance": sim.state.purse_cp}
    assert_replays(sim)
    return {"accepted": True, "balance": sim.state.purse_cp}


if __name__ == "__main__":
    snapshots: dict[int, Simulation] = {}
    log, start = journey(snapshots=snapshots)
    print(json.dumps(log), flush=True)
    print(json.dumps(trial_sample(start, 200)), flush=True)
    print(json.dumps(field_sample(snapshots[9], 100)))
    print(json.dumps({n: teacher(n) for n in (1200, 1399, 1400, 5000)}))
