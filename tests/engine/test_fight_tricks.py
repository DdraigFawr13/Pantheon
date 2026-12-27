"""Tricks in a fight (docs/specs/tricks.md, journeys J1 to J10; D-254, MF16.S2)."""

import re
from typing import Any

import pytest

from pantheon.engine import casting, rare_field
from pantheon.engine.checks import Outcome
from pantheon.engine.fight_tricks import FightTrick, used_line
from pantheon.engine.preview import modifier, offer_trick, preview_text
from pantheon.engine.state import WALLED, Foe, GameState, Given, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import FightMove, apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import BANNED
from pantheon.ui.cli.fight_cards import fight_card, trick_lines
from pantheon.ui.cli.words import move_rule
from tests.conftest import WORLD
from tests.engine.test_casting import ELITE, begin, fight, held, shows
from tests.engine.test_magic import DATA, HOUND, WOLF, force, of

_ = force  # The fixture, re-exported for pytest.
S, COST, FAIL, TRIUMPH = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE, Outcome.TRIUMPH
SCENE = (
    "*An iron chandelier* sways on a chain over the hall, and the chain is rusted through. Ale drips from "
    "the long bar of the tavern. A brazier burns by the stairs, close to the brute's thick cloak."
)
CHANDELIER = {"uses": "told", "thing": "the iron chandelier", "seen": "an iron chandelier sways on a chain"}
BRAZIER = {"uses": "told", "thing": "brazier", "seen": "a brazier burns by the stairs"}
GOOD = {**CHANDELIER, "helps": "rusted through"}
PLACE = {"uses": "place", "thing": "table", "seen": "the long bar of the tavern"}
RESULTS = ("pinned", "down", "blinded", "unguarded", "disarmed", "cut_off", "ground", "opening", "cover")
ON_FOE = RESULTS[:6]


def ready(*skills: str, foes: Any = (HOUND, WOLF), shown: str = "strike", seed: int = 3) -> Simulation:
    """A fight in which every foe shows an ordinary attack, with one scene read."""
    sim = fight(held(*skills, seed=seed), foes=foes)
    shows(sim, *[shown] * len(foes))
    sim.told = [SCENE]
    return sim


def call(
    result: str = "down", *, skill: str | None = None, target: str = "f1", **trick: Any
) -> dict[str, Any]:
    more = {"ground": "icy"} if result == "ground" else {}
    made = {"result": result, **more, **({} if "uses" in trick else CHANDELIER), **trick}
    return {"move": "trick", "stat": "agility", "target": target, "skill": skill, "trick": made}


def offer(sim: Simulation, args: dict[str, Any], seen: dict[str, Any] | None = None) -> dict[str, Any]:
    """The check as it waits for the player; it changes nothing."""
    before = sim.state.model_dump()
    check = offer_trick(sim, {} if seen is None else seen, args, first=True)
    assert sim.state.model_dump() == before
    return check


def play(sim: Simulation, args: dict[str, Any]) -> dict[str, Any]:
    """The trick as the player's go rolls it."""
    done = apply_tool(sim, "fight_move", offer(sim, args))
    assert done.accepted, done.reason
    return done.data


def refused(sim: Simulation, args: dict[str, Any]) -> str:
    before = sim.state.model_dump()
    with pytest.raises(Rejected) as why:
        offer_trick(sim, {}, args, first=True)
    assert sim.state.model_dump() == before
    return str(why.value)


def foe(sim: Simulation, n: int = 0) -> Foe:
    assert sim.state.fight is not None
    return sim.state.fight.foes[n]


def wait(sim: Simulation) -> None:
    """A turn goes by."""
    done = apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor"})
    assert done.accepted, done.reason


def fits(sim: Simulation, **trick: Any) -> str:
    graded = offer(sim, call(**trick))["trick"]["graded"]
    return str(graded["fit"])


# J1 ---------------------------------------------------------------------------------------------------------


