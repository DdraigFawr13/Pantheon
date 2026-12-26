"""What every adapted slice stands on (MF7.S1, D-216): swaps on the affinity rules, being told of a change,
limits, and what a skill's own rule may do. The rules here are made up, so no canon number is pinned."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import affinity, changes, lessons, magic, own, talent_days, talent_draw
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import joined
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Check, remember
from pantheon.engine.progression import offer_missed_picks
from pantheon.engine.rare_field import wishable
from pantheon.engine.state import Foe, GameState, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import known_skills, skill_data
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.skill_cards import skill_card
from pantheon.ui.cli.words import sheet_words, skill_words
from pantheon.world.schemas import Adapted, Discovery, Effect, GameData, OwnThing, Skill
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, character, fight, force, move
from tests.engine.test_own import attack, awake
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
ROWS = {s.id: s for s in DATA.skills}
OLD = "rime_dart"  # A Common Frost skill on no path, for the swaps here.


def closing(*ids: str) -> GameData:
    return DATA.model_copy(update={"adapted": Adapted(closed=dict.fromkeys(ids, "a test"))})


def with_rule(monkeypatch: pytest.MonkeyPatch, rule: Joined, **row: Any) -> GameData:
    """The canon data with one more skill, `t_skill`, that has this rule."""
    plain = {
        "id": "t_skill", "name": "Test Skill", "affinity": "storm", "form": "bolt", "rarity": "common",
        "pool": "mana", "cost": 5, "affinity_only": True, "effects": ("own_mf7_t",), "fx": "It does it.",
    }  # fmt: skip
    does = {"does": "rule", "says": "it does it", "n": 10}
    effect = {"id": "own_mf7_t", "affinity": "storm", "name": "T", "kind": "own", "params": does}
    monkeypatch.setitem(joined.RULES, "t_skill", rule)
    skills = (*DATA.skills, Skill.model_validate(plain | row))
    return DATA.model_copy(
        update={"skills": skills, "effects": (*DATA.effects, Effect.model_validate(effect))}
    )


# Swaps ------------------------------------------------------------------------------------------------------


def test_a_closed_skill_is_offered_nowhere_on_the_affinity_rules() -> None:
    old = next(
        s
        for s in DATA.skills
        if (s.affinity, s.rarity, s.cut, s.path) == ("wind", "common", False, None)
        and not (s.needs or s.joins)
        and s.pool == "mana"
        and s.id not in {i for t in DATA.own_things for i in t.skills} | DATA.everyday_magic()
        and not s.affinity_only
    )  # fmt: skip
    sim = awake()
    if "wind" not in sim.state.affinities:
        sim.emit("affinity_woke", {"affinity": "wind", "value": 13, "rank": 1, "reason": "test"})
    sim.state.affinity_values["wind"] = 13
    state, data = sim.state, closing(old.id)
    way = Discovery.model_validate(
        {"skill": old.id, "needs": {"affinity": "wind", "form": "bolt", "uses": 5}}
    )
    data = data.model_copy(update={"discoveries": (way,)})
    before = DATA.model_copy(update={"discoveries": (way,)})

    def found(data: GameData) -> dict[str, bool]:
        taught = {s.id for row in lessons.taught(state, data).values() for s in row}
        trial = awake()
        trial.rules = replace(CANON, data=data)
        trial.state.skill_uses["wind:bolt"] = 9
        magic.maybe_offer_discovery(trial)
        return {
            "lesson": old.id in taught,
            "draw": affinity.learnable(state, data, old),
            "shard": old.id in affinity.shard_skills(state, data, "wind", "common"),
            "gift": old in talent_days.lendable(state, data),
            "wish": old in wishable(state, data),
            "discovery": trial.state.discovery_offer == old.id,
        }

    assert all(found(before).values()) and not any(found(data).values())
    assert affinity.closed_to(state, data, old) == f"{old.name} is no longer taught"


def test_a_closed_talent_is_drawn_no_more_on_the_affinity_rules() -> None:
    sim, classed = awake(), character("spark_bolt")
    gone = talent_draw.eligible(sim.state, DATA)[0].id
    closed = {**DATA.adapted.closed_talents, gone: "a copy"}  # And nothing else about the skills changes.
    data = DATA.model_copy(update={"adapted": DATA.adapted.model_copy(update={"closed_talents": closed})})
    kept = {t.id for t in talent_draw.eligible(sim.state, data)}
    assert kept == {t.id for t in talent_draw.eligible(sim.state, DATA)} - {gone}
    assert talent_draw.eligible(classed.state, data) == talent_draw.eligible(classed.state, DATA)


def test_a_teacher_cannot_teach_a_closed_skill() -> None:
    sim = awake()
    npc = {"name": "Mara", "role": "smith", "tier": 1, "disposition": "friendly", "location": "here"}
    if not sim.state.npcs:
        do(sim, "introduce_npc", **npc)
    sim.rules = replace(CANON, data=closing(OLD))
    who = sim.state.npcs[-1].name
    assert "no longer taught" in no(sim, "name_teacher", npc=who, skills=[OLD], reason="she knows it")


def test_who_holds_a_closed_skill_keeps_it_and_class_rules_never_close_one(force: Any) -> None:
    sim = awake(OLD, data=closing(OLD))
    fight(sim, "strike", foes=(BRUTE,))
    force(HIT)
    assert attack(sim, OLD)["result"]["outcome"] == "success"
    classed = character("spark_bolt", rules=replace(CANON, data=closing(OLD)))
    assert affinity.closed_to(classed.state, classed.rules.data, ROWS[OLD]) is None


# Changes ----------------------------------------------------------------------------------------------------


def changed(skill: str = OLD, **to: Any) -> GameData:
    row = ROWS[skill].model_copy(update=to or {"cost": 9, "fx": "It is new."})
    return DATA.model_copy(update={"adapted": Adapted(changed=(row,))})


def test_a_change_holds_on_the_affinity_rules_alone() -> None:
    data = changed()
    sim, classed = awake(OLD, data=data), character("spark_bolt", rules=replace(CANON, data=data))
    for state, cost in ((sim.state, 9), (classed.state, ROWS[OLD].cost)):
        row = skill_data(state, data, OLD)
        assert row is not None and row.cost == known_skills(state, data)[OLD].cost == cost


def test_a_holder_is_told_once() -> None:
    sim = awake(OLD)  # From before the change.
    sim.rules = replace(CANON, data=changed())
    begun = len(sim.events)
    assert [s.id for s in changes.due(sim.state, sim.rules.data)] == [OLD]
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    said = [line for line in ledger_lines(sim.events[begun:], sim.rules.data) if "new way" in line]
    assert said == [f"[bold]{ROWS[OLD].name}[/bold] works in a new way now: It is new."]
    again = GameState()
    for kind, payload in sim.events:
        apply_event(again, kind, payload)
    assert again.changes_known == [OLD]


def test_a_holder_told_of_one_change_is_told_of_the_next(force: Any) -> None:
    """Ember Mantle changed in MF7 and again in MF16; one who learns it now has nothing to be told."""
    assert DATA.adapted.change_key("ember_mantle") == "ember_mantle 1"
    sim = awake("ember_mantle")
    assert not changes.due(sim.state, DATA)
    sim.state.changes_known[:] = ["ember_mantle"]  # As a save has it from before.
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    assert [p["skill"] for t, p in sim.events if t == "skill_changed"] == ["ember_mantle"]
    assert not changes.due(sim.state, DATA)


def test_a_holder_is_told_in_a_fight_too_but_not_of_what_they_learned_so() -> None:
    sim = awake(OLD, data=changed())
    assert sim.state.changes_known == [OLD] and not changes.due(sim.state, sim.rules.data)
    sim = awake(OLD)
    sim.rules = replace(CANON, data=changed())
    fight(sim, "strike", foes=(BRUTE,))
    offer_missed_picks(sim)
    assert sim.state.changes_known == [OLD]
    classed = character(OLD, rules=CANON)
    assert not changes.due(classed.state, changed())


# Limits -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", [HIT, MISS])
def test_once_a_fight(force: Any, monkeypatch: pytest.MonkeyPatch, outcome: Outcome) -> None:
    sim = awake("t_skill", data=with_rule(monkeypatch, Joined(), limit="fight"))
    fight(sim, "strike", foes=(BRUTE,))
    force(outcome)
    attack(sim, "t_skill")
    assert "once a fight" in no(sim, "fight_move", move="attack", target="f1", skill="t_skill", stat="vigor")
    sim.emit("fight_ended", {"result": "fled"})
    fight(sim, "strike", foes=(BRUTE,))
    attack(sim, "t_skill")


def test_once_on_each_foe(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = awake("t_skill", data=with_rule(monkeypatch, Joined(), limit="foe"))
    fight(sim, "strike", "strike", foes=(BRUTE, BRUTE))
    force(MISS)
    attack(sim, "t_skill")
    assert "on each foe" in no(sim, "fight_move", move="attack", target="f1", skill="t_skill", stat="vigor")
    move(armed(sim), move="attack", target="f2", skill="t_skill")


@pytest.mark.parametrize(("limit", "days"), [("day", 1), ("week", 7)])
def test_once_a_day_and_once_a_week(
    force: Any, monkeypatch: pytest.MonkeyPatch, limit: str, days: int
) -> None:
    sim = awake("t_skill", data=with_rule(monkeypatch, Joined(), limit=limit))
    fight(sim, "strike", foes=(BRUTE,))
    force(MISS)
    attack(sim, "t_skill")
    args = {"move": "attack", "target": "f1", "skill": "t_skill", "stat": "vigor"}
    assert f"once a {limit}" in no(sim, "fight_move", **args)
    sim.state.minutes += (days - 1) * 1440  # Still too soon for a week.
    if limit == "week":
        assert "once a week" in no(sim, "fight_move", **args)
    sim.state.minutes += 1440
    attack(sim, "t_skill")


@pytest.mark.parametrize(("limit", "said"), [("fight", "Once a fight"), ("foe", "Once on each foe")])
def test_a_limit_shows_wherever_the_skill_does(limit: Any, said: str) -> None:
    row = ROWS[OLD].model_copy(update={"limit": limit})
    skills = tuple(row if s.id == OLD else s for s in DATA.skills)
    data = DATA.model_copy(update={"skills": skills})
    state = awake(OLD, data=data).state
    card = skill_card(state, data, OLD)
    assert card is not None and f"{said}." in as_text(card)
    assert said.lower() in skill_words(state, data, OLD) and f"{said}." in sheet_words(state, data, row)


# Rules ------------------------------------------------------------------------------------------------------


class Probe(Joined):
    before = "momentum"

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return row.params["n"] if check.target == "f1" or check.category == "athletics" else 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * 5 // 4 if foe.id == "f1" else 0

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None if target == "a cat" else "it needs a cat"

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, tag="A cat it is.", cat=1)
        return f"{row.name}: {target}."

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        remember(sim, row, cat=None)


def test_a_rule_helps_one_roll_and_changes_one_blow(monkeypatch: pytest.MonkeyPatch) -> None:
    data = with_rule(monkeypatch, Probe())
    sim, plain = (fight(awake(*s, data=data), foes=(BRUTE, BRUTE)) for s in (("t_skill",), ()))
    armed(sim), armed(plain)
    state = sim.state
    for target, n in (("f1", [("Test Skill", 10)]), ("f2", [])):
        assert own.check_bonuses(state, data, Check("attack", None, target, None)) == n
    assert own.check_bonuses(state, data, Check(None, None, None, "athletics")) == [("Test Skill", 10)]
    assert state.fight is not None and plain.state.fight is not None
    was = blow_percent(plain.state, data, plain.state.fight.foes[0])
    assert [blow_percent(state, data, f) for f in state.fight.foes] == [was * 5 // 4, 0]


def test_a_use_outside_a_fight_never_rolls(monkeypatch: pytest.MonkeyPatch) -> None:
    data = with_rule(monkeypatch, Probe(), form="shape", limit="day")
    sim = awake("t_skill", OLD, data=data)
    args = {"skill": "t_skill", "purpose": "use", "stat": "resolve", "challenge_tier": 1}
    assert no(sim, "cast", **args, target="a dog") == "it needs a cat"
    done = do(sim, "cast", **args, target="a cat")
    assert done["result"] == {"summary": "Test Skill: a cat."} and sim.state.mana_spent == 5
    assert "check_resolved" not in [t for t, _ in done["events"]]
    assert "A cat it is." in ledger_lines(done["events"], data)
    assert sim.state.skill_notes["t_skill"] == {"cat": 1, "used": sim.state.day}
    assert "once a day" in no(sim, "cast", **args, target="a cat")
    rest(sim)
    assert "cat" not in sim.state.skill_notes["t_skill"]
    assert "no use without a roll" in no(sim, "cast", **(args | {"skill": OLD}), target="x")


def test_a_rule_needs_the_affinity_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    data = with_rule(monkeypatch, Probe())
    classed = character("t_skill", rules=replace(CANON, data=data))
    assert own.check_bonuses(classed.state, data, Check("attack", None, "f1", None)) == []
    assert own.no_use(classed.state, data, data.skills[-1], "a cat") is not None
    assert made().state.skill_notes == {}
