"""MF.S6a (D-170): one companion who joins, fights, gets hurt and parts, all rolled by the engine."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import companion, grudges, trust
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import downed_exchange, resolve_exchange
from pantheon.engine.oaths import reroll
from pantheon.engine.state import Fight, GameState, Grudge, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines, offer_choices, settle_offer
from tests.conftest import WORLD
from tests.engine import one_talent
from tests.engine.test_combat import HOUND, RAT, fighting
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_trust import deed, meet, next_day, who

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "companion"
ELITE = {"name": "Toll Captain", "tier": 1, "threat": "elite", "person": True}
WOLF = {"name": "the scarred wolf", "tier": 1, "threat": "standard", "creature": "wolf"}
ASK = {"stat": "presence", "difficulty": "routine", "challenge_tier": 0, "asks": "Tam"}
VALUES = {"cares": "the_weak", "cannot_stand": "lies"}
FIND = {"stat": "resolve", "difficulty": "hard", "challenge_tier": 1, "find_companion": True}


class Dice:
    """Fixed rolls for the companion's stream; every other stream rolls as it did."""

    def __init__(self, sim: Simulation, roll: int) -> None:
        self.inner, self.fixed = sim.rng, roll

    def roll(self, stream: str, sides: int) -> int:
        return self.fixed if stream == "companion" else self.inner.roll(stream, sides)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


def someone(word: str) -> Simulation:
    """Tam, met on an earlier turn, who sees the character as `word`."""
    sim = meet("friendly")
    if word != "friendly":
        sim.emit("disposition_changed", {"id": who(sim).id, "npc": "Tam", "from": "friendly", "to": word})
    return turn(sim)


def rig(sim: Simulation, roll: int) -> None:
    """1 makes every companion roll succeed (they draw and hit), 100 makes each one fail."""
    sim.rng = Dice(sim, roll)  # type: ignore[assignment]


def joined(style: str = "blade", word: str = "trusted") -> Simulation:
    """Tam travels with the character."""
    sim = someone(word)
    if word == "friendly":
        checked = call(sim, "request_check", **ASK)
        sim.checks[checked["check_id"]] = Outcome.SUCCESS
    call(sim, "offer_companion", npc="Tam", style=style, **VALUES)
    companion.answer(sim, yes=True)
    return turn(sim)


def battle(style: str = "blade", *foes: dict[str, Any], word: str = "trusted") -> Simulation:
    sim = joined(style, word)
    call(sim, "start_fight", foes=list(foes or (WOLF, WOLF)), reason="they come")
    return sim


