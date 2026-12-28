"""The fight page's line for a unique Talent whose chance is this very turn (D-266, MF20.S3).

Each row plays some turns, reads the line, then does what the line says and what it does not: the change must
come in the one and not in the other, so a line can never promise what the rules don't keep."""

from typing import Any

import pytest

from pantheon.engine.state import FAR
from pantheon.engine.timeline import Simulation
from pantheon.engine.unique import hints
from pantheon.engine.unique.moments import MOMENTS
from tests.engine.test_magic import DATA
from tests.engine.test_talent_ways_d257 import burn
from tests.engine.unique.scene import BOLT, FROST, foe, plan, scene, wound
from tests.engine.unique.test_moments_d261 import A1, F1, HIT, MISS, S1, G, Turns, with_
from tests.engine.unique.test_moments_d261 import play as play

pytestmark = pytest.mark.usefixtures("even_hits")

A3 = {"move": "attack", "target": "f3"}
LATER = "After the first turn of a fight it can't."
HOUND = "Ash Hound"


def line(sim: Simulation, does: str = "strike") -> str | None:
    """What the page says as the turn begins, with every foe about to do this."""
    plan(sim, *[does] * 4)
    found = hints.this_turn(sim.state, DATA)
    assert found is None or found[0] == "Mine"
    return None if found is None else found[1]


# moment, the turns before, what every foe shows, the line, the turn that keeps it, one that does not.
ROWS: list[tuple[str, Turns, str, str, tuple[Any, ...], tuple[Any, ...]]] = [
    ("measured", [], "strike", f"It works if you don't attack this turn. {LATER}", (G,), (A1,)),
    ("sudden", [], "strike", f"It works if your attack succeeds this turn. {LATER}", (A1,), (A1, MISS)),
    ("eager", [(A1,)], "strike", "It works if you attack this turn too. Later in a fight it can't.",
     (A1, MISS), (G,)),
    ("coiled", [(G,)], "strike", "It works if you attack this turn, right after your block.",
     (A1, MISS), (G,)),
    ("still", [(G,)], "strike", "It works if you block this turn too.", (G, MISS), (A1,)),
    ("flowing", [(S1,), (F1,)], "strike",
     "It works if you use a skill this turn too, the third turn in a row.",
     (S1,), (A1,)),
    ("varied", [(A1,), (G,)], "strike", "It works if you do something else this turn than on the last two.",
     (S1,), (A1,)),
    ("vengeful", [(A1, MISS)], "strike",
     "It works if you hit a foe this turn that hurt you last turn: Ash Hound or Grey Wolf.",
     (A1,), (A1, MISS)),
    ("headlong", [], "heavy",
     "It works if you hit a foe this turn during its heavy attack: Ash Hound or Grey Wolf.", (A1,), (G,)),
    ("unbroken", [], "heavy",
     "It works if your block stops a heavy attack this turn: Ash Hound or Grey Wolf.", (G,), (G, MISS)),
    ("steadfast", [], "heavy", "It works if a heavy attack hurts you this turn and you are still standing: "
     "Ash Hound or Grey Wolf.", (A1,), None),
    ("sly", [], "guard", "It works if you attack a foe this turn that isn't attacking anybody: "
     "Ash Hound or Grey Wolf.", (A1,), (G,)),
]  # fmt: skip


@pytest.mark.parametrize("row", ROWS, ids=[r[0] for r in ROWS])
def test_d266_eng06_the_line_says_what_the_rules_ask_of_this_turn(play: Any, row: Any) -> None:
    moment, before, does, says, keeps_it, breaks_it = row
    for act, on in ((keeps_it, "x"), (breaks_it, ".")):
        if act is None:
            continue
        sim = with_(moment, BOLT, FROST, foes=2)
        assert play(sim, *before) == "." * len(before)
        assert line(sim, does) == says
        move, *more = act
        assert play(sim, (move, *(more or [HIT]), does)) == on


