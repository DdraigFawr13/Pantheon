"""D-080: the owner's fight playtest tuning (docs/playtests/2026-12-01-fight-playtest.md).

Each check's outcome is forced where a fight move rolls, so the rule is tested, not the dice.
"""

from typing import Any

import pytest

from pantheon.engine import talent_draw, talents
from pantheon.engine.checks import Outcome, odds_band, odds_words
from pantheon.engine.combat import _blow_percent
from pantheon.engine.commands import choose_attunement, choose_class, create_character
from pantheon.engine.preview import chance
from pantheon.engine.progression import level_up, missed_skill_offers, offer_missed_picks
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview, resolve_offer
from pantheon.narrator.loop import SCRIBE_PROMPT
from pantheon.narrator.notices import check_notice, reroll_notice
from tests.engine import one_talent
from tests.engine.test_combat import RULES as REAL_RULES
from tests.engine.test_magic import CHOICES, DATA, HOUND, RULES, character, fight, force, move, of
from tests.engine.test_oath_gifts import _fight as oath_fight
from tests.engine.test_oath_gifts import _hurt
from tests.engine.test_oaths import _sworn

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

_ = force  # The fixture, re-exported for pytest.

RAT = {"name": "Rift Rat", "tier": 1, "threat": "minion", "person": True}
BRUTE = {"name": "Pit Brute", "tier": 1, "threat": "elite", "person": True}


def unarmoured(*foes: dict[str, Any]) -> Simulation:
    sim = fight(character(), "strike", "strike", "strike", foes=foes)
    sim.state.equipped = {}
    return sim


# (2) Threat-scaled foe damage -------------------------------------------------------------------------------


def test_d080_foe_blows_scale_by_threat() -> None:
    sim = unarmoured(RAT, HOUND, BRUTE)
    assert sim.state.fight is not None
    rat, hound, brute = sim.state.fight.foes
    standard = _blow_percent(sim, hound)
    assert standard == 15  # A plain strike, same tier, no armour.
    assert _blow_percent(sim, rat) == standard * 50 // 100
    assert _blow_percent(sim, brute) == standard * 150 // 100
    assert {t: DATA.combat.threats[t].damage_percent for t in ("minion", "standard", "elite")} == {
        "minion": 50,
        "standard": 100,
        "elite": 150,
    }


# (3) A Triumph's extra hit carries on -----------------------------------------------------------------------


def test_d080_triumph_extra_hit_carries_to_the_next_standing_foe(force: Any) -> None:
    sim = fight(character(), "strike", "strike", foes=(RAT, HOUND))
    force(Outcome.TRIUMPH)
    done = move(sim, move="attack", target="f1", stat="vigor")
    hits = of(done["events"], "foe_hit")
    # The first has the spare hit (D-112).
    assert hits[0] == {"foe": "f1", "name": "Rift Rat", "hits": 1, "damage": 35, "left": 0, "overkill": 1}
    assert hits[1] == {
        "foe": "f2",
        "name": "Ash Hound",
        "hits": 1,
        "damage": 35,
        "left": 35,
        "source": "carry",
    }
    assert sim.state.fight is not None and sim.state.fight.foes[1].hits_left == 1
    assert "Ash Hound loses 35 HP from the Triumph's carry" in done["result"]["summary"]


def test_d080_a_plain_success_carries_nothing_and_a_guard_stops_the_carry(force: Any) -> None:
    sim = fight(character(), "strike", "strike", foes=(RAT, HOUND))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", stat="vigor")
    assert [p["foe"] for p in of(done["events"], "foe_hit")] == ["f1"]

    guarded = fight(character(), "strike", "guard", foes=(RAT, HOUND))
    force(Outcome.TRIUMPH)
    done = move(guarded, move="attack", target="f1", stat="vigor")
    assert [p["foe"] for p in of(done["events"], "foe_hit")] == ["f1"]  # The guard takes the carried hit.


# (4) Guard, then heavy --------------------------------------------------------------------------------------


def test_d080_a_guarding_foe_shows_a_heavy_blow_next(force: Any) -> None:
    sim = fight(character(), "guard", "strike", foes=(HOUND, HOUND))
    force(Outcome.FAILURE)
    done = move(sim, move="guard", stat="vigor")
    assert sim.state.fight is not None
    assert sim.state.fight.foes[0].intent == "heavy"
    assert "Ash Hound now shows a heavy blow, plain to see" in done["result"]["summary"]


