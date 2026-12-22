"""MF.S6b (D-170): what a companion cares about, and a story of their own, both decided by the engine. The
stories are kept from the owner, so no test names one."""

import pytest

from pantheon.engine import companion, home, own_story
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.leftoff import left_off
from pantheon.engine.state import TRUST_FLOORS, GameState, Hook, OwnStory
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import CompanionStory
from tests.conftest import WORLD
from tests.engine.test_companion import VALUES, WOLF, battle, joined, now, rig, someone, types
from tests.engine.test_home import kept as housemate
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, refused, turn
from tests.engine.test_trust import deed, who

RULES = DATA.companions
assert RULES is not None


def turns(sim: Simulation, count: int) -> Simulation:
    """`count` quiet turns go by on one date, and the last ends as play ends it (MF.S6d counts turns)."""
    after = turn(sim)
    after.turn = sim.turn + count
    companion.settle(after)
    return after


def step(sim: Simulation) -> Hook | None:
    return own_story.open_step(sim.state, who(sim))


def close(sim: Simulation, kept: bool) -> Simulation:
    """The next turn, in which the open step ends."""
    sim, waiting = turn(sim), step(sim)
    assert waiting is not None
    call(sim, "resolve_hook", hook_id=waiting.id, reason="it is settled", kept=kept)
    companion.settle(sim)
    return sim


def tale(sim: Simulation) -> CompanionStory:
    held = who(sim).story
    assert held is not None
    return next(s for s in DATA.companion_stories if s.id == held.id)


def fresh(sim: Simulation) -> None:
    """Room to move both ways, and no warmth counted today yet."""
    who(sim).trust, who(sim).warm_day = 40, None


def finished(*ended: bool) -> Simulation:
    sim = joined()
    who(sim).trust = 100  # Bad ends cost trust, and the last step needs it.
    sim = turns(sim, 9)
    for n, kept in enumerate(ended):
        sim = close(sim if n == 0 else turns(sim, 15), kept)
    return sim


# J5: opinions.


@pytest.mark.parametrize(
    ("kind", "touches", "size"),
    [
        ("help", "cares", 15),
        ("kindness", "cares", 10),
        ("slight", "cannot_stand", -10),
        ("harm", "cannot_stand", -15),
        ("betrayal", "cannot_stand", -35),
        ("help", None, 10),
    ],
)
def test_mf_s6_value_makes_a_deed_count_more(kind: str, touches: str | None, size: int) -> None:
    sim = joined()
    fresh(sim)
    args = {"touches": touches} if touches else {}
    call(sim, "remember_deed", npc="Tam", kind=kind, deed="You did as you did", how="saw", **args)
    assert who(sim).trust == 40 + size
    assert ("touches" in sim.events[-1][1]) is bool(touches)


def test_mf_s6_a_day_still_warms_by_its_largest_deed() -> None:
    sim = joined()
    fresh(sim)
    deed(sim, "help", "You hauled the load for them")
    sim = turn(sim)
    call(sim, "remember_deed", npc="Tam", kind="help", deed="You fed them", how="saw", touches="cares")
    assert who(sim).trust == 55  # 10, then only the 5 more that the larger deed is worth.


def test_mf_s6_value_mismatch_is_refused() -> None:
    sim = joined()
    call(sim, "introduce_npc", name="Osk", role="cook", tier=1, disposition="neutral")
    told = {"deed": "You did as you did", "how": "saw"}
    for kind, touches in (("harm", "cares"), ("help", "cannot_stand")):
        said = refused(sim, "remember_deed", npc="Tam", kind=kind, touches=touches, **told)
        assert "leave touches out" in said
    assert "only for the companion" in refused(
        sim, "remember_deed", npc="Osk", kind="help", touches="cares", **told
    )
    assert not who(sim).deeds and "deed_remembered" not in types(sim)


def test_mf_s6_values_are_named_once_and_stay_theirs() -> None:
    sim = someone("trusted")
    assert "cares and cannot_stand" in refused(sim, "offer_companion", npc="Tam", style="blade")
    sim = joined()
    assert (who(sim).cares, who(sim).cannot_stand) == ("the_weak", "lies")
    companion.part(sim)
    sim = turn(sim)
    call(sim, "offer_companion", npc="Tam", style="blade", cares="far_places", cannot_stand="greed")
    assert (who(sim).cares, who(sim).cannot_stand) == ("the_weak", "lies")
    assert_replays(sim)