def now(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def intents(sim: Simulation, *kinds: str) -> None:
    for foe, kind in zip(now(sim).foes, kinds, strict=True):
        foe.intent = kind


def types(sim: Simulation) -> list[str]:
    return [t for t, _ in sim.events]


def fell(sim: Simulation) -> None:
    """The companion goes down in the running fight."""
    ally = now(sim).ally
    assert ally is not None
    ally.hits_left = 1
    intents(sim, *(["strike"] * len(now(sim).foes)))
    rig(sim, 1)
    resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert ally.hits_left == 0 and who(sim).hurt_until == sim.state.day + 3


def go_down(sim: Simulation) -> None:
    dealt = {"kind": "damage", "amount": sim.state.hp, "source": "exchange", "reason": "x"}
    sim.emit("effect_applied", dealt)
    sim.emit("downed", {"reason": "x"})


# J1: someone joins.


def test_mf_s6_friendly_needs_a_yes_roll() -> None:
    sim = meet("friendly")
    assert "request_check this turn" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    checked = call(sim, "request_check", **ASK)
    sim.checks[checked["check_id"]] = Outcome.FAILURE
    assert "did not fail" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    sim.checks[checked["check_id"]] = Outcome.SUCCESS_AT_COST
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    assert sim.state.companion is None and sim.state.companion_offer is not None


def test_mf_s6_a_roll_that_asked_someone_else_or_last_turn_does_not_count() -> None:
    sim = meet("friendly")
    call(sim, "introduce_npc", name="Osk", role="cook", tier=1, disposition="friendly")
    sim = turn(sim)
    checked = call(sim, "request_check", **{**ASK, "asks": "Osk"})
    sim.checks[checked["check_id"]] = Outcome.TRIUMPH
    assert "request_check" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    assert "request_check" in refused(turn(sim), "offer_companion", npc="Osk", style="blade", **VALUES)


def test_mf_s6_trusted_needs_none_and_only_the_player_accepts() -> None:
    sim = someone("trusted")
    call(sim, "offer_companion", npc="tam", style="shield", **VALUES)
    assert [c for c, _ in offer_choices(sim.state, WORLD)] == ["companion:yes", "companion:no"]
    assert "never answer" in due_material(sim.state, WORLD)
    companion.settle(sim)  # The offer's own turn does not end it.
    assert sim.state.companion_offer is not None
    sim = turn(sim)
    assert "comes along with me" in settle_offer(sim, "companion:yes")
    held = sim.state.companion
    assert held is not None and (held.npc, held.style) == (who(sim).id, "shield")
    assert ledger_lines(sim.events) == ["[bold]Tam travels with you[/bold], as a shield"]
    assert_replays(sim)


def test_mf_s6_an_offer_is_refused_or_lapses() -> None:
    sim = someone("trusted")
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    assert "already open" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    later = turn(sim)
    companion.settle(later, story=False)
    assert later.state.companion_offer is not None  # A player command is no turn.
    companion.settle(later)
    assert later.state.companion_offer is None and "lapsed" in ledger_lines(later.events)[0]
    settle_offer(turn(sim), "companion:no")
    with pytest.raises(Rejected, match="nobody is waiting"):
        companion.answer(turn(later), yes=True)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"disposition": "neutral", "trust": 0}, "is neutral"),
        ({"betrayed": True}, "betrayal not made right"),
        ({"tier": 3}, "too far above"),
        ({"role": "vessel:drovash"}, "speaks for a god"),
        ({"gone": True}, "is lost"),
    ],
)
def test_mf_s6_offer_refusals_about_the_person(change: dict[str, Any], reason: str) -> None:
    sim = someone("trusted")
    for name, value in change.items():
        setattr(who(sim), name, value)
    assert reason in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)


def test_mf_s6_offer_refusals_about_the_moment() -> None:
    sim = someone("trusted")
    assert DATA.rival is not None
    rival = next(n for n in sim.state.npcs if n.id == DATA.rival.id)
    rival.disposition, rival.trust = "trusted", 80
    assert "rival" in refused(sim, "offer_companion", npc=rival.name, style="blade", **VALUES)
    assert "introduce_npc" in refused(sim, "offer_companion", npc="Nobody", style="blade", **VALUES)
    sim.state.downed = True
    assert "Downed" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    sim.state.downed = False
    sim.state.offered_on["ember_oath"] = 0
    assert "Oath" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    del sim.state.offered_on["ember_oath"]
    call(sim, "start_fight", foes=[WOLF], reason="it comes")
    assert "in a fight" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    assert "one companion" in refused(joined(), "offer_companion", npc="Tam", style="blade", **VALUES)


# J2: they fight.


def solo_fight() -> Simulation:
    sim = fighting(HOUND, RAT, ELITE)
    for n in range(12):
        if sim.state.fight is None or sim.state.downed:
            break
        move = "guard" if n % 3 == 1 else "attack"
        aim: dict[str, Any] = {"target": sim.state.fight.standing[0].id} if move == "attack" else {}
        done = apply_tool(sim, "fight_move", {"move": move, "stat": "vigor", **aim})
        assert done.accepted, done.reason
    return sim


def without_modifier(p: dict[str, Any]) -> None:
    """A roll as the events before D-259 told it. Its chance moved to a whole step of 5, by 2 at most."""
    assert p["chance"] == 5 * (21 + p.pop("modifier") - p.pop("needed"))
    for bonus in p.get("bonuses", []):
        bonus[0] = bonus[0].replace("Your dagger", "Dagger")