def test_d254_j1_the_odds_come_first() -> None:
    sim = ready(foes=(ELITE,), shown="heavy")
    args = call(then="ground", then_ground="dark", **GOOD)
    check = offer(sim, args)
    fair = offer(sim, call())
    odds = check_preview(sim.state, DATA, check).percent
    assert odds == check_preview(sim.state, DATA, fair).percent + 10
    assert preview_text(sim.state, DATA, check) == "Trick: the iron chandelier."
    assert ("It fits well", 2) in modifier(sim.state, DATA, check).parts
    lines = trick_lines(sim.state, sim.rules, check)
    assert lines == [
        '"rusted through" helps.',
        "If it works: Old Boar is knocked down for the next turn, and no attack reaches you this turn.",
        "On a Triumph also: you all fight on dark ground from now on.",
        "At a cost: it works, but Old Boar still attacks you, Old Boar with half the damage.",
        "If it fails: nothing happens, and Old Boar still attacks you.",
        "It takes your turn. The iron chandelier and knocking down each work once a fight.",
    ]
    done = apply_tool(sim, "fight_move", check)
    (rolled,) = of(sim.events, "check_resolved")
    assert done.accepted and rolled["chance"] == odds and rolled["difficulty"] == "routine"


def test_d254_j1_what_the_narrator_may_not_send() -> None:
    sim = ready()
    offer(sim, call())
    assert "without confirmed" in refused(sim, {**call(), "confirmed": True})
    with pytest.raises(Rejected, match="turn's first move"):
        offer_trick(sim, {}, call(), first=False)
    sent = call(**PLACE)
    sent["trick"]["graded"] = {"fit": "good", "helps": "because I say so"}
    assert offer(sim, sent)["trick"]["graded"]["fit"] == "poor"
    schema = str(FightMove.model_json_schema())
    assert "FightTrick" in schema and "graded" not in schema.lower()
    # Without the player's go the tool itself rolls nothing either.
    shown = apply_tool(sim, "fight_move", call())
    assert shown.accepted and "preview" in shown.data and "outcome" not in shown.data


def test_d254_j1_rewording_never_betters_the_fit_in_a_turn() -> None:
    sim, seen = ready(), dict[str, Any]()
    assert offer(sim, call(**CHANDELIER, against="reach"), seen)["trick"]["graded"]["fit"] == "poor"
    again = offer(sim, call(**GOOD), seen)
    assert again["trick"]["graded"]["fit"] == "poor" and again["difficulty"] == "hard"
    assert "Rewording it doesn't make it easier." in trick_lines(sim.state, sim.rules, again)
    assert offer(sim, call(target="f2", **GOOD), seen)["trick"]["graded"]["fit"] == "good"
    assert offer(sim, call("blinded", **GOOD), seen)["trick"]["graded"]["fit"] == "good"


# J2, J3, J10 ------------------------------------------------------------------------------------------------


def works(lines: list[str]) -> str:
    return next(line for line in lines if line.startswith("If it works"))


def on(sim: Simulation, result: str) -> bool:
    """Whether the result is there now."""
    fight, row = sim.state.fight, DATA.fight_tricks
    assert fight is not None and row is not None
    first = fight.foes[0]
    if result == "cut_off":
        return first.own.get(WALLED, 0) > 0
    if condition := row.results[result].condition:
        return first.conditions.get(condition, 0) > 0
    if result == "ground":
        return fight.ground is not None and fight.ground.id == "icy"
    return fight.opening if result == "opening" else fight.cover == fight.exchange


@pytest.mark.usefixtures("even_hits")
@pytest.mark.parametrize("elite", [False, True])
@pytest.mark.parametrize("result", RESULTS)
def test_d254_j2_each_result_lasts_as_long_as_its_card_says(result: str, elite: bool, force: Any) -> None:
    force(S)
    sim = ready(foes=(ELITE if elite else HOUND,))
    line = works(trick_lines(sim.state, sim.rules, offer(sim, call(result))))
    assert not on(sim, result)
    play(sim, call(result))
    turns = 0
    while on(sim, result) and turns < 5:
        turns += 1
        wait(sim)
    long = {"ground": 5, "opening": 5, "cover": 1, "pinned": 1, "cut_off": 1}
    assert turns == long.get(result, 1 if elite else 2)
    if result in ON_FOE:
        assert ("for the next turn" if turns == 1 else f"for the next {turns} turns") in line


