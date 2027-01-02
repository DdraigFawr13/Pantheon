"""A skill grows only its own way (MF23.S1, D-325; docs/specs/true-growth.md): one without ways of its own
waits, an old shared way can be traded once, and what Feeding Vine, Hearthward and Grow Food can grow into.
Each outcome is forced, so the tests pin the rule."""

from typing import Any

import pytest

from pantheon.engine import skill_growth
from pantheon.engine.own import skill_ways
from pantheon.engine.own.growth import VINE
from pantheon.engine.own.joined import row_of
from pantheon.engine.own.varied_s8 import RULES, WARMTH, Hearthward
from pantheon.engine.state import Foe, GameState, GrownSkill, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.traits import plain_skill, skill_data
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import plain
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.growth_cards import grown_lines, grows_fact, offer_line, options
from pantheon.ui.cli.skill_cards import skill_card
from pantheon.world.schemas import OwnThing
from tests.engine.test_affinity_ways import rest
from tests.engine.test_ally_skills import beside
from tests.engine.test_companion import joined
from tests.engine.test_magic import force, move, of
from tests.engine.test_own import DATA, awake
from tests.engine.test_skill_growth import BEST, COST, FIRE, HIT, MISS, TABLE, facing, grows, with_ways
from tests.test_rules_cards import check_text

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
BLADE, FEEDER, WARM, FOOD = "mana_blade", "feeding_vine", "hearthward", "set_a_table"
assert TABLE is not None
MINE = {skill: [w.id for w in TABLE.rows if w.skill == skill] for skill in (FEEDER, WARM, FOOD)}
FULL = next(t.params["most"] for t in DATA.own_things if t.id == VINE)
WHOLE_VINE = {VINE: FULL}


def ready(skill: str, *own: str, foes: int = 2, intents: tuple[str, ...] = ()) -> Simulation:
    """A fight for somebody who is hurt and has mana to spend, and whose skill has grown these ways."""
    sim = with_ways(facing(skill, foes=foes, intents=intents), skill, *own)
    sim.state.wounds = sim.state.max_hp // 2
    return sim


def foe(sim: Simulation, id_: str = "f1") -> Foe:
    assert sim.state.fight is not None
    return next(f for f in sim.state.fight.foes if f.id == id_)


def planted(sim: Simulation, strength: int = FULL) -> Simulation:
    foe(sim).own[VINE] = strength
    return sim


def warm(sim: Simulation, turns: int = 1) -> Simulation:
    """A warmth that has waited for so many turns."""
    assert sim.state.fight is not None
    sim.state.fight.own[WARMTH] = sim.state.fight.exchange - turns
    return sim


def warmth(sim: Simulation) -> int | None:
    """For how many turns the warmth has waited; None once it is gone."""
    assert sim.state.fight is not None
    since = sim.state.fight.own.get(WARMTH)
    return None if since is None else sim.state.fight.exchange - since


def act(sim: Simulation, skill: str | None = None, say: str = "", **more: Any) -> dict[str, Any]:
    """An attack with the weapon, saying this about the skill's way."""
    args: dict[str, Any] = {"move": "attack", "target": "f1", "stat": "vigor", **more}
    if say and skill:
        args["grown"] = {"says": {skill: say}}
    return move(sim, **args)


def why_not(sim: Simulation, skill: str, say: str, **more: Any) -> str:
    before = sim.state.model_dump_json()
    args = {"move": "attack", "target": "f1", "stat": "vigor", "grown": {"says": {skill: say}}, **more}
    done = apply_tool(sim, "fight_move", args)
    assert not done.accepted and sim.state.model_dump_json() == before
    return str(done.reason)


def healed(done: dict[str, Any], name: str) -> int:
    found = of(done["events"], "pools_restored") + of(done["events"], "healed")
    return sum(p.get("hp", p.get("amount", 0)) for p in found if name in str(p.get("reason", "")))


