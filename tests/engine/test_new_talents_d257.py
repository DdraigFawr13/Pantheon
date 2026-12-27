"""The 18 new Talents and what each of their two ways to grow does (MF18.S3c, D-257, `specs/new-talents.md`).
Each way is tried with it and, where the same turn shows it, without."""

from typing import Any

import pytest

from pantheon.engine import companion, foe_hp, new_talents, talent_growth, talents
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import TWICE
from pantheon.engine.talents_held import of_id, one
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_preview, check_terms
from pantheon.engine.traits import skill_cost
from pantheon.world.schemas import S3C_KINDS as _KINDS
from tests.engine.test_adapted_s11 import mixed, only
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of
from tests.engine.test_talent_moves_d197 import _skill, hurt, no_roll, refused
from tests.engine.test_talent_ways_d257 import (
    BOLT,
    ELITE,
    FROST,
    HIT,
    MISS,
    PACK,
    TALENT,
    aided,
    blows,
    burn,
    ended,
    grown,
    marks,
    now,
    rested,
    spent,
    tough,
)

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).
__all__ = ["force"]

WARD = _skill("frost", "ward")
AIM = {"move": "attack", "target": "f1"}
CAST = {**AIM, "skill": BOLT}
TOP = {**CAST, **TALENT}
TONIC = next(i.id for i in DATA.items if i.kind == "consumable" and i.heal_percent)


def price(sim: Simulation, skill: str = BOLT) -> int:
    return skill_cost(sim.state, DATA, next(s for s in DATA.skills if s.id == skill))


def drained(sim: Simulation, left: int) -> None:
    """The mana that is left, whatever was spent before."""
    sim.state.mana_spent = sim.state.max_mana - left


def won(sim: Simulation) -> Simulation:
    """The fight is won with one blow of a companion's, so that no Talent is called on."""
    for foe in now(sim).foes:
        foe.hp = 1
    while sim.state.fight is not None:
        target = next(f.id for f in now(sim).standing)
        move(sim, move="attack", target=target)
    return sim


def waits(sim: Simulation, skill: str = BOLT, turns: int = 2) -> None:
    sim.state.cooldowns[skill] = turns


# Pay Double and All My Mana ---------------------------------------------------------------------------------


def test_d257_pay_double_rolls_twice_for_twice_the_price(force: Any) -> None:
    sim = tough(fight(grown("pay_double", 0, BOLT, WARD), "guard", "guard"))
    cost = price(sim)
    assert check_terms(sim.state, DATA, {"stat": "intellect", **TOP}).second == (TWICE, "Mine")
    force(MISS, HIT)
    done = move(sim, **TOP)
    assert done["result"]["outcome"] == "success" and spent(done) == 2 * cost
    assert "spent for this fight" in refused(sim, **TOP)


def test_d257_pay_double_is_not_wasted(force: Any) -> None:
    sim = tough(fight(grown("pay_double", 0, BOLT, WARD), "guard", "guard"))
    assert "goes with a skill" in refused(sim, **AIM, **TALENT)
    assert "goes with attack" in refused(sim, move="guard", skill=WARD, **TALENT)
    sim.emit("talent_marked", {"set": {"next_roll": 5}})
    assert "made already" in refused(sim, **TOP)


def test_d257_pay_double_grown(force: Any) -> None:
    sim = tough(fight(grown("pay_double", 1, WARD), "strike", "strike"))
    force(MISS, HIT)
    assert move(sim, move="guard", skill=WARD, **TALENT)["result"]["outcome"] == "success"
    for way, outcomes, back in ((0, (HIT, HIT), 0), (2, (HIT, HIT), 1), (2, (HIT, MISS), 0)):
        sim = tough(fight(grown("pay_double", way, BOLT), "guard", "guard"))
        cost = price(sim)
        force(*outcomes)
        done = move(sim, **TOP)
        assert sum(p["amount"] for p in of(done["events"], "skill_refunded")) == back * cost


