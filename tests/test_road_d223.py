"""D-223, MF8.S3: the road to Tier 2 on the page, how a skill gains rank, and Insight that does nothing."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, magic, progression
from pantheon.engine.checks import Difficulty, base_chance
from pantheon.engine.effects import sized
from pantheon.engine.loot import foe_xp
from pantheon.engine.state import Foe, GameState, xp_to_next
from pantheon.storage.db import Database, EventRecord
from pantheon.ui.cli import cards, glossary, tier_cards
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_affinity_rite import made
from tests.engine.test_rest_skills_regions import DATA, make
from tests.test_rules_cards import check_text, somebody
from tests.test_session import Game, _screen, ready_for_trial


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def meaning(state: GameState, word: str) -> str:
    found = glossary.meanings(state, DATA, [{"does": [f"[[{word}|x]]"]}])
    return cards.plain(" ".join(found[word]["lines"]))


def unwritten(**more: Any) -> GameState:
    return GameState(flags={"unwritten_path": True}, stats=somebody().stats, **more)


def test_d223_tier_says_where_the_next_one_starts_and_how_far_it_is() -> None:
    state = somebody(level=8, xp=100)
    told = meaning(state, "tier")
    assert "Tier 2 starts at Level 11." in told and "Ascension Trial at Level 10" in told
    left = xp_to_next(8) + xp_to_next(9) + xp_to_next(10) - 100
    assert f"You need {left:,} more XP" in told
    assert tier_cards.row(state) == "[[tier|1 · Tier 2 starts at Level 11]]"
    assert "Tier 3 starts at Level 21." in meaning(somebody(level=11), "tier")


def test_d223_tier_follows_the_trial_and_ends_at_the_top() -> None:
    full = {"level": 10, "xp": xp_to_next(10)}
    assert somebody(**full).trial_ready and tier_cards.xp_left(somebody(**full)) == 0
    assert tier_cards.xp_left(somebody(level=10, xp=xp_to_next(10) - 1)) == 1
    assert "Trial is ready" in meaning(somebody(**full), "tier")
    assert "again after a full rest" in meaning(somebody(**full, trial_recovery=True), "tier")
    assert tier_cards.row(somebody(level=65)) == "[[tier|7]]"
    assert "No person can rise higher" in meaning(somebody(level=65), "tier")
    assert "Tier 1 starts at Level 1." in meaning(somebody(level=0), "tier")


@pytest.mark.parametrize(("renown", "tier", "gate"), [(0, 0, 1), (4, 1, 10), (12, 2, 20)])
def test_d223_the_unwritten_read_of_a_crossing(renown: int, tier: int, gate: int) -> None:
    state = unwritten(renown=renown, renown_tier=tier)
    assert f"Tier {tier + 1} starts after a Crossing at Renown {gate}." in meaning(state, "tier")
    due = unwritten(renown=gate, renown_tier=tier, xp=0)
    due.xp = tier_cards.xp_left(due)
    assert due.trial_ready
    if due.xp:
        due.xp -= 1
        assert not due.trial_ready


@pytest.mark.parametrize("tier", range(1, 8))
@pytest.mark.parametrize("ruleset", ["affinity", "classes"])
def test_d223_every_tiers_words_are_plain(tier: int, ruleset: str) -> None:
    state = somebody(level=10 * tier - 5, ruleset=ruleset)
    for text in ([f"{tier_cards.skills_help(state, DATA)}"], tier_cards.changes(state, DATA, tier)):
        check_text(cards.card("Now.", text), state)
    check_text({"lead": "Now.", "does": [f"[[{w}|x]]." for w in ("next_tier", "insight")]}, state)


def test_d223_what_tier_2_changes_is_what_the_engine_does() -> None:
    low, high = somebody(level=10), somebody(level=11)
    said = tier_cards.changes(low, DATA, 2)
    assert said[:-1] == tier_cards.changes(high, DATA, 2) or said == tier_cards.changes(high, DATA, 2)
    text = " ".join(said)
    for hard in Difficulty:
        for stat, against in ((35, 1), (60, 2)):
            gain = base_chance(hard, stat, 1, 2, 2 - against) - base_chance(hard, stat, 1, 1, 1 - against)
            assert f"{gain} more chances in 100" in text
    ranks = [progression.skill_rank_cap(s, None) for s in (high, low)]
    caps = [affinity.value_cap(s, DATA.affinity_rules) for s in (high, low)]
    awake = [affinity.awake_cap(s, DATA.affinity_rules) for s in (high, low)]
    assert "rank {}, not {}".format(*ranks) in text and "grow to {}, not {}".format(*caps) in text
    assert "have {} affinities awake, not {}".format(*awake) in text and "2 Epic skills ready, not 1" in text
    foe = Foe(id="f", name="F", tier=1, threat="standard", hits_left=2, intent="strike")
    assert foe_xp(high, DATA, foe) < foe_xp(low, DATA, foe)


def test_d223_the_skills_help_says_how_a_rank_comes() -> None:
    said = cards.plain(tier_cards.skills_help(somebody(), DATA))
    assert "Each rank gives 5 more chances in 100" in said and "rank 2 takes 6 days" in said
    assert "skill shard" in said and "At Tier 1, the highest is rank 2." in said


def test_d223_insight_counts_only_where_a_level_changes_something() -> None:
    state = somebody(level=1)
    for skill in (s for s in DATA.skills if s.pool and s.effects):
        rows = [e for e in map(DATA.effect_of, skill.effects or ()) if e is not None]
        plain = [sized(state, DATA, skill, e) for e in rows]
        better = [sized(state.model_copy(update={"insight": {skill.id: 1}}), DATA, skill, e) for e in rows]
        casts = skill.form in ("sense", "shape")
        assert magic.insight_counts(DATA, skill) == (plain != better or casts), skill.id


def test_d223_insight_that_does_nothing_is_counted_and_not_told() -> None:
    idle, useful = (
        next(s for s in DATA.skills if s.pool and s.effects and magic.insight_counts(DATA, s) is counts)
        for counts in (False, True)
    )
    lines = {}
    for skill in (idle, useful):
        sim = make()
        sim.state.skill_clean_uses[skill.id] = 10
        magic.grant_insight(sim, skill)
        assert sim.state.insight == {skill.id: 1}
        lines[skill.id] = ledger_lines(sim.events[-1:], DATA)
        assert magic.shown_insight(sim.state, DATA, skill.id) == (1 if skill is useful else 0)
    assert not lines[idle.id] and "reached insight 1" in lines[useful.id][0]


def commit(game: Game, *events: EventRecord) -> None:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, list(events), db.rng_state(tid))


def test_d223_the_level_10_card_says_one_last_bar(game: Game, tmp_path: Path) -> None:
    game.started()
    commit(game, ("level_up", {"level": 9, "xp_spent": 0, "gains": {}, "free_points": 0}))
    assert _screen(game, tmp_path)["moment_more"] == {}
    commit(game, ("level_up", {"level": 10, "xp_spent": 0, "gains": {}, "free_points": 0}))
    shown = _screen(game, tmp_path)
    assert shown["moment"] == "level" and "last bar at Tier 1" in shown["moment_more"]["say"]
    assert "Tier 2 starts at Level 11." in shown["moment_more"]["say"]
    assert {"tier", "trial", "next_tier", "insight"} <= set(shown["words"])


def test_d223_a_level_with_a_skill_to_pick_says_so() -> None:
    sim = made()
    sim.state.skill_offers.clear()
    said = {}
    while sim.state.level < 9:
        mark = len(sim.events)
        progression.level_up(sim)
        said[sim.state.level] = tier_cards.moment(sim.state, DATA, sim.events[mark:]).get("say", "")
        if sim.state.skill_offers:
            progression.pick_skill(sim, sim.state.skill_offers[0][0])
            assert tier_cards.moment(sim.state, DATA, sim.events[mark:]) == {}  # Picked: nothing is left.
    assert [n for n, text in said.items() if text] == [3, 5, 7, 9]
    assert said[3] == "This level brings a new skill for you to pick."


def test_d223_the_skills_help_names_the_levels_that_bring_one() -> None:
    def said(**more: Any) -> str:
        return cards.plain(tier_cards.skills_help(somebody(**more), DATA))

    assert "a new Common skill at Levels 3, 5, 7 and 9." in said(ruleset="affinity")
    assert "Levels 13, 15, 17 and 19." in said(level=11, ruleset="affinity")
    assert "new Common skill" not in said(ruleset="classes")


def test_d223_the_trials_end_lists_what_tier_2_changes(game: Game, tmp_path: Path) -> None:
    ready_for_trial(game)
    commit(game, ("level_up", {"level": 11, "xp_spent": 0, "gains": {}, "free_points": 0}))
    more = _screen(game, tmp_path)["moment_more"]
    assert more["title"] == "You are Tier 2"
    assert more["about"]["does"] == tier_cards.changes(game.state()[0], DATA, 2)


def test_d223_a_crossing_opens_the_same_card() -> None:
    crossed: list[EventRecord] = [("crossed", {"tier": 1})]
    more = tier_cards.moment(unwritten(renown=1, renown_tier=1), DATA, crossed)
    assert more["title"] == "You are Tier 1" and more["about"]["does"]


def test_d223_the_page_draws_the_road() -> None:
    html = (Path(__file__).resolve().parents[1] / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    for part in (
        'replaceWith(rich("dd", null, s.tier_row))',
        "s.skills_help ||",
        "[[insight|Insight ${k.insight}]]",
        "if (more.about) c.append(about(more.about));",
    ):
        assert part in html, part
