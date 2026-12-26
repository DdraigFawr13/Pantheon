"""What the character knows of a creature and the edge it gives (MF.S3, D-165; owner's form
questions-bestiary-1). From the form: Known at 3 points, +5 growing to +10, 1 point for each creature brought
down, 2 for a successful study, one a day. Assumed in D-165: Mastered at 10, two studies count. Outcomes are
forced, not rolled."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pantheon.engine import bestiary, oaths
from pantheon.engine.checks import CheckResult, Outcome
from pantheon.engine.state import Creature, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.session import Session, creature_entry
from pantheon.world.loader import load_world
from tests.engine.test_magic import force  # noqa: F401
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_rifts import RAT_ARG, inside

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

# The owner's own fight (saves branch, turn 7): two crawlers and their matriarch.
CRAWLER = {"name": "Stair-crawler", "tier": 1, "threat": "minion", "creature": "stair-crawler"}
MATRIARCH = {"name": "Stair-crawler matriarch", "tier": 1, "threat": "standard", "creature": "Stair Crawlers"}
GUARD = {"name": "Toll guard", "tier": 1, "threat": "standard", "person": True}
KEY = "stair-crawler"
STUDY: dict[str, Any] = {
    "stat": "intellect",
    "difficulty": "routine",
    "challenge_tier": 1,
    "category": "lore",
    "study": "stair-crawler",
}


def fight(sim: Simulation, *foes: dict[str, Any]) -> Simulation:
    call(sim, "start_fight", foes=list(foes), reason="they come")
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.intent = "guard"  # No blow lands, so only the bestiary moves.
    return sim


def knowing(down: int, studies: int = 0) -> Simulation:
    sim = make()
    sim.state.creatures[KEY] = Creature(name="stair-crawler", tier=1, down=down, studies=studies)
    return sim


def edge_of(sim: Simulation, move: str = "attack", target: str = "f1") -> int:
    """How much the edge moves the odds of a move, against the same fight with nothing known."""
    check = {"move": move, "stat": "vigor", "target": target}
    blank = sim.state.model_copy(update={"creatures": {}})
    known, unknown = (check_preview(s, DATA, check).chance for s in (sim.state, blank))
    assert known is not None and unknown is not None
    return known - unknown


def down(sim: Simulation, *targets: str) -> None:
    fighting = sim.state.fight
    assert fighting is not None
    for foe in fighting.foes:
        if foe.id in targets:
            sim.emit(
                "foe_hit",
                {"foe": foe.id, "name": foe.name, "hits": foe.hits_left, "damage": foe.hp, "left": 0},
            )


def test_mfs3_the_owners_crawlers_count_as_one_creature() -> None:
    sim = fight(make(), CRAWLER, CRAWLER, MATRIARCH)
    known = sim.state.creatures
    assert list(known) == [KEY] and known[KEY].met == 3 and known[KEY].down == 0
    down(sim, "f1", "f2", "f3")
    call(sim, "end_fight", reason="over")
    assert sim.state.creatures[KEY].down == 3
    assert bestiary.level_of(bestiary.points(sim.state.creatures[KEY])) == "known"
    assert any("Stair-crawler: known" in line for line in ledger_lines(sim.events))


@pytest.mark.parametrize(
    "name", ["Stair-Crawler", "the stair crawler", "stair_crawlers", " A Stair  Crawler "]
)
def test_mfs3_one_key_however_the_name_is_written(name: str) -> None:
    assert bestiary.key_of(name) == KEY


def test_mfs3_a_fall_is_counted_once_across_exchanges_and_replays(force: Any) -> None:  # noqa: F811
    sim = make()
    call(sim, "start_fight", foes=[CRAWLER, MATRIARCH], reason="they come")
    force(*[Outcome.TRIUMPH] * 8)
    for _ in range(8):
        if sim.state.fight is None:
            break
        call(sim, "fight_move", move="attack", stat="vigor", target=sim.state.fight.standing[0].id)
    assert sim.state.fight is None
    assert sim.state.creatures[KEY].down == 2
    assert_replays(sim)


@pytest.mark.parametrize(("fallen", "wanted"), [(2, 0), (3, 5), (9, 5), (10, 10), (40, 10)])
def test_mfs3_the_edge_is_five_at_known_and_ten_at_mastered(fallen: int, wanted: int) -> None:
    assert edge_of(fight(knowing(fallen), CRAWLER)) == wanted


def test_mfs3_the_roll_uses_the_edge_the_odds_show() -> None:
    sim = fight(knowing(3), CRAWLER)
    shown = check_preview(sim.state, DATA, {"move": "attack", "stat": "vigor", "target": "f1"}).chance
    call(sim, "fight_move", move="attack", stat="vigor", target="f1")
    rolled = next(p for t, p in sim.events if t == "check_resolved")
    assert rolled["chance"] == shown and ["Known foe", 5] in rolled["bonuses"]


def test_mfs3_the_edge_is_only_for_attacks_and_casts_at_that_creature() -> None:
    sim = fight(knowing(10), CRAWLER, {**CRAWLER, "name": "Moth", "creature": "moth"}, GUARD)
    assert edge_of(sim, "guard") == 0 and edge_of(sim, "flee") == 0
    assert edge_of(sim, target="f2") == 0 and edge_of(sim, target="f3") == 0
    foe = sim.state.fight.foes[0]  # type: ignore[union-attr]
    assert bestiary.edge(sim.state, foe, "cast") == ("Mastered foe", 10)


def test_mfs3_people_are_never_recorded_or_studied() -> None:
    sim = fight(make(), GUARD)
    assert sim.state.creatures == {}
    assert "a person" in refused(sim, "fight_move", move="study", stat="intellect", target="f1")
    down(sim, "f1")
    call(sim, "end_fight", reason="over")
    assert sim.state.creatures == {}


def test_mfs3_every_foe_is_named_a_creature_or_a_person() -> None:
    bare = {k: v for k, v in CRAWLER.items() if k != "creature"}
    assert "say what creature" in refused(make(), "start_fight", foes=[bare], reason="x")
    assert "not both" in refused(make(), "start_fight", foes=[{**CRAWLER, "person": True}], reason="x")


def test_mfs3_a_rift_kind_is_its_own_creature() -> None:
    sim = inside()
    call(sim, "start_fight", foes=[RAT_ARG], reason="they come")
    rat = sim.state.creatures["test-rat"]
    assert (rat.name, rat.kind, rat.affinity, rat.met) == ("Test rat", "test_rat", "beast", 1)


@pytest.mark.parametrize("outcome", list(Outcome))
def test_mfs3_a_study_teaches_on_everything_but_a_failure(force: Any, outcome: Outcome) -> None:  # noqa: F811
    sim = make()
    force(outcome)
    call(sim, "request_check", **STUDY)
    learned = sim.state.creatures.get(KEY)
    if outcome is Outcome.FAILURE:
        assert learned is None
    else:
        assert learned is not None and learned.studies == 1 and learned.met == 0
        assert bestiary.points(learned) == 2
    assert_replays(sim)


def test_mfs3_one_successful_study_a_day_and_two_in_all(force: Any) -> None:  # noqa: F811
    sim = make()
    force(*[Outcome.SUCCESS] * 3)
    call(sim, "request_check", **STUDY)
    assert "studied today" in refused(turn(sim), "request_check", **STUDY)
    sim = turn(sim)
    call(sim, "advance_time", span="day", reason="a day of reading")
    call(sim, "request_check", **STUDY)
    assert bestiary.points(sim.state.creatures[KEY]) == 4  # Known by study alone, never Mastered.
    sim = turn(sim)
    call(sim, "advance_time", span="day", reason="another")
    assert "no more to teach" in refused(sim, "request_check", **STUDY)


def test_mfs3_one_study_a_turn_even_after_a_failure(force: Any) -> None:  # noqa: F811
    sim = make()
    force(Outcome.FAILURE, Outcome.SUCCESS)
    call(sim, "request_check", **STUDY)
    assert "one study a turn" in refused(sim, "request_check", **STUDY)
    call(turn(sim), "request_check", **STUDY)


def test_mfs3_a_study_is_no_easier_than_the_creature() -> None:
    sim = fight(make(), {**CRAWLER, "tier": 2})
    call(sim, "end_fight", reason="it slips off")
    assert "at least a Tier 2" in refused(turn(sim), "request_check", **STUDY)


def test_mfs3_studying_in_a_fight_takes_the_move_and_the_blows_land(force: Any) -> None:  # noqa: F811
    sim = fight(make(), CRAWLER)
    sim.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
    force(Outcome.SUCCESS, Outcome.SUCCESS)
    done = call(sim, "fight_move", move="study", stat="intellect", target="f1")
    assert done["hits"] == 0 and done["damage"] > 0 and done["block_percent"] == 0
    assert sim.state.creatures[KEY].studies == 1
    assert "studied today" in refused(sim, "fight_move", move="study", stat="intellect", target="f1")


def test_mfs3_knowledge_survives_a_reckoning_and_an_old_save_loads() -> None:
    sim = knowing(3)
    sim.emit("reckoning", {"count": 1})
    assert sim.state.creatures[KEY].down == 3
    old = GameState().model_dump()
    del old["creatures"]
    assert GameState.model_validate(old).creatures == {}


def test_mfs3_the_codex_entry_fills_in_once_known() -> None:
    entry = creature_entry(DATA, Creature(name="stair-crawler", tier=1, met=2, down=2))
    assert entry["learned"].startswith("Learned 2 of 3") and "habits" not in entry and "edge" not in entry
    known = creature_entry(DATA, Creature(name="stair-crawler", tier=1, met=3, down=3))
    assert known["level"] == "Known" and known["element"] == "none" and known["edge"].startswith("+5 ")
    assert known["habits"] == (
        "Most often a plain strike; also a heavy blow or a guarded stance. "
        "After a guarded stance, always a heavy blow."
    )
    burning = creature_entry(DATA, Creature(name="ash hound", tier=1, affinity="flame", down=10))
    assert burning["element"] == "Flame; weak to frost, water, sand; resists flame"
    assert burning["edge"] == "+10 on attacks, spells and settling aimed at one"  # Settling: D-189.


def test_mfs3_every_canon_foe_has_habits_and_its_own_key() -> None:
    assert len({bestiary.key_of(k.name) for k in DATA.foes}) == len(DATA.foes) > 0
    for kind in DATA.foes:
        assert bestiary.habits(DATA, kind.id).startswith("Most often ")


def test_mfs3_the_narrator_gets_the_names_to_reuse() -> None:
    world = load_world(Path(__file__).resolve().parents[2] / "world")
    sim = knowing(3)
    assert "stair-crawler (known)" in due_material(sim.state, world)
    assert "study can teach more" in due_material(fight(sim, CRAWLER).state, world)


def test_mfs3_a_suggested_study_stores_its_check() -> None:
    sim = fight(make(), CRAWLER)
    actions = [
        {"label": "Watch how it moves", "fight": {"move": "study", "stat": "intellect", "target": "f1"}},
        {"label": "Hit it", "violent": True, "fight": {"move": "attack", "stat": "vigor", "target": "f1"}},
        {"label": "Brace", "cost": "It keeps coming", "fight": {"move": "guard", "stat": "vigor"}},
    ]
    assert apply_tool(sim, "suggest_actions", {"actions": actions}).accepted
    assert sim.state.suggested[0].check is not None and sim.state.suggested[0].check["move"] == "study"


def test_mfs3_a_reroll_settles_the_study_again(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:  # noqa: F811
    sim = make()
    force(Outcome.FAILURE)
    check = call(sim, "request_check", **STUDY)
    assert sim.state.creatures == {}
    better = CheckResult(Outcome.SUCCESS, False, 0, False, 50, 10, False)
    monkeypatch.setattr(oaths, "rerollable", lambda sim: check["check_id"])
    monkeypatch.setattr(oaths, "resolve_check", lambda rng, request: better)
    oaths.reroll(sim, check["check_id"])
    assert sim.state.creatures[KEY].studies == 1


def test_mfs3_the_codex_keeps_tallies_from_before_and_gives_them_no_points() -> None:
    # The owner's fight as its save holds it: no creature on any foe.
    old = [
        {"id": f"f{n}", "name": "Stair-crawler", "tier": 1, "threat": "minion", "hits_left": 1}
        for n in (1, 2)
    ]
    logged = [
        {"type": "fight_started", "payload": {"foes": old}},
        {"type": "foe_hit", "payload": {"foe": "f1", "name": "Stair-crawler", "hits": 1}},
    ]
    page = SimpleNamespace(world=load_world(Path(__file__).resolve().parents[2] / "world"))
    before = Session.codex(page, make().state, logged)["bestiary"]  # type: ignore[arg-type]
    assert before == [{"name": "Stair-crawler", "tier": 1, "threat": "minion", "met": 2, "down": 1}]
    (after,) = Session.codex(page, fight(make(), CRAWLER).state, logged)["bestiary"]  # type: ignore[arg-type]
    assert (after["name"], after["met"], after["down"]) == ("Stair-crawler", 3, 1)
    assert after["learned"].startswith("Learned 0 of 3")
