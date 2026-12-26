"""MF.S5 (D-167): what people remember and how far they trust the character. The numbers come from the owner's
form `questions-people-1`: two real helps make a Neutral person Friendly and about four more Trusted, a
kindness counts half, one betrayal undoes three helps, one deed's warmth a day, and the odds when asking."""

from typing import Any

import pytest

from pantheon.engine.preview import chance
from pantheon.engine.state import GameState, Npc
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

ASK = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "asks": "Tam"}


def meet(disposition: str = "neutral", name: str = "Tam", **extra: Any) -> Simulation:
    sim = make()
    call(sim, "introduce_npc", name=name, role="rifter", tier=1, disposition=disposition, **extra)
    return turn(sim)


def who(sim: Simulation, name: str = "Tam") -> Npc:
    return next(n for n in sim.state.npcs if n.name == name)


def deed(sim: Simulation, kind: str, text: str, name: str = "Tam") -> dict[str, Any]:
    return call(sim, "remember_deed", npc=name, kind=kind, deed=text, how="saw")


def next_day(sim: Simulation, days: int = 1) -> Simulation:
    after = turn(sim)
    call(after, "advance_time", span="days", count=days, reason="time passes")
    return after


def helped(sim: Simulation, times: int, word: str = "hauled load") -> Simulation:
    for n in range(times):
        deed(sim, "help", f"You {word} {'again ' * n}for them")
        sim = next_day(sim)
    return sim


def test_mf_s5_two_helps_make_a_friend_and_four_more_earn_trust() -> None:
    sim = meet()
    seen = []
    for _ in range(6):
        sim = helped(sim, 1, f"hauled load {'more ' * len(seen)}")
        seen.append(who(sim).disposition)
    assert seen == ["neutral", "friendly", "friendly", "friendly", "friendly", "trusted"]
    assert_replays(sim)


def test_mf_s5_a_kindness_is_half_a_help_and_harm_moves_them_down() -> None:
    sim = meet()
    deed(sim, "kindness", "You shared your bread")
    assert who(sim).trust == 5
    sim = turn(sim)
    for kind, text in (("slight", "You mocked their coat"), ("harm", "You lied about the rope")):
        deed(sim, kind, text)
        sim = turn(sim)
    assert who(sim).trust == -10  # Harm counts every time, on the same day too.
    deed(sim, "harm", "You sold their boat")
    assert who(sim).disposition == "wary"
    assert_replays(sim)


def test_mf_s5_one_day_warms_by_its_largest_deed_only() -> None:
    sim = meet()
    deed(sim, "kindness", "You shared your bread")
    sim = turn(sim)
    deed(sim, "help", "You pulled them from the river")
    assert who(sim).trust == 10
    sim = turn(sim)
    deed(sim, "help", "You found their brother")
    assert who(sim).trust == 10 and len(who(sim).deeds) == 3  # Remembered all the same.
    assert ledger_lines(sim.events) == [
        "Tam will remember: you found their brother. They have already warmed to you today; another day "
        "counts again."
    ]
    sim = next_day(sim)
    deed(sim, "help", "You paid their debt")
    assert who(sim).trust == 20
    assert ledger_lines(sim.events)[-1] == "Tam thinks better of you: you paid their debt. Now Friendly."


def test_mf_s5_a_betrayal_undoes_three_helps_and_bars_trust_until_made_right() -> None:
    sim = helped(meet(), 7)
    assert who(sim).trust == 70
    deed(sim, "betrayal", "You sold them to the toll-men")
    assert who(sim).trust == 40 and who(sim).betrayed
    assert "thinks worse of you" in ledger_lines(sim.events)[-1]
    sim = helped(next_day(sim), 5, "worked it off")
    assert who(sim).trust == 59 and who(sim).disposition == "friendly"
    deed(sim, "amends", "You bought back their freedom")
    assert who(sim).disposition == "trusted" and not who(sim).betrayed
    assert "right" in refused(
        turn(sim), "remember_deed", npc="Tam", kind="amends", deed="You tried again", how="saw"
    )
    assert_replays(sim)


@pytest.mark.parametrize(
    ("args", "reason"),
    [
        ({"npc": "Nobody"}, "introduce_npc them first"),
        ({"deed": "Tam was helped by the hero"}, "starting with You"),
        ({"deed": "You gave them 20 silver"}, "no digits"),
        ({"deed": "You " + "very " * 30 + "kindly helped"}, "at most 25 words"),
    ],
)
def test_mf_s5_a_deed_is_told_to_the_player_about_a_known_person(args: dict[str, Any], reason: str) -> None:
    base = {"npc": "Tam", "kind": "help", "deed": "You mended the roof", "how": "saw"}
    assert reason in refused(meet(), "remember_deed", **{**base, **args})


