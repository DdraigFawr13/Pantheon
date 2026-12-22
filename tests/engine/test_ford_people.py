"""M3.5 item 4: Cinder Ford residents, the rival's god as state, and god petition templates."""

from dataclasses import replace

from pantheon.engine import rival
from pantheon.engine.oaths import petition_due, petition_templates
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import _people_problems
from pantheon.world.schemas import Notable, PetitionTemplate
from tests.conftest import WORLD
from tests.engine.test_story_tools import DATA, next_turn, sworn

assert DATA is not None
WEEK = "within the week"
TEMPLATES = (
    PetitionTemplate(id="d_wager", god="drovash", kind="task", ask="Win a fair wager", due=WEEK),
    PetitionTemplate(id="d_coin", god="drovash", kind="offering", ask="Leave a holed coin", due=WEEK),
    PetitionTemplate(id="v_scales", god="veshra", kind="offering", ask="Balance scales", due="at shrines"),
)
PETITION_DATA = DATA.model_copy(
    update={
        "petitions": TEMPLATES,
        "rewards": DATA.rewards.model_copy(
            update={"petition": DATA.rewards.petition.model_copy(update={"gap_days": 10})}
        ),
    }
)
RESIDENT = Notable(
    name="Maud Ashby",
    role="Keeper of the shrine",
    tier=1,
    place="cinder_ford",
    faction="convent",
    disposition="friendly",
    voice="slowly",
    wants="the dead buried",
)


def _petitioned() -> Simulation:
    sim = sworn()  # Sworn to Drovash.
    sim.rules = replace(sim.rules, data=PETITION_DATA)
    return next_turn(sim)


def _send(sim: Simulation, template: str) -> int:
    result = apply_tool(sim, "send_petition", {"god": "drovash", "template": template})
    assert result.accepted, result.reason
    return int(result.data["hook_id"])


def _close(sim: Simulation, hook_id: int) -> Simulation:
    sim = next_turn(sim)
    result = apply_tool(sim, "resolve_petition", {"hook_id": hook_id, "granted": True, "reason": "won it"})
    assert result.accepted, result.reason
    return next_turn(sim)


def test_m35_petition_templates_fill_the_ask_and_offer_only_unsent_ones() -> None:
    sim = _petitioned()
    world = replace(WORLD, data=PETITION_DATA)
    due = due_material(sim.state, world)
    assert "Drovash may send a small petition" in due and "d_wager (task): Win a fair wager" in due
    assert "v_scales" not in due  # Only gods the character is sworn to.
    hook_id = _send(sim, "d_wager")
    hook = sim.state.hooks[-1]
    assert hook.description == "Drovash asks: Win a fair wager" and hook.due_condition == "within the week"
    assert hook.petition_template == "d_wager"
    assert "Drovash may send" not in due_material(sim.state, world)  # One open at a time.
    sim = _close(sim, hook_id)
    assert sim.state.hooks[-1].closed_day == sim.state.day
    assert [t.id for t in petition_templates(sim.state, PETITION_DATA, "drovash")] == ["d_coin"]


def test_m35_a_template_must_be_the_gods_own_and_unsent() -> None:
    sim = _petitioned()
    for template, words in (("v_scales", "not one of Drovash's"), ("nothing", "not one of Drovash's")):
        result = apply_tool(sim, "send_petition", {"god": "drovash", "template": template})
        assert not result.accepted and words in result.reason
    bare = apply_tool(sim, "send_petition", {"god": "drovash"})
    assert not bare.accepted and "needs a template" in bare.reason
    ask = {"god": "drovash", "template": "d_wager", "oath_request": "favour"}
    rising = apply_tool(sim, "send_petition", ask)
    assert not rising.accepted


