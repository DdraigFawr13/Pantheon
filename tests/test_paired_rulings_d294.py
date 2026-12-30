"""Compare literal selection and a paraphrase tied to the same offered action."""

import pytest

from pantheon.engine import offers, preview
from pantheon.engine.state import Action
from pantheon.engine.tools import check_preview, check_said
from tests.test_odds_keep_their_word_d242 import DATA, WAIT, ask, check
from tests.test_rolls_keep_their_word import fresh

PAIRS = [
    ("agility", "Climb the wall", "I scale the wall"),
    ("agility", "Cross the beam", "I balance my way across"),
    ("vigor", "Lift the gate", "I heave the gate up"),
    ("vigor", "Push the cart", "I shove the cart forward"),
    ("intellect", "Read the tracks", "I study the footprints"),
    ("intellect", "Decode the tally", "I work out the tally marks"),
    ("resolve", "Hold steady", "I steady my nerves"),
    ("resolve", "Resist the whisper", "I tune out the voice"),
    ("presence", "Persuade the clerk", "I talk the clerk round"),
    ("presence", "Distract the guard", "I draw the watchman's attention"),
]


@pytest.mark.parametrize("score", [25, 30, 35, 40, 45])
@pytest.mark.parametrize(("stat", "label", "said"), PAIRS)
def test_same_offer(score: int, stat: str, label: str, said: str) -> None:
    _, sim = fresh()
    state = sim.state
    state.stats[stat] = score
    terms = check(stat)
    choices = [Action(label=label, check=terms), Action(**WAIT)]
    sim.emit("actions_suggested", {"actions": [a.model_dump() for a in choices]})
    sim.emit("odds_shown", preview.shown_event(state, DATA, [1]))
    state.stats[stat] -= 10
    linked = {**terms, "idea": label}
    check_said(state, DATA, label, terms)
    check_said(state, DATA, said, linked)
    direct = ask(sim, terms, label)
    other = ask(sim, linked, said)
    assert (direct is None) == (other is None)
    # D-259 allows an extra warning on typed moves. The odds and price must still agree.
    if direct is not None and other is not None:
        assert other.get(offers.SEEN) == direct.get(offers.SEEN)
    assert check_preview(state, DATA, linked) == check_preview(state, DATA, terms)
    assert preview.modifier(state, DATA, linked) == preview.modifier(state, DATA, terms)