def test_d257_all_my_mana_never_rolls_and_takes_it_all(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = tough(fight(grown("all_my_mana", 0, BOLT), "guard", "guard"))
    no_roll(monkeypatch)
    left = sim.state.mana
    assert check_terms(sim.state, DATA, {"stat": "intellect", **TOP}).sure
    done = move(sim, **TOP)
    assert done["result"]["outcome"] == "success" and spent(done) == left and not sim.state.mana


def test_d257_all_my_mana_needs_half_or_a_quarter() -> None:
    for way, least in ((0, 50), (1, 25)):
        sim = tough(fight(grown("all_my_mana", way, BOLT), "guard", "guard"))
        drained(sim, sim.state.max_mana * least // 100 - 1)
        assert "mana left" in refused(sim, **TOP)
        drained(sim, -(-sim.state.max_mana * least // 100))
        assert move(sim, **TOP)["result"]["outcome"] == "success"


def test_d257_all_my_mana_with_a_skill_that_waits() -> None:
    for way in (0, 2):
        sim = tough(fight(grown("all_my_mana", way, BOLT), "guard", "guard"))
        waits(sim)
        if way:
            assert move(sim, **TOP)["result"]["outcome"] == "success"
        else:
            assert "cooling down" in refused(sim, **TOP)


# Keep Guarding, Skip the Wait -------------------------------------------------------------------------------


def _kept(way: int, force: Any, ally: bool = False) -> tuple[Simulation, dict[str, Any], int]:
    sim = tough(fight(grown("keep_guarding", way, WARD), "strike", "strike"))
    cost = price(sim, WARD)
    if ally:
        aided(sim, act="cover", roll=1)
    force(HIT)
    move(sim, move="guard", skill=WARD)
    for foe in now(sim).foes:
        foe.intent = "strike"
    if (tam := now(sim).ally) is not None:
        tam.act = "cover"
    force(MISS)
    return sim, move(sim, **AIM, **TALENT), cost


def test_d257_a_guard_kept_up_for_a_second_turn(force: Any) -> None:
    sim = tough(fight(grown("keep_guarding", 0, WARD), "strike", "strike"))
    assert "right after a guard skill" in refused(sim, **AIM, **TALENT)
    for way, part in ((0, 1), (1, 2)):
        sim, done, cost = _kept(way, force)
        assert sum(p["amount"] for p in of(done["events"], "pool_paid")) == -(-cost // part)
        assert done["result"]["block_percent"] >= DATA.combat.block_percent["success"]
    move(sim, **AIM)
    assert "spent for this fight" in refused(sim, **AIM, **TALENT)


def test_d257_a_kept_guard_spares_the_companion(force: Any) -> None:
    hits = []
    for way in (0, 2):
        _, done, _ = _kept(way, force, ally=True)
        hits.append(sum(p["hits"] for p in of(done["events"], "companion_hit")))
    assert hits[1] < hits[0]


def test_d257_a_kept_guard_needs_its_price(force: Any) -> None:
    sim = tough(fight(grown("keep_guarding", 0, WARD), "strike", "strike"))
    force(HIT)
    move(sim, move="guard", skill=WARD)
    drained(sim, price(sim, WARD) - 1)
    assert "more than the move" in refused(sim, **AIM, **TALENT)


def test_d257_skip_the_wait_for_twice_the_price(force: Any) -> None:
    force(HIT)
    sim = tough(fight(grown("skip_the_wait", 0, BOLT), "guard", "guard"))
    assert "is not waiting" in refused(sim, **TOP)
    waits(sim)
    cost = price(sim)
    assert spent(move(sim, **TOP)) == 2 * cost


def test_d257_skip_the_wait_in_the_strongest_affinity(force: Any) -> None:
    force(HIT)
    for first, times in (("flame", 1), ("frost", 2)):
        sim = only(
            mixed(grown("skip_the_wait", 1, BOLT), first, *{"flame", "frost"} - {first}), "flame", "frost"
        )
        fight(sim, "guard", "guard")
        waits(tough(sim))
        cost = price(sim)
        assert spent(move(sim, **TOP)) == times * cost


def test_d257_skip_the_wait_waits_a_turn_less(force: Any) -> None:
    force(HIT)
    slow = next(s for s in DATA.skills if s.id == "hoarfrost_grip")
    left = []
    for way in (0, 2):
        sim = tough(fight(grown("skip_the_wait", way, slow.id), "guard", "guard"))
        waits(sim, slow.id)
        done = move(sim, move="cast", target="f1", skill=slow.id, talent=True)
        left.append(of(done["events"], "skill_spent")[0]["cooldown"])
    assert left[1] == left[0] - 1


# Reclaim Power, Mix Your Magic, Mana from Pain --------------------------------------------------------------


def test_d257_a_skill_that_beats_a_foe_was_free(force: Any) -> None:
    force(HIT)
    for hp, back in ((1, True), (None, False)):
        sim = tough(fight(grown("reclaim_power", 0, BOLT), "guard", "guard"))
        now(sim).foes[0].hp = hp or now(sim).foes[0].hp
        cost, start = price(sim), sim.state.mana
        done = move(sim, **CAST)
        assert sum(p["amount"] for p in of(done["events"], "skill_refunded")) == back * cost
        assert (sim.state.mana == start) is back


def test_d257_the_last_foe_gives_the_price_back_too(force: Any) -> None:
    force(HIT)
    sim = fight(grown("reclaim_power", 0, BOLT), "guard", foes=(HOUND,))
    now(sim).foes[0].hp = 1
    done = move(sim, **CAST)
    assert sim.state.fight is None and of(done["events"], "skill_refunded") and sim.state.mana_spent >= 0


def test_d257_full_mana_comes_back_as_hp(force: Any) -> None:
    force(HIT)
    for way, spent_before, healed in ((0, 0, False), (2, 0, True), (2, 1, False)):
        sim = tough(fight(grown("reclaim_power", way, BOLT), "guard", "guard"))
        hurt(sim, 50)
        now(sim).foes[0].hp, sim.state.mana_spent = 1, spent_before
        done = move(sim, **CAST)
        heals = [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]
        assert bool(heals) is healed


def test_d257_a_foe_that_gives_in_gives_the_price_back() -> None:
    for way in (0, 1):
        sim = tough(fight(grown("reclaim_power", way, BOLT), "guard", "guard"))
        sim.state.mana_spent = 10
        begun = len(sim.events)
        foe = {"foe": "f1", "name": "x", "hits": 1, "damage": now(sim).foes[0].hp, "left": 0}
        sim.emit("foe_settled", foe)
        bolt = next(s for s in DATA.skills if s.id == BOLT)
        assert bool(new_talents.reclaim(sim, begun, bolt, "mana", 6, False)) is bool(way)


def test_d257_a_skill_of_another_affinity_costs_half(force: Any) -> None:
    force(HIT)
    sim = tough(fight(grown("mix_your_magic", 0, BOLT, FROST), "guard", "guard"))
    whole, other = price(sim), price(sim, FROST)
    assert spent(move(sim, **CAST)) == whole
    assert (price(sim), price(sim, FROST)) == (whole, max(1, other // 2))
    assert spent(move(sim, **AIM, skill=FROST)) == max(1, other // 2)
    assert price(sim) == max(1, whole // 2)


def test_d257_a_joined_skill_differs_from_everything(force: Any) -> None:
    force(HIT)
    joined = next(
        s for s in DATA.skills if s.joins and "flame" in s.affinities and s.pool == "mana" and s.cost > 1
    )
    for way in (0, 1):
        sim = tough(fight(grown("mix_your_magic", way, BOLT, joined.id), "guard", "guard"))
        whole = price(sim, joined.id)
        move(sim, **CAST)
        assert price(sim, joined.id) == (max(1, whole // 2) if way else whole)


def test_d257_mixed_magic_outside_a_fight() -> None:
    for way in (0, 2):
        sim = grown("mix_your_magic", way, BOLT, FROST)
        whole = price(sim, FROST)
        new_talents.spent(sim, next(s for s in DATA.skills if s.id == BOLT))
        assert price(sim, FROST) == (max(1, whole // 2) if way else whole)


def _lost(done: dict[str, Any]) -> int:
    return sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "damage")


def _gave(done: dict[str, Any]) -> int:
    return sum(p["mana"] for p in of(done["events"], "pools_restored"))


def test_d257_half_of_what_hurts_comes_back_as_mana(force: Any) -> None:
    force(MISS)
    sim = tough(fight(grown("mana_from_pain", 0), "strike", "strike"))
    drained(sim, 0)
    done = move(sim, **AIM)
    assert _lost(done) and _gave(done) == -(-_lost(done) // 2)


def test_d257_a_price_in_hp_counts_too(force: Any) -> None:
    force(HIT)
    for way in (0, 1):
        sim = grown("mana_from_pain", way, BOLT)
        sim.emit("talent_offered", {"options": ["red_ink"], "adds": True})
        talents.choose_talent(sim, "red_ink")
        tough(fight(sim, "guard", "guard"))
        drained(sim, 0)
        done = move(sim, **CAST, pay_with_hp=True)
        assert _lost(done) and bool(_gave(done)) is bool(way)


def test_d257_with_full_mana_the_companion_heals(force: Any) -> None:
    force(MISS)
    for way in (0, 2):
        sim = tough(fight(grown("mana_from_pain", way), "heavy", "heavy"))
        aided(sim, hits=1)
        for _ in range(6):
            if not now(sim).ally or sim.state.hp < sim.state.max_hp // 2:
                break
            move(sim, **AIM)
        mended = [p for t, p in sim.events if t == "ally_part" and p["part"] == "mend"]
        assert bool(mended) is bool(way)


# Magic Weapon and the marks ---------------------------------------------------------------------------------


def _armed(way: int, *foes: dict[str, Any]) -> Simulation:
    sim = only(mixed(grown("magic_weapon", way), "flame", "frost"), "flame", "frost")
    return sim


def test_d257_a_plain_attack_is_of_the_strongest_affinity(force: Any) -> None:
    force(HIT)
    weak = {**HOUND, "affinity": next(iter(_weak_to("flame")))}
    sim = tough(fight(_armed(0), "guard", "strike", foes=(HOUND, weak)))
    done = move(sim, move="attack", target="f2")
    assert ("f2", "burning") in marks(done)
    (first, *_) = of(done["events"], "foe_hit")
    assert first["hits"] == DATA.combat.attack_hits["success"] + 1


def _weak_to(affinity: str) -> list[str]:
    assert DATA.elements is not None
    return [a for a, row in DATA.elements.affinities.items() if affinity in row.weak_to]


def test_d257_the_weapon_takes_the_affinity_the_player_names() -> None:
    from pantheon.engine import adapted_talents

    sim = _armed(0)
    with pytest.raises(Exception, match="no such choice"):
        adapted_talents.command(sim, "frost")
    sim = _armed(1)
    adapted_talents.command(sim, "frost")
    assert new_talents.weapon_of(sim.state, DATA) == "frost"
    with pytest.raises(Exception, match="full rest"):
        adapted_talents.command(sim, "flame")
    rested(sim, "rest")
    adapted_talents.command(sim, "flame")
    assert new_talents.weapon_of(sim.state, DATA) == "flame"


def test_d257_a_plain_attack_works_the_affinity() -> None:
    assert [new_talents.works_own(_armed(way).state, DATA) for way in (0, 2)] == [(), ("flame",)]


def test_d257_one_mark_goes_on_every_foe_once_a_fight(force: Any) -> None:
    force(HIT)
    sim = tough(fight(grown("one_for_all", 0, BOLT), "guard", "guard", "guard", foes=PACK))
    assert {f for f, c in marks(move(sim, **CAST)) if c == "burning"} == {"f1", "f2", "f3"}
    for foe in now(sim).foes:
        foe.conditions.clear()
    assert {f for f, c in marks(move(sim, **CAST)) if c == "burning"} == {"f1"}


def test_d257_one_foe_alone_keeps_the_use(force: Any) -> None:
    force(HIT)
    sim = tough(fight(grown("one_for_all", 0, BOLT), "guard", foes=(ELITE,)))
    assert not of(move(sim, **CAST)["events"], "talent_used")


def test_d257_the_player_chooses_what_spreads_and_where(force: Any) -> None:
    force(HIT)
    sim = tough(fight(grown("one_for_all", 1, BOLT), "guard", "guard", "guard", foes=PACK))
    assert {f for f, _ in marks(move(sim, **CAST))} == {"f1"}
    done = move(sim, **{**CAST, "target": "f2"}, talent_says={"one_for_all": "f3"})
    assert {f for f, _ in marks(done)} == {"f2", "f3"}


def test_d257_the_spread_mark_lasts_a_turn_longer(force: Any) -> None:
    force(HIT)
    for way in (0, 2):
        sim = tough(fight(grown("one_for_all", way, BOLT), "guard", "guard"))
        put = {p["foe"]: p["exchanges"] for p in of(move(sim, **CAST)["events"], "condition_applied")}
        assert put["f2"] == put["f1"] + bool(way)


def test_d257_a_mark_that_runs_out_stings(force: Any) -> None:
    force(MISS)
    sim = tough(fight(grown("parting_sting", 0), "guard", "guard"))
    sim.emit("condition_applied", {"foe": "f2", "name": "x", "condition": "shaken", "exchanges": 1})
    done = move(sim, **AIM)
    size = foe_hp.hit(sim.state, DATA) * DATA.combat.attack_hits["success"]
    lost = [p for p in of(done["events"], "foe_hit") if p["foe"] == "f2"]
    assert [p["damage"] for p in lost] == [-(-size * 35 // 100)] and lost[0]["tag"] == "Mine"


def test_d257_a_mark_ended_early_stings_now(force: Any) -> None:
    force(MISS)
    says = {"talent_says": {"parting_sting": "f2:burning"}}
    for way in (0, 1):
        sim = tough(fight(grown("parting_sting", way), "guard", "guard"))
        burn(sim, "f2", 5)
        if not way:
            assert "takes a choice" in refused(sim, **AIM, **says)
            continue
        done = move(sim, **AIM, **says)
        assert "burning" not in now(sim).foes[1].conditions
        assert [p["foe"] for p in of(done["events"], "foe_hit") if p.get("tag") == "Mine"] == ["f2"]


def test_d257_the_mark_of_a_foe_it_beats_goes_on(force: Any) -> None:
    force(MISS)
    for way, says, heir in ((0, {}, None), (2, {}, "f1"), (2, {"parting_sting": "f3"}, "f3")):
        sim = tough(fight(grown("parting_sting", way), "guard", "guard", "guard", foes=PACK))
        sim.emit("condition_applied", {"foe": "f2", "name": "x", "condition": "shaken", "exchanges": 1})
        now(sim).foes[1].hp = 1
        done = move(sim, **AIM, talent_says=says)
        assert [f for f, _ in marks(done)] == ([heir] if heir else [])


# Set Up First, Talk While You Fight, Quick Drink ------------------------------------------------------------


def test_d257_a_skill_set_up_on_top_of_the_move(force: Any) -> None:
    force(HIT)
    ask = {"move": "guard", "skill": WARD, "talent": True}
    sim = tough(fight(grown("set_up_first", 0, WARD, BOLT), "strike", "strike"))
    assert "goes with guard" in refused(sim, **TOP)
    cost = price(sim, WARD)
    first = move(sim, **ask)
    assert first["result"]["second_move"] and spent(first) == cost
    second = move(sim, **AIM)
    assert second["result"]["block_percent"] >= 50 and now(sim).exchange == 2


def test_d257_set_up_on_any_turn_or_for_nothing(force: Any) -> None:
    force(HIT)
    ask = {"move": "guard", "skill": WARD, "talent": True}
    for way in (0, 1):
        sim = tough(fight(grown("set_up_first", way, WARD), "guard", "guard"))
        move(sim, **AIM)
        if way:
            assert move(sim, **ask)["result"]["second_move"]
        else:
            assert "first turn" in refused(sim, **ask)
    sim = tough(fight(grown("set_up_first", 2, WARD), "guard", "guard"))
    assert not spent(move(sim, **ask))


SAY = {"move": "settle", "target": "f1", "stat": "presence", "talent": True}


def test_d257_talk_and_still_move(force: Any) -> None:
    force(HIT)
    sim = tough(fight(grown("talk_while_you_fight", 0), "strike", "strike"))
    done = move(sim, **SAY)
    assert done["result"]["second_move"] and of(done["events"], "foe_settled")
    assert not _lost(done)
    assert not move(sim, **AIM)["result"].get("second_move")


def test_d257_a_foe_that_did_not_listen_hesitates(force: Any) -> None:
    for way in (0, 1):
        sim = tough(fight(grown("talk_while_you_fight", way), "heavy", "heavy"))
        guards = next(i.id for i in DATA.combat.intents if i.guards)
        force(MISS)
        move(sim, **SAY)
        assert (now(sim).foes[0].own.get(new_talents.HESITATES) == 1) is bool(way)
        move(sim, move="guard")
        if way:
            assert now(sim).foes[0].intent == guards


@pytest.mark.parametrize("foes", [(HOUND,), (HOUND, ELITE)])
def test_d257_poison_that_takes_the_last_foe_after_the_talk_ends_the_fight(force: Any, foes: Any) -> None:
    sim = only(mixed(grown("talk_while_you_fight", 0, "poison_dart", "paralyse"), "poison"), "poison")
    sim = tough(fight(sim, *["strike"] * len(foes), foes=foes), 3)
    sim.emit("own_changed", {"key": "doses", "to": 4, "foe": "f1"})  # Enough for what the talk leaves.
    force(HIT)
    done = move(sim, **SAY)
    assert done["result"].get("second_move", False) is (len(foes) > 1)
    assert done["result"]["fight_over"] is (len(foes) == 1)
    if len(foes) == 1:
        assert "is down: its doses of poison" in done["result"]["summary"]
        assert sim.state.fight is None and len(of(done["events"], "fight_ended")) == 1
    else:
        assert [f.id for f in now(sim).standing] == ["f2"]


def test_d257_terms_for_all_of_them(force: Any) -> None:
    sim = tough(fight(grown("talk_while_you_fight", 2), "strike", "strike", foes=(HOUND, ELITE)))
    ask = {**SAY, "talent_says": {"talk_while_you_fight": "all"}}
    hard = check_preview(sim.state, DATA, {**SAY, "talent": False, "target": "f2"}).chance
    easy = check_preview(sim.state, DATA, {**SAY, "talent": False}).chance
    assert check_preview(sim.state, DATA, ask).chance == min(hard or 0, easy or 0)
    force(HIT)
    assert {p["foe"] for p in of(move(sim, **ask)["events"], "foe_settled")} == {"f1", "f2"}


def test_d257_a_tonic_on_top_of_the_move() -> None:
    sim = tough(fight(grown("quick_drink", 0), "strike", "strike"))
    hurt(sim, 50)
    sim.state.inventory[TONIC] = 2
    before = sim.state.hp
    done = move(sim, move="item", item=TONIC, **TALENT)
    assert done["result"]["second_move"] and sim.state.hp > before and sim.state.inventory[TONIC] == 1
    assert "spent for this fight" in refused(sim, move="item", item=TONIC, **TALENT)


def test_d257_a_tonic_for_the_companion() -> None:
    ask = {"move": "item", "item": TONIC, "talent": True, "talent_target": "companion"}
    for way in (0, 1):
        sim = tough(fight(grown("quick_drink", way), "strike", "strike"))
        sim.state.inventory[TONIC] = 1
        ally = aided(sim, hits=1)
        if not way:
            assert "must be one of self" in refused(sim, **ask)
            continue
        move(sim, **ask)
        assert 1 < ally.hits_left <= companion.full_hits(DATA, ally)


def test_d257_a_tonic_thrown_at_a_foe() -> None:
    item = DATA.item_of(TONIC)
    assert item is not None
    sim = tough(fight(grown("quick_drink", 2), "strike", "strike"))
    sim.state.inventory[TONIC] = 1
    done = move(sim, move="item", item=TONIC, talent=True, talent_target="f1")
    (hit,) = of(done["events"], "foe_hit")
    assert hit["damage"] == -(-sim.state.max_hp * item.heal_percent // 100) and not sim.state.inventory.get(
        TONIC
    )


# Learn the Blow, Follow the Trick ---------------------------------------------------------------------------


def _heavy(sim: Simulation, *who: int) -> None:
    for n, foe in enumerate(now(sim).foes):
        foe.intent = "heavy" if n in who else "guard"


def test_d257_a_heavy_attack_that_hurt_misses_next_time(force: Any) -> None:
    force(MISS)
    sim = tough(fight(grown("learn_the_blow", 0), "heavy", "guard"))
    hit = []
    for _ in range(3):
        _heavy(sim, 0)
        hit.append(bool(_lost(move(sim, move="attack", target="f2"))))
    assert hit == [True, False, True]


def test_d257_a_plain_attack_teaches_nothing(force: Any) -> None:
    force(MISS)
    sim = tough(fight(grown("learn_the_blow", 0), "strike", "guard"))
    move(sim, move="attack", target="f2")
    assert not now(sim).foes[0].own.get(new_talents.LEARNED)


def test_d257_a_known_blow_misses_the_companion_too(force: Any) -> None:
    force(MISS)
    for way in (0, 1):
        sim = tough(fight(grown("learn_the_blow", way), "heavy", "guard"))
        now(sim).foes[0].own[new_talents.LEARNED] = 1
        aided(sim, act="cover", roll=1)
        assert (blow_percent(sim.state, DATA, now(sim).foes[0]) == 0) is bool(way)
        done = move(sim, move="attack", target="f2")
        assert bool(of(done["events"], "companion_hit")) is not bool(way)
        assert now(sim).foes[0].own[new_talents.LEARNED] == (2 if way else 1)


def test_d257_the_same_kind_of_foe_is_known_later(force: Any) -> None:
    force(MISS)
    for way in (0, 2):
        sim = tough(fight(grown("learn_the_blow", way), "heavy", "guard"))
        move(sim, move="attack", target="f2")
        ended(sim)
        fight(sim, "heavy", "guard")
        done = move(tough(sim), move="attack", target="f2")
        assert bool(_lost(done)) is not bool(way)


def _tricked(way: int) -> Simulation:
    sim = tough(fight(grown("follow_the_trick", way, BOLT), "guard", "guard"))
    new_talents.tricked(sim, now(sim).foes[0])
    return sim


def test_d257_after_a_trick_the_next_attack_needs_no_roll(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim = _tricked(0)
    assert not check_terms(sim.state, DATA, {"stat": "vigor", **AIM, "target": "f2"}).sure
    assert check_terms(sim.state, DATA, {"stat": "vigor", **AIM}).sure
    force(MISS)
    assert move(sim, move="attack", target="f2")["result"]["outcome"] == "failure"
    assert move(sim, **AIM)["result"]["outcome"] == "success"
    assert move(sim, **AIM)["result"]["outcome"] == "failure"


def test_d257_calling_on_a_talent_that_tricks_counts(force: Any) -> None:
    force(HIT)
    sim = grown("follow_the_trick", 0)
    sim.emit("talent_offered", {"options": ["cutting_words"], "adds": True})
    talents.choose_talent(sim, "cutting_words")
    tough(fight(sim, "strike", "strike"))
    move(sim, **AIM, **TALENT)
    assert now(sim).foes[0].own.get(new_talents.TRICKED)


def test_d257_the_companion_gets_the_sure_hit(force: Any) -> None:
    force(MISS)
    says = {"talent_says": {"follow_the_trick": "companion"}}
    for way in (0, 1):
        sim = _tricked(way)
        aided(sim, roll=100)
        if not way:
            assert "takes a choice" in refused(sim, **AIM, **says)
            continue
        done = move(sim, **AIM, **says)
        assert done["result"]["outcome"] == "failure" and blows(done) == {"f1": 1}
        assert not blows(move(sim, **AIM))
        assert "no foe that was tricked" in refused(sim, **AIM, **says)


def test_d257_a_foe_that_listened_is_open_too(force: Any) -> None:
    force(HIT)
    for way in (0, 2):
        sim = tough(fight(grown("follow_the_trick", way), "guard", "guard"))
        move(sim, move="settle", target="f1")
        assert bool(now(sim).foes[0].own.get(new_talents.TRICKED)) is bool(way)


# The three that build on another ----------------------------------------------------------------------------


def both(first: str, talent: str, way: int, *skills: str) -> Simulation:
    sim = grown(first, 0, *skills)
    sim.emit("talent_offered", {"options": [talent], "adds": True})
    talents.choose_talent(sim, talent)
    if way:
        talents.grow(sim, talent, way)
    return sim


def test_d257_a_skill_is_free_beside_a_talent(force: Any) -> None:
    force(HIT)
    ask = {**TOP, "talent_target": "f1"}
    for held, free in (("ember", False), ("talent_and_spell", True)):
        sim = both("stare_down", "talent_and_spell", 0, BOLT) if free else grown("stare_down", 0, BOLT)
        assert held
        tough(fight(sim, "strike", "strike"))
        assert bool(spent(move(sim, **ask))) is not free
        assert spent(move(sim, **CAST))


def test_d257_a_double_price_costs_nothing_beside_it(force: Any) -> None:
    force(HIT)
    sim = tough(fight(both("pay_double", "talent_and_spell", 0, BOLT), "guard", "guard"))
    assert not spent(move(sim, **TOP))


def test_d257_a_talent_that_goes_off_by_itself_counts(force: Any) -> None:
    force(HIT)
    for way in (0, 1):
        sim = both("one_for_all", "talent_and_spell", way, BOLT)
        tough(fight(sim, "guard", "guard"))
        assert spent(move(sim, **CAST))
        assert bool(spent(move(sim, **CAST))) is not bool(way)


def test_d257_the_free_skill_has_no_wait(force: Any) -> None:
    force(HIT)
    for way in (0, 2):
        sim = tough(fight(both("stare_down", "talent_and_spell", way, "hoarfrost_grip"), "strike", "strike"))
        done = move(sim, move="cast", target="f1", skill="hoarfrost_grip", talent=True, talent_target="f2")
        assert bool(of(done["events"], "skill_spent")[0]["cooldown"]) is not bool(way)


def _uses(sim: Simulation, talent: str = "stare_down") -> int:
    held = of_id(sim.state, DATA, talent)
    assert held is not None
    return talents.uses_left(sim.state, DATA, held)


def test_d257_a_talent_a_fight_was_won_without_works_twice(force: Any) -> None:
    force(HIT)
    sim = won(fight(both("stare_down", "save_a_talent", 0), "guard", "guard"))
    tough(fight(sim, "strike", "strike"))
    assert _uses(sim) == 2
    for left in (1, 0):
        now(sim).foes[0].intent = "strike"
        move(sim, **AIM, **TALENT)
        assert _uses(sim) == left
    won(sim)
    assert _uses(fight(sim, "strike", "strike")) == 1


def test_d257_a_saved_use_waits_until_the_rest(force: Any) -> None:
    force(HIT)
    for way in (0, 1):
        sim = won(fight(both("stare_down", "save_a_talent", way), "guard", "guard"))
        ended(fight(sim, "guard", "guard"))
        assert _uses(fight(sim, "guard", "guard")) == (2 if way else 1)
        ended(sim)
        rested(sim, "rest")
        assert _uses(fight(sim, "guard", "guard")) == 1


def test_d257_of_two_saved_one_works_twice(force: Any) -> None:
    force(HIT)
    sim = both("stare_down", "save_a_talent", 0)
    sim.emit("talent_offered", {"options": ["second_thoughts"], "adds": True})
    talents.choose_talent(sim, "second_thoughts")
    won(fight(sim, "guard", "guard"))
    tough(fight(sim, "strike", "strike"))
    for _ in range(2):
        now(sim).foes[0].intent = "strike"
        move(sim, **AIM, **TALENT, which_talent="stare_down")
    assert (_uses(sim), _uses(sim, "second_thoughts")) == (0, 1)


def test_d257_a_saved_battle_medic_outside_a_fight(force: Any) -> None:
    from pantheon.engine import adapted_talents

    force(HIT)
    for way in (0, 2):
        sim = won(fight(both("battle_medic", "save_a_talent", way), "guard", "guard"))
        hurt(sim, 60)
        before = sim.state.hp
        if not way:
            with pytest.raises(Exception, match="no such choice"):
                adapted_talents.command(sim, "medic")
            continue
        adapted_talents.command(sim, "medic")
        assert sim.state.hp > before
        with pytest.raises(Exception, match="is saved"):
            adapted_talents.command(sim, "medic")


def _borrower(way: int) -> Simulation:
    sim = grown("cornered_wolf", 0, BOLT, WARD)
    offer = ["borrowed_talent", "second_thoughts", "reclaim_power"]
    sim.emit("talent_offered", {"options": offer, "adds": True})
    talents.choose_talent(sim, "borrowed_talent")
    if way:
        talents.grow(sim, "borrowed_talent", way)
    return sim


def test_d257_a_talent_turned_down_is_borrowed_for_a_day() -> None:
    from pantheon.engine import adapted_talents

    sim = _borrower(0)
    adapted_talents.command(sim, "second thoughts")
    assert "second_thoughts" in sim.state.talent_ids and one(sim.state, DATA, "once") is not None
    assert talent_growth.talents_owed(sim.state, DATA) == 0
    with pytest.raises(Exception, match="after a full rest"):
        adapted_talents.command(sim, "reclaim_power")
    move(fight(sim, "strike", "strike"), **AIM, talent=True, which_talent="second_thoughts")
    ended(sim)
    rested(sim, "rest")
    assert sim.state.borrowed is None
    with pytest.raises(Exception, match="borrow one of"):
        adapted_talents.command(sim, "second_thoughts")
    adapted_talents.command(sim, "reclaim_power")
    assert "reclaim_power" in sim.state.talent_ids


def test_d257_borrowing_the_same_one_or_swapping_it() -> None:
    from pantheon.engine import adapted_talents

    sim = _borrower(1)
    adapted_talents.command(sim, "second_thoughts")
    rested(sim, "rest")
    adapted_talents.command(sim, "second_thoughts")
    assert "second_thoughts" in sim.state.talent_ids
    sim = _borrower(2)
    adapted_talents.command(sim, "second_thoughts")
    adapted_talents.command(sim, "reclaim_power")
    assert "second_thoughts" not in sim.state.talent_ids and "reclaim_power" in sim.state.talent_ids
    with pytest.raises(Exception, match="after a full rest"):
        adapted_talents.command(sim, "second_thoughts")


# Offers and previews ----------------------------------------------------------------------------------------


def test_d257_no_new_talent_is_offered_that_would_do_nothing() -> None:
    new = {t.id for t in DATA.talents.talents if t.kind in _KINDS} if DATA.talents is not None else set()
    from pantheon.engine import talent_draw

    first = grown("stare_down", 0)
    first.state.talents = []
    assert not {"talent_and_spell", "save_a_talent", "borrowed_talent"} & talent_draw.workable(
        first.state, DATA
    )
    sim = grown("stare_down", 0, BOLT, FROST, WARD, "hoarfrost_grip")
    assert new <= talent_draw.workable(sim.state, DATA)


def test_d257_each_new_talent_works_with_what_the_spec_names() -> None:
    assert DATA.talent_growth is not None
    paired = {kind for pair in DATA.talent_growth.pairs for kind in pair.of}
    assert set(_KINDS) - {"talent_and_spell", "save_talent", "borrowed_talent", "reclaim_power"} <= paired
    assert all(len(DATA.talent_growth.ways[k]) == 2 for k in _KINDS)
    assert all(way.built for k in _KINDS for way in DATA.talent_growth.ways[k])
