"""MF7.S5 (D-216, docs/specs/pathfinder.md): twelve Talents, each played for every result it has, and the
seven that make room for them."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import adapted_talents, companion, limits, magic, talent_draw, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli import talent_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.world import adapted
from pantheon.world.loader import load_data
from tests.conftest import WORLD, WORLD_DIR
from tests.engine import one_talent
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, HOUND, WOLF, fight, force, move, of
from tests.engine.test_rest_skills_regions import assert_replays, call, turn
from tests.engine.test_rest_skills_regions import refused as no
from tests.engine.test_talent_moves_d197 import held, hurt, refused
from tests.engine.test_trust import next_day

_ = force  # The fixture, re-exported for pytest.
HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
CLEAN = (Outcome.TRIUMPH, HIT)
ALL = tuple(Outcome)
FILE = next(f for f in adapted.read(WORLD_DIR / "data" / "adapted") if f.slice == "s5")
NEW = {t["id"]: t for t in FILE.talents}
OLD = {s.old: s.new for s in FILE.swaps}
EMBER = {**HOUND, "affinity": "flame"}  # Weak to Frost and Water.
MIND = {"stat": "intellect", "difficulty": "routine", "challenge_tier": 1, "stakes": "x"}
TALK = {"stat": "presence", "difficulty": "routine", "challenge_tier": 0, "asks": "Tam"}


def after(sim: Simulation) -> Simulation:
    return turn(sim)


def meet(sim: Simulation, *names: str, disposition: str = "neutral") -> Simulation:
    for name in names:
        call(sim, "introduce_npc", name=name, role="ferryman", tier=1, disposition=disposition)
    return turn(sim)


def feeling(sim: Simulation, name: str) -> str:
    return next(n.disposition for n in sim.state.npcs if n.name == name)


def told(sim: Simulation) -> str:
    return due_material(sim.state, WORLD)


def awake(sim: Simulation, name: str) -> Simulation:
    sim.state.affinities[name] = 1
    return sim


# The tables -------------------------------------------------------------------------------------------------


def test_d216_twelve_new_talents_and_seven_retired_ones() -> None:
    assert (len(NEW), len(OLD)) == (12, 7)
    assert {new for new in OLD.values() if new} <= set(NEW)
    drawn = {t.id for t in talent_draw.eligible(made().state, DATA)}
    assert not drawn & set(OLD)
    for talent in NEW:
        row = DATA.talent_of(talent)
        assert row is not None and talents.rule(row.kind, dict(row.params))


@pytest.mark.parametrize("old", sorted(OLD))
def test_d216_who_holds_a_retired_talent_keeps_it(old: str) -> None:
    sim = made()
    row = DATA.talent_of(old)
    assert row is not None
    sim.emit("talent_chosen", {"talent": old, "name": "Mine", "rarity": row.rarity, "settled": True})
    assert one_talent.kind(sim.state, DATA) == row.kind
    (said,) = talent_cards.talent_views(sim.state, DATA)
    assert said["about"]["lead"]


@pytest.mark.parametrize("old", sorted(OLD))
def test_d216_each_swap_switches_off_alone(tmp_path: Path, old: str) -> None:
    """Read again from a copy of the canon with this one row turned off."""
    folder = tmp_path / "data"
    shutil.copytree(WORLD_DIR / "data", folder)
    file = folder / "adapted" / "s5.yaml"
    text = file.read_text(encoding="utf-8")
    assert f"- {{old: {old}," in text
    file.write_text(text.replace(f"- {{old: {old},", f"- {{on: false, old: {old},"), encoding="utf-8")
    off = load_data(folder)
    new = OLD[old]
    assert set(off.adapted.closed_talents) == (set(OLD) - {old}) | ({new} if new else set())


def test_d216_a_state_from_before_loads_with_nothing_waiting() -> None:
    old = held("half_right").state.model_dump()
    del old["half_due"], old["half_truths"]
    state = GameState.model_validate(old)
    assert state.half_due is None and state.half_truths == []


@pytest.mark.parametrize(
    ("talent", "skills", "fits"),
    [
        ("push_your_luck", ("water_lash",), False),
        ("push_your_luck", ("mending_tide",), True),
        ("second_target", ("mending_tide",), False),
        ("second_target", ("water_lash",), True),
        ("make_a_weakness", ("mending_tide",), False),
        ("make_a_weakness", ("water_lash",), True),
        ("small_companion", ("tide_shape",), False),
        ("small_companion", ("water_lash",), True),
        ("battle_medic", (), True),
    ],
)
def test_d216_a_talent_is_offered_only_if_the_skills_can_use_it(
    talent: str, skills: tuple[str, ...], fits: bool
) -> None:
    row = DATA.talent_of(talent)
    assert row is not None
    rows = [s for s in DATA.skills if s.id in skills]
    assert talent_draw.works(DATA, row, rows) == fits


def test_d216_the_tools_are_offered_to_the_holder_alone() -> None:
    state = held("far_eye").state
    assert not set(adapted_talents.TOOLS) & set(turn_tools(state, "I look", narrated=True, checked=True))
    for tool, talent in adapted_talents.TOOLS.items():
        offered = turn_tools(held(talent).state, "I look", narrated=True, checked=True)
        assert tool in offered and len(set(adapted_talents.TOOLS) & set(offered)) == 1


# Half Right -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_d216_half_right_tells_one_true_and_one_false(force: Any, outcome: Outcome) -> None:
    sim = held("half_right")
    force(outcome)
    done = call(sim, "request_check", category="lore", **MIND)
    if outcome is not MISS:
        assert "learns" not in done and sim.state.half_due is None
        assert "no failed roll" in no(sim, "record_half_truth", first="a", second="b")
        return
    first = sim.state.half_due
    assert first is not None and "learns two things" in done["learns"] and "learns two things" in told(sim)
    assert "must differ" in no(sim, "record_half_truth", first="The door is iron", second="the door is iron.")
    assert "no digits" in no(sim, "record_half_truth", first="There are 3", second="It is locked")
    call(sim, "record_half_truth", first="The door is iron", second="The door is locked")
    (truth,) = sim.state.half_truths
    assert (truth.true == "The door is iron") == first
    line = next(x for x in ledger_lines(sim.events, DATA) if "One is true" in x)
    assert "The door is iron" in line and "The door is locked" in line and "True:" not in line
    assert "True: " in told(sim) and sim.state.half_due is None
    assert_replays(sim)


def test_d216_half_right_settles_the_order_by_a_roll(force: Any) -> None:
    force(MISS)
    seen = set()
    for seed in range(1, 12):
        sim = held("half_right", seed=seed)
        call(sim, "request_check", category="lore", **MIND)
        seen.add(sim.state.half_due)
    assert seen == {True, False}


def test_d216_half_right_is_for_finding_out_only(force: Any) -> None:
    force(MISS)
    sim = held("half_right")
    assert "learns" not in call(sim, "request_check", category="stealth", **MIND)
    assert "learns" not in call(held("far_eye"), "request_check", category="lore", **MIND)


# Win the Room -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_d216_win_the_room_takes_the_listeners_along(force: Any, outcome: Outcome) -> None:
    sim = meet(meet(held("win_the_room"), "Tam", "Ivo"), "Nell")
    assert "Mine is ready" in told(sim)
    assert "persuaded someone" in no(sim, "win_the_room", listeners=["Ivo"])
    force(outcome)
    call(sim, "request_check", **TALK)
    if outcome not in CLEAN:
        assert "persuaded someone" in no(sim, "win_the_room", listeners=["Ivo"])
        return
    assert "besides the one" in no(sim, "win_the_room", listeners=["Tam"])
    done = call(sim, "win_the_room", listeners=["Ivo", "Nell", "Tam"])
    assert "Ivo and Nell take it the same way" in done["summary"]
    assert feeling(sim, "Ivo") == feeling(sim, "Nell") == "neutral"  # Tam only agreed.
    assert "win_the_room" not in told(sim)
    sim = after(sim)
    call(sim, "request_check", **TALK)
    assert not apply_tool(sim, "win_the_room", {"listeners": ["Ivo"]}).accepted
    sim = next_day(sim)
    call(sim, "request_check", **TALK)
    call(sim, "win_the_room", listeners=["Ivo"])
    assert_replays(sim)


def test_d216_win_the_room_warms_them_if_the_one_persuaded_warmed(force: Any) -> None:
    sim = meet(held("win_the_room"), "Tam", "Ivo")
    force(HIT)
    call(sim, "request_check", **TALK)
    tam = next(n for n in sim.state.npcs if n.name == "Tam")
    sim.emit("disposition_changed", {"id": tam.id, "npc": "Tam", "from": "neutral", "to": "friendly"})
    done = call(sim, "win_the_room", listeners=["Ivo"])
    assert feeling(sim, "Ivo") == "friendly" and "turns friendly" in done["summary"]
    assert_replays(sim)


# Knows Someone ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("gives", ["meeting", "news", "hiding"])
def test_d216_knows_someone_in_a_town_once_a_week(gives: str) -> None:
    sim = held("knows_someone")
    ask = {"name": "Tam", "gives": gives, "what": "lets the character in by the back"}
    new = {"role": "ferryman", "tier": 1, "met": "You pulled Tam out of the river"}
    call(sim, "travel_to", place="greywater_shrine", reason="the road")
    sim = after(sim)
    assert "works in a town" in no(sim, "call_contact", **ask, **new)
    assert "call_contact" not in told(sim)
    call(sim, "travel_to", place="cinder_ford", reason="the road")
    sim = after(sim)
    assert "call_contact" in told(sim)
    assert "how they met" in no(sim, "call_contact", **ask)  # Nobody by that name yet.
    done = call(sim, "call_contact", **ask, **new)
    assert "no roll" in done["summary"] and feeling(sim, "Tam") == "friendly"
    assert any("Tam" in x and "back" in x for x in ledger_lines(sim.events, DATA))
    sim = next_day(sim, 6)
    assert not apply_tool(sim, "call_contact", ask).accepted
    sim = next_day(sim)
    call(sim, "call_contact", **ask)  # Known by now, so only what they do.
    assert_replays(sim)


# Battle Medic -----------------------------------------------------------------------------------------------

MEDIC = {"move": "talent", "talent": True}


def test_d216_battle_medic_heals_with_no_roll_and_no_mana(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = fight(held("battle_medic"), "guard", "guard")
    assert "HP is full" in refused(sim, **MEDIC)
    assert "talent: true" in refused(sim, move="talent")
    hurt(sim, 40)
    before, mana = sim.state.hp, sim.state.mana

    def boom(*_: Any) -> Any:
        raise AssertionError("this move must not roll")

    monkeypatch.setattr("pantheon.engine.tools.resolve_check", boom)
    done = move(sim, **MEDIC)
    assert sim.state.hp - before == -(-sim.state.max_hp * 25 // 100) and sim.state.mana == mana
    assert "heals" in done["result"]["summary"] and of(done["events"], "exchange_ended")
    assert "spent" in refused(sim, **MEDIC)
    assert_replays(sim)


def test_d216_battle_medic_heals_the_companion() -> None:
    sim = meet(held("battle_medic"), "Tam", disposition="friendly")
    tam = sim.state.npcs[-1]
    sim.emit("disposition_changed", {"id": tam.id, "npc": "Tam", "from": "friendly", "to": "trusted"})
    sim = after(sim)
    call(sim, "offer_companion", npc="Tam", style="blade", cares="the_weak", cannot_stand="lies")
    companion.answer(sim, yes=True)
    sim = after(sim)
    fight(sim, "guard", "guard")
    assert sim.state.fight is not None and sim.state.fight.ally is not None
    ally = sim.state.fight.ally
    assert "not hurt" in refused(sim, **MEDIC, talent_target="companion")
    ally.hits_left -= 1
    left = ally.hits_left
    done = move(sim, **MEDIC, talent_target="Tam")
    assert "Tam gets back 1 hit" in done["result"]["summary"]
    assert sim.state.fight is not None and sim.state.fight.ally is not None
    assert of(done["events"], "ally_part")[0]["hits"] == 1 and sim.state.fight.ally.hits_left <= left + 1


# Cutting Words ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_d216_cutting_words_makes_a_foe_attack_next_turn(force: Any, outcome: Outcome) -> None:
    for seed in range(1, 9):
        sim = fight(held("cutting_words", seed=seed), "strike", "strike")  # Free to guard next.
        force(outcome)
        assert "talent_target" in refused(sim, move="guard", talent=True)
        done = move(sim, move="guard", talent=True, talent_target="f2")
        assert "can't guard" in done["result"]["summary"]
        assert sim.state.fight is not None
        foe = sim.state.fight.foes[1]
        assert foe.intent != "guard" and adapted_talents.goaded(sim.state, foe)
        assert "spent" in refused(sim, move="guard", talent=True, talent_target="f1")
        move(sim, move="guard")
        assert not adapted_talents.goaded(sim.state, foe)  # For that turn alone.
        assert same(sim)


# Second Target ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL)
def test_d216_second_target_hits_another_foe_on_a_failure(force: Any, outcome: Outcome) -> None:
    sim = fight(held("second_target", "water_lash"), "strike", "strike")
    force(outcome)
    done = move(sim, move="attack", target="f1", skill="water_lash")
    others = [h for h in of(done["events"], "foe_hit") if h["foe"] == "f2"]
    assert [h["hits"] for h in others] == ([1] if outcome is MISS else [])
    assert len(of(done["events"], "talent_used")) == len(others)
    if outcome is MISS:  # Once a fight.
        again = move(sim, move="attack", target="f1", skill="water_lash")
        assert not of(again["events"], "talent_used")
    assert same(sim)


def test_d216_second_target_keeps_its_use_with_nobody_to_hit(force: Any) -> None:
    force(MISS)
    alone = fight(held("second_target", "water_lash"), "strike", foes=(HOUND,))
    guarding = fight(held("second_target", "water_lash"), "strike", "guard")
    plain = fight(held("second_target", "water_lash"), "strike", "strike")
    for sim, skill in ((alone, "water_lash"), (guarding, "water_lash"), (plain, None)):
        done = move(sim, move="attack", target="f1", skill=skill)
        assert not of(done["events"], "talent_used")


# Push Your Luck ---------------------------------------------------------------------------------------------


def test_d216_push_your_luck_skips_the_wait_until_it_burns_out(force: Any) -> None:
    burnt = 0
    for seed in range(1, 13):
        sim = fight(held("push_your_luck", "drag_of_the_tide", seed=seed), "guard", "guard")
        force(HIT)
        use = {"move": "cast", "target": "f1", "skill": "drag_of_the_tide"}
        assert "still waiting" in refused(sim, **use, talent=True)
        move(sim, **use)
        assert refused(sim, **use)
        done = move(sim, **use, talent=True)
        assert of(done["events"], "condition_applied")  # It works, whatever comes of it.
        if limits.burnt(sim.state):
            burnt += 1
            assert "burns out" in done["result"]["summary"]
            assert "burnt out" in refused(sim, **use, talent=True)
        assert same(sim)
    assert 1 <= burnt <= 7


def test_d216_a_burnt_skill_works_again_after_a_full_rest() -> None:
    sim = held("push_your_luck", "drag_of_the_tide")
    row = next(s for s in DATA.skills if s.id == "drag_of_the_tide")
    limits.burn(sim, row, "x")
    sim = after(sim)
    assert limits.burnt(sim.state) == ["drag_of_the_tide"]
    call(sim, "apply_effect", kind="heal", source="rest", reason="sleep")  # Though HP and mana are full.
    assert not limits.burnt(sim.state)
    assert_replays(sim)


# Know the Outcome -------------------------------------------------------------------------------------------


def test_d216_know_the_outcome_shows_the_next_roll_and_uses_it() -> None:
    sim = held("know_the_outcome")
    with pytest.raises(Rejected, match="works in a fight"):
        adapted_talents.command(sim, "look")
    fight(sim, "guard", "guard")
    before = len(sim.events)
    adapted_talents.command(sim, "look")
    roll = adapted_talents.next_roll(sim.state)
    assert roll is not None and adapted_talents.worth(roll) in told_sheet(sim)
    lines = " ".join(ledger_lines(sim.events[before:], DATA))  # Its own line: others hold other numbers.
    assert adapted_talents.worth(roll) in lines and f" {roll} " not in f"{lines} "
    with pytest.raises(Rejected, match="spent"):
        adapted_talents.command(sim, "look")
    done = move(sim, move="attack", target="f1")
    (rolled,) = of(done["events"], "check_resolved")
    assert rolled["roll"] == roll and adapted_talents.next_roll(sim.state) is None
    later = move(sim, move="attack", target="f1")  # The dice go on.
    assert of(later["events"], "check_resolved")
    assert same(sim)


def same(sim: Simulation) -> bool:
    """Whether the events replay to the state, but for the intents these tests set by hand."""
    again = replay(sim.events)
    for state in (again, sim.state):
        for foe in state.fight.foes if state.fight is not None else ():
            foe.intent = "strike"
    return again == sim.state


def told_sheet(sim: Simulation) -> str:
    return str(one_talent.summary(sim.state, DATA))


def test_d216_looking_changes_no_later_roll() -> None:
    """It shows the roll that was coming: the same seed without a look rolls the same."""
    rolls = []
    for look in (True, False):
        sim = fight(held("know_the_outcome"), "guard", "guard")
        if look:
            adapted_talents.command(sim, "look")
        done = [move(sim, move="attack", target="f1") for _ in range(2)]
        rolls.append([of(d["events"], "check_resolved")[0]["roll"] for d in done])
    assert rolls[0] == rolls[1]


# Make a Weakness --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("outcome", "hits"), [(Outcome.TRIUMPH, 3), (HIT, 2), (MISS, 0)])
def test_d216_make_a_weakness_adds_a_hit_for_the_fight(force: Any, outcome: Outcome, hits: int) -> None:
    sim = awake(fight(held("make_a_weakness", "water_lash"), "strike", "strike"), "tide")
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 9
    force(outcome)
    use = {"move": "attack", "target": "f1", "skill": "water_lash"}
    assert "character's own" in refused(
        sim, **use, talent=True, talent_target="f1", talent_affinity="nothing"
    )
    done = move(sim, **use, talent=True, talent_target="f1", talent_affinity="Water")
    assert sum(h["hits"] for h in of(done["events"], "foe_hit") if h["foe"] == "f1") == hits
    assert "weak to Water" in done["result"]["summary"]
    assert magic.weak_to(DATA, sim.state.fight.foes[0]) == ["tide"]
    assert magic.weak_to(DATA, sim.state.fight.foes[1]) == []
    assert adapted_talents.foe_notes(sim.state, DATA, sim.state.fight.foes[0]) == ["Weak to Water"]


# Distrust Magic ---------------------------------------------------------------------------------------------


def test_d216_distrust_magic_cuts_blows_by_magic_alone() -> None:
    for talent, part in (("far_eye", 1.0), ("distrust_magic", 0.75)):
        sim = fight(held(talent), "strike", "strike", foes=(EMBER, WOLF))
        assert sim.state.fight is not None
        burning, plain = sim.state.fight.foes
        assert blow_percent(sim.state, DATA, burning) == 15 - int(15 * (1 - part))
        assert blow_percent(sim.state, DATA, plain) == 15


def test_d216_distrust_magic_cuts_healing_skills_too(force: Any) -> None:
    healed = {}
    for talent in ("far_eye", "distrust_magic"):
        sim = fight(held(talent, "mending_tide"), "guard", "guard")
        hurt(sim, 60)
        force(HIT)
        done = move(sim, move="cast", skill="mending_tide")
        healed[talent] = sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "heal")
    full = healed["far_eye"]
    assert healed["distrust_magic"] == full - full // 4 < full


# A Useful Curse ---------------------------------------------------------------------------------------------


def cursed(flaw: str) -> Simulation:
    sim = held("a_useful_curse")
    adapted_talents.command(sim, flaw)
    return sim


def test_d216_a_curse_is_chosen_once_and_for_good() -> None:
    sim = held("a_useful_curse")
    assert "yet to choose a flaw" in told(sim) and "Not chosen yet" in told_sheet(sim)
    with pytest.raises(Rejected, match="choose one of"):
        adapted_talents.command(sim, "wings")
    adapted_talents.command(sim, "limp")
    with pytest.raises(Rejected, match="for good"):
        adapted_talents.command(sim, "loud")
    assert "limps" in told(sim) and "Yours: Limp" in told_sheet(sim)
    assert any("Limp" in x for x in ledger_lines(sim.events, DATA))
    assert "nothing hides" in told(cursed("pale"))
    assert same(sim)


def test_d216_a_limp_makes_running_away_harder() -> None:
    from pantheon.engine.tools import check_preview

    flee = {"move": "flee", "stat": "agility"}
    limping, plain = (fight(s, "strike", "strike") for s in (cursed("limp"), cursed("pale")))
    one, two = (check_preview(s.state, DATA, flee).chance for s in (limping, plain))
    assert one is not None and two is not None and two - one == 20


def test_d216_loud_blood_frightens_every_foe_and_cannot_sneak() -> None:
    sim = cursed("loud")
    assert "can't sneak" in no(sim, "request_check", category="stealth", **MIND)
    assert "can't sneak" in no(sim, "start_fight", foes=[HOUND], reason="x", ambush=True)
    fight(sim, "strike", "strike")
    assert sim.state.fight is not None
    assert all("frightened" in f.conditions for f in sim.state.fight.foes)
    hp = sim.state.hp
    move(sim, move="attack", target="f1")
    assert sim.state.hp == hp  # Nobody attacks on the first turn,
    for foe in sim.state.fight.foes:
        foe.intent = "strike"
        assert not foe.conditions  # and it is over after it.
    assert same(sim)


# Small Companion --------------------------------------------------------------------------------------------


def test_d216_the_small_animal_runs_one_errand_a_day() -> None:
    sim = held("small_companion", "water_lash")
    assert "send_animal" in told(sim)
    done = call(sim, "send_animal", errand="look", where="the mill", what="two men asleep by the wheel")
    assert "unseen" in done["summary"] and "send_animal" not in told(sim)
    sim = after(sim)
    ask = {"errand": "message", "where": "Tam", "what": "come at dusk"}
    assert not apply_tool(sim, "send_animal", ask).accepted
    call(next_day(sim), "send_animal", **ask)


@pytest.mark.parametrize("outcome", ALL)
def test_d216_the_small_animal_uses_its_skill_on_top_of_the_move(force: Any, outcome: Outcome) -> None:
    sim = held("small_companion", "water_lash", "drag_of_the_tide")
    with pytest.raises(Rejected, match="it can hold one of"):
        adapted_talents.command(sim, "drag_of_the_tide")  # Uncommon.
    use = {"move": "attack", "target": "f1", "skill": "water_lash", "talent": True}
    fight(sim, "strike", "strike")
    assert "holds no skill yet" in refused(sim, **use)
    sim = held("small_companion", "water_lash", "drag_of_the_tide")
    adapted_talents.command(sim, "water_lash")
    fight(sim, "strike", "strike")
    mana = sim.state.mana
    done = move(sim, **use)
    assert [h["hits"] for h in of(done["events"], "foe_hit")] == [1]
    assert sim.state.mana == mana and not of(done["events"], "check_resolved")
    assert not of(done["events"], "exchange_ended")  # The turn's own move still comes.
    assert "spent" in refused(sim, **use)
    force(outcome)
    assert of(move(sim, move="attack", target="f1")["events"], "exchange_ended")
    assert same(sim)
