"""Repeatable jobs: the board, taking one, the proof the engine counts, and the pay (MF.S4, D-166).

The engine deals each job from a written template (`world/jobs/`), so work never runs out and the narrator
never decides that it is done. What proves a job depends on its kind: foes of its kind brought down, job
checks passed, a far place reached, or a small rift closed. `record_beat` then closes it at a board and the
engine pays. A step that the story settled with no roll counts too, once one check has passed (`step`,
D-266), and a job whose proof is complete no longer lapses. Every number is in `world/data/jobs.yaml`;
randomness is the `jobs` stream.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import bestiary, big_deeds, gear, offers, small_rifts
from pantheon.engine.checks import Difficulty, Outcome
from pantheon.engine.hooks import add_hook
from pantheon.engine.loot import format_cp, gap_xp, tier_scale
from pantheon.engine.progression import gain_xp
from pantheon.engine.state import START_SHRINE, WON, GameState, Job, SmallRift
from pantheon.engine.timeline import Rejected, Simulation, change_standing
from pantheon.world.jobs import steps_for
from pantheon.world.schemas import GameData, JobRank, JobRules, JobTemplate

_LEAST_SHOWN = 4  # Words of a scene that show a step done.
_HARDER = (Difficulty.ROUTINE, Difficulty.HARD, Difficulty.SEVERE, Difficulty.HEROIC)


def town_of(state: GameState, data: GameData) -> str | None:
    """The board town the character is in, or in a place inside it (an inn), or None."""
    place = state.place or START_SHRINE  # Before any travel the character is at home.
    held = next((loc for loc in state.locations if loc.id == place), None)
    if held is not None and held.within is not None:
        place = held.within
    return place if data.jobs is not None and place in data.jobs.towns else None


def held(state: GameState, job_id: str | None) -> Job | None:
    return next((j for j in state.jobs if j.id == job_id), None)


def posted(state: GameState, data: GameData) -> list[Job]:
    """The jobs the character can read on the board here, less any whose rift has closed."""
    town = data.regions.place_of(town_of(state, data) or "")
    board = state.boards.get(town.region) if town is not None else None
    if board is None:
        return []
    return [j for j in board.jobs if j.rift is None or small_rifts.find(state, j.rift)]


def refresh(sim: Simulation) -> None:
    """After every commit: count the turn's job checks, close jobs that failed, stir and open small rifts,
    and post a new board where the character reads one that is due."""
    state, data = sim.state, sim.rules.data
    rules = data.jobs
    settle(sim)
    if rules is None or not state.offer_resolved or (state.level == 0 and not state.unwritten) or state.dead:
        return
    for job in list(state.jobs):
        if job.missed >= rules.misses:
            _close(sim, rules, job, "failed", "it went wrong too often")
        elif state.day > job.deadline_day and needs(job):  # What is finished waits to be paid (D-266).
            _close(sim, rules, job, "lapsed", "past its deadline")
    if state.fight is not None:
        return
    town = town_of(state, data) if state.rift is None else None
    small_rifts.refresh(sim, town)
    if town is None or not data.job_templates:
        return
    place = data.regions.place_of(town)
    assert place is not None
    board = state.boards.get(place.region)
    if board is None or state.day - board.day >= rules.renew_days:
        jobs = _deal(sim, rules, town, place.name, place.region)
        sim.emit(
            "board_posted",
            {
                "region": place.region,
                "town": place.name,
                "day": state.day,
                "jobs": [j.model_dump(mode="json") for j in jobs],
            },
        )


# Dealing a board.


def _rank(template: JobTemplate, data: GameData, rules: JobRules, small: SmallRift | None) -> tuple[str, ...]:
    if small is not None:
        return (small.rank,)
    foe = data.foe_of(template.foe)
    return (rules.rank_of(foe.tier, foe.threat == "elite").id,) if foe is not None else template.ranks


def _deal(sim: Simulation, rules: JobRules, town: str, town_name: str, region: str) -> list[Job]:
    """One job a slot: a rank the slot allows, then a kind the board lacks, then a template. Never the last
    job closed, one still held, or one from the board coming down."""
    state, data = sim.state, sim.rules.data
    old = state.boards.get(region)
    barred = {
        state.last_job,
        *(j.template for j in state.jobs),
        *(j.template for j in (old.jobs if old else [])),
    }
    fits = [
        t
        for t in data.job_templates
        if t.kind != "rift" and t.id not in barred and (not t.regions or region in t.regions)
    ]
    slots = rules.slots[min(state.tier, max(rules.slots))]
    jobs: list[Job] = []
    small = _rift_to_post(sim, rules, region)
    for slot, ranks in enumerate(slots):
        if small is not None and slot == len(slots) - 1:
            templates = tuple(t.id for t in data.job_templates if t.kind == "rift")
            jobs.append(
                _make(sim, rules, _by_id(data, _pick(sim, templates)), small.rank, town, town_name, small)
            )
            continue
        rank = _pick(sim, ranks)
        on_board = {j.template for j in jobs}
        able = [t for t in fits if t.id not in on_board and rank in _rank(t, data, rules, None)]
        fresh = [t for t in able if t.kind not in {j.kind for j in jobs}] or able
        if not fresh:
            continue
        kind = _pick(sim, tuple(sorted({t.kind for t in fresh})))
        template = _by_id(data, _pick(sim, tuple(t.id for t in fresh if t.kind == kind)))
        jobs.append(_make(sim, rules, template, rank, town, town_name, None, len(jobs)))
    return [j.model_copy(update={"id": f"job_{state.jobs_made + n}"}) for n, j in enumerate(jobs, start=1)]


def _rift_to_post(sim: Simulation, rules: JobRules, region: str) -> SmallRift | None:
    """An open small rift of this region that no held job is about, by the chance the rules give."""
    state = sim.state
    taken = {j.rift for j in state.jobs}
    free = tuple(r.rift.id for r in state.small_rifts if r.region == region and r.rift.id not in taken)
    wanted = any(t.kind == "rift" for t in sim.rules.data.job_templates)
    if not free or not wanted or sim.rng.roll("jobs", 100) > rules.rift_job_percent:
        return None
    return small_rifts.find(state, _pick(sim, free))


def _pick(sim: Simulation, options: tuple[str, ...]) -> str:
    return sim.rng.choose_distinct("jobs", options, 1)[0]


def _by_id(data: GameData, template_id: str) -> JobTemplate:
    return next(t for t in data.job_templates if t.id == template_id)


def _make(
    sim: Simulation,
    rules: JobRules,
    template: JobTemplate,
    rank_id: str,
    town: str,
    town_name: str,
    small: SmallRift | None,
    number: int = 0,
) -> Job:
    state, data = sim.state, sim.rules.data
    rank = rules.rank(rank_id)
    tier = max(rank.tier, state.tier) if rank is rules.ranks[-1] else rank.tier
    low, high = rank.coin_cp
    pay = round((low - 1 + sim.rng.roll("jobs", high - low + 1)) * tier_scale(tier, data) / 10) * 10
    said = {"town": town_name}
    more: dict[str, Any] = {}
    if foe := data.foe_of(template.foe):
        more = {"foe": foe.id, "foes": rules.foes[foe.threat]}
        said |= {"foe": foe.name, "count": str(more["foes"])}
    days = template.days
    if template.kind == "road":
        here = data.regions.place_of(town)
        assert here is not None
        roads = rules.roads[here.region]
        far = data.regions.place_of(_pick(sim, tuple(p for p in roads if p != town)))
        assert far is not None
        said["place"] = far.name
        more |= {"place": far.id, "place_name": far.name}
        days += 2 * roads[far.id]
    if checks := steps_for(template.kind, rank.hard, rules):  # An ordinary job skips steps before the last.
        steps = (*template.steps[: checks - 1], template.steps[-1])
        more["steps"] = [small_rifts.fill(s, said) for s in steps]
    if small is not None:
        said["rift"] = small.rift.name
        more["rift"] = small.rift.id
    return Job(
        id=f"job_{number}",
        template=template.id,
        kind=template.kind,
        rank=rank.id,
        tier=tier,
        hard=rank.hard,
        name=small_rifts.fill(template.name, said),
        task=small_rifts.fill(template.task, said),
        client=small_rifts.fill(template.client, said),
        days=days,
        pay_cp=pay,
        rumour_done=small_rifts.fill(template.rumour_done, said),
        rumour_failed=small_rifts.fill(template.rumour_failed, said),
        **more,
    )


# Taking one, and what proves it.


def take(sim: Simulation, job_id: str) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    rules = data.jobs
    job = next((j for j in posted(state, data) if j.id == job_id), None)
    if job is None or rules is None:
        raise Rejected(f"there is no bounty or job {job_id} on the board here")
    if len(state.jobs) >= rules.hold:
        raise Rejected(f"the Tallyhouse lets nobody hold more than {rules.hold} jobs at once")
    town = data.regions.place_of(town_of(state, data) or "")
    assert town is not None
    deadline = state.day + job.days
    hook_id = add_hook(
        sim,
        f"{label(job)}: {job.task.rstrip('.')}",  # The Due line adds its own full stop.
        "when the proof is complete and shown at a Tallyhouse board",
        "took a job from the Tallyhouse board",
        deadline_day=deadline,
        job=job.id,
        who=job.client,
        wants=job.task,
    )
    sim.emit(
        "job_taken", {"job": job.id, "region": town.region, "hook_id": hook_id, "deadline_day": deadline}
    )
    return {"hook_id": hook_id, "days": job.days, "rank": job.rank, "pay": format_cp(job.pay_cp)}


def label(job: Job) -> str:
    """How a job is named to the player: its number keeps a job dealt again apart from the last time."""
    return f"Job {job.id.removeprefix('job_')} (rank {job.rank}), {job.name}"


def misses_left(state: GameState, data: GameData | None, job_id: str | None) -> int | None:
    """How many more failed checks lose this job (`refresh`), or None when it is not a job held."""
    job = held(state, job_id)
    rules = data.jobs if data is not None else None
    return max(1, rules.misses - job.missed) if job is not None and rules is not None else None


def missed_words(state: GameState, data: GameData | None, job_id: str | None) -> str:
    """The failed checks of a job so far and what the next ones cost, once there are any (D-240)."""
    job, left = held(state, job_id), misses_left(state, data, job_id)
    if job is None or left is None or not job.missed:
        return ""
    so_far = f"{job.missed} failed roll{'' if job.missed == 1 else 's'} so far"
    return f"{so_far}; {'one' if left == 1 else left} more and you lose this job"


def left_words(state: GameState, data: GameData | None, job_id: str | None) -> str:
    """What the player reads beside a held job: what is still to do, and what failed so far (D-266). The steps
    are only counted, because their own words give away what comes next."""
    job = held(state, job_id)
    if job is None:
        return ""
    if not needs(job):
        return "finished; any Tallyhouse board pays it"
    missed = missed_words(state, data, job_id)
    return f"still to do: {_left(job)}" + (f"; {missed}" if missed else "")


def _left(job: Job) -> str:
    steps = len(job.steps) - job.passed
    left = [
        f"{job.foes - job.fallen} more to bring down" if job.fallen < job.foes else "",
        small_rifts.fill("reach {place}", {"place": job.place_name}) if job.place and not job.arrived else "",
        "one last step" if steps == 1 else f"{steps} steps" if steps > 1 else "",
        "close the rift" if job.rift is not None and not job.closed else "",
    ]
    return ", ".join(filter(None, left))


def last_chance(state: GameState, data: GameData | None, check: dict[str, Any]) -> bool:
    """Whether a failure of this check would lose the job it works on."""
    return misses_left(state, data, check.get("job")) == 1


def check_terms(state: GameState, job_id: str, difficulty: Difficulty, tier: int) -> None:
    """Validate a check that works on a job, from state alone, so the odds and the roll agree (GAME-02)."""
    job = held(state, job_id)
    if job is None:
        raise Rejected(f"{job_id} is not a job the character holds")
    if job.passed >= len(job.steps):
        raise Rejected(f"no check moves {job.name} on; it still needs: {'; '.join(needs(job)) or 'nothing'}")
    least = Difficulty.HARD if job.hard else Difficulty.ROUTINE
    if tier < job.tier or _HARDER.index(difficulty) < _HARDER.index(least):
        raise Rejected(
            f"a rank {job.rank} job's check is at least {least.value} at challenge_tier {job.tier}"
        )


def _progress(sim: Simulation, job: Job, **now: Any) -> None:
    after = job.model_copy(update=now)
    proved = not needs(after)
    said = {"keeps": True} if proved else {"left": _left(after)}
    sim.emit(
        "job_progressed",
        {"job": job.id, "name": job.name, "rank": job.rank, "now": now, "proved": proved, **said},
    )


def settle(sim: Simulation) -> None:
    """Count the turn's job checks once their outcome is final: a reroll replaces the first roll."""
    while sim.job_checks:
        check_id, job_id = sim.job_checks.popitem()
        sim.job_rolls.add(check_id)
        job = held(sim.state, job_id)
        if job is None:
            continue
        if sim.checks[check_id] is Outcome.FAILURE:
            _progress(sim, job, missed=job.missed + 1)
        else:
            _progress(sim, job, passed=job.passed + 1)


