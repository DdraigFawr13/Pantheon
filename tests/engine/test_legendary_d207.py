"""D-207, MF3.S2.1 (docs/specs/legendary-talents.md): the Legendary Talents' groundwork, Equal Strength and
Morning Gift. All stay switched off, so a test gives one by its id."""

from dataclasses import replace
from itertools import pairwise
from typing import Any

import pytest

from pantheon.engine import affinity, progression, talent_days, talent_draw, talent_limits, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import GameData, Talent
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import force, move, of
from tests.engine.test_talent_days_d197 import rest
from tests.engine.test_talent_moves_d197 import DATA, fight, held
from tests.engine.test_talents_d197 import _classed

_ = force  # The fixture, re-exported for pytest.
assert DATA.talents is not None
LEGENDS = {t.id: t for t in DATA.talents.talents if t.rarity == "legendary"}
SKILLS = {s.id: s for s in DATA.skills}


def with_talent(data: GameData, *changed: Talent) -> GameData:
    """The data with these rows in place of the ones with their ids."""
    assert data.talents is not None
    new = {t.id: t for t in changed}
    rows = tuple(new.get(t.id, t) for t in data.talents.talents)
    return data.model_copy(update={"talents": data.talents.model_copy(update={"talents": rows})})


def days(sim: Simulation, n: int) -> None:
    sim.emit("time_advanced", {"minutes": n * 1440, "span": "days", "reason": "test"})


# The list and the draw --------------------------------------------------------------------------------------


def test_d207_every_legendary_waits_switched_off() -> None:
    assert {"equal_strength", "morning_gift"} <= set(LEGENDS)
    assert not [t.id for t in LEGENDS.values() if t.offered]


def test_d207_an_ordinary_draw_never_holds_one_even_switched_on() -> None:
    on = with_talent(DATA, *(t.model_copy(update={"offered": True}) for t in LEGENDS.values()))
    for seed in range(1, 21):
        state = made(seed).state
        assert talent_draw.fits(state, on, LEGENDS["morning_gift"])
        assert not {t.id for t in talent_draw.eligible(state, on)} & set(LEGENDS)


def test_d207_one_reads_on_the_sheet_and_does_not_grow_yet() -> None:
    for legend in LEGENDS.values():
        assert talents.rule(legend.kind, dict(legend.params)), legend.id
        assert talents.growth_words(legend.kind, DATA) == ""
        sim = held(legend.id)
        assert talents.next_facet(sim.state, DATA) is None
        sim.state.level, start = 11, len(sim.events)
        assert sim.state.tier == 2
        talents.gain_facets(sim, 1)
        assert not of(sim.events[start:], "talent_facet_gained")
        assert any(f"{legend.name} (Legendary)" in line for line in ledger_lines(sim.events, DATA))


# Once a day, once a week, silent for 30 days ----------------------------------------------------------------


def limited(**params: int) -> Simulation:
    """Morning Gift with a limit it does not have, so the shared rule is tested apart from who uses it."""
    sim = held("morning_gift")
    row = LEGENDS["morning_gift"].model_copy(update={"params": params})
    sim.rules = replace(sim.rules, data=with_talent(DATA, row))
    return sim


OFTEN = [(1, "Once a day"), (7, "Once a week"), (3, "Once every 3 days")]


@pytest.mark.parametrize(("every", "words"), OFTEN)
def test_d207_a_use_comes_back_after_its_days(every: int, words: str) -> None:
    sim = limited(every_days=every)
    state, data = sim.state, sim.rules.data
    assert talent_limits.often({"every_days": every}) == words
    assert talents.refusal(state, data, "morning_gift") is None
    assert state_view(state, data)["talent"]["can_use"] is True
    assert str(talents.summary(state, data)["rule"]).endswith(" Ready.")  # type: ignore[index]
    talent_limits.spend(sim)
    assert "has been used" in str(talents.refusal(state, data, "morning_gift"))
    assert state_view(state, data)["talent"]["can_use"] is False
    assert " Used: ready again " in talents.summary(state, data)["rule"]  # type: ignore[index]
    if every > 1:
        days(sim, every - 1)
        assert "tomorrow" in str(talents.refusal(state, data, "morning_gift"))
    days(sim, 1)
    assert talents.refusal(state, data, "morning_gift") is None
    assert replay(sim.events) == state


