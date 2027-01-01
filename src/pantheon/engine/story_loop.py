"""A written story that plays inside a rift of its own, where the same few hours come again and again
(MF11.S9b, D-264). The rules are kept from the owner, like `world/arcs/`: L1 to L26 in
`docs/research/spoilers/2026-12-27-rift-rules.md`.

One run through the hours is a **pass**: so many scenes, counted at the end of each turn with one. When a pass
begins, the **guests**, the people first met in there, are as they were first met; the character keeps what
they learned and what they suffered. One person, the **keeper**, remembers. The passes are **done** once the
story's `done_when` holds, or when the last one has gone by; only then can the story end. Where it stands is
`StoryRun.loop`. The rift itself is in `engine/rifts.py`, and how a fight in there ends in
`engine/loop_foes.py`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, NamedTuple

from pantheon.engine import arcs, story_foes
from pantheon.engine.calendar import hour_of
from pantheon.engine.due import own_paths, precondition_view
from pantheon.engine.state import LAST_STRETCH, GameState, LoopRun, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.gates import evaluate, parse
from pantheon.world.names import name_words, same_name
from pantheon.world.schemas import Arc, GameData, Loop, StoryFates, StoryPerson

LEAST_AFTER_SOONER = 2  # Scenes left when a pass becomes the last one, so that the player can still act.
_GONE_AGAIN = (
    "in there nothing lasts yet: it would be gone at the next beginning, so nothing and nobody goes home "
    "with the character. Use it up in the scene, or leave it"
)
# Tools whose whole point is something the character would take home.
_LASTING = frozenset(
    (
        *("register_hook", "propose_vow", "make_deal", "take_bounty", "send_petition", "send_animal"),
        *("offer_companion", "offer_beast", "offer_housemate", "name_teacher", "learn_in_town"),
        *("grant_loot", "craft", "gather", "buy_shard", "sell_shard"),
    )
)
_LASTING_RARE = frozenset(("blood_kin", "kneel", "uncover_the_past"))


def _told(state: GameState, data: GameData) -> tuple[Arc, Loop, LoopRun] | None:
    """The loop story under way, or whose end is still to be told."""
    now = state.loop_now
    arc = data.arc_of(now[0]) if now is not None else None
    return (arc, arc.loop, now[1]) if now is not None and arc is not None and arc.loop is not None else None


def goes_on(state: GameState) -> bool:
    """Whether the running story has passes left, so that it can't end though no step is open."""
    return state.story is not None and state.story.loop is not None and not state.story.loop.done


def begun(arc: Arc) -> dict[str, int]:
    """What `story_begun` says besides, for a loop story."""
    return {"pass_turns": arc.loop.turns} if arc.loop is not None else {}


def _holds(sim: Simulation, when: str) -> bool:
    view = {**precondition_view(sim.state, sim.rules.data), **own_paths(sim.state.story)}
    return evaluate(parse(when), view)


# The count, at the end of a turn with a scene.


def settle(sim: Simulation) -> None:
    """Not in a fight or while Downed: `stories.settle` waits for both."""
    state = sim.state
    found = _told(state, sim.rules.data) if state.story is not None else None
    if found is None or found[2].done or state.in_trial:
        return
    arc, tale, loop = found
    stays = loop.running and "out" not in loop.doors
    told = loop.running and loop.n >= loop.last_pass(tale.passes)
    sooner = bool(tale.last_when) and loop.last is None and _holds(sim, tale.last_when)
    if _holds(sim, tale.done_when):  # Before the scene is counted, so the last one can still do it.
        _end(sim, arc, shut=False)
        return
    if sooner:
        n = loop.n if stays else loop.n + 1
        sim.emit("pass_last", {"story": arc.id, "n": min(n, tale.passes)})
    if stays:
        _count(sim, arc, sooner=sooner, told=told)
    for door in list(loop.doors):
        if door == "in":
            _begin(sim, arc, tale, door=True)
        elif not _over(sim, arc, tale, door=True):
            return
    if loop.running and loop.left <= 0 and _over(sim, arc, tale):
        _begin(sim, arc, tale)


