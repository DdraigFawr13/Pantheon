"""Five new Talent rule kinds and their 10 Talents (D-156): momentum, riposte, echo, windfall, tradecraft.

Canon Talents from `world/data/talents.yaml`; a few local skills of the tied affinities join the magic
fixtures. Outcomes are forced where a move rolls, so each rule is tested, not the dice.
"""

from dataclasses import replace
from typing import Any

from pantheon.engine import talent_draw, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.commands import choose_class, choose_profession, create_character
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, resolve_offer
from pantheon.engine.traits import skill_cost
from tests.engine import one_talent
from tests.engine.test_magic import CHOICES, FIXTURES, HOUND, WOLF, _skill, force, of
from tests.engine.test_talents import T_RULES

_ = force  # The fixture, re-exported for pytest.

OGRE = {"name": "Hill Ogre", "tier": 1, "threat": "elite", "person": True}
LOCAL = (
    _skill("rock_fist", "stone", "strike"),
    _skill("iron_wall", "iron", "guard"),
    _skill("song_bolt", "song", "bolt"),
    _skill("grave_bolt", "death", "bolt"),
)
SKILLS = (*FIXTURES, *LOCAL)
RULES = replace(T_RULES, data=T_RULES.data.model_copy(update={"skills": SKILLS}))
NEW = ("momentum", "riposte", "echo", "windfall", "tradecraft")


def _character(*skills: str, talent: str | None = None, profession: str = "merchant") -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(3), RULES, 1)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    choose_class(sim, "warden")
    choose_profession(sim, profession)
    for skill in skills:
        rarity = next(s.rarity for s in SKILLS if s.id == skill)
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": rarity})
    if talent is not None:
        sim.emit("talent_offered", {"options": [talent]})
        talents.choose_talent(sim, talent)
        talents.name_talent(sim, "Mine")
    return sim


def _fight(
    sim: Simulation, *intents: str, foes: tuple[dict[str, Any], ...] = (OGRE,), tough: bool = True
) -> Simulation:
    result = apply_tool(sim, "start_fight", {"foes": list(foes), "reason": "they come"})
    assert result.accepted, result.reason
    assert sim.state.fight is not None
    for foe, intent in zip(sim.state.fight.foes, intents, strict=False):
        foe.intent = intent
        foe.hits_left = 20 if tough else foe.hits_left  # Long enough to watch a streak build.
    return sim


def _skill_named(skill_id: str) -> Any:
    return next(s for s in SKILLS if s.id == skill_id)


def _move(sim: Simulation, **args: Any) -> dict[str, Any]:
    start = len(sim.events)
    result = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    assert result.accepted, result.reason
    return {"result": result.data, "events": sim.events[start:]}


def _bonus(events: list[tuple[str, dict[str, Any]]]) -> list[list[Any]]:
    return [b for p in of(events, "check_resolved") for b in p.get("bonuses", []) if b[0] == "Mine"]


def _intent(sim: Simulation, intent: str) -> None:
    assert sim.state.fight is not None
    for foe in sim.state.fight.standing:
        foe.intent = intent


# Data ------------------------------------------------------------------------------------------------------


def test_d156_ten_talents_on_five_new_kinds_each_with_growth() -> None:
    data = RULES.data
    assert data.talents is not None
    by_kind = {k: [t.id for t in data.talents.talents if t.kind == k] for k in NEW}
    assert by_kind == {
        "momentum": ["rolling_stone", "follow_through"],
        "riposte": ["iron_answer", "turned_edge"],
        "echo": ["second_chorus", "practised_form"],
        "windfall": ["grave_gleaner", "lucky_pockets"],
        "tradecraft": ["green_thumb", "sure_hands"],
    }
    assert all(k in data.talents.growth for k in NEW)
    assert {t.rarity for t in data.talents.talents if t.kind == "windfall"} == {"rare"}
    assert not set(NEW) & set(data.talents.featured_kinds)  # Not first-pick kinds (veto default).


def _fits(sim: Simulation, talent_id: str) -> bool:
    chosen = RULES.data.talent_of(talent_id)
    assert chosen is not None
    return talent_draw.fits(sim.state, RULES.data, chosen)


def test_d156_a_tied_talent_fits_only_its_affinities() -> None:
    sim = _character()
    sim.state.affinities = {"stone": 1}
    assert _fits(sim, "rolling_stone")
    assert _fits(sim, "follow_through")
    assert _fits(sim, "iron_answer")  # Iron or Stone.
    sim.state.affinities = {"flame": 1}
    assert not _fits(sim, "iron_answer")
    assert not _fits(sim, "rolling_stone")
    assert not _fits(sim, "green_thumb")
    assert _fits(sim, "sure_hands")


