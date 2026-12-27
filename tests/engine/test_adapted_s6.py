"""MF7.S6 (D-216, docs/specs/pathfinder.md): the first ten joined skills of the second batch, each played for
each result."""

import re
from typing import Any

import pytest

from pantheon.engine import own, own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.effects import facts
from pantheon.engine.magic import CLEAN, apply_condition, guarding
from pantheon.engine.rng import RngStreams
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import cards, skill_cards
from pantheon.world import adapted
from tests.engine.own.test_joined_skills import healed, marks, share, wound
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody
from tests.world.test_data import WORLD

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
THREE = (*TWO, {**HOUND, "threat": "elite"})
MINE = next(f for f in adapted.read(WORLD / "data" / "adapted") if f.slice == "s6")
ONE = DATA.combat.hit_hp_at(1)  # HP in one hit, with `even_hits`.
SKILLS = {s.id: s for s in DATA.skills if s.id in {row["id"] for row in MINE.skills}}
FORMS = {"ward": "guard", "move": "flee", "bolt": "attack"}


@pytest.fixture
def luck(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Fix what the `world` stream rolls: luck(1) makes every blow that may miss do so."""
    real = RngStreams.roll

    def setter(n: int) -> None:
        def roll(rng: RngStreams, stream: str, sides: int) -> int:
            return min(n, sides) if stream == "world" else real(rng, stream, sides)

        monkeypatch.setattr(RngStreams, "roll", roll)

    return setter


def use(sim: Simulation, skill: str, target: str = "f1", intent: str = "strike") -> dict[str, Any]:
    form = str(SKILLS[skill].form)
    aim = {} if form == "ward" else {"target": target}
    return move(armed(sim, intent), move=FORMS[form], skill=skill, **aim)


def said(done: dict[str, Any]) -> str:
    return str(done["result"]["summary"])


def hurt(done: dict[str, Any]) -> int:
    return sum(e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "damage")


def lit(sim: Simulation, foe: int, turns: int = 2) -> None:
    apply_condition(sim, the(sim).foes[foe], "burning", turns)


# All ten ----------------------------------------------------------------------------------------------------


def test_each_joins_a_pair_that_had_none() -> None:
    assert len(SKILLS) == 10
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
    mine = [s for s in list(sim.state.skills) if s not in basics]
    for held in mine:
        del sim.state.skills[held]
    sim.emit("skill_gained", {"skill": one, "rank": 1, "rarity": "common"})
    assert row not in own_paths.joinable(sim.state, DATA)
    sim.emit("skill_gained", {"skill": two, "rank": 1, "rarity": "common"})
    assert row in own_paths.joinable(sim.state, DATA)
    sim.state.skill_offers.clear()
    seen: set[str] = set()
    for _ in range(12):  # Three an offer, at random among those the two sides open.
        begun = len(sim.events)
        rest(sim)
        seen |= {i for t, p in sim.events[begun:] if t == "skill_offered" for i in p["options"]}
        sim.state.skill_offers.clear()
    assert skill in seen


@pytest.mark.parametrize("outcome", list(Outcome))
@pytest.mark.parametrize("skill", SKILLS)
def test_each_plays_on_every_result(force: Any, skill: str, outcome: Outcome) -> None:
    force(outcome)
    sim = facing(skill, foes=THREE)
    done = use(sim, skill)
    assert said(done) and sim.state.cooldowns[skill] > 0 and sim.state.mana_spent >= 0
    if SKILLS[skill].form == "bolt" and outcome not in CLEAN:  # Its rule needs a clean hit.
        assert not marks(done) and not any(f.own for f in the(sim).foes)
        assert "tornado" not in the(sim).own


@pytest.mark.parametrize("skill", ["scalding_steam", "shared_life", "black_fire"])
def test_three_do_no_hit_of_their_own(force: Any, skill: str) -> None:
    sim = facing(skill, foes=THREE)
    force(Outcome.TRIUMPH)
    done = use(sim, skill)
    assert all(h["source"] == "burning" for h in of(done["events"], "foe_hit"))


@pytest.mark.parametrize("skill", SKILLS)
def test_each_card_reads_plainly_and_matches_the_engine(force: Any, skill: str) -> None:
    """What the card says each result does to the foe chosen and the others, played on foes that attack."""
    made = skill_cards.skill_card(somebody(), DATA, skill)
    assert made is not None
    check_text(made, somebody())
    if SKILLS[skill].form != "bolt":
        return
    words = cards.as_text(made)
    first = re.search(r"The foe you choose loses (\d+) HP\.", words)
    base, others = int(first[1]) / ONE if first else 0, f"One other foe loses {ONE} HP." in words
    for outcome, plus, cost in (
        (HIT, 0, 0),
        (Outcome.TRIUMPH, 1, 0),
        (Outcome.SUCCESS_AT_COST, 0, 1),
        (MISS, 0, 0),
    ):
        force(outcome)
        sim = facing(skill, foes=THREE)
        done = [h for h in of(use(sim, skill)["events"], "foe_hit") if h.get("source") != "burning"]
        on = sum(h["hits"] for h in done if h["foe"] == "f1")
        assert on == ((base + plus if outcome in CLEAN else cost) if base else 0), outcome
        assert sum(h["hits"] for h in done if h["foe"] != "f1") == int(others and outcome in CLEAN), outcome


def test_peace_to_the_dead_is_blocked_whole_but_for_a_triumph(force: Any) -> None:
    for outcome, hits in ((HIT, 0), (Outcome.TRIUMPH, 3)):
        sim = facing("peace_to_the_dead", foes=(BRUTE, HOUND, HOUND))
        the(sim).foes[1].hits_left = 0
        the(sim).foes[2].hits_left = 0
        force(outcome)
        assert (struck(use(sim, "peace_to_the_dead", intent="guard")) > 0) == (hits > 0)


# Blizzard ---------------------------------------------------------------------------------------------------


def test_blizzard_makes_foes_miss_and_holds_them(force: Any, luck: Any) -> None:
    sim = facing("blizzard", foes=TWO)
    force(MISS)
    luck(1)
    done = use(sim, "blizzard")
    assert hurt(done) == 0 and len(of(done["events"], "blow_strayed")) == 2
    assert "misses in the blizzard" in said(done)
    assert marks(done) == [("f1", "held", 1), ("f2", "held", 1)]
    assert [blow_percent(sim.state, DATA, f) for f in the(armed(sim)).foes] == [0, 0]
    done = move(armed(sim), move="guard")  # The whole of the next turn, and not the one after.
    assert hurt(done) == 0 and blow_percent(sim.state, DATA, the(armed(sim)).foes[0]) > 0


def test_blizzard_may_miss_nobody_and_ends_after_three_turns(force: Any, luck: Any) -> None:
    sim = facing("blizzard")
    force(MISS)
    luck(2)  # A foe misses 1 time in 2.
    done = use(sim, "blizzard")
    assert hurt(done) > 0 and not marks(done)
    check = own.Check("attack", None, "f1", None)
    for left in (2, 1):
        assert own.check_bonuses(sim.state, DATA, check) == [("Blizzard", -15)]
        assert own.check_bonuses(sim.state, DATA, own.Check("guard", None, None, None)) == []
        assert f"Blizzard: {left} turn{'s' if left > 1 else ''}" in own.chips(sim.state, DATA)
        move(armed(sim), move="guard")
    assert own.check_bonuses(sim.state, DATA, check) == []
    luck(1)
    assert hurt(move(armed(sim), move="guard")) > 0


# Scalding Steam ---------------------------------------------------------------------------------------------


def test_scalding_steam_turns_fire_into_hits(force: Any) -> None:
    sim = facing("scalding_steam", foes=THREE)
    for foe in the(sim).foes:
        foe.hits_left = 9
    lit(sim, 0)
    lit(sim, 2)
    force(HIT)
    done = use(sim, "scalding_steam", "f2")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [2, 0, 2]
    assert [f.conditions for f in the(sim).foes] == [{}, {"blinded": 1}, {}]


def test_scalding_steam_can_win_the_fight(force: Any) -> None:
    sim = facing("scalding_steam", hits=2)
    lit(sim, 0)
    force(HIT)
    done = use(sim, "scalding_steam")
    assert of(done["events"], "fight_ended")[0]["result"] == "victory"


# Shared Life ------------------------------------------------------------------------------------------------


def test_shared_life_costs_the_foe_a_hit_each_turn_you_heal(force: Any) -> None:
    sim = facing("shared_life", "lifesear", foes=TWO)
    wound(sim, 50)
    force(HIT)
    done = use(sim, "shared_life")
    assert struck(done) == 0 and own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"shared life": 2}
    done = move(armed(sim), move="guard")
    assert struck(done) == 0  # No healing, no hit.
    sim.emit("effect_applied", {"kind": "heal", "amount": 1, "source": "item", "reason": "a draught"})
    sim.emit("effect_applied", {"kind": "heal", "amount": 1, "source": "item", "reason": "a draught"})
    done = move(armed(sim), move="guard")
    assert struck(done) == 1 and struck(done, "f2") == 0
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {}
    sim.emit("effect_applied", {"kind": "heal", "amount": 1, "source": "item", "reason": "a draught"})
    assert struck(move(armed(sim), move="guard")) == 0


def test_shared_life_counts_a_heal_in_the_first_of_two_moves(force: Any) -> None:
    sim = facing("shared_life", "carry_a_voice")
    wound(sim, 50)
    force(HIT)
    use(sim, "shared_life")
    sim.emit("effect_applied", {"kind": "heal", "amount": 1, "source": "item", "reason": "a draught"})
    use(sim, "carry_a_voice")
    sim.events.clear()  # A saved game keeps no events between two calls.
    assert struck(move(armed(sim), move="guard")) == 1


def test_shared_life_ties_one_foe_at_a_time(force: Any) -> None:
    sim = facing("shared_life", foes=TWO)
    force(HIT)
    use(sim, "shared_life")
    sim.state.cooldowns.clear()
    use(sim, "shared_life", "f2")
    assert [bool(own.foe_marks(sim.state, DATA, f)) for f in the(sim).foes] == [False, True]


# Carry a Voice ----------------------------------------------------------------------------------------------


def test_carry_a_voice_turns_a_foe_round_before_your_move(force: Any) -> None:
    sim = facing("carry_a_voice", foes=TWO)
    force(MISS)
    done = use(sim, "carry_a_voice", intent="guard")
    foe = the(sim).foes[0]
    assert foe.conditions == {"turned": 1} and the(sim).exchange == 1
    assert not guarding(DATA, foe) and guarding(DATA, the(sim).foes[1])
    assert "turned round" in said(done)
    assert "already on your second move" in no(
        sim, "fight_move", move="flee", stat="agility", skill="carry_a_voice", target="f2"
    )
    armed(sim)
    assert blow_percent(sim.state, DATA, foe) == 0
    move(sim, move="attack", target="f2")
    assert the(sim).foes[0].conditions == {}


def test_carry_a_voice_needs_a_foe() -> None:
    sim = facing("carry_a_voice")
    why = no(sim, "fight_move", move="flee", stat="agility", skill="carry_a_voice")
    assert "needs a target" in why


def test_carry_a_voice_reaches_someone_met_once_a_day() -> None:
    sim = awake("carry_a_voice")
    npc = {"name": "Oda Finch", "role": "smith", "tier": 1, "disposition": "friendly", "location": "here"}
    if not any(n.name == "Oda Finch" for n in sim.state.npcs):
        do(sim, "introduce_npc", **npc)
    args = {"skill": "carry_a_voice", "purpose": "use", "stat": "presence", "challenge_tier": 1}
    assert "not someone the character has met" in no(sim, "cast", **args, target="A Stranger")
    done = do(sim, "cast", **args, target="oda finch")
    assert "Oda Finch" in said(done) and "check_resolved" not in [t for t, _ in done["events"]]
    assert "once a day" in no(sim, "cast", **args, target="Oda Finch")
    today = sim.state.day
    while sim.state.day == today:
        rest(sim)
    do(sim, "cast", **args, target="Oda Finch")


# Peace to the Dead ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("fallen", "hits"), [(0, 1), (1, 2), (2, 3), (3, 3)])
def test_peace_to_the_dead_grows_with_the_fallen(force: Any, fallen: int, hits: int) -> None:
    sim = facing("peace_to_the_dead", foes=(BRUTE, HOUND, HOUND, HOUND))
    for foe in the(sim).foes[1 : fallen + 1]:
        foe.hits_left = 0
    force(HIT)
    assert struck(use(sim, "peace_to_the_dead")) == hits


def test_peace_to_the_dead_counts_none_that_gave_in(force: Any) -> None:
    sim = facing("peace_to_the_dead", foes=TWO)
    the(sim).foes[1].hits_left, the(sim).foes[1].settled = 0, True
    force(HIT)
    assert struck(use(sim, "peace_to_the_dead")) == 1


@pytest.mark.parametrize(("kind", "hits"), [("death", 2), ("spirit", 2), ("storm", 1)])
def test_peace_to_the_dead_takes_one_more_from_the_dead(force: Any, kind: str, hits: int) -> None:
    sim = facing("peace_to_the_dead")
    the(sim).foes[0].affinity = kind
    force(HIT)
    assert struck(use(sim, "peace_to_the_dead")) == hits


# Wake the Stone ---------------------------------------------------------------------------------------------


def test_wake_the_stone_takes_the_next_attack_that_gets_through(force: Any) -> None:
    sim = facing("wake_the_stone")
    force(HIT, MISS)
    assert hurt(use(sim, "wake_the_stone")) == 0 and the(sim).body is not None  # The block stops it all.
    assert hurt(move(armed(sim), move="guard")) == 0 and the(sim).body is None
    assert hurt(move(armed(sim), move="guard")) > 0
    sim.state.cooldowns.clear()
    assert "once a fight" in no(sim, "fight_move", move="guard", stat="vigor", skill="wake_the_stone")


@pytest.mark.parametrize("stands", [True, False])
def test_wake_the_stone_heals_if_it_stands_at_the_end(force: Any, stands: bool) -> None:
    sim = facing("wake_the_stone")
    wound(sim, 50)
    force(HIT)
    use(sim, "wake_the_stone", intent="guard")
    if not stands:
        the(sim).body = None
    the(sim).foes[0].hits_left = 1
    worth = share(sim, 10)  # Before the level the win may bring.
    done = attack(sim)
    assert sim.state.fight is None and healed(done) == (worth if stands else 0)


def test_a_statue_answers() -> None:
    sim = awake("wake_the_stone")
    args = {"skill": "wake_the_stone", "purpose": "use", "stat": "resolve", "challenge_tier": 1}
    assert "who passed here" in said(do(sim, "cast", **args, target="who passed here"))
    assert sim.state.mana_spent == 16


# Tornado ----------------------------------------------------------------------------------------------------


def test_tornado_lifts_everyone(force: Any) -> None:
    sim = facing("tornado", foes=THREE)
    force(HIT)
    done = use(sim, "tornado")
    assert [p["foe"] for p in of(done["events"], "foe_hit")] == ["f1", "f2"]  # An attack's usual hits.
    assert hurt(done) == 0 and said(done).count("is up in the air.") == 3
    assert "is up in the air and cannot strike" in said(done)
    armed(sim, "guard")
    assert not any(guarding(DATA, f) for f in the(sim).foes)
    assert all(f.conditions == {"prone": 1, "sundered": 1} for f in the(sim).foes)
    assert any("can't guard" in t for t in own.chips(sim.state, DATA))
    assert "can't guard this turn" in no(sim, "fight_move", move="guard", stat="vigor")
    move(sim, move="attack", target="f1")
    assert all(guarding(DATA, f) for f in the(armed(sim, "guard")).foes)
    move(sim, move="guard")


# Pillar of Fire ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "intent", "hits"),
    [(None, "strike", 2), (None, "guard", 2), ("flame", "guard", 2), ("frost", "strike", 3)],
)
def test_pillar_of_fire_does_two_whatever_stands_in_its_way(
    force: Any, kind: str | None, intent: str, hits: int
) -> None:
    sim = facing("pillar_of_fire")
    the(sim).foes[0].affinity = kind
    force(HIT)
    assert struck(use(sim, "pillar_of_fire", intent=intent)) == hits


# Hidden Order -----------------------------------------------------------------------------------------------


def test_hidden_order_turns_the_next_attack_on_another_foe(force: Any) -> None:
    sim = facing("hidden_order", foes=THREE)
    force(HIT, MISS)
    done = use(sim, "hidden_order", intent="guard")
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"hidden order": 1}
    armed(sim, "guard")
    the(sim).foes[0].intent = "strike"
    done = move(sim, move="guard")
    assert hurt(done) == 0 and [struck(done, f) for f in ("f1", "f2", "f3")] == [0, 1, 0]
    assert "obeys the order" in said(done) and own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {}
    done = move(armed(sim), move="guard")
    assert hurt(done) > 0 and struck(done, "f2") == 0


def test_hidden_order_turns_a_lone_foe_on_itself_and_waits(force: Any) -> None:
    sim = facing("hidden_order")
    force(HIT)
    use(sim, "hidden_order")
    assert struck(move(armed(sim, "guard"), move="guard")) == 0  # It attacks nobody, so the order waits.
    assert struck(move(armed(sim), move="guard")) == 1


def test_an_order_waits_for_a_word() -> None:
    sim = awake("hidden_order")
    args = {"skill": "hidden_order", "purpose": "use", "stat": "presence", "challenge_tier": 1}
    do(sim, "cast", **args, target="the guard yawns when he hears 'candle'")
    assert sim.state.skill_notes["hidden_order"]["order"].startswith("the guard yawns")


# Black Fire -------------------------------------------------------------------------------------------------


def test_black_fire_burns_and_blinds(force: Any, luck: Any) -> None:
    sim = facing("black_fire")
    force(HIT, MISS)
    luck(1)
    assert struck(use(sim, "black_fire")) == 1
    for left in (2, 1):
        assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"black fire": left}
        done = move(armed(sim), move="guard")
        assert struck(done) == 1 and hurt(done) == 0 and "black fire" in said(done)
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {}
    done = move(armed(sim), move="guard")
    assert struck(done) == 0 and hurt(done) > 0
    lit(sim, 0)  # A plain fire gives light.
    assert hurt(move(armed(sim), move="guard")) > 0


def test_black_fire_lets_half_through_and_needs_dry_ground(force: Any, luck: Any) -> None:
    sim = facing("black_fire")
    force(HIT, MISS)
    luck(2)
    use(sim, "black_fire")
    assert hurt(move(armed(sim), move="guard")) > 0
    wet = facing("black_fire", "soak_the_ground")
    force(HIT)
    move(armed(wet), move="guard", skill="soak_the_ground")
    assert facts(DATA, the(wet).foes[0], the(wet)).ground == "wet"
    use(wet, "black_fire")
    assert own.foe_marks(wet.state, DATA, the(wet).foes[0]) == {}