def test_mf_s6_solo_fight_unchanged() -> None:
    """The event list was recorded at 3c710e2, before companions: with nobody along, nothing may move.
    Only the HP its four blows cost changed since (D-222), and a foe's hits are HP now, 35 for each."""
    recorded = json.loads((FIXTURES / "solo_fight.json").read_text(encoding="utf-8"))
    # MF11.S17 added one notice between the successful check and the end of that exchange.
    assert [recorded[i][0] for i in (35, 36)] == ["check_resolved", "exchange_ended"]
    recorded.insert(36, ["guard_stopped", {"foe": "f3", "name": "Toll Captain"}])
    played = json.loads(json.dumps(solo_fight().events))
    for kind, p in played:
        if kind == "character_created":
            assert p.pop("prices") == 2 and p.pop("bars") == 2  # New prices and slower levels (D-256).
            assert p.pop("growth") == 1  # Skills that grow as they are used (D-258).
            assert p.pop("deeds") == 1  # New skills for big deeds (D-256).
            assert p.pop("feats") == 1  # Feats from levels (D-261).
        if kind == "exchange_ended":  # That the turn was a block, for After a Block (D-258).
            p.pop("blocked", None)
        for foe in p["foes"] if kind == "fight_started" else ():
            assert (foe.pop("hit_hp"), foe.pop("max_hp")) == (35, foe["hp"])
            foe["hits_left"] = foe.pop("hp") / 35
        if kind == "foe_hit":
            assert p.pop("damage") == 35 * p["hits"] and p.pop("left") % 35 == 0
    for (kind, p), (_, was) in zip(played, recorded, strict=True):
        if kind == "check_resolved":
            if "bonuses" in p:  # Named on its line too (D-266).
                assert p.pop("bonus_steps") == [["Your dagger", 1]]
            without_modifier(p)
            assert abs(p["chance"] - was.pop("chance")) <= 2 and p.pop("chance")
    assert played == recorded


@pytest.mark.parametrize(("style", "act"), [("blade", "strike"), ("shield", "cover"), ("mender", "tend")])
def test_mf_s6_companion_acts_each_exchange(style: str, act: str) -> None:
    sim = battle(style)
    ally = now(sim).ally
    assert ally is not None and DATA.companions is not None
    assert (ally.act, ally.hits_left) == (act, DATA.companions.styles[ally.style].hits)  # type: ignore[index]
    assert f"Tam {DATA.companions.styles[ally.style].acts[act].next}" in due_material(sim.state, WORLD)  # type: ignore[index]
    intents(sim, "guard", "guard", "guard")
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "hazard:x", "reason": "x"})
    rig(sim, 1)
    hp = sim.state.hp
    result = resolve_exchange(sim, "attack", "f2", Outcome.FAILURE)
    assert [f.hits_left for f in now(sim).foes] == [2, 1, 2]  # At the player's target.
    assert "Tam hits the scarred wolf for 35 HP" in result["summary"]
    healed = -(-sim.state.max_hp * 12 // 100) if style == "mender" else 0
    assert sim.state.hp == hp + healed
    if healed:
        assert f"Tam tends the character for {healed} HP, to {hp + healed}." in result["summary"]
    assert_replays(sim)


def test_mf_s6_blow_drawn_costs_the_companion_not_the_character() -> None:
    sim = battle("shield")
    intents(sim, "strike", "heavy", "guard")
    rig(sim, 1)
    hp = sim.state.hp
    result = resolve_exchange(sim, "attack", "f3", Outcome.FAILURE)
    ally = now(sim).ally
    assert ally is not None and ally.hits_left == 6 - 1 - 2  # A heavy blow takes 2.
    assert sim.state.hp == hp and result["damage"] == 0
    assert "blow lands on Tam instead, who has 3 hits left" in result["summary"]
    assert "No blow lands on the character." in result["summary"]


def test_mf_s6_nothing_is_drawn_from_a_full_block_or_a_companion_who_stays_back() -> None:
    sim = battle("shield")
    intents(sim, "strike", "strike", "strike")
    rig(sim, 1)
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)
    assert "companion_hit" not in types(sim)
    companion.order(sim, "back")
    intents(sim, "strike", "strike", "strike")
    hits = types(sim).count("foe_hit")
    resolve_exchange(sim, "guard", None, Outcome.FAILURE)
    assert "companion_hit" not in types(sim) and types(sim).count("foe_hit") == hits
    assert sim.state.wounds