def step(sim: Simulation, job_id: str, shown: str) -> dict[str, Any]:
    """`job_step`: a scene has settled the job's next step with no roll for it (D-266). `shown` is copied from
    that scene. At least one step of every job is a passed roll, so words alone never earn its pay."""
    job = held(sim.state, job_id)
    if job is None:
        raise Rejected(f"{job_id} is not a job the character holds")
    if sim.state.fight is not None:
        raise Rejected("end the fight first")
    pending = [sim.checks[c] for c, j in sim.job_checks.items() if j == job.id]
    counted = [p["now"] for t, p in sim.events if t == "job_progressed" and p["job"] == job.id]
    if Outcome.FAILURE in pending or any("missed" in now for now in counted):
        raise Rejected("words don't undo a failed roll: this turn's check for the job failed")
    passed = job.passed + len(pending)
    if passed >= len(job.steps):
        raise Rejected(
            f"{job.name} has no step left to settle; it needs: {'; '.join(needs(job)) or 'nothing'}"
        )
    words = offers.plain(shown)
    if len(words.split()) < _LEAST_SHOWN:
        raise Rejected(f"shown copies at least {_LEAST_SHOWN} words from the scene")
    if not any(f" {words} " in f" {offers.plain(scene)} " for scene in sim.told):
        raise Rejected("no scene the player has read has the words of shown; copy them exactly")
    rolled = _proof_rolled(sim, job)
    if not rolled and passed <= job.settled:
        raise Rejected(
            f"no job is done on words alone: {job.name} needs one passed check first (request_check with job "
            f"{job.id}); after that, steps the story settles count"
        )
    sim.count_call("job_step", 1)
    settle(sim)
    now = {"passed": passed + 1} | ({} if rolled else {"settled": job.settled + 1})
    _progress(sim, job, **now)
    return {"job": job.id, "needs": needs(job) or "proved, to be paid at any Tallyhouse board"}