def test_m35_the_next_petition_waits_gap_days_after_one_closes() -> None:
    first = _petitioned()
    sim = _close(first, _send(first, "d_wager"))
    early = apply_tool(sim, "send_petition", {"god": "drovash", "template": "d_coin"})
    assert not early.accepted and "10 more days" in early.reason
    assert not petition_due(sim.state, PETITION_DATA, "drovash")
    waited = apply_tool(sim, "advance_time", {"span": "days", "count": 10, "reason": "the road"})
    assert waited.accepted, waited.reason
    sim = next_turn(sim)
    assert petition_due(sim.state, PETITION_DATA, "drovash")
    sim = _close(sim, _send(sim, "d_coin"))
    assert {t.id for t in petition_templates(sim.state, PETITION_DATA, "drovash")} == {"d_wager", "d_coin"}


def test_m35_free_petitions_still_work_without_templates() -> None:
    bare = DATA.model_copy(update={"petitions": ()})
    sim = sworn()
    sim.rules = replace(sim.rules, data=bare)
    sim = next_turn(sim)
    assert not petition_due(sim.state, bare, "drovash")  # No templates: no nudge in the due material.
    free = {"god": "drovash", "ask": "a toast", "due_condition": "tonight"}
    result = apply_tool(sim, "send_petition", free)
    assert result.accepted, result.reason


def test_m35_the_rivals_god_is_state_and_replays() -> None:
    sim = sworn()
    assert sim.state.rival_god == "veshra"  # The Dual Offer's other god.
    hook = next(h for h in sim.state.hooks if "rival" in h.description)
    assert "Veshra" in hook.description
    assert replay([(t, p) for t, p in sim.events]).rival_god == "veshra"
    assert GameState().rival_god is None


def test_m35_residents_show_where_they_live_and_cannot_be_reintroduced() -> None:
    data = DATA.model_copy(update={"regions": DATA.regions.model_copy(update={"notables": (RESIDENT,)})})
    world = replace(WORLD, data=data)
    sim = sworn()
    sim.rules = replace(sim.rules, data=data)
    sim = next_turn(sim)
    assert "Maud Ashby" not in due_material(sim.state, world)  # Not at Cinder Ford yet.
    sim.state.place = "cinder_ford"
    due = due_material(sim.state, world)
    line = "Maud Ashby, Keeper of the shrine, Tier 1, starts friendly; talks slowly; wants the dead buried"
    assert line in due
    stranger = {"name": "Maud Ashby", "role": "a stranger", "tier": 1, "disposition": "wary"}
    met = apply_tool(sim, "introduce_npc", stranger)  # Meeting: the canon card wins over the guess.
    assert met.accepted
    assert (met.data["role"], met.data["disposition"]) == ("Keeper of the shrine", "friendly")
    again = apply_tool(next_turn(sim), "introduce_npc", stranger)
    assert not again.accepted and "already known" in again.reason


def test_m35_loader_catches_bad_residents_and_petitions() -> None:
    lost = RESIDENT.model_copy(update={"place": "atlantis", "faction": "pirates"})
    zeus = TEMPLATES[0].model_copy(update={"id": "x", "god": "zeus"})
    bad = DATA.model_copy(
        update={
            "regions": DATA.regions.model_copy(update={"notables": (lost,)}),
            "petitions": (*TEMPLATES, TEMPLATES[0], zeus),
        }
    )
    problems = _people_problems(bad)
    assert "notable Maud Ashby: unknown place atlantis" in problems
    assert "notable Maud Ashby: unknown faction pirates" in problems
    assert "petition d_wager: id used twice" in problems and "petition x: unknown god zeus" in problems
    assert _people_problems(DATA) == []


RIVAL = DATA.rival
assert RIVAL is not None


def _days(sim: Simulation, count: int) -> Simulation:
    result = apply_tool(sim, "advance_time", {"span": "days", "count": count, "reason": "the road"})
    assert result.accepted, result.reason
    return next_turn(sim)


def test_d124_the_rival_steps_forward_at_the_profession_with_a_contrasting_class() -> None:
    sim = sworn()  # A Cutpurse.
    state = sim.state
    own = next(c for c in DATA.classes if c.id == state.class_id)
    theirs = next(c for c in DATA.classes if c.id == state.rival_class)
    assert theirs.primary != own.primary
    card = state.npcs[0]
    assert (card.id, card.name, card.role) == (RIVAL.id, RIVAL.name, f"rival, {theirs.name}")
    again = replay(sim.events)
    assert (again.rival_class, again.npcs) == (state.rival_class, state.npcs)


