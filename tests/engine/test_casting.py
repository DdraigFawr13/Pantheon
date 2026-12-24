"""Spells cast over two turns (docs/specs/casting-times.md, journeys J1 to J8; D-210, MF5.S1)."""

from typing import Any

import pytest

from pantheon.engine import casting, combat, rare, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.commands import choose_profession
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule, sheet_words
from pantheon.world.loader import _effect_problems
from pantheon.world.schemas import Skill
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, HOUND, WOLF, force, move, of

_ = force  # The fixture, re-exported for pytest.
S, COST, FAIL, TRIUMPH = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE, Outcome.TRIUMPH
ELITE = {"name": "Old Boar", "tier": 1, "threat": "elite", "person": True}
SKILLS = {s.id: s for s in DATA.skills}
LONG = {s.id for s in DATA.skills if s.long is not None}


def held(*skills: str) -> Simulation:
    sim = made(3)
    choose_profession(sim, "merchant")
    for skill in skills:
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": SKILLS[skill].rarity})
    return sim


def fight(sim: Simulation, *intents: str, foes: Any = (HOUND, WOLF), ambush: bool = False) -> Simulation:
    args = {"foes": list(foes), "reason": "they come", "ambush": ambush}
    result = apply_tool(sim, "start_fight", args)
    assert result.accepted, result.reason
    shows(sim, *intents)
    return sim


def shows(sim: Simulation, *intents: str) -> None:
    assert sim.state.fight is not None
    for foe, intent in zip(sim.state.fight.foes, intents, strict=False):
        foe.intent, foe.intent_queue = intent, []


def _form(skill: str) -> str:
    rule = DATA.form_rule(SKILLS[skill].form)
    assert rule is not None
    return rule.move


def begin(sim: Simulation, skill: str = "cold_wave", **more: Any) -> dict[str, Any]:
    return move(sim, move=_form(skill), skill=skill, long="begin", **more)


def finish(sim: Simulation, skill: str = "cold_wave", target: str = "f1") -> dict[str, Any]:
    return move(sim, move=_form(skill), skill=skill, long="finish", target=target)


def refused(sim: Simulation, **args: Any) -> str:
    before = sim.state.model_dump()
    result = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    assert not result.accepted and sim.state.model_dump() == before
    return result.reason or ""


def hits(sim: Simulation) -> list[int]:
    assert sim.state.fight is not None
    return [f.hits_left for f in sim.state.fight.foes]


def blows(done: dict[str, Any]) -> bool:
    return bool(done["result"]["damage"])


# J1 ---------------------------------------------------------------------------------------------------------


def test_d210_long_version_lands_on_the_second_turn(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = fight(held("cold_wave"), "strike", "strike")
    full = sim.state.mana

    def boom(*_: Any) -> Any:
        raise AssertionError("beginning a spell must not roll")

    with monkeypatch.context() as still:
        still.setattr("pantheon.engine.tools.resolve_check", boom)
        first = begin(sim)
    state = sim.state
    assert state.fight is not None and state.fight.ground is not None and state.fight.ground.id == "icy"
    assert hits(sim) == [2, 2] and [p["cost"] for p in of(first["events"], "skill_spent")] == [8]
    assert state.fight.foes[0].intent == "heavy" and "rushes" in first["result"]["summary"]
    assert not of(first["events"], "check_resolved")
    force(S)
    second = finish(sim)
    assert hits(sim) == [0, 1] and not blows(second) and not of(second["events"], "skill_spent")
    assert state.fight.casting is None and state.fight.foes[1].conditions["held"] == 2
    assert state.mana <= full and not of(second["events"], "casting_ended")[0]["refund"]
    assert "once a fight" in refused(sim, move="attack", skill="cold_wave", long="begin")
    assert move(sim, move="attack", skill="cold_wave", target="f2")["result"]["hits"] >= 1  # The short one.
    assert replay(sim.events).skills == state.skills


def test_d210_only_the_first_foe_that_can_act_rushes() -> None:
    sim = fight(held("cold_wave"), "strike", "strike", foes=(HOUND, WOLF, HOUND))
    fight_ = sim.state.fight
    assert fight_ is not None
    fight_.foes[0].conditions["held"] = 1
    fight_.foes[1].intent_queue = ["strike", "guard"]
    begin(sim)
    assert fight_.foes[1].intent == "heavy" and fight_.foes[1].intent_queue == ["guard"]
    assert not any(f.own.get("rushes") for f in fight_.foes)


# J2 ---------------------------------------------------------------------------------------------------------


def test_d210_a_guarded_turn_never_breaks_the_spell(force: Any) -> None:
    sim = fight(held("cold_wave"), "strike", "strike")
    begin(sim)
    force(FAIL)
    assert sim.state.fight is not None
    for used in (1, 2):
        shows(sim, "heavy", "strike")
        done = move(sim, move="guard")
        spell = sim.state.fight.casting
        assert blows(done) and spell is not None and spell.held == used
        assert not of(done["events"], "own_changed")  # Nobody else rushes.
        sim.state.wounds = 0
    shows(sim, "strike", "strike")
    lost = move(sim, move="guard")  # Out of turns to hold it: a guard now gives it up.
    assert of(lost["events"], "casting_ended")[0]["why"] == "faded"
    assert sim.state.fight.casting is None


# J3 ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("intent", "wall", "kept"), [("heavy", 0, False), ("strike", 0, True), ("heavy", 100, True)]
)
def test_d210_only_a_heavy_blow_that_hurts_breaks_it(force: Any, intent: str, wall: int, kept: bool) -> None:
    for while_beginning in (True, False):
        sim = fight(held("rolling_thunder"), "strike", "strike")
        assert sim.state.fight is not None
        if not while_beginning:
            begin(sim, "rolling_thunder")
        shows(sim, intent, "guard")
        sim.state.fight.wall = wall
        force(FAIL)
        done = begin(sim, "rolling_thunder") if while_beginning else finish(sim, "rolling_thunder")
        assert blows(done) is (wall == 0)
        assert (sim.state.fight.casting is not None) is kept
        if not kept:
            ended = of(done["events"], "casting_ended")[0]
            assert (ended["why"], ended["refund"]) == ("broken", 4)
            assert "rolling_thunder" in sim.state.fight.long_used
            assert "once a fight" in refused(sim, move="attack", skill="rolling_thunder", long="begin")