def _proof_rolled(sim: Simulation, job: Job) -> bool:
    """Whether something else rolled this turn is as good as the job's own check: a fight won, or a passed
    check as hard as the job asks, that no other rule counts and nobody linked to a job."""
    if any(t == "fight_ended" and p["result"] in WON for t, p in sim.events):
        return True
    taken = {*sim.job_checks, *sim.job_rolls, *sim.studies, *sim.grudge_checks, *sim.trial_checks.values()}
    least = _HARDER.index(Difficulty.HARD if job.hard else Difficulty.ROUTINE)
    return any(
        check_id not in taken
        and sim.checks[check_id] is not Outcome.FAILURE
        and sim.check_requests[check_id].challenge_tier >= job.tier
        and _HARDER.index(sim.check_requests[check_id].difficulty) >= least
        for check_id in sim.plain_checks
    )


def fallen(sim: Simulation) -> None:
    """Count the foes brought down this exchange toward hunts, before the bestiary marks them learned."""
    fight, data = sim.state.fight, sim.rules.data
    for foe in fight.foes if fight is not None else []:
        if foe.hp > 0 or foe.learned or foe.settled or foe.creature is None:
            continue
        for job in sim.state.jobs:
            quarry = data.foe_of(job.foe)
            if quarry is None or job.fallen >= job.foes:
                continue
            same = (foe.creature, foe.tier, foe.worth) == (
                bestiary.key_of(quarry.name),
                quarry.tier,
                quarry.threat,
            )
            if foe.kind == quarry.id or same:
                _progress(sim, job, fallen=job.fallen + 1)


