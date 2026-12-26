"""Back Way (MF16.S10c, D-251; docs/specs/varied-skills/s10.md): the fight that was left goes on, once, as it
was, and nothing in it pays twice."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, Vow, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.session import Session
from tests.conftest import WORLD
from tests.engine.own.test_hooks import HIT, MISS
from tests.engine.own.test_shadow import the
from tests.engine.own.test_varied_s6 import card, play, shows
from tests.engine.test_companion import battle
from tests.engine.test_magic import DATA, damage, force, of
from tests.engine.test_own import awake, facing
from tests.engine.test_play_types_outside import do, no
from tests.engine.test_rest_skills_regions import turn
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

BACK = "x_cutpurse_back_way"
WOLF = {"name": "Grey wolf", "tier": 1, "threat": "minion", "creature": "wolf"}
BOAR = {"name": "Old boar", "tier": 1, "threat": "elite", "creature": "boar"}
MARA = {"name": "Mara Voss", "tier": 1, "threat": "elite", "person": True}


def fell(sim: Simulation, *ids: str) -> None:
    for foe in the(sim).foes:
        if foe.id in ids:
            sim.emit("foe_hit", {"foe": foe.id, "name": foe.name, "hits": 9, "damage": foe.hp})


def left(force: Any, *skills: str, foes: tuple[dict[str, Any], ...] = (BOAR, WOLF)) -> Simulation:
    """A fight left by the back way, the boar hurt and the wolf down."""
    sim = facing(BACK, *skills, foes=foes)
    force(HIT)
    the(sim).foes[0].hp = the(sim).foes[0].max_hp
    hurt = the(sim).foes[0].hit_hp
    sim.emit("foe_hit", {"foe": "f1", "name": foes[0]["name"], "hits": 1, "damage": hurt})
    fell(sim, *(f.id for f in the(sim).foes[1:]))
    done = play(armed(sim), BACK, "flee")
    assert done["result"]["fight_over"] and sim.state.left_fight is not None
    return sim


def back(sim: Simulation) -> dict[str, Any]:
    return do(sim, "start_fight", back=True, reason="the cellar hatch")


def win(sim: Simulation) -> list[tuple[str, dict[str, Any]]]:
    """The last foe falls to the character."""
    start = len(sim.events)
    the(sim).standing[0].hp = 1
    play(armed(sim, "guard"))
    if sim.state.fight is not None:
        play(armed(sim, "strike"))
    assert sim.state.fight is None
    return sim.events[start:]


def test_eng01_the_foes_are_as_they_were_left_and_none_strikes_first(force: Any) -> None:
    sim = left(force)
    boar = sim.state.left_fight.fight.foes[0]  # type: ignore[union-attr]
    assert 0 < boar.hp < boar.max_hp
    sim = turn(sim)
    begun = back(sim)["events"]
    foes = the(sim).foes
    assert (foes[0].hp, foes[1].hp, len(the(sim).standing)) == (boar.hp, 0, 1)
    assert "You are back in the fight:[/bold] Old boar" in ledger_lines(begun, DATA)[0]
    force(MISS)
    assert damage(play(armed(sim), how="attack")["events"]) == 0
    assert damage(play(armed(sim), how="attack")["events"]) > 0


def test_eng01_what_was_used_up_or_waits_is_not_fresh_and_conditions_end(force: Any) -> None:
    sim = facing(BACK, "grapple_line", foes=(BOAR,))
    force(HIT)
    play(armed(sim), "grapple_line", "flee", choice="up")
    the(sim).foes[0].conditions["burning"] = 9
    sim.emit("skill_spent", {"skill": "grapple_line", "pool": "stamina", "cost": 0, "cooldown": 5})
    assert sim.state.cooldowns == {"grapple_line": 5}
    start = len(sim.events)
    assert apply_tool(sim, "fight_move", {"move": "flee", "stat": "agility", "skill": BACK}).accepted
    assert of(sim.events[start:], "fight_kept") and sim.state.cooldowns == {}
    waits = sim.state.left_fight.cooldowns  # type: ignore[union-attr]
    back(sim)
    assert sim.state.cooldowns == waits and waits["grapple_line"] > 0
    assert the(sim).own["grapple_line_up"] and not the(sim).foes[0].conditions
    sim.state.cooldowns.clear()
    assert "once a fight" in no(sim, "fight_move", move="flee", stat="agility", skill=BACK)
    play(armed(sim), how="flee")  # Away without it: the way is not open a second time.
    assert sim.state.fight is None and sim.state.left_fight is None
    assert "no fight to come back into" in no(sim, "start_fight", back=True, reason="again")


def test_eng01_only_a_flight_that_works_keeps_the_fight(force: Any) -> None:
    sim = facing(BACK, "bound_away")
    force(MISS)
    play(armed(sim), BACK, "flee")
    force(HIT)
    play(armed(sim), "bound_away", "flee")
    assert sim.state.fight is None and sim.state.left_fight is None


@pytest.mark.parametrize("ends", ["rest", "day", "arrived", "rift_entered", "rift_left", "reckoning"])
def test_eng01_the_way_shuts(force: Any, ends: str) -> None:
    sim = left(force)
    do(sim, "advance_time", span="hours", count=2, reason="a bandage and a drink")
    assert sim.state.left_fight is not None and own.lasting(sim.state, DATA)
    payloads: dict[str, tuple[str, dict[str, Any]]] = {
        "rest": ("time_advanced", {"minutes": 60, "span": "rest", "reason": "x"}),
        "day": ("time_advanced", {"minutes": 22 * 60, "span": "hours", "reason": "x"}),
        "arrived": ("arrived", {"region": sim.state.region, "place": "x"}),
        "rift_entered": ("rift_entered", {"rift": "x"}),
        "rift_left": ("rift_left", {}),
        "reckoning": ("reckoning", {"count": 1}),
    }
    sim.emit(*payloads[ends])
    assert sim.state.left_fight is None and not own.lasting(sim.state, DATA)


def test_eng01_player_and_narrator_are_told_while_it_is_open(force: Any) -> None:
    sim = left(force)
    assert "Old boar, once" in own.lasting(sim.state, DATA)[0]["does"]
    assert "start_fight with back: true" in due_material(sim.state, WORLD, 2)
    assert "no foes" in no(sim, "start_fight", back=True, foes=[WOLF], reason="x")
    back(sim)
    assert not own.lasting(sim.state, DATA) and "back: true" not in due_material(sim.state, WORLD, 2)
    assert "10 more chances in 100" in card(facing(BACK), move="flee", skill=BACK)


def test_eng01_each_foe_pays_once_and_the_won_fight_is_searched(force: Any) -> None:
    def tally(sim: Simulation) -> tuple[int, int, int, int]:
        paid = [p["foe"] for p in of(sim.events, "xp_gained") if p.get("foe")]
        assert len(paid) == len(set(paid)) == 2
        beasts = sim.state.creatures
        searched = len(of(sim.events, "loot_granted"))
        return len(paid), searched, beasts["wolf"].down + beasts["boar"].down, beasts["wolf"].met

    sim = left(force)
    assert not of(sim.events, "loot_granted")
    back(sim)
    win(sim)
    plain = facing(BACK, foes=(BOAR, WOLF))
    force(HIT)
    fell(plain, "f2")
    win(plain)
    assert tally(sim) == tally(plain)


def test_eng01_a_vow_counts_a_foe_once(force: Any) -> None:
    sim = facing(BACK, foes=(BOAR, WOLF))
    sim.state.vows.append(
        Vow(id=1, words="x", kind="foes", size="great", target="wolf", tier=1, need=9, turn=0)
    )
    force(HIT)
    fell(sim, "f2")
    play(armed(sim), BACK, "flee")
    assert sim.state.vows[0].done == 1
    back(sim)
    win(sim)
    assert sim.state.vows[0].done == 1


def test_eng01_a_vow_about_lives_breaks_for_a_life_once(force: Any) -> None:
    """The person slain before the flight broke the vow then; a vow made since is not broken by them."""
    sim = left(force, foes=(BOAR, MARA))
    sim.state.vows.append(
        Vow(id=1, words="x", kind="rule", size="great", target="people", tier=1, need=9, turn=0)
    )
    back(sim)
    win(sim)
    assert [v.id for v in sim.state.vows] == [1]


def test_eng01_the_grudge_over_the_flight_ends_with_the_fight(force: Any) -> None:
    sim = left(force, foes=(MARA, WOLF))
    assert [g.name for g in sim.state.grudges] == ["Mara Voss"]
    back(sim)
    loot = len(of(sim.events, "loot_granted"))
    assert the(sim).foes[0].sore == sim.state.grudges[0].id and the(sim).foes[0].grudge is None
    done = win(sim)
    assert [p["how"] for p in of(done, "grudge_ended")] == ["beaten"] and not sim.state.grudges
    assert len(of(sim.events, "loot_granted")) - loot == 2  # One search each: it was no rematch.


def test_eng01_the_page_counts_a_person_met_once(force: Any) -> None:
    sim = left(force, foes=(MARA, WOLF))
    back(sim)
    fell(sim, "f1")
    logged = [{"type": kind, "payload": payload} for kind, payload in sim.events]
    seen = Session.codex(cast("Session", SimpleNamespace(world=WORLD)), sim.state, logged)["bestiary"]
    assert [(b["name"], b["met"], b["down"]) for b in seen if b["name"] == "Mara Voss"] == [
        ("Mara Voss", 1, 1)
    ]


def test_eng01_leaving_it_again_leaves_one_grudge(force: Any) -> None:
    sim = left(force, foes=(MARA, WOLF))
    back(sim)
    force(HIT)
    play(armed(sim), how="flee")
    assert len(sim.state.grudges) == 1 and sim.state.grudges[0].cause == "fled"


def test_eng01_the_tally_of_the_fight_goes_on(force: Any) -> None:
    sim = left(force)
    before = sim.deeds.left
    assert before is not None and before.felled == 1 and sim.deeds.fight is None
    back(sim)
    assert sim.deeds.fight == before and sim.deeds.left is None


def test_eng01_a_companion_comes_back_as_hurt_as_they_left() -> None:
    sim = battle("blade", BOAR)
    ally = the(sim).ally
    assert ally is not None and ally.hits_left > 1
    ally.hits_left -= 1
    sim.emit("own_changed", {"key": "back_way", "to": the(sim).exchange - 1})
    sim.emit("fight_kept", {"foes": ["f1"]})
    sim.emit("fight_ended", {"result": "fled"})
    back(sim)
    now = the(sim).ally
    assert now is not None and now.hits_left == ally.hits_left
    ledger_lines(sim.events, DATA)
    alone = battle("blade", BOAR)
    alone.emit("fight_kept", {"foes": ["f1"]})
    alone.emit("fight_ended", {"result": "fled"})
    alone.state.companion = None
    back(alone)
    assert the(alone).ally is None


def test_eng01_a_left_fight_is_saved_and_an_older_save_has_none(force: Any) -> None:
    sim = left(force)
    kept = GameState.model_validate_json(sim.state.model_dump_json())
    assert kept == sim.state
    old = sim.state.model_dump(mode="json")
    del old["left_fight"], old["deeds"]["left"]
    assert GameState.model_validate(old).left_fight is None


HANDS = sorted(
    s.id
    for s in DATA.skills
    if s.form in ("bolt", "strike", "ward", "guard", "wall", "mend", "bind", "sense", "move")
    and any(e.startswith("own_") for e in s.effects)
    and s.id != BACK
)
_MOVE = {
    "bolt": "attack",
    "strike": "attack",
    "move": "flee",
    "mend": "cast",
    "bind": "cast",
    "sense": "cast",
}


@pytest.mark.usefixtures("uncounted")
@pytest.mark.parametrize("part", range(4))
def test_eng01_every_skill_with_a_rule_goes_on_after_the_break(force: Any, part: int) -> None:
    """What a rule left on the fight must not break it once the character is back."""
    forms = {s.id: s.form for s in DATA.skills}
    played = returned = 0
    for skill in HANDS[part::4]:
        sim = facing(BACK, skill, foes=(BOAR, BOAR), hits=30)
        sim.state.wounds = 20
        ask = {"move": _MOVE.get(forms[skill], "guard"), "stat": "intellect", "skill": skill, "target": "f1"}

        def use(sim: Simulation = sim, ask: dict[str, Any] = ask) -> bool:
            sim.state.cooldowns.clear()
            return apply_tool(sim, "fight_move", ask).accepted

        force(Outcome.SUCCESS)
        played += use()
        if sim.state.fight is None or sim.state.fight.extra_move:
            continue
        if not apply_tool(sim, "fight_move", {"move": "flee", "stat": "agility", "skill": BACK}).accepted:
            continue
        if sim.state.left_fight is None:
            continue
        back(sim)
        returned += 1
        for _ in range(3):
            use()
            if sim.state.fight is None:
                break
            shows(sim, "strike", "strike")
            due_material(sim.state, WORLD, 2)
            apply_tool(sim, "fight_move", {"move": "attack", "stat": "vigor", "target": "f2"})
    assert min(played, returned) > len(HANDS[part::4]) * 3 // 4


def test_eng01_the_break_replays_from_its_events(force: Any) -> None:
    sim = awake(BACK, "x_cutpurse_lift")
    do(sim, "start_fight", foes=[BOAR, WOLF], reason="they come")
    force(HIT)
    for how in ({"move": "attack", "target": "f1"}, {"move": "flee", "skill": BACK}):
        do(sim, "fight_move", stat="agility", **how)
    assert sim.state.left_fight is not None
    back(sim)
    do(sim, "fight_move", stat="agility", move="attack", target="f1")
    assert the(sim).foes[0].hp < the(sim).foes[0].max_hp
    assert replay(sim.events) == sim.state