def test_d210_a_failed_finish_may_be_tried_again_until_it_runs_out(force: Any) -> None:
    sim = fight(held("rolling_thunder"), "guard", "guard")
    begin(sim, "rolling_thunder")
    force(FAIL)
    ends = []
    for _ in range(3):
        shows(sim, "guard", "guard")
        ends.append([p["why"] for p in of(finish(sim, "rolling_thunder")["events"], "casting_ended")])
    assert ends == [[], [], ["faded"]] and hits(sim) == [2, 2]


# J4 ---------------------------------------------------------------------------------------------------------


def _casting(sim: Simulation, skill: str = "rolling_thunder") -> Simulation:
    begin(sim, skill)
    shows(sim, "guard", "guard")
    return sim


@pytest.mark.parametrize("how", ["cut", "attack", "flee", "item", "rare", "story", "left", "falls", "downed"])
def test_d210_ways_a_casting_ends(force: Any, how: str) -> None:
    sim = _casting(fight(held("rolling_thunder"), "guard", "guard"))
    force(S)
    fight_ = sim.state.fight
    assert fight_ is not None
    mark = len(sim.events)
    if how == "cut":
        done = move(sim, move="attack", skill="rolling_thunder", target="f1")
        assert of(done["events"], "check_resolved")
        assert [p["cost"] for p in of(done["events"], "skill_spent")] == [0]
    elif how == "attack":
        move(sim, move="attack", target="f2")
    elif how == "flee":
        move(sim, move="flee")
    elif how == "item":
        item = next(i.id for i in DATA.items if i.mana_percent and i.kind == "consumable")
        sim.emit("item_changed", {"item": item, "quantity": 1, "reason": "test"})
        move(sim, move="item", item=item)
    elif how == "rare":  # A rarer ability that is the whole move (D-208).
        rare.learn(sim, "pocket_embers")
        move(sim, move="rare", stat="vigor", rare={"skill": "pocket_embers"})
    elif how == "story":
        assert apply_tool(sim, "end_fight", {"reason": "they part"}).accepted
    elif how == "left":  # As a god's shelter or a False Death ends it (D-208).
        combat.leave_fight(sim, "it stops")
    elif how == "falls":  # Something other than the character's own move fells the last foe.
        for foe in fight_.foes:
            foe.hits_left, foe.conditions = 1, {"burning": 2}
        move(sim, move="guard")
    else:
        shows(sim, "strike", "strike")
        sim.state.wounds = sim.state.max_hp - 1
        force(FAIL)
        finish(sim, "rolling_thunder")
        assert sim.state.downed
    ended = of(sim.events[mark:], "casting_ended")
    whys = {"cut": "cut", "story": "over", "left": "over", "falls": "over", "downed": "downed"}
    assert [(p["why"], p["refund"]) for p in ended] == [(whys.get(how, "dropped"), 0 if how == "cut" else 4)]
    if sim.state.fight is not None:
        assert sim.state.fight.casting is None and "rolling_thunder" in sim.state.fight.long_used