def test_d207_a_silent_talent_does_nothing_for_30_days() -> None:
    sim = limited(every_days=7, silent_days=30)
    state, data = sim.state, sim.rules.data
    first = state.day
    talent_limits.silence(sim, "Mine", 30)
    assert talents.kind(state, data) is None and talent_limits.wait(state, {"every_days": 7}) == 30
    assert talents.refusal(state, data, "morning_gift") == "Mine is silent for 30 days more"
    assert any("falls silent for 30 days" in line for line in ledger_lines(sim.events, data))
    rest(sim)  # It would lend a skill.
    assert not state.guest_skills
    days(sim, 29 + first - state.day)
    assert talents.kind(state, data) is None
    assert "Silent for 1 day more" in talents.summary(state, data)["rule"]  # type: ignore[index]
    days(sim, 1)
    assert talents.kind(state, data) == "morning_gift"
    assert talents.refusal(state, data, "morning_gift") is None
    assert replay(sim.events) == state


def test_d207_a_limit_goes_with_the_talent_it_was_set_on() -> None:
    sim = limited(every_days=7)
    assert "no Talent" in str(talents.refusal(sim.state, sim.rules.data, "equal_strength"))
    talent_limits.spend(sim)
    talent_limits.silence(sim, "Mine", 30)
    sim.emit("talent_swapped", {"from": "morning_gift", "to": "equal_strength"})
    assert sim.state.talent_spent_on is None and sim.state.talent_silent_until is None
    assert talents.kind(sim.state, sim.rules.data) == "equal_strength"


def test_d207_a_save_from_before_has_no_limit() -> None:
    old = GameState().model_dump()
    del old["talent_spent_on"], old["talent_silent_until"]
    assert talent_limits.wait(GameState.model_validate(old), {"every_days": 7}) == 0


# Equal Strength ---------------------------------------------------------------------------------------------


def values(sim: Simulation, **found: int) -> Simulation:
    rules = DATA.affinity_rules
    sim.state.affinity_values = {a: 5 for a in DATA.affinities.all_named()} | found
    sim.state.affinities = {a: affinity.band(rules, v) for a, v in found.items()}
    return sim


def _of(name: str, rarity: str) -> Any:
    """A skill of this affinity and rarity that nothing but its value holds back."""
    state = values(made(3), **{name: 49}).state
    return next(
        s
        for s in DATA.skills
        if (s.affinity, s.rarity) == (name, rarity)
        and s.id not in state.skills
        and affinity.learn_refusal(state, DATA, s, rarity) is None
    )


@pytest.mark.parametrize(("talent", "open_"), [("equal_strength", True), ("far_eye", False)])
def test_d207_equal_strength_opens_what_the_strongest_does(talent: str, open_: bool) -> None:
    sim = values(held(talent), flame=30, frost=12)
    assert affinity.learn_refusal(sim.state, DATA, _of("flame", "uncommon"), "uncommon") is None
    weaker = _of("frost", "uncommon")
    assert (affinity.learn_refusal(sim.state, DATA, weaker, "uncommon") is None) is open_
    asleep = _of("iron", "common")
    assert affinity.learn_refusal(sim.state, DATA, asleep, "common") == "needs Iron 10"  # Not awake.


@pytest.mark.parametrize(("talent", "cap"), [("equal_strength", 2), ("far_eye", 1)])
def test_d207_equal_strength_lets_a_skill_rise_as_high(talent: str, cap: int) -> None:
    sim = values(held(talent), flame=30, frost=12)
    sim.state.level = 11  # Tier 2, where the tier allows more than rank 2.
    assert progression.skill_rank_cap(sim.state, None) > 2
    assert progression.rank_cap(sim.state, DATA, SKILLS["rime_dart"]) == cap
    assert progression.rank_cap(sim.state, DATA, SKILLS["cinder_shot"]) == 2
    assert progression.rank_cap(sim.state, DATA, SKILLS["iron_hail"]) == 0  # Not awake.
    mapped = DATA.martial_affinities.items()
    martial = next(s for s, names in mapped if "frost" in names and "flame" not in names)
    assert progression.rank_cap(sim.state, DATA, SKILLS[martial]) == cap


