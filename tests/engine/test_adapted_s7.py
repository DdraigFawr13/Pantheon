"""MF7.S7 (D-216, docs/specs/pathfinder.md): the other 21 joined skills, each played for each result."""

import re
from typing import Any

import pytest

from pantheon.engine import own, own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.magic import CLEAN, apply_condition, guarding
from pantheon.engine.own.adapted_s7 import FORGOT, RULES
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import cards, skill_cards
from pantheon.world import adapted
from tests.engine.own.test_joined_skills import healed, marks, share, wound
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_adapted_s6 import hurt, said
from tests.engine.test_magic import DATA, HOUND, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS, GREAT, COST = Outcome.SUCCESS, Outcome.FAILURE, Outcome.TRIUMPH, Outcome.SUCCESS_AT_COST
TOUGH = {**HOUND, "threat": "elite"}
THREE = (*TWO, TOUGH)
SOFT = (BRUTE, HOUND, HOUND)  # Three whose attacks a character lives through for some turns.
MINE = next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s7")
ONE = DATA.combat.hit_hp_at(1)  # HP in one hit, with `even_hits`.
SKILLS = {s.id: s for s in DATA.skills if s.id in {row["id"] for row in MINE.skills}}
FORMS = {"ward": "guard", "move": "flee", "bolt": "attack", "strike": "attack"}
HITTERS = [i for i, s in SKILLS.items() if s.form in ("bolt", "strike")]
NO_HIT = ("siren_song", "frozen_blood", "haunt")


def use(sim: Simulation, skill: str, target: str = "f1", intent: str = "strike") -> dict[str, Any]:
    form = FORMS[str(SKILLS[skill].form)]
    aim = {"target": target} if form == "attack" else {}
    return move(armed(sim, intent), move=form, skill=skill, **aim)


def wait(sim: Simulation, intent: str = "strike") -> dict[str, Any]:
    return move(armed(sim, intent), move="guard")