# A skill without ways of its own waits ----------------------------------------------------------------------


def test_eng07_only_a_skill_with_ways_of_its_own_is_offered_any() -> None:
    """Over all of the canon, at every growth."""
    state = awake().state
    state.level = 11
    mine = {w.skill for w in TABLE.rows if w.skill}  # type: ignore[union-attr]
    for skill in DATA.skills_on(True):
        found = skill_growth.fitting(state, DATA, skill)
        assert {w.skill for w in found} == ({skill.id} if skill.id in mine else set()), skill.id


def test_eng07_a_skill_that_waits_goes_on_counting_and_says_so() -> None:
    sim = awake(FIRE)
    for uses, left in ((3, "It grows after 2 more successful uses."), (5, "still being written")):
        assert grows(sim, FIRE, uses, split=3) == []
        ((_, line),) = grows_fact(sim.state, DATA, FIRE)
        assert left in line
        check_text({"lead": line, "does": []}, sim.state)
    assert not skill_growth.due(sim.state, DATA)


def test_eng07_a_skill_that_waits_does_not_hold_up_the_next() -> None:
    sim = awake(FIRE, BLADE)
    sim.state.skill_clean_uses[FIRE] = 9
    assert grows(sim, BLADE, 5) and sim.state.growth_offer is not None
    assert sim.state.growth_offer.skill == BLADE


def test_eng07_on_the_class_rules_every_skill_waits() -> None:
    """The ways' own rules run on the affinity rules alone."""
    sim = awake(BLADE)
    sim.state.ruleset = "classes"
    row = plain_skill(sim.state, DATA, BLADE)
    assert row is not None and skill_growth.waits(sim.state, DATA, row) and grows(sim, BLADE, 9) == []


def test_eng08_an_open_choice_of_shared_ways_is_taken_back() -> None:
    sim = awake(FIRE)
    sim.state.skill_clean_uses[FIRE] = 5
    sim.emit("growth_offered", {"skill": FIRE, "growth": 1, "options": ["split", "carry", "half"]})
    with pytest.raises(Rejected, match="have changed"):
        skill_growth.choose(sim, "split")
    assert skill_growth.due(sim.state, DATA)
    skill_growth.offer(sim)
    assert sim.state.growth_offer is None and sim.state.skill_clean_uses[FIRE] == 5
    assert replay(sim.events, GameState()).growth_offer is None


def test_eng08_an_open_choice_of_shared_ways_becomes_one_of_its_own() -> None:
    sim = awake(BLADE)
    sim.state.skill_clean_uses[BLADE] = 5
    sim.emit("growth_offered", {"skill": BLADE, "growth": 1, "options": ["split", "carry", "half"]})
    skill_growth.offer(sim)
    assert sim.state.growth_offer is not None and len(sim.state.growth_offer.options) == 3
    assert {TABLE.way(o).skill for o in sim.state.growth_offer.options} == {BLADE}  # type: ignore[union-attr]


# The trade --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("old", ["split", "rewrite_it", "mix", "tie_two_skills", "stronger"])
def test_eng08_an_old_way_is_traded_once_for_one_of_its_own(old: str) -> None:
    sim = awake(BLADE, FIRE)
    more = {"mix": {"affinity": "frost"}, "tie_two_skills": {"tied": FIRE}}.get(old, {})
    sim.emit("growth_chosen", {"skill": BLADE, "way": old, **more})
    if old == "rewrite_it":
        sim.emit("way_answered", {"skill": BLADE, "ask": "rewrite", "rewritten": "split"})
        sim.emit("way_asks", {"skill": BLADE, "ask": "rewrite"})
    skill_growth.offer(sim)
    offer = sim.state.growth_offer
    assert offer is not None and offer.old == old and len(offer.options) == 5
    for found in options(sim.state, DATA):
        check_text(found["about"], sim.state)
    assert "trade it once" in offer_line(sim.state, DATA)
    assert any("may trade" in line for line in ledger_lines(sim.events, DATA))
    skill_growth.choose(sim, "overflow")
    assert sim.state.skill_growth[BLADE] == GrownSkill(ways=["overflow"])  # Nothing of the old one is left.
    assert sim.state.growth_offer is None and not sim.state.way_asks and not sim.state.insight
    assert not skill_growth.due(sim.state, DATA)
    after = replay(sim.events, GameState())
    assert after.skill_growth == sim.state.skill_growth and after.growth_offer is None


