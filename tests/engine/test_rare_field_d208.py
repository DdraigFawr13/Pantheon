"""D-208, MF4.S3 (docs/specs/rare-abilities.md): the rarer abilities about time and ground."""

import math
from typing import Any

import pytest

from pantheon.engine import rare, rare_field, rare_use
from pantheon.engine.checks import Outcome
from pantheon.engine.rare import RareUse
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import _magic_problems
from tests.engine.test_legend_fights_d207 import struck
from tests.engine.test_legendary_d207 import days
from tests.engine.test_magic import HOUND, force, move, of
from tests.engine.test_talent_moves_d197 import DATA, fight, held, hurt, refused

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

_ = force  # The fixture, re-exported for pytest.
SUCCESS, TRIUMPH, FAILURE = Outcome.SUCCESS, Outcome.TRIUMPH, Outcome.FAILURE
KIT = ("cinder_shot", "ember_mantle")  # A bolt and a guard.
ELITE = {"name": "Old Boar", "tier": 1, "threat": "elite", "person": True}
OTHER = {"name": "Young Boar", "tier": 1, "threat": "elite", "person": True}


def use(sim: Simulation, ability: str, **args: Any) -> dict[str, Any]:
    """Know it, have it ready after a full rest, and use it."""
    ready(sim, ability)
    return rare_use.use(sim, RareUse(skill=ability, **args))


def ready(sim: Simulation, ability: str) -> None:
    row = rare.row(DATA, ability)
    assert row is not None
    if ability not in sim.state.rare_known:
        found = {"skill": ability, "name": row.name, "rarity": row.rarity, "ready": True}
        sim.emit("rare_learned", found)
    if not sim.state.rare_swap:
        sim.emit("rare_swap_opened", {"spare": False})


def someone(*skills: str) -> Simulation:
    return held("far_eye", *(skills or KIT))


def boars(sim: Simulation, *intents: str) -> Simulation:
    return fight(sim, *intents, foes=(ELITE, OTHER))


def left(sim: Simulation) -> list[int]:
    assert sim.state.fight is not None
    return [f.hits_left for f in sim.state.fight.foes]


def turn(sim: Simulation, *intents: str, **args: Any) -> dict[str, Any]:
    struck(sim, *intents)
    return move(sim, **args)


def same_when_replayed(sim: Simulation) -> None:
    again = replay(sim.events)
    if again.fight is not None and sim.state.fight is not None:  # A test set the intents by hand.
        struck_down = zip(again.fight.foes, sim.state.fight.foes, strict=True)
        for foe, real in struck_down:
            foe.intent = real.intent
    assert again == sim.state
    assert ledger_lines(sim.events, DATA)


# Gathering Storm --------------------------------------------------------------------------------------------


