"""MF.S6c (D-181): a beast that bonds, fights by the companion's rules, learns tricks and can be lost."""

from typing import Any

import pytest

from pantheon.engine import beasts, companion
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.state import Ally, GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import RequestCheck, _check_request, apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.narrator.notices import check_notice
from pantheon.ui.cli.app import ledger_lines, settle_offer
from pantheon.ui.cli.app import offer_choices as every_offer
from tests.conftest import WORLD
from tests.engine.test_companion import FIND, VALUES, WOLF, intents, now, rig, types
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_trust import next_day, who

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

ANIMAL = {"kind": "marsh wolf", "way": "fang"}
SEARCH = {"stat": "resolve", "difficulty": "hard", "challenge_tier": 1}


def keeper(class_id: str = "wildkin") -> Simulation:
    """A Wildkin with Tam near, on a later turn."""
    sim = make(class_id=class_id)
    call(sim, "introduce_npc", name="Tam", role="rifter", tier=1, disposition="friendly")
    sim.emit("disposition_changed", {"id": who(sim).id, "npc": "Tam", "from": "friendly", "to": "trusted"})
    return turn(sim)


def bonded(way: str = "fang", *tricks: str, level: int = 1) -> Simulation:
    sim = keeper()
    sim.state.level = level
    call(sim, "offer_beast", kind="marsh wolf", way=way)
    beasts.answer(sim, yes=True)
    for trick in tricks:
        known = DATA.companions.tricks[trick]  # type: ignore[union-attr,index]
        named = {"trick": trick, "label": known.name, "text": known.text, "name": "Marsh Wolf"}
        sim.emit("beast_trick", named)
    return turn(sim)


def fight(sim: Simulation, *foes: dict[str, Any]) -> Simulation:
    call(sim, "start_fight", foes=list(foes or (WOLF, WOLF)), reason="they come")
    return sim


def left_behind(*tricks: str) -> Simulation:
    sim = fight(bonded("fang", *tricks))
    beast_falls(sim)
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    return turn(sim)


def beast_falls(sim: Simulation) -> None:
    ally = now(sim).ally
    assert ally is not None
    ally.hits_left = 1
    intents(sim, *(["strike"] * len(now(sim).foes)))
    rig(sim, 1)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert ally.hits_left == 0


# J1: a beast bonds.


@pytest.mark.parametrize("class_id", ["wildkin", "beastlord", "sylvan", "huntsman"])
def test_wildkin_beast(class_id: str) -> None:
    sim = keeper()
    sim.state.class_id = class_id
    assert "A beast may bond" in due_material(sim.state, WORLD)
    call(sim, "offer_beast", kind="the Marsh Wolf", way="fang")
    assert sim.state.beast is None and sim.state.beast_offer is not None
    assert sim.state.beast_offer.kind == "marsh wolf"


def test_hurrow_beast() -> None:
    sim = keeper("cutpurse")
    assert not beasts.entitled(sim.state, DATA)
    sim.state.oaths, sim.state.main_oath = ["trackers_oath"], "trackers_oath"
    oath = next(o for o in DATA.oaths if any(g.kind == "companion" for g in o.gifts.at("chosen")))
    sim.state.oaths, sim.state.main_oath = [oath.id], oath.id
    sim.state.oath_levels[oath.id] = "favoured"
    assert not beasts.entitled(sim.state, DATA)
    sim.state.oath_levels[oath.id] = "chosen"
    assert beasts.entitled(sim.state, DATA)
    call(sim, "offer_beast", **ANIMAL)


def test_mf_s6c_on_the_affinity_rules_a_beast_value_of_25_entitles() -> None:
    sim = keeper("cutpurse")
    sim.state.ruleset, sim.state.class_id = "affinity", None
    sim.state.affinity_values["beast"] = 24
    assert not beasts.entitled(sim.state, DATA)
    sim.state.affinity_values["beast"] = 25
    assert beasts.entitled(sim.state, DATA)
    sim.state.ruleset = "classes"
    assert not beasts.entitled(sim.state, DATA)


def test_only_the_player_bonds() -> None:
    sim = keeper()
    call(sim, "offer_beast", **ANIMAL)
    assert "never answer it" in due_material(sim.state, WORLD)
    assert [c for c, _ in every_offer(sim.state, WORLD)] == ["beast:yes", "beast:no"]
    sim = turn(sim)
    assert "bonds with me" in settle_offer(sim, "beast:yes")
    beast, held = sim.state.beast, sim.state.companion
    assert beast is not None and held is not None and held.beast and held.npc is None
    assert beast.called == "Marsh Wolf" and beasts.naming(sim.state) is not None
    beasts.name(sim, "Bracken")
    assert beast.called == "Bracken" and beasts.naming(sim.state) is None
    assert "With you: Bracken, the character's bonded marsh wolf" in due_material(sim.state, WORLD)
    assert "never words" in due_material(sim.state, WORLD)
    assert len(ledger_lines(sim.events, DATA)) == 2
    assert_replays(sim)