@pytest.mark.usefixtures("even_hits")
@pytest.mark.parametrize("result", RESULTS)
def test_d254_j3_j10_the_card_keeps_its_word_at_each_outcome(result: str, force: Any) -> None:
    """Two foes attack. What lands is what the card said, foe by foe."""

    args = call(result)
    if result == "ground":
        args["trick"]["ground"] = "wet"  # On ice an attack may miss.

    def hurt(outcome: Outcome) -> int:
        sim = ready(shown="heavy")
        force(outcome)
        return int(play(sim, args)["damage"])

    sim = ready(shown="heavy")
    lines = trick_lines(sim.state, sim.rules, offer(sim, args))
    cost = next(line for line in lines if line.startswith("At a cost"))
    full, at_cost = hurt(FAIL), hurt(COST)
    assert full > 0 and hurt(S) == hurt(TRIUMPH) == 0
    assert "no attack reaches you this turn" in works(lines)
    assert lines[3 if len(lines) > 5 else -2].startswith("If it fails: nothing happens, and Ash Hound and")
    one = full / 2  # Both foes are alike.
    if "no attack reaches you" in cost:
        assert at_cost == 0
    elif "half the damage" in cost:
        assert at_cost == pytest.approx(one * 1.5, abs=1)
    elif "Ash Hound" in cost:
        assert at_cost == full
    else:
        assert at_cost == pytest.approx(one, abs=1)
    assert ("no attack reaches you" in cost) == (result == "cover")
    assert ("half the damage" in cost) == (result in ("down", "blinded", "disarmed"))
    assert ("Ash Hound" not in cost) == (result in ("pinned", "cut_off", "cover"))


@pytest.mark.parametrize("outcome", list(Outcome))
def test_d254_j3_the_second_result_needs_a_triumph(outcome: Outcome, force: Any) -> None:
    force(outcome)
    sim = ready()
    play(sim, call(then="ground", then_ground="dark"))
    fight = sim.state.fight
    assert fight is not None
    assert on(sim, "down") == (outcome is not FAIL)
    assert (fight.ground is not None) == (outcome is TRIUMPH)
    assert [t.then for t in fight.tricks] == (
        [] if outcome is FAIL else [("ground" if outcome is TRIUMPH else None)]
    )


@pytest.mark.usefixtures("even_hits")
def test_d254_j2_an_opening_goes_to_the_next_clean_attack_past_a_guard(force: Any) -> None:
    force(S)
    sim = ready()
    play(sim, call("opening"))
    hits = foe(sim).hits_left
    attack = {"move": "attack", "stat": "vigor", "target": "f1"}
    force(FAIL)
    assert apply_tool(sim, "fight_move", attack).accepted
    assert sim.state.fight is not None and sim.state.fight.opening  # A miss doesn't use it.
    left = foe(sim).hits_left
    shows(sim, "guard", "strike")
    force(S)
    assert apply_tool(sim, "fight_move", attack).accepted
    assert foe(sim).hits_left == left - 1 and left <= hits  # The guard took the plain hit, not this one.
    assert not sim.state.fight.opening


def test_d254_j2_cover_helps_any_roll_of_the_next_turn_only(force: Any) -> None:
    sim = ready()
    check = {"move": "guard", "stat": "vigor"}
    before = check_preview(sim.state, DATA, check).percent
    force(S)
    play(sim, call("cover"))
    assert check_preview(sim.state, DATA, check).percent == before + 10
    wait(sim)
    assert of(sim.events, "check_resolved")[-1]["bonuses"] == [["Cover", 10]]
    assert check_preview(sim.state, DATA, check).percent == before


def test_d254_j2_overgrown_ground_holds_an_elite_once(force: Any) -> None:
    force(S)
    sim = ready(foes=(ELITE,))
    args = call("ground")
    args["trick"]["ground"] = "overgrown"
    play(sim, args)
    held_in = []
    for turn in range(10):
        if foe(sim).conditions.get("held"):
            held_in.append(turn)
        shows(sim, "guard")
        wait(sim)
    assert len(held_in) == 1, held_in


# J4 ---------------------------------------------------------------------------------------------------------


def test_d254_j4_the_fit_adds_up_the_facts() -> None:
    sim = ready()
    assert fits(sim, **CHANDELIER) == "fair"
    assert fits(sim, **GOOD) == "good"
    for against in ("size", "reach", "stretch"):
        assert fits(sim, **CHANDELIER, against=against) == "poor"
        assert fits(sim, **GOOD, against=against) == "fair"
    assert fits(sim, **PLACE) == "poor"
    assert fits(sim, **PLACE, helps="chain is rusted through") == "fair"
    assert fits(sim, **PLACE, helps="chain is rusted through", against="size") == "poor"
    assert fits(sim, uses="ground") == "fair"
    lines = trick_lines(sim.state, sim.rules, offer(sim, call(**GOOD, against="size")))
    assert lines[0] == '"rusted through" helps, but it is far too big for this.'
    lines = trick_lines(sim.state, sim.rules, offer(sim, call(**PLACE)))
    assert lines[0] == "No scene has mentioned the table itself."


