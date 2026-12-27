"""Play types outside fights: speak, scout and endure, and the one offer (play-types.md J3, J5; MP.S3, D-180).

The canon skills are used as they are; each cast's outcome is forced, so the tests pin the rule, not the dice.
"""

from collections import Counter
from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import lasting, tools, weeks
from pantheon.engine.checks import Outcome, resolve_check
from pantheon.engine.progression import pick_skill
from pantheon.engine.state import GameState, Lasting, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview, tool_definition
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines, sheet
from pantheon.ui.cli.words import skill_words
from pantheon.world.loader import _magic_problems
from pantheon.world.schemas import Purpose
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import from_before, made
from tests.engine.test_magic import DATA, HOUND, WOLF, character, fight, force, of
from tests.engine.test_weeks import settled
from tests.test_effects import BRUTE
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

SPEAK = {"purpose": "speak", "target": "the river about the ferry", "stat": "intellect", "challenge_tier": 1}
SCOUT = {"purpose": "scout", "target": "the mill", "stat": "resolve", "challenge_tier": 1}
ENDURE = {"purpose": "endure", "target": "cold", "stat": "resolve", "challenge_tier": 1}
SEARCH = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1}


def holder(*skills: str) -> Simulation:
    return character(*skills, rules=CANON)


def do(sim: Simulation, tool: str, **args: Any) -> dict[str, Any]:
    start = len(sim.events)
    result = apply_tool(sim, tool, args)
    assert result.accepted, result.reason
    return {"result": result.data, "events": sim.events[start:]}


def no(sim: Simulation, tool: str, **args: Any) -> str:
    start = len(sim.events)
    result = apply_tool(sim, tool, args)
    assert not result.accepted
    assert len(sim.events) == start  # A refused call changes nothing (ENG-02).
    return result.reason


def rest(sim: Simulation) -> None:
    sim.rested, sim.call_counts = False, Counter()  # A later turn.
    do(sim, "advance_time", span="rest", reason="sleep")


# J3 -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", [Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST])
def test_speak_leaves_a_spell_on_any_outcome_but_failure(force: Any, outcome: Outcome) -> None:
    sim = holder("what_the_river_saw")
    force(outcome)
    done = do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    assert of(done["events"], "check_resolved")[0]["difficulty"] == "hard"
    kinds = [t for t, _ in done["events"]]
    assert kinds.index("spell_worked") < kinds.index("lasting_set")
    held = Lasting(skill="what_the_river_saw", target="the river about the ferry", day=0)
    assert sim.state.lasting == {"speak": held}
    assert "uses: speak" in done["result"]["summary"] and "may not know" in done["result"]["summary"]


def test_a_failed_cast_costs_mana_leaves_nothing_and_is_the_skills_use(force: Any) -> None:
    sim = holder("what_the_river_saw", "y_call_a_spirit")
    mana = sim.state.mana
    force(Outcome.FAILURE)
    done = do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    assert sim.state.mana == mana - 10 and sim.state.lasting == {}
    assert "brings nothing" in done["result"]["summary"]
    why = no(sim, "cast", skill="what_the_river_saw", **SPEAK)
    assert why == "Ask the Water can be used again after a full rest or on a new day"
    do(sim, "cast", skill="y_call_a_spirit", **SPEAK)  # Another skill still may.
    assert sim.state.lasting == {}
    rest(sim)  # Nothing was held, but the use comes back.
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)


