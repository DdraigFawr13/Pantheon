"""MF.S6d (D-184): people written in advance. The real ones are kept from the owner, so everyone here is
made up and put into a copy of the game data; `test_mf_s6d_the_real_people_can_be_met` gives only a number."""

import copy
from typing import Any

import pytest

from pantheon.engine import companion, home, jobs, own_story, trust, weeks, written
from pantheon.engine.leftoff import left_off
from pantheon.engine.state import GameState, Hook, OwnStory
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.wayback import way_back
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import WrittenPerson
from tests.conftest import WORLD
from tests.engine.test_companion import VALUES, WOLF, now, types
from tests.engine.test_home import kept as housemate
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_trust import deed, next_day, who


def step_text(n: str, **more: Any) -> dict[str, Any]:
    return {"hook": f"Secret hook {n}.", "way": f"Secret way {n}.", **more}


def made_up(name: str, style: str, tier: int = 1, **ends: str) -> WrittenPerson:
    """`ends` is a_kept, a_failed, b_kept and b_failed."""
    last = {"a_kept": "stays", "a_failed": "goes", "b_kept": "goes", "b_failed": "dies", **ends}
    return WrittenPerson.model_validate(
        {
            "id": "_".join(name.lower().split()),
            "name": name,
            "role": "a mender of nets",
            "tier": tier,
            "style": style,
            "cares": "kept_words",
            "cannot_stand": "greed",
            "voice": "in a secret voice",
            "wants": "a secret thing",
            "word": f"People say {name.split()[0]} never sits still.",
            "steps": [
                step_text("one"),
                step_text("two"),
                step_text("three", branches={"a": "the secret left", "b": "the secret right"}),
            ],
            "after": {
                b: [
                    step_text(f"{b} four"),
                    step_text(f"{b} five", kept=last[f"{b}_kept"], failed=last[f"{b}_failed"]),
                ]
                for b in "ab"
            },
        }
    )


PLAIN = {"role": "xx", "tier": 0, "disposition": "neutral"}
ONE = made_up("Zefir Quoll", "shield")
THREE = (ONE, made_up("Ibbe Marl", "blade"), made_up("Oda Fenn", "mender"))


def begin(*people: WrittenPerson, at: int = 20) -> Simulation:
    """Wren in Cinder Ford, `at` turns into a game that holds these people."""
    sim = make(data=DATA.model_copy(update={"written_people": people or (ONE,)}))
    return wait(sim, at)


def wait(sim: Simulation, turns: int) -> Simulation:
    """`turns` quiet turns go by, and the last ends as play ends it."""
    after = turn(sim)
    after.turn = sim.turn + turns
    companion.settle(after)
    return after


def commit(sim: Simulation) -> Simulation:
    companion.settle(sim)
    return sim


def word(sim: Simulation) -> Hook | None:
    return next((h for h in sim.state.hooks if h.written and not h.resolved), None)


def met(*people: WrittenPerson) -> Simulation:
    """Zefir, or the first of `people`, met on the turn after word came."""
    sim = turn(begin(*people))
    call(sim, "introduce_npc", name=(people or (ONE,))[0].name, role="xx", tier=0, disposition="friendly")
    return commit(sim)


def step(sim: Simulation, name: str = "Zefir Quoll") -> Hook | None:
    return own_story.open_step(sim.state, who(sim, name))


def close(sim: Simulation, kept: bool = True, **more: Any) -> Simulation:
    sim, waiting = turn(sim), step(sim)
    assert waiting is not None
    call(sim, "resolve_hook", hook_id=waiting.id, reason="it is settled", kept=kept, **more)
    return commit(sim)


def trusted(sim: Simulation) -> Simulation:
    person = who(sim, "Zefir Quoll")
    sim.emit(
        "disposition_changed",
        {"id": person.id, "npc": person.name, "from": person.disposition, "to": "trusted"},
    )
    return sim


def along(sim: Simulation) -> Simulation:
    """Zefir trusts the character and joins, on the next turn."""
    sim = trusted(turn(sim))
    call(sim, "offer_companion", npc="Zefir Quoll", style="blade", **VALUES)
    companion.answer(sim, yes=True)
    return commit(sim)


def told(sim: Simulation) -> str:
    world = copy.copy(WORLD)
    world.data = sim.rules.data
    return due_material(sim.state, world, sim.turn)