def test_d254_j4_the_ground_and_a_condition_help_by_their_own_names(force: Any) -> None:
    sim = ready()
    assert "no scene" in refused(sim, call("blinded", **BRAZIER, helps="icy ground"))
    assert "no scene" in refused(sim, call("blinded", **BRAZIER, helps="prone foe"))
    force(TRIUMPH)
    play(sim, call(then="ground", then_ground="icy"))
    for helps, said in (("icy ground", "the icy ground"), ("icy", "the icy ground"), ("prone", "is prone")):
        graded = offer(sim, call("blinded", **BRAZIER, helps=helps))["trick"]["graded"]
        assert graded["fit"] == "good" and graded["helps"].endswith(said)
    assert "helps is 2 to 12 words" in refused(sim, call("blinded", target="f2", **BRAZIER, helps="prone"))


@pytest.mark.parametrize(
    ("trick", "why"),
    [
        ({**CHANDELIER, "seen": "a crystal chandelier sways"}, "no scene the player has read"),
        ({**CHANDELIER, "seen": "iron chand"}, "no scene the player has read"),
        ({**CHANDELIER, "seen": "chandelier"}, "2 to 12 words"),
        ({**CHANDELIER, "seen": SCENE[:95]}, "2 to 12 words"),
        ({**CHANDELIER, "seen": None}, "needs seen"),
        ({**CHANDELIER, "seen": "the long bar"}, "must hold a word of the thing"),
        ({**PLACE, "seen": "a crowded kitchen"}, "no scene the player has read"),
        ({**CHANDELIER, "helps": "the chain sways on"}, "no scene the player has read"),
        ({**CHANDELIER, "helps": "and the chain is rusted"}, "shares a word with seen"),
        ({**CHANDELIER, "thing": None}, "1 to 6 words"),
        ({**CHANDELIER, "thing": "a very old and quite heavy iron chandelier"}, "1 to 6 words"),
    ],
)
def test_d254_j4_quotes_come_from_a_told_scene(trick: dict[str, Any], why: str) -> None:
    sim = ready()
    offer(sim, call(**({**PLACE} if trick["uses"] == "place" else CHANDELIER)))
    assert why in refused(sim, call(**trick))


def test_d254_j4_the_players_own_words_are_no_scene_and_a_refusal_says_what_is() -> None:
    sim = ready()
    sim.said = "I throw the grand piano at it"
    said = refused(sim, call(uses="told", thing="grand piano", seen="the grand piano"))
    assert "no scene" in said
    said = refused(sim, call(uses="told", thing="chandelier", seen="a huge chandelier hangs"))
    assert "iron chandelier* sways on a chain over the hall" in said
    sim.told = []
    assert "no scene" in refused(sim, call())
    # Mark-up, case and punctuation are read as nothing.
    sim.told = ["The *Red*, dented BUCKET lies there."]
    assert fits(sim, uses="told", thing="bucket", seen="red dented bucket") == "fair"


def test_d254_j4_a_persons_gear_needs_no_quote_and_a_creatures_does() -> None:
    beast = {"name": "Old Bear", "tier": 1, "threat": "standard", "creature": "bear"}
    sim = ready(foes=(HOUND, beast))
    gear = {"uses": "foe_gear", "thing": "cloak"}
    assert fits(sim, **gear) == "fair"
    assert "needs seen" in refused(sim, call(target="f2", **gear))
    assert (
        offer(sim, call(target="f2", **gear, seen="the brute's thick cloak"))["trick"]["graded"]["fit"]
        == "fair"
    )


# J5 ---------------------------------------------------------------------------------------------------------