def arrived(sim: Simulation, place: str) -> None:
    for job in sim.state.jobs:
        if job.place == place and not job.arrived and sim.state.day <= job.deadline_day:
            _progress(sim, job, arrived=True)


def rift_closed(sim: Simulation, rift_id: str) -> None:
    for job in sim.state.jobs:
        if job.rift == rift_id:
            _progress(sim, job, closed=True)


def steps_left(job: Job) -> bool:
    return job.passed < len(job.steps)


def needs(job: Job) -> list[str]:
    """What still has to happen before the job is proved, in the narrator's words. Empty: it is proved."""
    left = []
    if job.fallen < job.foes:
        left.append(f"{job.foes - job.fallen} more brought down (start_fight with kind {job.foe})")
    if job.place is not None and not job.arrived:
        left.append(f"arrive at {job.place_name} (travel_to {job.place})")
    if job.passed < len(job.steps):
        difficulty = "hard" if job.hard else "routine"
        left.append(
            f"a passed check with job {job.id}, {difficulty} or harder at challenge_tier {job.tier}: "
            + job.steps[job.passed]
        )
    if job.rift is not None and not job.closed:
        left.append(f"close the rift {job.rift}")
    return left


# Closing one.


def record(sim: Simulation, job: Job, outcome: str, reason: str) -> dict[str, Any]:
    """`record_beat` for a held job: done only when the engine has counted all its proof, and at a board."""
    rules = sim.rules.data.jobs
    assert rules is not None
    settle(sim)
    if outcome == "done":
        if left := needs(job):
            hint = (
                " (if a scene settled that step with no roll, job_step counts it)" if steps_left(job) else ""
            )
            raise Rejected(f"{job.name} is not proved yet; it needs: {'; '.join(left)}{hint}")
        if town_of(sim.state, sim.rules.data) is None:
            raise Rejected("a job is paid at a Tallyhouse board; travel_to a town that has one first")
    sim.count_call("record_beat", 1)
    return _close(sim, rules, job, outcome, reason)