# (7) and (8) XP per kill, counted against the turn's cap, and no grant_xp for the fight ------------------


def test_d080_xp_is_paid_per_kill_as_it_happens_and_levels_wait_for_the_fight_end(force: Any) -> None:
    sim = fight(character(), "strike", "strike", foes=(RAT, HOUND))
    level = sim.state.level
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", stat="vigor")
    paid = of(done["events"], "xp_gained")
    assert len(paid) == 1 and paid[0]["foe"] == "f1" and paid[0]["reason"] == "brought down Rift Rat"
    assert sim.state.fight is not None and sim.state.level == level  # No level-up mid-fight.
    assert sim.xp_this_turn == paid[0]["amount"]
    move(sim, move="attack", target="f2", stat="vigor")
    done = move(sim, move="attack", target="f2", stat="vigor")
    assert sim.state.fight is None
    later = of(done["events"], "xp_gained")
    assert [p["foe"] for p in later] == ["f2"]  # The rat is not paid twice at the end.
    assert sum(p["amount"] for p in of(sim.events, "xp_gained")) == sim.xp_this_turn
    replayed = replay(sim.events)  # The test set the intents by hand, so compare what XP touched.
    assert (replayed.xp, replayed.level, replayed.fight) == (sim.state.xp, sim.state.level, None)


def test_d080_levels_earned_in_a_fight_come_when_it_ends(force: Any) -> None:
    sim = fight(character(), "strike", foes=(BRUTE,))
    sim.emit("xp_gained", {"amount": 95, "kind": "minor", "reason": "setup"})
    level = sim.state.level
    force(Outcome.SUCCESS)
    for _ in range(3):
        if sim.state.fight is not None:
            move(sim, move="attack", target="f1", stat="vigor")
    assert sim.state.fight is None and sim.state.level > level
    ended = next(i for i, (t, _) in enumerate(sim.events) if t == "fight_ended")
    first_level = next(i for i, (t, _) in enumerate(sim.events) if t == "level_up")
    assert first_level > ended


def test_d080_grant_xp_is_refused_in_the_turn_a_fight_ends(force: Any) -> None:
    sim = fight(character(), "strike", foes=(RAT,))
    force(Outcome.SUCCESS)
    move(sim, move="attack", target="f1", stat="vigor")
    assert sim.state.fight is None
    refused = apply_tool(sim, "grant_xp", {"kind": "minor", "reason": "won the fight"})
    assert not refused.accepted and "fight" in str(refused.reason)
    assert "grant_xp" in SCRIBE_PROMPT and "fight" in SCRIBE_PROMPT.split("grant_xp", 1)[1][:200]


def test_d080_foe_xp_counts_against_the_turn_cap() -> None:
    sim = fight(character(), "strike", foes=(RAT,))
    sim.xp_this_turn = DATA.rewards.xp_per_turn_cap  # Foe XP is still paid in full (D-080 (6))...
    sim.state.fight.foes[0].hits_left = 0  # type: ignore[union-attr]
    from pantheon.engine.loot import pay_kills

    pay_kills(sim)
    assert of(sim.events, "xp_gained")[-1]["foe"] == "f1"
    assert sim.xp_this_turn > DATA.rewards.xp_per_turn_cap  # ...and leaves no room for more this turn.


# (9) Standard foes are searched twice -----------------------------------------------------------------------


def test_d080_standard_foes_roll_loot_twice_and_minions_once() -> None:
    loot = DATA.rewards.loot
    assert (loot["foe:minion"].rolls, loot["foe:standard"].rolls) == (1, 2)


# (11) to (13), (17) Talents and missed picks --------------------------------------------------------------


def test_d080_a_talent_name_is_optional() -> None:
    sim = character()
    talents.ensure_talent_offer(sim)
    talents.choose_talent(sim, sim.state.talent_offers[0])
    assert talents.unnamed(sim.state)  # It keeps its base name; nothing waits for a new one.
    summary = one_talent.summary(sim.state, sim.rules.data)
    assert summary is not None and summary["name"] == summary["base"]


def _fits(sim: Simulation, talent_id: str) -> bool:
    chosen = sim.rules.data.talent_of(talent_id)
    assert chosen is not None
    return talent_draw.fits(sim.state, sim.rules.data, chosen)


