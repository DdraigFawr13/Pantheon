"""D-218 (docs/specs/ability-text.md, "The 50 promises"): what the text of 27 skills promised, kept by rules
on the affinity rules."""

from typing import Any

import pytest

from pantheon.engine import beasts, own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import promises
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.world import adapted
from pantheon.world.loader import _effect_problems, _magic_problems
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_adapted_s3 import blow, bonus, replayed, used
from tests.engine.test_magic import DATA, character, damage, fight, force, move, of
from tests.engine.test_own import CLASSES, NAMES, attack, awake, facing, struck
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON
from tests.world.test_data import WORLD

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

TOP, HIT, COST, MISS = Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
ALL = (TOP, HIT, COST, MISS)
FILE = next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "promises")
SENSES = [c.id for c in FILE.changes if (s := skill_data(awake().state, DATA, c.id)) and s.form == "sense"]
WEAPON = ("x_runesmith_rune_of_edge", "y_fire_rune", "y_frost_rune")
ARMOUR = ("y_storm_rune", "x_runesmith_rune_of_ward")


def again(sim: Simulation, target: str = "f1") -> dict[str, Any]:
    """A plain attack by someone who was not hurt before it."""
    sim.state.wounds = 0
    return move(armed(sim), move="attack", target=target)


def read(sim: Simulation, skill: str, target: str = "f1") -> dict[str, Any]:
    return move(armed(sim), move="cast", skill=skill, target=target)


def draw(sim: Simulation, skill: str) -> dict[str, Any]:
    return do(sim, "cast", **used(skill, "self"))