def test_mf_s6_order_changes_the_act_with_the_move() -> None:
    sim = battle("shield")
    assert "a shield can cover, strike, back" in refused(
        sim, "fight_move", move="guard", stat="vigor", order="tend"
    )
    call(sim, "fight_move", move="guard", stat="vigor", order="strike")
    ally = now(sim).ally
    assert ally is not None and ally.act == "strike"
    call(sim, "fight_move", move="guard", stat="vigor")
    assert ally.act == "strike" and types(sim).count("companion_ordered") == 1  # It lasts.
    assert "no companion" in refused(fighting(HOUND), "fight_move", move="guard", stat="vigor", order="back")
    assert_replays(sim)


def test_mf_s6_a_refused_move_gives_no_order() -> None:
    sim = battle("shield")
    sim.state.skills["firebolt"], sim.state.cooldowns["firebolt"] = 1, 2
    before = len(sim.events)
    move = {"move": "attack", "stat": "mind", "target": "f1", "skill": "firebolt", "order": "strike"}
    assert not apply_tool(sim, "fight_move", move).accepted
    assert not apply_tool(sim, "fight_move", {"move": "item", "item": "nothing", "order": "strike"}).accepted
    assert len(sim.events) == before


def test_mf_s6_tier_and_trust_move_their_chance() -> None:
    assert DATA.companions is not None
    act = DATA.companions.styles["shield"].acts["cover"]
    foe = now(battle()).foes[0]
    chances = [
        companion.hit_chance(DATA, tier, trusted, act, foe)
        for tier, trusted in ((1, False), (1, True), (2, False), (0, False), (9, True))
    ]
    assert chances == [50, 60, 65, 35, 95]


def test_mf_s6_a_downed_character_still_has_someone_fighting() -> None:
    sim = battle("mender", WOLF)
    now(sim).foes[0].hits_left = 1
    sim.emit(
        "effect_applied", {"kind": "damage", "amount": sim.state.hp, "source": "exchange", "reason": "x"}
    )
    sim.emit("downed", {"reason": "x"})
    rig(sim, 1)
    result = downed_exchange(sim)
    assert "Tam hits the scarred wolf for 35 HP" in result["summary"] and sim.state.fight is None
    healed = [p for t, p in sim.events if t == "effect_applied" and p["source"] == "companion"]
    assert sim.state.downed and not healed  # They cannot tend the Downed.


# Fights grow to match (the owner's answer: a near equal, and one more foe, or scale accordingly).


def test_mf_s6_a_fight_with_a_companion_has_one_more_of_the_weakest() -> None:
    sim = battle("blade", ELITE, WOLF, {**RAT, "name": "Rift Rat"})
    extra = now(sim).foes[-1]
    assert (extra.name, extra.threat, extra.hits_left) == ("Another Rift Rat", "minion", 1)
    assert [f.hits_left for f in now(sim).foes] == [3, 2, 1, 1]
    wolves = battle("blade", WOLF, WOLF)
    assert [f.name for f in now(wolves).foes][-1] == "Another scarred wolf"
    assert wolves.state.creatures["wolf"].met == 2  # The bestiary counts only the foes the story brought.
    assert "there is one more foe" in ledger_lines(wolves.events)[-1]


@pytest.mark.parametrize(
    ("foes", "hits"), [([ELITE], [6]), ([ELITE, ELITE], [6, 6]), ([RAT] * 4, [2, 2, 2, 2])]
)
def test_mf_s6_where_one_more_does_not_fit_each_foe_is_tougher(foes: list[Any], hits: list[int]) -> None:
    sim = battle("blade", *foes)
    assert [f.hits_left for f in now(sim).foes] == hits
    assert "the foes are tougher" in ledger_lines(sim.events)[-1]


def test_mf_s6_one_more_foe_pays_nothing() -> None:
    def paid(sim: Simulation) -> tuple[int, int, int]:
        for foe in now(sim).foes[:-1]:
            sim.emit("foe_hit", {"foe": foe.id, "name": foe.name, "hits": foe.hits_left, "damage": foe.hp})
        last = now(sim).foes[-1]
        last.hits_left = 1
        resolve_exchange(sim, "attack", last.id, Outcome.TRIUMPH)
        assert sim.state.fight is None
        loot = types(sim).count("loot_granted")
        return sim.xp_this_turn, loot, sim.state.creatures["wolf"].down

    alone = meet()
    call(alone, "start_fight", foes=[WOLF, WOLF], reason="they come")
    assert paid(battle("blade", WOLF, WOLF)) == paid(alone)