def test_mf_s6_a_companion_from_before_values_gets_them_once() -> None:
    sim = joined()
    who(sim).cares = who(sim).cannot_stand = ""
    assert "call offer_companion for them once" in due_material(sim.state, WORLD)
    turns(sim, 40)  # No values, no story: nothing to fit it to.
    assert who(sim).story is None
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    assert who(sim).cares == "the_weak" and sim.state.companion_offer is None
    assert "one companion" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)


def test_mf_s6_the_player_sees_what_they_care_about_and_why_a_deed_counted() -> None:
    sim = joined()
    card = companion.person_card(sim.state, DATA, who(sim))
    assert card is not None and card[2:] == [
        ["Cares about", "people who can't protect themselves"],
        ["Can't stand", "being lied to"],
    ]
    call(
        sim,
        "remember_deed",
        npc="Tam",
        kind="slight",
        deed="You lied to them",
        how="saw",
        touches="cannot_stand",
    )
    assert "They cannot stand being lied to." in ledger_lines(sim.events)[-1]
    assert who(sim).deeds[-1].touches == "being lied to"
    assert "cares about people who can't protect themselves" in due_material(sim.state, WORLD)


# J6: their story.


def test_mf_s6_story_deals_and_paces() -> None:
    sim = turns(joined(), 8)
    assert who(sim).story is None and step(sim) is None
    sim = turns(sim, 1)
    first = step(sim)
    assert first is not None and first.companion_step == 1
    told = tale(sim)
    assert "blade" in told.styles and {"the_weak", "lies"} & set(told.values)
    assert "registered this turn" in refused(
        sim, "resolve_hook", hook_id=first.id, reason="settled", kept=True
    )
    sim = close(sim, True)
    assert step(sim) is None
    sim = turns(sim, 14)
    assert step(sim) is None
    sim = turns(sim, 1)
    second = step(sim)
    assert second is not None and second.companion_step == 2 and tale(sim) == told
    sim = turns(sim, 60)
    assert step(sim) == second  # One step at a time.
    assert_replays(sim)


def test_two_steps_on_one_day() -> None:
    """A turn is minutes, so two steps can open on one date, and the same thread text twice is refused."""
    sim = turns(joined(), 9)
    first = step(sim)
    sim = turns(close(sim, True), 15)
    second = step(sim)
    assert sim.state.day == 0 and first is not None and second is not None
    assert "the first part" in first.shown and "the second part" in second.shown
    companion.part(sim)  # And the same part twice, when they leave and come back.
    sim = turn(sim)
    call(sim, "offer_companion", npc="Tam", style="blade")
    companion.answer(sim, yes=True)
    companion.settle(sim)
    again = step(turns(sim, 10))
    assert again is not None and again.companion_step == 2 and again.shown != second.shown


def test_mf_s6_third_step_needs_trust() -> None:
    sim = finished(True, True)
    who(sim).trust, who(sim).disposition = 40, "friendly"
    sim = turns(sim, 30)
    assert step(sim) is None
    who(sim).trust, who(sim).disposition = 80, "trusted"
    sim = turns(sim, 1)
    third = step(sim)
    assert third is not None and third.companion_step == 3


def test_mf_s6_a_bad_end_is_a_slight_and_the_story_goes_on() -> None:
    sim = turns(joined(), 9)
    before, waiting = who(sim).trust, step(sim)
    assert waiting is not None
    assert "say with kept" in refused(turn(sim), "resolve_hook", hook_id=waiting.id, reason="settled")
    sim = close(sim, False)
    assert who(sim).trust == before - 5 and who(sim).deeds[-1].text.startswith("You let Tam down")
    sim = turns(sim, 15)
    later = step(sim)
    assert later is not None and later.companion_step == 2
    held = who(sim).trust
    sim = turn(sim)
    deed(sim, "harm", "You laughed at what they told you")
    call(sim, "resolve_hook", hook_id=later.id, reason="settled", kept=False)
    companion.settle(sim)
    assert who(sim).trust == held - 10  # The narrator's own cold deed stands for it; never both.