def test_mf_s5_the_same_deed_never_counts_twice() -> None:
    sim = meet()
    deed(sim, "help", "You mended the roof")
    again = {"npc": "Tam", "kind": "help", "how": "told"}
    assert "this turn" in refused(sim, "remember_deed", **again, deed="You fixed the door")
    assert "already remembers" in refused(
        next_day(sim), "remember_deed", **again, deed="you mended the roof".replace("y", "Y", 1)
    )


def test_mf_s5_standing_with_a_person_goes_through_deeds() -> None:
    args = {"entity": "tam", "kind": "grave", "direction": "+", "witness": "npc:Tam", "reason": "x"}
    assert "remember_deed" in refused(meet(), "adjust_standing", **args)


# Saves from before D-167, and people who already have a past with the character.


def test_mf_s5_an_old_save_keeps_its_words_and_starts_from_them() -> None:
    old = {"id": "tam", "name": "Tam", "role": "rifter", "tier": 1, "turn": 3}
    trusts = {}
    for word in ("hostile", "wary", "neutral", "friendly"):
        state = GameState.model_validate({"npcs": [{**old, "disposition": word}]})  # A snapshot.
        trusts[word] = state.npcs[0].trust
        assert Npc(**old, disposition=word) == state.npcs[0]  # An event.
    assert trusts == {"hostile": -70, "wary": -30, "neutral": 0, "friendly": 30}
    sim = meet("wary")
    sim.emit("disposition_changed", {"npc": "Tam", "id": "tam", "from": "wary", "to": "neutral"})
    assert who(sim).disposition == "neutral" and who(sim).trust == -19
    assert_replays(sim)


def test_mf_s5_someone_met_late_arrives_with_the_deed_that_explains_them() -> None:
    sim = meet("friendly", why="You carried Tam up")
    assert [(d.text, d.up) for d in who(sim).deeds] == [("You carried Tam up.", True)]
    assert who(sim).trust == 30
    assert who(meet("neutral", why="You nodded once")).deeds == []
    assert_replays(sim)


# The odds when the character asks someone for something.


@pytest.mark.parametrize(
    ("word", "amount"), [("hostile", -10), ("wary", -5), ("neutral", 0), ("friendly", 5), ("trusted", 10)]
)
def test_mf_s5_how_they_see_you_changes_the_odds_of_asking(word: str, amount: int) -> None:
    sim = meet()
    who(sim).disposition = word
    plain = check_preview(sim.state, DATA, {**ASK, "asks": None}).chance
    asked = check_preview(sim.state, DATA, ASK).chance
    assert plain is not None and asked == plain + amount
    assert chance(sim.state, DATA, ASK)
    call(sim, "request_check", **ASK)
    rolled = next(p for name, p in sim.events if name == "check_resolved")
    assert rolled["chance"] == asked  # The preview is the roll (GAME-02).
    assert rolled.get("bonuses", []) == ([[f"Tam is {word}", amount]] if amount else [])


def test_mf_s5_asking_a_stranger_is_refused() -> None:
    assert "introduce_npc them first" in refused(make(), "request_check", **ASK)


# Promises.

PROMISE = {
    "description": "Tam lent a rope.",
    "due_condition": "soon",
    "who": "tam",
    "wants": "Wants the rope back.",
    "promise": "bring back the rope",
}


@pytest.mark.parametrize(
    ("kept", "trust", "end"), [(True, 10, "and kept your word"), (False, -10, "and did not")]
)
def test_mf_s5_keeping_or_breaking_your_word_is_remembered(kept: bool, trust: int, end: str) -> None:
    sim = meet()
    hook_id = call(sim, "register_hook", **PROMISE)["hook_id"]
    sim = turn(sim)
    assert "kept" in refused(sim, "resolve_hook", hook_id=hook_id, reason="it came up")
    call(sim, "resolve_hook", hook_id=hook_id, reason="it came up", kept=kept)
    assert who(sim).trust == trust
    assert who(sim).deeds[-1].text == f"You promised to bring back the rope, {end}."
    assert_replays(sim)


def test_mf_s5_a_promise_past_its_day_is_broken() -> None:
    sim = meet()
    call(sim, "register_hook", **PROMISE, days=2)
    sim = next_day(sim, 2)
    assert not sim.state.hooks[-1].resolved and who(sim).trust == 0  # The last day still counts.
    sim = next_day(sim)
    assert sim.state.hooks[-1].resolved and who(sim).trust == -10
    assert who(sim).deeds[-1].text == "You promised to bring back the rope, and missed the day."
    assert_replays(sim)