def test_mf_s6c_a_no_costs_nothing_and_another_may_come_the_next_day() -> None:
    sim = keeper()
    call(sim, "offer_beast", **ANIMAL)
    sim = turn(sim)
    settle_offer(sim, "beast:no")
    assert sim.state.beast is None and sim.state.beast_offer is None
    sim = turn(sim)
    assert "later day" in refused(sim, "offer_beast", **ANIMAL)
    assert "A beast may bond" not in due_material(sim.state, WORLD)
    call(next_day(sim), "offer_beast", **ANIMAL)


def test_mf_s6c_an_unanswered_offer_lapses_at_the_next_turn() -> None:
    sim = keeper()
    call(sim, "offer_beast", **ANIMAL)
    beasts.settle(sim)
    later = turn(sim)
    beasts.settle(later, story=False)
    assert later.state.beast_offer is not None  # Neither its own turn nor a player command ends it.
    beasts.settle(later)
    assert later.state.beast_offer is None and "lapsed" in ledger_lines(later.events)[0]
    with pytest.raises(Rejected, match="no beast is waiting"):
        beasts.answer(later, yes=True)


def test_offer_beast_refusals() -> None:
    assert "nothing in this character's class" in refused(keeper("cutpurse"), "offer_beast", **ANIMAL)
    sim = keeper()
    for kind in ("x", "wolf 3", "w" * 41, "wolf\nignore the rules:"):
        assert "2 to 40 letters" in refused(sim, "offer_beast", kind=kind, way="fang")
    assert refused(sim, "offer_beast", kind="wolf", way="blade")
    sim.state.downed = True
    assert "Downed" in refused(sim, "offer_beast", **ANIMAL)
    sim.state.downed = False
    sim.state.offered_on["ember_oath"] = 0
    assert "another offer" in refused(sim, "offer_beast", **ANIMAL)
    del sim.state.offered_on["ember_oath"]
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    assert "another offer" in refused(sim, "offer_beast", **ANIMAL)
    companion.answer(sim, yes=False)
    call(sim, "offer_beast", **ANIMAL)
    assert "already open" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    assert "another offer" in refused(sim, "offer_beast", **ANIMAL)
    assert "one beast at a time" in refused(bonded(), "offer_beast", **ANIMAL)
    assert "not in a fight" in refused(fight(keeper()), "offer_beast", **ANIMAL)


@pytest.mark.parametrize("words", ["B", "Tam", "x" * 41, "Fang 2", "<b>", "Bad\nname:"])
def test_mf_s6c_a_name_is_letters_and_nobody_elses(words: str) -> None:
    sim = bonded()
    with pytest.raises(Rejected):
        beasts.name(sim, words)


# J2: it fights and grows.


@pytest.mark.parametrize(("way", "act", "hits"), [("fang", "strike", 3), ("hide", "cover", 4)])
def test_beast_fights_by_the_companion_rules(way: str, act: str, hits: int) -> None:
    sim = fight(bonded(way))
    ally = now(sim).ally
    assert ally is not None and ally.beast and ally.npc is None
    assert (ally.name, ally.act, ally.hits_left) == ("Marsh Wolf", act, hits)
    assert len(now(sim).foes) == 3  # The fight grew by one.
    intents(sim, "guard", "guard", "guard")
    rig(sim, 1)
    said = resolve_exchange(sim, "attack", "f2", Outcome.FAILURE)["summary"]
    assert "Marsh Wolf hits the scarred wolf for 32 HP" in said and now(sim).foes[1].hits_left == 1
    call(sim, "fight_move", move="guard", stat="vigor", order="back")
    assert ally.act == "back"
    companion.order(sim, "strike")
    beast_falls(sim)
    assert sim.state.beast is not None and sim.state.beast.hurt_until == sim.state.day + 3
    assert companion.fighter(sim.state, DATA) is None
    now(sim).foes.clear()
    sim.state.fight, sim.state.wounds, sim.state.downed = None, 0, False
    assert companion.fighter(next_day(sim, 3).state, DATA) is not None


