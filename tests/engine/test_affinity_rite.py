"""MA.S1: the rite and the affinity ruleset (docs/specs/affinity-magic.md J1, J2; D-136)."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, talent_draw, trials
from pantheon.engine.combat import _die
from pantheon.engine.commands import CharacterChoices, choose_class, create_character
from pantheon.engine.loot import roll_loot
from pantheon.engine.progression import level_up, offer_skills, pick_skill, random_skill_shard
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, apply_event, xp_to_next
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import ledger_lines, main
from tests.conftest import WORLD, made_once
from tests.trial_scene import open_trial, step

assert WORLD.data is not None
DATA = WORLD.data
RULES = Rules(DATA, {k: f.set_by for k, f in WORLD.flags.items()})
STATS = {"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18}
NAMED = set(DATA.affinities.all_named())
SKILLS = {s.id: s for s in DATA.skills}


def _choices(**changes: Any) -> CharacterChoices:
    base: dict[str, Any] = {
        "name": "Wren",
        "people": "saltborn",
        "origin": "toll_ferry_orphan",
        "age": 20,
        "flaw": "Hoards small objects",
        "debt": "A name owed",
        "stats": STATS,
        "ruleset": "affinity",
    }
    return CharacterChoices(**(base | changes))


# The tests that build on this file's character count on its waking Water and a plain Frost. Each affinity
# that opens (MF15) moves the dice: then change this one number, and `ROLLED`, to a seed that passes here.
SEED = 1100


def made(seed: int = SEED, **changes: Any) -> Simulation:
    return made_once(("made", seed, repr(sorted(changes.items()))), RULES, lambda: _made(seed, **changes))


def _made(seed: int, **changes: Any) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
    create_character(sim, _choices(**changes))
    return sim


def from_before(sim: Simulation) -> Simulation:
    """The same character as if made before D-214: the free everyday skills, and what rests offered then."""
    state = sim.state
    state.one_start = False
    for name in state.affinities:
        affinity.grant_kit(sim, name)
    state.style_offered = []
    for name in sorted(state.affinities):
        rows = DATA.affinity_rules
        state.style_offered += [name] * (name in rows.style_offer) + [f"{name}:2"] * (
            name in rows.second_offer
        )
    return sim


def affinity_picks(state: GameState) -> list[list[str]]:
    """The starting picks that the affinities bring. A Human has one more, always the last (D-309)."""
    offers = state.skill_offers
    if state.people != "humans":
        assert state.people_offer is None
        return offers
    assert offers[-1] == state.people_offer
    return offers[:-1]


def _awake(state: GameState) -> set[str]:
    return set(state.affinities)


def test_mas1_rite_wakes_two_affinities() -> None:
    sim = made()
    state, rules = sim.state, DATA.affinity_rules
    assert state.ruleset == "affinity" and affinity.on(state)
    assert set(state.affinity_values) == NAMED  # Every named affinity; never the sealed slot.
    assert len(NAMED - set(DATA.affinities.later)) == 19 and state.affinity_start == state.affinity_values
    low, high = rules.rite.innate
    assert low <= state.affinity_values["tide"] <= high  # Saltborn: Water is innate.
    others = {a: v for a, v in state.affinity_values.items() if a != "tide" and v >= rules.awake_at}
    assert len(others) == 1
    (second,) = others
    assert second in DATA.affinities.basic
    assert rules.rite.second[0] <= others[second] <= rules.rite.second[1]
    assert _awake(state) == {"tide", second}
    for rare in DATA.affinities.rare:
        assert state.affinity_values[rare] <= rules.rite.hidden_rare[1]
    # One offer of up to three Common skills for each awake affinity.
    assert len(state.skill_offers) == 2
    for offer in state.skill_offers:
        assert 1 <= len(offer) <= 3
        for skill_id in offer:
            skill = SKILLS[skill_id]
            assert skill.rarity == "common" and skill.affinity in {"tide", second}
    assert {SKILLS[o[0]].affinity for o in state.skill_offers} == {"tide", second}
    pick_skill(sim, state.skill_offers[0][0])
    assert len(state.skill_offers) == 1


def test_mas1_no_class_due() -> None:
    sim = made()
    state = sim.state
    assert state.level == 1 and state.class_id is None
    assert not state.needs_class
    with pytest.raises(Rejected):
        choose_class(sim, "wayfinder")
    while state.skill_offers:
        pick_skill(sim, state.skill_offers[0][0])
    offer_skills(sim)
    assert state.skill_offers == []  # No class offer at Level 1, 3, 5, 7 or 9.
    sim.emit("xp_gained", {"amount": xp_to_next(1), "kind": "milestone", "reason": "setup"})
    level_up(sim)
    assert state.level == 2 and not state.path_offers and not state.skill_offers


def test_mas1_level_gains_follow_the_top_affinities() -> None:
    sim = made()
    state, rules = sim.state, DATA.affinity_rules
    top = sorted(affinity.awake(state).items(), key=lambda kv: (-kv[1], kv[0]))
    gains = affinity.stat_gains(state, DATA)
    table = DATA.rewards.level_gains
    first, second = rules.stat_of[top[0][0]], rules.stat_of[top[1][0]]
    if first == second:
        assert gains == {first: table.primary + table.secondary}
    else:
        assert gains == {first: table.primary, second: table.secondary}
    before = dict(state.stats)
    sim.emit("xp_gained", {"amount": xp_to_next(1), "kind": "milestone", "reason": "setup"})
    level_up(sim)
    assert {s: state.stats[s] - before[s] for s in gains} == gains


def test_mas1_unwritten_refused() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    with pytest.raises(Rejected, match="no Unwritten road"):
        create_character(sim, _choices(unwritten=True))
    assert sim.events == []


@pytest.mark.parametrize("seed", [1, 2])
def test_mas1_ranks_follow_values(seed: int) -> None:
    sim = made(seed, people="humans", people_stat="vigor", innate_affinity="flame")
    rules = DATA.affinity_rules
    state = GameState()
    for type_, payload in sim.events:
        apply_event(state, type_, payload)
        for a, value in state.affinity_values.items():
            if value < rules.awake_at:
                assert a not in state.affinities
            elif a in state.affinities:
                assert state.affinities[a] == affinity.band(rules, value)
    assert state.affinities and set(state.affinities) == _awake(sim.state)


def test_mas1_rite_same_seed_same_values() -> None:
    assert made(5).state.affinity_values == made(5).state.affinity_values


def test_mas1_hidden_values_not_shown(tmp_path: Path, capsys: Any) -> None:
    sim = made(3)
    state = sim.state
    awake = _awake(state)
    hidden = NAMED - awake
    assert len(hidden) >= 17
    view = state_view(state, DATA)
    assert set(view["affinities"]) == awake
    assert set(view["affinity_values"]) == awake
    assert view["affinity_values"] == {a: state.affinity_values[a] for a in awake}
    rite = [p for t, p in sim.events if t == "affinity_values_set"]
    (line,) = [ln for ln in ledger_lines([("affinity_values_set", rite[0])], DATA) if "Ledger reads" in ln]
    for a in hidden:
        assert DATA.affinities.label(a) not in line
    for a in awake:
        assert f"{DATA.affinities.label(a)} {state.affinity_values[a]}" in line
    # The screen JSON, through `session create` and `session screen`.
    db, cfg, out = tmp_path / "g.db", tmp_path / "none.toml", tmp_path / "screen.json"
    base = ["session", "--db", str(db), "--config", str(cfg)]
    create = ["create", "--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan"]
    assert main([*base, *create, "--seed", "3", "--ruleset", "affinity"]) == 0
    assert main([*base, "screen", str(out)]) == 0
    capsys.readouterr()
    screen = json.loads(out.read_text(encoding="utf-8"))
    labels = {DATA.affinities.label(a) for a in awake}
    assert set(screen["affinities"]) == labels and set(screen["affinity_values"]) == labels
    assert screen["ruleset"] == "affinity"


def test_mas1_class_ruleset_is_unchanged() -> None:
    sim = made(ruleset="classes")
    state = sim.state
    assert state.ruleset == "classes" and not affinity.on(state)
    assert state.affinity_values == {} and state.affinities == {"tide": 1}
    assert state.needs_class
    assert "affinity_values_set" not in [t for t, _ in sim.events]


# Readers of `class_id` that change behaviour on the affinity ruleset (spec, Build rules).


def test_mas1_talent_tags_use_awake_affinities() -> None:
    sim = made()
    assert DATA.talents is not None
    awake, named = _awake(sim.state), set(DATA.affinities.all_named())
    tagged = [t for t in DATA.talents.talents if set(t.tags) & named and t.kind == "innate"]
    assert tagged
    for t in tagged:
        assert talent_draw.fits(sim.state, DATA, t) == bool(set(t.tags) & awake), t.id


def test_mas1_reckoning_takes_back_affinity_gains() -> None:
    sim = made()
    state = sim.state
    sim.emit("xp_gained", {"amount": xp_to_next(1), "kind": "milestone", "reason": "setup"})
    level_up(sim)
    gains = affinity.stat_gains(state, DATA)
    sim.emit("reckoning", {"count": 2})
    _die(sim)  # The third Reckoning takes a level back.
    (lost,) = [p for t, p in sim.events if t == "level_lost"]
    assert lost["losses"] == gains


def test_mas1_a_trial_needs_no_class_and_offers_the_top_affinity_stat() -> None:
    sim = made()
    state = sim.state
    while state.level < 10:
        sim.emit("xp_gained", {"amount": xp_to_next(state.level), "kind": "milestone", "reason": "setup"})
        level_up(sim)
        while state.skill_offers:
            pick_skill(sim, state.skill_offers[0][0])
    sim.emit("xp_gained", {"amount": xp_to_next(10), "kind": "milestone", "reason": "setup"})
    assert state.trial_ready
    open_trial(sim)
    assert trials.ensure(sim)  # The three best stats, so the affinity's own is among them.
    stats = [a.check["stat"] for a in state.suggested if a.check is not None]
    assert affinity.primary_stat(state, DATA) in stats
    while state.in_trial:
        step(sim)
    assert not state.needs_evolution


def test_mas1_event_fold_round_trip() -> None:
    sim = made()
    replayed = GameState()
    for type_, payload in sim.events:
        apply_event(replayed, type_, payload)
    assert replayed == sim.state


# Spirit at creation (MP.S2, play-types.md J4; D-180) --------------------------------------------------------

ROLLED = {  # The rite of `SEED`.
    "flame": 4, "frost": 11, "tide": 28, "storm": 1, "wind": 0, "stone": 2, "iron": 3, "growth": 2,
    "beast": 3, "light": 6, "shadow": 7, "life": 0, "death": 0, "mind": 8, "song": 4, "force": 7,
    "poison": 9, "sand": 7, "binding": 0, "space": 2, "blood": 2, "spirit": 2, "arcane": 4,
    "illusion": 1, "conjuring": 2, "summoning": 2, "time": 1,
}  # fmt: skip


def test_rolled_second_is_unchanged() -> None:
    assert made().state.affinity_values == ROLLED


CHOOSABLE = ("spirit", "blood", "space", "binding")  # First or second (D-247); loot opens each one held.


def test_every_rare_affinity_may_be_chosen() -> None:
    rare, later = set(DATA.affinities.rare), set(DATA.affinities.later)  # MF15's join as each opens (D-247).
    assert set(DATA.affinity_rules.choosable_rare) == rare and set(CHOOSABLE) == rare - later


@pytest.mark.parametrize("chosen", CHOOSABLE)
def test_a_rare_affinity_can_be_the_second(chosen: str) -> None:
    state, rules = made(second_affinity=chosen).state, DATA.affinity_rules
    values = state.affinity_values
    assert _awake(state) == {"tide", chosen}
    assert rules.rite.second[0] <= values[chosen] <= rules.rite.second[1]
    assert values["frost"] <= rules.rite.hidden_basic[1] < rules.awake_at  # The rolled one stays hidden.
    same = NAMED - {chosen, "frost"}  # The dice fall the same for everything else.
    assert {a: values[a] for a in same} == {a: ROLLED[a] for a in same}
    assert {SKILLS[o[0]].affinity for o in state.skill_offers} == {"tide", chosen}
    assert all(SKILLS[s].affinity == chosen for s in state.skill_offers[1])
    assert not set(DATA.affinity_kits[chosen]) & set(state.skills)  # Towns teach those (D-214).


@pytest.mark.parametrize(
    ("changes", "why"),
    [
        ({"second_affinity": "tide"}, "other than the first"),  # The people's own (D-247).
        ({"second_affinity": "margin"}, "rolled, or one of: flame"),
        ({"second_affinity": "spirit", "ruleset": "classes"}, "only on the affinity ruleset"),
        ({"second_affinity": "blood", "ruleset": "classes"}, "only on the affinity ruleset"),
    ],
)
def test_a_second_affinity_is_refused(changes: dict[str, Any], why: str) -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    with pytest.raises(Rejected, match=why):
        create_character(sim, _choices(**changes))
    assert sim.events == []


def _found(sim: Simulation) -> set[str]:
    """The affinities of 800 searches' fragments, on one seed's loot dice."""
    table = next(t for t, e in DATA.rewards.loot.items() if any(not (x.coin_cp or x.item) for x in e.entries))
    for _ in range(800):
        roll_loot(sim, table, "test")
    return {p["target"] for t, p in sim.events if t == "shard_gained"}


@pytest.mark.parametrize("chosen", CHOOSABLE)
def test_awake_rare_affinity_drops_shards(chosen: str) -> None:
    basic = set(DATA.affinities.basic)
    sim = made(second_affinity=chosen)
    assert _found(sim) == basic | {chosen}
    taught = {random_skill_shard(sim, chosen, r, "test") for r in ("common", "uncommon") for _ in range(60)}
    assert {SKILLS[s].affinity for s in taught if s} == {chosen}
    other = next(a for a in CHOOSABLE if a != chosen)  # One not held gives a basic affinity's skill.
    assert SKILLS[str(random_skill_shard(sim, other, "common", "test"))].affinity in basic


def test_loot_without_spirit_is_unchanged() -> None:
    """The same dice find the same things as with no second affinity to choose, on either ruleset."""
    closed = DATA.model_copy(
        update={"affinity_rules": DATA.affinity_rules.model_copy(update={"choosable_rare": ()})}
    )
    for ruleset in ("classes", "affinity"):
        events = []
        for data in (DATA, closed):
            sim = Simulation(GameState(), RngStreams.from_seed(1), replace(RULES, data=data), 0)
            create_character(sim, _choices(ruleset=ruleset))
            if ruleset == "classes":  # Spirit by another road, on the class rules, finds none either.
                sim.state.affinities["spirit"] = 1
            basic = DATA.affinities.basic_on(affinity_rules=ruleset == "affinity")
            assert _found(sim) == set(basic)
            events.append([p for t, p in sim.events if t == "shard_gained"])
        assert events[0] == events[1]


# Three or four affinities at the start, and the wild rite (D-194) -------------------------------------------

NEVER = 10**9


def with_odds(
    seed: int = 1, more: int = NEVER, rare: int = NEVER, strong: int = NEVER, **changes: Any
) -> Simulation:
    """A character made with these one-in-N odds in place of the table's, so a test needs no lucky seed."""
    table = DATA.affinity_rules
    extra = table.rite.extra.model_copy(update={"more_one_in": more, "rare_one_in": rare})
    rite = table.rite.model_copy(update={"extra": extra, "strong_one_in": strong})
    data = DATA.model_copy(update={"affinity_rules": table.model_copy(update={"rite": rite})})
    sim = Simulation(GameState(), RngStreams.from_seed(seed), replace(RULES, data=data), 0)
    create_character(sim, _choices(**changes))
    return sim