def test_d156_rules_read_as_the_form_said() -> None:
    data = RULES.data
    assert data.talents is not None
    words = {t.id: talents.rule(t.kind, t.params) for t in data.talents.talents if t.kind in NEW}
    assert words["rolling_stone"] == (
        "Each clean hit in a row with a Stone or Beast skill adds +5 to your checks in that fight, up to +15."
        " A miss resets it."
    )
    assert words["turned_edge"] == "When your guard stops every blow, your next attack gets +10."
    assert (
        words["iron_answer"] == "When your Iron or Stone guard stops every blow, your next attack gets +15."
    )
    assert words["second_chorus"].endswith("the next skill of the same form in that fight costs half.")
    assert words["practised_form"].endswith("costs 25 % less.")
    assert words["lucky_pockets"] == "After a won fight, one extra loot roll."
    assert words["grave_gleaner"].startswith("When a Death or Spirit skill fells a foe")
    assert words["sure_hands"] == "+10 on your profession's crafting and gathering checks."
    assert words["green_thumb"] == "+15 on your profession's gathering checks."


# Momentum --------------------------------------------------------------------------------------------------


def test_d156_momentum_builds_on_clean_hits_caps_and_a_miss_resets(force: Any) -> None:
    """Follow Through: +5 a clean hit, up to +10, on every check in the fight; a costly hit resets it."""
    sim = _fight(_character(talent="follow_through"), "strike")
    force(Outcome.SUCCESS)
    first = _move(sim, move="attack", target="f1")
    assert _bonus(first["events"]) == [] and sim.state.fight is not None
    assert one_talent.mark(sim.state).streak == 5
    _intent(sim, "strike")
    second = _move(sim, move="attack", target="f1")
    assert _bonus(second["events"]) == [["Mine", 5]]
    assert sim.state.fight is not None and one_talent.mark(sim.state).streak == 10
    _intent(sim, "strike")
    _move(sim, move="attack", target="f1")
    assert sim.state.fight is not None and one_talent.mark(sim.state).streak == 10  # The cap.
    _intent(sim, "strike")
    guard = _move(sim, move="guard")
    assert _bonus(guard["events"]) == [["Mine", 10]]  # Every check while it lasts.
    force(Outcome.SUCCESS_AT_COST)
    _intent(sim, "strike")
    _move(sim, move="attack", target="f1")
    assert sim.state.fight is not None and one_talent.mark(sim.state).streak == 0
    marks = [p["talents"]["follow_through"] for p in of(sim.events, "exchange_ended") if "talents" in p]
    assert marks == [{"streak": 5}, {"streak": 10}, {"streak": 10}, {"streak": 0}]


def test_d156_a_tied_momentum_builds_only_on_its_affinities_skills(force: Any) -> None:
    sim = _fight(_character("rock_fist", "iron_strike", talent="rolling_stone"), "strike")
    force(Outcome.SUCCESS)
    _move(sim, move="attack", target="f1", skill="iron_strike")
    assert sim.state.fight is not None and one_talent.mark(sim.state).streak == 0
    _intent(sim, "strike")
    _move(sim, move="attack", target="f1", skill="rock_fist")
    assert sim.state.fight is not None and one_talent.mark(sim.state).streak == 5


def test_d156_momentum_grows_its_cap_each_tier() -> None:
    sim = _character(talent="follow_through")
    while sim.state.level < 11:
        level_up(sim)
    assert one_talent.params(sim.state, RULES.data)["cap"] == 15


# Riposte ---------------------------------------------------------------------------------------------------


def test_d156_riposte_after_a_guard_that_stops_every_blow(force: Any) -> None:
    """Turned Edge: a guard that stops every blow readies +10 on the next attack, which spends it."""
    sim = _fight(_character(talent="turned_edge"), "strike")
    force(Outcome.SUCCESS)
    guard = _move(sim, move="guard")
    assert guard["result"]["damage"] == 0
    assert sim.state.fight is not None and one_talent.mark(sim.state).riposte
    _intent(sim, "strike")
    attack = _move(sim, move="attack", target="f1")
    assert _bonus(attack["events"]) == [["Mine", 10]]
    assert sim.state.fight is not None and not one_talent.mark(sim.state).riposte
    _intent(sim, "strike")
    assert _bonus(_move(sim, move="attack", target="f1")["events"]) == []


def test_d156_riposte_waits_for_a_full_stop(force: Any) -> None:
    """A guard that lets damage through readies nothing; so does a guard when no blow came."""
    sim = _fight(_character(talent="turned_edge"), "strike")
    force(Outcome.FAILURE)
    assert _move(sim, move="guard")["result"]["damage"]
    assert sim.state.fight is not None and not one_talent.mark(sim.state).riposte
    force(Outcome.SUCCESS)
    _intent(sim, "guard")
    _move(sim, move="guard")
    assert sim.state.fight is not None and not one_talent.mark(sim.state).riposte


def test_d156_a_tied_riposte_needs_its_affinities_guard(force: Any) -> None:
    sim = _fight(_character("iron_wall", talent="iron_answer"), "strike")
    force(Outcome.SUCCESS)
    _move(sim, move="guard")
    assert sim.state.fight is not None and not one_talent.mark(sim.state).riposte
    _intent(sim, "strike")
    _move(sim, move="guard", skill="iron_wall")
    assert sim.state.fight is not None and one_talent.mark(sim.state).riposte