def _count(sim: Simulation, arc: Arc, *, sooner: bool, told: bool) -> None:
    assert sim.state.story is not None and sim.state.story.loop is not None
    loop = sim.state.story.loop
    left = loop.left
    if not any(type_ == "fight_ended" for type_, _ in sim.events):  # A turn with a fight is not counted.
        left = {"evening": LAST_STRETCH, "again": 0}.get(loop.skip, left - 1)
    if sooner:
        left = max(left, LEAST_AFTER_SOONER)
    sim.emit("pass_counted", {"story": arc.id, "left": left, **({"told": True} if told else {})})


def _begin(sim: Simulation, arc: Arc, tale: Loop, *, door: bool = False) -> None:
    assert sim.state.story is not None and sim.state.story.loop is not None
    loop = sim.state.story.loop
    nudge = _nudge(sim, tale, loop) if loop.stuck else None
    told: dict[str, Any] = {"story": arc.id, "n": loop.n + 1, "left": tale.turns, "turn": sim.turn}
    more = {**({"nudge": nudge} if nudge is not None else {}), **({"door": True} if door else {})}
    sim.emit("pass_begun", {**told, **more})


def _nudge(sim: Simulation, tale: Loop, loop: LoopRun) -> int | None:
    """The first nudge not given yet whose condition holds."""
    rows = [(n, row) for n, row in enumerate(tale.nudges) if n not in loop.nudged]
    return next((n for n, row in rows if not row.when or _holds(sim, row.when)), None)


def _over(sim: Simulation, arc: Arc, tale: Loop, *, door: bool = False) -> bool:
    """The pass is over. Returns whether another may begin."""
    assert sim.state.story is not None and sim.state.story.loop is not None
    loop = sim.state.story.loop
    told = {"story": arc.id, "n": loop.n, "stuck": not loop.found}
    sim.emit("pass_over", {**told, **({"door": True} if door else {})})
    if loop.n == 1:  # The character was there, so what happens in it has happened.
        for _, beat in arcs.due_beats(sim.state, sim.rules.data):
            if beat.proof == "happens":
                arcs.close(sim, arc, beat, "done", "the character was there")
        if _holds(sim, tale.done_when):
            _end(sim, arc, shut=False)
            return False
    if loop.n >= loop.last_pass(tale.passes):
        _end(sim, arc, shut=True)
        return False
    return True


def _end(sim: Simulation, arc: Arc, *, shut: bool) -> None:
    """The passes are done: every step still open is settled now. `shut`: the last one went by, so nothing
    opens after it and the rift takes nobody in again."""
    for _, beat in arcs.due_beats(sim.state, sim.rules.data):
        happens = beat.proof == "happens"
        arcs.close(sim, arc, beat, "done" if happens else "missed", "the hours do not come again")
    sim.emit("passes_done", {"story": arc.id, "shut": shut})


# In and out.


def check_leave(sim: Simulation) -> None:
    """`leave_rift` in the first scene of the last pass: refused once, so that the player hears it first."""
    found = _told(sim.state, sim.rules.data) if sim.state.in_story_rift else None
    if found is None or sim.state.fight is not None:
        return
    _, tale, loop = found
    if loop.done or loop.warned or not loop.running or loop.n < loop.last_pass(tale.passes):
        return
    if sim.call_counts["last_pass_told"] or _holds(sim, tale.done_when):
        return
    sim.call_counts["last_pass_told"] = 1
    raise Rejected(
        "this is the last time these hours come, and there is no way back in after it: the player must hear "
        "that plainly first. Once the scene has said so and they still go, call leave_rift again"
    )


def come_out(sim: Simulation) -> None:
    """The story is over and told, or the player let it go: the character is out of its rift."""
    state = sim.state
    if not state.in_story_rift or state.fight is not None or state.downed or state.in_trial:
        return
    assert state.rift is not None
    now = state.loop_now
    if now is None or now[0] != state.rift.rift:
        sim.emit("rift_left", {"rift": state.rift.rift, "from_floor": 1, "reason": "the story is over"})