HUMAN: dict[str, Any] = {"people": "humans", "people_stat": "vigor"}
WILD: dict[str, Any] = {**HUMAN, "rite": "wild"}


def test_d194_the_odds_table() -> None:
    extra = DATA.affinity_rules.rite.extra
    assert (extra.more_one_in, extra.rare_one_in) == (4, 10)


@pytest.mark.parametrize("changes", [{"innate_affinity": "flame", **HUMAN}, WILD])
def test_d194_a_third_wakes(changes: dict[str, Any]) -> None:
    more = NEVER if "rite" in changes else 1  # A wild rite never asks the first odds.
    sim = with_odds(more=more, **changes)
    state, rite = sim.state, DATA.affinity_rules.rite
    awake = affinity.awake(state)
    assert len(awake) == 3 and awake.keys() <= set(DATA.affinities.basic)
    strong, *faint = sorted(awake.values(), reverse=True)
    assert rite.innate[0] <= strong <= rite.innate[1]
    assert all(rite.second[0] <= v <= rite.second[1] for v in faint)
    hidden = {a: v for a, v in state.affinity_values.items() if a not in awake}
    assert set(state.affinity_values) == NAMED and state.affinity_start == state.affinity_values
    assert all(v < DATA.affinity_rules.awake_at for v in hidden.values())
    # The Ledger names every one, and each brings one pick and nothing free (D-214).
    (told,) = [p["awake"] for t, p in sim.events if t == "affinity_values_set"]
    assert told == awake
    for a in awake:
        assert not set(DATA.affinity_kits[a]) & set(state.skills)
    assert sorted(str(SKILLS[o[0]].affinity) for o in affinity_picks(state)) == sorted(awake)