def test_d210_cutting_short_follows_the_short_versions_wait(force: Any) -> None:
    sim = _casting(fight(held("grasping_roots"), "guard", "guard"), "grasping_roots")
    assert not sim.state.cooldowns  # It waits from when it lands or is cut short.
    force(S)
    move(sim, move="cast", skill="grasping_roots", target="f1")
    assert sim.state.cooldowns["grasping_roots"] == 2


# J5 ---------------------------------------------------------------------------------------------------------


def test_d210_an_ambush_lands_it_at_once(force: Any) -> None:
    sim = fight(held("rolling_thunder", "cold_wave"), "strike", "strike", foes=(ELITE, ELITE), ambush=True)
    assert "target must be" in refused(sim, move="attack", skill="rolling_thunder", long="begin")
    force(S)
    done = begin(sim, "rolling_thunder", target="f1")
    assert hits(sim) == [1, 2] and done["result"]["outcome"] == "success"
    fight_ = sim.state.fight
    assert fight_ is not None and fight_.opened and fight_.casting is None
    assert not of(done["events"], "own_changed") and [
        p["cost"] for p in of(done["events"], "skill_spent")
    ] == [8]
    shows(sim, "guard", "guard")
    begin(sim)  # The ambush is used up: the next one takes its two turns.
    assert fight_.casting is not None


# J6 ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("skill", ["cold_wave", "grasping_roots", "crashing_winds"])
def test_d210_elites_shake_off_holds(force: Any, skill: str) -> None:
    sim = _casting(fight(held(skill), "guard", "guard", foes=(ELITE, HOUND)), skill)
    shows(sim, "strike", "strike")
    force(S)
    assert not blows(finish(sim, skill))
    fight_ = sim.state.fight
    assert fight_ is not None
    stopped = [bool(f.conditions.get("held")) or f.blown for f in fight_.foes]
    assert stopped == [False, True]