def test_mf_s6_what_a_companion_fells_still_pays_xp() -> None:
    sim = battle("blade", WOLF)
    now(sim).foes[0].hits_left = 1
    intents(sim, "guard")
    rig(sim, 1)
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)
    assert sim.state.fight is None and sim.xp_this_turn > 0  # It still pays as any fallen foe does.


def test_mf_s6_hidden_feats_count_only_the_characters_own_fight() -> None:
    sim = battle("blade", WOLF, WOLF)
    fought = sim.deeds.fight
    assert fought is not None and fought.foes == 2  # Not the one more foe.
    intents(sim, "guard", "guard", "guard")
    now(sim).foes[0].hits_left = 1
    rig(sim, 1)
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)
    assert now(sim).foes[0].hits_left == 0 and fought.felled == 0
    now(sim).foes[2].hits_left = 1
    rig(sim, 100)
    resolve_exchange(sim, "attack", "f3", Outcome.TRIUMPH)
    assert now(sim).foes[2].hits_left == 0 and fought.felled == 0  # The one more foe.


def test_mf_s6_a_companion_keeps_up_with_the_characters_tier() -> None:
    sim = joined()
    sim.state.level = 11
    held = companion.fighter(sim.state, DATA)
    assert held is not None and held["tier"] == 2


# J3: they fall.


def test_mf_s6_down_then_hurt_then_fit() -> None:
    sim = battle("blade", word="friendly")
    fell(sim)
    assert "Tam is down" in due_material(sim.state, WORLD)
    call(sim, "end_fight", reason="the wolves break off")
    assert sim.state.companion is not None and sim.state.companion.search_until is None
    sim = turn(sim)
    call(sim, "start_fight", foes=[WOLF, WOLF], reason="again")
    assert now(sim).ally is None and len(now(sim).foes) == 2  # Hurt: they travel, and nothing grows.
    call(sim, "end_fight", reason="over")
    sim = next_day(sim, 3)
    call(sim, "start_fight", foes=[WOLF], reason="again")
    assert now(sim).ally is not None


def test_mf_s6_parting_and_rejoining_heals_nobody() -> None:
    sim = battle()
    fell(sim)
    call(sim, "end_fight", reason="over")
    companion.part(sim)
    sim = turn(sim)
    call(sim, "offer_companion", npc="Tam", style="blade", **VALUES)
    companion.answer(sim, yes=True)
    assert companion.fighter(sim.state, DATA) is None


def left_behind() -> Simulation:
    sim = battle()
    fell(sim)
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    held = sim.state.companion
    assert held is not None and held.search_until == sim.state.day + 7
    return turn(sim)


def test_mf_s6_left_behind_opens_a_search() -> None:
    sim = left_behind()
    assert "Left behind: Tam" in due_material(sim.state, WORLD)
    call(sim, "start_fight", foes=[WOLF], reason="alone now")
    assert now(sim).ally is None


def test_mf_s6_a_reckoning_leaves_the_fallen_behind_but_not_the_standing() -> None:
    for down in (True, False):
        sim = battle()
        if down:
            fell(sim)
        rig(sim, 100)
        go_down(sim)
        while sim.state.fight is not None:
            downed_exchange(sim)
        held = sim.state.companion
        assert sim.state.reckonings == 1 and held is not None and (held.search_until is not None) is down


def test_mf_s6_someone_hurt_before_the_fight_comes_along_when_the_character_flees() -> None:
    sim = battle()
    fell(sim)
    call(sim, "end_fight", reason="over")
    sim = turn(sim)
    call(sim, "start_fight", foes=[WOLF], reason="again")
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    assert sim.state.companion is not None and sim.state.companion.search_until is None


def test_mf_s6_search_needs_a_check_once_a_day() -> None:
    assert "left behind" in refused(joined(), "request_check", **FIND)
    sim = left_behind()
    assert "hard at challenge_tier 1" in refused(sim, "request_check", **{**FIND, "difficulty": "routine"})
    checked = call(sim, "request_check", **FIND)
    sim.checks[checked["check_id"]] = Outcome.FAILURE
    companion.settle(sim)
    assert "once a day" in refused(turn(sim), "request_check", **FIND)
    assert "Tam is not found today" in ledger_lines(sim.events)
    call(next_day(sim), "request_check", **FIND)