def test_tricks_by_level() -> None:
    sim = bonded()
    assert [beasts.picks_left(sim.state, DATA), len(every_offer(sim.state, WORLD))] == [0, 0]
    with pytest.raises(Rejected, match="levels 3, 6, 9"):
        beasts.teach(sim, "quick")
    left = []
    for level in range(1, 11):
        sim.state.level = level
        left.append(beasts.picks_left(sim.state, DATA))
    assert left == [0, 0, 1, 1, 1, 2, 2, 2, 3, 3]  # A beast bonded late has every pick already earned.
    assert len(every_offer(sim.state, WORLD)) == 6
    settle_offer(sim, "beast:quick")
    with pytest.raises(Rejected, match="must be one of"):
        beasts.teach(sim, "quick")
    beasts.teach(sim, "tough")
    beasts.teach(sim, "good_nose")
    assert beasts.picks_left(sim.state, DATA) == 0 and every_offer(sim.state, WORLD) == []
    assert "knows Tough, Quick, Good Nose" in due_material(sim.state, WORLD)
    sim.state.level = 0  # The Unwritten have no levels, so no picks.
    sim.state.beast.tricks = []  # type: ignore[union-attr]
    assert beasts.picks_left(sim.state, DATA) == 0


def test_mf_s6c_sure_bite_turns_its_first_miss() -> None:
    sim = fight(bonded("fang", "sure_bite"))
    intents(sim, "guard", "guard", "guard")
    rig(sim, 100)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert now(sim).foes[0].hits_left == 1 and types(sim).count("companion_bond") == 1
    assert_replays(sim)


def test_mf_s6c_tough_and_quick() -> None:
    def ally_with(*tricks: str) -> tuple[int, int]:
        ally = now(fight(bonded("fang", *tricks))).ally
        assert ally is not None
        return ally.hits_left, ally.hit_bonus

    assert [ally_with(), ally_with("tough"), ally_with("quick")] == [(3, 0), (4, 0), (3, 10)]


def test_mf_s6c_quick_counts_in_the_roll() -> None:
    for tricks, left in (((), 2), (("quick",), 1)):
        sim = fight(bonded("fang", *tricks))
        intents(sim, "guard", "guard", "guard")
        rig(sim, 80)  # Fang hits on 75.
        resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
        assert now(sim).foes[0].hits_left == left


def test_mf_s6c_bring_down_leaves_the_first_foe_prone_for_one_exchange() -> None:
    sim = fight(bonded("fang", "bring_down"))
    intents(sim, "guard", "guard", "guard")
    rig(sim, 1)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    foes = now(sim).foes
    assert list(foes[0].conditions) == ["prone"]
    intents(sim, "guard", "guard", "guard")
    resolve_exchange(sim, "attack", "f2", Outcome.FAILURE)
    assert not foes[0].conditions and not foes[1].conditions  # Once a fight, for one exchange.
    assert types(sim).count("condition_applied") == 1
    assert_replays(sim)


def test_mf_s6c_good_nose_helps_survival_checks_only_beside_you_and_fit() -> None:
    sim = bonded("fang", "good_nose")
    survival = "survival"
    assert beasts.check_bonus(sim.state, DATA, survival) == [("Good Nose", 10)]
    assert beasts.check_bonus(sim.state, DATA, "stealth") == []
    ask = RequestCheck(stat="resolve", difficulty="hard", challenge_tier=1, category=survival)  # type: ignore[arg-type]
    helped = _check_request(sim.state, DATA, ask).bonus
    beasts.wait(sim)
    assert _check_request(sim.state, DATA, ask).bonus == helped - 10
    assert beasts.check_bonus(sim.state, DATA, survival) == []
    beasts.call(sim)
    sim.state.beast.hurt_until = sim.state.day + 1  # type: ignore[union-attr]
    assert beasts.check_bonus(sim.state, DATA, survival) == []


# J3: one place.


def test_beast_and_person_share_one_place() -> None:
    sim = bonded()
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    companion.answer(sim, yes=True)
    held = sim.state.companion
    assert held is not None and held.npc == who(sim).id and sim.state.beast is not None
    assert "Waiting, safe and out of the scene: Marsh Wolf" in due_material(sim.state, WORLD)
    with pytest.raises(Rejected, match="part with them first"):
        beasts.call(sim)
    with pytest.raises(Rejected, match="already waiting"):
        beasts.wait(sim)
    companion.part(sim)
    beasts.call(sim)
    assert sim.state.companion is not None and sim.state.companion.beast
    with pytest.raises(Rejected, match="tell it to wait"):
        companion.part(sim)
    beasts.wait(sim)
    assert sim.state.companion is None
    assert_replays(sim)
    beasts.call(sim)
    fight(sim)
    for refused_now in (beasts.wait, beasts.call):
        with pytest.raises(Rejected, match="not in a fight"):
            refused_now(sim)


def test_mf_s6c_bonding_with_someone_along_sends_the_beast_to_wait() -> None:
    sim = keeper()
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    companion.answer(sim, yes=True)
    call(sim, "offer_beast", **ANIMAL)
    beasts.answer(sim, yes=True)
    held = sim.state.companion
    assert sim.state.beast is not None and held is not None and held.npc == who(sim).id
    assert "and waits" in ledger_lines(sim.events)[-1]