def test_mf_s6_a_cold_deed_after_a_bad_end_replaces_the_slight() -> None:
    sim = turn(turns(joined(), 9))
    before, waiting = who(sim).trust, step(sim)
    assert waiting is not None
    call(sim, "resolve_hook", hook_id=waiting.id, reason="settled", kept=False)
    deed(sim, "harm", "You laughed at what they told you")
    companion.settle(sim)
    assert who(sim).trust == before - 10 and types(sim).count("deed_remembered") == 1


def test_mf_s6_touches_waits_while_they_are_left_behind() -> None:
    sim = joined()
    held = sim.state.companion
    assert held is not None
    held.search_until = sim.state.day + 7
    told = {"npc": "Tam", "kind": "help", "deed": "You sent word to their kin", "how": "told"}
    assert "while they are with the character" in refused(sim, "remember_deed", touches="cares", **told)


def test_mf_s6_no_step_closes_in_a_fight_or_while_they_are_left_behind() -> None:
    sim = turn(turns(joined(), 9))
    waiting, held = step(sim), sim.state.companion
    assert waiting is not None and held is not None
    args = {"hook_id": waiting.id, "reason": "settled", "kept": True}
    held.search_until = sim.state.day + 7
    assert "left behind" in refused(sim, "resolve_hook", **args)
    held.search_until = None
    call(sim, "start_fight", foes=[WOLF], reason="it comes")
    assert "in the middle of a fight" in refused(sim, "resolve_hook", **args)
    assert not waiting.resolved and "hook_closed" not in types(sim)


def test_mf_s6_parting_closes_the_step_and_coming_back_opens_it_again() -> None:
    sim = turn(turns(joined(), 9))
    told = tale(sim)
    companion.part(sim)
    assert step(sim) is None
    left = next(h for h in sim.state.hooks if h.companion_step)
    assert left.resolved and own_story.unfinished(sim.state, left)  # The Chronicle does not call it settled.
    sim = turn(sim)
    call(sim, "offer_companion", npc="Tam", style="blade")
    companion.answer(sim, yes=True)
    sim = turns(sim, 9)
    assert step(sim) is None
    sim = turns(sim, 1)
    again = step(sim)
    assert again is not None and again.companion_step == 1 and tale(sim) == told
    assert_replays(sim)


def test_mf_s6_no_story_is_dealt_twice_in_a_run() -> None:
    sim = joined()
    others = [s.id for s in DATA.companion_stories if "blade" in s.styles][1:]
    for n, story in enumerate(others):
        met = who(sim).model_copy(update={"id": f"n{n}", "name": f"N{n}", "story": OwnStory(id=story)})
        sim.state.npcs.append(met)
    left = turns(sim, 9)
    assert who(left).story is not None and tale(left).id not in others
    sim.state.npcs[-1].story = OwnStory(id=next(s.id for s in DATA.companion_stories if s.id not in others))
    used = {n.story.id for n in sim.state.npcs if n.story}
    for n, story in enumerate(s.id for s in DATA.companion_stories if s.id not in used):
        met = who(sim).model_copy(update={"id": f"m{n}", "name": f"M{n}", "story": OwnStory(id=story)})
        sim.state.npcs.append(met)
    dry = turns(sim, 9)
    assert who(dry).story is None and step(dry) is None


def test_mf_s6_a_story_canon_no_longer_holds_stops_quietly() -> None:
    sim = turns(joined(), 9)
    held = who(sim).story
    assert held is not None
    held.id = "gone"
    assert "own story, step" not in due_material(sim.state, WORLD)
    sim = turns(close(sim, True), 30)
    assert step(sim) is None


def test_mf_s6_story_text_never_on_the_page() -> None:
    """The narrator reads the open step alone; the page, the Ledger and the save hold none of its words."""
    sim = turn(finished(True))
    sim = turns(sim, 15)
    told, material = tale(sim), due_material(sim.state, WORLD)
    first, second, third = [(s.hook.format(name="Tam"), s.way.format(name="Tam")) for s in told.steps]
    reads = [t in material for t in (*second, f"(ended well): {first[0]}", *third)]
    assert reads == [True] * 3 + [False] * 2  # Booleans, so a failure prints no story.
    said = "\n".join(ledger_lines([*sim.history, *sim.events]))  # type: ignore[attr-defined]
    assert "Tam has something of their own to settle" in said and "You stood by Tam" in said
    waiting = left_off(sim.state, DATA).waiting
    assert ("Tam", "Has something of their own on their mind.") in [(w.who, w.why) for w in waiting]
    shown = "\n".join([said, sim.state.model_dump_json(), str(sim.events), str(sim.history)])  # type: ignore[attr-defined]
    leaked = [
        story.id
        for story in DATA.companion_stories
        for part in story.steps
        for text in (part.hook, part.way)
        if text.format(name="Tam") in shown
    ]
    assert leaked == []


