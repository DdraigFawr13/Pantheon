"""The Ledger tasks page (MF18.S8b, D-256 "S8a"): the big task that pays a new skill, the small ones the
engine dealt (`engine/tasks.py`), and the card of what the last scene finished. Every count, pay and name is
one the engine keeps (GAME-02); this module only puts them in words. The options of a new skill are the
screen's own `choice_groups`, as on the page a level opens."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from pantheon.engine import big_deeds, tasks
from pantheon.engine.state import GameState, Task
from pantheon.ui.cli import level_page
from pantheon.ui.cli.cards import a, listed, plain
from pantheon.ui.cli.glossary import hp, share
from pantheon.ui.cli.item_cards import coins
from pantheon.world.schemas import GameData, Item, SmallTask

type Event = Mapping[str, Any]

LINE = "They count by themselves while you play. You can leave them alone."
LEARN = "Learn a new skill"
_WAITS = "You earned a new skill to choose"


def page(
    state: GameState, data: GameData, logged: Sequence[Event], groups: Sequence[Mapping[str, Any]]
) -> dict[str, Any] | None:
    """The page's data, or None before the first tasks and after the character's story."""
    table = data.ledger_tasks
    if table is None or not state.tasks_begun or state.dead or state.retired:
        return None
    held = [(t, row) for t in state.tasks if (row := table.row(t.id)) is not None]
    big, learn = _big(state, data), _learn(state, data, groups)
    return {
        "line": LINE,
        "big": big,
        "small": [_small(state, data, logged, t, row) for t, row in held],
        "near": _WAITS if learn else _near(held, big),
        "past": _past(logged, data),
        "swap": state.task_swaps,
        "swap_say": _swaps(state.task_swaps),
        "learn": learn,
        "road": {"title": level_page.road_title(state), "rows": level_page.road(state, data)}
        if state.level and not state.unwritten
        else None,
    }


def _big(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The big task. A class gives its skills at levels, so it has none."""
    if not big_deeds.counts(state):
        return None
    done, of = big_deeds.progress(state, data)
    behind = state.skill_offers[0] not in state.deed_offers if state.skill_offers else False
    waits = behind and any(o in state.deed_offers for o in state.skill_offers)
    return {
        "id": "big",
        "name": LEARN,
        "say": f"Do {of} big deeds."
        + (" You earned one already. It comes after the skill you still have to pick." if waits else ""),
        "done": min(done, of),  # More may be done before a fight ends; they count toward the next one.
        "of": of,
        "pays": "a new Common skill, your pick of three",
        "counts": big_deeds.each(data.affinity_rules.skill_deeds),
        "gives": "The three fit your affinities.",
    }


