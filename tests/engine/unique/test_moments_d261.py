"""When each of the 54 moments of a unique Talent comes, as `world/data/unique_talents.yaml` words it (D-261).

Each is played in the engine with a change that comes every time, turn by turn, with the turns on which it
must come and those on which it must not."""

from typing import Any

import pytest

from pantheon.engine import tools
from pantheon.engine.checks import CheckResult, Outcome
from pantheon.engine.preview import offer_trick
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.unique import kept, moments
from tests.engine.test_magic import DATA, HOUND, move
from tests.engine.test_talent_ways_d257 import burn
from tests.engine.unique.scene import BOLT, FROST, GUARD, HIT_AT, MEND, came, foe, no, plan, scene, wound

pytestmark = pytest.mark.usefixtures("even_hits")

HIT, MISS, COST, TRIUMPH = Outcome.SUCCESS, Outcome.FAILURE, Outcome.SUCCESS_AT_COST, Outcome.TRIUMPH
A1, A2 = HIT_AT, {"move": "attack", "target": "f2"}
S1, F1 = {**HIT_AT, "skill": BOLT}, {**HIT_AT, "skill": FROST}
G, M = GUARD, {"move": "cast", "target": "self", "skill": MEND}

type Turns = list[tuple[Any, ...]]


@pytest.fixture
def play(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Plays turns of (move, outcome, what every foe does); returns on which the change came: "..x"."""

    def plays(sim: Simulation, *turns: tuple[Any, ...], rest: bool = True) -> str:
        found = ""
        for act, *more in turns:
            outcome, does = (*more, *(HIT, "strike")[len(more) :])
            result = CheckResult(outcome, False, 0, False, 50, 10, False)
            monkeypatch.setattr(tools, "resolve_check", lambda rng, request, made=result: made)
            plan(sim, *[does] * 4)
            if rest:
                sim.state.wounds = 0
            found += "x" if came(move(sim, **act)) else "."
            if sim.state.fight is not None:
                kept.set_num(sim, "gust", 0)  # Its second try at a failed move would be another move.
        return found

    return plays


def with_(moment: str, *skills: str, **more: Any) -> Simulation:
    """`gust` comes every time its moment does."""
    return scene(moment, "gust", *skills, **more)


ROWS: list[tuple[str, Turns, str]] = [
    ("patient", [(S1,), (A1,), (G,)], ".xx"),
    ("practised", [(S1,), (F1,), (S1,), (S1,)], "..x."),
    ("coiled", [(A1,), (G,), (A1, MISS), (A1,)], "..x."),
    ("sudden", [(A1,), (A1,)], "x."),
    ("sudden", [(A1, MISS), (A1,)], ".."),
    ("sudden", [(G,), (A1,)], ".."),
    ("untouched", [(G,), (A1, MISS), (G, HIT, "guard")], "x.."),
    ("still", [(G,), (G, MISS), (A1,), (G,)], ".x.."),
    ("sly", [(A1,), (A1, HIT, "guard"), (G, HIT, "guard")], ".x."),
    ("unbroken", [(G,), (G, HIT, "heavy"), (G, MISS, "heavy")], ".x."),
    ("plain", [(S1,), (A1,), (A1, MISS)], ".x."),
    ("fierce", [(A1,), (G, MISS), (A1, MISS), (A1, HIT, "guard")], "x..."),
    ("eager", [(A1, MISS), (A1, MISS), (A1,)], ".x."),
    ("eager", [(G,), (A1,), (A1,)], "..."),
    ("restless", [(A1,), (A1,), (G,), (A2, MISS)], "...x"),
    ("wayward", [(A1,), (A1, MISS), (G, MISS)], ".x."),
    ("steadfast", [(A1, MISS), (A1, MISS, "heavy"), (G, HIT, "heavy")], ".x."),
    ("unmoved", [(A1,), (A1,), (A1, MISS), (S1,), (S1,)], ".x..x"),
    ("bristling", [(G,), (A1, MISS), (A1, MISS)], ".x."),
    ("radiant", [(A1,), (G, TRIUMPH)], ".x"),
    ("focused", [(A1,), (A1,), (A2,), (A2, MISS), (A2,)], ".x..."),
    ("varied", [(A1,), (G,), (S1,), (A1,), (G,), (S1,)], "..x..x"),
    ("varied", [(A1,), (G,), (A1,)], "..."),
    ("firm", [(A1,), (S1,)], ".x"),
    ("distant", [(G,), (A1, HIT, "guard")], ".x"),
    ("measured", [(G,), (G,)], "x."),
    ("measured", [(A1,), (G,)], ".."),
    ("vengeful", [(A1, MISS), (A1,)], ".x"),
    ("vengeful", [(G,), (A1,)], ".."),
    ("headlong", [(A1,), (A1, HIT, "heavy"), (A1, MISS, "heavy")], ".x."),
    ("rebounding", [(G,), (G, MISS), (A1, MISS)], ".x."),
    ("costly", [(A1,), (S1, MISS), (S1,)], "..x"),
    ("flowing", [(S1,), (S1,), (S1,), (S1,), (A1,), (S1,)], "..x..."),
    ("bitter", [(A1,), (G, COST)], ".x"),
    ("sinking", [(A1, MISS), (G,), (A1, MISS), (A1, MISS)], "..x."),
    ("surprising", [(A1, MISS), (A1,), (A1,), (A2,)], ".x.x"),
    ("inventive", [(S1, MISS), (F1,), (F1,)], ".x."),
    ("prepared", [(A1,), (G, HIT, "guard"), (G,), (G,)], "..x."),
    ("awaited", [(G,)] * 8, "...x...x"),
    ("outnumbered", [(A1, MISS), (A1, MISS, "guard")], "x."),
]


@pytest.mark.parametrize(("moment", "turns", "on"), ROWS, ids=[f"{m}{i}" for i, (m, _, _) in enumerate(ROWS)])
def test_d261_a_moment_comes_when_it_says(play: Any, moment: str, turns: Turns, on: str) -> None:
    assert play(with_(moment, BOLT, FROST), *turns) == on


def test_d261_a_moment_of_healing(play: Any) -> None:
    sim = with_("kind", MEND)
    wound(sim, 10)
    assert play(sim, (A1,), (M,), rest=False) == ".x"


@pytest.mark.parametrize(("moment", "on"), [("grave", "x.x"), ("late", "..x")])
def test_d261_moments_of_a_foe_that_falls(play: Any, moment: str, on: str) -> None:
    sim = with_(moment, foes=3)
    foe(sim).hits_left = 1
    foe(sim, "f2").hits_left = 1
    assert play(sim, (A1,), (A2, MISS), (A2,)) == on


def test_d261_fading_is_also_a_mark_that_runs_out(play: Any) -> None:
    sim = with_("fading")
    burn(sim, "f2", 2)
    assert play(sim, (G,), (G,), (G,)) == ".x."


@pytest.mark.parametrize(("moment", "on"), [("hunting", ".xx"), ("wearing", ".x.")])
def test_d261_moments_of_a_foe_below_half(play: Any, moment: str, on: str) -> None:
    sim = with_(moment)
    most = foe(sim).max_hp
    foe(sim).hp = most
    assert play(sim, (A1,)) == "."
    foe(sim).hp = most // 2 + 1
    assert play(sim, (A1,), (A1,)) == on[1:]


@pytest.mark.parametrize(("moment", "on"), [("last", "x."), ("daring", "xx")])
def test_d261_moments_of_low_hp(play: Any, moment: str, on: str) -> None:
    sim = with_(moment, does="guard")
    assert play(sim, (A1, HIT, "guard"), rest=False) == "."
    wound(sim, 40)
    foe(sim).own[kept.OPEN] = 9  # So that the attack hits.
    assert play(sim, (A1, HIT, "guard"), (A1, HIT, "guard"), rest=False) == on


def test_d261_spotless_needs_all_hp_as_the_turn_begins(play: Any) -> None:
    assert play(with_("spotless"), (A1,), (A1,), rest=False) == "x."


def test_d261_empty_is_the_first_time_mana_is_low(play: Any) -> None:
    sim = with_("empty")
    assert play(sim, (A1,)) == "."
    sim.state.mana_spent = sim.state.max_mana * 4 // 5
    assert play(sim, (A1,), (A1,)) == "x."


def test_d261_layered_needs_two_marks_on_one_foe(play: Any) -> None:
    sim = with_("layered", FROST)
    burn(sim, "f2", 9)
    assert play(sim, (F1,)) == "."
    sim.emit("condition_applied", {"foe": "f1", "name": "x", "condition": "dazed", "exchanges": 9})
    assert play(sim, (F1,)) == "x"


def test_d261_festering_needs_a_mark_from_before(play: Any) -> None:
    sim = with_("festering", BOLT)
    assert play(sim, (A1,)) == "."
    burn(sim, "f1", 9)
    assert play(sim, (A2,), (A1,)) == ".x"


def test_d261_renewed_is_a_wait_that_ends(play: Any) -> None:
    sim = with_("renewed", BOLT)
    sim.state.cooldowns[BOLT] = 2
    assert play(sim, (A1,), (A1,), (A1,)) == ".x."


def test_d261_lying_is_a_trick_that_works(play: Any) -> None:
    sim = with_("lying")
    what: dict[str, Any] = {
        "result": "opening",
        "uses": "told",
        "thing": "chandelier",
        "seen": "chandelier hangs",
    }
    trick = {"move": "trick", "stat": "presence", "target": "f1", "trick": what}
    sim.told = ["A chandelier hangs over the hall."]
    assert play(sim, (A1,), (offer_trick(sim, {}, trick, first=True), MISS)) == ".."
    assert play(sim, (offer_trick(sim, {}, trick, first=True),)) == "."  # An opening is on no foe.
    sim.told = ["A barrel stands by the door."]
    what |= {"result": "down", "thing": "barrel", "seen": "barrel stands"}
    assert play(sim, (offer_trick(sim, {}, trick, first=True),)) == "x"


def test_d261_merciful_is_a_foe_that_gives_up(play: Any) -> None:
    sim = with_("merciful")
    foe(sim).hits_left = 1
    talk = {"move": "settle", "target": "f1", "stat": "presence"}
    assert play(sim, (talk, MISS), (talk, TRIUMPH)) == ".x" and not foe(sim).hp


def test_d261_called_names_one_skill_and_comes_once(play: Any) -> None:
    sim = with_("called", BOLT, FROST)
    named = {**HIT_AT, "skill": kept.word(sim.state, "named")}
    assert named["skill"] in sim.state.usable_skills
    if DATA.skills and named["skill"] in (BOLT, FROST):
        other = F1 if named["skill"] == BOLT else S1
        assert play(sim, (other,), (named, MISS), (named,), (named,)) == "..x."
    kept.set_word(sim, "named", BOLT)
    kept.set_num(sim, "called", 0)
    assert play(sim, (F1,), (S1,), (S1,)) == ".x."


# The four that the player calls for themselves --------------------------------------------------------------


def _says(sim: Simulation, words: str) -> dict[str, Any]:
    return {**G, "talent_says": {sim.state.talents[0].id: words}}


def test_d261_foreseen_is_a_guess_that_comes_true(play: Any) -> None:
    sim = with_("foreseen")
    assert play(sim, (_says(sim, "guess:f1:strike"),), (G,), (G,)) == ".x."
    assert play(sim, (_says(sim, "guess:f1:heavy"),), (G,)) == ".."
    assert play(sim, (_says(sim, "guess:f1:strike"),), (_says(sim, "guess:f1:strike"),), (G,)) == ".xx"


def test_d261_a_foe_that_blocks_gives_no_guess() -> None:
    sim = with_("foreseen", does=("guard", "strike", "strike"))
    assert "guess:f2:heavy" in no(sim, "guess:f1:heavy", **G)


def test_d261_loud_is_a_dare_that_is_taken(play: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = with_("loud", foes=1)
    assert play(sim, (_says(sim, "dare:f1"),), (G,), (G,)) == ".x."
    assert play(sim, (_says(sim, "dare:f1"),), (G, HIT, "guard")) == ".."
    before = sim.state.hp
    assert play(sim, (_says(sim, "dare:f1"),)) == "."
    assert play(sim, (A1, MISS)) == "x" and before - sim.state.hp == 12  # A quarter more than 9.


def test_d261_promised_is_two_turns_kept(play: Any) -> None:
    sim = with_("promised")
    assert play(sim, (_says(sim, "plan:attack:guard"),), (A1, MISS), (G,), (G,)) == "..x."
    assert play(sim, (_says(sim, "plan:attack:guard"),), (A1,), (A1,)) == "..."
    assert "talent_says" in no(sim, "plan:attack:dance", **G)


def test_d261_a_promise_can_follow_the_last_one(play: Any) -> None:
    sim = with_("promised")
    first, second = _says(sim, "plan:attack:guard"), _says(sim, "plan:guard:guard")
    assert play(sim, (first,)) == "."
    assert "nothing to choose" in no(sim, "plan:guard:guard", **G)  # One is still being kept.
    assert play(sim, (A1,), (second,), (G,), (G,)) == ".x.x"


def test_d261_feigned_pays_for_nothing(play: Any) -> None:
    sim = with_("feigned", BOLT)
    act = {**G, "talent_says": {sim.state.talents[0].id: f"feign:{BOLT}"}}
    mana = sim.state.mana
    assert play(sim, (G,), (act,)) == ".x"
    paid = [p["amount"] for t, p in sim.events if t == "pool_paid"]
    assert paid and paid[0] > 0 and mana > 0 and BOLT not in sim.state.cooldowns
    sim.state.mana_spent = sim.state.max_mana
    assert "nothing to choose" in no(sim, f"feign:{BOLT}", **G)


# The Talent as a whole --------------------------------------------------------------------------------------


def test_d261_a_talent_that_works_once_works_once(play: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    table = DATA.unique_talents
    assert table is not None
    assert play(with_("awaited"), *[(G,)] * 8).count("x") == 2
    monkeypatch.setitem(table.__dict__, "rows_made", {})
    monkeypatch.setitem(table.__dict__, "once", ["awaited gust"])
    sim = with_("awaited")
    assert "This works once a fight." in str(DATA.talent_of(sim.state.talents[0].id))
    assert play(sim, *[(G,)] * 8).count("x") == 1


def test_d261_a_change_with_no_foe_left_waits_for_the_next_fight(play: Any) -> None:
    sim = scene("grave", "favour", foes=1)
    foe(sim).hits_left = 1
    assert play(sim, (A1,)) == "." and sim.state.fight is None
    assert sim.state.talents[0].kept["unique_change"] == "favour"
    again = apply_tool(sim, "start_fight", {"foes": [{**HOUND, "name": "Red Fox"}], "reason": "more"})
    assert again.accepted and kept.num(sim.state, "favour") == 1 and not sim.state.talents[0].kept


def test_d261_a_full_rest_ends_what_waits_but_not_the_embers(play: Any) -> None:
    sim = scene("grave", "favour", foes=1)
    foe(sim).hits_left = 1
    kept.set_num(sim, "ember", 2)
    play(sim, (A1,))
    held = sim.state.talents[0]
    assert held.kept == {"unique_change": "favour", "unique_embers": 2}
    done = apply_tool(sim, "advance_time", {"span": "rest", "reason": "night"})
    assert done.accepted, done.reason
    assert sim.state.talents[0].kept == {"unique_embers": 2}


def test_d261_nothing_comes_to_somebody_who_falls(play: Any) -> None:
    sim = with_("wayward")
    wound(sim, sim.state.hp - 1)
    assert play(sim, (A1, MISS), rest=False) == "."


def test_d261_every_moment_has_a_rule_and_a_test() -> None:
    assert DATA.unique_talents is not None
    known = {*moments.MOMENTS}
    assert known == {*DATA.unique_talents.moments} and len(known) == 54
    with open(__file__, encoding="utf-8") as here:
        text = here.read()
    assert [m for m in known if f'"{m}"' not in text] == []