def ready(skill: str, *more: str, foes: tuple[dict[str, Any], ...] = THREE) -> Simulation:
    """A fight in which this skill can be used: a foe bleeds, and the last one has fallen."""
    sim = facing(skill, *more, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = 9
    if skill == "frozen_blood":
        apply_condition(sim, the(sim).foes[0], "bleeding", 2)
    if skill == "grow_from_the_dead":
        the(sim).foes[-1].hits_left = 0
    return sim


def tag(sim: Simulation) -> str:
    return " / ".join(own.chips(sim.state, DATA))


def mark(sim: Simulation, foe: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, the(sim).foes[foe])


# All of them ------------------------------------------------------------------------------------------------


def test_each_joins_a_pair_that_had_none() -> None:
    assert len(SKILLS) == 21 and set(RULES) == set(SKILLS)
    pairs = [frozenset(s.affinities) for s in own_paths.joined_skills(DATA)]
    assert len(pairs) == len(set(pairs)) and all(len(p) == 2 for p in pairs)
    for s in SKILLS.values():
        assert (s.rarity, s.cost, s.cooldown, s.leans) == ("uncommon", 16, 3, None)


@pytest.mark.parametrize("skill", SKILLS)
def test_a_full_rest_offers_it_to_whoever_has_both(skill: str) -> None:
    row, basics = SKILLS[skill], DATA.basic_ids()
    sim = awake()
    for name in row.affinities:
        if name not in sim.state.affinities:
            sim.emit("affinity_woke", {"affinity": name, "value": 13, "rank": 1, "reason": "test"})
    one, two = (
        next(
            s.id
            for s in DATA.skills
            if s.affinity == name and s.joins is None and s.pool and s.id not in basics
        )
        for name in row.affinities
    )
    for held in [s for s in sim.state.skills if s not in basics]:
        del sim.state.skills[held]
    sim.emit("skill_gained", {"skill": one, "rank": 1, "rarity": "common"})
    assert row not in own_paths.joinable(sim.state, DATA)
    sim.emit("skill_gained", {"skill": two, "rank": 1, "rarity": "common"})
    assert row in own_paths.joinable(sim.state, DATA)
    seen: set[str] = set()
    for _ in range(12):  # Three an offer, at random among those the two sides open.
        sim.state.skill_offers.clear()
        begun = len(sim.events)
        rest(sim)
        seen |= {i for t, p in sim.events[begun:] if t == "skill_offered" for i in p["options"]}
    assert skill in seen


@pytest.mark.parametrize("outcome", list(Outcome))
@pytest.mark.parametrize("skill", SKILLS)
def test_each_plays_on_every_result_and_after_a_save(force: Any, skill: str, outcome: Outcome) -> None:
    """The rule of an attack needs a clean hit. Then the fight goes on from a saved game."""
    force(outcome)
    sim = ready(skill)
    before = [dict(f.own) for f in the(sim).foes]
    done = use(sim, skill)
    assert said(done) and sim.state.cooldowns[skill] > 0
    if skill in HITTERS and outcome not in CLEAN:
        assert not marks(done) and [f.own for f in the(sim).foes] == before and skill not in the(sim).own
    sim.state = GameState.model_validate_json(sim.state.model_dump_json())
    sim.events.clear()
    for _ in range(5):
        wait(sim, "guard")
    assert skill == "family_ghost" or not own.chips(sim.state, DATA)


@pytest.mark.parametrize("skill", SKILLS)
def test_each_card_reads_plainly_and_matches_the_engine(force: Any, skill: str) -> None:
    """What the card says each result does to the foe chosen and the others, played on foes that attack."""
    made = skill_cards.skill_card(somebody(), DATA, skill)
    assert made is not None
    check_text(made, somebody())
    if skill not in HITTERS or skill in NO_HIT:
        return
    words = cards.as_text(made)
    first = re.search(r"The foe you choose loses (\d+) HP\.", words)
    assert first is not None
    base, others = int(first[1]) / ONE, f"One other foe loses {ONE} HP." in words
    for outcome, on in ((HIT, base), (GREAT, base + 1), (COST, 1), (MISS, 0)):
        force(outcome)
        done = use(ready(skill), skill)
        assert struck(done) == on, outcome
        assert struck(done, "f2") + struck(done, "f3") == int(others and outcome in CLEAN), outcome


@pytest.mark.parametrize("skill", NO_HIT[:2])
def test_two_do_no_hit(force: Any, skill: str) -> None:
    force(GREAT)
    assert not of(use(ready(skill), skill)["events"], "foe_hit")


# Spread the Bleeding ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("bled", [True, False])
def test_spread_the_bleeding_needs_a_foe_that_bled_already(force: Any, bled: bool) -> None:
    sim = ready("spread_the_bleeding")
    wound(sim, 50)
    if bled:
        apply_condition(sim, the(sim).foes[0], "bleeding", 1)
    force(HIT)
    done = use(sim, "spread_the_bleeding")
    assert marks(done) == ([(f, "bleeding", 2) for f in ("f1", "f2", "f3")] if bled else [])
    assert healed(done) == (share(sim, 9) if bled else 0)


# Tie Its Shadow and Blood Rose ------------------------------------------------------------------------------


def test_tie_its_shadow_pays_a_foe_back_when_you_are_hurt(force: Any) -> None:
    sim = facing("tie_its_shadow", foes=TWO)
    force(HIT, MISS)
    use(sim, "tie_its_shadow")
    assert mark(sim) == {"tie its shadow": 3} and mark(sim, 1) == {}
    done = wait(sim)
    assert hurt(done) > 0 and struck(done) == 1 and struck(done, "f2") == 0
    armed(sim)
    the(sim).foes[0].intent = "guard"  # The other foe hurts the character; this one attacks nobody.
    done = move(sim, move="guard")
    assert hurt(done) > 0 and struck(done) == 0
    force(HIT)
    assert hurt(done := wait(sim)) == 0 and struck(done) == 0  # Blocked whole.
    force(MISS)
    assert mark(sim) == {} and struck(wait(sim)) == 0


def test_blood_rose_feeds_on_each_attack(force: Any) -> None:
    sim = facing("blood_rose", foes=TWO)
    wound(sim, 50)
    force(HIT)
    done = use(sim, "blood_rose")
    assert struck(done) == 1 and healed(done) == 0
    for _ in range(2):  # Also when the attack is blocked whole.
        done = wait(sim)
        assert struck(done) == 1 and struck(done, "f2") == 0 and healed(done) == share(sim, 4)
    done = wait(sim, "guard")
    assert struck(done) == 0 and healed(done) == 0
    assert mark(sim) == {} and struck(wait(sim)) == 0


# Iron Heart -------------------------------------------------------------------------------------------------


def _heal(sim: Simulation, amount: int) -> None:
    sim.emit("effect_applied", {"kind": "heal", "amount": amount, "source": "item", "reason": "a draught"})


def test_iron_heart_makes_armour_of_healing(force: Any) -> None:
    sim = facing("iron_heart")
    wound(sim, 50)
    force(HIT)
    use(sim, "iron_heart")
    assert the(sim).shell is None
    _heal(sim, 3)
    wait(sim, "guard")
    shell = the(sim).shell
    assert shell is not None and shell.hp == 3
    _heal(sim, 2)
    wait(sim, "guard")
    assert the(sim).shell is not None and the(sim).shell.hp == 5  # type: ignore[union-attr]
    _heal(sim, 500)
    wait(sim, "guard")
    assert the(sim).shell.hp == share(sim, 20)  # type: ignore[union-attr]
    force(MISS)
    before = sim.state.hp
    wait(sim)
    left = the(sim).shell
    assert (left.hp if left else 0) < share(sim, 20) and sim.state.hp >= before - share(sim, 20)


def test_iron_heart_ends_and_counts_a_healing_spell_at_full_hp(force: Any) -> None:
    mend = next(s.id for s in DATA.skills if s.form == "mend" and s.affinity == "life" and s.joins is None)
    sim = facing("iron_heart", mend)
    force(HIT)
    use(sim, "iron_heart", intent="guard")
    assert sim.state.wounds == 0
    move(armed(sim, "guard"), move="cast", skill=mend)
    assert the(sim).shell is not None
    the(sim).shell = None
    for _ in range(3):
        wait(sim, "guard")
    assert tag(sim) == ""
    sim.state.wounds = 20
    _heal(sim, 5)
    wait(sim, "guard")
    assert the(sim).shell is None


def test_iron_heart_arms_you_before_the_foes_attack_and_after_the_turns_end(force: Any) -> None:
    sim = facing("iron_heart", "blood_rose")
    wound(sim, 50)
    force(HIT, HIT, MISS)
    use(sim, "iron_heart", intent="guard")
    use(sim, "blood_rose", intent="guard")
    _heal(sim, 3)
    done = wait(sim)
    took = [e["hp"] for e in (p["shell"] or {"hp": 0} for p in of(done["events"], "shell_changed"))]
    assert took[0] == 3 and 0 in took  # Made before the attack, which used it up.
    assert healed(done) > 0 and the(sim).shell is not None  # The Rose healed at the turn's end.


# Ringing Steel ----------------------------------------------------------------------------------------------


def test_ringing_steel_rings_for_two_more_attacks(force: Any) -> None:
    sim = facing("ringing_steel")
    force(HIT)
    assert struck(use(sim, "ringing_steel")) == 2
    assert [struck(attack(sim)) for _ in range(3)] == [2, 2, 1]


@pytest.mark.parametrize("lost", ["guard", "miss"])
def test_ringing_steel_ends_with_a_turn_without_a_hit(force: Any, lost: str) -> None:
    sim = facing("ringing_steel")
    force(HIT)
    use(sim, "ringing_steel")
    assert "a hit this turn does 1 more" in tag(sim)
    if lost == "guard":
        wait(sim)
    else:
        force(MISS)
        attack(sim)
    force(HIT)
    assert tag(sim) == "" and struck(attack(sim)) == 1


# Returning Blade and Strike Twice ---------------------------------------------------------------------------


@pytest.mark.parametrize("skill", ["returning_blade", "strike_twice"])
def test_it_comes_again_on_the_foe_named_next_turn(force: Any, skill: str) -> None:
    sim = ready(skill)
    force(HIT)
    use(sim, skill)
    assert "at the end of this turn" in tag(sim)
    done = move(armed(sim, "guard"), move="guard", target="f3")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [0, 0, 1]
    assert tag(sim) == "" and struck(wait(sim)) == 0


def test_with_none_named_it_comes_on_the_first_foe_left(force: Any) -> None:
    sim = ready("strike_twice")
    force(HIT)
    use(sim, "strike_twice")
    the(sim).foes[0].hits_left = 0
    assert struck(wait(sim), "f2") == 1


def test_a_weapon_in_the_air_can_make_no_strike(force: Any) -> None:
    strike = next(
        s.id
        for s in DATA.skills
        if s.form == "strike" and s.affinity == "iron" and s.joins is None and s.pool
    )
    sim = facing("returning_blade", strike)
    force(HIT)
    use(sim, "returning_blade")
    args = {"move": "attack", "stat": "vigor", "target": "f1"}
    assert "still in the air" in no(sim, "fight_move", **args, skill=strike)
    assert struck(attack(sim)) == 2  # A plain attack, and the weapon.
    attack(sim, strike)


# Heavy World ------------------------------------------------------------------------------------------------


def test_heavy_world_stops_heavy_attacks_and_your_feet(force: Any) -> None:
    sim = facing("heavy_world", "carry_a_voice")
    force(MISS)
    done = use(sim, "heavy_world", intent="heavy")
    assert hurt(done) == 0 and "can't lift its weapon" in said(done)
    assert "Heavy World: 2 turns" in tag(sim)
    assert "too heavy" in no(sim, "fight_move", move="flee", stat="agility")
    assert "too heavy" in no(
        sim, "fight_move", move="flee", stat="agility", skill="carry_a_voice", target="f1"
    )
    assert hurt(wait(sim)) > 0  # A plain attack is as it was.
    assert hurt(wait(sim, "heavy")) == 0
    assert tag(sim) == "" and blow_percent(sim.state, DATA, the(armed(sim, "heavy")).foes[0]) > 0
    move(sim, move="flee")


# Thunder Underground ----------------------------------------------------------------------------------------


def test_thunder_underground_fells_who_does_not_guard(force: Any) -> None:
    sim = ready("thunder_underground")
    force(HIT)
    done = use(sim, "thunder_underground")
    assert not marks(done) and "at the end of this turn" in tag(sim)
    armed(sim)
    the(sim).foes[1].intent = "guard"
    move(sim, move="guard")
    assert [f.conditions for f in the(sim).foes] == [{"prone": 2}, {}, {"prone": 2}]
    whole, half = (blow_percent(sim.state, DATA, f) for f in (the(armed(sim)).foes[1], the(sim).foes[2]))
    assert half == whole // 2
    wait(sim)
    assert the(sim).foes[0].conditions == {"prone": 1}
    wait(sim)
    assert the(sim).foes[0].conditions == {}


# Grow from the Dead -----------------------------------------------------------------------------------------


def test_grow_from_the_dead_counts_each_fallen_foe_once(force: Any) -> None:
    sim = facing("grow_from_the_dead", foes=(BRUTE, HOUND, HOUND, HOUND))
    args = {"move": "guard", "stat": "vigor", "skill": "grow_from_the_dead"}
    wound(sim, 30)
    force(HIT)
    assert "needs a foe that has fallen" in no(sim, "fight_move", **args)
    the(sim).foes[1].hits_left = the(sim).foes[2].hits_left = 0
    the(sim).foes[3].hits_left, the(sim).foes[3].settled = 0, True  # It gave in.
    assert healed(use(sim, "grow_from_the_dead")) == share(sim, 16)
    sim.state.cooldowns.clear()
    assert "since you last used it" in no(sim, "fight_move", **args)


# Dream Pollen -----------------------------------------------------------------------------------------------


def test_dream_pollen_empties_every_mind(force: Any) -> None:
    sim = ready("dream_pollen")
    force(HIT, MISS)
    done = use(sim, "dream_pollen", intent="heavy")
    assert hurt(done) == 0 and [m[1] for m in marks(done)] == ["forgetful"] * 3
    assert all(f.intent != "heavy" for f in the(sim).foes)
    assert hurt(wait(sim)) > 0
    sim.state.cooldowns.clear()
    assert "once a fight" in no(
        sim, "fight_move", move="attack", stat="intellect", target="f1", skill="dream_pollen"
    )


def test_dream_pollen_turns_a_heavy_attack_into_a_plain_one(force: Any) -> None:
    sim = ready("dream_pollen")
    armed(sim, "heavy")
    the(sim).foes[0].own[FORGOT] = the(sim).exchange - 1
    rule = RULES["dream_pollen"]
    rule.drawn(sim, next(row for p, row in own._paths(sim.state, DATA) if p is rule))
    assert [f.intent for f in the(sim).foes] == ["strike", "heavy", "heavy"]


# Night Hunter -----------------------------------------------------------------------------------------------


def test_night_hunter_hides_when_the_foe_falls(force: Any) -> None:
    sim = ready("night_hunter", foes=SOFT)
    force(HIT)
    use(sim, "night_hunter", intent="guard")
    assert "Hidden" not in tag(sim)
    sim.state.cooldowns.clear()
    open_ = blow_percent(sim.state, DATA, the(armed(sim)).foes[1])
    the(sim).foes[0].hits_left = 1
    use(sim, "night_hunter", intent="guard")
    assert "Hidden" in tag(sim)
    assert blow_percent(sim.state, DATA, the(armed(sim)).foes[1]) == open_ - 8
    wait(sim, "guard")
    force(MISS)
    move(armed(sim, "guard"), move="attack", target="f2")
    assert "Hidden" in tag(sim)  # Only an attack that takes a hit gives it away.
    force(HIT)
    assert struck(move(armed(sim), move="attack", target="f2"), "f2") == 2
    assert "Hidden" not in tag(sim) and struck(move(armed(sim), move="attack", target="f2"), "f2") == 1


# Sun Lion ---------------------------------------------------------------------------------------------------


def test_sun_lion_is_attacked_instead_and_blinds(force: Any) -> None:
    sim = facing("sun_lion", foes=TWO)
    force(MISS)
    armed(sim)
    the(sim).foes[1].intent = "guard"
    done = move(sim, move="guard", skill="sun_lion")
    assert hurt(done) == 0 and "attacks the lion" in said(done)
    assert [f.conditions for f in the(sim).foes] == [{"blinded": 1}, {}]
    done = wait(sim)
    assert hurt(done) == 0 and [f.conditions for f in the(sim).foes] == [{"blinded": 1}] * 2
    assert hurt(wait(sim)) > 0


def test_sun_lion_is_gone_after_four_attacks(force: Any) -> None:
    sim = facing("sun_lion", foes=SOFT)
    force(MISS)
    assert hurt(use(sim, "sun_lion")) == 0 and "Sun Lion: 1 turn" in tag(sim)
    done = wait(sim)
    assert said(done).count("attacks the lion") == 1 and hurt(done) > 0 and "it is gone" in said(done)
    assert [f.conditions for f in the(sim).foes] == [{"blinded": 1}, {}, {}] and tag(sim) == ""


# Pack from Everywhere ---------------------------------------------------------------------------------------


def test_pack_from_everywhere_opens_guards_and_bites_next_turn(force: Any) -> None:
    sim = ready("pack_from_everywhere")
    force(HIT)
    done = use(sim, "pack_from_everywhere", intent="guard")
    assert "A wolf comes" in said(done) and not of(done["events"], "foe_hit")
    assert not any(guarding(DATA, f) for f in the(armed(sim, "guard")).foes)
    done = move(sim, move="guard", target="f2")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [0, 1, 0]
    assert all(guarding(DATA, f) for f in the(armed(sim, "guard")).foes)
    assert not of(wait(sim)["events"], "foe_hit")


# Siren Song -------------------------------------------------------------------------------------------------


def test_siren_song_stops_whoever_is_unhurt_until_hurt(force: Any) -> None:
    sim = facing("siren_song", foes=(TOUGH, TOUGH, TOUGH), hits=3)
    force(HIT, HIT, MISS)
    move(armed(sim, "guard"), move="attack", target="f3", skill=None)
    the(sim).foes[2].hits_left = 1
    done = use(sim, "siren_song")
    assert marks(done) == [("f1", "enchanted", 3), ("f2", "enchanted", 3)]
    force(HIT)
    armed(sim)
    done = move(sim, move="attack", target="f1")
    assert the(sim).foes[0].conditions == {}
    assert the(sim).foes[1].conditions == {"enchanted": 1}  # Its third turn is to come.
    assert "enchanted" not in the(sim).foes[2].conditions
    sim.state.cooldowns.clear()
    for foe in the(sim).foes:
        foe.hits_left = 1
    why = no(sim, "fight_move", move="attack", stat="intellect", target="f1", skill="siren_song")
    assert "every foe has been hurt" in why


def test_siren_song_reaches_only_a_foe_that_has_lost_no_hp(force: Any) -> None:
    sim = facing("siren_song", foes=(BRUTE, HOUND))
    the(sim).foes[0].hp -= 1
    force(HIT)
    use(sim, "siren_song")
    assert [bool(f.conditions.get("enchanted")) for f in the(sim).foes] == [False, True]


# Frozen Blood -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("bleeds", "held"), [(1, 1), (2, 2), (6, 3)])
def test_frozen_blood_trades_bleeding_for_turns_held(force: Any, bleeds: int, held: int) -> None:
    sim = facing("frozen_blood")
    apply_condition(sim, the(sim).foes[0], "bleeding", bleeds)
    force(HIT)
    done = use(sim, "frozen_blood")
    assert struck(done) == 0 and the(sim).foes[0].conditions == {"held": held}
    for _ in range(held):
        assert hurt(wait(sim)) == 0
    assert the(sim).foes[0].conditions == {}


def test_frozen_blood_needs_a_bleeding_foe_and_never_locks_one(force: Any) -> None:
    sim = facing("frozen_blood", foes=TWO)
    apply_condition(sim, the(sim).foes[0], "bleeding", 1)
    args = {"move": "attack", "stat": "intellect", "skill": "frozen_blood"}
    assert "needs a bleeding foe" in no(sim, "fight_move", **args, target="f2")
    assert sim.state.mana_spent == 0
    force(HIT)
    use(sim, "frozen_blood")
    wait(sim)
    sim.state.cooldowns.clear()
    apply_condition(sim, the(sim).foes[0], "bleeding", 3)
    done = use(sim, "frozen_blood")
    assert "can't be stopped again" in said(done) and the(sim).foes[0].conditions == {"bleeding": 2}


# Break the Cold Blade ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("cold", ["chilled", "held", None])
def test_break_the_cold_blade_weakens_a_cold_foe_for_good(force: Any, cold: str | None) -> None:
    sim = facing("break_the_cold_blade", foes=TWO)
    whole = blow_percent(sim.state, DATA, the(armed(sim)).foes[0])
    if cold:
        apply_condition(sim, the(sim).foes[0], cold, 1)
    force(HIT)
    use(sim, "break_the_cold_blade")
    for _ in range(4):
        wait(sim)
    assert blow_percent(sim.state, DATA, the(armed(sim)).foes[0]) == (whole * 75 // 100 if cold else whole)
    assert mark(sim) == ({"broken weapon": 1} if cold else {})


# Family Ghost -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["frost", None])
def test_family_ghost_takes_an_attack_and_tells(force: Any, kind: str | None) -> None:
    sim = facing("family_ghost", foes=TWO)
    the(sim).foes[1].hits_left = 0
    the(sim).foes[0].affinity = kind
    force(HIT, MISS)
    assert hurt(use(sim, "family_ghost")) == 0
    assert "takes the next attack" in tag(sim)
    sim.state.cooldowns.clear()
    why = no(sim, "fight_move", move="guard", stat="vigor", skill="family_ghost")
    assert "standing beside you already" in why
    done = wait(sim)
    assert hurt(done) == 0 and "The ghost takes" in said(done)
    assert ("weak to" in tag(sim)) is (kind is not None)
    assert mark(sim) == ({} if kind else {"open to your next hit": 1})
    assert hurt(wait(sim)) > 0
    force(HIT)
    assert [struck(attack(sim)) for _ in range(2)] == ([1, 1] if kind else [2, 1])


# Haunt ------------------------------------------------------------------------------------------------------


def test_haunt_costs_a_hit_for_each_turn_without_an_attack(force: Any) -> None:
    sim = facing("haunt", foes=TWO)
    force(HIT)
    done = use(sim, "haunt")
    assert struck(done) == 1 and mark(sim) == {"haunt": 3}  # Attacked, so it made no attack this turn.
    assert struck(wait(sim)) == 0
    done = wait(sim, "guard")
    assert struck(done) == 1 and struck(done, "f2") == 0
    assert struck(wait(sim, "guard")) == 1
    assert mark(sim) == {} and struck(wait(sim, "guard")) == 0


# Fire Dance -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("order", [("attack", "guard"), ("guard", "attack")])
def test_fire_dance_bursts_once_all_three_are_done(force: Any, order: tuple[str, str]) -> None:
    sim = ready("fire_dance", foes=SOFT)
    force(MISS)
    plain = blow_percent(sim.state, DATA, the(armed(sim)).foes[0])
    use(sim, "fire_dance", intent="guard")
    assert blow_percent(sim.state, DATA, the(armed(sim)).foes[0]) == round(plain * 1.2)
    assert "still to do: attack and guard" in tag(sim)
    assert "dancing already" in no(sim, "fight_move", move="flee", stat="agility", skill="fire_dance")
    for kind in (order[0], order[0], order[1]):  # Doing one twice counts once.
        assert the(sim).foes[1].hits_left == 9
        done = move(armed(sim, "guard"), move=kind, **({"target": "f1"} if kind == "attack" else {}))
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [2, 2, 2] and tag(sim) == ""


def test_fire_dance_ends_undone_after_five_turns(force: Any) -> None:
    sim = ready("fire_dance")
    force(HIT)
    use(sim, "fire_dance", intent="guard")
    for left in (4, 3, 2, 1):
        assert f"Fire Dance: {left} turn" in tag(sim)
        wait(sim, "guard")
    assert tag(sim) == ""
    assert sum(struck(attack(sim), f) for f in ("f2", "f3")) == 0


# Voices in the Wind -----------------------------------------------------------------------------------------


def test_voices_in_the_wind_weakens_what_it_foretells(force: Any) -> None:
    sim = facing("voices_in_the_wind")
    whole = blow_percent(sim.state, DATA, the(armed(sim)).foes[0])
    force(HIT)
    use(sim, "voices_in_the_wind")
    for _ in range(2):
        assert blow_percent(sim.state, DATA, the(armed(sim)).foes[0]) == whole * 70 // 100
        wait(sim)
    assert blow_percent(sim.state, DATA, the(armed(sim)).foes[0]) == whole


def test_voices_in_the_wind_tell_what_was_said_once_a_day() -> None:
    sim = awake("voices_in_the_wind")
    args = {"skill": "voices_in_the_wind", "purpose": "use", "stat": "resolve", "challenge_tier": 1}
    assert "talk at the gate" in said(do(sim, "cast", **args, target="talk at the gate"))
    assert "once a day" in no(sim, "cast", **args, target="more")
    today = sim.state.day
    while sim.state.day == today:
        rest(sim)
    do(sim, "cast", **args, target="more")