def test_speak_helps_one_check_in_odds_and_roll(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    sim = holder("what_the_river_saw")
    assert no(sim, "request_check", **SEARCH, uses="speak") == "no speak spell is still with the character"
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    monkeypatch.setattr(tools, "resolve_check", resolve_check)  # The real roll, so its chance is real.
    plain = check_preview(sim.state, DATA, SEARCH).chance
    helped = check_preview(sim.state, DATA, {**SEARCH, "uses": "speak"}).chance
    assert plain is not None and helped == plain + 15
    done = do(sim, "request_check", **SEARCH, uses="speak")
    (rolled,) = of(done["events"], "check_resolved")
    assert rolled["chance"] == helped and ["Ask the Water", 15] in rolled["bonuses"]
    kinds = [t for t, _ in done["events"]]
    assert kinds.index("check_resolved") < kinds.index("lasting_spent")
    assert sim.state.lasting == {}
    assert "no speak spell" in no(sim, "request_check", **SEARCH, uses="speak")  # Once.
    assert "Ask the Water is spent on this check" in ledger_lines(done["events"], DATA)


def test_a_lasting_spell_is_refused_in_a_trial_a_fight_and_a_cast(force: Any) -> None:
    sim = holder("what_the_river_saw", "leave_the_chair")
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    why = no(sim, "cast", skill="leave_the_chair", **SCOUT, uses="speak")
    assert "a cast cannot carry uses" in why
    with pytest.raises(tools.Rejected, match="no lasting spell helps in a Trial"):
        check_preview(sim.state, DATA, {**SEARCH, "uses": "speak", "trial_hook": 1})
    fight(sim, "strike")
    with pytest.raises(tools.Rejected, match="outside a fight"):
        check_preview(sim.state, DATA, {**SEARCH, "uses": "speak"})
    assert "in a fight" in no(sim, "request_check", **SEARCH, uses="speak")
    assert "speak" in sim.state.lasting


def test_scout_shows_two_intents_and_leaves_omens(force: Any) -> None:
    sim = holder("leave_the_chair")
    foes = {"foes": [HOUND, WOLF, BRUTE], "reason": "they wait at the mill"}
    assert no(sim, "start_fight", **foes, scouted=True) == "no scout spell is still with the character"
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="leave_the_chair", **SCOUT)
    done = do(sim, "start_fight", **foes, scouted=True)
    assert sim.state.fight is not None and sim.state.lasting == {}
    seen = of(done["events"], "intents_scouted")
    assert [s["foe"] for s in seen] == ["f1", "f2", "f3"]
    assert [f.intent_queue for f in sim.state.fight.foes] == [s["intents"] for s in seen]
    assert all(len(s["intents"]) == 2 for s in seen)
    then = {i.id: i.then for i in DATA.combat.intents}
    for foe, s in zip(sim.state.fight.foes, seen, strict=True):  # They follow the rule of play (D-080).
        for shown, after in zip([foe.intent, *s["intents"]], s["intents"], strict=False):
            assert then[shown] in (None, after)
    assert sim.state.fight.foreseen is False
    assert of(done["events"], "lasting_spent") == [
        {"purpose": "scout", "skill": "leave_the_chair", "on": "fight"}
    ]
    said = ledger_lines(done["events"], DATA)
    assert any(line.startswith("Scouted: Ash Hound will: ") for line in said)
    first = seen[2]["intents"]
    force(Outcome.FAILURE)
    do(sim, "fight_move", move="guard", stat="vigor")
    brute = sim.state.fight.foes[2]
    assert (brute.intent, brute.intent_queue) == (first[0], first[1:])  # What was shown is what comes.
    assert replay(sim.events).model_dump() == sim.state.model_dump()


def test_a_fight_not_scouted_shows_nothing_and_keeps_the_spell(force: Any) -> None:
    sim = holder("leave_the_chair")
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="leave_the_chair", **SCOUT)
    fight(sim, "strike")
    assert sim.state.fight is not None and "scout" in sim.state.lasting
    assert all(f.intent_queue == [] for f in sim.state.fight.foes)


def test_scout_helps_one_check(force: Any) -> None:
    sim = holder("y_frozen_breath")
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="y_frozen_breath", **SCOUT)
    done = do(sim, "request_check", **SEARCH, uses="scout")
    assert ["Frozen Breath", 15] in of(done["events"], "check_resolved")[0]["bonuses"]
    assert sim.state.lasting == {}
    assert "no scout spell" in no(sim, "start_fight", foes=[HOUND], reason="late", scouted=True)


@pytest.mark.parametrize("target", ["cold", "Cold", "hazard:cold"])
def test_endure_stops_a_hazard(force: Any, target: str) -> None:
    sim = holder("hold_the_hour")
    force(Outcome.SUCCESS)
    done = do(sim, "cast", skill="hold_the_hour", **{**ENDURE, "target": target})
    assert of(done["events"], "check_resolved")[0]["difficulty"] == "routine"
    hurt = {"kind": "damage", "reason": "the pass"}
    why = no(sim, "apply_effect", **hurt, source="hazard: Cold ")
    assert why.startswith("Hold Off Harm keeps") and "from hurting the character" in why
    do(sim, "apply_effect", **hurt, source="hazard:fire")  # Other hazards still hurt.
    assert sim.state.wounds > 0
    rest(sim)
    do(sim, "apply_effect", **hurt, source="hazard:cold")


