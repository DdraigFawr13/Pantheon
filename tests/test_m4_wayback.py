"""M4.S3 (D-135, D-145, spec branching.md D4): one way back every turn, checked by the engine."""

import dataclasses
from typing import Any

from pantheon.engine import wayback
from pantheon.engine.due import mark_due
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.wayback import way_back
from pantheon.llm.client import LLMReply
from pantheon.llm.mock import MockClient
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import take_turn
from tests.conftest import WORLD
from tests.engine.test_tools import RULES, sworn
from tests.narrator.test_loop import ACTIONS, WORDS, call, sworn_state, tools
from tests.test_m4_arcs import ARC_WORLD, DATA, _due_toll, _sim

assert WORLD.data is not None
# The hook tests run in canon without its arcs: a due canon beat would lead the way back (beat before hook).
CANON = WORLD.data.model_copy(update={"arcs": ()})
HOOK_WORLD = dataclasses.replace(WORLD, data=CANON)
HOOK_RULES = Rules(CANON, RULES.flag_setters)


def _play(state: GameState, rng: dict[str, Any], turn: int, *scribe: LLMReply) -> Any:
    script: list[LLMReply | None] = [
        tools(),  # Nothing to resolve before the prose.
        LLMReply(text=f"The road runs on under a grey sky; the {WORDS[turn]} mile marker leans in the mud."),
        *scribe,
    ]
    return take_turn(MockClient(script), HOOK_WORLD, HOOK_RULES, state, rng, [], f"Action {turn}", turn)


def _due_hook() -> tuple[GameState, dict[str, Any], str]:
    """Turn 1 registers a hook due tomorrow and a day passes, so it is due when the turn ends."""
    state, rng = sworn_state()
    outcome = _play(
        state,
        rng,
        1,
        tools(
            call("register_hook", 1, description="The ferryman wants his fare", due_condition="tomorrow"),
            call("advance_time", 1, span="day", reason="a day on the road"),
            call("suggest_actions", 1, actions=ACTIONS),
        ),
    )
    hook = next(h for h in outcome.state.hooks if h.description == "The ferryman wants his fare")
    assert hook.due_day is None  # Free text only: no way back yet, so the plain menu was accepted.
    assert way_back(outcome.state, CANON) is None and len(outcome.state.suggested) == len(ACTIONS)
    outcome = _play(
        outcome.state,
        outcome.rng_state,
        2,
        tools(
            call(
                "register_hook",
                2,
                description="The ferryman sends word again",
                due_condition="tomorrow",
                due=f"day >= {outcome.state.day + 1}",
            ),
            call("advance_time", 2, span="day", reason="another day on the road"),
            call("suggest_actions", 2, actions=ACTIONS),
        ),
    )
    due = next(h for h in outcome.state.hooks if h.due_day is not None)
    return outcome.state, outcome.rng_state, f"hook:{due.id}"


def test_m4_turns_off_thread_still_offer_way_back() -> None:
    """Roadmap M4: turns spent off the planned threads still offer one way back to the most urgent due thread,
    and the engine refuses a menu without it, until the thread rests (D-225)."""
    state, rng, thread = _due_hook()
    led = [*ACTIONS[:2], {"label": "Go and find the ferryman", "leads_to": thread}]
    for turn in range(3, 5):  # Turns spent on other things.
        material = due_material(state, HOOK_WORLD)
        assert f"Way back: {thread}" in material
        outcome = _play(
            state,
            rng,
            turn,
            tools(call("suggest_actions", turn, actions=ACTIONS)),  # Off thread: refused.
            tools(call("suggest_actions", turn, actions=led)),
        )
        assert not outcome.is_fallback, outcome
        state, rng = outcome.state, outcome.rng_state
        assert [a.leads_to for a in state.suggested].count(thread) == 1
        assert [a.label for a in state.suggested] == [a["label"] for a in led]
    # A third turn whose model never offers it: the old menu no longer fits, so the engine offers its own.
    outcome = _play(state, rng, 5, *(tools(call("suggest_actions", 5, actions=ACTIONS)) for _ in range(4)))
    assert [a.leads_to for a in outcome.state.suggested] == [thread]
    assert outcome.state.suggested[0].label.startswith("Follow up:")
    # Three menus in a row, and nobody took it: it rests, and a menu without it stands (D-225).
    state = outcome.state
    material = due_material(state, HOOK_WORLD)
    assert "Way back:" not in material and "DUE) (resting): The ferryman sends word again" in material
    rested = _play(state, outcome.rng_state, 6, tools(call("suggest_actions", 6, actions=ACTIONS)))
    assert not rested.is_fallback and [a.leads_to for a in rested.state.suggested] == [None] * len(ACTIONS)


