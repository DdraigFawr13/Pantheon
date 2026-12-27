"""One way to grow for each of the 27 affinities (MF18.S7e, D-258; docs/specs/affinity-growth.md): each way's
rule in a fight, the offer, what the player says with a move, and what a way asks after a rest. The checks'
outcomes are forced, so the tests pin the rule."""

from typing import Any

import pytest

from pantheon.engine import combat, foe_hp, skill_growth, tools
from pantheon.engine.checks import CheckResult, Outcome
from pantheon.engine.own import ways
from pantheon.engine.preview import offer_trick
from pantheon.engine.state import Foe, GameState, GrownSkill, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import BANNED, as_text
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.growth_cards import offer_line, options
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.test_companion import battle as companion_battle
from tests.engine.test_magic import fight, move, of
from tests.engine.test_own import DATA, awake
from tests.engine.test_skill_growth import ROOM, facing, refused
from tests.test_rules_cards import check_text

TABLE = DATA.skill_growth
assert TABLE is not None
OUT = {"stat": "intellect", "challenge_tier": 1}
OWN = {w.id: w for w in TABLE.rows if w.affinity is not None}
HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
# An attack and, where the test needs one, a block of each affinity.
SPELL = {
    "flame": "cinder_shot", "frost": "rime_dart", "tide": "water_lash", "storm": "spark_bolt",
    "wind": "hard_gust", "stone": "rock_fist", "iron": "tempered_edge", "growth": "thorn_spray",
    "beast": "viper_spit",
    "light": "glare", "shadow": "pinch_of_night", "life": "lifesear", "death": "grave_chill",
    "mind": "dread_word", "song": "cracking_note", "force": "force_bolt", "poison": "poison_dart",
    "sand": "sand_spray",
    "binding": "knotted_spite", "space": "rend", "blood": "blood_lash", "spirit": "y_banish",
    "arcane": "arcane_bolt", "illusion": "false_blade", "conjuring": "falling_anvil",
    "summoning": "bat_swarm",    "time": "slow_motion",
}  # fmt: skip
BLOCK = {
    "storm": "static_skin", "iron": "iron_skin", "stone": "granite_hide", "force": "soften_the_blow",
    "tide": "clear_spring", "frost": "frost_shell",
}  # fmt: skip


class Dice:
    """The outcomes of the next checks, and what each was asked."""

    def __init__(self) -> None:
        self.outcomes: list[Outcome] = [HIT]
        self.asked: list[int] = []

    def __call__(self, *outcomes: Outcome) -> None:
        self.outcomes = list(outcomes)

    def roll(self, rng: Any, request: Any) -> CheckResult:
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        self.asked.append(request.bonus)
        return CheckResult(outcome, False, 0, False, 50, 10, False)


@pytest.fixture
def dice(monkeypatch: pytest.MonkeyPatch) -> Dice:
    made = Dice()
    monkeypatch.setattr(tools, "resolve_check", made.roll)
    return made


def spell(way: str) -> str:
    return SPELL[str(OWN[way].affinity)]


def ready(
    way: str, *others: str, skill: str = "", foes: int = 2, grown: bool = True, hp: int = ROOM
) -> Simulation:
    """A fight for a character whose spell of the affinity has grown its way, or not. The foes all strike."""
    skill = skill or spell(way)
    sim = facing(skill, *others, foes=foes, hp=hp)
    sim.state.stats.update(dict.fromkeys(sim.state.stats, 30))  # A hit is as big whatever was rolled.
    if grown:
        sim.state.skill_growth[skill] = GrownSkill(ways=[way])
    return sim


def foe(sim: Simulation, id_: str = "f1") -> Foe:
    assert sim.state.fight is not None
    return next(f for f in sim.state.fight.foes if f.id == id_)


def all_strike(sim: Simulation, intent: str = "strike", **by_id: str) -> None:
    assert sim.state.fight is not None
    for f in sim.state.fight.foes:
        f.intent = by_id.get(f.id, intent)


def cast(sim: Simulation, skill: str, says: str | None = None, **more: Any) -> dict[str, Any]:
    """Use the skill as what it is, saying this about its way."""
    form = next(s.form for s in DATA.skills if s.id == skill)
    args: dict[str, Any] = {"skill": skill, "move": "guard" if form in skill_growth.BLOCKS else "attack"}
    if args["move"] == "attack":
        args["target"] = "f1"
    if says is not None:
        args["grown"] = {"says": {skill: says}}
    return turn(sim, **{**args, **more})


def turn(sim: Simulation, **args: Any) -> dict[str, Any]:
    """One move by somebody who is a little hurt, so that they last and can still be healed."""
    sim.state.wounds = sim.state.max_hp // 10
    return move(sim, **args)


def plainly(sim: Simulation, **more: Any) -> dict[str, Any]:
    """An attack with the weapon."""
    return turn(sim, **{"move": "attack", "target": "f1", "stat": "vigor", **more})