def test_d207_equal_strength_changes_no_value_weave_or_roll() -> None:
    sim = values(held("equal_strength"), flame=30, frost=12)
    assert affinity.awake(sim.state) == {"flame": 30, "frost": 12}
    assert sim.state.affinities == {"flame": 2, "frost": 1}


def test_d207_equal_strength_fits_only_where_it_does_something() -> None:
    row = LEGENDS["equal_strength"]
    for found, fits in (
        ({"flame": 25, "frost": 12}, True),
        ({"flame": 24, "frost": 12}, False),  # Both learn Common skills only.
        ({"flame": 30, "frost": 25}, False),
        ({"flame": 30}, False),
    ):
        assert talent_draw.fits(values(made(3), **found).state, DATA, row) is fits, found


# Morning Gift -----------------------------------------------------------------------------------------------


def test_d207_each_full_rest_lends_another_skill_and_takes_the_last() -> None:
    sim = held("morning_gift")
    own, seen, asleep = dict(sim.state.skills), set(), 0
    assert not sim.state.guest_skills  # It comes with a night's rest, not with the Talent.
    for _ in range(12):
        before = list(sim.state.guest_skills)
        rest(sim)
        (lent,) = sim.state.guest_skills
        assert lent not in before and lent not in own and sim.state.skills == own
        asleep += not sim.state.affinities.get(SKILLS[lent].affinity or "")
        seen.add(lent)
    assert len(seen) > 8 and asleep
    assert sim.state.usable_skills[lent] == 1 and lent in state_view(sim.state, DATA)["skills"]
    assert f"Lent now: {SKILLS[lent].name}." in talents.summary(sim.state, DATA)["rule"]  # type: ignore[index]
    assert any(SKILLS[lent].name in line and "Mine" in line for line in ledger_lines(sim.events, DATA))
    assert replay(sim.events) == sim.state


def test_d207_the_same_skill_is_not_lent_twice_running(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = held("morning_gift")
    two = [SKILLS["rime_dart"], SKILLS["iron_hail"]]
    monkeypatch.setattr(talent_days, "lendable", lambda *_: two)
    lent = []
    for _ in range(6):
        rest(sim)
        lent += sim.state.guest_skills
    assert len(lent) == 6 and all(a != b for a, b in pairwise(lent))


def test_d207_a_lent_skill_works_and_teaches_nothing(force: Any) -> None:
    sim = held("morning_gift")
    sim.emit("skill_lent", {"skill": "iron_hail", "affinity": "iron", "name": "Mine"})
    sim = fight(sim, "strike", "strike")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="iron_hail")
    assert done["result"]["hits"] >= 1 and not of(done["events"], "skill_resolved")


def test_d207_only_a_skill_that_works_alone_is_lent() -> None:
    sim = held("morning_gift", "iron_hail")
    pool = {s.id for s in talent_days.lendable(sim.state, DATA)}
    assert "iron_hail" not in pool and "rime_dart" in pool  # Known, and not known.
    of_a_path = {i for t in DATA.own_things for i in t.skills}
    assert not pool & (of_a_path | DATA.basic_ids())
    for skill in (SKILLS[i] for i in pool):
        assert skill.affinity and skill.pool and skill.tier == 1, skill.id
        assert not (skill.cut or skill.path or skill.evolution or skill.joins or skill.needs), skill.id
    assert {SKILLS[i].affinity for i in pool} == set(DATA.affinities.all_named())


def test_d207_the_class_rules_are_lent_none_of_the_affinity_rules_own() -> None:
    state = _classed(1, DATA.classes[0].id).state
    pool = talent_days.lendable(state, DATA)
    assert pool and not [s.id for s in pool if s.affinity_only]