def _learn(state: GameState, data: GameData, groups: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The new skill to choose, once the offer that big deeds paid is the one open now."""
    if not state.skill_offers or state.skill_offers[0] not in state.deed_offers:
        return None
    if not any(g["kind"] == "skill" and g.get("waits") for g in groups):
        return None
    of = data.affinity_rules.skill_deeds.count
    more = sum(1 for o in state.skill_offers[1:] if o in state.deed_offers)
    after = " Another choice like this comes after it." if more else ""
    return {"say": f"You did {of} big deeds. Pick the skill you want to learn.{after}"}


def _small(
    state: GameState, data: GameData, logged: Sequence[Event], task: Task, row: SmallTask
) -> dict[str, Any]:
    item = data.item_of(task.pays)
    gives = item and _restores(state, item)
    return {
        "id": row.id,
        "name": row.name,
        "done": task.done,
        "of": row.goal,
        "pays": a(item.name.lower()) if item else coins(tasks.silver_cp(state, data)),
        "how": _how(state, data, row),
        **({"gives": f"{a(item.name.lower()).capitalize()} {gives}."} if item and gives else {}),
        **({"fresh": True} if _fresh(logged, task) else {}),
    }


def _fresh(logged: Sequence[Event], task: Task) -> bool:
    """Whether the task came with the last thing that happened. The first ones are all new: none says so."""
    if not logged or logged[-1]["turn"] != task.turn:
        return False
    return not any(e["type"] == "tasks_begun" and e["turn"] == task.turn for e in reversed(logged))


def _how(state: GameState, data: GameData, row: SmallTask) -> str:
    gaps: dict[str, Any] = {}
    match row.needs:
        case "weaves":
            gaps["cost"] = data.affinity_rules.weave.cost_percent_per_change
            gaps["changes"] = " ".join(
                f"Your {label} can add {listed(names, 'or')}."
                for label, names in tasks.changes(state, data).items()
            )
        case "outside_spell":
            spells = tasks.outside_spells(state, data)
            gaps["spell"] = spells[0].name if spells else "A spell you learn later"
    return row.how.format(**gaps)


def _restores(state: GameState, item: Item) -> str:
    """What a potion gives this character back, in numbers."""
    if item.heal_percent:
        return f"heals {hp(state, item.heal_percent)} HP"
    if item.mana_percent:
        return f"gives you back {share(state.max_mana, item.mana_percent)} [[mana|mana]]"
    return ""


def _near(held: Sequence[tuple[Task, SmallTask]], big: Mapping[str, Any] | None) -> str:
    rows = [(row.name, t.done, row.goal) for t, row in held]
    if big is not None:
        rows.append((big["name"], big["done"], big["of"]))
    moved = [r for r in rows if r[1]]
    if not moved:
        return f"{len(held)} small tasks to do" if len(held) != 1 else "1 small task to do"
    name, done, of = max(
        moved, key=lambda r: r[1] / r[2]
    )  # The first of equals, and a small one before the big.
    return f"Nearest: {lower(name)}, {done} of {of}"


def _swaps(left: int) -> str:
    if not left:
        return "No swap left. Finish a small task to get another."
    have = "one swap" if left == 1 else f"{left} swaps"
    return f"You have {have}. Finish a small task to get another. The count of a task you swap is lost."


# What is done -----------------------------------------------------------------------------------------------


def done(
    state: GameState, data: GameData, logged: Sequence[Event], scene: int, learn: bool
) -> list[dict[str, Any]]:
    """The card below the scene of turn `scene`: the tasks it finished, and after a fight those of the whole
    fight, whose own turns show no card. The new skill stands on it while it can be chosen (`learn`)."""
    if state.fight is not None:
        return []
    found: list[dict[str, Any]] = []
    fighting, turn = False, None
    for event in logged:
        if event["turn"] != turn:
            if not fighting and event["turn"] <= scene:
                found = []
            turn = event["turn"]
        match event["type"]:
            case "fight_started":
                fighting = True
            case "fight_ended":
                fighting = False
            case "task_done":
                item = data.item_of(event["payload"]["pays"])
                gives = item and _restores(state, item)
                more = f" It {plain(gives)}." if gives else ""
                found.append(
                    {"name": event["payload"]["name"], "got": f"You get {_paid(event, data)}.{more}"}
                )
            case "skill_offered" if learn and event["payload"].get("deeds"):
                many = event["payload"]["deeds"]
                got = f"You did {many} big deeds. You have a new skill to choose."
                found.append({"name": LEARN, "got": got, "learn": True})
    return found if turn is not None and turn >= scene else []


def _paid(event: Event, data: GameData) -> str:
    item = data.item_of(event["payload"]["pays"])
    return a(item.name.lower()) if item else coins(event["payload"]["cp"])


def _past(logged: Iterable[Event], data: GameData) -> list[list[str]]:
    """Every task done and what it paid, the newest first."""
    rows = []
    for event in logged:
        if event["type"] == "task_done":
            rows.append([event["payload"]["name"], _paid(event, data)])
        elif event["type"] == "skill_offered" and event["payload"].get("deeds"):
            rows.append([LEARN, "your pick of three"])
    return rows[::-1]


def marked(tasks: Mapping[str, Any] | None) -> list[str]:
    """The page's texts that may hold marked words, for the screen's list of what they mean."""
    if tasks is None:
        return []
    big = tasks["big"]["counts"] if tasks["big"] else []
    return [*big, *(t["gives"] for t in tasks["small"] if "gives" in t)]


# The Ledger's lines -----------------------------------------------------------------------------------------


def lower(name: str) -> str:
    return name[:1].lower() + name[1:]