def test_an_outage_keeps_the_old_menu_and_adds_the_way_back() -> None:
    state, rng, thread = _due_hook()
    old = [a.label for a in state.suggested]
    outcome = take_turn(MockClient([None] * 6), HOOK_WORLD, HOOK_RULES, state, rng, [], "Action 3", 3)
    assert outcome.is_fallback
    assert [a.label for a in outcome.state.suggested][:3] == old[:3]
    assert outcome.state.suggested[-1].leads_to == thread and len(outcome.state.suggested) == 4


def _offer(sim: Simulation, actions: list[dict[str, Any]]) -> Any:
    return apply_tool(sim, "suggest_actions", {"actions": actions})


def test_the_check_wants_exactly_one_action_on_the_due_thread() -> None:
    sim = _due_toll()
    assert way_back(sim.state, DATA) is not None
    toll = [*ACTIONS[:2], {"label": "Settle the toll quarrel", "leads_to": "story:test_ferry"}]
    assert "leads_to 'story:test_ferry'" in _offer(sim, ACTIONS).reason
    wrong = [*ACTIONS[:2], {"label": "Settle the toll quarrel", "leads_to": "story:test_road"}]
    assert not _offer(sim, wrong).accepted
    twice = [{**a, "leads_to": "story:test_ferry"} for a in toll]
    assert not _offer(sim, twice).accepted
    assert _offer(sim, toll).accepted
    assert sim.state.suggested[2].leads_to == "story:test_ferry"
    quiet = sworn()
    assert way_back(quiet.state, CANON) is None
    assert _offer(quiet, ACTIONS).accepted
    stray = _offer(quiet, [*ACTIONS[:2], {"label": "Find the ferryman", "leads_to": "hook:1"}])
    assert stray.reason == "nothing is due, so no action takes leads_to"


def test_most_urgent_first_beat_then_hook_then_clock() -> None:
    sim = _due_toll()
    state = sim.state
    clocks = {c.id: c for c in DATA.clocks}
    grain, other = clocks["grain_war"], next(c for c in DATA.clocks if c.id != "grain_war")
    hooked = state.model_copy(
        update={"hooks": [h.model_copy(update={"due_day": state.day}) for h in state.hooks]}
    )
    assert way_back(hooked, DATA) is not None
    assert way_back(state, DATA).id == "story:test_ferry"  # type: ignore[union-attr]
    # No beat due: nothing else is due on a fresh character, so the clocks speak.
    plain = _sim().state
    assert way_back(plain, DATA) is None
    moved = plain.model_copy(update={"clocks": {grain.id: grain.start + 1, other.id: other.start + 2}})
    picked = way_back(moved, DATA)
    assert picked is not None
    share = {c.id: n / (c.segments - c.start) for c, n in ((grain, 1), (other, 2))}
    assert picked.id == f"clock:{max(share, key=lambda k: (share[k], k == grain.id))}"
    full = moved.model_copy(update={"clocks": {**moved.clocks, grain.id: grain.segments}})
    assert way_back(full, DATA).id == f"clock:{grain.id}"  # type: ignore[union-attr]
    assert "has filled" in way_back(full, DATA).line  # type: ignore[union-attr]


def test_a_due_hook_outranks_a_moving_clock() -> None:
    sim = _sim()
    sim.state.clocks["grain_war"] = sim.state.clocks.get("grain_war", 0) + 1
    apply_tool(
        sim,
        "register_hook",
        {
            "description": "The reeve is short of coin",
            "known": "A debt of 3 crowns",
            "due_condition": "now",
            "due": "day >= 0",
        },
    )
    mark_due(sim)
    picked = way_back(sim.state, DATA)
    assert picked is not None and picked.id.startswith("hook:")
    assert picked.label == "Follow up: A debt of crowns"  # No digits in a label (D-030).


def test_no_way_back_in_a_fight_before_the_offer_or_after_death() -> None:
    sim = _due_toll()
    state = sim.state
    assert way_back(state.model_copy(update={"dead": True}), DATA) is None
    assert way_back(state.model_copy(update={"awakened": False, "flags": {}}), DATA) is None
    fighting = state.model_copy(update={"fight": object()})
    assert way_back(fighting, DATA) is None


def test_ensure_keeps_three_offered_actions_and_adds_the_template() -> None:
    sim = _due_toll()
    sim.emit("actions_suggested", {"actions": [{"label": f"Option {w}"} for w in "abcd"]})
    wayback.ensure(sim)
    labels = [a.label for a in sim.state.suggested]
    assert labels[:3] == ["Option a", "Option b", "Option c"]
    assert sim.state.suggested[3].leads_to == "story:test_ferry"
    assert labels[3] == "Turn back to Trouble at the test ferry"
    before = len(sim.events)
    wayback.ensure(sim)  # Already offered: nothing new.
    assert len(sim.events) == before
    assert "Way back: story:test_ferry" in due_material(sim.state, ARC_WORLD)
