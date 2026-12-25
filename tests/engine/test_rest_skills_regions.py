"""D-063 (1) and D-064 (3): rest, everyday skills, Origin kits, factions, region state, G-18, G-24, G-27,
G-36, G-37 (D-065). Each test names the gap or decision it builds."""

import re
from typing import Any

import pytest

from pantheon.engine.calendar import MINUTES_PER_DAY, SHORT_REST_MINUTES
from pantheon.engine.checks import Approach, CheckRequest, Difficulty, OvercomeClaim, OvercomeKind, check_odds
from pantheon.engine.commands import (
    CharacterChoices,
    choose_attunement,
    choose_class,
    choose_profession,
    create_character,
)
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import apply_tool, tool_definitions
from pantheon.narrator.loop import SCRIBE_TOOLS
from pantheon.ui.cli.app import ledger_lines, sheet
from pantheon.world.schemas import GameData, Skill
from tests.conftest import WORLD, WORLD_DIR

assert WORLD.data is not None
DATA = WORLD.data
STATS = {"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18}


def rules(data: GameData = DATA) -> Rules:
    return Rules(data, {k: f.set_by for k, f in WORLD.flags.items() if not f.needs_npc_role})


def make(
    origin: str = "toll_ferry_orphan",
    class_id: str = "cutpurse",
    profession: str = "merchant",
    data: GameData = DATA,
    people: str = "saltborn",
) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(7), rules(data), 0)
    choices = CharacterChoices(
        name="Wren",
        people=people,
        origin=origin,
        age=20,
        flaw="Hoards small objects",
        debt="A debt",
        stats=STATS,
    )
    create_character(sim, choices)
    choose_class(sim, class_id)
    choose_profession(sim, profession)
    return sim


def turn(sim: Simulation) -> Simulation:
    """The next turn, carrying the earlier turns' events so a test can replay the whole timeline."""
    after = Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)
    after.history = [*getattr(sim, "history", []), *sim.events]  # type: ignore[attr-defined]
    return after


def call(sim: Simulation, tool: str, **args: Any) -> dict[str, Any]:
    result = apply_tool(sim, tool, args)
    assert result.accepted, result.reason
    return result.data


def refused(sim: Simulation, tool: str, **args: Any) -> str:
    before = len(sim.events)
    result = apply_tool(sim, tool, args)
    assert not result.accepted
    assert len(sim.events) == before  # A refusal changes nothing (ENG-02).
    return result.reason


def assert_replays(sim: Simulation) -> None:
    assert replay([*getattr(sim, "history", []), *sim.events]) == sim.state


# Rest (G-15, D-064 (1)): a full rest ends the next morning (D-223); a short rest about 1 hour.


def test_g15_full_rest_takes_the_night_and_refills_everything() -> None:
    sim = make()
    sim.emit("effect_applied", {"kind": "damage", "amount": 20, "source": "hazard:x", "reason": "x"})
    sim.emit("skill_spent", {"skill": "x", "pool": "mana", "cost": 10, "cooldown": 2})
    sim.emit("time_advanced", {"minutes": 16 * 60, "span": "hours", "reason": "a long day"})
    call(sim, "advance_time", span="rest", reason="an inn bed")
    assert sim.state.minutes == MINUTES_PER_DAY
    assert sim.state.wounds == 0 and sim.state.mana_spent == 0 and sim.state.cooldowns == {}
    assert_replays(sim)