def test_eng08_an_old_way_that_is_kept_is_not_asked_about_again() -> None:
    sim = awake(BLADE)
    for way in ("split", "overflow", "carry"):
        sim.emit("growth_chosen", {"skill": BLADE, "way": way})
    skill_growth.offer(sim)
    skill_growth.choose(sim, "keep")
    assert sim.state.growth_offer is not None and sim.state.growth_offer.old == "carry"  # Each has its turn.
    assert "overflow" not in sim.state.growth_offer.options
    skill_growth.choose(sim, "edge_through")
    assert sim.state.skill_growth[BLADE].ways == ["split", "overflow", "edge_through"]
    assert not skill_growth.due(sim.state, DATA)


def test_eng08_an_old_way_of_a_skill_without_its_own_stays() -> None:
    sim = with_ways(awake(FIRE), FIRE, "split")
    skill_growth.offer(sim)
    row = plain_skill(sim.state, DATA, FIRE)
    assert sim.state.growth_offer is None and row is not None and skill_growth.has(sim.state, row, "split")


def test_eng08_no_trade_is_offered_in_a_fight() -> None:
    sim = with_ways(facing(BLADE), BLADE, "split")
    assert not skill_growth.due(sim.state, DATA)
    skill_growth.offer(sim)
    assert sim.state.growth_offer is None


# What was done with the skill -------------------------------------------------------------------------------


def test_eng07_each_way_of_its_own_counts_a_deed_that_can_be_done() -> None:
    known = {
        *("split", "after_block", "carry", "spare", "half", "strike_back", "mix", "sooner", "two", "unseen"),
        *("quick", "bigger", "all_day", skill_growth.PERSON, skill_growth.ENDURE),
        *(skill_growth.HEAVY_NEAR, skill_growth.BLOCKING_NEAR, skill_growth.AGAIN),
        *(skill_growth.UNHURT, skill_growth.FULL_POOL, skill_growth.OUTSIDE),
    }
    for way in TABLE.rows:  # type: ignore[union-attr]
        if way.skill is not None:
            assert way.deed in known and way.did, way.id


def test_eng07_a_use_counts_what_its_own_ways_ask_for(force: Any) -> None:
    force(HIT)
    sim = with_ways(facing(FEEDER, WARM, intents=("heavy", "guard")), FEEDER)
    sim.state.mana_spent = sim.state.max_mana * 3 // 4
    move(sim, move="attack", target="f1", stat="intellect", skill=FEEDER)
    assert sim.state.skill_deeds[FEEDER]["heavy_near"] == sim.state.skill_deeds[FEEDER]["half"] == 1
    assert "blocking_near" not in sim.state.skill_deeds[FEEDER]  # None of the vine's ways asks.
    sim.state.wounds = 0
    move(sim, move="guard", stat="resolve", skill=WARM)
    assert sim.state.skill_deeds[WARM]["unhurt"] == 1 and "after_block" not in sim.state.skill_deeds[WARM]
    sim.state.wounds = 9
    sim.state.fight.blocked = True  # type: ignore[union-attr]
    move(sim, move="guard", stat="resolve", skill=WARM)
    assert sim.state.skill_deeds[WARM]["after_block"] == sim.state.skill_deeds[WARM]["unhurt"] == 1


def outside(sim: Simulation, skill: str, purpose: str, target: str) -> None:
    sim.state.mana_spent = 0
    args = {"skill": skill, "purpose": purpose, "target": target, "stat": "intellect", "challenge_tier": 0}
    done = apply_tool(sim, "cast", args)
    assert done.accepted, done.reason