def test_d124_the_rivals_level_follows_the_days_within_two_of_yours() -> None:
    state = sworn().state
    assert rival.level(state, RIVAL) == 1
    state.minutes = 21 * 1440  # Day 21 would make them Level 4; held to 1 + 2.
    assert rival.level(state, RIVAL) == 3
    state.level = 9
    assert rival.level(state, RIVAL) == 7  # Fallen behind: never more than 2 below.


def test_d124_scenes_fire_once_in_order_when_their_condition_holds() -> None:
    sim = next_turn(sworn())  # Sworn, so the rival has caught a god's eye.
    scene = rival.due_scene(sim.state, DATA)
    assert scene is not None and scene.id == "rival_oath"
    due = due_material(sim.state, WORLD)
    assert "A rival scene is due (rival_oath)" in due and f"Rival: {RIVAL.name}" in due
    wrong = apply_tool(sim, "record_beat", {"beat_id": "rival_stair", "outcome": "done", "reason": "x"})
    assert not wrong.accepted and "not due" in wrong.reason
    failed = apply_tool(sim, "record_beat", {"beat_id": "rival_oath", "outcome": "failed", "reason": "x"})
    assert not failed.accepted
    done = apply_tool(sim, "record_beat", {"beat_id": "rival_oath", "outcome": "done", "reason": "they met"})
    assert done.accepted, done.reason
    assert ledger_lines(sim.events[-1:]) == ["[bold]Scene done:[/bold] rival scene"]
    assert rival.due_scene(sim.state, DATA) is None  # The Stair scene waits for floor 3.
    sim.state.rift_cleared = {"sunken_stair": {1: 2, 2: 3, 3: 4}}
    assert getattr(rival.due_scene(sim.state, DATA), "id", None) == "rival_stair"
    sim.state.beats["rival_stair"] = "done"
    assert rival.due_scene(sim.state, DATA) is None
    sim.state.level = 10
    assert getattr(rival.due_scene(sim.state, DATA), "id", None) == "rival_gate"


def test_d124_a_rumour_of_the_rival_every_ten_days() -> None:
    sim = next_turn(sworn())
    assert apply_tool(sim, "advance_time", {"span": "days", "count": 10, "reason": "the road"}).accepted
    first = sim.state.rumours[-1]
    assert RIVAL.name in first and "Level 2" in first and "Veshra" in first
    assert f"Rumour: {first}" in ledger_lines(sim.events)
    sim = next_turn(sim)
    sim = _days(sim, 3)
    assert sim.state.rumours[-1] == first
    sim = _days(sim, 7)
    assert sim.state.rumours[-1] != first and sim.state.rival_rumours == 2


def test_d124_the_rival_cannot_be_fought_down_before_tier_two() -> None:
    sim = next_turn(sworn())
    foe = {"name": "Sorrel", "tier": 1, "threat": "standard", "person": True}
    refused = apply_tool(sim, "start_fight", {"foes": [foe], "reason": "a grudge"})
    assert not refused.accepted and "before Tier 2" in refused.reason
    sim.state.level = 11
    allowed = apply_tool(sim, "start_fight", {"foes": [foe], "reason": "a grudge"})
    assert allowed.accepted, allowed.reason


def test_d124_an_older_save_meets_the_rival_when_time_next_passes() -> None:
    old = [(t, p) for t, p in sworn().events if t not in ("rival_introduced", "rival_chosen")]
    old = [(t, p) for t, p in old if not (t == "npc_introduced" and p["id"] == RIVAL.id)]
    state = replay(old)
    assert state.rival_class is None and state.rival_god is None
    sim = Simulation(state, sworn().rng, sworn().rules, 5)
    assert apply_tool(sim, "advance_time", {"span": "hours", "count": 2, "reason": "a walk"}).accepted
    assert sim.state.rival_class is not None and sim.state.rival_god == "veshra"  # From the old hook's text.
    assert sim.state.npcs[-1].name == RIVAL.name