def test_d208_a_storm_grows_over_four_turns(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = boars(someone())
    force(SUCCESS)
    use(sim, "gathering_storm")
    assert sim.state.fight is not None and sim.state.fight.ground is not None
    assert sim.state.fight.ground.id == "wet"
    monkeypatch.setattr(sim.rng, "roll", lambda stream, sides: 1)  # Every blow that can stray does.
    force(FAILURE)
    first = turn(sim, "strike", "strike", move="attack", target="f1")
    assert first["result"]["damage"] > 0  # Rain alone turns no blow.
    second = turn(sim, "strike", "strike", move="attack", target="f1")
    assert second["result"]["damage"] == 0 and "blown aside" in second["result"]["summary"]
    force(SUCCESS)
    third = turn(sim, "guard", "guard", move="attack", target="f1")
    assert third["result"]["hits"] == 1  # Thunder: its guard takes nothing off.
    assert left(sim) == [2, 3]
    fourth = turn(sim, "guard", "guard", move="guard")
    assert left(sim) == [1, 2] and "lightning" in fourth["result"]["summary"].lower()
    assert "gathering_storm" not in sim.state.fight.rare
    same_when_replayed(sim)


# Fall Upward ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("guards", [True, False])
def test_d208_up_and_down_change_places_then_everyone_falls(force: Any, guards: bool) -> None:
    sim = boars(someone(), "heavy", "heavy")
    force(SUCCESS)
    use(sim, "fall_upward")
    assert "out of the world" in refused(sim, move="attack", target="f1")
    assert turn(sim, "heavy", "heavy", move="guard")["result"]["damage"] == 0
    force(FAILURE)
    act = {"move": "guard"} if guards else {"move": "flee"}
    done = turn(sim, "heavy", "heavy", **act)
    fell = math.ceil(sim.state.max_hp * rare.params(DATA, "fall_upward")["self_percent"] / 100)
    assert sim.state.wounds == (0 if guards else fell)
    assert left(sim) == [2, 2] and "everyone falls" in done["result"]["summary"]
    assert sim.state.fight is not None
    assert all(f.conditions.get("prone") for f in sim.state.fight.foes)
    assert sim.state.fight.reachable == sim.state.fight.standing
    same_when_replayed(sim)


# Falling Star -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("guards", [True, False])
def test_d208_a_star_comes_down_in_three_turns(force: Any, guards: bool) -> None:
    sim = boars(someone(), "guard", "guard")
    use(sim, "falling_star")
    force(FAILURE)
    for _turn in range(2):
        turn(sim, "guard", "guard", move="guard")
    assert left(sim) == [3, 3]
    turn(sim, "guard", "guard", **({"move": "guard"} if guards else {"move": "attack", "target": "f1"}))
    assert sim.state.fight is None
    assert (sim.state.wounds == 0) == guards
    assert [m.kind for m in sim.state.world_marks] == ["wreck"]
    same_when_replayed(sim)


def test_d208_a_star_cannot_be_called_back(force: Any) -> None:
    sim = boars(someone(), "guard", "guard")
    use(sim, "falling_star")
    force(SUCCESS)
    assert move(sim, move="flee")["result"]["fight_over"]
    assert [m.kind for m in sim.state.world_marks] == ["wreck"] and sim.state.wounds == 0
    same_when_replayed(sim)


# Longest Night ----------------------------------------------------------------------------------------------


def test_d208_whoever_does_the_same_thing_twice_freezes(force: Any) -> None:
    sim = boars(someone(), "strike", "strike")
    use(sim, "longest_night")
    force(SUCCESS)
    turn(sim, "strike", "strike", move="guard")
    done = turn(sim, "strike", "heavy", move="attack", target="f2")
    assert sim.state.fight is not None
    first, second = sim.state.fight.foes
    assert first.conditions == {"held": 1} and not second.conditions
    assert "Old Boar freezes" in done["result"]["summary"]
    struck(sim, "strike", "guard")
    assert (
        turn(sim, "strike", "guard", move="guard")["result"]["damage"] == 0
    )  # Frozen: its blow never comes.
    assert not sim.state.fight.foes[0].conditions
    same_when_replayed(sim)


def test_d208_the_character_freezes_too_and_loses_the_next_turn(force: Any) -> None:
    sim = fight(someone(), "guard", foes=(HOUND,))
    use(sim, "longest_night")
    force(FAILURE)
    turn(sim, "strike", move="attack", target="f1")
    assert sim.state.fight is not None
    assert any("last turn you attacked" in c for c in rare_field.chips(sim.state, DATA))
    done = turn(sim, "guard", move="attack", target="f1")
    assert sim.state.fight.exchange == 4  # Two turns played, and one lost to the hound's heavy blow.
    assert "frozen" in done["result"]["summary"] and done["result"]["damage"] > 0
    turn(sim, "guard", move="settle", target="f1")  # Doing neither after a turn lost is not the same twice.
    assert sim.state.fight.exchange == 5 and not sim.state.fight.rare
    same_when_replayed(sim)


# Your Later Self --------------------------------------------------------------------------------------------


def test_d247_your_later_self_hits_for_three_turns_and_takes_the_next(force: Any) -> None:
    costs = []
    for helped in (True, False):
        sim = boars(someone(), "guard", "guard")
        if helped:
            use(sim, "your_later_self")
        force(SUCCESS)
        assert sim.state.fight is not None
        lost, found = [], left(sim)
        for n in range(3):
            assert any("Your Later Self" in c for c in rare_field.chips(sim.state, DATA)) == helped
            sim.state.fight.foes[1].intent_queue = ["strike"]
            done = turn(sim, "guard", "strike", move="guard")["result"]
            now = left(sim)
            lost.append([a - b for a, b in zip(found, now, strict=True)])
            found = now
            assert sim.state.fight.exchange == n + (3 if helped and n == 2 else 2)
        assert lost == ([[1, 0]] * 3 if helped else [[0, 0]] * 3)
        assert ("the one who helped" in done["summary"]) == helped and not sim.state.fight.rare
        costs.append(done["damage"])
        force(FAILURE)
        assert turn(sim, "strike", "strike", move="guard")["result"]["damage"] > 0 and left(sim) == found
        same_when_replayed(sim)
    assert costs[0] == costs[1]  # No attack found them in the turn they spent helping.


# Stop Time --------------------------------------------------------------------------------------------------


def test_d208_three_moves_while_everything_stands_still(force: Any) -> None:
    sim = boars(someone(), "heavy", "heavy")
    hurt(sim, 30)
    use(sim, "stop_time")
    assert "nobody can be hurt" in refused(sim, move="attack", target="f1")
    assert "nobody can be hurt" in refused(sim, move="settle", target="f1")
    force(SUCCESS)
    before = sim.state.hp
    for n in (2, 1, 0):
        done = turn(sim, "heavy", "heavy", move="guard")["result"]
        assert done["damage"] == 0 and done["second_move"]
        assert ("Time moves again" in done["summary"]) == (n == 0)
    assert sim.state.fight is not None and sim.state.fight.exchange == 1
    force(FAILURE)
    done = turn(sim, "heavy", "heavy", move="attack", target="f1")["result"]
    assert done["block_percent"] == 100 and sim.state.hp == before  # The guard was up already.
    assert sim.state.fight.exchange == 2
    assert turn(sim, "heavy", "heavy", move="attack", target="f1")["result"]["damage"] > 0
    same_when_replayed(sim)


def test_d208_nobody_stops_a_flight_while_time_stands_still(force: Any) -> None:
    sim = boars(someone(), "heavy", "heavy")
    use(sim, "stop_time")
    force(FAILURE)
    assert check_preview(sim.state, DATA, {"stat": "agility", "move": "flee"}).outcome is TRIUMPH
    assert move(sim, move="flee")["result"]["fight_over"] and sim.state.wounds == 0


# Wake the Giant ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bad", [True, False])
def test_d208_a_giant_strikes_the_nearest_for_three_turns(
    force: Any, monkeypatch: pytest.MonkeyPatch, bad: bool
) -> None:
    sim = boars(someone(), "guard", "guard")
    use(sim, "wake_the_giant")
    force(FAILURE)
    monkeypatch.setattr(sim.rng, "roll", lambda stream, sides: 1 if bad else sides)
    turn(sim, "guard", "guard", move="guard")
    if not bad:
        assert left(sim) == [0, 3] and sim.state.wounds == 0
        turn(sim, "guard", "guard", move="guard")
        assert sim.state.fight is None
    else:
        assert left(sim) == [3, 3] and sim.state.wounds > 0
        turn(sim, "guard", "guard", move="guard")
        turn(sim, "guard", "guard", move="guard")
        if sim.state.fight is not None:
            assert "wake_the_giant" not in sim.state.fight.rare
    assert [m.kind for m in sim.state.world_marks] == ["giant"]
    assert "giant" in sim.state.hooks[-1].shown
    same_when_replayed(sim)


# Spell Trigger ----------------------------------------------------------------------------------------------


def test_d208_a_guard_skill_casts_itself_on_the_first_blow_that_hurts(force: Any) -> None:
    sim = someone()
    use(sim, "spell_trigger", choice="ember_mantle", target="hurt")
    boars(sim, "guard", "guard")
    force(FAILURE)
    mana = sim.state.mana
    turn(sim, "guard", "guard", move="attack", target="f1")
    assert sim.state.tied_spell is not None  # No blow yet.
    done = turn(sim, "heavy", "heavy", move="attack", target="f1")["result"]
    assert done["damage"] == 0 and "casts itself" in done["summary"]
    assert sim.state.tied_spell is None and sim.state.mana == mana
    assert turn(sim, "heavy", "heavy", move="attack", target="f1")["result"]["damage"] > 0
    same_when_replayed(sim)


def test_d208_an_attack_skill_answers_the_first_blow_that_hurts(force: Any) -> None:
    sim = someone()
    use(sim, "spell_trigger", choice="cinder_shot", target="hurt")
    boars(sim)
    force(FAILURE)
    done = turn(sim, "guard", "strike", move="attack", target="f1")["result"]
    assert done["damage"] > 0 and left(sim)[1] < 3 and sim.state.tied_spell is None
    same_when_replayed(sim)


def test_d208_a_foe_at_its_last_hit_is_finished(force: Any) -> None:
    sim = someone()
    use(sim, "spell_trigger", choice="cinder_shot", target="last_hit")
    minion = ELITE | {"name": "Piglet", "threat": "minion"}
    fight(sim, "strike", "strike", foes=(minion, OTHER))
    force(SUCCESS)
    turn(sim, "guard", "strike", move="attack", target="f2")
    assert sim.state.tied_spell is not None and left(sim) == [1, 2]  # A minion never had more.
    done = turn(sim, "guard", "strike", move="attack", target="f2")["result"]
    assert left(sim) == [1, 0] and done["damage"] == 0 and sim.state.tied_spell is None
    same_when_replayed(sim)


def test_d208_a_story_event_lets_the_tied_skill_go() -> None:
    sim = someone()
    use(sim, "spell_trigger", choice="cinder_shot", target="story", words="someone opens my door")
    assert "someone opens my door" in "\n".join(rare_field.lines(sim.state, DATA))
    sim.state.rare_ready.clear()  # Swapped out since: what is tied still goes.
    go = {"skill": "spell_trigger", "choice": "let_go"}
    done = apply_tool(sim, "use_rare_skill", go)
    assert done.accepted and "casts itself" in done.data["summary"] and sim.state.tied_spell is None
    assert len(of(sim.events, "rare_used")) == 1
    assert "no skill is tied" in (apply_tool(sim, "use_rare_skill", go).reason or "")
    sim.state.rare_ready.append("spell_trigger")
    same_when_replayed(sim)


@pytest.mark.parametrize(
    ("args", "why"),
    [
        ({"choice": "rime_dart", "target": "hurt"}, "own skills"),
        ({"choice": "cinder_shot", "target": "tomorrow"}, "target is"),
        ({"choice": "cinder_shot", "target": "story"}, "words is"),
        ({"choice": "ember_mantle", "target": "last_hit"}, "only an attack"),
    ],
)
def test_d208_what_cannot_be_tied(args: dict[str, str], why: str) -> None:
    sim = someone()
    ready(sim, "spell_trigger")
    start = len(sim.events)
    with pytest.raises(Rejected, match=why):
        use(sim, "spell_trigger", **args)
    assert len(sim.events) == start


# Small Wish -------------------------------------------------------------------------------------------------


def test_d208_a_wish_casts_one_unknown_skill_once_for_free(force: Any) -> None:
    sim = boars(someone(), "guard", "guard")
    assert "not on the sheet" in refused(sim, move="attack", target="f1", skill="rime_dart")
    use(sim, "small_wish", choice="Icicle")
    mana, grown = sim.state.mana, dict(sim.state.affinity_values)
    force(SUCCESS)
    done = turn(sim, "strike", "guard", move="attack", target="f1", skill="rime_dart")
    assert of(done["events"], "condition_applied") and sim.state.mana == mana
    assert sim.state.wish is None and "rime_dart" not in sim.state.skills
    assert sim.state.affinity_values == grown and not sim.state.skill_clean_uses
    assert "not on the sheet" in refused(sim, move="attack", target="f1", skill="rime_dart")
    same_when_replayed(sim)


def test_d208_a_wish_works_outside_a_fight(force: Any) -> None:
    sim = someone()
    hurt(sim, 40)
    mend = next(s for s in rare_field.wishable(sim.state, DATA) if s.form == "mend")
    use(sim, "small_wish", choice=mend.id)
    force(SUCCESS)
    args = {"skill": mend.id, "purpose": "mend", "target": "self", "stat": "resolve", "challenge_tier": 1}
    done = apply_tool(sim, "cast", args)
    assert done.accepted and done.data["healed"] > 0
    assert sim.state.wish is None and sim.state.mana == sim.state.max_mana


def test_d208_a_wish_is_for_a_common_or_uncommon_skill() -> None:
    sim = someone()
    pool = rare_field.wishable(sim.state, DATA)
    assert {s.rarity for s in pool} == {"common", "uncommon"} and len(pool) > 50
    rarer = next(s for s in DATA.skills if s.rarity == "rare")
    with pytest.raises(Rejected, match="Common or Uncommon"):
        use(sim, "small_wish", choice=rarer.id)


# Choose the Weather -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("weather", "ground"), [("rain", "wet"), ("frost", "icy"), ("fog", "dark"), ("clear", None)]
)
def test_d208_the_weather_makes_the_ground_for_a_day(weather: str, ground: str | None) -> None:
    sim = someone()
    use(sim, "choose_the_weather", choice=weather)
    fight(sim)
    assert sim.state.fight is not None
    under = sim.state.fight.ground
    assert (under.id if under else None) == ground
    sim.emit("fight_ended", {"result": "fled"})
    days(sim, 1)
    fight(sim)
    assert sim.state.fight.ground is None
    same_when_replayed(sim)