@pytest.mark.parametrize(
    ("moment", "before", "does"),
    [
        ("measured", [(G,)], "strike"),
        ("sudden", [(G,)], "strike"),
        ("eager", [(G,)], "strike"),
        ("eager", [(A1,), (A1,)], "strike"),
        ("coiled", [(A1,)], "strike"),
        ("still", [], "strike"),
        ("flowing", [(S1,)], "strike"),
        ("varied", [(A1,), (A1,)], "strike"),
        ("varied", [(A1,), (G,), (S1,)], "strike"),  # Its three turns count once.
        ("vengeful", [(G, HIT, "guard")], "strike"),
        ("headlong", [], "strike"),
        ("unbroken", [], "strike"),
        ("steadfast", [], "guard"),
        ("sly", [], "strike"),
        ("festering", [], "strike"),
        ("layered", [], "strike"),
        ("loud", [], "strike"),
        ("promised", [], "strike"),
    ],
)
def test_d266_no_line_once_the_chance_is_gone_or_not_there_yet(
    play: Any, moment: str, before: Turns, does: str
) -> None:
    sim = with_(moment, BOLT, FROST, foes=2)
    play(sim, *before)
    assert line(sim, does) is None


def test_d266_a_moment_that_any_turn_can_bring_has_no_line() -> None:
    assert hints.LINES.keys() <= MOMENTS.keys()
    for moment in ("patient", "plain", "grave", "awaited", "focused"):
        assert line(with_(moment)) is None


def test_d266_eager_says_both_turns_at_the_start(play: Any) -> None:
    sim = with_("eager")
    assert line(sim) == "It works if you attack this turn and the next. Later in a fight it can't."
    assert play(sim, (A1,), (A1,)) == ".x"


def test_d266_a_mark_names_only_the_foe_that_has_it(play: Any) -> None:
    sim = with_("festering", foes=2)
    burn(sim, "f2", 3)
    assert line(sim) == "It works if you hit a foe this turn that has a mark on it: Grey Wolf."
    assert play(sim, ({"move": "attack", "target": "f2"},)) == "x"
    sim = with_("layered", foes=2)
    burn(sim, "f1", 3)
    assert line(sim) == "It works if you put a second mark this turn on a foe that has one: Ash Hound."


def test_d266_spotless_needs_all_the_hp(play: Any) -> None:
    sim = with_("spotless", foes=1)
    assert line(sim) == "It works if you hit a foe this turn, while you have all your HP."
    assert play(sim, (A1,)) == "x"
    wound(sim, 5)
    assert line(sim) is None


def test_d266_a_promise_is_told_step_by_step(play: Any) -> None:
    sim = with_("promised", foes=2)
    says = {sim.state.talents[0].id: "plan:guard:attack"}
    assert play(sim, ({**A1, "talent_says": says},)) == "."
    assert line(sim) == "Keep your promise this turn: block. Then attack next turn, and it works."
    assert play(sim, (G,)) == "."
    assert line(sim) == "It works if you keep your promise this turn: attack."
    assert play(sim, (A1,)) == "x"
    broken = with_("promised", foes=2)
    play(broken, ({**A1, "talent_says": {broken.state.talents[0].id: "plan:guard:attack"}},), (A1,))
    assert line(broken) is None


def test_d266_a_dare_is_told_while_the_foe_will_attack(play: Any) -> None:
    sim = with_("loud", foes=2)
    assert play(sim, ({**G, "talent_says": {sim.state.talents[0].id: "dare:f2"}},)) == "."
    assert line(sim, "guard") is None
    assert line(sim) == "It works if a foe that you dared attacks you this turn: Grey Wolf."
    assert play(sim, (G,)) == "x"


def test_d266_foes_of_one_name_are_told_apart_and_far_ones_left_out() -> None:
    sim = scene("headlong", "gust", foes=3)
    foe(sim, "f2").name = HOUND
    foe(sim, "f3").own[FAR] = 2
    assert line(sim, "heavy") == (
        "It works if you hit a foe this turn during its heavy attack: "
        "Ash Hound (1 of 2) or Ash Hound (2 of 2)."
    )


def test_d266_a_group_is_told_in_few_words() -> None:
    """From Level 4 foes bring company, so a line that named them all would fill the page."""
    says = "It works if you hit a foe this turn during its heavy attack: "
    sim = scene("headlong", "gust", foes=4)
    assert line(sim, "heavy") == f"{says}any of them."
    plan(sim, "heavy", "heavy", "strike", "heavy")
    found = hints.this_turn(sim.state, DATA)
    assert found is not None and found[1] == f"{says}Ash Hound, Grey Wolf or Red Fox."


def test_d266_a_talent_of_once_a_fight_is_silent_after_it_came() -> None:
    sim = with_("still")
    talent = hints.parts.held(sim.state, DATA)
    assert talent is not None
    sim.emit("unique_changed", {"set": {"fired": 1}})
    now = {**hints.LINES, "still": lambda t: "Now."}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(hints, "LINES", now)
        assert (line(sim) is None) == bool(talent.params["once"])