def test_g15_short_rest_recovers_a_little_and_takes_an_hour() -> None:
    sim = make()
    state = sim.state
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "hazard:x", "reason": "x"})
    sim.emit("skill_spent", {"skill": "x", "pool": "mana", "cost": 30, "cooldown": 2})
    sim.emit("skill_spent", {"skill": "y", "pool": "stamina", "cost": 30, "cooldown": 0})
    sim.emit("trial_resolved", {"result": "setback"})
    before = state.minutes
    call(sim, "advance_time", span="short_rest", reason="a breather by the road")
    state = sim.state
    assert SHORT_REST_MINUTES == 60 and state.minutes - before == 60
    hp, mana, stamina = -(-state.max_hp // 10), -(-state.max_mana // 4), -(-state.max_stamina // 4)
    assert state.wounds == 30 - hp
    assert state.mana_spent == max(0, 30 - mana) and state.stamina_spent == max(0, 30 - stamina)
    assert state.cooldowns == {"x": 2}  # A short rest ends nothing that lasts until the next rest.
    assert state.trial_recovery
    assert state.short_rests == 1
    assert any("Short rest" in line for line in ledger_lines(sim.events))
    assert_replays(sim)


def test_g15_at_most_two_short_rests_between_full_rests() -> None:
    sim = make()
    sim.emit("effect_applied", {"kind": "damage", "amount": 40, "source": "hazard:x", "reason": "x"})
    call(sim, "advance_time", span="short_rest", reason="one")
    sim = turn(sim)
    call(sim, "advance_time", span="short_rest", reason="two")
    sim = turn(sim)
    assert "short rests between full rests" in refused(sim, "advance_time", span="short_rest", reason="three")
    call(sim, "advance_time", span="rest", reason="a night at the shrine")
    assert sim.state.short_rests == 0
    sim = turn(sim)
    call(sim, "advance_time", span="short_rest", reason="again")
    assert_replays(sim)


def test_g15_full_rest_with_nothing_to_heal_still_resets_short_rests() -> None:
    sim = make()
    sim.emit("effect_applied", {"kind": "damage", "amount": 5, "source": "hazard:x", "reason": "x"})
    call(sim, "advance_time", span="short_rest", reason="one")
    sim = turn(sim)
    assert sim.state.wounds == 0
    call(sim, "advance_time", span="rest", reason="sleep")
    assert sim.state.short_rests == 0


def test_g15_no_short_rest_in_a_fight() -> None:
    sim = make()
    call(
        sim,
        "start_fight",
        foes=[{"name": "Rat", "tier": 1, "threat": "minion", "person": True}],
        reason="rats",
    )
    refused(sim, "advance_time", span="short_rest", reason="no")


# Everyday skills (G-13, G-14): ten mundane skills that are also the check categories.


def _canon_everyday() -> list[str]:
    text = (WORLD_DIR / "power_tiers.md").read_text(encoding="utf-8")
    line = next(t for t in text.splitlines() if t.startswith("**Everyday skills**"))
    return re.findall(r"\*\*(\w+)\*\* \(", line)


def test_g13_everyday_skills_match_power_tiers() -> None:
    names = _canon_everyday()
    assert len(names) == 10
    assert [s.name for s in DATA.everyday_skills] == names
    assert [s.id for s in DATA.everyday_skills] == [n.lower() for n in names]


def test_g14_every_origin_skill_is_an_everyday_skill() -> None:
    everyday = {s.id for s in DATA.everyday_skills}
    assert {o.skill for o in DATA.origins.origins} <= everyday


def test_g14_a_check_records_its_category() -> None:
    sim = make()
    call(sim, "request_check", stat="agility", difficulty="routine", challenge_tier=1, category="athletics")
    assert sim.events[-1][1]["category"] == "athletics"
    sim = turn(sim)
    call(sim, "request_check", stat="presence", difficulty="routine", challenge_tier=1, skill="streetwise")
    assert sim.events[-1][1]["category"] == "streetwise"  # An everyday skill is its own category.
    sim = turn(sim)
    assert "category" in refused(
        sim, "request_check", stat="agility", difficulty="routine", challenge_tier=1, category="juggling"
    )


def test_g14_kitcraft_adds_ten_on_craft_checks_only() -> None:
    sim = make(class_id="hearthwright")
    call(sim, "request_check", stat="intellect", difficulty="routine", challenge_tier=1, category="craft")
    assert sim.events[-1][1]["bonuses"] == [["Kitcraft", 10]]
    sim = turn(sim)
    call(sim, "request_check", stat="intellect", difficulty="routine", challenge_tier=1, category="lore")
    assert "bonuses" not in sim.events[-1][1]


def test_g14_the_category_is_described_from_data() -> None:
    definition = next(d for d in tool_definitions(DATA) if d["name"] == "request_check")
    assert "survival" in definition["input_schema"]["properties"]["category"]["description"]


# Origin kits (G-25).


@pytest.mark.parametrize(
    ("origin", "kit"),
    [
        ("ledger_clerk", {"dagger": 1, "healing_tonic": 1}),
        ("toll_ferry_orphan", {"dagger": 1, "rope": 1, "healing_tonic": 1}),
        ("shrine_sweeper", {"healing_tonic": 2}),
    ],
)
def test_g25_origin_kit_is_carried_from_creation(origin: str, kit: dict[str, int]) -> None:
    sim = make(origin=origin)
    assert sim.state.inventory == kit
    assert sim.state.equipped == ({"weapon": "dagger"} if "dagger" in kit else {})
    assert_replays(sim)


def test_g25_story_items_are_kept_as_keepsakes() -> None:
    state = make(origin="shrine_sweeper").state
    assert state.keepsakes == ["a shuttered lantern", "candle stubs"]
    assert "Keepsakes: a shuttered lantern, candle stubs" in str(sheet(state, WORLD).renderable)


def test_g25_kits_match_protagonist_seed() -> None:
    text = (WORLD_DIR / "protagonist_seed.md").read_text(encoding="utf-8").lower()
    for origin in DATA.origins.origins:
        assert origin.name.lower() in text
        for keepsake in origin.keepsakes:
            assert keepsake in text


# Factions (G-28): the eight factions of world/factions.md are the Standing list.


def test_g28_factions_match_factions_md() -> None:
    text = (WORLD_DIR / "factions.md").read_text(encoding="utf-8")
    headings = re.findall(r"^### (.+?)(?: \(.*\))?$", text, re.M)
    assert [f.name for f in DATA.factions] == headings
    assert len(DATA.factions) == 8


def test_g28_faction_ids_cover_origin_standing_and_gods_and_regions_exist() -> None:
    ids = set(DATA.faction_ids())
    for origin in DATA.origins.origins:
        assert set(origin.standing) <= ids
    gods = set(DATA.god_ids())
    regions = {r.id for r in DATA.regions.regions}
    for faction in DATA.factions:
        assert set(faction.gods) <= gods
        assert faction.region is None or faction.region in regions


# Region state (G-40).


def test_g40_the_character_starts_in_the_ford_reaches() -> None:
    state = make().state
    assert state.region == "ford_reaches" and state.place is None


def test_g40_travel_moves_the_region_and_its_tier_cap_follows() -> None:
    sim = make()
    strong = {"name": "Captain Ada Varn", "role": "wall captain", "tier": 4, "disposition": "wary"}
    assert "Tier 3" in refused(sim, "introduce_npc", **strong)
    call(sim, "travel_to", place="long_wall", reason="four days north")
    assert sim.state.region == "hale_plains" and sim.state.place == "long_wall"
    call(sim, "introduce_npc", **strong)  # The Hale Plains name no cap.
    assert any("Arrived" in line for line in ledger_lines(sim.events))
    assert_replays(sim)


def test_g40_travel_to_a_known_invented_place_and_refusals() -> None:
    sim = make()
    call(
        sim,
        "introduce_location",
        name="The Drowned Cellar",
        region="ford_reaches",
        description="A flooded cellar under the old mill.",
    )
    sim = turn(sim)
    call(sim, "travel_to", place="The Drowned Cellar", reason="down the stair")
    assert sim.state.place == "drowned_cellar"
    sim = turn(sim)
    assert "already" in refused(sim, "travel_to", place="drowned_cellar", reason="again")
    assert "no known place" in refused(sim, "travel_to", place="atlantis", reason="?")
    call(
        sim,
        "start_fight",
        foes=[{"name": "Rat", "tier": 1, "threat": "minion", "person": True}],
        reason="rats",
    )
    refused(sim, "travel_to", place="cinder_ford", reason="run")


def test_g40_scribe_offers_the_new_tools() -> None:
    assert {"travel_to", "train", "cure_injury", "sell_shard"} <= set(SCRIBE_TOOLS)
    assert {"travel_to", "train", "cure_injury", "sell_shard"} <= {d["name"] for d in tool_definitions()}


# G-24: an Overcome Condition helps any approach, not only force.


def _far_above(approach: Approach, overcome: OvercomeClaim | None) -> CheckRequest:
    return CheckRequest(Difficulty.ROUTINE, 35, 0, 1, 5, approach, overcome)


def test_g24_overcome_condition_helps_any_approach() -> None:
    terrain = OvercomeClaim(OvercomeKind.TERRAIN)
    other = check_odds(_far_above(Approach.OTHER, terrain))
    force = check_odds(_far_above(Approach.FORCE, terrain))
    assert (other.chance, other.overcome_applied) == (20, True)
    assert (force.chance, force.overcome_applied) == (20, True)
    plain = check_odds(_far_above(Approach.OTHER, None))
    assert (plain.chance, plain.overcome_applied) == (-20, False)


# G-18: a Rare or better Life skill, or a Rare or better healing profession skill, cures an Injury.

MENDING = Skill(id="mending_light", name="Mending Light", affinity="life", rarity="rare")
SPARK = Skill(id="spark", name="Spark", affinity="flame", rarity="rare")
DATA_WITH_SKILLS = DATA.model_copy(update={"skills": (*DATA.skills, MENDING, SPARK)})


def _injured(profession: str = "merchant") -> Simulation:
    sim = make(profession=profession, data=DATA_WITH_SKILLS)
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "overspent"})
    return sim