def test_d194_the_usual_rite_mostly_wakes_two() -> None:
    assert len(with_odds().state.affinities) == 2


def test_d194_an_extra_may_be_rare() -> None:
    state = with_odds(more=1, rare=1, innate_affinity="flame", **HUMAN).state
    rare = set(state.affinities) & set(DATA.affinities.rare)
    assert len(rare) == 1 and "flame" in state.affinities


def test_d194_extras_come_on_top_of_a_chosen_spirit() -> None:
    state = with_odds(more=1, second_affinity="spirit").state
    assert {"tide", "spirit"} < _awake(state) and len(state.affinities) == 3


def test_d194_a_wild_rite_rolls_the_innate_affinity_from_the_peoples_list() -> None:
    def innate(seed: int, people: str) -> str:
        values = with_odds(seed, people=people, rite="wild").state.affinity_values
        return max(values, key=lambda a: values[a])

    assert {innate(seed, "stonekin") for seed in range(12)} == {"stone", "iron"}
    assert innate(1, "saltborn") == "tide"  # One choice is no choice.


@pytest.mark.parametrize(
    ("changes", "why"),
    [
        ({**WILD, "innate_affinity": "flame"}, "a wild rite rolls every affinity"),
        ({**WILD, "second_affinity": "spirit"}, "a wild rite rolls every affinity"),
        ({**WILD, "ruleset": "classes"}, "only on the affinity ruleset"),
    ],
)
def test_d194_a_wild_rite_refuses_a_choice(changes: dict[str, Any], why: str) -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    with pytest.raises(Rejected, match=why):
        create_character(sim, _choices(**changes))
    assert sim.events == []