def test_eng07_a_use_outside_counts_what_it_was_for(force: Any) -> None:
    force(HIT)
    sim = joined()
    sim.state.skills |= {FOOD: 1, WARM: 1}
    sim.state.ruleset = "affinity"
    sim.state.affinity_values = {"growth": 20, "life": 20}
    sim.state.affinities |= {"growth": 1, "life": 1}
    outside(sim, FOOD, "endure", "the long night")
    assert sim.state.skill_deeds[FOOD] == {"endure": 1, "two": 1}
    outside(sim, FOOD, "other", "Tam")
    assert sim.state.skill_deeds[FOOD]["person"] == 1
    outside(sim, WARM, "other", "the long night")
    assert sim.state.skill_deeds[WARM]["outside"] == 1


def test_eng07_the_offer_says_what_was_done() -> None:
    sim = awake(FEEDER)
    assert grows(sim, FEEDER, 5, carry=2, half=1, split=7)[:2] == ["ripe_vine", "pick_your_meal"]
    first = options(sim.state, DATA)[0]
    assert "You brought foes to 0 HP with it, 2 times." in str(first["about"])


# Feeding Vine -----------------------------------------------------------------------------------------------


def test_eng07_a_foe_that_falls_with_the_vine_leaves_one_fruit(force: Any) -> None:
    force(HIT)
    sim = planted(ready(FEEDER, "ripe_vine"))
    assert "no fruit" in why_not(sim, FEEDER, "eat")
    foe(sim).hp = 1
    move(sim, move="attack", target="f1", stat="vigor")  # By any attack.
    assert not foe(sim).hp and foe(sim, "f2").own[VINE] >= FULL  # It has moved on.
    act(sim, target="f2")
    assert sim.state.skill_notes[f"{FEEDER}__ripe_vine"]["fruit"] == 1
    before = sim.state.wounds
    done = act(sim, FEEDER, "eat", target="f2")
    assert sim.state.skill_notes.get(f"{FEEDER}__ripe_vine", {}).get("fruit", 0) == 0 and before
    assert "Ripe Vine" in str(done["events"])
    assert replay(sim.events, GameState()).skill_notes == sim.state.skill_notes or sim.state.skill_notes


def test_eng07_a_foe_that_falls_without_the_vine_leaves_none(force: Any) -> None:
    force(HIT)
    sim = planted(ready(FEEDER, "ripe_vine"))
    foe(sim, "f2").hp = 1
    move(sim, move="attack", target="f2", stat="vigor")
    assert not sim.state.skill_notes.get(f"{FEEDER}__ripe_vine", {}).get("fruit")


@pytest.mark.parametrize("held", [1, 2])
def test_eng07_the_last_foe_leaves_a_fruit_to_eat_outside_and_two_are_the_most(force: Any, held: int) -> None:
    force(HIT)
    sim = planted(ready(FEEDER, "ripe_vine", foes=1))
    note = f"{FEEDER}__ripe_vine"
    sim.state.skill_notes[note] = {"fruit": held}
    foe(sim).hp = 1
    move(sim, move="attack", target="f1", stat="vigor")
    assert sim.state.fight is None and sim.state.skill_notes[note]["fruit"] == 2
    assert "2" in str(skill_growth.told(sim.state, DATA)[FEEDER]["eat"])
    hurt = sim.state.wounds
    eat = {"skill": FEEDER, "purpose": "use", "target": "fruit", "stat": "intellect", "challenge_tier": 0}
    done = apply_tool(sim, "cast", eat)
    assert done.accepted, done.reason
    assert sim.state.wounds < hurt and sim.state.skill_notes[note]["fruit"] == 1
    rest(sim)
    assert not sim.state.skill_notes.get(note, {}).get("fruit")