def at_the_end(branch: str = "a", person: WrittenPerson = ONE) -> Simulation:
    """The last step has just opened on this branch."""
    sim = wait(along(close(met(person))), 15)
    sim = wait(close(sim), 15)
    sim = wait(close(sim, branch=branch), 15)
    return wait(close(sim), 15)


# J1: word comes.


def test_word_comes_by_turns() -> None:
    sim = begin(at=19)
    assert word(sim) is None
    sim = wait(sim, 1)
    heard = word(sim)
    assert heard is not None and heard.who == "Zefir Quoll"
    assert heard.shown.startswith("Zefir Quoll, a mender of nets, is in Cinder Ford. People say Zefir never")
    assert_replays(sim)


def test_word_waits_for_a_quiet_moment_in_a_town() -> None:
    sim = begin(at=19)
    sim.state.place = "rooks_road"
    sim = wait(sim, 5)
    assert jobs.town_of(sim.state, DATA) is None and word(sim) is None
    sim.state.place = "cinder_ford"
    sim.state.downed = True
    sim = wait(sim, 1)
    assert word(sim) is None
    sim.state.downed = False
    sim = turn(sim)
    call(sim, "start_fight", foes=[WOLF], reason="it comes")
    assert word(commit(sim)) is None


def test_word_never_comes_of_someone_too_far_above() -> None:
    low = begin(made_up("Zefir Quoll", "shield", tier=2))
    assert low.state.tier == 1 and word(low) is not None
    sim = make(data=DATA.model_copy(update={"written_people": (made_up("Zefir Quoll", "shield", tier=2),)}))
    sim.state.level = 0
    assert sim.state.tier == 0
    assert word(wait(sim, 30)) is None


def test_one_word_at_a_time() -> None:
    sim = begin(*THREE)
    first = word(sim)
    sim = wait(sim, 30)
    assert first is not None and word(sim) == first
    sim = turn(sim)
    call(sim, "introduce_npc", name=first.who, **PLAIN)
    sim = wait(commit(sim), 39)
    assert word(sim) is None
    sim = wait(sim, 1)
    second = word(sim)
    assert second is not None and second.who != first.who


def test_word_never_presses() -> None:
    sim = wait(begin(), 10)
    heard = word(sim)
    assert heard is not None and heard.due is None and heard.due_day is None and not heard.deadline_day
    back = way_back(sim.state, sim.rules.data)
    assert back is None or back.id != f"hook:{heard.id}"
    assert heard.id not in [h.id for h in weeks._open_threads(sim.state)]
    card = next(w for w in left_off(sim.state, sim.rules.data).waiting if w.who == "Zefir Quoll")
    assert card.after == "" and card.when == ""


def test_the_narrator_cannot_close_word() -> None:
    sim = turn(begin())
    heard = word(sim)
    assert heard is not None
    said = refused(sim, "resolve_hook", hook_id=heard.id, reason="over")
    assert "introduce_npc" in said and word(sim) == heard


def test_word_lapses_and_returns_last() -> None:
    sim, order = begin(*THREE), []
    for _ in range(4):
        heard = word(sim)
        assert heard is not None
        order.append(heard.written)
        assert word(wait(sim, 39)) is not None
        sim = wait(sim, 40)
        assert word(sim) is None and written.heard_only(sim.state, sim.state.hooks[heard.id - 1])
        sim = wait(sim, 40)
    assert len(set(order[:3])) == 3 and order[3] == order[0]
    assert_replays(sim)


def test_the_same_word_twice_in_one_day_is_not_refused() -> None:
    sim = wait(wait(begin(), 40), 40)
    assert sim.state.day == 0 and word(sim) is not None


# J2: they are met.


def test_meeting_uses_the_written_card() -> None:
    sim = met()
    person = who(sim, "Zefir Quoll")
    assert (person.role, person.tier, person.disposition) == ("a mender of nets", 1, "neutral")
    assert (person.cares, person.cannot_stand, person.written) == ("kept_words", "greed", "zefir_quoll")
    assert person.story == OwnStory(id="zefir_quoll") and word(sim) is None
    assert_replays(sim)