def lost(done: dict[str, Any], id_: str = "f1", by: str | None = None) -> int:
    """HP lost in this move, by a way of this name, else by all but burning and such."""
    hits = [h for h in of(done["events"], "foe_hit") if h["foe"] == id_]
    return sum(h["damage"] for h in hits if (h.get("tag") == by if by else "source" not in h))


def part(sim: Simulation, percent: int) -> int:
    return skill_growth.part(foe_hp.hit(sim.state, DATA, sim.rolled), percent)


def points(sim: Simulation, id_: str = "f1") -> int:
    """How big this foe's attack is now, in percent."""
    return combat.blow_percent(sim.state, DATA, foe(sim, id_))


def test_eng07_every_affinity_has_one_way_and_every_way_a_rule() -> None:
    assert sorted(str(w.affinity) for w in OWN.values()) == sorted(DATA.affinities.all_named())
    assert set(ways.RULES) == set(OWN)
    for way in OWN.values():
        rule = ways.RULES[way.id]
        assert {*rule.later, *rule.optional} <= set(way.says), way.id


# The rules --------------------------------------------------------------------------------------------------


def test_eng07_burning_ground_burns_the_first_attacker_next_turn(dice: Dice) -> None:
    sim = ready("burning_ground")
    assert not lost(cast(sim, spell("burning_ground")), "f2", "Burning Ground")  # Next turn, not this one.
    all_strike(sim)
    second = cast(sim, spell("burning_ground"), "front")  # Used again: the fire of the first still burns.
    burnt = lost(second, "f1", "Burning Ground") + lost(second, "f2", "Burning Ground")
    assert burnt == part(sim, OWN["burning_ground"].params["percent"])
    all_strike(sim, "guard")
    done = plainly(sim)
    assert not lost(done, "f1", "Burning Ground") + lost(done, "f2", "Burning Ground")  # Nobody attacked.


def test_eng07_fire_behind_the_foes_keeps_them_all_there_for_one_turn(dice: Dice) -> None:
    sim = ready("burning_ground")
    cast(sim, spell("burning_ground"), "behind")
    away = {"reason": "they run", "got_away": True}
    done = apply_tool(sim, "end_fight", away)
    assert not done.accepted and "fire behind the foes" in str(done.reason)
    plainly(sim)
    assert apply_tool(sim, "end_fight", away).accepted