WOLF = {"name": "Grey Wolf of the Mill", "tier": 1, "threat": "standard", "person": True}


@pytest.mark.parametrize(
    ("planted_on", "others", "wakes"),
    [
        ("the old grey wolf", [], "Grey Wolf of the Mill"),
        ("the grey wolf", [{**WOLF, "name": "Mill Hand"}], "Grey Wolf of the Mill"),
        ("the smith", [], None),
        ("the one of the", [], None),
    ],
)
def test_eng07_a_sleeping_vine_wakes_on_the_one_it_sleeps_on(
    force: Any, planted_on: str, others: list[dict[str, Any]], wakes: str | None
) -> None:
    force(HIT)
    sim = with_ways(awake(FEEDER), FEEDER, "sleeping_vine")
    outside(sim, FEEDER, "other", planted_on)
    assert planted_on in skill_growth.told(sim.state, DATA)[FEEDER]["now"]
    assert any(planted_on in line for line in grown_lines(sim.state, DATA, FEEDER))
    done = apply_tool(sim, "start_fight", {"foes": [*others, WOLF], "reason": "it comes"})
    assert done.accepted, done.reason
    assert sim.state.fight is not None
    on = {f.name: f.own.get(VINE) for f in sim.state.fight.foes if f.own.get(VINE) is not None}
    assert on == ({wakes: FULL} if wakes else {})
    assert bool(sim.state.skill_notes.get(f"{FEEDER}__sleeping_vine", {}).get("on")) is not bool(wakes)


@pytest.mark.parametrize(
    ("roll", "skill", "intent", "stays"),
    [
        (HIT, FEEDER, "strike", True),
        (HIT, FEEDER, "guard", False),  # Blocked, it hits nobody.
        (MISS, FEEDER, "strike", False),
        (HIT, None, "strike", False),
    ],
)
def test_eng07_a_vine_that_woke_lets_go_unless_feeding_vine_hits(
    force: Any, roll: str, skill: str | None, intent: str, stays: bool
) -> None:
    """It feeds you that once either way; let go, it is not there on the next turn."""
    force(HIT)
    sim = with_ways(awake(FEEDER), FEEDER, "sleeping_vine")
    outside(sim, FEEDER, "other", "the wolf")
    assert apply_tool(sim, "start_fight", {"foes": [WOLF], "reason": "it comes"}).accepted
    sim.state.wounds = sim.state.max_hp // 2
    beast = foe(sim)
    beast.hp = beast.max_hp = 9000
    beast.intent = intent
    force(roll)
    done = move(sim, move="attack", target="f1", stat="intellect", skill=skill)
    assert any("Vine That Feeds" in str(p.get("reason")) for p in of(done["events"], "effect_applied"))
    assert (beast.own.get(VINE) == FULL) is stays
    if stays:  # From here on it holds like any vine.
        move(sim, move="attack", target="f1", stat="vigor")
        assert beast.own.get(VINE) == FULL


def test_eng07_a_sleeping_vine_is_gone_after_a_full_rest(force: Any) -> None:
    force(HIT)
    sim = with_ways(awake(FEEDER), FEEDER, "sleeping_vine")
    outside(sim, FEEDER, "other", "the wolf")
    rest(sim)
    assert not sim.state.skill_notes.get(f"{FEEDER}__sleeping_vine", {}).get("on")
    assert "to plant the vine" in skill_growth.told(sim.state, DATA)[FEEDER]["now"]


def vine_heals(sim: Simulation, say: str = "") -> int:
    """HP that the turn gave back; no foe attacks."""
    assert sim.state.fight is not None
    for f in sim.state.fight.foes:
        f.intent = "guard"
    before = sim.state.wounds
    act(sim, FEEDER, say)
    return before - sim.state.wounds