def test_d254_j5_each_result_and_thing_works_once_a_fight(force: Any) -> None:
    sim = ready()
    force(FAIL)
    play(sim, call(**GOOD))
    force(COST)
    play(sim, call(**GOOD))  # One that failed may be tried again, and at a cost it is used up.
    assert "has worked once" in refused(sim, call(**BRAZIER)) and "left: pinned" in refused(
        sim, call(**BRAZIER)
    )
    seen = "an iron chandelier sways"
    assert "one trick in this fight" in refused(
        sim, call("blinded", uses="told", thing="big chandelier", seen=seen)
    )
    assert "has helped a trick" in refused(sim, call("blinded", **BRAZIER, helps="is rusted through"))
    assert "is used" not in refused(sim, call("blinded", **BRAZIER, then="down"))
    assert offer(sim, call("blinded", **BRAZIER))["trick"]["graded"]["fit"] == "fair"
    assert "iron chandelier: down" in used_line(sim.state)
    assert used_line(sim.state) in due_material(sim.state, WORLD, sim.turn)
    # The same word on the foe is another thing, and so is the same gear on another foe.
    force(S)
    play(sim, call("blinded", uses="foe_gear", thing="chandelier"))
    offer(sim, call("disarmed", target="f2", uses="foe_gear", thing="chandelier"))
    assert "one trick" in refused(sim, call("disarmed", uses="foe_gear", thing="chandelier"))
    # In the next fight everything works again.
    sim.emit("fight_ended", {"result": "story", "reason": "they run"})
    assert used_line(sim.state) == ""
    fight(sim, "strike", "strike")
    assert offer(sim, call(**GOOD))["trick"]["graded"]["fit"] == "good"


def test_d254_j5_what_is_there_already_is_refused(force: Any) -> None:
    sim = ready()
    offer(sim, call())
    sim.emit("condition_applied", {"foe": "f1", "condition": "prone", "exchanges": 2, "name": "Ash Hound"})
    assert "knocked down already" in refused(sim, call())
    offer(sim, call("pinned"))
    sim.emit("condition_applied", {"foe": "f1", "condition": "held", "exchanges": 2, "name": "Ash Hound"})
    assert "can't attack as it is" in refused(sim, call("pinned"))
    offer(sim, call("ground"))
    ground = {"id": "icy", "since": 1}
    sim.emit("ground_changed", {"ground": ground, "tag": "Icy ground"})
    assert "stand on icy ground already" in refused(sim, call("ground"))
    assert "stand on icy ground already" in refused(
        sim, call("blinded", **CHANDELIER, then="ground", then_ground="icy")
    )
    assert "another result than the first" in refused(sim, call("blinded", **CHANDELIER, then="blinded"))
    assert "name the ground" in refused(sim, call("blinded", **CHANDELIER, then="ground"))


def test_d254_j5_a_target_is_needed_only_to_act_on_a_foe() -> None:
    sim = ready(foes=(HOUND, {**WOLF, "tier": 2}))
    for result in RESULTS:
        args = {**call(result), "target": None}
        if result in ON_FOE:
            assert "f1" in refused(sim, args)
            assert offer(sim, call(result))["challenge_tier"] == 1
        else:  # Against the highest Tier there, whichever foe the call names.
            assert offer(sim, args)["challenge_tier"] == offer(sim, call(result))["challenge_tier"] == 2


@pytest.mark.parametrize(
    "extra",
    [
        {"trait": True},
        {"talent": True},
        {"weave": ["tide_undertow"]},
        {"long": "begin"},
        {"also": ["f2"]},
        {"item": "healing_tonic"},
        {"choice": "guard"},
        {"rare": {"skill": "false_death"}},
        {"pay_with_hp": True},
    ],
)
def test_d254_j5_nothing_else_rides_on_a_trick(extra: dict[str, Any]) -> None:
    sim = ready()
    offer(sim, call())
    assert "trick" in refused(sim, {**call(), **extra})
    other = {"move": "attack", "stat": "vigor", "target": "f1", "trick": call()["trick"]}
    assert "alone" in (apply_tool(sim, "fight_move", other).reason or "")
    assert not apply_tool(sim, "fight_move", {"move": "trick", "stat": "vigor", "target": "f1"}).accepted


def test_d254_j5_a_carried_thing_is_on_the_sheet_and_a_tonic_is_used_up(force: Any) -> None:
    sim = ready()
    tonics = sim.state.inventory["healing_tonic"]
    assert "carries no" in refused(sim, call(uses="carried", thing="silver net"))
    force(FAIL)
    play(sim, call(uses="carried", thing="my rope"))
    assert sim.state.inventory["rope"] == 1  # It is a tool, not used up.
    offer(sim, call(uses="carried", thing="healing tonic"))
    assert sim.state.inventory["healing_tonic"] == tonics
    hurt = sim.state.wounds
    play(sim, call(uses="carried", thing="healing tonic"))
    assert sim.state.inventory.get("healing_tonic", 0) == tonics - 1 and sim.state.wounds >= hurt
    sim.state.given.append(Given(name="The brass key", what="It opens a door.", turn=1))
    assert fits(sim, uses="carried", thing="brass key") == "fair"