def test_d208_the_weather_stays_outside() -> None:
    sim = someone()
    use(sim, "choose_the_weather", choice="rain")
    foes = [{"name": "Rat", "tier": 1, "threat": "minion", "person": True}]
    done = apply_tool(sim, "start_fight", {"foes": foes, "reason": "x", "indoors": True})
    assert done.accepted and sim.state.fight is not None and sim.state.fight.ground is None


def test_d208_hard_rain_closes_the_roads_for_the_day() -> None:
    sim = someone()
    place = next(p for p in DATA.regions.places if p.id != sim.state.place)
    use(sim, "choose_the_weather", choice="rain")
    go = {"place": place.id, "reason": "x"}
    closed = apply_tool(sim, "travel_to", go)
    assert not closed.accepted and "closed the roads" in (closed.reason or "")
    sim.state.rare_spent.clear()
    use(sim, "choose_the_weather", choice="frost")  # A new weather takes the place of the old.
    assert len(sim.state.world_marks) == 1
    assert apply_tool(sim, "travel_to", go).accepted


def test_d208_the_narrator_reads_what_is_at_work(world: Any) -> None:
    sim = someone()
    use(sim, "choose_the_weather", choice="fog")
    use(sim, "small_wish", choice="rime_dart")
    told = due_material(sim.state, world)
    assert "Thick fog" in told and "rime_dart" in told
    boars(sim)
    use(sim, "gathering_storm")
    assert "rain; next, wind" in due_material(sim.state, world)