def test_part_of_the_name_is_enough_and_a_longer_one_is_someone_else() -> None:
    sim = turn(begin())
    call(sim, "introduce_npc", name="Quoll", **PLAIN)
    assert who(sim, "Zefir Quoll").written == "zefir_quoll"
    other = turn(begin())
    call(other, "introduce_npc", name="Zefir Brannock Quoll", **PLAIN)
    assert not who(other, "Zefir Brannock Quoll").written


def test_nothing_in_the_brief_before_word() -> None:
    before = begin(at=19)
    assert "Zefir" not in told(before) and "secret" not in told(before).lower()
    material = told(wait(before, 1))
    assert "in a secret voice" in material and "a secret thing" in material
    assert "introduce_npc with their name" in material and "Secret hook" not in material


def test_word_from_another_town_holds_no_voice() -> None:
    sim = begin()
    sim.state.place = "rooks_road"
    assert "They are in Cinder Ford" in told(sim) and "secret" not in told(sim)


def test_unmet_names_are_reserved() -> None:
    sim = turn(begin(at=10))
    said = [refused(sim, "introduce_npc", name=n, **PLAIN) for n in ("Zefir Quoll", "zefir")]
    foe = {"name": "Quoll", "tier": 1, "threat": "standard", "person": True}
    said.append(refused(sim, "start_fight", foes=[foe], reason="they quarrel"))
    assert all("is taken in this world; choose another name" in s for s in said)
    assert not any("mender" in s or "written" in s for s in said)
    away = turn(begin())
    away.state.place = "rooks_road"
    assert "taken in this world" in refused(away, "introduce_npc", name="Zefir Quoll", **PLAIN)
    sim = turn(met())
    call(sim, "start_fight", foes=[{**foe, "name": "Zefir Quoll"}], reason="they turn")  # Met: like anyone.


def test_a_taken_name_is_skipped() -> None:
    sim = begin(at=5)
    sim.state.npcs.append(
        who(met(), "Zefir Quoll").model_copy(update={"id": "z", "name": "Zefir", "written": ""})
    )
    assert word(wait(sim, 30)) is None
    named = begin(made_up("Wren Oxley", "shield"), at=30)
    assert named.state.name == "Wren" and word(named) is None
    call(turn(named), "introduce_npc", name="Wren Oxley", **PLAIN)  # Free for the narrator again.


def test_the_mark_shows_only_after_meeting() -> None:
    person = who(met(), "Zefir Quoll")
    assert written.person_rows(person) == [["Their story", "longer than most"]]
    assert written.person_rows(person.model_copy(update={"written": ""})) == []


# J3: they join, fight and part like anyone.


def test_written_person_follows_the_companion_rules() -> None:
    sim = turn(met())
    ask = {"npc": "Zefir Quoll", "style": "blade", "cares": "far_places", "cannot_stand": "lies"}
    assert "only someone Friendly or Trusted" in refused(sim, "offer_companion", **ask)
    trusted(sim)
    call(sim, "offer_companion", **ask)
    companion.answer(sim, yes=True)
    assert sim.state.companion is not None and sim.state.companion.style == "shield"  # Their card's own.
    assert who(sim, "Zefir Quoll").cares == "kept_words"
    sim = turn(commit(sim))
    call(sim, "start_fight", foes=[WOLF, WOLF], reason="they come")
    ally = now(sim).ally
    assert ally is not None and ally.name == "Zefir Quoll" and not ally.bond
    ally.hits_left = 0
    sim.emit("companion_hurt", {"npc": ally.npc, "name": ally.name, "until": 3})
    companion.fight_over(sim, "fled")
    held = sim.state.companion
    assert held is not None and held.search_until == 7
    waiting = step(sim)
    sim.state.fight = None
    assert waiting is not None
    assert "left behind" in refused(
        turn(sim), "resolve_hook", hook_id=waiting.id, reason="settled", kept=True
    )
    assert "own story, step" not in told(sim)


def test_a_written_person_leaves_at_wary() -> None:
    sim = turn(along(met()))
    person = who(sim, "Zefir Quoll")
    person.trust, person.disposition = -30, "wary"
    commit(sim)
    assert sim.state.companion is None and not person.gone
    assert step(sim) is None  # Their step closes with them, and nothing opens it while they are away.
    assert step(wait(sim, 30)) is None


# J4: their story.


