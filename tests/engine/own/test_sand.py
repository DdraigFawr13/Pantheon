"""Sand's two paths and its own skills (docs/specs/affinity-sand.md; MF15.S5, D-247)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.fight_cards import fight_card
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_force import blow, near, on, shows, use, wait
from tests.engine.own.test_shadow import TWO, percent, the
from tests.engine.test_magic import DATA, damage, fight, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.engine.test_rare_foes_d208 import go
from tests.test_effects import armed
from tests.test_session_tricks import GUARD, PLAIN, TALK, Table

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
SINK = ("quicksand", "drag_down", "sinkhole")
WEAR = ("scour", "grind_down")


def steps(sim: Simulation) -> list[int]:
    return [f.own.get("sunk", 0) for f in the(sim).foes]


def sunk(sim: Simulation, n: int) -> Simulation:
    sim.emit("own_changed", {"foe": "f1", "key": "sunk", "to": n})
    return sim


def marks(sim: Simulation, n: int = 0) -> set[str]:
    return set(own.foe_marks(sim.state, DATA, the(sim).foes[n]))


def bonus(sim: Simulation) -> int:
    """What Sand adds to the chance of a plain attack on the first foe."""
    return sum(n for _, n in own.check_bonuses(sim.state, DATA, own.Check("attack", None, "f1", None)))


# Sinking ----------------------------------------------------------------------------------------------------


def test_eng01_who_attacks_you_sinks_until_it_is_buried(force: Any) -> None:
    force(MISS)
    sim = facing(*SINK, foes=TWO, hits=30)
    shows(armed(sim), 1, "guard")
    whole = percent(sim)
    shows(armed(sim), 1, "guard")
    move(sim, move="attack", target="f1")
    assert steps(sim) == [1, 0] and marks(sim) == {"sunk"} and percent(sim) < whole
    for _ in range(2):
        shows(armed(sim), 1, "guard")
        move(sim, move="attack", target="f1")
    assert steps(sim) == [0, 0] and "buried" in on(sim)
    assert damage(shows(armed(sim), 1, "guard") and wait(sim, "guard")["events"]) == 0


def test_eng01_quicksand_drag_down_and_sinkhole(force: Any) -> None:
    force(HIT)
    sim = facing(*SINK, foes=TWO, hits=30)
    use(sim, "quicksand")
    assert steps(sim) == [2, 2]
    assert struck(use(sim, "drag_down", "attack")) == 3  # A foe that you hit doesn't attack.
    assert steps(sim) == [0, 0] and "buried" in on(sim, 1)
    sim = facing(*SINK, foes=THREE, hits=30)
    use(sim, "sinkhole", "attack")
    assert steps(sim) == [1, 2, 2]


# Worn Away --------------------------------------------------------------------------------------------------


def test_eng01_each_kind_of_sand_skill_wears_its_own_part_away(force: Any) -> None:
    force(HIT)
    sim = facing(*WEAR, "sand_spray", "dust_cloak", "shifting_step", hits=60)
    whole = percent(sim)
    use(sim, "sand_spray", "attack")
    assert marks(sim) >= {"block worn away"}
    use(sim, "dust_cloak")
    use(sim, "shifting_step", "flee", target="f1")
    assert marks(sim) >= {"block worn away", "weapon worn away", "footing worn away"}
    for _ in range(2):  # Until the sand is out of its eyes and the dust has settled.
        wait(sim)
    assert percent(sim) == whole * 90 // 100
    assert struck(attack(sim)) == 2  # All three: 1 more hit.
    assert struck(use(sim, "grind_down", "attack")) == 2 + 3  # Paths add 3 hits at most.


def test_eng01_scour_asks_what_to_wear_away_and_keeps_to_it(force: Any) -> None:
    force(HIT)
    sim = facing(*WEAR, hits=30)
    use(sim, "scour", "attack", choice="weapon")
    assert marks(sim) == {"weapon worn away"}
    said = str(fight_card(armed(sim).state, sim.rules, {
        "move": "attack", "stat": "vigor", "target": "f1", "skill": "scour", "choice": "footing"
    }))  # fmt: skip
    assert "you wear away its footing" in said
    assert "nothing to choose" in no(sim, "fight_move", move="guard", stat="vigor", choice="weapon")


def test_eng01_with_both_paths_a_burial_wears_a_part_away(force: Any) -> None:
    force(HIT)
    sim = facing(*SINK, *WEAR, hits=30)
    wait(sunk(sim, 2), "strike")
    assert "buried" in on(sim) and marks(sim) == {"block worn away"}


def test_eng01_a_worn_block_and_footing_count_for_every_attack(force: Any) -> None:
    force(HIT)
    sim = facing(*WEAR, hits=30)
    assert bonus(sim) == 0
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 0
    for part in ("block", "footing"):
        use(sim, "scour", "attack", choice=part)
    assert bonus(sim) == 5
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 1


# Skills with a rule of their own ----------------------------------------------------------------------------


def test_eng01_sand_stays_in_the_eyes_until_the_foe_blocks(force: Any) -> None:
    force(HIT)
    sim = facing("sand_spray", hits=30)
    whole = percent(sim)
    use(sim, "sand_spray", "attack", intent="guard")
    assert marks(sim) == {"sand in its eyes"}  # That block was up already.
    assert percent(sim) < whole and bonus(sim) == 10
    wait(sim, "strike")
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 1  # Its next block is no use.
    assert marks(sim) == set()


def test_eng01_grit_costs_a_hit_for_each_heavy_attack(force: Any) -> None:
    force(HIT)
    sim = facing("grit_strike", hits=30)
    assert lost(use(sim, "grit_strike", "attack", intent="heavy"), "f1") == 0  # The hit stopped that one.
    assert [lost(wait(sim, i), "f1") for i in ("strike", "heavy", "guard")] == [0, 1, 0]
    assert marks(sim) == {"grit in its joints"}


@pytest.mark.parametrize("foes,less", [(TWO[:1], 30), (TWO, 60), (THREE, 90)])
def test_eng01_dust_cloak_is_better_the_more_attack(force: Any, foes: Any, less: int) -> None:
    sim = facing("dust_cloak", foes=foes, hits=30)
    whole = percent(sim)
    force(HIT)
    use(sim, "dust_cloak")
    assert percent(sim) == whole * (100 - less) // 100
    wait(sim)
    assert percent(sim) == whole


def test_eng01_after_the_step_only_the_chosen_foe_can_attack(force: Any) -> None:
    sim = facing("shifting_step", foes=TWO, hits=30)
    assert damage(use(sim, "shifting_step", "flee", target="f2")["events"]) == 0
    assert percent(sim) == 0  # The first foe's.
    force(MISS)
    attack(sim)
    assert percent(sim) > 0


def test_eng01_whirling_sand_wanders_for_two_turns(force: Any) -> None:
    force(HIT)
    sim = facing("whirling_sand", foes=TWO, hits=30)
    done = [use(sim, "whirling_sand", "attack"), *(wait(sim) for _ in range(3))]
    assert [(lost(d, "f1"), lost(d, "f2")) for d in done] == [(0, 0), (0, 1), (1, 0), (0, 0)]


def test_eng01_storm_of_grit_weakens_and_then_hits_all(force: Any) -> None:
    force(HIT)
    sim = facing("storm_of_grit", foes=TWO, hits=30)
    whole = percent(sim)
    first = use(sim, "storm_of_grit", intent="guard")
    assert percent(sim) < whole
    done = [first, wait(sim), wait(sim), wait(sim)]
    assert [(lost(d, "f1"), lost(d, "f2")) for d in done] == [(0, 0), (0, 0), (1, 1), (0, 0)]
    assert percent(sim) == whole


@pytest.mark.parametrize("path", [(), SINK])
def test_eng01_desert_floor_sinks_all_with_the_path_or_without(force: Any, path: tuple[str, ...]) -> None:
    force(HIT)
    sim = facing("desert_floor", *path, foes=TWO, hits=30)
    whole = percent(sim)
    use(sim, "desert_floor", intent="guard")
    assert steps(sim) == [1, 1] and marks(sim) == {"sunk"} and percent(sim) < whole
    for _ in range(2):
        wait(sim)
    assert steps(sim) == [0, 0] and "buried" in on(sim) and "buried" in on(sim, 1)


def test_eng01_body_of_sand_halves_every_attack_for_three_turns(force: Any) -> None:
    sim = facing("body_of_sand", hits=30)
    whole = blow(sim, force)
    force(HIT)
    use(sim, "body_of_sand", intent="guard")
    assert [blow(sim, force) for _ in range(3)] == [near(whole / 2), near(whole / 2), whole]


def test_eng01_a_swallowed_weapon_is_gone_for_the_fight_and_can_be_dug_up(force: Any) -> None:
    force(HIT)
    sim = facing("swallow_a_weapon", hits=30)
    whole = percent(sim)
    use(sim, "swallow_a_weapon", "attack")
    assert percent(sim) == whole // 2 and marks(sim) == {"without its weapon"}
    name = the(sim).foes[0].name
    assert not own.lasting(sim.state, DATA)
    sim.emit("fight_ended", {"result": "victory", "exchanges": 1})
    (left,) = own.lasting(sim.state, DATA)
    assert name in left["does"] and "dig it up" in left["does"]
    fight(sim, "strike", foes=TWO)
    assert not sim.state.skill_notes["swallow_a_weapon"].get("whose")  # It stays where that fight was.


def test_eng01_the_joined_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*SINK, "wet_sand", "shallow_grave", hits=60)
    use(sim, "wet_sand")
    assert steps(sim) == [2]
    assert struck(use(sim, "shallow_grave", "attack", intent="guard")) in (0, 1)
    wait(sim, "strike")
    assert "buried" in on(sim) and struck(use(sim, "shallow_grave", "attack")) == 3
    sim = facing("sandblast", hits=60)
    use(sim, "sandblast", "attack", intent="strike")
    assert [lost(wait(sim, i), "f1") for i in ("guard", "strike", "guard")] == [1, 0, 0]
    sim = facing("bite_from_below", hits=60)
    whole = blow(sim, force)
    assert blow(sim, force, "bite_from_below") == near(whole / 2)
    force(HIT)
    assert struck(use(sim, "bite_from_below", "attack", intent="guard")) == 1
    sim = facing("bite_from_below", foes=TWO, hits=60)
    assert damage(use(sim, "bite_from_below", "attack")["events"]) == 0  # The other foe's misses too.


def test_eng01_what_the_ground_gave_up_becomes_a_thread() -> None:
    sim = facing("sand_spray")
    sim.emit("fight_ended", {"result": "victory", "exchanges": 1})
    with pytest.raises(Rejected, match="target must say"):
        go(sim, "uncover_the_past")
    done = go(sim, "uncover_the_past", target="a cellar  door")
    (hook,) = of(done["events"], "hook_registered")
    assert "a cellar door" in str(hook) and "It stays open" in str(done["result"])


def test_ui_the_page_unlocks_after_a_scour_with_its_choice(force: Any, tmp_path: Path, capsys: Any) -> None:
    """A turn that carries a choice hands back with a new version, or the page stays locked on "Sent"."""
    woke = {"affinity": "sand", "value": 30, "rank": 2, "reason": "t", "day": 0, "grown": 0}
    table = Table(
        tmp_path,
        capsys,
        ("affinity_value_changed", {**woke, "tenths": 0}),
        ("affinity_woke", woke),
        ("skill_gained", {"skill": "scour", "rank": 1, "rarity": "common"}),
    )
    force(Outcome.TRIUMPH)  # Even if the hound blocks.
    table("begin", "I scour the first hound's footing away")
    before = table.screen()["version"]
    cast = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "scour", "choice": "footing"}
    said = table("tool", "fight_move", json.dumps(cast))
    assert "wears away the footing" in said, said
    (tmp_path / "p.md").write_text("The dirt slides from under the hound.\n\n<<CHECK>>", "utf-8")
    assert "Not accepted" not in table("narrate", str(tmp_path / "p.md"))
    table("tool", "suggest_actions", json.dumps({"actions": [GUARD, TALK, PLAIN]}))
    table("commit")
    assert table.screen()["version"] != before