def test_d210_extra_moves_do_not_shorten_casting(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = fight(held("rolling_thunder"), "strike", "strike")
    assert sim.state.fight is not None
    sim.state.fight.free_move = True  # A second move this turn, as a Second Wind gives.
    done = begin(sim, "rolling_thunder")
    assert done["result"]["second_move"] and sim.state.fight.casting is not None
    why = refused(sim, move="attack", skill="rolling_thunder", long="finish", target="f1")
    assert "next turn at the earliest" in why
    move(sim, move="guard")
    assert sim.state.fight.casting.held == 0  # Guarding on in the same turn uses up no holding.


def test_d210_a_talent_that_lengthens_marks_does_not_hold_an_elite_longer(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(talents, "kind", lambda state, data: "lingering")
    monkeypatch.setattr(talents, "params", lambda state, data: {"exchanges": 1})
    sim = _casting(fight(held("cold_wave"), "guard", "guard", foes=(ELITE, HOUND)), "cold_wave")
    force(S)
    finish(sim)
    assert sim.state.fight is not None
    assert [f.conditions.get("held", 0) for f in sim.state.fight.foes] == [0, 3]


def test_d210_saves_keep_a_casting(force: Any) -> None:
    sim = _casting(fight(held("rolling_thunder"), "guard", "guard"))
    saved = GameState.model_validate_json(sim.state.model_dump_json())
    assert saved == sim.state and saved.fight is not None and saved.fight.casting is not None
    again = Simulation(saved, sim.rng.from_state(sim.rng.state()), sim.rules, 2)
    force(S)
    finish(sim, "rolling_thunder")
    finish(again, "rolling_thunder")
    assert hits(again) == hits(sim) == [1, 2]  # Both foes guard, for 1 hit less.
    old = sim.state.model_dump()  # A save from before MF5.S1 has neither field.
    del old["fight"]["casting"], old["fight"]["long_used"]
    fight_ = GameState.model_validate(old).fight
    assert fight_ is not None and fight_.casting is None and fight_.long_used == []


# J7 ---------------------------------------------------------------------------------------------------------


def _act(label: str, violent: bool = True, cost: str | None = None, **move_: Any) -> dict[str, Any]:
    return {"label": label, "violent": violent, "cost": cost, "fight": {"stat": "intellect", **move_}}


def test_d210_choices_and_prompt_while_casting() -> None:
    sim = fight(held("cold_wave"), "strike", "strike")
    before = due_material(sim.state, WORLD)
    assert "long version" in before and "cold_wave (move attack)" in before
    begin(sim)
    mine = {"move": "attack", "skill": "cold_wave", "target": "f1"}
    offers = {
        "finishing": _act("Let the cold break over them", **mine, long="finish"),
        "holding": _act("Hold it behind your guard", False, move="guard"),
        "cutting": _act("Loose what you have", **mine),
        "other": _act("Run for the trees", False, "the spell is lost", move="flee"),
    }
    for left_out in ("finishing", "holding", "cutting"):
        actions = [o for k, o in offers.items() if k != left_out]
        result = apply_tool(sim, "suggest_actions", {"actions": actions})
        assert not result.accepted and left_out in (result.reason or "")
    assert apply_tool(sim, "suggest_actions", {"actions": list(offers.values())}).accepted
    rules = [move_rule(sim.state, DATA, a.check) for a in sim.state.suggested]
    assert rules[0].startswith("On a success: Every foe loses 1 hit")
    assert rules[1].startswith("Holds Cold Wave") and "already paid" in rules[2]
    assert rules[3].startswith("Gives up Cold Wave: it is lost, and half its mana comes back.")
    assert all(check_preview(sim.state, DATA, a.check) for a in sim.state.suggested if a.check)
    chip = casting.chips(sim.state)[0]
    assert all(w in chip for w in ("Cold Wave", "finish it now", "2 more turns", "heavy blow", "guard"))
    said = " ".join(casting.lines(sim.state, DATA))
    assert said in due_material(sim.state, WORLD)
    assert "Cold Wave" in said and "heavy blow" in said and not any(c.isdigit() for c in said)
    lines = ledger_lines(sim.events, DATA)
    assert any("Cold Wave begins" in line for line in lines) and any("rushes you" in line for line in lines)


def test_d210_the_choice_is_told_before_the_tap() -> None:
    sim = fight(held("cold_wave"), "strike", "strike")
    ways = [
        _act("Send the cold now", move="attack", skill="cold_wave", target="f1"),
        _act(
            "Take a turn to call all of it",
            cost="a foe rushes you",
            move="attack",
            skill="cold_wave",
            long="begin",
        ),
        _act("Guard", False, move="guard"),
    ]
    assert apply_tool(sim, "suggest_actions", {"actions": ways}).accepted
    check = sim.state.suggested[1].check
    assert check is not None and check_preview(sim.state, DATA, check).chance is None  # No roll to begin.
    assert "Next turn at the earliest" in move_rule(sim.state, DATA, check)
    words = sheet_words(sim.state, DATA, SKILLS["cold_wave"])
    assert "Long version, once a fight. Turn 1:" in words and "Turn 2:" in words


# J8 ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("skill", sorted(LONG))
def test_d210_long_versions(force: Any, skill: str) -> None:
    sim = fight(held(skill), "strike", "strike", foes=(HOUND, WOLF, ELITE))
    plain = fight(held(skill), "strike", "strike", foes=(HOUND, WOLF, ELITE))
    shows(sim, "strike", "strike", "strike")
    shows(plain, "strike", "strike", "strike")
    force(FAIL)
    unhindered = move(plain, move="guard")["result"]["damage"]
    first = begin(sim, skill)
    fight_ = sim.state.fight
    assert fight_ is not None
    if skill in ("rolling_thunder", "crashing_winds", "circling_pack"):  # Their first turn meets the blows.
        assert 0 < first["result"]["damage"] < unhindered
    assert blows(first) is (skill != "noonfall")
    grounds = {"cold_wave": "icy", "grasping_roots": "overgrown"}
    assert (fight_.ground.id if fight_.ground else None) == grounds.get(skill)
    assert hits(sim) == [2, 2, 3]
    shows(sim, "strike", "strike", "strike")
    before = hits(sim)
    force(S)
    second = finish(sim, skill)
    lost = [a - b for a, b in zip(before, hits(sim), strict=True)]
    assert lost == {
        "cold_wave": [2, 1, 1],
        "rolling_thunder": [2, 1, 1],
        "crashing_winds": [1, 0, 0],
        "circling_pack": [1, 0, 0],
    }.get(skill, [1, 1, 1])
    if skill in ("cold_wave", "grasping_roots", "crashing_winds", "circling_pack"):
        assert not blows(second)
    if skill == "noonfall":
        assert [f.conditions["blinded"] for f in fight_.foes] == [2, 2, 2]
    if skill == "circling_pack":
        assert [e.left for e in fight_.self_effects if e.kind == "summon"] == [2]
    if skill == "crashing_winds":
        assert "too far off" not in refused(sim, move="attack", target="f1")  # The elite is back already.
        assert [f.id for f in fight_.reachable] == ["f3"]
        force(FAIL)
        move(sim, move="guard")
        assert len(fight_.reachable) == 3


def test_d210_success_and_its_edges(force: Any) -> None:
    for outcome, left in ((TRIUMPH, [0, 2]), (S, [1, 2]), (COST, [2, 2])):
        sim = _casting(fight(held("rolling_thunder"), "guard", "guard", foes=(ELITE, ELITE)))
        shows(sim, "strike", "strike")
        force(outcome)
        finish(sim, "rolling_thunder")
        assert hits(sim) == left


def test_d210_a_long_version_that_ends_the_fight_counts_for_a_deed(force: Any) -> None:
    sim = _casting(fight(held("rolling_thunder"), "guard", "guard"))
    assert sim.state.fight is not None and sim.deeds.fight is not None
    tally = sim.deeds.fight.cast
    assert not tally  # Not when it begins.
    for foe in sim.state.fight.foes:
        foe.hits_left = 1
    shows(sim, "strike", "strike")
    force(S)
    finish(sim, "rolling_thunder")
    assert sim.state.fight is None and tally == {"storm": 1}


def test_d210_what_a_long_version_refuses() -> None:
    sim = fight(held("cold_wave", "deep_chill"), "strike", "strike")
    assert "long version" in refused(sim, move="attack", skill="deep_chill", long="begin")
    assert "not casting" in refused(sim, move="attack", skill="cold_wave", long="finish", target="f1")
    assert "takes no" in refused(sim, move="attack", skill="cold_wave", long="begin", talent=True)
    assert "use attack" in refused(sim, move="guard", skill="cold_wave", long="begin")
    begin(sim)
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.own["blown"] = 2
    assert "within reach" in refused(sim, move="attack", skill="cold_wave", long="finish", target="f1")


def test_d210_a_second_spell_drops_the_first_and_a_lost_or_lent_skill_has_no_long_version() -> None:
    sim = _casting(fight(held("rolling_thunder", "cold_wave"), "guard", "guard"))
    done = begin(sim, "cold_wave")
    assert [p["why"] for p in of(done["events"], "casting_ended")] == ["dropped"]
    fight_ = sim.state.fight
    assert fight_ is not None and fight_.casting is not None and fight_.casting.skill == "cold_wave"
    del sim.state.skills["cold_wave"]  # Forgotten for good.
    shows(sim, "guard", "guard")
    done = move(sim, move="guard")
    assert [p["why"] for p in of(done["events"], "casting_ended")] == ["forgotten"]
    fight_.long_used.clear()
    sim.state.wish = "cold_wave"  # Lent for one use.
    assert "only lent" in refused(sim, move="attack", skill="cold_wave", long="begin")


def test_d210_the_loader_rejects_a_bad_long_version() -> None:
    good = SKILLS["cold_wave"]
    assert good.long is not None

    def problems(skill: dict[str, Any] | None = None, **parts: dict[str, Any]) -> str:
        assert good.long is not None
        changed = {k: getattr(good.long, k).model_copy(update=v) for k, v in parts.items()}
        new = good.model_copy(update={"long": good.long.model_copy(update=changed), **(skill or {})})
        skills = tuple(new if s.id == good.id else s for s in DATA.skills)
        elements = {*DATA.affinities.basic, *DATA.affinities.rare}
        return " ".join(_effect_problems(DATA.model_copy(update={"skills": skills}), elements))

    assert problems() == ""
    assert "needs a cost and a form" in problems({"pool": None})
    assert "hits come as it lands" in problems(casting={"hits": 1})
    assert "hits come as it lands" in problems(casting={"aimed": 1})
    assert "hits come as it lands" in problems(lands={"eases": 50})
    assert "does nothing" in problems(casting={"ground": None})
    assert "unknown ground lava" in problems(casting={"ground": "lava"})
    assert "unknown condition bored" in problems(lands={"condition": "bored"})
    assert "not a signature that stays" in problems(lands={"effect": "frost_chill"})


def test_d210_only_the_first_six_have_one() -> None:
    assert {
        "cold_wave",
        "rolling_thunder",
        "crashing_winds",
        "grasping_roots",
        "circling_pack",
        "noonfall",
    } == LONG
    for skill in LONG:
        found: Skill = SKILLS[skill]
        assert found.long is not None and found.pool == "mana" and found.cost == 8