def test_mf_s6_found_in_time_returns_them_hurt() -> None:
    sim = next_day(left_behind(), 5)
    sim = turn(sim)
    checked = call(sim, "request_check", **FIND)
    sim.checks[checked["check_id"]] = Outcome.SUCCESS_AT_COST
    companion.settle(sim)
    held = sim.state.companion
    assert held is not None and held.search_until is None
    assert who(sim).hurt_until == sim.state.day + 3
    assert_replays(sim)


def test_mf_s6_search_lapses_and_they_are_lost() -> None:
    sim = next_day(left_behind(), 7)
    companion.settle(sim)
    assert sim.state.companion is not None  # The seventh day still counts.
    sim = next_day(sim)
    companion.settle(sim)
    assert sim.state.companion is None and who(sim).gone
    assert "is lost" in refused(
        sim, "remember_deed", npc="Tam", kind="help", deed="You looked hard", how="saw"
    )
    assert "never found" in due_material(sim.state, WORLD)
    assert_replays(sim)


def test_mf_s6_giving_up_the_search_loses_them() -> None:
    sim = left_behind()
    assert "give up looking" in companion.part(sim)
    assert who(sim).gone


# J4: they part.


def test_mf_s6_part_by_choice() -> None:
    sim = joined()
    assert "part ways" in companion.part(sim)
    assert sim.state.companion is None and who(sim).disposition == "trusted" and not who(sim).gone
    with pytest.raises(Rejected, match="middle of a fight"):
        companion.part(battle())


def test_mf_s6_neutral_warns_once_for_each_drop() -> None:
    sim = joined(word="friendly")
    who(sim).trust = 25
    told = []
    for kind in ("harm", None, None, "help", "harm", None):
        if kind:
            deed(sim, kind, f"You did a thing number {'one ' * len(told)}")
        companion.settle(sim)
        told.append("no longer sure" in due_material(sim.state, WORLD))
        sim = next_day(sim)
    assert told == [True, False, False, False, True, False]
    assert_replays(sim)


def test_mf_s6_leaves_when_wary_but_never_in_a_fight() -> None:
    sim = battle()
    who(sim).trust, who(sim).disposition = -30, "wary"
    companion.settle(sim)
    assert sim.state.companion is not None
    call(sim, "end_fight", reason="over")
    companion.settle(sim)
    assert sim.state.companion is None and "no longer trust you" in ledger_lines(sim.events)[-1]


def test_mf_s6_betrayal_ends_it_at_once() -> None:
    sim = battle()
    deed(sim, "betrayal", "You left them to the wolves")
    companion.settle(sim)
    assert sim.state.companion is None and now(sim).ally is None
    assert who(sim).disposition != "hostile" and "betrayed" in ledger_lines(sim.events)[-1]


def test_mf_s6_no_visit_from_someone_already_here_or_lost() -> None:
    sim = meet("friendly")
    deed(sim, "help", "You hauled the load for them")
    sim = next_day(sim)
    assert trust.visitor(sim.state) is not None
    lost = sim.state.model_copy(deep=True)
    next(n for n in lost.npcs if n.name == "Tam").gone = True
    assert trust.visitor(lost) is None
    sim.emit("companion_joined", {"npc": who(sim).id, "name": "Tam", "style": "blade", "since_day": 0})
    assert trust.visitor(sim.state) is None


# J8: old saves.


def test_mf_s6_old_payloads_have_no_companion() -> None:
    state = make().state.model_dump(mode="json")
    for key in ("companion", "companion_offer"):
        del state[key]
    for npc in state["npcs"]:
        del npc["hurt_until"], npc["gone"]
    old = GameState.model_validate(state)
    assert old.companion is None and all(isinstance(n, Npc) and not n.gone for n in old.npcs)
    assert old == make().state


def test_mf_s6_a_reroll_decides_the_search_and_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = left_behind()
    checked = call(sim, "request_check", **FIND)
    sim.checks[checked["check_id"]] = Outcome.FAILURE
    monkeypatch.setattr("pantheon.engine.oaths.rerolls_left", lambda *_: 1)
    rerolled = reroll(sim, checked["check_id"])
    found = rerolled["outcome"] != "failure"
    assert rerolled["summary"].startswith("Tam is found" if found else "Tam is not found")
    companion.settle(sim)
    assert sim.state.companion is not None and (sim.state.companion.search_until is None) is found