def test_d194_a_wild_rite_same_seed_same_character() -> None:
    assert made(5, **WILD).events == made(5, **WILD).events


def test_d194_four_awake_leave_no_room_until_tier_3() -> None:
    """A character made before D-217 could start with four, and keeps them."""
    sim = with_odds(more=1)
    state = sim.state
    fourth = next(a for a in DATA.affinities.basic if a not in state.affinities)
    sim.emit("affinity_woke", {"affinity": fourth, "value": 12, "rank": 1, "reason": "rite"})
    born = _awake(state)
    assert len(born) == 4
    hidden = next(a for a in DATA.affinities.basic if a not in born)
    affinity.raise_value(sim, hidden, 100, "shard")
    assert state.affinity_values[hidden] >= DATA.affinity_rules.awake_at
    for level in (1, 20):  # Tiers 1 and 2.
        state.level = level
        affinity.maybe_wake(sim, "tier")
        assert _awake(state) == born
    assert affinity.room_at(state, DATA.affinity_rules) == 3  # What the Affinities card says.
    state.level = 21
    assert state.tier == 3
    assert affinity.room_at(state, DATA.affinity_rules) is None
    affinity.maybe_wake(sim, "tier")
    assert _awake(state) == born | {hidden}


def test_d194_a_rare_one_awake_from_birth_drops_shards() -> None:
    sim = with_odds(more=1, rare=1, innate_affinity="flame", **HUMAN)
    (rare,) = _awake(sim.state) & set(DATA.affinities.rare)
    assert _found(sim) == set(DATA.affinities.basic) | {rare}