def settle_guests(sim: Simulation, arc: Arc, fates: StoryFates) -> None:
    """What the ending, or letting the story go, says becomes of everybody held in there."""
    if arc.loop is None:
        return
    place = sim.rules.data.regions.place_of(arc.loop.place)
    found = {}
    for person in sim.state.npcs:
        if person.kept_in == arc.id:
            own = arc.people[person.story_person].name if person.story_person is not None else ""
            found[person.id] = fates.but.get(own, fates.guests)
    if found and place is not None:
        sim.emit("guests_settled", {"story": arc.id, "region": place.region, "fates": found})


def skip_hours(sim: Simulation, to: str, chosen: str) -> dict[str, Any]:
    """`skip_hours`: the player would rather wait for the evening, or let it begin again."""
    state = sim.state
    found = _told(state, sim.rules.data) if state.in_story_rift else None
    if found is None or not may_skip(state):
        raise Rejected("there are no hours to skip here")
    if state.fight is not None:
        raise Rejected("end the fight first")
    _, tale, loop = found
    if to == "again" and loop.n >= loop.last_pass(tale.passes):
        raise Rejected("this is the last time: it does not begin again")
    if to == "evening" and loop.left <= LAST_STRETCH:
        raise Rejected("it is evening already")
    arcs.check_quoted(sim, chosen)
    sim.count_call("skip_hours", 1)
    sim.emit("pass_skipped", {"story": state.loop_now[0] if state.loop_now else "", "to": to})
    then = "two scenes are left after this one" if to == "evening" else "it begins again after this scene"
    return {"to": to, "note": f"Bring this scene to that point; {then}."}


def may_skip(state: GameState) -> bool:
    """From the second pass on, while one runs and the character is in there."""
    now = state.loop_now if state.in_story_rift else None
    return now is not None and now[1].running and now[1].n > 1 and "out" not in now[1].doors


def check_lasts(state: GameState, tool: str, args: Mapping[str, Any]) -> None:
    """Refuse a call that would give the character something to take home (L11)."""
    if not state.nothing_lasts:
        return
    match tool:
        case "adjust_inventory":
            gives = args["quantity"] > 0
        case "adjust_currency":
            gives = args["amount_cp"] > 0
        case "carry_thing":
            gives = not args["gone"]
        case "use_rare_skill":
            gives = args["skill"] in _LASTING_RARE
        case _:
            gives = tool in _LASTING
    if gives:
        raise Rejected(_GONE_AGAIN)


# Its people. The engine knows them by their place in the file, never by a name (L26).


class OwnPerson(NamedTuple):
    arc: Arc
    n: int  # Their place in `Arc.people`.
    person: StoryPerson
    hidden: bool  # Their own name is still a secret.
    met: Npc | None

    @property
    def shown(self) -> str:
        """What they are called now."""
        return self.person.as_ if self.hidden else self.person.name


def _hidden(state: GameState, arc: Arc, person: StoryPerson) -> bool:
    if not person.as_ or state.loop_now is None or state.loop_now[0] != arc.id:
        return False
    held = state.story or state.stories[arc.id]
    return person.until not in held.truths


def own_person(state: GameState, data: GameData, name: str) -> OwnPerson | None:
    """Whom of a loop story a name means, by either of their names: the whole name first, then a part. Once
    the story is over, only somebody the character has met."""
    words, close = name_words(name), None
    for arc in data.arcs:
        past = state.stories.get(arc.id)
        on = state.loop_now is not None and state.loop_now[0] == arc.id
        if arc.loop is None or not words or not (on or (past is not None and past.result != "refused")):
            continue
        for n, person in enumerate(arc.people):
            met = next((p for p in state.npcs if (p.from_story, p.story_person) == (arc.id, n)), None)
            called = [name_words(c) for c in (person.name, person.as_) if c]
            if (not on and met is None) or not any(same_name(words, c) for c in called):
                continue
            found = OwnPerson(arc, n, person, _hidden(state, arc, person), met)
            if words in called:
                return found
            close = close or found
    return close


def rename(sim: Simulation, person: Npc, name: str) -> None:
    if person.name != name:
        sim.emit("person_renamed", {"id": person.id, "name": name})


