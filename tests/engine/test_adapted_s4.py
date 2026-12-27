"""MF7.S4 (D-216, docs/specs/pathfinder.md): 15 weapon moves that each do something of their own."""

import re
from typing import Any

import pytest

from pantheon.engine import own, own_paths
from pantheon.engine.checks import MINUS, Outcome, adds
from pantheon.engine.combat import blow_percent
from pantheon.engine.magic import apply_condition
from pantheon.engine.own import adapted_s4
from pantheon.engine.state import Ally
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.traits import skill_data
from pantheon.ui.cli import cards, fight_cards, skill_cards
from pantheon.ui.cli.adapted_cards_s4 import WRITTEN
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, character, fight, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody
from tests.test_skills_rework_s3 import CANON

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

ALL = (Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE)
HIT, COST, MISS = ALL[1:]
THREE = (HOUND, HOUND, HOUND)
ONE = DATA.combat.hit_hp_at(1)  # HP in one hit, with `even_hits`.
PLAIN = {Outcome.TRIUMPH: 2, HIT: 1, COST: 1, MISS: 0}  # What a Common strike does.
STRIKES = (
    "heavy_cut", "cleave", "aimed_shot", "shield_bash", "wild_swing", "pommel_strike", "palm_strike",
    "opening_blow", "side_by_side", "quick_knife",
)  # fmt: skip
MOVES = ("sidestep", "give_ground", "headlong_rush", "rolling_fall", "take_the_high_ground")
ROWS = {s.id: s for s in DATA.adapted.changed}


def step(sim: Simulation, skill: str, **more: Any) -> dict[str, Any]:
    return move(armed(sim), move="flee", skill=skill, **more)


def said(done: dict[str, Any]) -> str:
    return str(done["result"]["summary"])


def blows(sim: Simulation) -> list[int]:
    armed(sim)
    return [blow_percent(sim.state, DATA, f) for f in the(sim).standing]


def hurt(done: dict[str, Any]) -> int:
    return sum(e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "damage")


