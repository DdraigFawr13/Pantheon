"""D-208, MF4.S1 (docs/specs/rare-abilities.md): finding a rarer ability, keeping one ready, its limits, the
call that uses one, and the first two: Pocket Embers and Tree Road."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import affinity, rare, rare_use
from pantheon.engine.checks import Outcome
from pantheon.engine.commands import choose_profession
from pantheon.engine.rare import Handler
from pantheon.engine.state import RiftRun, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import _rare_problems
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, HOUND, WOLF, damage, fight, force, move, of

_ = force  # The fixture, re-exported for pytest.
RARE = DATA.rare_skills
assert RARE is not None
EMBERS, ROAD = "pocket_embers", "tree_road"


def able(**values: int) -> Simulation:
    """A character on the affinity rules with exactly these affinities awake."""
    sim = made(3)
    choose_profession(sim, "merchant")
    sim.state.affinity_values = dict(values)
    sim.state.affinities = {a: affinity.band(DATA.affinity_rules, v) for a, v in values.items()}
    return sim


def knows(*skills: str) -> Simulation:
    sim = able(flame=30, growth=30)
    for skill in skills:
        rare.learn(sim, skill)
    return sim


def on_top(*skills: str) -> Simulation:
    """The same, in a world where an ember goes on top of a move, as some of the others do."""
    sim = knows(*skills)
    free = [s.model_copy(update={"takes": "free"}) if s.id == EMBERS else s for s in RARE.skills]
    data = DATA.model_copy(update={"rare_skills": RARE.model_copy(update={"skills": tuple(free)})})
    sim.rules = replace(sim.rules, data=data)
    return sim


def refused(sim: Simulation, tool: str, **args: Any) -> str:
    events, state = list(sim.events), sim.state.model_dump()
    result = apply_tool(sim, tool, args)
    assert not result.accepted
    assert sim.events == events and sim.state.model_dump() == state
    return result.reason


def rest(sim: Simulation) -> None:
    result = apply_tool(sim, "advance_time", {"span": "rest", "reason": "sleep"})
    assert result.accepted, result.reason


def pay(monkeypatch: pytest.MonkeyPatch, sim: Simulation, roll: int) -> None:
    """The next find rolls this."""
    monkeypatch.setattr(sim.rng, "roll", lambda stream, sides: roll)


# The list ---------------------------------------------------------------------------------------------------


def test_d208_the_list_holds_all_thirty_and_only_built_ones_are_live() -> None:
    later = set(DATA.affinities.later)  # Those of MF15 bring an Epic each, unless their file says why not.
    older = [s for s in RARE.skills if not later & set(s.affinities)]
    assert [len([s for s in older if s.rarity == r]) for r in ("epic", "legendary")] == [19, 11]
    assert not [s.id for s in RARE.skills if s.live and s.id not in rare_use.HANDLERS]
    named = {a for s in older if s.rarity == "epic" for a in s.affinities}
    assert len(named) == 19  # One Epic for each affinity.
    assert not {s.id for s in RARE.skills} & {s.id for s in DATA.skills}  # So nothing teaches or draws one.


def test_d208_the_loader_refuses_a_shared_id_and_an_unknown_affinity() -> None:
    bad = RARE.skills[0].model_copy(update={"id": DATA.skills[0].id, "affinities": ("cheese",)})
    data = DATA.model_copy(update={"rare_skills": RARE.model_copy(update={"skills": (bad, bad)})})
    said = "; ".join(_rare_problems(data, {"flame"}))
    assert "must be unique" in said and "another skill" in said and "cheese" in said


# Finding ----------------------------------------------------------------------------------------------------


def test_d208_an_epic_needs_25_in_its_affinity_and_the_affinity_rules() -> None:
    assert [s.id for s in rare.fits(able(flame=25, growth=24).state, DATA, "epic")] == [EMBERS]
    assert not rare.fits(able(flame=24).state, DATA, "epic")
    classic = able(flame=30)
    classic.state.ruleset = "classic"
    assert not rare.fits(classic.state, DATA, "epic")


def test_d208_one_that_is_not_live_is_neither_found_nor_learned() -> None:
    off = tuple(s.model_copy(update={"live": False}) for s in RARE.skills)
    sim = able(flame=30, growth=30)
    data = DATA.model_copy(update={"rare_skills": RARE.model_copy(update={"skills": off})})
    sim.rules = replace(sim.rules, data=data)
    assert not rare.fits(sim.state, data, "epic")
    with pytest.raises(Rejected):
        rare.learn(sim, EMBERS)


def test_d208_one_that_names_no_affinity_takes_any_at_the_gate() -> None:
    wish = next(s for s in RARE.skills if s.id == "small_wish").model_copy(update={"live": True})
    data = DATA.model_copy(update={"rare_skills": RARE.model_copy(update={"skills": (wish,)})})
    assert rare.fits(able(stone=40).state, data, "legendary") == [wish]
    assert not rare.fits(able(stone=39).state, data, "legendary")


def test_d208_a_find_rolls_only_when_something_fits(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = able(stone=RARE.gates.epic - 1)
    before = sim.rng.state()
    rare.find(sim, "core")
    assert sim.rng.state() == before
    odds = RARE.finds["core"]
    for roll, found in ((odds, True), (odds + 1, False)):
        sim = able(flame=30, growth=30)
        pay(monkeypatch, sim, roll)
        rare.find(sim, "core")
        assert (sim.state.rare_offer == [EMBERS, ROAD]) is found


def test_d208_being_fated_changes_no_find() -> None:
    for seed in range(5):
        rolls = []
        for fated in (False, True):
            sim = able(flame=30, growth=30)
            sim.state.fated = fated
            sim.rng = type(sim.rng).from_seed(seed)
            rare.find(sim, "core")
            rolls.append((sim.state.rare_offer, sim.rng.state()))
        assert rolls[0] == rolls[1]


def test_d208_an_offer_holds_at_most_three_and_a_waiting_one_stops_the_next() -> None:
    sim = able(flame=30)
    rare.offer(sim, list(RARE.skills[:5]), "core")
    assert len(set(sim.state.rare_offer)) == 3
    before = sim.rng.state()
    rare.find(sim, "core")
    assert sim.rng.state() == before


def test_d208_a_beaten_elite_may_leave_one(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    found: list[str] = []
    monkeypatch.setattr(rare, "find", lambda sim, source: found.append(source))
    for threat, count in (("elite", 1), ("standard", 0)):
        found.clear()
        sim = fight(able(flame=30), "guard", foes=({**HOUND, "threat": threat},))
        force(Outcome.TRIUMPH)
        while sim.state.fight is not None:
            move(sim, move="attack", target="f1", stat="intellect")
        assert len(found) == count


def test_d208_choosing_learns_one_or_none() -> None:
    sim = able(flame=30, growth=30)
    with pytest.raises(Rejected, match="on offer"):
        rare.choose(sim, EMBERS)
    rare.offer(sim, rare.fits(sim.state, DATA, "epic"), "core")
    with pytest.raises(Rejected, match="choose one of"):
        rare.choose(sim, "one_law")
    rare.choose(sim, EMBERS)
    assert sim.state.rare_known == sim.state.rare_ready == [EMBERS] and not sim.state.rare_offer
    rare.offer(sim, rare.fits(sim.state, DATA, "epic"), "core")
    assert sim.state.rare_offer == [ROAD]
    rare.choose(sim, rare.DECLINE)
    assert not sim.state.rare_offer and sim.state.rare_known == [EMBERS]


# Ready ------------------------------------------------------------------------------------------------------


def test_d208_one_epic_is_ready_a_tier_and_changes_at_a_full_rest() -> None:
    sim = knows(EMBERS, ROAD)
    assert sim.state.rare_ready == [EMBERS]
    with pytest.raises(Rejected, match="after a full rest"):
        rare.make_ready(sim, "Tree Road")
    rest(sim)
    assert sim.state.rare_swap
    rare.make_ready(sim, "Tree Road")
    assert sim.state.rare_ready == [ROAD]
    fight(sim, "strike")
    assert not sim.state.rare_swap
    sim.state.level = 11  # A new tier makes room for one more, at any time.
    sim.state.fight = None
    rare.make_ready(sim, EMBERS)
    assert sim.state.rare_ready == [ROAD, EMBERS]


def test_d208_the_swap_closes_with_the_day() -> None:
    sim = knows(EMBERS)
    rest(sim)
    sim.emit("time_advanced", {"minutes": 1440, "span": "day", "reason": "x"})
    assert not sim.state.rare_swap


# Limits -----------------------------------------------------------------------------------------------------


def test_d208_each_limit_counts_its_own_way() -> None:
    sim = knows(EMBERS)
    base = next(s for s in RARE.skills if s.id == EMBERS).model_copy(
        update={"per_rest": None, "per_fight": None}
    )
    weekly, once = (base.model_copy(update=u) for u in ({"every_days": 7}, {"per_fight": 1}))
    fight(sim, "strike")
    sim.emit("rare_used", {"skill": EMBERS, "name": "x"})
    assert rare.wait(sim.state, weekly) == "in 7 days" and rare.wait(sim.state, once) == "in the next fight"
    sim.state.fight = None
    assert not rare.wait(sim.state, once)
    sim.state.minutes += 6 * 1440
    assert rare.wait(sim.state, weekly) == "tomorrow"
    sim.state.minutes += 1440
    assert not rare.wait(sim.state, weekly)


# The shared call --------------------------------------------------------------------------------------------


def test_d208_a_refusal_halfway_undoes_everything(monkeypatch: pytest.MonkeyPatch) -> None:
    def halfway(sim: Simulation, args: rare.RareUse) -> dict[str, Any]:
        sim.emit("flag_set", {"key": "story.x", "value": 1})
        sim.rng.roll("rare", 6)
        raise Rejected("no")

    sim = knows(EMBERS)
    monkeypatch.setitem(rare_use.HANDLERS, EMBERS, Handler(halfway))
    before = sim.rng.state()
    assert refused(sim, "use_rare_skill", skill=EMBERS) == "no"
    assert sim.rng.state() == before


def test_d208_a_use_that_goes_on_costs_nothing_and_works_when_not_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sim = knows(EMBERS)
    sim.state.rare_ready = []
    handler = Handler(lambda sim, args: {"summary": "on"}, goes_on=lambda state, args: args.choice == "on")
    monkeypatch.setitem(rare_use.HANDLERS, EMBERS, handler)
    assert "not ready" in refused(sim, "use_rare_skill", skill=EMBERS)
    assert apply_tool(sim, "use_rare_skill", {"skill": EMBERS, "choice": "on"}).accepted
    assert not of(sim.events, "rare_used")


def test_d208_what_is_unknown_or_not_live_cannot_be_used() -> None:
    sim = able(flame=30)
    assert "ready now: none" in refused(sim, "use_rare_skill", skill=EMBERS)
    sim.state.rare_known, sim.state.rare_ready = ["one_law"], ["one_law"]
    if not next(s for s in RARE.skills if s.id == "one_law").live:
        assert "no rarer ability" in refused(sim, "use_rare_skill", skill="one_law")


def test_d208_the_tool_is_offered_only_to_someone_who_has_one() -> None:
    sim = able(flame=30)
    assert "use_rare_skill" not in turn_tools(sim.state, "x")
    rare.learn(sim, EMBERS)
    assert "use_rare_skill" in turn_tools(sim.state, "x")
    assert "use_rare_skill" in turn_tools(sim.state, "x", narrated=True)
    assert turn_tools(fight(sim, "strike").state, "x") == ("fight_move",)


# Pocket Embers ----------------------------------------------------------------------------------------------


def test_d208_one_on_top_of_a_move_comes_first_and_the_move_goes_on(force: Any) -> None:
    sim = fight(on_top(EMBERS), "strike", "guard")
    hits = [f.hits_left for f in sim.state.fight.foes]  # type: ignore[union-attr]
    force(Outcome.FAILURE)
    done = move(sim, move="attack", target="f1", stat="intellect", rare={"skill": EMBERS})["result"]
    assert [f.hits_left for f in sim.state.fight.foes] == [n - 1 for n in hits]  # type: ignore[union-attr]
    assert done["summary"].startswith("An ember bursts") and done["outcome"] == "failure"
    assert sim.state.rare_uses == {EMBERS: 1}
    assert replay(sim.events).rare_uses == {EMBERS: 1}


def test_d208_three_embers_a_full_rest() -> None:
    sim = fight(knows(EMBERS), "strike")
    sim.state.rare_uses = {EMBERS: 3}
    args = {"move": "rare", "stat": "vigor", "rare": {"skill": EMBERS}}
    assert "after a full rest" in refused(sim, "fight_move", **args)
    sim.state.fight = None
    rest(sim)
    assert not sim.state.rare_uses


def test_d208_one_that_fells_the_last_foe_wins_without_the_move() -> None:
    sim = fight(on_top(EMBERS), "strike", "strike")
    for foe in sim.state.fight.foes:  # type: ignore[union-attr]
        foe.hits_left = 1
    done = move(sim, move="guard", stat="vigor", rare={"skill": EMBERS})["result"]
    assert sim.state.fight is None and "outcome" not in done
    assert of(sim.events, "fight_ended")[-1]["result"] == "victory"
    assert of(sim.events, "xp_gained") and not damage(sim.events)


def test_d208_a_move_at_a_foe_the_ember_fells_is_refused_and_nothing_is_spent() -> None:
    sim = fight(on_top(EMBERS), "strike", "strike")
    sim.state.fight.foes[0].hits_left = 1  # type: ignore[union-attr]
    args = {"move": "attack", "target": "f1", "stat": "vigor", "rare": {"skill": EMBERS}}
    assert "with Pocket Embers used first" in refused(sim, "fight_move", **args)
    assert "on top of a move" in refused(sim, "fight_move", **{**args, "move": "rare"})


def test_d208_an_ember_is_the_whole_move_and_hits_every_foe_once_a_fight() -> None:
    sim = fight(knows(EMBERS), "strike", "guard")
    assert sim.state.fight is not None
    hits = [f.hits_left for f in sim.state.fight.foes]
    ember = {"stat": "vigor", "rare": {"skill": EMBERS}}
    assert "whole move" in refused(sim, "fight_move", move="guard", **ember)
    did = move(sim, move="rare", **ember)
    assert [f.hits_left for f in sim.state.fight.foes] == [n - 1 for n in hits]
    assert damage(did["events"])  # The foes strike while it is thrown.
    assert "in the next fight" in refused(sim, "fight_move", move="rare", **ember)


def test_d208_an_ember_outside_a_fight_is_a_fuse() -> None:
    sim = knows(EMBERS)
    done = apply_tool(sim, "use_rare_skill", {"skill": EMBERS, "words": "a fuse for the powder"})
    assert "a fuse for the powder" in done.data["summary"] and sim.state.rare_uses == {EMBERS: 1}


# Tree Road --------------------------------------------------------------------------------------------------


def _at(sim: Simulation, place: str) -> None:
    sim.call_counts.clear()
    assert apply_tool(sim, "travel_to", {"place": place, "reason": "x"}).accepted


def test_d208_tree_road_marks_three_and_walks_between_them_once_a_day() -> None:
    sim = knows(ROAD)
    places = [p.id for p in DATA.regions.places][:4]
    assert "no tree is marked" in refused(sim, "use_rare_skill", skill=ROAD)
    for place in places:
        if sim.state.place != place:
            _at(sim, place)
        assert apply_tool(sim, "use_rare_skill", {"skill": ROAD, "choice": "mark"}).accepted
        assert "marked already" in refused(sim, "use_rare_skill", skill=ROAD, choice="mark")
    assert rare.notes(sim.state, ROAD)["trees"] == places[1:]
    assert not sim.state.rare_uses  # Marking is free.
    assert "say which" in refused(sim, "use_rare_skill", skill=ROAD)
    assert "no tree is marked at" in refused(sim, "use_rare_skill", skill=ROAD, target=places[0])
    assert "already at" in refused(sim, "use_rare_skill", skill=ROAD, target=places[3])
    minutes = sim.state.minutes
    assert apply_tool(sim, "use_rare_skill", {"skill": ROAD, "target": places[1]}).accepted
    assert sim.state.place == places[1] and sim.state.minutes == minutes
    assert "tomorrow" in refused(sim, "use_rare_skill", skill=ROAD, target=places[2])


def test_d208_tree_road_leaves_a_fight_untouched() -> None:
    sim = knows(ROAD)
    first, second = [p.id for p in DATA.regions.places][:2]
    for place in (first, second):
        if sim.state.place != place:
            _at(sim, place)
        if place == first:
            assert apply_tool(sim, "use_rare_skill", {"skill": ROAD, "choice": "mark"}).accepted
    fight(sim, "heavy", foes=(HOUND, WOLF))
    hp = sim.state.hp
    args = {"stat": "agility", "rare": {"skill": ROAD, "target": first}}
    assert "whole move" in refused(sim, "fight_move", move="flee", **args)
    assert "peace" in refused(
        sim, "fight_move", move="rare", stat="agility", rare={"skill": ROAD, "choice": "mark"}
    )
    move(sim, move="rare", **args)
    assert sim.state.fight is None and sim.state.hp == hp and sim.state.place == first
    assert of(sim.events, "fight_ended")[-1]["result"] == "fled"
    assert "move rare needs" in refused(fight(knows(ROAD), "strike"), "fight_move", move="rare", stat="vigor")


def test_d208_no_tree_grows_in_a_rift() -> None:
    sim = knows(ROAD)
    rare.note(sim, ROAD, {"trees": [DATA.regions.places[0].id]})
    sim.state.rift = RiftRun(rift=DATA.rifts[0].id, floor=1)
    assert "rift" in refused(sim, "use_rare_skill", skill=ROAD)
    assert "open sky" in refused(sim, "use_rare_skill", skill=ROAD, choice="mark")


# What the player sees ---------------------------------------------------------------------------------------


def test_d208_every_event_the_player_should_see_has_a_ledger_line() -> None:
    shown = [
        ("rare_offered", {"skills": [EMBERS], "source": "core"}, "choose one, or none"),
        ("rare_declined", {"skills": [EMBERS]}, "declined"),
        (
            "rare_learned",
            {"skill": ROAD, "name": "Tree Road", "rarity": "epic", "ready": False},
            "Epic ability:[/bold] Tree Road (known, not ready)",
        ),
        ("rare_swap_opened", {"spare": True}, "until the next fight"),
        (
            "rare_readied",
            {"skill": ROAD, "name": "Tree Road", "out": EMBERS, "out_name": "X"},
            "in place of X",
        ),
        ("rare_used", {"skill": ROAD, "name": "Tree Road"}, "Tree Road[/bold] used"),
        ("rare_noted", {"skill": ROAD, "set": {}, "tag": "a tree is marked"}, "a tree is marked"),
        ("foe_hit", {"foe": "f1", "name": "Hound", "hits": 1, "source": "rare", "tag": "Embers"}, "Embers"),
    ]
    for kind, payload, said in shown:
        assert said in " ".join(ledger_lines([(kind, payload)], DATA)), kind
    quiet = [("rare_swap_opened", {"spare": False}), ("rare_noted", {"skill": ROAD, "set": {}})]
    assert not ledger_lines([*quiet, ("rare_marked", {"set": {}})], DATA)


def test_d208_the_narrator_and_the_page_are_told_what_is_ready() -> None:
    sim = knows(EMBERS, ROAD)
    said = "\n".join(rare_use.lines(sim.state, DATA))
    assert "Pocket Embers" in said and "use_rare_skill" in said and "Marked trees" not in said
    fight(sim, "strike")
    assert "move rare" in "\n".join(rare_use.lines(sim.state, DATA))
    first, second = rare_use.rows(sim.state, DATA)
    assert (first["id"], first["ready"], first["status"]) == (EMBERS, True, "Ready: 3 left")
    assert (second["status"], second["can_ready"]) == ("Not ready", False)
    sim.state.rare_swap = True
    assert rare_use.rows(sim.state, DATA)[1]["can_ready"]
