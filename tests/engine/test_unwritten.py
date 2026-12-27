"""D-119: the Unwritten path (G-10, G-16, G-38, G-41; Morgan's form `unwritten1`, `world/power_tiers.md`)."""

import pytest

from pantheon.engine import talents
from pantheon.engine.commands import CharacterChoices, choose_class, choose_profession, create_character
from pantheon.engine.oaths import notice, swear
from pantheon.engine.progression import affinity_cap, missed_skill_offers, pick_skill
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, xp_to_next
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import apply_tool
from tests.conftest import WORLD
from tests.engine import one_talent
from tests.trial_scene import face, open_trial

assert WORLD.data is not None
DATA = WORLD.data
RULES = Rules(DATA, {k: f.set_by for k, f in WORLD.flags.items()})
STATS = {"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18}


def _choices(unwritten: bool = True) -> CharacterChoices:
    return CharacterChoices(
        name="Wren",
        people="saltborn",
        origin="toll_ferry_orphan",
        age=20,
        flaw="Hoards small objects",
        debt="A name owed",
        stats=STATS,
        unwritten=unwritten,
    )


def unwritten(seed: int = 1) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
    create_character(sim, _choices())
    return sim


def _turn(sim: Simulation, seed: int = 7) -> Simulation:
    return Simulation(sim.state, RngStreams.from_seed(seed + sim.turn), RULES, sim.turn + 1)


def _xp(sim: Simulation, amount: int) -> None:
    sim.emit("xp_gained", {"amount": amount, "kind": "milestone", "reason": "setup"})


def test_d119_a_character_created_unwritten_closes_the_ledger() -> None:
    sim = unwritten()
    state = sim.state
    assert state.flags["unwritten_path"] is True and state.unwritten
    assert not state.awakened and state.level == 0 and state.tier == 0 and state.renown == 0
    assert "awakened" not in [t for t, _ in sim.events]
    assert not state.needs_class and state.needs_profession  # G-16: a trade at creation.
    choose_profession(sim, "merchant")
    assert state.profession == "merchant"
    # One Common skill of the people's affinity (Saltborn: tide), from three, with a cost.
    (offer,) = state.skill_offers
    assert len(offer) == 3
    for skill_id in offer:
        skill = next(s for s in DATA.skills if s.id == skill_id)
        assert (skill.affinity, skill.rarity, skill.path, skill.cut) == ("tide", "common", None, False)
        assert skill.pool is not None
    pick_skill(sim, offer[0])
    assert state.skills[offer[0]] == 1 and state.skill_offers == []
    assert talents.due(state) or state.talent_offers  # Their Talent comes from people and origin.


def test_d119_an_awakened_character_is_not_unwritten() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    create_character(sim, _choices(unwritten=False))
    assert sim.state.level == 1 and not sim.state.unwritten and "unwritten_path" not in sim.state.flags


def test_d119_renown_steps_add_pools_and_a_free_point_but_no_class_gains() -> None:
    sim = _turn(unwritten())
    stats, hp, mana, stamina = (
        dict(sim.state.stats),
        sim.state.max_hp,
        sim.state.max_mana,
        sim.state.max_stamina,
    )
    result = apply_tool(sim, "grant_xp", {"kind": "milestone", "reason": "held the ford"})
    assert result.accepted, result.reason
    assert sim.state.renown == 1  # A milestone pays the first step and leaves a little.
    _xp(sim, xp_to_next(2) - sim.state.xp)
    sim = _turn(sim)
    apply_tool(sim, "grant_xp", {"kind": "minor", "reason": "a little more"})
    state = sim.state
    assert state.renown == 2 and state.level == 0 and state.tier == 0
    assert state.stats == stats and state.free_points == 2
    assert (state.max_hp, state.max_mana, state.max_stamina) == (hp + 20, mana + 10, stamina + 10)


def test_d119_renown_stops_at_ten_until_a_crossing() -> None:
    sim = unwritten()
    _xp(sim, sum(xp_to_next(n) for n in range(1, 13)))
    sim = _turn(sim)
    assert apply_tool(sim, "grant_xp", {"kind": "minor", "reason": "more"}).accepted
    assert sim.state.renown == 10 and sim.state.tier == 0
    assert sim.state.trial_ready  # The Crossing is due.


def test_d119_the_first_crossing_lifts_tier_zero_to_one_on_the_best_stat() -> None:
    sim = unwritten()
    assert not sim.state.trial_ready  # Renown 0: nothing to cross with yet.
    _xp(sim, xp_to_next(1))
    sim = _turn(sim)
    apply_tool(sim, "grant_xp", {"kind": "minor", "reason": "a deed"})
    assert sim.state.renown == 1 and sim.state.trial_ready
    for seed in range(1, 60):
        trial = Simulation(sim.state.model_copy(deep=True), RngStreams.from_seed(seed), RULES, sim.turn + 1)
        result = face(trial)
        check = next(p for t, p in trial.events if t == "check_resolved")
        assert check["stat"] == "vigor" and check["challenge_tier"] == 1  # Vigor 30 is the best stat.
        if result == "ascend":
            assert trial.state.tier == 1 and trial.state.renown_tier == 1 and trial.state.renown == 1
            assert not trial.state.trial_ready and trial.state.level == 0
            assert ("crossed", {"tier": 1, "strike": {"tier": 1, "hp": 9}}) in trial.events
            return
    pytest.fail("no seed in 1 to 59 ascended")


@pytest.mark.usefixtures("before_unique")  # A unique Talent has no growth steps, so no facets.
def test_d119_a_later_crossing_raises_the_tier_and_gives_a_facet_but_no_branch() -> None:
    sim = unwritten()
    talents.offer_talents(sim)
    talents.choose_talent(sim, sim.state.talent_offers[0])
    sim.emit("crossed", {"tier": 1})
    _xp(sim, sum(xp_to_next(n) for n in range(1, 12)))
    sim = _turn(sim)
    apply_tool(sim, "grant_xp", {"kind": "minor", "reason": "more"})
    assert sim.state.renown == 10 and sim.state.trial_ready
    for seed in range(1, 80):
        trial = Simulation(sim.state.model_copy(deep=True), RngStreams.from_seed(seed), RULES, sim.turn + 1)
        if face(trial) == "ascend":
            state = trial.state
            assert state.tier == 2 and state.renown == 11 and state.level == 0
            assert 2 in one_talent.held(state).facets and state.branch_offers == []
            assert affinity_cap(state) == 3
            return
    pytest.fail("no seed in 1 to 79 ascended")


def test_d119_training_pays_the_unwritten_renown_xp() -> None:
    sim = _turn(unwritten())
    result = apply_tool(sim, "train", {"skill": "athletics", "days": 3, "reason": "the ferry ropes"})
    assert result.accepted, result.reason
    assert result.data["xp"] > 0 and sim.state.xp == result.data["xp"]


def test_d119_a_later_oath_ends_the_unwritten_path() -> None:
    sim = unwritten()
    pick_skill(sim, sim.state.skill_offers[0][0])
    _xp(sim, sum(xp_to_next(n) for n in range(1, 5)))
    sim = _turn(sim)
    apply_tool(sim, "grant_xp", {"kind": "minor", "reason": "more"})
    assert sim.state.renown == 4
    stats = dict(sim.state.stats)
    sim.emit("standing_changed", {"entity": "kaul", "delta": 25, "value": 25, "reason": "setup"})
    notice(sim, "kaul")
    assert sim.state.offered_on == {"held_line": sim.state.day}
    swearing = _turn(sim)
    swear(swearing, "held_line", "weapon")
    state = swearing.state
    assert ("awakened", {"level": 4, "from_renown": 4}) in swearing.events
    assert state.awakened and state.level == 4 and state.tier == 1 and not state.unwritten
    assert state.flags["unwritten_path"] is True  # Kept: the path was walked.
    assert state.needs_class and state.stats == stats
    choose_class(swearing, "sellsword")
    assert len(state.skill_offers) == 1  # Its offer comes at once, at level 4.
    assert state.stats == stats  # Past class gains are not back-paid.
    pick_skill(swearing, state.skill_offers[0][0])
    assert missed_skill_offers(state, DATA) == 0


def test_d119_the_unwritten_cannot_attempt_a_crossing_in_a_fight_or_without_one_due() -> None:
    sim = unwritten()
    with pytest.raises(Rejected, match="no Crossing is due"):
        open_trial(sim)