# J6 ---------------------------------------------------------------------------------------------------------


def skills_of(form: str) -> str:
    return next(s.id for s in DATA.skills if s.form == form and s.pool == "mana" and s.rarity == "common")


@pytest.mark.parametrize("form", ["shape", "sense", "bolt", "mend", "bind", "ward"])
@pytest.mark.parametrize("outcome", [S, FAIL])
def test_d254_j6_any_skill_is_paid_for_and_does_nothing_else(form: str, outcome: Outcome, force: Any) -> None:
    skill = skills_of(form)
    sim = ready(skill)
    args = call("cover", skill=skill, uses="skill")
    check = offer(sim, args)
    row = next(s for s in DATA.skills if s.id == skill)
    assert preview_text(sim.state, DATA, check).startswith(f"Trick: {row.name}.")
    (price,) = [x for x in trick_lines(sim.state, sim.rules, check) if x.startswith("It costs")]
    cost = int(re.findall(r"\d+", price)[0])
    foes, mana = [f.model_dump() for f in sim.state.fight.foes], sim.state.mana  # type: ignore[union-attr]
    force(outcome)
    start = len(sim.events)
    play(sim, args)
    after = sim.events[start:]
    assert sim.state.mana < mana and of(after, "skill_spent")[0]["cost"] == cost > 0
    assert of(after, "skill_spent")[0]["cooldown"] == (row.cooldown + 1 if row.cooldown else 0)
    kinds = {t for t, _ in after}
    assert not kinds & {"foe_hit", "condition_applied", "self_effect_applied", "own_changed", "form_applied"}
    fight = sim.state.fight
    assert fight is not None and [f.hp for f in fight.foes] == [f["hp"] for f in foes]
    assert [t.skill for t in fight.tricks] == ([skill] if outcome is S else [])


def test_d254_j6_a_skill_in_a_trick_is_used_up_apart_from_its_result(force: Any) -> None:
    skill = skills_of("bolt")
    sim = ready(skill)
    force(S)
    play(sim, call(skill=skill, **CHANDELIER))
    assert "use another skill, or none" in refused(sim, call("blinded", skill=skill, **BRAZIER))
    offer(sim, call("blinded", **BRAZIER))
    # As its own move it goes on working.
    attack = {"move": "attack", "stat": "vigor", "target": "f1", "skill": skill}
    assert apply_tool(sim, "fight_move", attack).accepted


def test_d254_j6_a_skill_that_rests_or_is_too_dear_is_refused() -> None:
    skill = skills_of("shape")
    args = call(skill=skill, uses="skill")
    sim = ready(skill)
    offer(sim, args)
    assert "not on the sheet" in refused(ready(), args)
    assert "needs the skill" in refused(sim, call(uses="skill"))
    sim.emit("skill_spent", {"skill": skill, "pool": "mana", "cost": 0, "cooldown": 3})
    assert "cooling down" in refused(sim, args)
    sim = ready(skill)
    sim.emit("skill_spent", {"skill": skill, "pool": "mana", "cost": sim.state.mana, "cooldown": 0})
    assert "must choose to overspend" in refused(sim, args)


def test_d254_j6_a_spell_that_is_building_is_lost_also_to_a_trick_with_it(force: Any) -> None:
    force(S)
    sim = ready("cold_wave")
    begin(sim)
    mana = sim.state.mana
    args = call(skill="cold_wave", uses="skill")
    lines = trick_lines(sim.state, sim.rules, offer(sim, args))
    assert "You give up Cold Wave." in lines[0]
    play(sim, args)
    assert casting.building(sim.state) is None and sim.state.mana < mana


def test_d254_j6_time_that_stands_still_bars_tricks() -> None:
    sim = ready()
    offer(sim, call())
    assert sim.state.fight is not None
    sim.emit("rare_marked", {"set": {rare_field.STILL: 3}, "block": 0})
    assert "a trick waits" in refused(sim, call())