def truth_found(sim: Simulation, arc: Arc, truth: str) -> None:
    """Somebody whose name waited on this truth goes by it from now on."""
    for n, person in enumerate(arc.people):
        if person.until == truth:
            for met in [p for p in sim.state.npcs if (p.from_story, p.story_person) == (arc.id, n)]:
                rename(sim, met, person.name)


def marks(state: GameState, own: OwnPerson | None, heard_of: bool) -> dict[str, Any]:
    """What a new person's card says besides, for a story's own (`own`) or for anybody met in its rift."""
    now = state.loop_now
    if now is None:
        return {}
    story, loop = now
    inside = state.in_story_rift
    found: dict[str, Any] = {}
    if own is not None and own.arc.id == story:
        found = {"from_story": story, "story_person": own.n}
        if own.person.remembers:
            found["remembers"] = True
    if inside or (found and heard_of):  # Word of one of them outside: they are in there all the same.
        found["kept_in"] = story
        if not inside and not (loop.done and not loop.shut):
            found["shut_in"] = True
    return found


# Fights.


def check_foes(state: GameState, data: GameData, foes: Sequence[story_foes.Comer]) -> None:
    """In there `start_fight` takes the story's own foes and people, and never the keeper (L22)."""
    if not state.in_story_rift or state.rift is None:
        return
    arc = data.arc_of(state.rift.rift)
    if arc is None:
        return
    found = _told(state, data)
    for foe in foes:
        row = next((own for own in arc.foes if story_foes.is_one(own, foe)), None)
        if foe.kind or (foe.creature and row is None):
            named = ", ".join(own.called[0] for own in arc.foes)
            raise Rejected(
                f"{foe.name} is not in there: only people can be fought" + (f", and {named}" if named else "")
            )
        who = own_person(state, data, foe.name) if row is None else None
        if who is not None and who.person.remembers:
            raise Rejected(
                f"{who.shown} turns the blow back before it lands, and says so: they can't be fought. Show "
                "that in the scene, and start no fight"
            )
        if row is not None and row.at and (found is None or not found[2].late):
            raise Rejected(f"{row.called[0]} does not come before the evening, the last two scenes")


def own_foes(state: GameState, data: GameData, foes: Sequence[story_foes.Comer]) -> list[tuple[str, bool]]:
    """For each foe, which of the story's own it is, and whether it pays nothing: one that has fallen before,
    and any guest (L24). Empty outside a story's rift."""
    arc = data.arc_of(state.rift.rift) if state.in_story_rift and state.rift is not None else None
    if arc is None:
        return []
    now = state.loop_now
    paid = now[1].fallen if now is not None else []
    marked = [("", True)] * len(foes)
    for own in arc.foes:
        order = story_foes.strongest_first(state, data, arc, own)
        mine = [n for n, foe in enumerate(foes) if story_foes.is_one(own, foe)]
        for place, n in enumerate(sorted(mine, key=lambda n: order.index((foes[n].threat, foes[n].tier)))):
            name = f"{own.key}:{place}"
            marked[n] = (name, name in paid)
    return marked


# The narrator's side.


def hour(state: GameState, data: GameData | None) -> str:
    """What hour it is: in there the story's own, and outside the calendar's."""
    found = _told(state, data) if data is not None and state.in_story_rift else None
    if found is None:
        return hour_of(state.minutes)
    _, tale, loop = found
    return tale.hours[min(max(tale.turns - loop.left, 0), tale.turns - 1)]