# The bond.


def bonded(*ended: bool) -> Simulation:
    sim = turn(finished(*ended))
    call(sim, "start_fight", foes=[WOLF, WOLF], reason="they come")
    rig(sim, 100)  # Every roll of theirs misses.
    return sim


def companion_hits(sim: Simulation) -> int:
    return sum(t == "foe_hit" and p.get("source") == companion.SOURCE for t, p in sim.events)


def test_mf_s6_bond_once_a_fight() -> None:
    sim = bonded(True, True, True)
    told = resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert companion_hits(sim) == 1 and "looked sure to miss" in told["summary"]
    assert "Your bond with Tam turns a miss into a hit" in ledger_lines(sim.events)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert companion_hits(sim) == 1 and types(sim).count("companion_bond") == 1
    card = companion.person_card(sim.state, DATA, who(sim))
    assert card is not None and card[-1][0] == "Bond"


def test_mf_s6_a_hit_or_staying_back_keeps_the_bond() -> None:
    sim = bonded(True, True, True)
    rig(sim, 1)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    companion.order(sim, "back")
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    ally = now(sim).ally
    assert ally is not None and ally.bond and "companion_bond" not in types(sim)


@pytest.mark.parametrize("ended", [(True, True), (True, True, False)])
def test_mf_s6_no_bond_before_the_end_or_after_a_bad_one(ended: tuple[bool, ...]) -> None:
    sim = bonded(*ended)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    ally = now(sim).ally
    assert ally is not None and not ally.bond and not companion_hits(sim)


def test_mf_s6_only_the_last_step_counts_for_the_bond() -> None:
    story = who(finished(False, False, True)).story
    assert story is not None and story.bond


# J8: older saves.


def test_mf_s6_payloads_from_before_values_still_load() -> None:
    sim = someone("trusted")
    person = who(sim)
    old = {"npc": person.id, "name": "Tam", "style": "blade", "label": "a blade"}
    sim.emit("companion_offered", {**old, "turn": 1})
    sim.emit("companion_joined", {**old, "since_day": 0})
    assert (person.cares, person.story) == ("", None)
    state = sim.state.model_dump(mode="json")
    for npc in state["npcs"]:
        del npc["cares"], npc["cannot_stand"], npc["story"]
    for hook in state["hooks"]:
        del hook["companion_step"]
    assert GameState.model_validate(state) == sim.state
    plain = battle("blade")
    started = next(p for t, p in plain.events if t == "fight_started")
    assert "bond" not in started["ally"]


# The companion who also lives in the character's home (MF.S8, D-176).


def test_mf_s6_letting_a_companion_down_can_cost_the_housemate_too() -> None:
    """Both read the one trust, and the companion settles first, so they leave both in the same turn."""
    sim = housemate("workshop", word="trusted")
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    companion.answer(sim, yes=True)
    sim = turns(turn(sim), 9)
    home.settle(sim)
    assert step(sim) is not None and sim.state.home is not None and sim.state.home.housemates
    who(sim).trust = TRUST_FLOORS["neutral"]
    sim = close(sim, kept=False)
    home.settle(sim)
    reasons = {t: p["reason"] for t, p in sim.events if t in ("companion_parted", "housemate_left")}
    assert reasons == {"companion_parted": "trust", "housemate_left": "trust"}
    assert sim.state.home is not None and not sim.state.home.housemates


def test_mf_s6_a_step_of_their_story_never_harms_the_home() -> None:
    sim = housemate("workshop", word="trusted")
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    companion.answer(sim, yes=True)
    sim = turn(turns(turn(sim), 9))
    waiting = step(sim)
    assert waiting is not None
    said = refused(sim, "resolve_hook", hook_id=waiting.id, reason="it broke", kept=False, home_harmed=True)
    assert "only trouble" in said and step(sim) is not None and "companion_step_closed" not in types(sim)