# At most three at the start, and more than one strong (D-217) ----------------------------------------------

KINDS: list[dict[str, Any]] = [
    {"innate_affinity": "flame", **HUMAN},
    WILD,
    {"innate_affinity": "flame", **HUMAN, "rite": "twin"},
]


def strong(sim: Simulation) -> int:
    return sum(affinity.is_strong(DATA.affinity_rules, v) for v in affinity.awake(sim.state).values())


def test_d217_a_strong_affinity_opens_uncommon_skills_and_rank_2() -> None:
    rules = DATA.affinity_rules
    low, high = rules.rite.strong
    assert low == rules.rarity_gate["uncommon"] and affinity.band(rules, low) == 2
    assert affinity.is_strong(rules, low) and not affinity.is_strong(rules, low - 1)
    assert high == rules.rite.innate[1] <= rules.value_cap_by_tier[0]


@pytest.mark.usefixtures("uncounted")
@pytest.mark.parametrize("changes", KINDS)
def test_d217_no_ordinary_start_wakes_more_than_three_and_each_may_have_two_strong(
    changes: dict[str, Any],
) -> None:
    sims = [made(seed, **changes) for seed in range(1, 201)]
    assert max(len(s.state.affinities) for s in sims) <= 3
    assert any(strong(s) >= 2 for s in sims)