# Through the calls ------------------------------------------------------------------------------------------


def test_d208_one_goes_on_top_of_a_move_and_then_waits_its_days(force: Any) -> None:
    sim = boars(someone(), "guard", "guard")
    ready(sim, "gathering_storm")
    force(SUCCESS)
    call = {"skill": "gathering_storm"}
    done = move(sim, move="guard", rare=call)["result"]
    assert "rain now" in done["summary"] and sim.state.fight is not None
    assert sim.state.fight.exchange == 2 and sim.state.fight.rare["gathering_storm"] == 1
    assert "used" in refused(sim, move="guard", rare=call)


def test_d208_a_wished_skill_can_be_the_move_the_wish_rides(force: Any) -> None:
    sim = boars(someone(), "strike", "guard")
    ready(sim, "small_wish")
    force(SUCCESS)
    wish = {"skill": "small_wish", "choice": "rime_dart"}
    move(sim, move="attack", target="f1", skill="rime_dart", rare=wish)
    assert sim.state.wish is None and left(sim)[0] < 3


def test_d208_a_refused_move_takes_back_the_ability_it_rode() -> None:
    sim = boars(someone(), "guard", "guard")
    ready(sim, "stop_time")
    events = len(sim.events)
    why = refused(sim, move="attack", target="f1", rare={"skill": "stop_time"})
    assert "nobody can be hurt" in why and len(sim.events) == events