def test_g18_rare_life_skill_cures_an_injury_and_restores_the_stat() -> None:
    sim = _injured()
    agility = sim.state.stats["agility"]
    sim.emit("skill_gained", {"skill": "mending_light", "rank": 1, "rarity": "rare"})
    call(sim, "cure_injury", skill="mending_light", reason="the light knits the tendon")
    assert sim.state.injuries == [] and sim.state.stats["agility"] == agility + 10
    assert any("Injury cured" in line for line in ledger_lines(sim.events))
    assert_replays(sim)


def test_g18_physician_with_rare_medicine_cures() -> None:
    sim = _injured(profession="physician")
    sim.emit("skill_gained", {"skill": "medicine", "rank": 1, "rarity": "rare"})
    call(sim, "cure_injury", skill="medicine", reason="splint and salve")
    assert sim.state.injuries == []


@pytest.mark.parametrize(
    ("skill", "rarity", "profession", "why"),
    [
        ("mending_light", "uncommon", "merchant", "Rare"),
        ("spark", "rare", "merchant", "Life"),
        ("medicine", "rare", "merchant", "Life"),
        ("lockpicking", "rare", "merchant", "not on the sheet"),
    ],
)
def test_g18_other_skills_do_not_cure(skill: str, rarity: str, profession: str, why: str) -> None:
    sim = _injured(profession)
    if skill != "lockpicking":
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": rarity})
    assert why in refused(sim, "cure_injury", skill=skill, reason="try")