def test_first_step_follows_the_meeting() -> None:
    sim = met()
    first = step(sim)
    assert first is not None and first.companion_step == 1 and first.turn == sim.turn
    assert "Zefir Quoll has something of their own to settle, the first part" in first.shown
    assert "Secret hook one." in told(sim) and "step 1 of 5" in told(sim)
    sim = close(sim)  # Before they join, and with nobody along.
    assert sim.state.companion is None
    story = who(sim, "Zefir Quoll").story
    assert story is not None and story.ended == [True]
    assert_replays(sim)


def test_first_step_lapses_and_reopens() -> None:
    sim = met()
    assert step(wait(sim, 39)) is not None
    sim = wait(sim, 40)
    assert step(sim) is None
    lapsed = next(h for h in sim.state.hooks if h.companion_step)
    assert own_story.unfinished(sim.state, lapsed)
    sim = wait(along(sim), 9)
    assert step(sim) is None
    sim = wait(sim, 1)
    again = step(sim)
    assert again is not None and again.companion_step == 1 and sim.state.day == 0
    assert step(wait(sim, 60)) == again  # Someone along does not lose it.


def test_later_steps_need_the_road() -> None:
    sim = close(met())
    assert step(wait(sim, 60)) is None
    sim = wait(along(sim), 15)
    second = step(sim)
    assert second is not None and second.companion_step == 2


def test_steps_pace_by_turns() -> None:
    sim = close(along(met()))
    assert step(wait(sim, 14)) is None
    second = step(wait(sim, 15))
    assert second is not None and second.companion_step == 2


def test_last_step_needs_trust() -> None:
    sim = wait(along(close(met())), 15)
    sim = wait(close(sim), 15)
    sim = close(wait(close(sim, branch="b"), 15))
    person = who(sim, "Zefir Quoll")
    person.trust, person.disposition = 40, "friendly"
    sim = wait(sim, 30)
    assert step(sim) is None
    person = who(sim, "Zefir Quoll")
    person.trust, person.disposition = 70, "trusted"
    last = step(wait(sim, 1))
    assert last is not None and last.companion_step == 5


def test_a_step_ended_well_warms() -> None:
    sim = turn(met())
    deed(sim, "help", "You mended the net", "Zefir Quoll")
    assert who(sim, "Zefir Quoll").trust == 10
    sim = close(sim)
    person = who(sim, "Zefir Quoll")
    assert sim.state.day == 0 and person.trust == 20 and person.disposition == "friendly"
    assert person.deeds[-1].text == "You stood by Zefir Quoll the first time their own trouble came up."
    kinder = turn(met())
    waiting = step(kinder)
    assert waiting is not None
    call(kinder, "resolve_hook", hook_id=waiting.id, reason="settled", kept=True)
    kinder = turn(commit(kinder))
    deed(kinder, "help", "You mended the net", "Zefir Quoll")
    assert who(kinder, "Zefir Quoll").trust == 20  # The day's own warming is still to be had.
    assert_replays(kinder)


def test_it_never_adds_to_a_deed_of_that_turn() -> None:
    sim = turn(met())
    waiting = step(sim)
    assert waiting is not None
    call(sim, "resolve_hook", hook_id=waiting.id, reason="settled", kept=True)
    deed(sim, "kindness", "You sat with them", "Zefir Quoll")
    commit(sim)
    assert who(sim, "Zefir Quoll").trust == 5 and types(sim).count("deed_remembered") == 1


def test_a_step_ended_badly_is_a_slight() -> None:
    sim = close(met(), kept=False)
    person = who(sim, "Zefir Quoll")
    assert person.trust == -5 and person.deeds[-1].text.startswith("You let Zefir Quoll down")


def test_turning_needs_a_branch() -> None:
    sim = wait(along(close(met())), 15)
    waiting = step(sim)
    assert waiting is not None
    args = {"reason": "settled", "kept": True}
    assert "has no branch" in refused(turn(sim), "resolve_hook", hook_id=waiting.id, branch="a", **args)
    sim = turn(wait(close(sim), 15))
    waiting = step(sim)
    assert waiting is not None and waiting.companion_step == 3
    assert "a if the secret left; b if the secret right" in told(sim)
    assert "say with branch" in refused(sim, "resolve_hook", hook_id=waiting.id, **args)
    assert not waiting.resolved and "hook_closed" not in types(sim)