def test_d080_every_talent_offered_fits_the_characters_affinities() -> None:
    named = set(DATA.affinities.all_named())
    for seed in range(1, 41):
        sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 1)
        sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
        create_character(sim, CHOICES)  # Saltborn: tide.
        resolve_offer(sim, "drovash")
        choose_class(sim, "elementalist")
        choose_attunement(sim, "storm")
        talents.ensure_talent_offer(sim)
        offered = sim.state.talent_offers
        assert len(offered) == 3
        assert all(_fits(sim, t) for t in offered), (seed, offered)
    cold_fire = DATA.talent_of("cold_fire")
    assert cold_fire is not None and not (set(cold_fire.tags) & named) <= {"tide", "storm"}
    assert not _fits(sim, "cold_fire") and _fits(sim, "thunderhead_tide")


def test_d080_the_talent_comes_first_at_creation_before_class() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(3), RULES, 1)
    create_character(sim, CHOICES)  # A new timeline: no opening gods (D-059).
    assert sim.state.class_id is None
    assert len(sim.state.talent_offers) == 3  # Offered by creation itself, before class.


def test_d080_an_old_save_that_missed_its_level_one_skill_is_offered_it_on_load() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(3), REAL_RULES, 1)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    sim.emit("class_chosen", {"class_id": "elementalist"})  # An old save: no affinity, so no Level 1 offer,
    sim.emit("attuned", {"element": "storm"})  # and an attunement from before D-080.
    sim.emit("affinity_raised", {"affinity": "storm", "rank": 1})
    assert not sim.state.skill_offers and missed_skill_offers(sim.state, sim.rules.data) == 1
    offer_missed_picks(sim)
    assert len(sim.state.skill_offers) == 1
    assert missed_skill_offers(sim.state, sim.rules.data) == 0
    offer_missed_picks(sim)
    assert len(sim.state.skill_offers) == 1  # Once.
    sim.emit(
        "skill_gained",
        {"skill": sim.state.skill_offers[0][0], "rank": 1, "rarity": "common", "from_offer": True},
    )
    level_up(sim)
    level_up(sim)  # Level 3 makes its own offer; nothing is owed twice.
    assert missed_skill_offers(sim.state, sim.rules.data) == 0


def test_d080_a_new_elementalist_gets_its_level_one_spell_once_attuned() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(3), REAL_RULES, 1)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    choose_class(sim, "elementalist")
    choose_attunement(sim, "storm")
    assert len(sim.state.skill_offers) == 1 and missed_skill_offers(sim.state, sim.rules.data) == 0


# (14) HP after mending in the fight summary --------------------------------------------------------------


def test_d080_the_fight_summary_gives_hp_after_the_tides_mending() -> None:
    sim = oath_fight(_hurt(_sworn(), 15))
    result = apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor"})
    assert result.accepted
    ended = next(p for t, p in reversed(sim.events) if t == "exchange_ended")
    healed = ended["oath_regen"]["hp"]
    assert f"mends {healed} HP, to {sim.state.hp}" in result.data["summary"]
    assert result.data["hp"] == sim.state.hp


# (18) Odds as words -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("percent", "band"),
    [
        (5, "unlikely"),
        (34, "unlikely"),
        (35, "possible"),
        (49, "possible"),
        (50, "fair"),  # D-188 split "possible" at 50.
        (64, "fair"),
        (65, "likely"),
        (94, "likely"),
        (95, "certain"),
        (100, "certain"),
    ],
)
def test_d080_odds_bands(percent: int, band: str) -> None:
    assert odds_band(percent) == band


def test_d080_odds_show_as_words_on_previews_and_notices() -> None:
    sim = character()
    check = {"stat": "vigor", "difficulty": "routine", "challenge_tier": 1}
    assert chance(sim.state, DATA, check) == odds_words(check_preview(sim.state, DATA, check).shown or 0)
    notice = check_notice({"stat": "vigor", "outcome": "success", "chance": 59, "roll": 37})
    assert notice == "***Vigor check: fair 59%, success***"  # The number since D-237.
    assert "37" not in notice
    automatic = check_notice({"stat": "vigor", "outcome": "success", "automatic": True})
    assert automatic == "***Vigor check: certain, success, you are far above this***"
    assert reroll_notice({"outcome": "failure", "roll": 82}) == "***Rerolled: failure***"
