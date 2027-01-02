"""Conjuring (MF15.S7, D-247, docs/specs/affinity-conjuring-summoning.md): what stands beside the character,
the right weapon, and the skills with a rule of their own. The rules are ENG-01's."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own, rare_story
from pantheon.engine.checks import Outcome
from pantheon.engine.own.conjuring import PICKED, SHAPES, things
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.fight_cards import fight_card
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_force import near, on, shows, use, wait
from tests.engine.own.test_shadow import TWO, percent, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.engine.test_rare_story_d208 import DATA as STORY
from tests.engine.test_rare_story_d208 import told, wont
from tests.engine.test_rare_story_d208 import use as wonder
from tests.engine.test_rest_skills_regions import assert_replays
from tests.engine.test_trust import meet, next_day
from tests.test_effects import BRUTE, armed
from tests.test_session_tricks import GUARD, PLAIN, TALK, Table

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
STAND = ("conjure_sword", "conjure_shield", "conjure_net", "all_swords_strike")
WEAPONS = ("conjure_weapon", "every_weapon")


def ready(*skills: str, foes: tuple[dict[str, Any], ...] = (BRUTE,), hits: int = 60) -> Simulation:
    return facing(*skills, foes=foes, hits=hits)


def up(sim: Simulation) -> list[str]:
    return [t.kind for t in things(sim.state)]


def marks(sim: Simulation, n: int = 0) -> set[str]:
    return set(own.foe_marks(sim.state, DATA, the(sim).foes[n]))


def make(sim: Simulation, *kinds: str) -> Simulation:
    """What stands, all of it made now."""
    now = the(sim).exchange
    sim.emit("own_changed", {"key": "things", "to": " ".join(f"{k}:{now}" for k in kinds)})
    return sim


# Things That Stand ------------------------------------------------------------------------------------------


def test_eng01_a_sword_attacks_every_fourth_turn(force: Any) -> None:
    force(HIT)
    sim = ready(*STAND)
    hits = [lost(use(sim, "conjure_sword"), "f1"), *(lost(wait(sim), "f1") for _ in range(8))]
    assert hits == [0, 0, 0, 0, 1, 0, 0, 0, 1]


def test_eng01_three_stand_and_a_fourth_ends_the_oldest(force: Any) -> None:
    force(HIT)
    sim = ready(*STAND)
    for skill in ("conjure_net", "conjure_sword", "conjure_sword"):
        use(sim, skill, intent="guard")
    assert up(sim) == ["net", "sword", "sword"]
    done = use(sim, "conjure_sword", intent="guard")
    assert up(sim) == ["sword"] * 3 and "net, is gone" in done["result"]["summary"]
    assert use(sim, "all_swords_strike", "attack")["result"]["hits"] == 1 + 3
    assert up(sim) == ["sword"] * 3
    make(sim, "sword", "net")  # A net is no blade.
    assert use(sim, "all_swords_strike", "attack")["result"]["hits"] == 1 + 1


def test_eng01_a_shield_takes_half_of_the_next_attack(force: Any) -> None:
    force(MISS)
    sim = ready(*STAND)
    whole = damage(wait(sim, "heavy")["events"])
    make(sim, "shield")
    wait(sim, "guard")
    assert up(sim) == ["shield"]  # Nobody attacked.
    assert damage(wait(sim, "heavy")["events"]) == near(whole / 2) and up(sim) == []
    assert damage(wait(sim, "heavy")["events"]) == near(whole)


def test_eng01_one_shield_meets_one_attack_of_several(force: Any) -> None:
    force(MISS)
    sim = make(ready(*STAND, foes=(BRUTE, BRUTE)), "shield", "shield")
    wait(sim, "strike")
    assert up(sim) == [] and all("shielded" in f.own for f in the(sim).foes)


def test_eng01_a_net_waits_for_a_heavy_attack_and_never_locks_a_foe(force: Any) -> None:
    force(MISS)
    sim = make(ready(*STAND, foes=TWO), "net", "net")
    wait(sim, "strike")
    assert up(sim) == ["net", "net"]
    shows(armed(sim), 1, "heavy")
    assert "net falls on" in wait_as_shown(sim)
    assert up(sim) == ["net"]
    shows(armed(sim), 1, "heavy")
    wait_as_shown(sim)
    assert up(sim) == ["net"]  # The same foe can't be stopped again so soon.


def wait_as_shown(sim: Simulation) -> str:
    return str(move(sim, move="guard")["result"]["summary"])


def test_eng01_a_net_is_not_wasted_on_the_foe_you_just_stopped(force: Any) -> None:
    force(HIT)
    sim = make(ready(*STAND), "net")
    move(armed(sim, "heavy"), move="attack", target="f1")
    assert up(sim) == ["net"]


# The Right Weapon -------------------------------------------------------------------------------------------


def test_eng01_each_weapon_does_its_own_thing(force: Any) -> None:
    force(HIT)
    sim = ready(*WEAPONS)
    assert struck(use(sim, "conjure_weapon", "attack", choice="axe")) == 2
    assert struck(use(sim, "conjure_weapon", "attack", "guard", choice="hammer")) == 1
    assert struck(use(sim, "conjure_weapon", "attack", "guard", choice="spear")) == 0
    assert struck(use(sim, "every_weapon", "attack", "guard")) == 2


def test_eng01_when_it_misses_a_spear_keeps_the_foe_off_and_an_axe_leaves_you_open(force: Any) -> None:
    force(MISS)
    sim = ready(*WEAPONS)
    took = {}
    for shape in ("hammer", "axe", "spear", "every"):
        sim.state.wounds = 0
        skill, more = ("every_weapon", {}) if shape == "every" else ("conjure_weapon", {"choice": shape})
        took[shape] = damage(use(sim, skill, "attack", "heavy", **more)["events"])
    whole = took["hammer"]
    assert took["axe"] == near(whole * 3 / 2) and took["spear"] == near(whole / 2) == took["every"]


def test_eng01_the_last_weapon_can_not_be_chosen_again_and_one_must_be(force: Any) -> None:
    force(MISS)
    sim = ready(*WEAPONS)
    armed(sim)
    shot = {"move": "attack", "target": "f1", "stat": "vigor", "skill": "conjure_weapon"}
    assert "needs a choice" in no(sim, "fight_move", **shot)
    move(sim, **{**shot, "choice": "axe"})
    assert "one of ['hammer', 'spear', 'sword', 'shield']" in no(sim, "fight_move", **shot, choice="axe")
    use(sim, "every_weapon", "attack")
    assert "one of ['hammer', 'spear', 'sword', 'shield']" in no(
        sim, "fight_move", **shot, choice="axe"
    )  # It changes nothing.


def shown(intent: str, shape: str, row: str) -> str:
    """What the card says before the roll of this weapon, for one row of its rolls."""
    sim = armed(ready(*WEAPONS), intent)
    check = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "conjure_weapon", "choice": shape}
    made = fight_card(sim.state, sim.rules, check)
    assert made is not None and f"You use a{'n' if shape == 'axe' else ''} {shape}" in str(made["does"])
    assert PICKED not in the(sim).own_words  # A look at the card changes nothing.
    return next(str(says) for label, says in made["rolls"]["rows"] if row in label)


def test_eng01_the_card_shows_what_the_weapon_you_choose_does() -> None:
    assert [("loses 35 HP" in shown("guard", s, "Success")) for s in SHAPES] == [False, True, False]
    assert ["loses 70 HP" in shown("strike", s, "Success") for s in SHAPES] == [True, False, False]


def test_eng01_with_both_paths_the_weapon_you_leave_stands_and_takes_no_place(force: Any) -> None:
    force(HIT)
    sim = ready(*STAND, *WEAPONS)
    use(sim, "conjure_weapon", "attack", choice="axe")
    assert up(sim) == []
    use(sim, "conjure_weapon", "attack", choice="spear")
    assert up(sim) == ["weapon"]
    hits = [lost(wait(sim), "f1") for _ in range(4)]
    assert hits == [0, 0, 0, 1]
    make(sim, "shield", "net", "sword")
    use(sim, "conjure_weapon", "attack", choice="axe")
    assert up(sim) == ["shield", "net", "sword"]


# Skills with a rule of their own ----------------------------------------------------------------------------


def test_eng01_an_anvil_floors_a_foe_and_hurts_a_raised_weapon_more(force: Any) -> None:
    force(HIT)
    sim = ready("falling_anvil")
    assert struck(use(sim, "falling_anvil", "attack")) == 1 and on(sim) == {"prone": 1}
    assert struck(use(sim, "falling_anvil", "attack", "heavy")) == 2


def test_eng01_lead_armour_on_you_or_on_a_foe(force: Any) -> None:
    force(HIT)
    sim = ready("lead_armour", foes=TWO)
    whole = percent(sim)
    use(sim, "lead_armour", choice="on me")
    assert percent(sim) == whole - next(
        int(str(e.params["defence"])) for e in DATA.effects if e.id == "own_lead_armour"
    )
    wait(sim)
    assert percent(sim) == whole
    use(sim, "lead_armour", choice="on f1")
    assert percent(sim) == near(whole / 4) and marks(sim) == {"in lead armour"} and marks(sim, 1) == set()
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 1  # It can't block either.
    armed(sim, "strike")
    assert own.blow(sim.state, DATA, the(sim).foes[0], 15) == 15


def test_eng01_spikes_hurt_the_first_who_comes_and_all_who_fall(force: Any) -> None:
    force(HIT)
    sim = ready("scatter_spikes", "falling_anvil", foes=THREE)
    first = [lost(use(sim, "scatter_spikes"), "f1"), lost(wait(sim), "f1")]
    assert first == [0, 0]  # New spikes wait for the next turn, and then for somebody to come.
    assert [lost(wait(sim, "strike"), "f1") for _ in range(2)] == [1, 0]
    use(sim, "scatter_spikes")
    assert lost(use(sim, "falling_anvil", "attack", "guard"), "f1") == 0  # It blocked, so it didn't fall.
    assert lost(use(sim, "falling_anvil", "attack"), "f1") == 1
    assert [lost(wait(sim), "f1") for _ in range(2)] == [0, 0]


def test_eng01_a_cage_holds_a_foe_until_you_attack_it(force: Any) -> None:
    force(HIT)
    sim = ready("drop_a_cage", foes=TWO)
    use(sim, "drop_a_cage", choice="on f1")
    assert percent(sim) == 0 and marks(sim) == {"in a cage"}
    armed(sim)
    more = {"move": "guard", "stat": "vigor", "skill": "drop_a_cage", "choice": "on f1"}
    sim.state.cooldowns.clear()
    assert "one of ['on me', 'on f2']" in no(sim, "fight_move", **more)
    force(MISS)
    done = attack(sim)
    assert "cage around" in done["result"]["summary"] and marks(sim) == set()


def test_eng01_in_your_own_cage_nothing_reaches_you_and_swords_go_on(force: Any) -> None:
    force(MISS)
    sim = make(ready("drop_a_cage", *STAND), "sword")
    for _ in range(4):
        wait(sim)
    done = use(sim, "drop_a_cage", choice="on me", intent="heavy")
    assert damage(done["events"]) == 0 and lost(done, "f1") == 1
    assert "inside your cage" in no(sim, "fight_move", move="attack", stat="vigor", target="f1")
    assert damage(wait(sim, "heavy")["events"]) == 0
    assert damage(wait(sim, "heavy")["events"]) > 0


def test_eng01_a_wall_leaves_you_one_foe(force: Any) -> None:
    force(MISS)
    sim = ready("wall_from_nothing", foes=THREE)
    sim.state.cooldowns.clear()
    assert "needs a target" in no(sim, "fight_move", move="guard", stat="vigor", skill="wall_from_nothing")
    use(sim, "wall_from_nothing", target="f2")
    assert [bool(marks(sim, n)) for n in range(3)] == [True, False, True]
    armed(sim, "heavy")
    assert [own.blow(sim.state, DATA, f, 30) for f in the(sim).foes] == [0, 30, 0]
    wait(sim)
    assert [own.blow(sim.state, DATA, f, 30) for f in the(sim).foes] == [30, 30, 30]


def test_eng01_a_rain_of_swords_falls_on_all_and_breaks_what_stands(force: Any) -> None:
    force(HIT)
    sim = make(ready("rain_of_swords", *STAND, foes=THREE), "sword", "net")
    done = use(sim, "rain_of_swords", "attack")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [3, 1, 1] and up(sim) == []


def test_eng01_a_ballista_is_wound_by_each_perfect_block(force: Any) -> None:
    force(HIT)
    sim = ready("standing_ballista", foes=TWO)
    use(sim, "standing_ballista")
    asked = {"move": "guard", "stat": "vigor", "choice": "fire f2"}
    armed(sim)
    assert "nothing to choose" in no(sim, "fight_move", **asked)
    wait(sim, "strike")
    move(armed(sim, "guard"), move="attack", target="f1")  # No block, so it isn't wound.
    force(MISS)
    wait(sim, "strike")  # A block that lets harm through doesn't wind it either.
    force(HIT)
    wait(sim, "strike")
    armed(sim)
    assert "First you fire" in str(fight_card(sim.state, sim.rules, asked))
    assert lost(wait(sim, choice="fire f2"), "f2") == 2 and the(sim).foes[0].hits_left > 55
    assert "nothing to choose" in no(sim, "fight_move", **asked)


# Joined skills ----------------------------------------------------------------------------------------------


def test_eng01_a_burning_sword_sets_alight_whom_it_hits(force: Any) -> None:
    force(HIT)
    sim = ready("burning_sword", *STAND)
    use(sim, "burning_sword")
    done = [wait(sim) for _ in range(5)]
    assert [lost(d, "f1") for d in done] == [0, 0, 0, 0, 1] and on(sim) == {"burning": 2}
    assert struck(use(sim, "all_swords_strike", "attack")) >= 2


def test_eng01_chains_hold_while_the_thing_stands(force: Any) -> None:
    force(HIT)
    sim = ready("sudden_chains", *STAND)
    use(sim, "sudden_chains", "attack")
    assert marks(sim) == set()  # Nothing stands.
    make(sim, "sword")
    use(sim, "sudden_chains", "attack")
    assert marks(sim) == {"chained"} and percent(sim) == 0
    make(sim, "")
    assert marks(sim) == set() and percent(sim) > 0
    make(sim, "sword")
    wait(sim)
    sim.emit(
        "own_changed", {"key": "things", "to": f"{the(sim).own_words['things']} net:{the(sim).exchange}"}
    )
    use(sim, "sudden_chains", "attack")
    wait(sim, "heavy")  # The chain is on the sword, so it holds when the net is gone or not.
    sim.emit("own_changed", {"key": "things", "to": the(sim).own_words["things"].split()[0]})
    assert up(sim) == ["sword"] and marks(sim) == {"chained"}


def test_eng01_a_spare_heart_keeps_you_up_once(force: Any) -> None:
    force(MISS)
    sim = ready("spare_heart")
    use(sim, "spare_heart")
    for left in (1, 0):
        sim.state.wounds = sim.state.max_hp - 1
        move(armed(sim, "heavy"), move="attack", target="f1")
        assert sim.state.hp == left


def test_eng01_statues_take_whole_attacks_and_do_nothing_else(force: Any) -> None:
    force(MISS)
    sim = make(ready("turn_to_statues", *STAND, foes=(BRUTE, HOUND)), "sword", "shield", "net")
    done = use(sim, "turn_to_statues", intent="heavy")
    assert damage(done["events"]) == 0 and up(sim) == ["net"]
    assert damage(wait(sim, "heavy")["events"]) > 0 and up(sim) == []
    assert "stone" not in str(own.chips(sim.state, DATA)).lower()
    make(sim, "sword")
    for _ in range(4):
        wait(sim)
    assert lost(use(sim, "turn_to_statues", intent="guard"), "f1") == 0  # Its turn has come, but it is stone.


@pytest.mark.parametrize("skill", ["burning_sword", "turn_to_statues"])
def test_eng01_without_its_path_it_is_only_a_block(force: Any, skill: str) -> None:
    force(HIT)
    sim = ready(skill)
    use(sim, skill)
    assert up(sim) == [] and own.chips(sim.state, DATA) == []


# The Epic ---------------------------------------------------------------------------------------------------


def test_eng01_a_castle_stands_until_dawn() -> None:
    sim = meet("friendly")
    assert "say where" in wont(sim, "castle_until_dawn")
    assert "stands on the hill" in wonder(sim, "castle_until_dawn", target="On the hill")
    assert "stands on the hill, with walls" in told(sim).replace("\n", " ")
    assert "until dawn" in rare_story.rows(sim.state, STORY)["castle_until_dawn"]
    sim = next_day(sim, 2)
    assert sim.state.wonders.castle is None
    assert_replays(sim)


def test_ui_the_page_unlocks_after_a_weapon_is_chosen(force: Any, tmp_path: Path, capsys: Any) -> None:
    """A turn that carries a choice hands back with a new version, or the page stays locked on "Sent"."""
    woke = {"affinity": "conjuring", "value": 30, "rank": 2, "reason": "t", "day": 0, "grown": 0}
    table = Table(
        tmp_path,
        capsys,
        ("affinity_value_changed", {**woke, "tenths": 0}),
        ("affinity_woke", woke),
        ("skill_gained", {"skill": "conjure_weapon", "rank": 1, "rarity": "common"}),
    )
    force(Outcome.TRIUMPH)
    table("begin", "I drive a spear at the first hound")
    before = table.screen()["version"]
    cast = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "conjure_weapon", "choice": "spear"}
    said = table("tool", "fight_move", json.dumps(cast))
    assert "Not accepted" not in said, said
    (tmp_path / "p.md").write_text("The spear takes the hound in the side.\n\n<<CHECK>>", "utf-8")
    assert "Not accepted" not in table("narrate", str(tmp_path / "p.md"))
    offered = table("tool", "suggest_actions", json.dumps({"actions": [GUARD, TALK, PLAIN]}))
    assert "ejected" not in offered, offered
    table("commit")
    assert table.screen()["version"] != before