def test_d217_every_affinity_after_the_first_may_come_out_strong() -> None:
    low, high = DATA.affinity_rules.rite.strong
    for seed in range(1, 20):
        values = affinity.awake(with_odds(seed, more=1, strong=1, second_affinity="space").state)
        assert len(values) == 3
        assert all(low <= v <= high for a, v in values.items() if a != "tide")  # Water is the first.


def test_d217_the_strong_dice_fall_last() -> None:
    """Who wakes, and every other value, is what the same dice gave without them."""
    plain, lucky = (with_odds(4, more=1, strong=n).state for n in (NEVER, 1))
    assert _awake(plain) == _awake(lucky)
    later = _awake(plain) - {"tide"}
    assert all(plain.affinity_values[a] == lucky.affinity_values[a] for a in NAMED - later)


@pytest.mark.parametrize("second", [None, "space"])
def test_d217_a_twin_rite_wakes_two_strong_ones_and_never_a_third(second: str | None) -> None:
    low, high = DATA.affinity_rules.rite.strong
    for seed in range(1, 20):
        sim = with_odds(seed, more=1, innate_affinity="flame", second_affinity=second, **HUMAN, rite="twin")
        values = affinity.awake(sim.state)
        assert len(values) == 2 and "flame" in values and (second is None or second in values)
        assert all(low <= v <= high for v in values.values())
        assert set(sim.state.affinities.values()) == {2}


def test_d217_a_twin_rite_needs_the_affinity_rules() -> None:
    with pytest.raises(Rejected, match="a twin rite is held only on the affinity ruleset"):
        made(ruleset="classes", rite="twin")
