"""Big deeds, which pay a new skill (MF18.S5, D-256 "S8a").

On the affinity rules no level gives a skill. The player does big deeds instead, and each time enough of them
are done (`affinity_rules.yaml`, `skill_deeds`) they pick one of three new Common skills
(`progression.offer_deed_skill`). A deed counts the moment it is done, in a fight too, but the offer waits for
the fight's end. The engine alone counts, from what it records: the narrator has no call for it.

A deed that is both, such as an elite foe of a higher Tier, counts once. A bounty's foe and the bounty itself
are two deeds. A game begun before this is told of it, and counts from then on.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pantheon.engine import affinity
from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData, SkillDeeds

if TYPE_CHECKING:
    from pantheon.engine.state import Foe
    from pantheon.engine.timeline import Simulation

COUNTS = (
    "beat an elite foe or talk it down, beat a foe of a higher [[tier|Tier]], clear a floor of a rift, be "
    "paid for a bounty or for a job of rank {rank} or better, or bring a Thread to its end after {turns} "
    "turns or more"
)
EACH = (  # The same, each on its own.
    "You beat an elite foe, or talk it down.",
    "You beat a foe of a higher [[tier|Tier]] than yours, or talk it down.",
    "You clear a floor of a rift.",
    "You are paid for a bounty, or for a job of rank {rank} or better.",
    "You bring one of your Threads to its end after {turns} turns or more.",
)
TEXT = (
    "Levels no longer bring a new skill. Every {count} big deeds do. To do one, {how}. Your count starts "
    "now. You keep every skill, and any you still have to pick."
)


def counts(state: GameState) -> bool:
    """Whether deeds count for this character: on the affinity rules. A class gives its skills at levels."""
    return affinity.on(state) and not state.old_deeds and not state.dead


def how(terms: SkillDeeds) -> str:
    """Everything that counts, as the end of a sentence that starts with "To do one," or the like."""
    return COUNTS.format(rank=terms.job_rank, turns=terms.thread_turns)


def each(terms: SkillDeeds) -> list[str]:
    """What counts as one, a sentence for each."""
    return [line.format(rank=terms.job_rank, turns=terms.thread_turns) for line in EACH]


def told_due(state: GameState) -> bool:
    return state.old_deeds


def tell(sim: Simulation) -> None:
    """The news, once, in a fight too, so that what this fight still brings counts."""
    if told_due(sim.state):
        terms = sim.rules.data.affinity_rules.skill_deeds
        said = how(terms).replace("[[tier|Tier]]", "Tier")
        sim.emit("deeds_told", {"text": TEXT.format(count=terms.count, how=said)})


def offer_due(state: GameState, data: GameData) -> bool:
    """Whether enough deeds are done for a new skill to pick; it waits for the end of a fight."""
    return state.fight is None and counts(state) and state.big_deeds >= data.affinity_rules.skill_deeds.count


def progress(state: GameState, data: GameData) -> tuple[int, int]:
    """Big deeds done toward the next skill, and how many it takes."""
    return state.big_deeds, data.affinity_rules.skill_deeds.count


def _count(sim: Simulation, kind: str, name: str) -> None:
    if not counts(sim.state):
        return
    of = sim.rules.data.affinity_rules.skill_deeds.count
    # `done` starts again after a full count, also where the offer for that one still waits for a fight's end.
    sim.emit("big_deed", {"kind": kind, "name": name, "done": sim.state.big_deeds % of + 1, "of": of})


def foe_down(sim: Simulation, foe: Foe) -> None:
    """A foe that pays has just been beaten or talked down. It counts as what it was before a plan (D-232)."""
    foe_gone(sim, foe.name, foe.worth, foe.tier, foe.settled)


def foe_gone(sim: Simulation, name: str, threat: str, tier: int, settled: bool) -> None:
    if threat == "elite" or tier > sim.state.tier:
        _count(sim, "settled" if settled else "beaten", name)


def floor_cleared(sim: Simulation, name: str) -> None:
    _count(sim, "floor", name)


def bounty_paid(sim: Simulation, name: str) -> None:
    _count(sim, "bounty", name)


def job_paid(sim: Simulation, name: str, rank: str) -> None:
    rules = sim.rules.data.jobs
    assert rules is not None
    ranks = [r.id for r in rules.ranks]  # The lowest first.
    if ranks.index(rank) >= ranks.index(sim.rules.data.affinity_rules.skill_deeds.job_rank):
        _count(sim, "job", name)


def thread_ended(sim: Simulation, open_for: int, name: str) -> None:
    if open_for >= sim.rules.data.affinity_rules.skill_deeds.thread_turns:
        _count(sim, "thread", name)