def test_lasting_spells_end_at_rest(force: Any) -> None:
    sim = holder("what_the_river_saw", "hold_the_hour")
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    do(sim, "cast", skill="hold_the_hour", **ENDURE)
    do(sim, "advance_time", span="short_rest", reason="a breather")
    assert set(sim.state.lasting) == {"speak", "endure"}
    start = len(sim.events)
    rest(sim)
    assert sim.state.lasting == {} and sim.state.lasting_used == []
    ended = [{"reason": "rest", "skills": ["what_the_river_saw", "hold_the_hour"]}]
    assert of(sim.events[start:], "lasting_cleared") == ended
    said = ledger_lines(sim.events[start:], DATA)
    assert "No longer with you: Ask the Water, Hold Off Harm" in said
    start = len(sim.events)
    rest(sim)
    assert of(sim.events[start:], "lasting_cleared") == []  # Nothing to end, nothing written.


def test_lasting_spells_end_on_a_new_day(force: Any) -> None:
    sim = holder("what_the_river_saw")
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    left = 1440 - sim.state.minutes % 1440
    do(sim, "advance_time", span="minutes", count=min(240, left - 1), reason="walking")
    assert "speak" in sim.state.lasting and sim.state.day == 0
    do(sim, "advance_time", span="day", reason="walking")
    assert of(sim.events, "lasting_cleared") == [{"reason": "day", "skills": ["what_the_river_saw"]}]
    assert sim.state.lasting == {}
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)


def test_one_use_until_rest(force: Any) -> None:
    sim = holder("what_the_river_saw", "y_call_a_spirit")
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    do(sim, "request_check", **SEARCH, uses="speak")
    assert "after a full rest" in no(sim, "cast", skill="what_the_river_saw", **SPEAK)
    do(sim, "cast", skill="what_the_river_saw", **{**SPEAK, "purpose": "find"})  # Its other uses go on.
    do(sim, "cast", skill="y_call_a_spirit", **SPEAK)
    rest(sim)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    do(sim, "cast", skill="y_call_a_spirit", **{**SPEAK, "target": "the old ferryman"})
    assert [s.target for s in sim.state.lasting.values()] == ["the old ferryman"]  # One for each purpose.


def test_a_suggested_check_goes_on_without_a_spell_that_ended(force: Any) -> None:
    sim = holder("what_the_river_saw")
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    actions = [
        {"label": "Look where the river said", "check": {**SEARCH, "uses": "speak"}, "cost": "wet boots"},
        {"label": "Ask at the inn"},
        {"label": "Walk on"},
    ]
    do(sim, "suggest_actions", actions=actions)
    check = sim.state.suggested[0].check
    assert check is not None and check["uses"] == "speak"
    helped = check_preview(sim.state, DATA, check).chance
    rest(sim)
    check = sim.state.suggested[0].check
    assert check is not None and helped is not None
    assert check_preview(sim.state, DATA, check).chance == helped - 15
    assert replay(sim.events).model_dump() == sim.state.model_dump()


def test_only_the_named_skills_serve_the_new_purposes() -> None:
    sim = holder("leave_the_chair", "hairline")
    why = no(sim, "cast", skill="leave_the_chair", **SPEAK)
    speak = next(p.skills for p in DATA.purposes if p.id == "speak")
    assert {"what_the_river_saw", "y_call_a_spirit", "word_on_the_wind", "low_voices"} <= set(speak)
    assert "cannot serve speak; that needs " + " or ".join(speak) in why
    assert "cast takes Spirit Walk for: find, persuade, scout; " in why  # What it does serve (D-225).
    listed = tool_definition("cast", DATA)["input_schema"]["properties"]["purpose"]["description"]
    assert (
        "scout (leave_the_chair, y_frozen_breath, door_in_the_dark, " in listed and "find (sense)" in listed
    )
    for skill in ("leave_the_chair", "what_the_river_saw"):  # Any Sense still finds and persuades.
        row = next(s for s in DATA.skills if s.id == skill)
        assert {p.id for p in DATA.purposes if p.serves(row)} > {"find", "persuade"}
    with pytest.raises(ValueError, match="its forms or its skills"):
        Purpose(id="speak", difficulty="hard")
    with pytest.raises(ValueError, match="its forms or its skills"):
        Purpose(id="speak", difficulty="hard", forms=("sense",), skills=("leave_the_chair",))