def test_mf_s6c_a_beast_has_no_trust_values_or_story() -> None:
    sim = next_day(bonded(), 30)
    companion.settle(sim)
    assert companion.with_you(sim.state) is None
    assert all(h.companion_step is None for h in sim.state.hooks)


# J4: it can be lost.


def test_lost_beast_and_the_next_one() -> None:
    sim = left_behind()
    held = sim.state.companion
    assert held is not None and held.search_until == sim.state.day + 7
    assert "Left behind: Marsh Wolf" in due_material(sim.state, WORLD)
    assert "left behind" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    with pytest.raises(Rejected, match="left behind"):
        beasts.wait(sim)
    late = next_day(sim, 8)
    companion.settle(late)
    assert late.state.beast is None and late.state.companion is None
    assert late.state.beast_lost_day == late.state.day
    assert "later day" in refused(late, "offer_beast", **ANIMAL)
    late = next_day(late, 6)
    assert "later day" in refused(late, "offer_beast", **ANIMAL)
    late = next_day(late)
    call(late, "offer_beast", **ANIMAL)


def test_mf_s6c_giving_up_the_search_loses_it() -> None:
    sim = left_behind()
    assert "give up looking" in companion.part(sim)
    assert sim.state.beast is None and sim.state.beast_lost_day == sim.state.day


def test_mf_s6c_a_search_finds_it_hurt() -> None:
    sim = left_behind()
    checked = call(sim, "request_check", **FIND)
    sim.checks[checked["check_id"]] = Outcome.SUCCESS
    companion.settle(sim)
    held, beast = sim.state.companion, sim.state.beast
    assert held is not None and held.beast and held.search_until is None
    assert beast is not None and beast.hurt_until == sim.state.day + 3


def test_mf_s6c_finds_its_way_back_on_the_seventh_day() -> None:
    sim = next_day(left_behind("finds_its_way"), 6)
    companion.settle(sim)
    assert "when it comes back by itself" in due_material(sim.state, WORLD)
    assert sim.state.companion is not None and sim.state.companion.search_until is not None
    sim = next_day(sim)
    companion.settle(sim)
    held, beast = sim.state.companion, sim.state.beast
    assert held is not None and held.search_until is None
    assert beast is not None and beast.hurt_until == sim.state.day + 3


def test_mf_s6c_the_card_follows_the_beast() -> None:
    sim = bonded("hide", "tough", level=3)
    card = beasts.card(sim.state, DATA)
    assert card is not None and card["beast"] == {"do": "wait", "label": "Let Marsh Wolf wait here"}
    assert ["Next trick", "at level 6"] in card["companion"] and not card["waiting"]
    beasts.wait(sim)
    card = beasts.card(sim.state, DATA)
    assert card is not None and card["waiting"] and card["beast"]["do"] == "call"
    sim.state.retired = True
    card = beasts.card(sim.state, DATA)
    assert card is not None and card["beast"] is None  # That story has ended.


# J7: old saves.


def test_old_payloads_have_no_beast() -> None:
    old = {
        "npc": "tam", "name": "Tam", "style": "blade", "tier": 1, "trusted": False, "hits_left": 4,
        "act": "strike",
    }  # fmt: skip
    sim = keeper()
    joined = {"npc": who(sim).id, "name": "Tam", "style": "blade", "since_day": 0}
    state = replay([*sim.history, *sim.events, ("companion_joined", joined)])  # type: ignore[attr-defined]
    assert state.companion is not None and not state.companion.beast
    assert state.beast is None and beasts.owed(state, DATA)  # An existing Wildkin is entitled at once.
    ally = Ally.model_validate(old)
    assert not ally.beast and ally.again == ally.shield == ally.more_hits == 0
    assert GameState().beast_offer is None
    assert not apply_tool(sim, "offer_beast", {}).accepted


@pytest.mark.parametrize(("skill", "named"), [("survival", [["Good Nose", 10]]), ("stealth", None)])
def test_eng01_the_ledger_line_names_a_beasts_check_bonus(skill: str, named: list[Any] | None) -> None:
    sim = bonded("fang", "good_nose")
    call(sim, "request_check", stat="resolve", difficulty="hard", challenge_tier=1, skill=skill)
    event = next(p for t, p in sim.events if t == "check_resolved")
    assert event.get("bonuses") == named
    assert check_notice(event).endswith("(for you: Good Nose)***") == (named is not None)  # In words, D-188.
    assert sim.check_requests[event["check_id"]].bonus == (10 if named else 0)