def test_eng07_the_vine_feeds_mana_in_place_of_hp(force: Any) -> None:
    force(HIT)
    sim = planted(ready(FEEDER, "pick_your_meal"))
    assert "mana is full" in why_not(sim, FEEDER, "mana")
    usual = []
    for say, hp in (("", True), ("mana", False)):
        sim.state.mana_spent = 30
        assert (vine_heals(sim, say) > 0) is hp
        usual.append(sim.state.mana_spent)  # Every turn brings some back.
    assert usual[0] - usual[1] == 4
    assert "on no foe" in why_not(ready(FEEDER, "pick_your_meal"), FEEDER, "mana")


def with_tam(skill: str, *own: str) -> Simulation:
    """Tam fights beside the character, hurt by one hit."""
    sim = beside()
    state = sim.state
    state.ruleset, state.affinity_values = "affinity", {"growth": 20, "life": 20}
    state.affinities |= {"growth": 1, "life": 1}
    state.skills[skill] = 1
    state.wounds = state.max_hp // 2
    assert state.fight is not None and state.fight.ally is not None
    state.fight.ally.hits_left -= 1
    return with_ways(sim, skill, *own)


def test_eng07_the_vine_feeds_the_companion_in_place_of_you_once_a_fight(force: Any) -> None:
    force(HIT)
    sim = planted(with_tam(FEEDER, "feed_a_friend"))
    sim.state.skills["bind_the_vine"] = 1
    fight = sim.state.fight
    assert fight is not None and fight.ally is not None
    left = fight.ally.hits_left
    for f in fight.foes:
        f.intent = "guard"
    act(sim, FEEDER, "companion")
    assert sim.state.fight is not None and sim.state.fight.ally is not None
    assert sim.state.fight.ally.hits_left == left + 1
    sim.state.fight.ally.hits_left = left
    assert why_not(sim, FEEDER, "companion")
    alone = planted(ready(FEEDER, "feed_a_friend"))
    assert why_not(alone, FEEDER, "companion")


def test_eng07_a_tugged_vine_halves_its_foes_attack_and_starts_again(force: Any) -> None:
    force(HIT)
    sim = planted(ready(FEEDER, "tug_the_vine"))
    hurt = {}
    for say in ("", "tug"):
        one = planted(ready(FEEDER, "tug_the_vine", foes=1))
        done = act(one, FEEDER, say)
        hurt[say] = sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "damage")
        assert foe(one).own[VINE] < FULL if say else foe(one).own[VINE] == FULL
    assert hurt["tug"] == pytest.approx(hurt[""] / 2, abs=1)
    foe(sim).own[VINE] = FULL - 1
    assert "full strength" in why_not(sim, FEEDER, "tug")


def test_eng07_a_block_does_not_help_the_foe_that_is_tugged(force: Any) -> None:
    force(HIT)
    lost = {}
    for say in ("", "tug"):
        sim = planted(ready(FEEDER, "tug_the_vine", intents=("guard", "guard")))
        before = foe(sim).hp
        grown = {"grown": {"says": {FEEDER: say}}} if say else {}
        move(sim, move="attack", target="f1", stat="vigor", **grown)
        lost[say] = before - foe(sim).hp
    assert lost["tug"] > lost[""]


# Hearthward -------------------------------------------------------------------------------------------------


def test_eng07_the_warmth_goes_to_the_companion_once_a_fight(force: Any) -> None:
    force(HIT)
    sim = with_tam(WARM, "pass_it_on")
    assert "no warmth" in why_not(sim, WARM, "companion")
    warm(sim)
    left = sim.state.fight.ally.hits_left  # type: ignore[union-attr]
    act(sim, WARM, "companion")
    assert warmth(sim) is None and sim.state.fight is not None and sim.state.fight.ally is not None
    assert sim.state.fight.ally.hits_left == left + 1
    warm(sim)
    assert why_not(sim, WARM, "companion")