# Echo ------------------------------------------------------------------------------------------------------


def test_d156_echo_cuts_the_next_same_form_skill_rounded_down_never_below_one(force: Any) -> None:
    """Second Chorus: after a clean Song Bolt the next Bolt costs half of 5, rounded down: 2."""
    sim = _fight(_character("song_bolt", "spark_bolt", "tideward", talent="second_chorus"), "strike")
    data = RULES.data
    spark = _skill_named("spark_bolt")
    force(Outcome.SUCCESS)
    _move(sim, move="attack", target="f1", skill="spark_bolt")  # Not a Song skill: nothing to echo.
    assert sim.state.fight is not None and one_talent.mark(sim.state).echo_form is None
    _intent(sim, "strike")
    _move(sim, move="attack", target="f1", skill="song_bolt")
    assert sim.state.fight is not None and one_talent.mark(sim.state).echo_form == "bolt"
    assert skill_cost(sim.state, data, spark) == 2
    assert skill_cost(sim.state, data, _skill_named("tideward")) == 5
    _intent(sim, "strike")
    spent = of(_move(sim, move="attack", target="f1", skill="spark_bolt")["events"], "skill_spent")
    assert spent[0]["cost"] == 2
    assert (
        sim.state.fight is not None and one_talent.mark(sim.state).echo_form is None
    )  # Spark is no Song skill.
    assert talents.echo_cost(sim.state, data, spark, 1) == 1


def test_d156_echo_a_costly_skill_clears_it(force: Any) -> None:
    sim = _fight(_character("spark_bolt", talent="practised_form"), "strike")
    force(Outcome.SUCCESS)
    _move(sim, move="attack", target="f1", skill="spark_bolt")
    assert sim.state.fight is not None and one_talent.mark(sim.state).echo_form == "bolt"
    assert skill_cost(sim.state, RULES.data, _skill_named("spark_bolt")) == 3  # 5 less a quarter, down.
    force(Outcome.FAILURE)
    _intent(sim, "strike")
    _move(sim, move="attack", target="f1", skill="spark_bolt")
    assert sim.state.fight is not None and one_talent.mark(sim.state).echo_form is None


# Windfall --------------------------------------------------------------------------------------------------


def _loot(events: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    return of(events, "loot_granted")


def test_d156_windfall_rolls_once_more_after_a_won_fight(force: Any) -> None:
    force(Outcome.TRIUMPH)
    plain = _fight(_character(), "strike", foes=(HOUND,), tough=False)
    base = len(_loot(_move(plain, move="attack", target="f1")["events"]))
    lucky = _fight(_character(talent="lucky_pockets"), "strike", foes=(HOUND,), tough=False)
    done = _move(lucky, move="attack", target="f1")
    assert done["result"]["fight_over"]
    assert len(_loot(done["events"])) == base + 1
    assert replay(lucky.events) == lucky.state


def test_d156_a_tied_windfall_needs_its_affinities_skill_to_fell_a_foe(force: Any) -> None:
    force(Outcome.TRIUMPH)
    plain = _fight(_character("spark_bolt", talent="grave_gleaner"), "strike", foes=(HOUND,), tough=False)
    base = len(_loot(_move(plain, move="attack", target="f1", skill="spark_bolt")["events"]))
    grave = _fight(_character("grave_bolt", talent="grave_gleaner"), "strike", foes=(HOUND,), tough=False)
    assert len(_loot(_move(grave, move="attack", target="f1", skill="grave_bolt")["events"])) == base + 1


# Tradecraft ------------------------------------------------------------------------------------------------


def test_d156_tradecraft_adds_to_its_works_only(force: Any) -> None:
    force(Outcome.SUCCESS)
    sure = _character(talent="sure_hands", profession="herbalist")
    done = apply_tool(sure, "gather", {"reason": "herbs"})
    assert done.accepted, done.reason
    assert ["Mine", 10] in of(sure.events, "check_resolved")[-1]["bonuses"]
    green = _character(talent="green_thumb", profession="herbalist")
    assert talents.work_bonuses(green.state, RULES.data, "gather") == [("Mine", 15)]
    assert talents.work_bonuses(green.state, RULES.data, "craft") == []
    green.state.profession = None
    assert talents.work_bonuses(green.state, RULES.data, "gather") == []


def test_d156_old_exchange_events_replay_without_marks(force: Any) -> None:
    """An `exchange_ended` with no `talent` payload (every save before D-156) leaves the marks at rest."""
    sim = _fight(_character(), "strike", foes=(WOLF,), tough=False)
    force(Outcome.SUCCESS)
    _move(sim, move="guard")
    assert all("talent" not in p and "talents" not in p for p in of(sim.events, "exchange_ended"))
    state = replay(sim.events)
    assert state.fight is not None
    assert state.fight.talents == {}
