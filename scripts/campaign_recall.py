"""Three disposable engine histories. No forced dice, milestone grants or live model calls."""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from pantheon import memory
from pantheon.engine import affinity, combat, progression, weeks
from pantheon.engine.branches import choose_branch
from pantheon.engine.paths import choose_path
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_terms
from pantheon.memory import budget, scenes
from pantheon.narrator.assemble import history_window, latest_rest
from pantheon.storage.db import Database, TurnRecord
from scripts.tabletop_audit import opening
from scripts.tier_playtest import act
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import call, make
from tests.engine.test_weeks import settled
from tests.narrator.test_memory_run import MARROW
from tests.trial_scene import open_trial, step

BUILDS = ("sellsword", "wayfinder", "twin")


def picks(sim: Simulation) -> None:
    s = sim.state
    if s.needs_evolution:
        progression.choose_evolution(sim, progression.evolution_options(s, sim.rules.data)[0].id)
    if s.branch_offers:
        choose_branch(sim, s.branch_offers[0])
    settled(sim)
    if s.path_offers:
        choose_path(sim, s.path_offers[0])


def fight(sim: Simulation, build: str) -> str:
    if sim.state.downed:
        combat.downed_exchange(sim)
        return "down"
    if build == "sellsword":
        act(sim, True)
        return "sword"
    if build == "wayfinder":
        call(sim, "fight_move", move="settle", stat="presence", target="f1")
        return "negotiate"
    blade = dict(move="attack", stat="intellect", skill="mana_blade", target="f1")
    try:
        check_terms(sim.state, sim.rules.data, blade)
    except Rejected as exc:
        if "overspend" not in str(exc):
            raise
        call(sim, "fight_move", move="attack", stat="vigor", target="f1")
        return "basic"
    call(sim, "fight_move", **blade)
    return "blade"