def runed(*skills: str, foes: tuple[dict[str, Any], ...] = (BRUTE,), hits: int = 30) -> Simulation:
    """A fight begun with these runes drawn."""
    sim = awake(*skills)
    for skill in skills:
        draw(sim, skill)
    fight(sim, *["strike"] * len(foes), foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = hits
    return sim


def short(sim: Simulation) -> dict[str, Any]:
    done = do(sim, "advance_time", span="short_rest", reason="a pause")
    return of(done["events"], "short_rested")[0]


def test_the_loader_finds_no_problem() -> None:
    assert not _effect_problems(DATA, NAMES) and not _magic_problems(DATA, NAMES, CLASSES)
    assert {c.id for c in FILE.changes} >= set(promises.RULES)


def test_the_class_rules_keep_every_one_as_it_was() -> None:
    state = character(rules=CANON).state
    rows = {s.id: s for s in DATA.skills}
    assert all(skill_data(state, DATA, c.id) is rows[c.id] for c in FILE.changes)


@pytest.mark.parametrize("outcome", ALL)
@pytest.mark.parametrize("skill", SENSES)
def test_a_sense_leaves_its_mark_only_on_a_clean_roll(force: Any, skill: str, outcome: Outcome) -> None:
    sim = facing(skill, foes=TWO, hits=30)
    force(outcome)
    done = read(sim, skill)
    foe = the(sim).foes[0]
    clean = outcome in (TOP, HIT)
    assert bool(foe.sense_bonus) == clean
    kept = {k for own in (foe.own, the(sim).own) for k in own if not k.startswith("used")}
    left = bool(kept or the(sim).foes[1].sense_bonus or foe.intent_queue)
    assert left == clean
    played = replayed(sim).fight
    assert played is not None and played.own == the(sim).own
    assert [f.own for f in played.foes] == [f.own for f in the(sim).foes]
    assert done["result"]["summary"]


# Senses


def test_case_the_mark_adds_a_hit_once(force: Any) -> None:
    sim = facing("case_the_mark", foes=TWO, hits=30)
    force(HIT)
    read(sim, "case_the_mark")
    assert struck(again(sim, "f2"), "f2") == 1  # Another foe is not cased.
    force(COST)
    assert struck(again(sim)) == 1  # Not a hit that counts, so it waits.
    force(HIT)
    assert [struck(again(sim)) for _ in range(2)] == [2, 1]


def test_case_the_mark_does_more_from_hiding(force: Any) -> None:
    sim = facing("case_the_mark", hits=30)
    the(sim).ambush = True
    force(HIT)
    read(sim, "case_the_mark")
    plain = facing(hits=30)
    the(plain).ambush = True
    assert struck(attack(sim)) - struck(attack(plain)) == 2


def test_flawfinder_breaks_weapon_and_armour_for_two_turns(force: Any) -> None:
    sim = facing("read_the_steel", hits=30)
    whole = blow(sim)
    force(HIT)
    read(sim, "read_the_steel")
    assert not the(sim).foes[0].conditions
    done = attack(sim)
    assert {c["condition"] for c in of(done["events"], "condition_applied")} == {"disarmed", "sundered"}
    for _ in range(2):
        assert blow(sim) == whole // 2
        sim.state.wounds = 0
        move(armed(sim), move="guard")
    assert blow(sim) == whole
    assert not of(attack(sim)["events"], "condition_applied")


def test_bloodsense_adds_a_hit_on_every_bleeding_foe(force: Any) -> None:
    sim = facing("red_mist", foes=TWO, hits=30)
    force(HIT)
    read(sim, "red_mist")
    assert struck(attack(sim)) == 1
    for foe in the(sim).foes:
        foe.hits_left, foe.conditions["bleeding"] = 30, 9
    for name in ("f1", "f2"):
        done = move(armed(sim), move="attack", target=name)
        blows = [
            h for h in of(done["events"], "foe_hit") if h["foe"] == name and h.get("source") != "condition"
        ]
        assert blows[0]["hits"] == 2


@pytest.mark.parametrize("skill", SENSES)
def test_a_sense_leaves_the_turns_move_a_limited_number_of_times(force: Any, skill: str) -> None:
    sim = facing(skill, foes=TWO, hits=30)
    force(MISS)
    done = read(sim, skill)
    assert done["result"]["second_move"] and not damage(done["events"]) and the(sim).exchange == 1
    assert not again(sim)["result"].get("second_move") and the(sim).exchange == 2
    sense = {"move": "cast", "skill": skill, "stat": "resolve", "stakes": "x"}
    if skill == "read_the_omens":  # One reading is for every foe.
        assert "once a fight" in no(sim, "fight_move", **sense, target="f2")
        return
    assert "once on each foe" in no(sim, "fight_move", **sense, target="f1")
    assert read(sim, skill, "f2")["result"]["second_move"]


@pytest.mark.parametrize("outcome", ALL)
def test_feel_the_charge_makes_that_foes_attack_miss_this_turn(force: Any, outcome: Outcome) -> None:
    sim = facing("feel_the_charge", hits=30)
    force(outcome)
    read(sim, "feel_the_charge")
    force(MISS)  # An attack that hits would stop the foe by itself.
    assert bool(damage(again(sim)["events"])) == (outcome in (COST, MISS))
    assert damage(again(sim)["events"])


def test_feel_the_charge_leaves_the_other_foe_its_attack(force: Any) -> None:
    sim = facing("feel_the_charge", foes=TWO)
    force(HIT)
    read(sim, "feel_the_charge")
    force(MISS)
    done = again(sim)
    assert "attack misses" in done["result"]["summary"] and damage(done["events"])


def test_measured_space_helps_bolts_on_every_foe_and_reaches_far_ones(force: Any) -> None:
    sim = facing("measured_space", "glare", "rock_fist", foes=TWO)
    force(HIT)
    read(sim, "measured_space")

    def more(skill: str | None, target: str) -> int:
        check = own.Check("attack", skill, target, None)
        return sum(n for name, n in own.check_bonuses(sim.state, DATA, check) if name == "Measured Space")

    bolt = next(s.id for s in DATA.skills if s.id == "glare" and s.form == "bolt")
    assert (more(bolt, "f1"), more(bolt, "f2"), more(None, "f1")) == (10, 10, 0)
    the(sim).foes[1].own["far"] = 1
    sight = skill_data(sim.state, DATA, bolt)
    assert own.reached(sim.state, DATA, sight) == ["f2"] and not own.reached(sim.state, DATA, None)


def test_quiet_word_shows_one_foes_next_moves(force: Any) -> None:
    sim = facing("quiet_word", foes=TWO)
    force(HIT)
    done = read(sim, "quiet_word")
    first, second = the(sim).foes
    assert not second.intent_queue and "will show" in done["result"]["summary"]
    assert len(first.intent_queue) == 3


def test_the_omens_read_every_foe(force: Any) -> None:
    sim = facing("read_the_omens", foes=TWO)
    force(HIT)
    read(sim, "read_the_omens")
    bonuses = {f.sense_bonus for f in the(sim).foes}
    assert len(bonuses) == 1 and bonuses != {0}


def test_searing_mark_catches_fire_from_another_foe(force: Any) -> None:
    sim = facing("searing_mark", "cinder_shot", foes=TWO, hits=30)
    the(sim).foes[1].hits_left = 30
    force(HIT)
    read(sim, "searing_mark")
    move(armed(sim), move="attack", target="f2", skill="cinder_shot")
    assert the(sim).foes[0].conditions.get("burning") == 2
    for _ in range(2):  # It burns out, and does not light itself again.
        move(armed(sim), move="guard")
    assert not the(sim).foes[0].conditions.get("burning")


def test_searing_mark_makes_its_own_fire_last_longer(force: Any) -> None:
    force(HIT)

    def left(marked: bool) -> int:
        sim = facing("searing_mark", "cinder_shot", hits=30)
        if marked:
            read(sim, "searing_mark")
        the(sim).foes[0].conditions["burning"] = 0
        sim.emit("condition_applied", {"foe": "f1", "name": "x", "condition": "burning", "exchanges": 3})
        move(armed(sim), move="guard")
        first = the(sim).foes[0].conditions["burning"]
        move(armed(sim), move="guard")
        assert the(sim).foes[0].conditions.get("burning", 0) == first - 1  # Once, not every turn.
        return first

    assert left(True) - left(False) == 1


def test_a_true_name_helps_only_binding_skills_on_that_foe(force: Any) -> None:
    curse = next(s.id for s in DATA.skills_on(True) if s.affinity == "binding" and s.form == "bolt")
    sim = facing("t2_hexer_true_name", curse, "glare", foes=TWO)
    force(HIT)
    read(sim, "t2_hexer_true_name")

    def more(skill: str | None, target: str) -> int:
        return sum(n for _, n in own.check_bonuses(sim.state, DATA, own.Check("attack", skill, target, None)))

    assert more(curse, "f1") - more(curse, "f2") == 10
    assert more("glare", "f1") == more("glare", "f2")


def test_glimpse_ahead_rolls_a_failure_against_that_foe_again(force: Any) -> None:
    sim = facing("x_seer_glimpse_ahead", foes=TWO)
    force(HIT)
    read(sim, "x_seer_glimpse_ahead")
    force(MISS)
    other = again(sim, "f2")
    assert "second" not in of(other["events"], "check_resolved")[0]
    seen = [of(again(sim)["events"], "check_resolved")[0].get("second") for _ in range(2)]
    assert seen == [{"name": "Glimpse Ahead", "kind": "again"}, None]


def test_glimpse_ahead_outside_saves_one_roll_between_full_rests(force: Any) -> None:
    sim = awake("x_seer_glimpse_ahead")
    draw(sim, "x_seer_glimpse_ahead")
    assert "rolled again" in own.lasting(sim.state, DATA)[0]["does"]
    ask = {"stat": "vigor", "difficulty": "hard", "challenge_tier": 1, "stakes": "a leap"}
    force(HIT)
    assert "second" not in of(do(sim, "request_check", **ask)["events"], "check_resolved")[0]
    force(MISS)
    assert "second" in of(do(sim, "request_check", **ask)["events"], "check_resolved")[0]
    assert "second" not in of(do(sim, "request_check", **ask)["events"], "check_resolved")[0]
    assert "once between two full rests" in no(sim, "cast", **used("x_seer_glimpse_ahead", "self"))
    rest(sim)
    draw(sim, "x_seer_glimpse_ahead")


# Other skills for a fight


def test_the_mark_of_judgement_helps_to_talk_that_foe_down(force: Any) -> None:
    sim = facing("x_inquisitor_mark_of_judgement", foes=TWO)
    force(HIT)
    done = read(sim, "x_inquisitor_mark_of_judgement")
    assert "held" in {c["condition"] for c in of(done["events"], "condition_applied")}
    assert (bonus(sim, "settle", "f1"), bonus(sim, "settle", "f2"), bonus(sim, "attack", "f1")) == (10, 0, 0)


def test_flare_startles_the_other_foes_for_one_turn(force: Any) -> None:
    force(HIT)

    def lost(skill: str | None) -> int:
        sim = facing("read_the_embers", foes=TWO, hits=30)
        return damage(attack(sim, skill)["events"])

    assert lost("read_the_embers") < lost(None)
    sim = facing("read_the_embers", foes=TWO, hits=30)
    whole = blow(sim, 1)
    assert struck(attack(sim, "read_the_embers")) == 1 and blow(sim, 1) == whole


def test_hasten_rot_sunders_for_this_turn_and_two_more(force: Any) -> None:
    sim = facing("hasten_rot", hits=30)
    force(HIT)
    assert struck(attack(sim, "hasten_rot")) == 1
    assert the(sim).foes[0].conditions["sundered"] == 2


@pytest.mark.parametrize("kind", ["death", "shadow", "flame"])
def test_high_noon_hurts_the_dark_for_three_turns(force: Any, kind: str) -> None:
    sim = facing("wall_of_noon", hits=30)
    the(sim).foes[0].affinity = kind
    force(MISS)
    lost = [struck(move(armed(sim), move="guard", skill="wall_of_noon"))]
    lost += [struck(move(armed(sim), move="guard")) for _ in range(3)]
    assert lost == ([0] * 4 if kind == "flame" else [1, 1, 1, 0])


def test_iron_body_needs_bare_skin(force: Any) -> None:
    force(COST)

    def lost(skill: str | None, armour: bool) -> int:
        sim = facing("x_fistsworn_iron_body", hits=30)
        if armour:
            sim.state.equipped["armour"] = "padded_coat"
        else:
            sim.state.equipped.pop("armour", None)
        more = {"skill": skill} if skill else {}
        return damage(move(armed(sim, "heavy"), move="guard", **more)["events"])

    assert lost(None, False) == lost(None, True)  # The coat itself does nothing here.
    assert lost("x_fistsworn_iron_body", False) < lost("x_fistsworn_iron_body", True)


@pytest.mark.parametrize("outcome", ALL)
def test_flash_powder_blinds_every_foe_and_hits_none(force: Any, outcome: Outcome) -> None:
    sim = facing("x_gearwright_flash_powder", foes=TWO, hits=30)
    force(outcome)
    done = attack(sim, "x_gearwright_flash_powder")
    clean = outcome in (TOP, HIT)
    assert struck(done) == 0
    assert [f.conditions.get("blinded", 0) for f in the(sim).foes] == [1 * clean] * 2


def test_second_wind_gives_stamina_back_once_a_fight(force: Any) -> None:
    sim = facing("x_sellsword_second_wind")
    sim.state.stamina_spent = sim.state.max_stamina
    force(HIT)  # With no wound it still has a use.
    done = move(armed(sim), move="cast", skill="x_sellsword_second_wind")
    assert of(done["events"], "pools_restored")[0]["stamina"] == -(-sim.state.max_stamina // 4)
    assert "once a fight" in no(
        sim, "fight_move", move="cast", skill="x_sellsword_second_wind", stat="vigor", stakes="x"
    )


# Runes


@pytest.mark.parametrize("skill", [*WEAPON, *ARMOUR])
def test_a_rune_lasts_until_a_full_rest(skill: str) -> None:
    sim = awake(skill)
    draw(sim, skill)
    assert "until your next full rest" in own.lasting(sim.state, DATA)[0]["does"]
    assert "drawn already" in no(sim, "cast", **used(skill, "self"))
    short(sim)
    assert own.lasting(sim.state, DATA)
    rest(sim)
    assert not own.lasting(sim.state, DATA)
    draw(sim, skill)


def test_one_rune_on_the_weapon_and_one_on_the_armour() -> None:
    sim = awake(*WEAPON, *ARMOUR)
    for skill in (*WEAPON, *ARMOUR):
        draw(sim, skill)
    assert {r["name"] for r in own.lasting(sim.state, DATA)} == {"Frost Rune", "Ward Rune"}


def test_the_edge_rune_adds_a_hit_to_the_first_two_weapon_attacks(force: Any) -> None:
    sim = runed("x_runesmith_rune_of_edge")
    sim.emit("skill_gained", {"skill": "glare", "rank": 1, "rarity": "common"})
    force(HIT)
    assert struck(attack(sim, "glare")) == 1  # No attack with the weapon, so it uses nothing up.
    assert [struck(again(sim)) for _ in range(3)] == [2, 2, 1]
    sim = runed("x_runesmith_rune_of_edge")
    force(MISS)
    again(sim)
    force(HIT)
    assert [struck(again(sim)) for _ in range(2)] == [2, 1]  # The miss used one up.


def test_the_fire_rune_lights_a_foe_on_a_triumph(force: Any) -> None:
    sim = runed("y_fire_rune")
    for outcome, fire in ((HIT, 0), (TOP, 1), (HIT, 0), (TOP, 1)):
        force(outcome)
        assert len(of(again(sim)["events"], "condition_applied")) == fire
        if fire:
            assert the(sim).foes[0].conditions["burning"] == 1  # This turn's is over, one is left.


def test_the_frost_rune_chills_each_foe_once(force: Any) -> None:
    sim = runed("y_frost_rune", foes=TWO)
    force(HIT)
    for target in ("f1", "f1", "f2"):
        move(armed(sim), move="attack", target=target)
    chills = [c["foe"] for k, c in sim.events if k == "condition_applied" and c["condition"] == "chilled"]
    assert chills == ["f1", "f2"]


def test_the_storm_rune_confuses_after_two_attacks_a_fight(force: Any) -> None:
    sim = runed("y_storm_rune")
    force(MISS)
    shocked = []
    for _ in range(6):
        shocked.append(the(sim).foes[0].conditions.get("confused", 0))
        again(sim)
    assert shocked[:2] == [0, 1] and shocked.count(1) == 2 and shocked[-1] == 0


def test_the_ward_rune_halves_the_first_turn_that_would_hurt(force: Any) -> None:
    def lost(sim: Simulation) -> list[int]:
        found = []
        for outcome in (TOP, MISS, MISS):
            force(outcome)
            sim.state.wounds = 0
            found.append(damage(move(armed(sim), move="guard")["events"]))
        return found

    plain, warded = lost(facing(hits=30)), lost(runed("x_runesmith_rune_of_ward"))
    assert plain[0] == warded[0] == 0 and plain[2] == warded[2]
    assert abs(plain[1] - 2 * warded[1]) <= 1


# Rests and shapes


@pytest.mark.parametrize(
    ("skill", "hp", "stamina"), [("warm_hearth", 20, 25), ("y_moss_bed", 15, 50), (None, 10, 25)]
)
def test_a_good_place_makes_the_next_short_rest_better(skill: str | None, hp: int, stamina: int) -> None:
    sim = awake("warm_hearth", "y_moss_bed")
    if skill:
        draw(sim, skill)
    state = sim.state
    state.wounds, state.stamina_spent = state.max_hp - 1, state.max_stamina
    first = short(sim)
    assert first["hp"] == -(-state.max_hp * hp // 100)
    assert first["stamina"] == -(-state.max_stamina * stamina // 100)
    state.wounds, state.stamina_spent = state.max_hp - 1, state.max_stamina
    assert short(sim)["hp"] == -(-state.max_hp // 10)  # Only the next one.


def test_freshen_ends_a_bad_night_once_a_rest() -> None:
    sim = awake("freshen")
    assert "not Exhausted" in no(sim, "cast", **used("freshen", "self"))
    sim.state.exhausted, sim.state.strains = True, {"vigor": -10}
    draw(sim, "freshen")
    assert not sim.state.exhausted and not sim.state.strains
    sim.state.exhausted = True
    assert "once between two full rests" in no(sim, "cast", **used("freshen", "self"))


def test_beast_shape_helps_the_body_and_stops_other_spells(force: Any) -> None:
    sim = awake("x_skinchanger_beast_shape", "glare", "y_snarl")
    draw(sim, "x_skinchanger_beast_shape")

    def more(category: str) -> int:
        return bonus(sim, None, None, category)

    assert (more("stealth"), more("lore")) == (10, 0)
    fight(sim, "strike", foes=(BRUTE,))
    assert bonus(sim, "attack", "f1") == 5
    spell = {"move": "attack", "stat": "resolve", "target": "f1", "stakes": "x"}
    assert "no spells" in no(sim, "fight_move", **spell, skill="glare")
    assert "can't talk" in no(sim, "fight_move", move="settle", stat="presence", target="f1", stakes="x")
    force(HIT)
    move(armed(sim), move="attack", target="f1", skill="y_snarl")


def test_beast_shape_can_be_left_and_ends_with_a_full_rest() -> None:
    sim = awake("x_skinchanger_beast_shape")
    for _ in range(2):
        draw(sim, "x_skinchanger_beast_shape")
        assert own.lasting(sim.state, DATA)
        draw(sim, "x_skinchanger_beast_shape")
        assert not own.lasting(sim.state, DATA)
    draw(sim, "x_skinchanger_beast_shape")
    rest(sim)
    assert not own.lasting(sim.state, DATA)


def test_bonded_beast_brings_a_beast() -> None:
    sim = awake()
    sim.state.affinity_values.pop("beast", None)
    assert not beasts.entitled(sim.state, DATA)
    sim.emit("skill_gained", {"skill": "x_wildkin_bonded_beast", "rank": 1, "rarity": "common"})
    assert beasts.entitled(sim.state, DATA)


def test_a_rule_that_bars_a_skill_in_a_fight_can_be_asked_outside_one() -> None:
    """Every rule that bars skills is asked for a cast there too, and Returning Blade reads the fight."""
    sim = awake("returning_blade", "y_fire_rune")
    draw(sim, "y_fire_rune")
    assert own.lasting(sim.state, DATA)