def test_d208_a_skill_is_tied_only_after_a_full_rest() -> None:
    sim = someone()
    ready(sim, "spell_trigger")
    sim.state.rare_swap = False
    args = {"skill": "spell_trigger", "choice": "cinder_shot", "target": "hurt"}
    assert "right after a full rest" in (apply_tool(sim, "use_rare_skill", args).reason or "")


def test_d208_a_giant_can_wake_outside_a_fight() -> None:
    sim = someone()
    ready(sim, "wake_the_giant")
    assert apply_tool(sim, "use_rare_skill", {"skill": "wake_the_giant"}).accepted
    assert [m.kind for m in sim.state.world_marks] == ["giant"] and "giant" in sim.state.hooks[-1].shown
    same_when_replayed(sim)


def test_d208_the_page_says_what_is_held() -> None:
    sim = someone()
    use(sim, "spell_trigger", choice="cinder_shot", target="hurt")
    use(sim, "small_wish", choice="rime_dart")
    use(sim, "choose_the_weather", choice="fog")
    notes = {r["id"]: r["note"] for r in rare_use.rows(sim.state, DATA)}
    assert "first blow" in notes["spell_trigger"] and "Icicle" in notes["small_wish"]
    assert "Thick fog" in notes["choose_the_weather"]


def test_d208_the_loader_refuses_weather_on_unknown_ground() -> None:
    fog = DATA.weathers["fog"].model_copy(update={"ground": "cheese"})
    data = DATA.model_copy(update={"weathers": {"fog": fog}})
    assert "weather fog: unknown ground cheese" in _magic_problems(data, set(), set())


def test_d208_no_other_ability_hurts_anyone_while_time_stands_still() -> None:
    sim = boars(someone(), "guard", "guard")
    ready(sim, "pocket_embers")
    use(sim, "stop_time")
    assert "nobody can be hurt" in refused(sim, move="rare", rare={"skill": "pocket_embers"})
    assert left(sim) == [3, 3]


def test_d208_a_walled_foe_does_nothing_the_night_can_see(force: Any) -> None:
    sim = boars(someone(), "strike", "strike")
    use(sim, "longest_night")
    force(FAILURE)
    turn(sim, "strike", "strike", move="guard")
    assert sim.state.fight is not None
    sim.state.fight.foes[1].own["walled"] = 3
    turn(sim, "strike", "strike", move="attack", target="f1")
    assert sim.state.fight.foes[0].conditions and "held" not in sim.state.fight.foes[1].conditions