@pytest.mark.parametrize("kept", [True, False])
def test_the_branch_decides_the_rest(kept: bool) -> None:
    sim = wait(along(close(met())), 15)
    sim = wait(close(sim), 15)
    sim = close(sim, kept=kept, branch="b")
    trusted(sim)
    sim = wait(sim, 15)
    material = told(sim)
    assert "Secret hook b four." in material and "Secret hook a four." not in material
    assert "The choice: the secret right" in material
    person = who(sim, "Zefir Quoll")
    assert person.story is not None and person.story.branch == "b" and not person.story.bond


def test_the_player_is_warned_before_a_loss() -> None:
    sim = at_the_end()
    last = step(sim)
    assert last is not None and last.companion_step == 5
    assert "may be final: Zefir Quoll could be gone for good" in last.shown
    assert any("may be final" in line for line in ledger_lines(sim.events))
    assert "The game has told the player this may be final" in told(sim)
    said = refused(sim, "resolve_hook", hook_id=last.id, reason="over", kept=False)
    assert "registered this turn" in said  # So the player has read it before anything is settled.
    safe = made_up("Zefir Quoll", "shield", a_failed="stays")
    calm = step(at_the_end(person=safe))
    assert calm is not None and "final" not in calm.shown


@pytest.mark.parametrize(
    ("branch", "kept", "ending"),
    [("a", True, "stays"), ("a", False, "goes"), ("b", True, "goes"), ("b", False, "dies")],
)
def test_endings(branch: str, kept: bool, ending: str) -> None:
    sim = close(at_the_end(branch), kept=kept)
    person = who(sim, "Zefir Quoll")
    assert person.story is not None and person.story.ending == ending
    assert person.story.bond is (ending == "stays")
    assert (sim.state.companion is None) is (ending != "stays") and person.gone is (ending != "stays")
    assert person.fate == ("" if ending == "stays" else ending)
    lines = "\n".join(ledger_lines(sim.events))
    assert ("share a bond" in lines) is (ending == "stays")
    if ending != "stays":
        parted = next(p for t, p in sim.events if t == "companion_parted")
        assert parted["reason"] == ending and "is gone from your side" in lines
    assert not any(p["size"] < 0 for t, p in sim.events if t == "deed_remembered")  # No slight on top.
    assert step(wait(sim, 60)) is None
    assert_replays(sim)


def test_staying_after_a_bad_end_gives_no_bond_and_a_slight() -> None:
    sim = close(at_the_end(person=made_up("Zefir Quoll", "shield", a_failed="stays")), kept=False)
    person = who(sim, "Zefir Quoll")
    assert person.story is not None and not person.story.bond and sim.state.companion is not None
    assert person.deeds[-1].text.startswith("You let Zefir Quoll down at the end")


def test_goes_is_final() -> None:
    sim = turn(close(at_the_end("b")))
    said = refused(sim, "offer_companion", npc="Zefir Quoll", style="shield")
    assert "gone their own way for good" in said and "Gone their own way" in told(sim)


def test_dies_stays_in_the_people_list() -> None:
    sim = turn(at_the_end("b"))
    before, waiting = len(who(sim, "Zefir Quoll").deeds), step(sim)
    assert waiting is not None
    call(sim, "resolve_hook", hook_id=waiting.id, reason="it ends", kept=False)
    call(sim, "start_fight", foes=[WOLF], reason="those who did it")
    assert now(sim).ally is None  # Nobody dead fights in the same turn.
    commit(sim)
    person = who(sim, "Zefir Quoll")
    assert person.fate == "dies" and len(person.deeds) == before > 0
    wept = {"kind": "help", "deed": "You wept", "how": "saw"}
    assert "is dead" in refused(sim, "remember_deed", npc="Zefir Quoll", **wept)
    assert trust.visitor(sim.state) is None and " Dead." in trust.person_line(person)


def test_nobody_visits_while_their_own_story_waits() -> None:
    sim = close(met())
    person = who(sim, "Zefir Quoll")
    person.trust, person.disposition = 50, "friendly"
    sim = next_day(sim)
    assert trust.visitor(sim.state) is not None
    sim.state.hooks.append(
        Hook(id=99, turn=1, description="x", due_condition="x", who=person.name, companion_step=2)
    )
    assert trust.visitor(sim.state) is None


