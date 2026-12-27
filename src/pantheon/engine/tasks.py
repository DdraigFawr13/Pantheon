"""The Ledger's small tasks (MF18.S8b, D-256 "S8a"): goals about how the player plays, dealt from a written
list (`world/data/ledger_tasks.yaml`) by seeded dice, each with its count and its pay shown first.

`settle` runs once at the end of every turn. It counts from the events the turn recorded, so a reroll is
already in them, pays what is done and deals into the empty places. The narrator has no call for any of it.
There is nothing to accept, no deadline and no way to fail. The big task is the count of `big_deeds.py`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from functools import lru_cache
from typing import Any

from pantheon.engine import affinity, magic
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import scaled
from pantheon.engine.state import CP_PER_SP, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import weavable, weave_takers
from pantheon.world.gates import compiled, parse
from pantheon.world.lookup import row_of
from pantheon.world.schemas import GameData, LedgerTasks, Skill, SmallTask

STREAM = "tasks"
SOURCE = "a task done"  # Why the item or the coin came, on its Ledger line.
SILVER = "silver"  # What `Task.pays` says when it is no item.


def begun(state: GameState) -> bool:
    """Whether the opening is over: before it there is no Ledger to set tasks."""
    return state.offer_resolved and (state.level > 0 or state.unwritten) and not state.dead


# Who can get which ------------------------------------------------------------------------------------


def _known(state: GameState, data: GameData) -> list[Skill]:
    rows = data.skills_on(affinity.on(state))
    return [s for i in state.usable_skills if (s := row_of(rows, i) or state.invented.get(i)) is not None]


def changes(state: GameState, data: GameData) -> dict[str, list[str]]:
    """Each awake affinity's label and the changes of it that a skill on the sheet can take."""
    found = {
        label: [name for effect, name, _ in rows if weave_takers(state, data, effect)]
        for label, rows in weavable(state, data).items()
    }
    return {label: names for label, names in found.items() if names}


def outside_spells(state: GameState, data: GameData) -> list[Skill]:
    """The spells known that a purpose outside fights takes."""
    return [
        s for s in _known(state, data) if s.affinity is not None and any(p.serves(s) for p in data.purposes)
    ]


NEEDS: dict[str, Callable[[GameState, GameData], bool]] = {
    "weaves": lambda state, data: bool(changes(state, data)),
    "outside_spell": lambda state, data: bool(outside_spells(state, data)),
    "tricks": lambda state, data: data.fight_tricks is not None,
    "recipes": lambda state, data: any(r.profession == state.profession for r in data.crafts.recipes),
    "jobs": lambda state, data: data.jobs is not None,
}


def _fits(state: GameState, data: GameData, row: SmallTask) -> bool:
    return row.needs is None or NEEDS[row.needs](state, data)


def _of_use(state: GameState, data: GameData, item_id: str) -> bool:
    """Whether the character has a use for the item: a mana potion needs a skill that costs mana."""
    item = data.item_of(item_id)
    if item is None:
        return False
    if item.mana_percent and not (item.heal_percent or item.stamina_percent):
        return any(s.pool == "mana" and s.cost for s in _known(state, data))
    return True


def silver_cp(state: GameState, data: GameData) -> int:
    assert data.ledger_tasks is not None
    return scaled(data.ledger_tasks.silver * CP_PER_SP, state, data)


# The end of a turn ------------------------------------------------------------------------------------


@lru_cache(maxsize=64)
def _test(when: str) -> Callable[[dict[str, Any]], bool]:
    return compiled(parse(when))


def _facts(sim: Simulation, type_: str, payload: dict[str, Any]) -> dict[str, Any]:
    event = dict(payload)
    if type_ == "check_resolved":
        last = sim.checks.get(payload["check_id"], Outcome(payload["outcome"]))  # After any reroll.
        event["passed"] = last in magic.CLEAN
    return {"event": event}


def _counted(sim: Simulation, row: SmallTask, events: Iterable[tuple[str, dict[str, Any]]]) -> int:
    return sum(
        any(c.event == type_ and (c.when is None or _test(c.when)(_facts(sim, type_, p))) for c in row.counts)
        for type_, p in events
    )


def settle(sim: Simulation, story: bool = True) -> None:
    """Count, pay and deal, at the end of a turn. A player command (`story=False`) deals no first tasks."""
    state, table = sim.state, sim.rules.data.ledger_tasks
    if table is None or not begun(state) or state.retired:
        return
    if not state.tasks_begun:  # What the character did before this does not count.
        if story:
            sim.emit("tasks_begun", {"swaps": table.swaps})
            _fill(sim, table, set())
        return
    happened, done = tuple(sim.events), set()
    for task in list(state.tasks):
        row = table.row(task.id)
        if row is None or not (more := _counted(sim, row, happened)):
            continue
        to = min(row.goal, task.done + more)
        said = {"task": row.id, "name": row.name, "done": to, "of": row.goal}
        if to < row.goal:
            sim.emit("task_moved", said)
            continue
        _pay(sim, said, task.pays)
        done.add(row.id)
    if done or len(state.tasks) < table.held:
        _fill(sim, table, done)


def _pay(sim: Simulation, said: dict[str, Any], pays: str) -> None:
    amount = silver_cp(sim.state, sim.rules.data) if pays == SILVER else 0
    sim.emit("task_done", {**said, "pays": pays, "cp": amount})
    if amount:
        sim.emit("currency_changed", {"delta_cp": amount, "reason": SOURCE})
    else:
        sim.emit("item_changed", {"item": pays, "quantity": 1, "reason": SOURCE})


def _fill(sim: Simulation, table: LedgerTasks, just_done: set[str]) -> None:
    """Deal into each empty place: a task that fits, that is not held, and not the kind just done."""
    while len(sim.state.tasks) < table.held and (row := _draw(sim, table, just_done)) is not None:
        _deal(sim, row)


def _draw(sim: Simulation, table: LedgerTasks, but: set[str]) -> SmallTask | None:
    state, data = sim.state, sim.rules.data
    out = {*but, *(t.id for t in state.tasks)}
    fit = tuple(r.id for r in table.rows if r.id not in out and _fits(state, data, r))
    fit = tuple(i for i in fit if i != state.task_gone) or fit  # Nor the last to go, if others fit.
    return table.row(sim.rng.choose_distinct(STREAM, fit, 1)[0]) if fit else None


def _deal(sim: Simulation, row: SmallTask, instead_of: str | None = None) -> None:
    pays = next((i for i in row.pays if _of_use(sim.state, sim.rules.data, i)), SILVER)
    dealt = {"task": {"id": row.id, "pays": pays, "turn": sim.turn}, "name": row.name}
    if instead_of is None:
        sim.emit("task_dealt", dealt)
    else:
        sim.emit("task_swapped", {**dealt, "from": instead_of})


def swap(sim: Simulation, task_id: str) -> None:
    """The player's own choice, which takes no turn: another small task in this one's place, counted anew."""
    state, table = sim.state, sim.rules.data.ledger_tasks
    held = next((t for t in state.tasks if t.id == task_id.strip().lower()), None)
    if table is None or held is None:
        raise Rejected("that is not one of your small tasks now")
    if state.task_swaps < 1:
        raise Rejected("you have no swap left; finish a small task to get another")
    row = _draw(sim, table, set())
    if row is None:
        raise Rejected("no other task fits you now")
    _deal(sim, row, instead_of=held.id)