def lines(state: GameState, arc: Arc) -> list[str]:
    """Where the running story's hours stand (L18 to L21)."""
    tale, loop = arc.loop, state.story.loop if state.story is not None else None
    if tale is None or loop is None:
        return []
    if loop.done:
        return [
            "  The hours have stopped coming again. Time goes on from where it stands, whoever is in there "
            "can leave, and what is given lasts."
        ]
    if not state.in_story_rift:
        return _outside(arc, tale, loop)
    if not loop.running:  # Went in with the scene that is being told.
        return [f"  The character is in {tale.rift.name} now."]
    last = loop.n >= loop.last_pass(tale.passes)
    fighting = state.fight is not None  # A turn with a fight is not counted (`_count`).
    if fighting:
        still = "scenes of it are" if loop.left > 1 else "scene of it is"
        left = f"the fight holds the hours still, and {loop.left} {still} left after it"
    elif loop.left > 1:
        left = f"{loop.left} scenes of it are left, this one counted"
    else:
        left = "this scene is its last"
    told = [
        f"  In there the same hours come again and again. This is time {loop.n}; {left}, and it is "
        f"{tale.hours[tale.turns - loop.left]}. The count is for you alone.",
        "  A plan that fails in there is no failed step: record nothing, and the next time is the answer. "
        "Nothing given or won in there goes home, since it is gone at the next beginning.",
    ]
    if loop.n > 1:
        told.append(
            "  The people in there don't know the character and remember nothing of the times before; only "
            f"{keeper(state, arc)} does. Tell what the player has seen already in one sentence at most, "
            "begin where their own move begins, and never play a scene again unless something in it is new. "
            "When the player says they want to wait for the evening or let it begin again, call skip_hours."
        )
    if loop.nudge is not None and loop.left == tale.turns:
        told.append(f"  The last time got them nowhere. Let this happen in this scene: {_text(tale, loop)}")
    if last and not loop.warned:
        told.append(
            "  This is the last time: these hours don't come again after it. The player must know that, so "
            "let the character learn it plainly in this scene."
        )
    elif last:
        told.append("  This is the last time, and the player knows it.")
    if fighting:
        told.append("  Nothing in there ends or begins again while the fight runs.")
    elif loop.left == LAST_STRETCH:
        told.append("  The evening comes in this scene. Stop where the player must act.")
    elif loop.left == 1:
        ends = "it is over" if last else "it is over, and the hours begin again"
        told.append(f"  Play out what the player does now: after this scene {ends}.")
    return told


def _outside(arc: Arc, tale: Loop, loop: LoopRun) -> list[str]:
    goes_in = f"call enter_rift with {arc.id} when they go in"
    if not loop.n:
        return [f"  It plays inside {tale.rift.name}, entered at {tale.place}: {goes_in}."]
    told = f"  The character is outside. Going back in begins the same hours again: {goes_in}."
    if loop.n + 1 >= loop.last_pass(tale.passes):
        told += " It will be the last time, so let the player know that plainly before they go."
    return [told]


def _text(tale: Loop, loop: LoopRun) -> str:
    found = loop.nudge if loop.nudge is not None and loop.nudge < len(tale.nudges) else None
    return tale.nudges[found].text if found is not None else ""


def keeper(state: GameState, arc: Arc) -> str:
    """What the one who remembers is called now."""
    person = next(p for p in arc.people if p.remembers)
    return person.as_ if _hidden(state, arc, person) else person.name


def sheet_name(state: GameState, arc: Arc, person: StoryPerson) -> str:
    """How the story's sheet names somebody: with the name they go by first, while their own is a secret."""
    if not _hidden(state, arc, person):
        return person.name
    return f"{person.as_} (introduce them so; their own name, never to be said yet, is {person.name})"


def end_lines(state: GameState) -> list[str]:
    """For the scene that tells the end inside."""
    if not state.in_story_rift:
        return []
    return [
        "  Bring the character out of there in this scene; the game does it by itself, so call no tool for "
        "it. A night's rest, days that pass or a road away from there bring them out too: just call that."
    ]


def tells_its_end(sim: Simulation) -> bool:
    """Whether this scene tells the end of the story whose rift the character is still in, so that sleep and
    roads are open to them again (MF11.S16)."""
    rift = sim.state.rift
    return rift is not None and rift.story and sim.story_told == rift.rift


def out_at_the_end(sim: Simulation) -> None:
    """The first of those brings them out, before it does anything else."""
    if tells_its_end(sim):
        assert sim.state.rift is not None
        sim.emit("rift_left", {"rift": sim.state.rift.rift, "from_floor": 1, "reason": "the story is over"})