def test_a_pick_says_what_the_spell_leaves() -> None:
    sim = holder()
    said = skill_words(sim.state, DATA, "leave_the_chair")
    assert (
        "scout (look ahead, and one roll there gets +15, or the next fight shows each foe's next two" in said
    )
    assert "can't hurt you until you rest" in skill_words(sim.state, DATA, "hold_the_hour")


def test_the_loader_checks_the_named_skills() -> None:
    def problems(**changes: Any) -> list[str]:
        named = set(DATA.affinities.all_named())
        return _magic_problems(DATA.model_copy(update=changes), named, {c.id for c in DATA.classes})

    assert problems() == []
    bad = Purpose(id="speak", difficulty="hard", skills=("no_such",))
    rows = (*(p for p in DATA.purposes if p.id != "speak"), bad)
    assert problems(purposes=rows) == ["purpose speak: unknown skill no_such"]
    rules = DATA.affinity_rules.model_copy(update={"style_offer": {"frost": ("lungful", "locked_joints")}})
    assert problems(affinity_rules=rules) == [
        "style_offer frost: lungful is not a Common frost skill",
        "style_offer frost: locked_joints is not a Common frost skill",
    ]


# J5 -------------------------------------------------------------------------------------------------------

ROWS = DATA.affinity_rules.style_offer


# The paths have made their offers (MP3) and so has each second row (MP2.S12; test_ground_changes.py): these
# tests read the play types' first.
PATHS_MADE = [f"own:{t.id}" for t in DATA.own_things] + [f"{a}:2" for a in DATA.affinity_rules.second_offer]


def older(**changes: Any) -> Simulation:
    """A character made before MP.S3: the affinities it woke have made no offer, and its picks are taken."""
    sim = from_before(made(**changes))
    sim.state.style_offered = list(PATHS_MADE)
    sim.state.skill_offers = []
    return sim


def offers(sim: Simulation, start: int) -> list[list[str]]:
    return [p["options"] for p in of(sim.events[start:], "skill_offered")]


def test_one_offer_for_each_affinity() -> None:
    sim = older(innate_affinity="tide", second_affinity="spirit")
    start = len(sim.events)
    rest(sim)
    spirit, tide = offers(sim, start)
    assert len(set(spirit)) == len(set(tide)) == 3
    assert set(spirit) <= set(ROWS["spirit"]) and set(tide) <= set(ROWS["tide"])
    assert sim.state.style_offered == [*PATHS_MADE, "spirit", "tide"]
    pick_skill(sim, spirit[0])
    pick_skill(sim, tide[0])
    assert sim.state.skills[spirit[0]] == sim.state.skills[tide[0]] == 1 and sim.state.skill_offers == []
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == []  # Once ever.


def test_the_offer_comes_when_the_narrator_heals_by_rest_too() -> None:
    sim = older(innate_affinity="tide")
    do(sim, "apply_effect", kind="damage", source="hazard:fire", reason="embers")
    start = len(sim.events)
    do(sim, "apply_effect", kind="heal", source="rest", reason="sleep")
    assert offers(sim, start) and [t for t, _ in sim.events[start:]][-1] == "style_offered"


def test_an_affinity_that_wakes_later_offers_at_the_next_rest() -> None:
    sim = older(innate_affinity="tide")
    rest(sim)
    sim.emit("affinity_woke", {"affinity": "spirit", "value": 10, "rank": 1, "reason": "test"})
    start = len(sim.events)
    rest(sim)
    (offered,) = offers(sim, start)
    assert set(offered) <= set(ROWS["spirit"])


def test_the_offer_leaves_out_what_is_held() -> None:
    sim = older(innate_affinity="tide")
    sim.state.style_offered = [*PATHS_MADE, "frost", "spirit"]  # Whatever else the rite woke.
    for skill in ROWS["tide"][:-1]:
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == [[ROWS["tide"][-1]]]
    sim = older(innate_affinity="tide")
    sim.state.style_offered = [*PATHS_MADE, "frost", "spirit"]
    for skill in ROWS["tide"]:
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == [] and "tide" in sim.state.style_offered


