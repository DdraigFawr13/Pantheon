"""D-223, MF8.S8: a Trial shows its odds, then its scene, then its result, and is never offered in a fight."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import preview, trials
from pantheon.engine.legend_back import find
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import EventRecord, GameState, xp_to_next
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_terms
from pantheon.engine.trials import check_trial
from pantheon.narrator.fallback import render
from pantheon.narrator.notices import place_notices
from pantheon.ui.cli import tier_cards
from tests.engine.test_rest_skills_regions import DATA, make, rules
from tests.test_road_d223 import commit
from tests.test_rules_cards import check_text, somebody
from tests.test_session import SUGGEST, Game, _screen, ready_for_trial
from tests.trial_scene import face, open_session, open_trial, step, step_check, tell

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

RULES = rules(DATA)
SCENE = "The bell rang over the salt.\n\n<<CHECK>>\n\nWren got to her feet."


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def due(**more: Any) -> GameState:
    return somebody(**{"level": 10, "xp": xp_to_next(10), "affinity_values": {"tide": 20}, **more})


def sim_of(state: GameState, seed: int = 3) -> Simulation:
    return Simulation(state, RngStreams.from_seed(seed), RULES, 5)


def ended(result: str) -> Simulation:
    """A Trial from the real engine that ends this way."""
    for seed in range(1, 200):
        sim = sim_of(due(), seed)
        if face(sim) == result:
            return sim
    raise AssertionError(result)


def test_d223_the_odds_come_first_then_the_scene_then_the_result(game: Game, tmp_path: Path) -> None:
    ready_for_trial(game)
    before = _screen(game, tmp_path)
    assert before["trial_ready"] and before["trial_row"]["label"] == "Face the Ascension Trial"

    assert game("trial")[0] == 0
    asked = _screen(game, tmp_path)
    assert "see your modifier first" in asked["preview"]["text"]
    assert len(asked["preview"]["about"]["does"]) == 9
    assert not asked["trial_ready"] and asked["version"] != before["version"]
    assert "injury" in asked["words"]

    assert game("abandon")[0] == 0  # Backing off rolls nothing and unlocks the page.
    back = _screen(game, tmp_path)
    assert back["trial_ready"] and back["preview"] is None and back["version"] != asked["version"]

    open_session(game, "vigor", "resolve")
    assert len(_screen(game, tmp_path)["odds"]) == 2  # Beside each approach since D-233.
    code, out = game("begin", "--option", "1")
    assert code == 0 and "step is passed" in out, out
    tell(game, "agility", "resolve", rolled=True)
    code, out = game("begin", "--option", "1")
    assert code == 0 and "over and passed" in out and "Level 11" in out, out
    assert "grant_xp" not in out.split("Tools with the prose:")[1].split("\n")[0]
    held = _screen(game, tmp_path)  # Rolled, but the page tells nothing before the scene is saved.
    assert held["level"] == 10 and held["in_progress"] and held["trial_end"] is None
    assert not any("Ascend" in line for line in held["ledger"])
    assert game("abandon")[0] == 0 and "over and passed" in game("status")[1]  # The roll stands.

    assert game.narrate(SCENE)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    after = _screen(game, tmp_path)
    assert after["level"] == 11 and after["trial_end"]["title"] == "You are Tier 2"
    assert after["trial_end"]["about"]["does"] == tier_cards.changes(game.state()[0], DATA, 2)
    assert after["moment"] is None and after["moment_more"] == {}  # Nothing opens over the scene.
    assert any(", Ascend" in line for line in after["prose"])


def test_d223_a_trial_is_not_offered_in_a_fight(game: Game, tmp_path: Path) -> None:
    """F231: the button stood among the moves of a crab fight, where the engine refuses it."""
    ready_for_trial(game)
    sim = make()
    foes = [{"name": "Salt Crab", "tier": 1, "threat": "standard", "creature": "crab"}]
    assert apply_tool(sim, "start_fight", {"foes": foes, "reason": "it comes"}).accepted
    commit(game, *[e for e in sim.events if e[0] == "fight_started"])
    shown = _screen(game, tmp_path)
    assert shown["fight"] and not shown["trial_ready"] and shown["trial_row"] is None
    assert "Trial is ready" not in game("status")[1]
    code, out = game("trial")
    assert code == 1 and "cannot start in a fight" in out


@pytest.mark.parametrize("unwritten", [False, True])
def test_d223_the_odds_shown_are_the_odds_rolled(unwritten: bool) -> None:
    state = due()
    if unwritten:
        state = GameState(flags={"unwritten_path": True}, stats=somebody().stats, renown=1, renown_tier=0)
        state.xp = tier_cards.xp_left(state)
    state.rested = True  # A night at home never helps a Trial, so its odds must not count it.
    sim = sim_of(state)
    open_trial(sim)
    check = step_check(sim)
    assert "tier" not in " ".join(n for n, _ in preview.modifier(sim.state, DATA, check).parts[1:]).lower()
    seen = check_terms(sim.state, DATA, check).odds
    step(sim, **check)
    rolled = next(p for t, p in sim.events if t == "check_resolved")
    assert (seen.modifier, seen.needed) == (rolled["modifier"], rolled["needed"])
    card = tier_cards.before_trial(state, DATA)
    assert ("Crossing" if unwritten else "Ascension Trial") in card["text"]
    check_text(card["about"], state)


@pytest.mark.parametrize(("result", "says"), [("setback", "just missed"), ("breaking", "an Injury: -")])
def test_d223_a_failed_trial_says_so_in_its_own_words(result: str, says: str) -> None:
    sim = ended(result)
    card = tier_cards.after_trial(sim.state, DATA, sim.events)
    assert card is not None and says in card["say"] and card["title"] == "You are still Tier 1"
    if result == "setback":
        assert f"You lost {trials.price(due(), DATA):,} XP." in card["say"]
    n = max(i for i, (t, _) in enumerate(sim.events) if t == "check_resolved")
    sim.events = sim.events[n:]  # Its last turn.
    for text in (place_notices("<<CHECK>>", sim.events), render(sim)):
        assert result.capitalize() in text and "success" not in text


def test_d223_nothing_else_hangs_on_a_trials_roll() -> None:
    """The Trial is part of its turn now, so its roll must not pay XP twice or excuse more harm."""
    sim = ended("breaking")
    check = next(p["check_id"] for t, p in sim.events if t == "check_resolved")
    hurt = apply_tool(sim, "apply_effect", {"kind": "damage", "source": check, "reason": "the Trial"})
    assert not hurt.accepted and not sim.checks
    with pytest.raises(Rejected, match="recover"):
        check_trial(sim.state, DATA)


def test_d223_a_trial_cant_be_taken_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("pantheon.engine.legend_back.talents.refusal", lambda *_: None)
    kinds: list[EventRecord] = [("turn_began", {"turn": 5}), ("trial_resolved", {"result": "breaking"})]
    events = [{"seq": n, "turn": 5, "type": t, "payload": p} for n, (t, p) in enumerate(kinds)]
    with pytest.raises(Rejected, match="stands"):
        find(due(), DATA, events, 5, "[I face the Ascension Trial.]")


def test_d223_the_page_draws_the_trial_in_order() -> None:
    html = (Path(__file__).resolve().parents[1] / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    assert html.index('id="story"') < html.index('id="trialend"') < html.index('id="due"')
    for part in (
        "renderTrialEnd(s.trial_end);",
        "    holdHeader(box);\n",  # The new Level at the top waits for the card.
        '(e ? box : $("earlier")).after($("waits"));',
        "[...(screen.trial_end || screen.story_end || screen.moment || (screen.awoke || []).length ? [] : "
        '["waits"])',
        "...s.trial_row",
        "if (s.preview.about) preview.append(about(s.preview.about));",
    ):
        assert part in html, part