# J7 ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", [TRIUMPH, COST])
def test_d254_j7_nine_tricks_in_a_row_take_no_hp(outcome: Outcome, force: Any) -> None:
    force(outcome)
    sim = ready(foes=(ELITE, HOUND))
    sim.emit("rare_marked", {"set": {}, "block": 0})
    was = [foe(sim, n).hp for n in (0, 1)]
    things = [f"thing{chr(97 + n)}" for n in range(9)]
    sim.told = [f"There is a {t} here." for t in things]
    for result, thing in zip(RESULTS, things, strict=True):
        shows(sim, "guard", "guard")
        play(
            sim,
            call(
                result,
                target="f1" if result != "cut_off" else "f2",
                uses="told",
                thing=thing,
                seen=f"a {thing} here",
            ),
        )
    fight_ = sim.state.fight
    assert fight_ is not None and len(fight_.tricks) == 9
    assert [f.hp for f in fight_.foes] == was
    assert "left: none" in refused(sim, call(uses="ground"))


# J9, the Ledger and the words -------------------------------------------------------------------------------


def test_d254_j9_the_state_comes_back_the_same_from_its_events(force: Any) -> None:
    force(TRIUMPH)
    sim = ready()
    play(sim, call(then="opening", **GOOD))
    force(S)
    play(sim, call("cover", **BRAZIER))
    fight_ = sim.state.fight
    assert fight_ is not None and fight_.opening and fight_.trick_helps == ["rusted through"]
    saved = GameState.model_validate_json(sim.state.model_dump_json())
    assert saved == sim.state
    assert replay(sim.events).fight == fight_


def test_d254_the_ledger_says_what_was_done_and_used(force: Any) -> None:
    force(TRIUMPH)
    sim = ready()
    start = len(sim.events)
    play(sim, call(then="cover", **GOOD))
    lines = ledger_lines(sim.events[start:], DATA)
    said = "\n".join(lines)
    assert "Ash Hound is prone (this turn and the next 2 turns)" in said and "You are in cover" in said
    assert "exchange" not in said  # The page counts turns, and the card said the same number before the roll.
    assert "the iron chandelier, knocking down, taking cover" in said


@pytest.mark.parametrize("result", RESULTS)
def test_d254_cards_keep_to_the_words_players_know(result: str) -> None:
    sim = ready()
    check = offer(sim, call(result, then="cover" if result != "cover" else "opening"))
    made = fight_card(sim.state, sim.rules, check)
    assert made is not None
    found = [line for line in trick_lines(sim.state, sim.rules, check) if BANNED.search(line)]
    assert not found


def test_d254_bonuses_for_attacks_and_forms_do_not_count() -> None:
    sim = ready("pinch_of_night")
    attack = {"move": "attack", "stat": "agility", "target": "f1", "skill": "pinch_of_night"}
    check = offer(sim, call(skill="pinch_of_night"))
    plain, usual = (check_preview(sim.state, DATA, c).percent for c in (check, attack))
    sim.emit("ground_changed", {"ground": {"id": "dark", "since": 1}, "tag": "Dark ground"})
    assert check_preview(sim.state, DATA, attack).percent == usual + 10  # What the dark is for.
    assert check_preview(sim.state, DATA, check).percent == plain
    sim.emit(
        "condition_applied", {"foe": "f1", "condition": "off_guard", "exchanges": 3, "name": "Ash Hound"}
    )
    assert check_preview(sim.state, DATA, check).percent == plain + 10  # One the target has does.


def test_d254_every_field_says_what_it_is() -> None:
    fields = FightTrick.model_json_schema()["properties"]
    assert set(fields) == {
        "result",
        "ground",
        "then",
        "then_ground",
        "uses",
        "thing",
        "seen",
        "helps",
        "against",
    }
    assert all(row.get("description") for row in fields.values())


def test_d254_no_other_line_describes_a_trick() -> None:
    """A trick with a Bolt does no hit, so it says nothing of the skill's own or of a weakness."""
    sim = ready("water_lash", foes=({**HOUND, "affinity": "flame"},))
    attack = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "water_lash"}
    assert "weak to" in move_rule(sim.state, DATA, attack)
    assert move_rule(sim.state, DATA, offer(sim, call(skill="water_lash"))) == ""