def struck_down_to(sim: Simulation, percent: int, done: dict[str, Any]) -> bool:
    """Whether the turn's blows did this percent of what they do to a character who does nothing."""
    plain = facing(foes=tuple(BRUTE for _ in the(sim).foes))
    whole = sum(blows(plain))
    share = -(-whole * percent // 100) if percent > 100 else whole * percent // 100
    cost = DATA.combat.blow_cost(1, share)
    return hurt(done) in range(cost - 1, cost + 2)


# All fifteen ------------------------------------------------------------------------------------------------


def test_the_fifteen_change_and_each_has_its_switch() -> None:
    mine = {i for i in ROWS if i in {*STRIKES, *MOVES}}
    assert mine == {*STRIKES, *MOVES}
    assert set(adapted_s4.RULES) == set(WRITTEN) == mine - {"take_the_high_ground"}
    effects = [ROWS[i].effects for i in mine]
    assert all(effects) and len({e for row in effects for e in row}) == sum(map(len, effects))
    old = {s.id: s for s in DATA.skills_on(False)}
    assert all((ROWS[i].cost, ROWS[i].name) == (old[i].cost, old[i].name) for i in mine)


@pytest.mark.parametrize("skill", [*STRIKES, *MOVES])
def test_switched_off_it_is_the_plain_one_again(skill: str) -> None:
    changed = tuple(s for s in DATA.adapted.changed if s.id != skill)
    off = DATA.model_copy(update={"adapted": DATA.adapted.model_copy(update={"changed": changed})})
    sim = awake(skill, data=off)
    row = skill_data(sim.state, off, skill)
    assert skill_cards.skill_card(sim.state, off, skill) is not None
    assert row is not None and not row.effects and not own_paths.has_rule(off, row)
    others = {s.id for s in own_paths.ruled(awake(*STRIKES, *MOVES, data=off).state, off)}
    assert others >= {*adapted_s4.RULES} - {skill} and skill not in others


@pytest.mark.parametrize("skill", STRIKES)
@pytest.mark.parametrize("outcome", ALL)
def test_class_characters_see_no_change(force: Any, skill: str, outcome: Outcome) -> None:
    sim = fight(character(skill, rules=CANON), "strike", "strike", foes=(BRUTE, HOUND))
    force(outcome)
    done = move(armed(sim), move="attack", target="f1", skill=skill)
    assert struck(done) == PLAIN[outcome] and struck(done, "f2") == 0
    assert not the(sim).own and not any(f.own for f in the(sim).foes)
    assert not of(done["events"], "condition_applied")


@pytest.mark.parametrize("skill", MOVES)
def test_for_a_class_character_a_move_is_still_a_way_out(force: Any, skill: str) -> None:
    sim = fight(character(skill, rules=CANON), "strike", foes=(BRUTE,))
    force(HIT)
    move(armed(sim), move="flee", skill=skill)
    assert sim.state.fight is None


@pytest.mark.parametrize("skill", MOVES)
def test_on_the_affinity_rules_it_is_a_step_with_no_roll(force: Any, skill: str) -> None:
    sim = facing(skill)
    force(MISS)
    done = step(sim, skill, **({"target": "f1"} if skill == "sidestep" else {}))
    assert sim.state.fight is not None and not of(done["events"], "check_resolved")


@pytest.mark.parametrize("skill", STRIKES)
@pytest.mark.parametrize("outcome", ALL)
def test_each_strike_does_the_hits_its_card_says(force: Any, skill: str, outcome: Outcome) -> None:
    """On the second turn, after an attack, with nobody beside the character: nothing adds to it but its own
    rule."""
    made = skill_cards.skill_card(somebody(), DATA, skill)
    assert made is not None
    check_text(made, somebody())
    said = re.search(r"The foe you choose loses (\d+) HP", cards.as_text(made))
    base = int(said[1]) / ONE  # type: ignore[index]
    sim = facing(skill)
    force(HIT)
    attack(sim)
    force(outcome)
    does = {Outcome.TRIUMPH: base + 1, HIT: base, COST: 1, MISS: 0}
    assert struck(attack(sim, skill)) == does[outcome]


@pytest.mark.parametrize("skill", MOVES)
def test_each_moves_card_reads_plainly(skill: str) -> None:
    made = skill_cards.skill_card(somebody(), DATA, skill)
    assert made is not None and "rolls" not in made
    check_text(made, somebody())


@pytest.mark.parametrize("skill", [*STRIKES, *MOVES])
def test_a_class_characters_card_is_the_plain_one(skill: str) -> None:
    made = skill_cards.skill_card(character(skill, rules=CANON).state, DATA, skill)
    assert made is not None
    words = cards.as_text(made)
    plain = f"The foe you choose loses {ONE} HP." if skill in STRIKES else "You run away"
    assert plain in words and "It always works" not in words


def choice(sim: Simulation, how: str, skill: str) -> str:
    check = {"move": how, "skill": skill, "target": "f1", "stat": "agility"}
    return cards.as_text(fight_cards.fight_card(sim.state, CANON, check) or {})


def test_in_a_fight_the_choice_says_who_still_attacks_and_counts_the_hits() -> None:
    sim = armed(facing("sidestep", "rolling_fall", "wild_swing", foes=(BRUTE, HOUND)))
    assert "The other foes still attack you." in choice(sim, "flee", "sidestep")
    assert "The foes still attack you." in choice(sim, "flee", "rolling_fall")
    wild = choice(sim, "attack", "wild_swing")
    assert "Brute loses 105 HP" in wild and "On a Triumph or a Success, everything" not in wild


def test_the_numbers_on_the_cards_are_the_rules_own() -> None:
    def numbers(skill: str) -> list[str]:
        words = cards.as_text(skill_cards.skill_card(somebody(), DATA, skill) or {})
        return re.findall(rf"[+{MINUS}]\d+|\d+(?=\D%| (?:more|fewer) HP)", words)

    p = {e.name: e.params for e in DATA.effects if e.id.startswith("own_mf7_")}
    assert numbers("heavy_cut") == [adds(-p["Heavy Cut"]["less"])]
    assert numbers("shield_bash") == [str(100 - p["Shield Bash"]["percent"])]
    assert numbers("wild_swing") == [str(p["Wild Swing"]["percent"] - 100)]
    assert numbers("side_by_side") == [adds(p["Side by Side"]["bonus"])]
    ground, back = p["Give Ground"], p["Headlong Rush"]
    assert numbers("give_ground") == [str(100 - ground["percent"]), str(ground["hits"] * ONE)]
    assert numbers("headlong_rush") == [str(back["hits"] * ONE), str(back["percent"] - 100)]
    assert numbers("rolling_fall") == [str(100 - p["Rolling Fall"]["percent"])]
    assert numbers("take_the_high_ground") == [adds(p["High Ground"]["amount"])]


# The strikes ------------------------------------------------------------------------------------------------


def chance(sim: Simulation, skill: str | None, target: str = "f1") -> list[tuple[str, int]]:
    return own.check_bonuses(sim.state, DATA, own.Check("attack", skill, target, None))


def test_heavy_cut_is_harder_to_land() -> None:
    sim = facing("heavy_cut")
    assert chance(sim, "heavy_cut") == [("Heavy Cut", -10)] and not chance(sim, None)


@pytest.mark.parametrize("outcome", ALL)
@pytest.mark.parametrize("left", [1, 5])
def test_cleave_goes_on_to_the_next_foe_if_the_first_falls(force: Any, outcome: Outcome, left: int) -> None:
    sim = facing("cleave", foes=THREE, hits=left)
    armed(sim, "guard")
    the(sim).foes[1].hits_left = the(sim).foes[2].hits_left = 3
    force(outcome)
    done = move(sim, move="attack", target="f1", skill="cleave")
    # Both others guard, which takes what a Triumph has over, but not Cleave's own hit.
    assert struck(done, "f2") == int(left == 1 and outcome in ALL[:2]) and struck(done, "f3") == 0


def test_cleave_alone_with_its_foe_wins(force: Any) -> None:
    sim = facing("cleave", hits=1)
    force(HIT)
    attack(sim, "cleave")
    assert sim.state.fight is None


@pytest.mark.parametrize(
    ("turns", "hits"),
    [((), 1), (("guard",), 2), (("attack",), 1), (("guard", "attack"), 1), (("attack", "guard"), 2)],
)
def test_aimed_shot_after_a_turn_without_an_attack(force: Any, turns: tuple[str, ...], hits: int) -> None:
    sim = facing("aimed_shot")
    force(HIT)
    for how in turns:
        move(armed(sim), move=how, **({"target": "f1"} if how == "attack" else {}))
    assert struck(attack(sim, "aimed_shot")) == hits


def test_aimed_shot_counts_a_missed_attack_and_its_own(force: Any) -> None:
    sim = facing("aimed_shot")
    force(MISS)
    attack(sim)
    force(HIT)
    assert struck(attack(sim, "aimed_shot")) == struck(attack(sim, "aimed_shot")) == 1


def test_shield_bash_weakens_the_attack_a_miss_lets_through(force: Any) -> None:
    sim, plain = facing("shield_bash", foes=(BRUTE,)), facing(foes=(BRUTE,))
    force(MISS)
    less, whole = attack(sim, "shield_bash"), attack(plain)
    assert 0 < hurt(less) < hurt(whole) and struck_down_to(sim, 66, less)
    assert "Shield Bash spoils" in said(less)
    assert hurt(attack(sim)) == hurt(whole)  # Over by the next turn.


def test_shield_bash_leaves_the_other_foes_alone(force: Any) -> None:
    sim, plain = facing("shield_bash", foes=TWO), facing(foes=TWO)
    force(HIT)
    assert hurt(attack(sim, "shield_bash")) == hurt(attack(plain)) > 0


@pytest.mark.parametrize("outcome", ALL)
def test_wild_swing_leaves_the_character_open(force: Any, outcome: Outcome) -> None:
    sim, plain = facing("wild_swing", foes=TWO), facing(foes=TWO)
    force(outcome)
    more, whole = hurt(attack(sim, "wild_swing")), hurt(attack(plain))
    assert more > whole > 0
    if outcome is MISS:
        sim.emit("effect_applied", {"kind": "heal", "amount": more, "source": "test", "reason": "test"})
        plain.emit("effect_applied", {"kind": "heal", "amount": whole, "source": "test", "reason": "test"})
        assert hurt(attack(sim)) == whole  # This turn only.


@pytest.mark.parametrize("outcome", ALL)
def test_pommel_strike_takes_a_foe_alive_on_any_hit(force: Any, outcome: Outcome) -> None:
    sim = facing("pommel_strike", foes=TWO, hits=1)
    force(outcome)
    done = attack(sim, "pommel_strike")
    down = outcome is not MISS
    assert ("knocked out, not dead" in said(done)) == down
    assert bool(the(sim).foes[0].own.get(adapted_s4.KNOCKED_OUT)) == down


@pytest.mark.parametrize("outcome", [HIT, COST])
def test_pommel_strike_says_so_when_it_ends_the_fight(force: Any, outcome: Outcome) -> None:
    sim = facing("pommel_strike", foes=TWO, hits=1)
    force(HIT)
    attack(sim, "pommel_strike")
    the(sim).foes[1].hits_left = 1
    force(outcome)
    done = move(armed(sim), move="attack", target="f2")  # Another attack: this one is dead.
    assert sim.state.fight is None and "knocked out" not in said(done)
    (noted,) = of(done["events"], "skill_noted")
    assert noted["tag"] == f"Knocked out, not dead: {TWO[0]['name']}"

    alone = facing("pommel_strike", hits=1)
    assert "knocked out, not dead" in said(attack(alone, "pommel_strike")) and alone.state.fight is None


@pytest.mark.parametrize("outcome", ALL)
def test_palm_strike_holds_on_a_triumph(force: Any, outcome: Outcome) -> None:
    sim = facing("palm_strike")
    force(outcome)
    attack(sim, "palm_strike")
    best = outcome is Outcome.TRIUMPH
    assert the(sim).foes[0].conditions == ({"held": 1} if best else {})
    assert (blows(sim) == [0]) == best
    move(sim, move="guard")
    assert blows(sim) != [0]


def test_palm_strike_cannot_lock_a_foe(force: Any) -> None:
    sim = facing("palm_strike")
    force(Outcome.TRIUMPH)
    attack(sim, "palm_strike")
    attack(sim, "palm_strike")
    assert not the(sim).foes[0].conditions


def test_opening_blow_is_for_the_first_turn(force: Any) -> None:
    sim = facing("opening_blow")
    force(HIT)
    assert [struck(attack(sim, "opening_blow")) for _ in range(2)] == [2, 1]


@pytest.mark.parametrize(("helper", "waits"), [("call_a_wolf", 1), ("t2_cantor_echoing_choir", 0)])
def test_side_by_side_needs_someone_and_they_go_for_the_same_foe(force: Any, helper: str, waits: int) -> None:
    sim = facing("side_by_side", helper, foes=THREE)
    assert not chance(sim, "side_by_side")
    force(HIT)
    move(armed(sim, "guard"), move="guard", skill=helper)
    for _ in range(waits):  # A wolf bites on its third turn.
        move(armed(sim, "guard"), move="guard")
    assert chance(sim, "side_by_side") == [("Side by Side", 10)] and not chance(sim, None)
    done = move(armed(sim), move="attack", target="f2", skill="side_by_side")
    assert (struck(done, "f1"), struck(done, "f2")) == (0, 2)


def test_side_by_side_is_for_that_turn_only(force: Any) -> None:
    sim = facing("side_by_side", "t2_cantor_echoing_choir", foes=THREE)
    the(sim).foes[1].hits_left = 9
    force(HIT)
    move(armed(sim), move="guard", skill="t2_cantor_echoing_choir")
    move(armed(sim), move="attack", target="f2", skill="side_by_side")
    plain = move(armed(sim), move="attack", target="f2")
    assert (struck(plain, "f1"), struck(plain, "f2")) == (1, 1)


def test_side_by_side_counts_a_companion_in_the_fight(force: Any) -> None:
    sim = facing("side_by_side")
    the(sim).ally = Ally(name="Dog", style="bold", tier=1, hits_left=1, act="strike")
    assert chance(sim, "side_by_side")
    the(sim).ally.hits_left = 0  # type: ignore[union-attr]
    assert not chance(sim, "side_by_side")


@pytest.mark.parametrize("condition", [*adapted_s4.HELPLESS, "burning", None])
def test_quick_knife_wants_a_helpless_foe(force: Any, condition: str | None) -> None:
    sim = facing("quick_knife")
    if condition is not None:
        apply_condition(sim, the(sim).foes[0], condition, 3)
    force(HIT)
    done = of(attack(sim, "quick_knife")["events"], "foe_hit")
    assert sum(h["hits"] for h in done if h.get("source") != "burning") == (
        2 if condition in adapted_s4.HELPLESS else 1
    )


# The moves --------------------------------------------------------------------------------------------------


def test_sidestep_makes_one_foe_miss(force: Any) -> None:
    sim, plain = facing("sidestep", foes=(BRUTE, BRUTE)), facing(foes=(BRUTE,))
    force(MISS)
    whole = hurt(attack(plain))
    done = step(sim, "sidestep", target="f2")
    assert hurt(done) == whole  # The other one's attack, in full.
    assert "Brute makes this turn misses" in said(done)
    assert sim.state.cooldowns["sidestep"] > 0
    assert blows(sim)[1] == blows(sim)[0] > 0


def test_sidestep_needs_a_foe_and_waits_two_turns() -> None:
    sim = facing("sidestep")
    args = {"move": "flee", "stat": "agility", "skill": "sidestep"}
    refused = apply_tool(sim, "fight_move", args)
    assert not refused.accepted and "needs a target" in str(refused.reason)
    step(sim, "sidestep", target="f1")
    for _ in range(2):
        assert not apply_tool(armed(sim), "fight_move", {**args, "target": "f1"}).accepted
        move(armed(sim), move="guard")
    assert apply_tool(armed(sim), "fight_move", {**args, "target": "f1"}).accepted


def test_give_ground_halves_attacks_and_opens_whoever_makes_one(force: Any) -> None:
    sim = facing("give_ground", foes=(BRUTE, BRUTE))
    armed(sim)
    the(sim).foes[1].intent = "guard"
    the(sim).foes[1].hits_left = 9
    done = move(sim, move="flee", skill="give_ground")
    whole = blow_percent(facing().state, DATA, armed(facing()).state.fight.foes[0])
    assert hurt(done) == DATA.combat.blow_cost(1, whole // 2)
    first, second = the(sim).foes
    assert first.conditions == {"sundered": 1} and not second.conditions
    assert own.foe_marks(sim.state, DATA, first) and not own.foe_marks(sim.state, DATA, second)
    armed(sim, "guard")
    force(HIT)
    assert struck(move(sim, move="attack", target="f1")) == 2  # With no skill, past a guard it can't use.
    armed(sim)
    assert struck(move(sim, move="attack", target="f1")) == 1


def test_give_ground_gives_nothing_against_a_foe_that_held_back(force: Any) -> None:
    sim = facing("give_ground", foes=(BRUTE, BRUTE))
    armed(sim)
    the(sim).foes[1].intent = "guard"
    the(sim).foes[1].hits_left = 9
    move(sim, move="flee", skill="give_ground")
    force(HIT)
    assert struck(move(armed(sim), move="attack", target="f2"), "f2") == 1


@pytest.mark.parametrize("skill", [None, "opening_blow"])
def test_headlong_rush_feeds_the_next_attack(force: Any, skill: str | None) -> None:
    sim, plain = facing("headlong_rush", "opening_blow", foes=(BRUTE,)), facing(foes=(BRUTE,))
    force(MISS)
    assert hurt(step(sim, "headlong_rush")) > hurt(attack(plain)) > 0
    force(HIT)
    assert any("Headlong Rush" in c for c in own.chips(sim.state, DATA))
    assert struck(attack(sim, skill)) == 3
    assert struck(attack(sim, skill)) == 1


@pytest.mark.parametrize("between", ["guard", "miss"])
def test_headlong_rush_is_lost_by_waiting_or_missing(force: Any, between: str) -> None:
    sim = facing("headlong_rush")
    step(sim, "headlong_rush")
    force(MISS)
    attack(sim) if between == "miss" else move(armed(sim), move="guard")
    force(HIT)
    assert struck(attack(sim)) == 1


def test_rolling_fall_takes_most_of_every_attack(force: Any) -> None:
    sim, plain = facing("rolling_fall", foes=TWO), facing(foes=TWO)
    quarter = sum(n * 25 // 100 for n in blows(plain))
    done = step(sim, "rolling_fall")
    assert hurt(done) == DATA.combat.blow_cost(1, quarter) > 0
    assert blows(sim) == blows(plain)


@pytest.mark.parametrize(
    ("hazard", "hurts"),
    [
        ("fall", False),
        ("a long fall", False),
        ("Falling", False),
        ("fall from the roof", False),
        ("falling rocks", True),
        ("rockfall", True),
        ("cold", True),
    ],
)
def test_rolling_fall_keeps_a_fall_from_hurting(hazard: str, hurts: bool) -> None:
    args = {"kind": "damage", "source": f"hazard:{hazard}", "reason": "test"}
    mine, others = awake("rolling_fall"), awake()
    done = apply_tool(mine, "apply_effect", args)
    assert done.accepted == hurts and (hurts or "Rolling Fall keeps" in str(done.reason))
    assert apply_tool(others, "apply_effect", args).accepted
    by_class = character("rolling_fall", rules=CANON)
    assert apply_tool(by_class, "apply_effect", args).accepted


def test_the_high_ground_helps_attacks_for_the_rest_of_the_fight(force: Any) -> None:
    sim = facing("take_the_high_ground")
    done = step(sim, "take_the_high_ground")
    assert hurt(done) > 0  # The foes strike as ever.
    force(MISS)
    for _ in range(4):
        move(armed(sim), move="guard")
    (up,) = [e for e in the(sim).self_effects if e.kind == "bonus"]
    assert up.params["amount"] == 15 and up.left > 4
    again = apply_tool(
        sim, "fight_move", {"move": "flee", "stat": "agility", "skill": "take_the_high_ground"}
    )
    assert not again.accepted


# Together, and with what is older ---------------------------------------------------------------------------


def test_the_new_hits_stay_under_the_cap(force: Any) -> None:
    """A rush, a foe that overreached and a second wind of Wild Swing add up to 3 more hits, never more."""
    sim = facing("headlong_rush", "give_ground", "wild_swing", hits=20)
    the(sim).foes[0].own.update(overreached=the(sim).exchange - 1)
    the(sim).own.update(headlong_rush=the(sim).exchange - 1)
    force(HIT)
    assert struck(attack(sim, "wild_swing")) == 1 + own.CAP


def test_a_save_in_the_middle_of_a_fight_plays_on(force: Any) -> None:
    """A fight begun on the rules before this has none of the marks."""
    sim = facing(*STRIKES, *MOVES, hits=30)
    sim.state = type(sim.state).model_validate_json(sim.state.model_dump_json())
    the(sim).exchange = 5
    force(HIT)
    for skill in STRIKES:
        assert struck(attack(sim, skill)) >= 1
        sim.state.stamina_spent = sim.state.wounds = 0