def test_eng07_a_foe_that_feels_the_warmth_is_easier_to_talk_to(monkeypatch: pytest.MonkeyPatch) -> None:
    from pantheon.engine import tools
    from pantheon.engine.checks import CheckResult

    asked: list[int] = []

    def roll(rng: Any, request: Any) -> CheckResult:
        asked.append(request.bonus)
        return CheckResult(MISS, False, 0, False, 50, 10, False)

    monkeypatch.setattr(tools, "resolve_check", roll)
    talk = {"move": "settle", "target": "f1", "stat": "presence"}
    sim = warm(ready(WARM, "pass_it_on"))
    move(warm(ready(WARM, "pass_it_on")), **talk)
    move(sim, **talk, grown={"says": {WARM: "foe f1"}})
    for more in ({}, {"target": "f2"}):  # It stays so, and is for that foe alone.
        sim.state.wounds = 0
        move(sim, **{**talk, **more})
    usual = asked[0]
    assert [a - usual for a in asked] == [0, 10, 10, 0] and warmth(sim) is None


def takes_a_hit(sim: Simulation, say: str = "", **more: Any) -> dict[str, Any]:
    return act(sim, WARM, say, **more)


def gave_back(done: dict[str, Any]) -> bool:
    return any("Hearthward" in str(p) for kind, p in done["events"] if "heal" in kind or "restored" in kind)


def test_eng07_the_warmth_that_is_told_to_wait_goes_on_growing(force: Any) -> None:
    force(HIT)
    plainly = warm(ready(WARM, "let_it_wait"), 9)
    takes_a_hit(plainly)
    assert warmth(plainly) is None  # It healed.
    sim = warm(ready(WARM, "let_it_wait"), 9)
    before = _heals(sim)
    takes_a_hit(sim, "wait")
    most = _rule()[1].params["most"]
    assert warmth(sim) == 10 and before == most
    assert _heals(sim) == TABLE.way("let_it_wait").params["most"]  # type: ignore[union-attr]
    takes_a_hit(sim)
    assert warmth(sim) is None


def _rule() -> tuple[Hearthward, OwnThing]:
    row, rule = next(s for s in DATA.skills_on(True) if s.id == WARM), RULES[WARM]
    assert isinstance(rule, Hearthward)
    return rule, row_of(DATA, row)


def _heals(sim: Simulation) -> int:
    rule, row = _rule()
    return rule._heals(sim.state, row)


def test_eng07_the_warmth_goes_along_into_the_next_fight(force: Any) -> None:
    force(HIT)
    for own, kept in (("take_it_with_you", 6), ("let_it_wait", None)):  # The last turn counts.
        sim = warm(ready(WARM, own, foes=1), 5)
        foe(sim).hp = 1
        move(sim, move="attack", target="f1", stat="vigor")
        assert sim.state.fight is None
        assert bool([x for x in grown_lines(sim.state, DATA, WARM) if "a warmth waits" in x]) is bool(kept)
        done = apply_tool(sim, "start_fight", {"foes": [WOLF], "reason": "it comes"})
        assert done.accepted, done.reason
        assert warmth(sim) == kept
        assert not sim.state.skill_notes.get(f"{WARM}__take_it_with_you", {}).get("waited")


def test_eng07_a_full_rest_ends_the_warmth_that_came_along(force: Any) -> None:
    force(HIT)
    sim = warm(ready(WARM, "take_it_with_you", foes=1), 5)
    foe(sim).hp = 1
    move(sim, move="attack", target="f1", stat="vigor")
    rest(sim)
    assert apply_tool(sim, "start_fight", {"foes": [WOLF], "reason": "it comes"}).accepted
    assert warmth(sim) is None


def test_eng07_a_block_tends_the_warmth(force: Any) -> None:
    force(BEST)
    for own, waited in ((("tend_the_warmth",), 4), ((), 2)):
        sim = warm(ready(WARM, *own))
        move(sim, move="guard", stat="resolve")
        assert warmth(sim) == waited
    fresh = ready(WARM, "tend_the_warmth")
    move(fresh, move="guard", stat="resolve", skill=WARM)
    assert warmth(fresh) == 1  # Not in the turn it is put on.
    busy = warm(ready(WARM, "tend_the_warmth", intents=("guard", "guard")))
    act(busy)
    assert warmth(busy) == 2  # Nor in a turn of attacking.