def test_eng07_ice_makes_an_attack_weaker_and_a_block_useless(dice: Dice) -> None:
    skill, seen = spell("leave_ice"), {}
    for grown in (True, False):
        sim = ready("leave_ice", grown=grown)
        cast(sim, skill)
        all_strike(sim)
        first = points(sim)
        cast(sim, skill)
        all_strike(sim)
        again = points(sim)  # Used every turn, it is there every turn.
        all_strike(sim, f1="guard")
        blocked = lost(plainly(sim))
        all_strike(sim)
        seen[grown] = (first, again, blocked, points(sim))
    (first, again, blocked, late), bare = seen[True], seen[False]
    assert (first, again) == (bare[0] * 75 // 100, bare[1] * 75 // 100)
    assert blocked > bare[2] and late == bare[3]  # It melts after its turn.


def test_eng07_a_failed_tide_spell_finds_a_way(dice: Dice) -> None:
    dice(MISS)
    row = OWN["find_a_way"].params
    sim = ready("find_a_way")
    assert lost(cast(sim, spell("find_a_way")), "f2", "Find a Way") == part(sim, row["percent"])
    alone, bare = (ready("find_a_way", foes=1, grown=g) for g in (True, False))
    for s in (alone, bare):
        all_strike(s)
    less = cast(alone, spell("find_a_way"), "slow")["result"]["damage"]
    assert 0 < less < cast(bare, spell("find_a_way"))["result"]["damage"]
    dice(HIT)
    assert not lost(cast(sim, spell("find_a_way")), "f2", "Find a Way")


def test_eng07_lightning_jumps_from_the_tallest_to_the_lowest(dice: Dice) -> None:
    sim = ready("tallest_first", BLOCK["storm"], foes=3)
    foe(sim, "f2").hp, foe(sim, "f3").hp = ROOM // 2, ROOM // 4
    done = cast(sim, spell("tallest_first"))
    assert lost(done, "f3", "Tallest First") == part(sim, OWN["tallest_first"].params["percent"])
    assert not lost(done, "f2", "Tallest First")
    done = cast(sim, spell("tallest_first"), target="f2")  # Not the tallest.
    assert not lost(done, "f3", "Tallest First") and not lost(done, "f1", "Tallest First")
    sim.state.skill_growth[BLOCK["storm"]] = GrownSkill(ways=["tallest_first"])
    all_strike(sim)
    assert lost(cast(sim, BLOCK["storm"]), "f3", "Tallest First")  # The tallest attacks into the block.


def test_eng07_the_wind_takes_you_near_or_away(dice: Dice) -> None:
    sizes = {}
    for word in ("near", "away", None):
        sim = ready("carried_along", grown=word is not None)
        cast(sim, spell("carried_along"), word)
        all_strike(sim)
        sizes[word] = (points(sim), lost(plainly(sim)))
    usual, hit = sizes[None]
    assert sizes["away"] == (usual * 60 // 100, hit)
    assert sizes["near"] == (usual, skill_growth.part(hit, 130))


def test_eng07_stone_gathers_weight_while_it_waits(dice: Dice) -> None:
    sim = ready("gather_weight")
    each = OWN["gather_weight"].params["percent"]
    assert not lost(cast(sim, spell("gather_weight")), by="Gather Weight")
    plainly(sim)
    plainly(sim)
    assert lost(cast(sim, spell("gather_weight")), by="Gather Weight") == part(sim, 2 * each)
    for _ in range(7):
        plainly(sim)
    assert lost(cast(sim, spell("gather_weight")), by="Gather Weight") == part(sim, 5 * each)


def test_eng07_iron_pushed_until_it_breaks(dice: Dice) -> None:
    skill = spell("until_it_breaks")
    whole = lost(cast(ready("until_it_breaks"), skill))
    sim = ready("until_it_breaks")
    dice(COST)
    cast(sim, skill, "break")  # The push didn't help, so it doesn't break.
    dice(HIT)
    assert lost(cast(sim, skill, "break")) == skill_growth.part(whole, 150)
    assert "is broken" in refused(sim, move="attack", target="f1", skill=skill)
    apply_tool(sim, "end_fight", {"reason": "they run"})
    fight(sim, "strike")
    cast(sim, skill)  # Whole again.


def test_eng07_iron_pushed_in_a_block_that_fails_still_stops_half(dice: Dice) -> None:
    skill = BLOCK["iron"]
    taken = {}
    for way in (True, False):
        sim = ready("until_it_breaks", skill=skill, grown=way)
        dice(MISS)
        done = cast(sim, skill, "break" if way else None)
        taken[way] = done["result"]["damage"]
        assert (done["result"]["block_percent"] >= 50) is way
    assert 0 < taken[True] < taken[False]
    sim = ready("until_it_breaks", skill=skill)
    dice(HIT)
    cast(sim, skill, "break")
    sim.state.cooldowns.clear()
    all_strike(sim)
    cast(sim, skill)  # The push wasn't needed.


def healed(done: dict[str, Any]) -> int:
    return sum(e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal")


def test_eng07_growth_bears_fruit_that_lasts_until_a_full_rest(dice: Dice) -> None:
    skill = spell("bear_fruit")
    key, eat = f"{skill}__bear_fruit", {"says": {skill: "eat"}}
    sim = ready("bear_fruit")
    meal = -(-sim.state.max_hp * 4 // 100)
    assert "no fruit" in refused(sim, move="attack", target="f1", grown=eat)
    cast(sim, skill)
    assert "fruit" not in sim.state.skill_notes.get(key, {})
    plainly(sim)
    done = plainly(sim, grown=eat)  # With any move, and the move is made as well.
    assert lost(done) and healed(done) == meal
    assert "no fruit" in refused(sim, move="attack", target="f1", grown=eat)
    for _ in range(6):
        cast(sim, skill)
    apply_tool(sim, "end_fight", {"reason": "they run"})
    assert sim.state.skill_notes[key]["fruit"] == 3
    hurt = sim.state.hp
    assert apply_tool(sim, "cast", {"skill": skill, "purpose": "use", "target": "the fruit", **OUT}).accepted
    assert sim.state.hp == hurt + meal and sim.state.skill_notes[key]["fruit"] == 2
    rest(sim)
    assert not sim.state.skill_notes[key].get("fruit")


def rest(sim: Simulation) -> None:
    sim.state.wounds = 1
    done = apply_tool(sim, "apply_effect", {"kind": "heal", "source": "rest", "reason": "sleep"})
    assert done.accepted, done.reason


def test_eng07_the_first_foe_is_the_prey_until_it_falls(dice: Dice) -> None:
    sim = ready("choose_your_prey")
    skill, name = spell("choose_your_prey"), "Choose Your Prey"
    each = part(sim, OWN["choose_your_prey"].params["percent"])
    assert lost(cast(sim, skill), by=name) == each
    assert not lost(cast(sim, skill, target="f2"), "f2", name)
    foe(sim).hp = 1
    plainly(sim)
    assert lost(cast(sim, skill, target="f2"), "f2", name) == each


def test_eng07_light_shows_one_true_thing(dice: Dice) -> None:
    skill, told = spell("show_me"), {}
    for word in ("next", "weak", "wants"):
        sim = ready("show_me")
        told[word] = cast(sim, skill, word)["result"]["summary"]
        assert bool(of(sim.events, "intents_scouted")) is (word == "next")
    assert "is weak to" in told["weak"] and "make it give up" in told["wants"]
    assert "Show Me" not in cast(ready("show_me", grown=False), skill)["result"]["summary"]


def test_eng07_a_taken_shadow_goes_from_foe_to_foe(dice: Dice) -> None:
    seen = {}
    for grown in (True, False):
        sim, seen[grown] = ready("take_its_shadow", grown=grown), []
        for target in ("f1", "f2"):
            cast(sim, spell("take_its_shadow"), target=target)
            all_strike(sim)
            seen[grown].append((points(sim), points(sim, "f2")))
    (a, b), (c, d) = seen[False]
    assert seen[True] == [(a * 85 // 100, b), (c, d * 85 // 100)]


def test_eng07_a_little_life_goes_to_you_or_to_the_foe(dice: Dice) -> None:
    skill = spell("give_a_little_life")
    healed = {}
    for way in (True, False):
        sim = ready("give_a_little_life", grown=way)
        done = cast(sim, skill)
        healed[way] = sum(e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal")
    assert healed[True] - healed[False] == -(-sim.state.max_hp * 4 // 100)
    talks = []
    for word in ("self", "foe"):
        sim = ready("give_a_little_life")
        cast(sim, skill, word)
        cast(sim, skill, word)  # Once for each foe: it doesn't add up.
        settle(sim)
        talks.append(dice.asked[-1])
    assert talks[1] - talks[0] == 10
    assert "no companion" in refused(
        ready("give_a_little_life"),
        move="attack",
        target="f1",
        skill=skill,
        grown={"says": {skill: "companion"}},
    )


@pytest.mark.parametrize("way", ["give_a_little_life", "bear_fruit"])
def test_eng07_a_companion_gets_one_hit_back_once_a_fight(dice: Dice, way: str) -> None:
    skill, word = spell(way), "companion" if way == "give_a_little_life" else "give"
    sim = companion_battle("blade")
    sim.state.ruleset = "affinity"
    sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    sim.state.skill_growth[skill] = GrownSkill(ways=[way])
    sim.state.skill_notes[f"{skill}__bear_fruit"] = {"fruit": 2}
    assert sim.state.fight is not None and sim.state.fight.ally is not None
    ally, says = sim.state.fight.ally, {"says": {skill: word}}
    for f in sim.state.fight.foes:
        f.hp = f.max_hp = ROOM
    whole = ally.hits_left
    assert "is not hurt" in refused(sim, move="attack", target="f1", skill=skill, grown=says)
    ally = sim.state.fight.ally
    ally.hits_left -= 2
    all_strike(sim, "guard")
    turn(sim, move="attack", target="f1", skill=skill, grown=says)
    assert sim.state.fight.ally.hits_left == whole - 1
    assert "has had one" in refused(sim, move="attack", target="f1", skill=skill, grown=says)


def settle(sim: Simulation, id_: str = "f1") -> None:
    turn(sim, move="settle", target=id_, stat="presence")


def test_eng07_each_fallen_foe_gives_one_dead_hand(dice: Dice) -> None:
    skill = spell("dead_hands")
    sim = ready("dead_hands", foes=3)
    assert "dead hand" not in cast(sim, skill)["result"]["summary"]
    foe(sim, "f3").hp = 1
    all_strike(sim)
    plainly(sim, target="f3")
    all_strike(sim)
    usual = points(sim, "f2")
    cast(sim, skill, "wait")
    cast(sim, skill, "f2")
    all_strike(sim)
    assert points(sim, "f2") == usual // 2  # The Brutes are elites.
    assert "dead hand" not in cast(sim, skill)["result"]["summary"]  # One fell, so there was one hand.
    foe(sim, "f1").threat = foe(sim, "f2").threat = "standard"
    foe(sim).hp = 1
    all_strike(sim)
    plainly(sim)
    cast(sim, skill, target="f2")
    all_strike(sim)
    assert points(sim, "f2") == 0


def test_eng07_a_foe_forgets_how_to_strike_hard_or_to_block(dice: Dice) -> None:
    skill = spell("make_it_forget")
    for seed in range(12):
        sim = ready("make_it_forget")
        sim.rng = type(sim.rng).from_seed(seed)
        cast(sim, skill)
        assert foe(sim).intent != "heavy"
    hits = {}
    for word in ("heavy", "block"):
        sim = ready("make_it_forget", skill="wake_screaming")
        cast(sim, "wake_screaming", word)
        all_strike(sim, f1="guard")
        hits[word] = lost(plainly(sim))
    assert hits["block"] > hits["heavy"]


def test_eng07_song_is_on_the_beat_every_second_turn(dice: Dice) -> None:
    sim, skill, name = ready("on_the_beat"), spell("on_the_beat"), "On the Beat"
    more = part(sim, OWN["on_the_beat"].params["percent"])
    assert not lost(cast(sim, skill), by=name)
    plainly(sim)
    assert lost(cast(sim, skill), by=name) == more
    plainly(sim)
    assert lost(cast(sim, skill), by=name) == more
    assert not lost(cast(sim, skill), by=name)  # A turn too soon: this one starts it again.
    plainly(sim)
    dice(MISS)
    cast(sim, skill)
    dice(HIT)
    plainly(sim)
    assert not lost(cast(sim, skill), by=name)


def test_eng07_force_goes_hard_or_soft(dice: Dice) -> None:
    skill, hits, asked = spell("hard_or_soft"), {}, {}
    for word in ("hard", None, "soft"):
        hits[word] = lost(cast(ready("hard_or_soft"), skill, word))
        asked[word] = dice.asked[-1]
    assert hits["hard"] == skill_growth.part(hits[None], 140) and hits["soft"] == skill_growth.part(
        hits[None], 70
    )
    assert (asked["hard"] - asked[None], asked["soft"] - asked[None]) == (-5, 10)


def test_eng07_a_hard_block_hurts_and_a_soft_one_only_blocks(dice: Dice) -> None:
    skill, sims, done = BLOCK["force"], {}, {}
    for word in ("hard", None, "soft"):
        sims[word] = ready("hard_or_soft", skill=skill)
        done[word] = cast(sims[word], skill, word)
    assert lost(done["hard"], by="Hard or Soft") == part(sims["hard"], 30)
    assert not lost(done[None], by="Hard or Soft") and not lost(done["soft"], by="Hard or Soft")
    assert done["soft"]["result"]["block_percent"] > 0
    of_its_own = [[e for t, e in done[w]["events"] if t == "own_changed"] for w in (None, "soft")]
    assert of_its_own[0] and not of_its_own[1]


def test_eng07_a_sickness_is_hands_legs_or_tongue(dice: Dice) -> None:
    skill, seen = spell("choose_the_sickness"), {}
    for word in ("hands", "legs", "tongue", None):
        sizes, sims = [], [ready("choose_the_sickness", grown=word is not None) for _ in range(2)]
        for sim in sims:
            cast(sim, skill, word)
        all_strike(sims[0])
        sizes.append(points(sims[0]))
        all_strike(sims[0], f1="guard")
        sizes.append(lost(plainly(sims[0])))
        settle(sims[1])
        seen[word] = [*sizes, dice.asked[-1]]
    usual, blocked, talk = seen[None]
    assert seen["hands"] == [usual * 70 // 100, blocked, talk]
    assert seen["legs"][0] == usual and seen["legs"][1] > blocked and seen["legs"][2] == talk
    assert seen["tongue"] == [usual, blocked, talk + 10]


def test_eng07_a_foe_with_weak_legs_cannot_run(dice: Dice) -> None:
    sim = ready("choose_the_sickness")
    cast(sim, spell("choose_the_sickness"), "legs")
    away = {"reason": "it runs", "got_away": True}
    assert "weak legs" in str(apply_tool(sim, "end_fight", away).reason)
    plainly(sim)
    assert apply_tool(sim, "end_fight", away).accepted


def test_eng07_sand_wears_more_away_each_time(dice: Dice) -> None:
    sim, skill = ready("grain_by_grain"), spell("grain_by_grain")
    found = [lost(cast(sim, skill), by="Grain by Grain") for _ in range(8)]
    assert found == [part(sim, p) if p else 0 for p in (0, 10, 20, 30, 40, 50, 50, 50)]


@pytest.mark.parametrize("both", [False, True])
def test_eng07_one_tied_skill_right_after_the_other_is_likelier(dice: Dice, both: bool) -> None:
    skill, other = spell("tie_two_skills"), "cinder_shot"
    sim = ready("tie_two_skills", other)
    sim.state.skill_growth[skill].tied = other
    if both:  # Each tied to the other counts once.
        sim.state.skill_growth[other] = GrownSkill(ways=["tie_two_skills"], tied=skill)
    for used in (skill, other, other, skill):
        cast(sim, used)
    plainly(sim)
    cast(sim, other)
    alone = ready("tie_two_skills", other, grown=False)
    for used in (skill, other, other, skill):
        cast(alone, used)
    plainly(alone)
    cast(alone, other)
    more = [a - b for a, b in zip(dice.asked[:6], dice.asked[6:], strict=True)]
    assert more == [0, 20, 0, 20, 0, 0]


def test_eng07_a_foe_in_your_place_is_hit_by_the_others(dice: Dice) -> None:
    skill = spell("trade_places")
    sim = ready("trade_places", foes=3)
    all_strike(sim)
    done = cast(sim, skill, "trade")
    assert lost(done, by="Trade Places") == 2 * part(sim, 35) and not done["result"]["damage"]
    assert "already" in refused(
        sim, move="attack", target="f1", skill=skill, grown={"says": {skill: "trade"}}
    )
    alone = ready("trade_places", foes=1)
    usual = points(alone)
    cast(alone, skill, "trade")
    all_strike(alone)
    assert points(alone) == usual // 2


def test_eng07_blood_learns_the_kinds_it_beats(dice: Dice) -> None:
    skill = spell("learn_its_blood")
    sim = ready("learn_its_blood", foes=1, hp=1)
    cast(sim, skill)
    assert sim.state.fight is None
    key = f"{skill}__learn_its_blood"
    assert list(sim.state.skill_notes[key]["kinds"].values()) == ["Brute"]
    asked = {}
    for name in ("Brute", "Other"):
        fight(sim, "strike", foes=({"name": name, "tier": 1, "threat": "elite", "person": True},))
        foe(sim).hp = foe(sim).max_hp = ROOM
        cast(sim, skill)
        asked[name] = dice.asked[-1]
        apply_tool(sim, "end_fight", {"reason": "they run"})
    assert asked["Brute"] - asked["Other"] == 10


def test_eng07_a_fourth_kind_of_blood_asks_which_to_forget(dice: Dice) -> None:
    skill = spell("learn_its_blood")
    key = f"{skill}__learn_its_blood"
    known = {k: k.title() for k in ("wolf", "crow", "eel")}
    for choice, kept in (("crow", {"wolf", "eel", "brute"}), ("keep", set(known))):
        sim = ready("learn_its_blood", foes=1, hp=1)
        sim.state.skill_notes[key] = {"kinds": dict(known)}
        cast(sim, skill)
        skill_growth.offer(sim)
        offer = sim.state.growth_offer
        assert offer is not None and offer.ask == "forget" and offer.options == list(known)
        for found in options(sim.state, DATA):
            check_text(found["about"], sim.state)
        assert "Brute" in offer_line(sim.state, DATA)
        skill_growth.choose(sim, choice)
        assert set(sim.state.skill_notes[key]["kinds"]) == kept
        assert not sim.state.skill_notes[key].get("waits") and not sim.state.way_asks
        assert sim.state.growth_offer is None


def test_eng07_a_ghost_scares_its_foe_on_a_later_turn_and_once(dice: Dice) -> None:
    skill = spell("leave_a_ghost")
    says = {"grown": {"says": {skill: "scare"}}}
    sim = ready("leave_a_ghost", foes=1)
    assert "no ghost" in refused(sim, move="attack", target="f1", **says)
    cast(sim, skill)
    taken = []
    for more in ({}, says):
        all_strike(sim)
        dice(MISS)
        taken.append(plainly(sim, **more)["result"]["damage"])
    assert taken[1] in (taken[0] // 2, taken[0] // 2 + 1)
    dice(HIT)
    cast(sim, skill)
    assert "no ghost" in refused(sim, move="attack", target="f1", **says)  # Once a fight for each foe.


def test_eng07_arcane_rewrites_itself_at_each_full_rest(dice: Dice) -> None:
    skill = spell("rewrite_it")
    sim = awake(skill)
    sim.state.skill_clean_uses[skill] = 5
    skill_growth.offer(sim)
    assert sim.state.growth_offer is not None and "rewrite_it" in sim.state.growth_offer.options
    skill_growth.choose(sim, "rewrite_it")
    asked = sim.state.growth_offer
    assert asked is not None and asked.ask == "rewrite" and "half" in asked.options  # At once.
    assert not {*OWN, *(o for o in asked.options if o not in skill_options(asked.options))} & set(
        asked.options
    )
    for found in options(sim.state, DATA):
        check_text(found["about"], sim.state)
    skill_growth.choose(sim, "half")
    assert skill_growth.has(sim.state, DATA_SKILL[skill], "half")
    assert sim.state.skill_growth[skill].ways == ["rewrite_it"]
    rest(sim)
    skill_growth.offer(sim)
    asked = sim.state.growth_offer
    assert asked is not None and asked.ask == "rewrite"
    skill_growth.choose(sim, "spare")
    assert skill_growth.has(sim.state, DATA_SKILL[skill], "spare")
    assert not skill_growth.has(sim.state, DATA_SKILL[skill], "half")
    sim.emit("way_asks", {"skill": skill, "ask": "rewrite"})
    skill_growth.offer(sim)
    skill_growth.choose(sim, "keep")
    assert skill_growth.has(sim.state, DATA_SKILL[skill], "spare")  # It stays as it is.
    assert replay(sim.events, GameState()).skill_growth == sim.state.skill_growth


DATA_SKILL = {s.id: s for s in DATA.skills}


def skill_options(found: list[str]) -> set[str]:
    assert TABLE is not None
    shared = {w.id for w in TABLE.rows if w.affinity is None}
    return {o for o in found if o.partition(":")[0] in shared}


def test_eng07_a_foe_that_thinks_nothing_happened_is_careless(dice: Dice) -> None:
    skill, asked = spell("pretend_it_failed"), []
    for word in (None, "pretend"):
        sim = ready("pretend_it_failed")
        usual = points(sim)
        cast(sim, skill, word)
        all_strike(sim)
        assert points(sim) == (usual * 130 // 100 if word else usual)
        plainly(sim)
        asked.append(dice.asked[-1])
    assert asked[1] - asked[0] == 10


def why_not(sim: Simulation, trick: dict[str, Any]) -> str:
    args = {"move": "trick", "stat": "agility", "target": "f2", "trick": trick}
    with pytest.raises(Rejected) as why:
        offer_trick(sim, {}, args, first=True)
    return str(why.value)


def test_eng07_a_trick_with_the_small_thing_is_likelier(dice: Dice) -> None:
    skill, asked = spell("one_small_thing"), []
    for thing in ("a silver bell", "a brass key"):
        sim = ready("one_small_thing")
        done = cast(sim, skill, thing)
        assert thing in done["result"]["summary"]
        sim.told = ["A thick bell hangs from the beam."]
        trick = {"result": "down", "uses": "carried", "thing": "my bell"}
        if thing != "a silver bell":  # A bell that is not the small one.
            assert "carries no bell" in str(why_not(sim, trick))
            trick = {**trick, "uses": "told", "seen": "a thick bell hangs from the beam"}
        args = {"move": "trick", "stat": "agility", "target": "f2", "trick": trick}
        all_strike(sim)
        move(sim, **offer_trick(sim, {}, args, first=True))
        asked.append(dice.asked[-1])
    assert asked[0] - asked[1] == 15
    long = {"says": {skill: "a very long " + "rope " * 20}}
    assert "letters at most" in refused(
        ready("one_small_thing"), move="attack", target="f1", skill=skill, grown=long
    )


def test_eng07_what_stays_bites_or_gets_in_the_way(dice: Dice) -> None:
    skill, name, row = spell("ask_it_to_stay"), "Ask It to Stay", OWN["ask_it_to_stay"].params

    def says(word: str) -> dict[str, Any]:
        return {"grown": {"says": {skill: word}}}

    sim = ready("ask_it_to_stay")
    assert "nothing has stayed" in refused(sim, move="attack", target="f1", **says("bite"))
    foe(sim, "f2").hp = ROOM // 2
    assert not lost(cast(sim, skill), "f2", name)
    assert lost(plainly(sim), "f2", name) == part(sim, row["percent"])  # With no word it bites the lowest.
    assert not lost(plainly(sim), "f2", name)  # It has gone.
    cast(sim, skill)
    done = plainly(sim, **says("bite f1"))
    assert lost(done, "f1", name) == part(sim, row["percent"]) and not lost(done, "f2", name)
    taken = []
    for word in ("bite", "hinder"):
        sim = ready("ask_it_to_stay", foes=1)
        cast(sim, skill)
        all_strike(sim)
        dice(MISS)
        taken.append(plainly(sim, **says(word))["result"]["damage"])
        dice(HIT)
    assert 0 < taken[1] < taken[0]


def test_eng07_already_done_leaves_the_move_once_a_day(dice: Dice) -> None:
    skill = spell("already_done")
    sim = ready("already_done")
    assert sim.state.fight is not None
    turn = sim.state.fight.exchange
    whole = lost(cast(ready("already_done"), skill))
    done = cast(sim, skill, "already")
    assert lost(done) == skill_growth.part(whole, 30)
    assert sim.state.fight.exchange == turn and not of(done["events"], "exchange_ended")
    plainly(sim)
    assert sim.state.fight.exchange == turn + 1
    assert "today already" in refused(
        sim, move="attack", target="f1", skill=skill, grown={"says": {skill: "already"}}
    )
    sim.state.minutes += 1440
    cast(sim, skill, "already")
    assert sim.state.fight.exchange == turn + 1


def test_eng07_a_second_move_with_nobody_left_ends_the_fight(dice: Dice) -> None:
    skill = spell("already_done")
    sim = ready("already_done", foes=1, hp=1)
    cast(sim, skill, "already")
    assert sim.state.fight is None


def test_eng07_a_way_does_nothing_when_its_skill_fails(dice: Dice) -> None:
    """Find a Way alone is for a failure."""
    dice(MISS)
    for way in OWN:
        if way == "find_a_way":
            continue
        sim, bare = ready(way), ready(way, grown=False)
        a, b = cast(sim, spell(way)), cast(bare, spell(way))
        kinds = [
            [
                (t, p.get("foe"), p.get("damage"), p.get("amount"))
                for t, p in d["events"]
                if t != "own_changed"
            ]
            for d in (a, b)
        ]
        assert kinds[0] == kinds[1], way


# What is said -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("says", "why"),
    [
        ({"cinder_shot": "sideways"}, "takes: front, behind"),
        ({"cinder_shot": "front behind"}, "takes one of"),
        ({"rime_dart": "front"}, "grown its affinity's own way"),
        ({"nothing": "front"}, "grown its affinity's own way"),
        ({"cinder_shot": ""}, "takes"),
    ],
)
def test_eng07_a_word_that_does_not_fit_is_refused(dice: Dice, says: dict[str, str], why: str) -> None:
    sim = ready("burning_ground", "rime_dart")
    assert why in refused(sim, move="attack", target="f1", skill="cinder_shot", grown={"says": says})


def test_eng07_a_word_goes_with_the_move_that_uses_its_skill(dice: Dice) -> None:
    sim = ready("burning_ground")
    says = {"says": {"cinder_shot": "front"}}
    assert "goes with a move that uses" in refused(sim, move="attack", target="f1", grown=says)


# The offer --------------------------------------------------------------------------------------------------


def offered(
    skill: str, uses: int = 5, *had: str, values: dict[str, int] | None = None, seed: int = 1
) -> list[str]:
    sim = awake(skill, *([] if skill == "cinder_shot" else ["cinder_shot"]))  # One to tie it to.
    sim.rng = type(sim.rng).from_seed(seed)
    for name, value in (values or {}).items():
        sim.state.affinities[name], sim.state.affinity_values[name] = 1, value
    sim.state.skill_clean_uses[skill] = uses
    if had:
        sim.state.skill_growth[skill] = GrownSkill(ways=list(had))
    skill_growth.offer(sim)
    return sim.state.growth_offer.options if sim.state.growth_offer is not None else []


@pytest.mark.parametrize("way", list(OWN))
def test_eng07_the_first_growth_offers_the_affinitys_own_way_until_it_is_had(way: str) -> None:
    found = offered(spell(way))
    assert len({o.partition(":")[0] for o in found}) == 3
    assert [o for o in found if o.partition(":")[0] in OWN and o.partition(":")[0] == way]
    assert not {o.partition(":")[0] for o in found} & (set(OWN) - {way})
    again = offered(spell(way), 15, "half")
    assert way in {o.partition(":")[0] for o in again}
    assert not {o.partition(":")[0] for o in offered(spell(way), 15, way)} & set(OWN)


def test_eng07_a_joined_skill_gets_the_way_of_the_stronger_affinity() -> None:
    skill = next(
        s
        for s in DATA.skills_on(True)
        if len(s.affinities) == 2 and s.pool and s.form == "bolt" and not s.needs
    )
    one, two = (next(w.id for w in OWN.values() if w.affinity == a) for a in skill.affinities)
    strong = {skill.affinities[0]: 60, skill.affinities[1]: 40}

    def own_of(**more: Any) -> set[str]:
        return {o.partition(":")[0] for o in offered(skill.id, **more)} & set(OWN)

    assert own_of(values=strong) == {one}
    assert own_of(values=dict(zip(strong, (40, 60), strict=True))) == {two}
    even = {next(iter(own_of(values=dict.fromkeys(strong, 50), seed=n))) for n in range(1, 12)}
    assert even == {one, two}


def test_eng07_a_tie_is_offered_with_each_skill_it_can_be_tied_to() -> None:
    skill = spell("tie_two_skills")
    sim = awake(skill, "cinder_shot")
    sim.state.skill_clean_uses[skill] = 5
    skill_growth.offer(sim)
    assert sim.state.growth_offer is not None
    assert "tie_two_skills:cinder_shot" in sim.state.growth_offer.options
    for found in options(sim.state, DATA):
        check_text(found["about"], sim.state)
    skill_growth.choose(sim, "tie_two_skills:cinder_shot")
    assert sim.state.skill_growth[skill].tied == "cinder_shot"
    assert replay(sim.events, GameState()).skill_growth == sim.state.skill_growth


def test_eng07_none_of_them_is_there_on_the_class_rules() -> None:
    sim = ready("burning_ground")
    assert ways.running(sim.state, DATA)
    sim.state.affinity_values.clear()
    sim.state.ruleset = "classes"  # type: ignore[assignment]
    assert not ways.running(sim.state, DATA)


# The cards and the narrator's sheet -------------------------------------------------------------------------


def well_said(text: str) -> bool:
    return BANNED.search(text) is None and "{" not in text and "__" not in text


@pytest.mark.parametrize("way", list(OWN))
def test_eng07_the_cards_and_the_sheet_say_what_a_way_does(way: str, dice: Dice) -> None:
    """The skill's card, each word's fight card, the Ledger and what the narrator is told."""
    skill = spell(way)
    sim = ready(way, "cinder_shot" if way == "tie_two_skills" else "rime_dart")
    if way == "tie_two_skills":
        sim.state.skill_growth[skill].tied = "cinder_shot"
    made = skill_card(sim.state, DATA, skill)
    assert made is not None
    assert any(OWN[way].name in line and well_said(line) for line in made["does"])
    cast(
        sim, skill, "a rope" if way == "one_small_thing" else None
    )  # What it leaves stands on the cards too.
    all_strike(sim)
    told = skill_growth.told(sim.state, DATA)[skill]
    later = told.get("any_move", {})
    for word in [None, *told.get("says", {}), *later]:
        if word and word.startswith("<"):
            word = "a rope"
        check = {"move": "attack", "target": "f1", "skill": skill, "stat": "intellect"}
        if word:
            check["grown"] = {"says": {skill: word}}  # type: ignore[assignment]
        found = fight_card(sim.state, sim.rules, check)
        if found is None:  # Its own rule asks for a choice as well.
            continue
        said = as_text(found)
        assert well_said(said), said
        if word:
            assert OWN[way].name in said, (way, word, said)
    for line in ledger_lines(sim.events, DATA):
        assert "__" not in line
    apply_tool(sim, "end_fight", {"reason": "they run"})
    outside = skill_growth.told(sim.state, DATA)[skill]["outside_fights"]
    assert OWN[way].outside[:20] in outside