def test_mf_s5_a_promise_needs_a_known_person_and_no_digits() -> None:
    assert "introduce_npc" in refused(make(), "register_hook", **PROMISE)
    assert "no digits" in refused(meet(), "register_hook", **{**PROMISE, "promise": "bring 2 ropes"})
    plain = {"description": "It is close.", "due_condition": "soon"}
    assert "a deadline the character knows" in refused(meet(), "register_hook", **plain, days=2)


# Unasked visits.

VISIT = {
    "description": "Tam came to the inn.",
    "due_condition": "now",
    "who": "Tam",
    "wants": "Wants to warn you.",
    "visit": True,
}


def friend_and_foe() -> Simulation:
    sim = meet("friendly")
    call(sim, "introduce_npc", name="Ode", role="toll-man", tier=1, disposition="wary")
    deed(sim, "kindness", "You shared your bread")
    deed(sim, "betrayal", "You burned the toll-book", name="Ode")
    return sim


def test_mf_s5_one_visit_at_a_time_a_week_apart_and_turn_about() -> None:
    sim = friend_and_foe()
    assert "nobody comes" in refused(turn(sim), "register_hook", **VISIT)  # Not on the day of the deed.
    sim = next_day(sim)
    assert "Unasked: Ode" in due_material(sim.state, WORLD)  # The strongest feeling first.
    assert "only Ode" in refused(sim, "register_hook", **VISIT)
    assert "never for a visit" in refused(sim, "register_hook", **{**VISIT, "who": "Ode"}, days=2)
    hook_id = call(sim, "register_hook", **{**VISIT, "who": "Ode"})["hook_id"]
    assert sim.state.hooks[-1].visit == "trouble"
    sim = next_day(sim, 10)
    assert "Unasked:" not in due_material(sim.state, WORLD)  # One is still open.
    call(sim, "resolve_hook", hook_id=hook_id, reason="paid off")
    sim = turn(sim)
    assert "Unasked: Tam" in due_material(sim.state, WORLD)
    hook_id = call(sim, "register_hook", **{**VISIT, "description": "Tam came by."})["hook_id"]
    assert sim.state.hooks[-1].visit == "help"
    sim = next_day(sim, 6)
    call(sim, "resolve_hook", hook_id=hook_id, reason="warned")
    assert "Unasked:" not in due_material(sim.state, WORLD)  # Six days since the last one came.
    assert "Unasked: Ode" in due_material(next_day(sim).state, WORLD)
    assert_replays(sim)


def test_mf_s5_nobody_comes_during_a_fight_or_without_a_deed() -> None:
    assert "Unasked:" not in due_material(next_day(meet("friendly")).state, WORLD)
    sim = next_day(friend_and_foe())
    call(
        sim,
        "start_fight",
        foes=[{"name": "Rat", "tier": 1, "threat": "minion", "creature": "rat"}],
        reason="it bites",
    )
    assert "Unasked:" not in due_material(sim.state, WORLD)


# What the narrator reads.


def test_mf_s5_the_narrator_reads_how_people_see_the_character_and_why() -> None:
    sim = helped(meet(), 4)
    deed(sim, "betrayal", "You sold them out")
    due = due_material(sim.state, WORLD)
    line = next(x for x in due.splitlines() if x.startswith("- Tam"))
    assert line.startswith(
        "- Tam, rifter, Tier 1, neutral; remembers, newest first: (colder) You sold them out."
    )
    assert line.count("(warmer)") == 2 and line.endswith("Holds a betrayal not made right.")
    assert str(who(sim).trust) not in line.replace("Tier 1", "")  # Words, never the number.


def test_mf_s5_the_narrator_is_told_who_is_missing_from_the_people_list() -> None:
    sim = meet()
    hook = {"description": "Senna waits.", "due_condition": "soon", "wants": "Wants an answer."}
    call(sim, "register_hook", **hook, who="Senna Brask")
    assert "introduce_npc each one" in due_material(sim.state, WORLD) and "Senna Brask." in due_material(
        sim.state, WORLD
    )
    sim.emit(
        "hook_registered",
        {"id": 9, "turn": 1, "description": "x", "due_condition": "y", "who": "The mill", "job": "job_1"},
    )
    assert "The mill" not in next(x for x in due_material(sim.state, WORLD).splitlines() if "Not in the" in x)
    call(sim, "introduce_npc", name="Senna Brask", role="crew leader", tier=1, disposition="neutral")
    assert "Not in the known people" not in due_material(sim.state, WORLD)