def test_a_housemate_who_goes_leaves_the_home() -> None:
    sim = housemate("workshop", word="trusted")
    person = who(sim)
    assert sim.state.home is not None and sim.state.home.housemates
    person.gone, person.story = True, OwnStory(id="x", ended=[True] * 5, branch="b", ending="goes")
    home.settle(sim)
    assert not sim.state.home.housemates
    assert [p["reason"] for t, p in sim.events if t == "housemate_left"] == ["goes"]
    assert "for good" in ledger_lines(sim.events)[-1]


# J6: nothing leaks, and old saves load.


def test_written_text_never_on_the_page() -> None:
    sim, hidden = at_the_end("b"), "Secret hook b five."
    assert hidden in told(sim) and "in a secret voice" in told(sim)
    history = [*sim.history, *sim.events]  # type: ignore[attr-defined]
    shown = "\n".join([*ledger_lines(history), sim.state.model_dump_json(), str(history)])
    shown += str(left_off(sim.state, sim.rules.data)) + str(
        companion.person_card(sim.state, sim.rules.data, who(sim, "Zefir Quoll"))
    )
    assert "Zefir Quoll" in shown and "secret" not in shown.lower()


def test_an_unmet_person_is_nowhere_before_word() -> None:
    sim = begin(*THREE, at=19)
    history = [*sim.history, *sim.events]  # type: ignore[attr-defined]
    shown = sim.state.model_dump_json() + str(history) + told(sim)
    names = [part for p in THREE for part in (*p.name.split(), p.id)]
    assert not [n for n in names if n in shown]


def test_old_payloads_have_no_written_people() -> None:
    sim = along(met())
    held = sim.state.companion
    assert held is not None
    held.since_turn = None  # As in a save from before stories counted turns.
    sim = wait(sim, 100)
    assert (
        sim.state.companion is not None
        and sim.state.companion.since_turn == sim.turn
        and ("companion_clock_set", {"turn": sim.turn}) in sim.events
    )
    state = GameState().model_dump(mode="json")
    del state["written_heard"], state["word_closed_turn"]
    assert GameState.model_validate(state) == GameState()


def test_a_person_canon_no_longer_holds_stops_quietly() -> None:
    sim = met()
    sim.rules = make().rules
    assert "own story, step" not in told(sim) and step(close(wait(along(sim), 40))) is None


def _can_be_met(person: WrittenPerson) -> bool:
    try:
        sim = turn(begin(person, at=60))
        return bool(written.card_for(sim.state, sim.rules.data, person.name))
    except Exception:  # Its message could hold their name.
        return False


def test_mf_s6d_the_real_people_can_be_met() -> None:
    """Every real person by the same road; a failure gives the place in the list and nothing more."""
    missed = [n for n, person in enumerate(DATA.written_people, 1) if not _can_be_met(person)]
    assert len(DATA.written_people) >= 4 and missed == []


def test_word_is_not_told_as_someone_to_introduce_wherever_the_character_is() -> None:
    sim = begin()
    sim.state.place = "rooks_road"
    assert "when they next appear" not in told(sim)


def test_open_threads_of_someone_gone_for_good_close() -> None:
    sim = turn(at_the_end("b"))
    call(
        sim,
        "register_hook",
        description="The net",
        known="Mend the net",
        due_condition="later",
        source_choice="You gave your word",
        who="Zefir Quoll",
        wants="their net mended",
        promise="mend the net",
        days=3,
    )
    sim = close(sim, kept=False)
    assert not [h for h in sim.state.hooks if h.who == "Zefir Quoll" and not h.resolved]
    assert_replays(sim)


def test_only_the_word_that_led_to_them_counts_as_settled() -> None:
    sim = turn(wait(wait(begin(), 40), 40))
    call(sim, "introduce_npc", name="Zefir Quoll", **PLAIN)
    heard = [written.heard_only(sim.state, h) for h in sim.state.hooks if h.written]
    assert heard == [True, False]


def test_word_waits_while_an_oath_is_offered() -> None:
    sim = begin(at=10)
    sim.state.offered_on = {"any": 0}
    assert word(wait(sim, 30)) is None


def test_a_refused_name_records_nothing() -> None:
    sim = turn(begin(at=10))
    with pytest.raises(Rejected):
        written.card_for(sim.state, sim.rules.data, "Zefir Quoll")
    assert sim.events == []