def _close(sim: Simulation, rules: JobRules, job: Job, outcome: str, reason: str) -> dict[str, Any]:
    rank, done = rules.rank(job.rank), outcome == "done"
    sim.emit(
        "beat_recorded",
        {
            "beat": job.id,
            "name": job.name,
            "outcome": outcome,
            "hook_id": job.hook_id,
            "reason": reason,
            "job": job.template,
            "rank": job.rank,
        },
    )
    result: dict[str, Any] = {"beat": job.id, "outcome": outcome, "rank": job.rank}
    if done:
        result |= _pay(sim, rank, job)
    change_standing(
        sim, rules.poster, rank.standing if done else -rules.miss_standing, f"{job.name}: {outcome}"
    )
    sim.emit("rumour_recorded", {"text": job.rumour_done if done else job.rumour_failed})
    return {**result, "standing": sim.state.standing.get(rules.poster, 0)}


def _pay(sim: Simulation, rank: JobRank, job: Job) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    source = f"job done: {job.name}, rank {job.rank}"
    sim.emit("currency_changed", {"delta_cp": job.pay_cp, "reason": source})
    found = gear.find(sim, job.client)  # Before the XP: a step due only after it waits.
    amount = gap_xp(state, data, rank.xp, job.tier)
    if amount:
        sim.xp_this_turn += amount  # Counts toward the turn's cap, so grant_xp cannot pay it twice over.
        gain_xp(sim, amount, "job", source)
    big_deeds.job_paid(sim, job.name, job.rank)
    return {"paid": format_cp(job.pay_cp), "xp": amount, **found}


def lines(state: GameState, data: GameData) -> list[str]:
    """The jobs held with what each still needs, and the board here, for the narrator."""
    out = []
    if state.jobs:
        out.append(
            "Jobs held (the engine counts the proof; once a job is proved, record_beat done at a board pays):"
        )
        for job in state.jobs:
            left = "; ".join(needs(job)) or "proved, to be paid at any Tallyhouse board"
            days = f" {max(0, job.deadline_day - state.day)} days left" if needs(job) else ""
            left_to_miss = misses_left(state, data, job.id)
            missed = f", {job.missed} checks failed ({left_to_miss} more ends it)" if job.missed else ""
            out.append(
                f"- {job.id}, rank {job.rank}: {job.name}. {job.task}{days}{missed + '.' if days else ''} "
                f"Needs: {left}."
            )
        if any(steps_left(job) for job in state.jobs):
            out.append(
                "Offer a job's step with its check until one has passed. After that, when a scene settles a "
                "step with no roll, call job_step in that turn: a step nobody records counts for nothing."
            )
    here = posted(state, data)
    if here and state.offer_resolved:
        out.append(
            "Jobs on the Tallyhouse board here (take_bounty with the id; say the rank when naming one):"
        )
        out += [
            f"- {j.id}: rank {j.rank}, {j.name}, for {j.client}. {j.task} "
            f"{j.days} days, pays {format_cp(j.pay_cp)}."
            for j in here
        ]
    return out