def test_a_new_character_and_one_it_does_not_concern_get_no_offer() -> None:
    new = from_before(made(innate_affinity="tide", second_affinity="spirit"))
    assert new.state.style_offered == ["spirit", "tide", "tide:2"]  # Its own pick held the new skills.
    new.state.style_offered = [*PATHS_MADE, "spirit", "tide"]
    plain = older(people="stonekin", innate_affinity="stone")
    rowless = DATA.affinity_rules.model_copy(update={"style_offer": {"tide": ROWS["tide"]}})
    plain.rules = replace(plain.rules, data=DATA.model_copy(update={"affinity_rules": rowless}))
    assert "tide" not in plain.state.affinities  # None of its affinities has a row.
    for sim in (new, plain, holder("rime_dart")):  # The last is on the class rules.
        rng = sim.rng.state()
        start = len(sim.events)
        rest(sim)
        assert not {"skill_offered", "style_offered", "lasting_cleared"} & {t for t, _ in sim.events[start:]}
        assert sim.rng.state()["world"] == rng["world"]


def test_a_skill_on_offer_is_not_trained() -> None:
    sim = older(innate_affinity="tide")
    rest(sim)
    skill = sim.state.skill_offers[0][0]
    do(sim, "introduce_npc", name="Tam", role="ferryman", tier=1, disposition="friendly")
    sim.state.teachers["tam"] = [skill]
    assert no(sim, "train", skill=skill, days=1, teacher="Tam", reason="lessons") == (
        f"{skill} is on offer now; answer the offer first"
    )


def test_old_payloads_have_none() -> None:
    sim = holder("rime_dart")
    old = sim.state.model_dump()
    for field in ("lasting", "lasting_used", "style_offered"):
        del old[field]
    loaded = GameState.model_validate(old)
    assert (loaded.lasting, loaded.lasting_used, loaded.style_offered) == ({}, [], [])


# What the player and the narrator read --------------------------------------------------------------------


def test_lasting_line(force: Any) -> None:
    sim = holder("what_the_river_saw", "leave_the_chair", "hold_the_hour")
    assert "Lasting:" not in due_material(sim.state, WORLD) and lasting.rows(sim.state, DATA) == []
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    do(sim, "cast", skill="leave_the_chair", **SCOUT)
    do(sim, "cast", skill="hold_the_hour", **ENDURE)
    brief = due_material(sim.state, WORLD).splitlines()
    assert [line for line in brief if line.startswith("Lasting:")] == [
        "Lasting: Ask the Water, the river about the ferry: one check that uses it gets +15 (`uses: speak`).",
        "Lasting: Spirit Walk, the mill: one check there gets +15 (`uses: scout`), or the next fight "
        "shows each foe's next two moves (`scouted: true`).",
        "Lasting: Hold Off Harm, cold: `hazard:cold` can't hurt the character; name that harm exactly so.",
    ]
    assert lasting.rows(sim.state, DATA) == [
        {
            "name": "Ask the Water",
            "does": "You asked the river about the ferry. One roll that uses the answer gets +15.",
        },
        {
            "name": "Spirit Walk",
            "does": "You scouted the mill. One roll there gets +15, or the next fight shows each foe's next "
            "two moves.",
        },
        {"name": "Hold Off Harm", "does": "The cold can't hurt you."},
    ]
    assert "Still with you: Hold Off Harm. The cold can't hurt you." in str(
        sheet(sim.state, WORLD).renderable
    )


def test_a_week_ends_the_spells_and_makes_the_offer_last(force: Any) -> None:
    sim = settled(older(innate_affinity="tide", second_affinity="spirit"))
    sim.emit("currency_changed", {"delta_cp": 5_000, "reason": "savings"})
    assert DATA.weeks is not None
    sim.turn = DATA.weeks.gap_turns
    sim.emit("skill_gained", {"skill": "what_the_river_saw", "rank": 1, "rarity": "common"})
    force(Outcome.SUCCESS)
    do(sim, "cast", skill="what_the_river_saw", **SPEAK)
    start = len(sim.events)
    weeks.spend(sim, "train lore; work")
    kinds = [t for t, _ in sim.events[start:]]
    assert sim.state.lasting == {} and kinds.count("lasting_cleared") == 1
    assert len(offers(sim, start)) == 2 and sim.state.style_offered[-2:] == ["spirit", "tide"]
    assert replay(sim.events).lasting == {}
