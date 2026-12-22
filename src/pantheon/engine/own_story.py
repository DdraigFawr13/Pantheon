"""The story a companion carries (MF.S6b, D-170): one step open at a time, each closed by `resolve_hook`.

It is dealt from `world/companions/`. The narrator alone reads its words: the page, the Ledger and the save
never hold them.
"""

from __future__ import annotations

from pantheon.engine import trust
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.state import GameState, Hook, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import CompanionStory, GameData


def open_step(state: GameState, person: Npc) -> Hook | None:
    """The step of their story that waits on the character now."""
    return next(
        (h for h in state.hooks if h.companion_step and not h.resolved and h.who == person.name), None
    )


def tale_of(data: GameData, person: Npc) -> CompanionStory | None:
    """The written story they carry; None before one is dealt, or if canon no longer holds it."""
    if person.story is None:
        return None
    return next((s for s in data.companion_stories if s.id == person.story.id), None)


def _deal(sim: Simulation, person: Npc, style: str) -> CompanionStory | None:
    """A story nobody in this run was dealt: one that fits how they fight and most of what they value."""
    dealt = {n.story.id for n in sim.state.npcs if n.story is not None}
    free = [s for s in sim.rules.data.companion_stories if s.id not in dealt and style in s.styles]
    if not free:
        return None

    def fit(story: CompanionStory) -> int:
        return (person.cares in story.values) + (person.cannot_stand in story.values)

    best = [s for s in free if fit(s) == max(map(fit, free))]
    return best[sim.rng.roll("companion", len(best)) - 1]


def go_on(sim: Simulation, person: Npc, since_day: int) -> None:
    """After a few days together their story is dealt; each step then waits its days, the last for trust."""
    state, rules = sim.state, sim.rules.data.companions
    if state.fight is not None or state.downed or not person.cares or state.companion is None:
        return
    assert rules is not None  # Somebody joined.
    if state.day - since_day < rules.story_after_days:
        return
    if person.story is None:
        dealt = _deal(sim, person, state.companion.style)
        if dealt is None:
            return
        sim.emit("companion_story_dealt", {"npc": person.id, "name": person.name, "story": dealt.id})
    story, tale = person.story, tale_of(sim.rules.data, person)
    if story is None or tale is None or open_step(state, person) is not None:
        return
    step = len(story.ended) + 1
    if step > len(tale.steps) or (step == len(tale.steps) and person.disposition != "trusted"):
        return
    if story.closed_on is not None and state.day - story.closed_on < rules.step_gap_days:
        return
    add_engine_hook(  # Words the player may read: the step's own words stay in `lines`.
        sim,
        f"{person.name} has something of their own to settle",
        "when a scene has room for it",
        "",
        who=person.name,
        wants="Has something of their own on their mind.",
        day=state.day,
        companion_step=step,
    )


_LET_DOWN = (
    "You let {name} down the first time their own trouble came up.",
    "You let {name} down halfway through a trouble of their own.",
    "You let {name} down at the end, when it mattered most to them.",
)


def check_step(sim: Simulation, hook: Hook, kept: bool | None) -> None:
    """Refuse to close a step of a companion's story before anything is recorded."""
    held = sim.state.companion
    if kept is None:
        raise Rejected(f"hook {hook.id} is {hook.who}'s own story; say with kept whether it ended well")
    if held is not None and held.search_until is not None:
        raise Rejected(f"{hook.who} has been left behind; their story waits until they are found")
    if sim.state.fight is not None:
        raise Rejected(f"{hook.who}'s story does not end in the middle of a fight")


def close_step(sim: Simulation, hook: Hook, kept: bool) -> None:
    """Count a step the story settled; `settle` counts what a bad end does to their trust."""
    person = trust.known(sim.state, hook.who)
    step = hook.companion_step or 1
    sim.emit(
        "companion_step_closed",
        {"npc": person.id, "name": person.name, "step": step, "kept": kept, "day": sim.state.day},
    )


def count_ends(sim: Simulation) -> None:
    """A step that ended badly this turn is a slight, unless the turn holds a cold deed of theirs already.
    Read at the commit, so the narrator's own deed may come before or after the step's end."""
    for type_, payload in list(sim.events):
        if type_ != "companion_step_closed" or payload["kept"]:
            continue
        person = next(n for n in sim.state.npcs if n.id == payload["npc"])
        if any(t == "deed_remembered" and p["id"] == person.id and p["size"] < 0 for t, p in sim.events):
            continue
        trust.remember(sim, person, "slight", _LET_DOWN[payload["step"] - 1].format(name=person.name))


def unfinished(state: GameState, hook: Hook) -> bool:
    """A step of a story that closed only because they parted: nothing was settled."""
    person = trust.find(state, hook.who) if hook.companion_step else None
    if person is None or person.story is None or not hook.companion_step:
        return False
    return hook.companion_step > len(person.story.ended)


def lines(state: GameState, data: GameData, person: Npc) -> list[str]:
    """The open step, for the narrator alone."""
    waiting, tale = open_step(state, person), tale_of(data, person)
    if waiting is None or waiting.companion_step is None or tale is None or person.story is None:
        return []
    name, step = person.name, tale.steps[waiting.companion_step - 1]
    before = "".join(
        f" Before this ({'ended well' if well else 'ended badly'}): {past.hook.format(name=name)}"
        for past, well in zip(tale.steps, person.story.ended, strict=False)
    )
    return [
        f"{name}'s own story, step {waiting.companion_step} of {len(tale.steps)}, hook {waiting.id}. Bring "
        "it into play when a scene has room, bending small details to who they are; the player sees only "
        f"what the prose shows. {step.hook.format(name=name)} It ends well if: {step.way.format(name=name)} "
        "Never tell the player that. Once the character's choices have settled it, resolve_hook with kept."
        + before
    ]