def test_g18_no_injury_or_bad_index_is_refused() -> None:
    sim = make(data=DATA_WITH_SKILLS)
    sim.emit("skill_gained", {"skill": "mending_light", "rank": 1, "rarity": "rare"})
    assert "no Injury" in refused(sim, "cure_injury", skill="mending_light", reason="x")
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "x"})
    assert "no Injury" in refused(sim, "cure_injury", skill="mending_light", injury=3, reason="x")


# G-27: training takes in-world time and gives progress toward one skill's next rank plus a little XP.


def test_g27_training_an_everyday_skill_from_nothing() -> None:
    sim = make()
    points = DATA.rewards.training.points_per_rank
    before, xp = sim.state.minutes, sim.state.xp
    result = call(sim, "train", skill="athletics", days=points, reason="drills with the ferrymen")
    assert result["rank"] == 1 and sim.state.skills["athletics"] == 1
    assert sim.state.minutes - before == points * MINUTES_PER_DAY
    assert sim.state.xp > xp
    assert sim.state.skill_progress.get("athletics", 0) == 0
    assert any("Trained" in line for line in ledger_lines(sim.events))
    assert_replays(sim)


def test_g27_progress_carries_between_sessions_and_rank_two_costs_more() -> None:
    sim = make()
    points = DATA.rewards.training.points_per_rank
    call(sim, "train", skill="streetwise", days=points, reason="a week of listening")
    assert sim.state.skills["streetwise"] == 1 and sim.state.skill_progress["streetwise"] == points
    sim = turn(sim)
    call(sim, "train", skill="streetwise", days=points, reason="more")
    assert sim.state.skills["streetwise"] == 2 and sim.state.skill_progress.get("streetwise", 0) == 0
    sim = turn(sim)
    assert "cap" in refused(sim, "train", skill="streetwise", days=1, reason="past the Tier 1 cap")
    assert_replays(sim)


