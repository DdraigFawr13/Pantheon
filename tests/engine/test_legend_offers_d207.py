"""D-207, MF3.S2.6 (docs/specs/legendary-talents.md): when an offer holds a Legendary Talent, and the one swap
offer of a fated character made before there were any."""

import pytest

from pantheon.engine import talent_draw, talents
from pantheon.engine.legend_rolls import lessons
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import OUTSIDE_KINDS
from tests.engine import one_talent
from tests.engine.test_affinity_rite import DATA, made
from tests.engine.test_fated_start import fated
from tests.engine.test_legendary_d207 import LEGENDS, with_talent
from tests.engine.test_magic import fight, of
from tests.engine.test_talents_d197 import _classed

BEFORE = talent_draw.WITH_LEGENDS - 1


def legendary(options: list[str]) -> list[str]:
    return [o for o in options if o in LEGENDS]


def old(
    sim: Simulation, options: tuple[str, ...] = ("far_eye", "guest_in_the_blood", "stonewalker")
) -> Simulation:
    """The character as one made before the Legendaries: an offer of the draw before them."""
    sim.emit("talent_offered", {"options": list(options), "draw": BEFORE})
    return sim


def chose_before(sim: Simulation) -> Simulation:
    talents.choose_talent(old(sim), "far_eye")
    return sim


def test_d207_all_are_switched_on() -> None:
    assert len(LEGENDS) == 19 and all(t.offered for t in LEGENDS.values())
    assert talent_draw.DRAW >= talent_draw.WITH_LEGENDS


def test_d207_an_ordinary_offer_holds_one_1_time_in_20() -> None:
    state, found = made(3).state, 0
    for seed in range(1, 4001):
        found += talent_draw.legend_due(state, DATA, RngStreams.from_seed(seed))
    assert 0.04 <= found / 4000 <= 0.06


def test_d207_it_takes_one_slot_of_its_sort_and_moves_no_other_dice() -> None:
    """The offer with one is the offer without, but for the slot the Legendary fits. Every one turns up."""
    seen = set()
    for seed in range(1, 301):
        state = made(seed % 20 + 1).state
        without, with_one = RngStreams.from_seed(seed), RngStreams.from_seed(seed)
        plain = talent_draw.draw(state, DATA, without, False, legend=False)
        picks = talent_draw.draw(state, DATA, with_one, False, legend=True)
        (mine,) = legendary(picks)
        place = 1 if LEGENDS[mine].kind in OUTSIDE_KINDS else 0
        assert not legendary(plain) and picks.index(mine) == place
        assert [p for p in picks if p != mine] == [p for i, p in enumerate(plain) if i != place]
        assert with_one.state()["world"] == without.state()["world"]
        assert talent_draw.fits(state, DATA, LEGENDS[mine])
        seen.add(mine)
    assert seen == set(LEGENDS)


def test_d207_one_switched_off_or_held_is_never_drawn() -> None:
    row = LEGENDS["saved_luck"]
    state = made(1).state
    assert row in talent_draw.legends(state, DATA)
    off = with_talent(DATA, row.model_copy(update={"offered": False}))
    assert "saved_luck" not in {t.id for t in talent_draw.legends(state, off)}
    one_talent.hold(state, "saved_luck")
    assert row not in talent_draw.legends(state, DATA)


@pytest.mark.parametrize("ruleset", ["affinity", "classes"])
def test_d207_learn_what_hurts_you_has_a_lesson_on_both_rules(ruleset: str) -> None:
    state = (made(1) if ruleset == "affinity" else _classed(1, "warden")).state
    foes = {f.affinity for f in DATA.foes if f.affinity}
    assert foes and all(lessons(state, DATA, a) for a in foes)


# A fated character made before them -------------------------------------------------------------------------


def test_d207_an_unpicked_fated_offer_is_drawn_again_once_with_a_legendary_for_sure() -> None:
    for seed in range(1, 21):
        sim = old(fated(seed))
        assert talents.stale(sim.state)
        start = len(sim.events)
        talents.ensure_talent_offer(sim)
        talents.ensure_talent_offer(sim)
        (offer,) = of(sim.events[start:], "talent_offered")
        assert len(legendary(offer["options"])) == 1 and len(set(offer["options"])) == 3
        assert "swap" not in offer
        talents.choose_talent(sim, legendary(offer["options"])[0])
        talents.ensure_talent_offer(sim)
        assert not sim.state.talent_offers  # That was the one offer owed.


@pytest.mark.parametrize("answer", ["keep", "legend", "other"])
def test_d207_a_fated_character_who_chose_gets_one_swap_offer(answer: str) -> None:
    """Whether or not the old Talent was named; answered either way, it never comes again."""
    sim = chose_before(fated(4))
    start = len(sim.events)
    talents.ensure_talent_offer(sim)
    talents.ensure_talent_offer(sim)
    (offer,) = of(sim.events[start:], "talent_offered")
    assert offer["swap"] is True and "far_eye" not in offer["options"]
    (mine,) = legendary(offer["options"])
    others = [o for o in offer["options"] if o != mine]
    pick = {"keep": "keep", "legend": mine, "other": others[0]}[answer]
    talents.choose_talent(sim, pick)
    assert sim.state.talent_ids == ["far_eye" if answer == "keep" else pick]
    talents.name_talent(sim, "Mine")
    talents.ensure_talent_offer(sim)
    assert len(of(sim.events[start:], "talent_offered")) == 1
    assert replay(sim.events) == sim.state


def test_d207_the_swap_offer_waits_for_a_fight_to_end() -> None:
    sim = chose_before(fated(4))
    fight(sim)
    talents.ensure_talent_offer(sim)
    assert not sim.state.talent_offers
    sim.state.fight = None
    talents.ensure_talent_offer(sim)
    assert len(legendary(sim.state.talent_offers)) == 1


def test_d207_nobody_else_is_owed_one() -> None:
    ordinary = chose_before(made(4))
    talents.ensure_talent_offer(ordinary)
    assert not ordinary.state.talent_offers
    after = fated(4)  # Made with them in: its chance was at the rite.
    talents.choose_talent(after, after.state.talent_offers[0])
    talents.ensure_talent_offer(after)
    assert not after.state.talent_offers