def test_mf_s6_a_search_counts_on_the_day_it_was_rolled_and_never_too_late() -> None:
    sim = left_behind()
    checked = call(sim, "request_check", **FIND)
    sim.checks[checked["check_id"]] = Outcome.FAILURE
    call(sim, "advance_time", span="days", count=1, reason="the search took all night")
    companion.settle(sim)
    call(turn(sim), "request_check", **FIND)
    late = next_day(left_behind(), 8)
    assert "too late" in refused(late, "request_check", **FIND)


def test_mf_s6_every_companion_event_reads_plainly_in_the_ledger() -> None:
    sim = battle("shield")
    fell(sim)
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    companion.part(sim)
    told = "\n".join(ledger_lines([*sim.history, *sim.events]))  # type: ignore[attr-defined]
    for line in (
        "[bold]Tam would travel with you[/bold], as a shield",
        "Tam takes 1 hit from the scarred wolf and goes down",
        "Tam is hurt, and fights again on",
        "[bold]Tam is left behind.[/bold] Find them by",
        "[bold]Tam is gone from your side:[/bold] they were never found",
    ):
        assert line in told
    choice = [("companion_declined", {"npc": "x", "name": "Tam", "reason": "refused"})]
    assert ledger_lines(choice) == ["Tam goes their own way"]


# Foes with a grudge (D-171) met with a companion along.


def test_mf_s6_the_one_more_foe_never_holds_a_grudge() -> None:
    sim = battle("blade", WOLF, WOLF)
    now(sim).foes[-1].hits_left = 9  # Else the strongest foe standing.
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    assert [g.name for g in sim.state.grudges] == ["the scarred wolf"]


def test_mf_s6_a_foe_that_comes_back_is_tougher_and_still_comes_alone() -> None:
    sim = battle("blade", WOLF, WOLF)
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    sim = next_day(sim, 12)
    grudges.refresh(sim)
    held = sim.state.grudges[0]
    assert (held.threat, held.extra_hits) == ("elite", 0)
    held.extra_hits = 1  # The step above an elite.
    call(sim, "start_fight", grudge=held.id, reason="it found them")
    assert [f.hits_left for f in now(sim).foes] == [(3 + 1) * 2]


def test_mf_s6_nobody_with_a_grudge_joins_and_no_companion_is_a_foe() -> None:
    sim = joined()
    tam = {"name": "tam", "tier": 1, "threat": "standard", "person": True}
    assert "never fights against" in refused(sim, "start_fight", foes=[tam], reason="x")
    companion.part(sim)
    sim = turn(sim)
    sim.state.grudges.append(
        Grudge(
            id=1,
            name="Tam",
            tier=1,
            threat="standard",
            person=True,
            cause="fled",
            day=0,
            returns_on=9,
        )
    )
    assert "grudge" in refused(sim, "offer_companion", npc="Tam", style="blade", **VALUES)


def test_mf_s6_felling_only_the_one_more_foe_marks_no_windfall(monkeypatch: pytest.MonkeyPatch) -> None:
    felled = []
    monkeypatch.setattr("pantheon.engine.talents.fight_marks", lambda *a, **_: felled.append(a[-1]))
    for foe in ("f3", "f1"):
        sim = battle("blade", WOLF, WOLF)
        next(f for f in now(sim).foes if f.id == foe).hits_left = 1
        rig(sim, 100)
        resolve_exchange(sim, "attack", foe, Outcome.SUCCESS)
        assert not next(f for f in now(sim).foes if f.id == foe).hits_left
    assert felled == [False, True]


def test_mf_s6_a_blow_the_companion_took_lends_no_element(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = battle("shield")
    one_talent.hold(sim.state, "thief_of_weather")
    now(sim).foes[0].affinity = "flame"
    intents(sim, "strike", "strike", "guard")
    drawn = [now(sim).foes[0]]
    monkeypatch.setattr("pantheon.engine.companion.draw", lambda *_: (drawn, []))
    resolve_exchange(sim, "attack", "f3", Outcome.FAILURE)
    assert "element_lent" not in types(sim) and sim.state.wounds