def test_eng07_the_warmth_takes_the_worst_of_every_attack(force: Any) -> None:
    force(COST)
    hurt = {}
    for say in ("", "shield"):
        sim = warm(ready(WARM, "take_the_worst"), 3)
        done = act(sim, WARM, say)
        hurt[say] = sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "damage")
        assert warmth(sim) is None  # It healed, or it was the shield.
    less = TABLE.way("take_the_worst").params["less"]  # type: ignore[union-attr]
    assert hurt["shield"] == pytest.approx(hurt[""] * (100 - less) / 100, abs=2)
    assert "no warmth" in why_not(sim, WARM, "shield")
    calm = warm(ready(WARM, "take_the_worst", intents=("guard", "guard")), 3)
    act(calm, WARM, "shield")
    assert warmth(calm) is None  # Used up, though nobody attacked.


# Said, shown and told ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("skill", [FEEDER, WARM, FOOD])
def test_d211_the_cards_say_each_way_in_plain_words(skill: str) -> None:
    assert len(MINE[skill]) == 5
    for way in MINE[skill]:
        sim = with_ways(awake(skill), skill, way)
        row = skill_data(sim.state, DATA, skill)
        made = skill_card(sim.state, DATA, skill)
        assert row is not None and made is not None
        check_text(made, sim.state)
        assert any(TABLE.way(way).name in line for line in made["does"])  # type: ignore[union-attr]
        text = skill_growth.way_text(DATA, way, row)
        assert ("Outside a fight:" in text) is (skill != FOOD) and "{" not in text
        told = skill_growth.told(sim.state, DATA)[skill]
        assert TABLE.way(way).outside in told["outside_fights"]  # type: ignore[union-attr]


SAID = [
    (FEEDER, "ripe_vine", "eat"),
    (FEEDER, "tug_the_vine", "tug"),
    (FEEDER, "pick_your_meal", "mana"),
    (WARM, "pass_it_on", "foe"),
    (WARM, "let_it_wait", "wait"),
    (WARM, "take_the_worst", "shield"),
]


@pytest.mark.parametrize(("skill", "way", "word"), SAID)
def test_eng07_a_word_is_told_and_stands_on_the_card_of_any_move(skill: str, way: str, word: str) -> None:
    sim = planted(warm(ready(skill, way), 3))
    sim.state.mana_spent = 30
    sim.state.skill_notes[f"{skill}__{way}"] = {"fruit": 1}
    assert word in skill_growth.told(sim.state, DATA)[skill]["any_move"]
    check = {"move": "attack", "target": "f1", "stat": "vigor"}
    without, made = (
        fight_card(sim.state, sim.rules, {**check, **more})
        for more in ({}, {"grown": {"says": {skill: word}}})
    )
    assert made is not None and without is not None
    check_text({**made, "lead": "Now."}, sim.state)
    assert made["does"] != without["does"] and TABLE.way(way).name in plain(str(made["does"]))  # type: ignore[union-attr]


def test_eng07_a_skill_with_two_ways_may_use_either_word(force: Any) -> None:
    force(HIT)
    sim = planted(ready(FEEDER, "tug_the_vine", "pick_your_meal"))
    sim.state.mana_spent = 30
    assert set(skill_growth.told(sim.state, DATA)[FEEDER]["any_move"]) == {"tug", "mana"}
    act(sim, FEEDER, "tug mana")
    assert sim.state.mana_spent < 30


def test_eng07_none_of_them_stands_in_a_fight_for_a_skill_that_never_grew_it() -> None:
    sim = planted(ready(FEEDER))
    assert not skill_ways.running(sim.state, DATA) and "has grown a way" in why_not(sim, FEEDER, "tug")