def test_d254_j3_after_a_clean_trick_nobody_even_tries(force: Any) -> None:
    """The ice that the trick made has nobody to trip: no foe attacks in that turn."""
    strayed = {COST: 0, S: 0}
    for outcome in strayed:
        force(outcome)
        for seed in range(3, 15):  # Whom the ice trips is a roll, so no one seed's is pinned.
            sim = ready(seed=seed)
            play(sim, call("ground"))
            strayed[outcome] += len(of(sim.events, "blow_strayed"))
    assert strayed[COST] > 1 and strayed[S] == 0


def test_d254_j3_a_clean_trick_keeps_its_stop_for_after_a_free_move(force: Any) -> None:
    """With a Second Wind the attacks come after the next move, and the trick stops them all the same."""
    for outcome, safe in ((FAIL, False), (S, True)):
        sim = ready(shown="heavy")
        assert sim.state.fight is not None
        sim.state.fight.free_move = True
        force(outcome)
        play(sim, call())
        force(FAIL)
        done = apply_tool(sim, "fight_move", {"move": "attack", "stat": "vigor", "target": "f2"})
        assert done.accepted and (done.data["damage"] == 0) == safe


# From outside a fight into it (MF16.S4) ---------------------------------------------------------------------

BURST = {"skill": "water_lash", "purpose": "open", "target": "the cistern wall", "stat": "intellect"}
WET = {"result": "ground", "ground": "wet"}


def cast_first(force: Any, outcome: Outcome = S, turns: int = 1) -> Simulation:
    """A cast outside a fight, `turns` story turns ago."""
    sim = held("water_lash", "pinch_of_night")
    force(outcome)
    done = apply_tool(sim, "cast", {**BURST, "challenge_tier": 0})
    assert done.accepted, done.reason
    sim.turn += turns
    sim.told = [SCENE]
    return sim


def left(sim: Simulation, what: dict[str, Any] | None = None, foe: Any = HOUND) -> Any:
    return apply_tool(sim, "start_fight", {"foes": [foe], "reason": "they come", "left": what or WET})


def test_d254_j9_what_a_clean_cast_left_is_there_as_the_fight_begins(force: Any) -> None:
    sim = cast_first(force)
    assert "Water Lash worked here on the cistern wall" in due_material(sim.state, WORLD, sim.turn)
    done = left(sim)
    assert done.accepted, done.reason
    assert "wet ground" in done.data["left"].lower()
    assert sim.state.fight is not None and sim.state.fight.ground is not None
    assert sim.state.fight.ground.id == "wet" and sim.state.last_cast is None
    assert len(of(sim.events, "check_resolved")) == 1  # Only the cast itself rolled.
    assert "wet ground" in "\n".join(ledger_lines(sim.events, DATA)).lower()
    assert "has worked once" in refused(sim, call("ground"))  # Its result and its skill are used up.
    assert "served one trick" in refused(sim, call("down", skill="water_lash"))
    assert replay(sim.events).model_dump() == sim.state.model_dump()


def test_d254_j9_an_opening_waits_for_the_first_clean_attack(force: Any) -> None:
    sim = cast_first(force)
    assert left(sim, {"result": "opening"}).accepted
    assert sim.state.fight is not None and sim.state.fight.opening


@pytest.mark.parametrize(
    ("outcome", "turns", "place", "foe", "why"),
    [
        (COST, 1, None, HOUND, "no clean cast"),
        (FAIL, 1, None, HOUND, "no clean cast"),
        (S, 7, None, HOUND, "no clean cast"),
        (S, 1, "elsewhere", HOUND, "no clean cast"),
        (S, 1, None, {**HOUND, "threat": "minion", "was": "standard"}, "either was or left"),
    ],
)
def test_d254_j9_nothing_is_left(
    force: Any, outcome: Outcome, turns: int, place: str | None, foe: Any, why: str
) -> None:
    sim = cast_first(force, outcome, turns)
    if place is not None:
        sim.state.place = place
    done = left(sim, foe=foe)
    assert not done.accepted and why in (done.reason or "") and sim.state.fight is None
    if "clean" in why:
        assert "worked here" not in due_material(sim.state, WORLD, sim.turn)


def test_d254_j9_only_once_and_ground_needs_a_name(force: Any) -> None:
    sim = cast_first(force)
    assert "name the ground" in (left(sim, {"result": "ground"}).reason or "")
    assert left(sim).accepted
    assert apply_tool(sim, "end_fight", {"reason": "they run"}).accepted
    assert "no clean cast" in (left(sim).reason or "")