def run(folder: Path, build: str, limit: int = 260, *, working: bool = False) -> dict:
    assert build in BUILDS and 100 <= limit <= 300
    sim = opening() if build == "twin" else settled(make(class_id=build))
    route = f"{build}-work" if working else build
    path = folder / f"{route}.db"
    if path.exists():
        raise FileExistsError(path)
    db = Database.open(path)
    tid = db.create_timeline(9 if build == "twin" else 7, sim.rng.state())
    db.commit_turn(tid, TurnRecord(0, "", ""), sim.events, sim.rng.state(), sim.state)
    counts = Counter()
    data = sim.rules.data
    price = data.rewards.shard_sale.shard_cp["common"]
    purchase = None
    peak = 0
    gate = []
    pause = False
    close = False
    resolved_at = 0
    hook = 0
    kept = build != "wayfinder"
    for t in range(1, limit + 1):
        sim = Simulation(sim.state, sim.rng, sim.rules, t)
        s = sim.state
        owed = scenes.owed(db, tid, WORLD, 10)
        summaries = [owed.summary(owed.template)] if owed else []
        if t == 1:
            call(sim, "introduce_npc", **MARROW)
            hook = call(
                sim,
                "register_hook",
                who="Marrow",
                wants="His spare oar",
                description="Marrow lent a spare oar.",
                promise="return the spare oar",
                due_condition="at the ferry",
            )["hook_id"]
            move = "borrow"
        elif s.fight:
            move = fight(sim, build)
        elif s.in_trial:
            step(sim)
            move = "trial step"
        elif pause:
            call(sim, "advance_time", span="rest", reason="recover at the landing")
            pause = False
            move = "rest"
        elif t >= 30 and not close:
            call(
                sim,
                "resolve_hook",
                hook_id=hook,
                reason="Returned the oar" if kept else "Refused to return it",
                kept=kept,
            )
            close = True
            resolved_at = t
            move = "return" if kept else "refuse"
        elif s.trial_ready:
            open_trial(sim)
            move = "trial"
        elif working and close and t >= 40 + counts["week"] * 30 and not weeks.refusal(s, data, t):
            before = s.purse_cp
            card = weeks.card(s, data, t)
            assert card is not None
            targets = next(p["targets"] for p in card["picks"] if p["id"] == "train")
            plan = f"train {targets[0]['id']}; work"
            quote = weeks.plan(s, data, t, plan)
            counts["gross_work_cp"] += quote.pay
            weeks.spend(sim, plan)
            counts["net_work_cp"] += s.purse_cp - before
            move = "week"
        elif purchase is None and s.purse_cp >= price:
            skill = next(
                sk
                for sk in data.skills
                if sk.affinity
                and sk.id not in s.skills
                and sk.id in data.shard_skills(sk.affinity, "common")
                and not affinity.closed_to(s, data, sk)
            )
            before = s.purse_cp
            call(sim, "buy_shard", skill=skill.id, reason="at the Tallyhouse")
            assert s.purse_cp == before - price and s.shards[-1].target == skill.id
            purchase = (t, skill.id, price)
            move = "purchase"
        else:
            foe = dict(name=f"Patrol guard {t}", person=True, threat="standard", tier=s.tier)
            call(sim, "start_fight", foes=[foe], reason="the patrol blocks the towpath")
            move = "encounter"
        counts[move] += 1
        for name, p in sim.events:
            if name in ("fight_ended", "trial_resolved"):
                counts[p["result"]] += 1
                pause = True
                if name == "trial_resolved":
                    gate.append((t, p["result"]))
        picks(sim)
        report = scenes.template([dict(turn=t, type=k, payload=v) for k, v in sim.events], t, t, 80)
        db.commit_turn(tid, TurnRecord(t, move, report), sim.events, sim.rng.state(), s, summaries)
        if t % 19 == 0 or t == limit or (gate and gate[-1][0] == t):
            db.close()
            db = Database.open(path)
            state = db.load_state(tid)
            assert state == s and db.rng_state(tid) == sim.rng.state()
            assert replay([(e["type"], e["payload"]) for e in db.events(tid)]) == s
            sim = Simulation(state, RngStreams.from_state(db.rng_state(tid)), sim.rules, t)
            counts["reload"] += 1
            ask = "I ask Marrow about the oar."
            recent = db.recent_turns(tid, history_window(t, 6))
            layers = memory.layers(state, WORLD, db, tid, ask)
            rest = latest_rest(state, WORLD, ask, recent=recent, turn=t + 1)
            fitted = budget.fit(recent, layers, rest)
            peak = max(peak, fitted.estimate)
            assert not fitted.over
            assert next(h for h in s.hooks if h.id == hook).resolved == close
            # Separately force recent history out with long synthetic paragraphs.
            stress = [(said, prose + " " + "rain " * 2400) for said, prose in recent]
            tight = budget.fit(stress, layers, rest)
            assert tight.trimmed and not tight.over, (build, t, tight.estimate, tight.trimmed)
            assert "Dossier: Marrow" in tight.memory
            if close:
                answer = "and kept your word" if kept else "and did not"
                opposite = "and did not" if kept else "and kept your word"
                for text in (fitted.memory, tight.memory):
                    assert answer in text and opposite not in text, (build, t)
                counts["recall"] += 1
            assert not s.dead
    rows = db.summaries(tid)
    chapters = Counter(row.level for row in rows)
    for level in ("scene", "chapter"):
        row = next(
            row for row in rows if row.level == level and row.span_start <= resolved_at <= row.span_end
        )
        assert answer in row.text and opposite not in row.text, (build, level, resolved_at)
    db.close()
    return dict(
        build=route,
        level=s.level,
        tier=s.tier,
        gate=gate,
        counts=dict(counts),
        summaries=dict(chapters),
        peak=peak,
        purchase=purchase,
        copper=s.purse_cp,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        for build in BUILDS:
            print(run(Path(folder), build), flush=True)
        print(run(Path(folder), "wayfinder", working=True), flush=True)