def test_g27_training_refusals() -> None:
    sim = make()
    assert "not on the sheet" in refused(sim, "train", skill="fireball", days=1, reason="x")
    assert "days" in refused(sim, "train", skill="lore", days=0, reason="x")
    call(sim, "train", skill="lore", days=1, reason="one day")
    assert "once" in refused(sim, "train", skill="lore", days=1, reason="again")
    sim = turn(sim)
    call(
        sim,
        "start_fight",
        foes=[{"name": "Rat", "tier": 1, "threat": "minion", "person": True}],
        reason="rats",
    )
    refused(sim, "train", skill="lore", days=1, reason="mid-fight")


def test_g27_training_respects_the_affinity_cap() -> None:
    sim = make(data=DATA_WITH_SKILLS)
    sim.emit("skill_gained", {"skill": "spark", "rank": 1, "rarity": "rare"})
    assert "cap" in refused(sim, "train", skill="spark", days=1, reason="no Flame rank")


# G-36: attuning grants rank 1 in the element's affinity if the character has none.


def test_g36_attuning_grants_rank_one_in_the_element() -> None:
    sim = make(class_id="elementalist", profession="scribe")
    assert sim.state.affinities.get("storm", 0) == 0
    choose_attunement(sim, "storm")
    assert sim.state.affinities["storm"] == 1
    assert_replays(sim)


def test_g36_attuning_keeps_a_higher_rank() -> None:
    sim = make(class_id="elementalist", profession="scribe")
    sim.emit("affinity_raised", {"affinity": "tide", "rank": 2})
    choose_attunement(sim, "tide")
    assert sim.state.affinities["tide"] == 2
    assert [t for t, _ in sim.events].count("affinity_raised") == 1


# G-37: the Tallyhouse buys shards and fragments at half the list price.


def _with_shards(*shards: dict[str, Any]) -> Simulation:
    sim = make(profession="smith")  # Not a merchant: the Haggler perk pays 60 % (D-123).
    for shard in shards:
        base = {"kind": "skill", "target": "spark", "rarity": "common", "fragment": False}
        sim.emit("shard_gained", {**base, **shard})
    return sim


@pytest.mark.parametrize(
    ("shard", "paid_cp"),
    [
        ({"fragment": True}, 1000),  # A fragment lists at 20 sp (D-150).
        ({}, 5000),  # A Common shard lists at 1 gp.
        ({"rarity": "uncommon"}, 25_000),
        ({"rarity": "rare"}, 120_000),  # About 24 gp; larger than a turn's coin, and still paid.
    ],
)
def test_g37_tallyhouse_pays_half_the_list_price(shard: dict[str, Any], paid_cp: int) -> None:
    sim = _with_shards(shard)
    purse = sim.state.purse_cp
    call(sim, "sell_shard", index=0, reason="the Tallyhouse buyer")
    assert sim.state.purse_cp - purse == paid_cp and sim.state.shards == []
    assert_replays(sim)


def test_g37_unsellable_shards_are_refused() -> None:
    sim = _with_shards({"rarity": "epic"}, {"rarity": "uncommon", "fragment": True})
    assert "not sold" in refused(sim, "sell_shard", index=0, reason="x")
    assert "not sold" in refused(sim, "sell_shard", index=1, reason="x")
    assert "no such shard" in refused(sim, "sell_shard", index=5, reason="x")


# D-064 (3): the Codex tab reads the god lines.


def test_d064_codex_gods_carry_their_public_line() -> None:
    from pantheon.ui.cli.session import god_codex_lines

    lines = god_codex_lines(WORLD)
    assert set(lines) == set(DATA.god_ids())
    assert lines["kaul"].startswith("war, forge and endurance")


def test_g36_only_an_attuned_class_chooses_an_element() -> None:
    with pytest.raises(Rejected):
        choose_attunement(make(), "storm")  # Only a class with attunements chooses one.
