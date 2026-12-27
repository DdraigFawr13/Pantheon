"""The ground changes: the twelve skills of MP2.S12 (docs/specs/play-types-2.md, Part B, the eighth rule;
D-198), what the ground gives two joined skills (docs/specs/affinity-own.md), and Part B's second offers.

The canon skills are used as they are; each check's outcome is forced, and so is each roll for a miss, so the
tests pin the rule, not the dice.
"""

from collections.abc import Callable
from typing import Any

import pytest

from pantheon.engine import combat, effects, magic, usable
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import downed_exchange
from pantheon.engine.progression import pick_skill
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Body, Ground, Shell, replay
from pantheon.engine.state import GameState as State
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems, _magic_problems
from pantheon.world.schemas import GroundRow
from tests.conftest import WORLD
from tests.engine.own.test_joined_skills import THREE, TWO, facing, use
from tests.engine.test_answers_and_ties import foes, left, lines
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_play_types import hit, stood, ward
from tests.engine.test_play_types_2 import marks, pair, put, taken
from tests.engine.test_play_types_outside import PATHS_MADE, ROWS, from_before, made, offers, older, rest
from tests.engine.test_stances_that_do_more import MENDING
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

LAYS = {
    "sheet_ice": "icy", "soak_the_ground": "wet", "break_the_ground": "broken", "tangled_ground": "overgrown",
    "put_out_the_lights": "dark",
}  # fmt: skip
NEW = {
    "sheet_ice": "frost", "through_the_ice": "frost", "soak_the_ground": "tide", "sweep_their_feet": "tide",
    "break_the_ground": "stone", "open_a_pit": "stone", "tangled_ground": "growth",
    "strangling_vines": "growth",
    "put_out_the_lights": "shadow", "strike_in_the_dark": "shadow", "slam_to_the_ground": "wind",
    "knock_together": "wind",
}  # fmt: skip
SECOND = DATA.affinity_rules.second_offer
AFFINITIES = set(DATA.affinities.all_named())
HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
Dice = Callable[..., list[int]]


@pytest.fixture
def slips(monkeypatch: pytest.MonkeyPatch) -> Dice:
    """Fix the 1-in-4 rolls: slips(1, 2) makes the first blow miss and the next ones land. Returns the
    rolls as they are asked for."""
    real = RngStreams.roll

    def setter(*rolls: int) -> list[int]:
        queue, asked = list(rolls), []

        def fake(rng: RngStreams, stream: str, sides: int) -> int:
            if (stream, sides) != ("world", 4):
                return real(rng, stream, sides)
            asked.append(sides)
            return queue.pop(0) if len(queue) > 1 else queue[0]

        monkeypatch.setattr(RngStreams, "roll", fake)
        return asked

    return setter


def ground(sim: Simulation) -> str | None:
    assert sim.state.fight is not None
    return sim.state.fight.ground.id if sim.state.fight.ground is not None else None


def lay(sim: Simulation, to: str) -> Simulation:
    """The ground is so, as if laid in this exchange."""
    assert sim.state.fight is not None
    up = Ground(id=to, since=sim.state.fight.exchange)
    sim.emit("ground_changed", {"ground": up.model_dump(), "tag": "set by the test"})
    return sim


def swing(sim: Simulation, intent: str = "strike") -> dict[str, Any]:
    """An exchange with a plain attack, every foe about to do `intent`."""
    return hit(armed(sim, intent))


def guard(sim: Simulation, skill: str | None = None, intent: str = "strike") -> dict[str, Any]:
    sim.state.wounds = sim.state.mana_spent = 0
    sim.state.cooldowns.clear()
    return move(armed(sim, intent), move="guard", **({"skill": skill} if skill else {}))


def lost(done: dict[str, Any], foe: str, source: str = "ground") -> int:
    return sum(
        p["hits"] for p in of(done["events"], "foe_hit") if (p["foe"], p.get("source")) == (foe, source)
    )


# Laying it -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("skill", "to"), LAYS.items())
def test_a_ward_changes_the_ground_whatever_the_roll(skill: str, to: str, force: Any, slips: Dice) -> None:
    slips(4)
    for outcome in (MISS, HIT):
        force(outcome)
        sim = stood(skill)
        done = ward(sim, skill)
        assert ground(sim) == to
        name = next(s.name for s in DATA.skills if s.id == skill)
        assert f"{name}: the ground is {to}." in done["result"]["summary"]
        assert f"{name}: the ground is {to}" in lines(done)


def test_a_new_ground_takes_the_place_of_the_old_and_the_same_keeps_its_clock(force: Any) -> None:
    force(MISS)
    sim = stood("tangled_ground", "break_the_ground")
    ward(sim, "tangled_ground")
    laid = sim.state.fight.ground  # type: ignore[union-attr]
    done = guard(sim, "tangled_ground")
    assert sim.state.fight.ground == laid and of(done["events"], "ground_changed") == []  # type: ignore[union-attr]
    assert "the ground stays overgrown" in done["result"]["summary"]
    guard(sim, "break_the_ground")
    assert ground(sim) == "broken"


# Icy and dark ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("to", "said"), [("icy", "slips on the ice and misses"), ("dark", "strikes at the dark and misses")]
)
def test_each_blow_may_miss(to: str, said: str, force: Any, slips: Dice) -> None:
    force(MISS)
    sim = pair()
    both = damage(swing(sim)["events"])
    asked = slips(1, 2)
    done = swing(lay(sim, to))
    assert 0 < damage(done["events"]) < both and asked == [4, 4]  # Rolled for each, and one missed.
    assert f"Titan {said}." in done["result"]["summary"] and f"Titan {said}" in lines(done)
    slips(1)
    assert damage(swing(sim)["events"]) == 0
    slips(2)
    assert damage(swing(sim)["events"]) == both


def test_the_turn_it_is_laid_counts(force: Any, slips: Dice) -> None:
    force(MISS)
    slips(1)
    sim = stood("sheet_ice")
    assert damage(ward(sim, "sheet_ice")["events"]) == 0


def test_only_a_blow_that_would_come_is_rolled_for(force: Any, slips: Dice) -> None:
    force(MISS)
    asked = slips(1)
    sim = lay(pair(), "icy")
    swing(sim, "guard")
    put(sim, "held", 3)
    put(sim, "frightened", 3, "f2")
    swing(sim)
    assert asked == []
    for to in ("wet", "overgrown", "broken"):
        swing(lay(stood(), to))
    swing(stood())
    assert asked == []  # Other ground, and plain ground, draw nothing: an old fight replays the same.


def test_a_foe_that_missed_is_no_striker(force: Any, slips: Dice) -> None:
    """What waits for whoever strikes does not find it; an answer meets the blow that comes."""
    force(MISS)
    slips(1, 2)
    sim = lay(pair("wickskin"), "icy")
    done = ward(sim, "wickskin")
    assert marks(done) == [("f2", "burning", 1)]
    slips(1, 2)
    sim = lay(pair("heavy_parry"), "icy")
    sim.state.mana_spent = 0
    done = move(armed(sim, "heavy"), move="guard", skill="heavy_parry")
    assert left(sim) == [30, 29]


def test_fleeing_over_ice_is_harder(force: Any) -> None:
    sim = stood()
    assert ("Icy ground", -10) not in magic.bonuses(sim.state, DATA, None, "flee", None)
    lay(sim, "icy")
    assert ("Icy ground", -10) in magic.bonuses(sim.state, DATA, None, "flee", None)
    assert magic.bonuses(sim.state, DATA, None, "attack", "f1") == []


def test_the_dark_helps_shadow_skills(force: Any) -> None:
    sim = lay(stood("strike_in_the_dark", "slam_to_the_ground"), "dark")
    for used, found in (("strike_in_the_dark", True), ("slam_to_the_ground", False), (None, False)):
        assert (("Dark ground", 10) in magic.bonuses(sim.state, DATA, used, "attack", "f1")) is found
    lay(sim, "icy")
    assert magic.bonuses(sim.state, DATA, "strike_in_the_dark", "attack", "f1") == []


# Wet -------------------------------------------------------------------------------------------------------


def test_a_storm_hit_does_one_more_on_wet_ground(force: Any) -> None:
    force(HIT)
    for skill, more in (("blow_up_the_rod", 1), ("slam_to_the_ground", 0)):
        dry = taken(hit(stood(skill), skill))
        sim = lay(stood(skill), "wet")
        args = {"move": "attack", "skill": skill, "stat": "intellect", "target": "f1"}
        assert ("Wet ground: 35 more HP." in move_rule(sim.state, DATA, args)) is bool(more)
        done = hit(sim, skill)
        assert taken(done) == dry + more
        assert ("Wet ground: 1 hit more." in done["result"]["summary"]) is bool(more)
    sim = lay(stood("blow_up_the_rod"), "wet")
    sim.state.fight.foes[0].intent = "guard"  # type: ignore[union-attr]
    done = hit(sim, "blow_up_the_rod")  # A hit the guard stops gains nothing.
    assert taken(done) == 0 and "Wet ground" not in done["result"]["summary"]
    force(MISS)
    assert taken(hit(armed(sim), "blow_up_the_rod")) == 0


def test_a_frost_hit_chills_on_wet_ground(force: Any) -> None:
    force(HIT)
    chilled = ("f1", "chilled", 2)
    assert chilled not in marks(hit(stood("through_the_ice"), "through_the_ice"))
    done = hit(lay(stood("through_the_ice"), "wet"), "through_the_ice")
    assert chilled in marks(done) and "Titan is chilled." in done["result"]["summary"]


def test_nothing_starts_to_burn_on_wet_ground(force: Any) -> None:
    force(HIT)
    sim = lay(stood("tinderline"), "wet")
    put(sim, "burning", 2)  # What burns already burns on.
    done = hit(sim, "tinderline")
    assert marks(done) == [] and ground(sim) == "wet"
    assert "Wet ground keeps Titan from burning." in done["result"]["summary"]
    assert "Wet ground keeps Titan from burning" in lines(done)
    assert lost(done, "f1", "burning") == 1


# Overgrown -------------------------------------------------------------------------------------------------


def test_it_holds_every_foe_each_third_turn(force: Any) -> None:
    force(MISS)
    sim = foes(pair("tangled_ground"), 30, 30)
    guard(sim, "tangled_ground")
    found = []
    for _ in range(7):
        blow = swing(sim)
        found.append((damage(blow["events"]) > 0, len(marks(blow))))
    # Laid in turn 1: it takes hold at the end of 3 and 6, for turns 4 and 7.
    assert found == [(True, 0), (True, 2), (False, 0), (True, 0), (True, 2), (False, 0), (True, 0)]


def test_the_panel_counts_down_to_the_hold(force: Any) -> None:
    force(MISS)
    sim = lay(stood(), "overgrown")
    said = []
    for _ in range(4):
        (tag,) = _panel(sim.state)["effects"]
        said.append(tag.split("(next: ")[1])
        swing(sim)
    assert said == ["in 2 turns)", "in 1 turn)", "at the end of this turn)", "in 2 turns)"]


def test_the_hold_is_told_and_never_locks_a_foe(force: Any) -> None:
    force(MISS)
    sim = lay(stood(), "overgrown")
    swing(sim)
    swing(sim)
    put(sim, "held", 1)
    done = swing(sim)  # Its own hold ends with this turn, so the ground cannot take it at once again.
    assert marks(done) == [] and len(of(done["events"], "condition_resisted")) == 1
    swing(sim)
    swing(sim)
    done = swing(sim)
    assert "Titan is held." in done["result"]["summary"]
    assert "Overgrown ground: held (1) on Titan" in lines(done)


def test_a_guard_on_it_heals(force: Any) -> None:
    sim = lay(stood(), "overgrown")
    one = -(-sim.state.max_hp // 100)
    for outcome, args in ((HIT, {"move": "guard"}), (HIT, {"move": "attack", "target": "f1"})):
        force(outcome)
        sim.state.wounds = 20
        done = move(armed(sim, "guard"), **args)
        healed = sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "heal")
        assert healed == (one if args["move"] == "guard" else 0)
    sim.state.wounds = 0
    assert of(move(armed(sim, "guard"), move="guard")["events"], "effect_applied") == []
    sim.state.wounds = 20
    done = move(armed(sim, "guard"), move="guard")
    assert f"Overgrown ground heals {one} HP." in done["result"]["summary"]


def test_its_healing_counts_in_the_hp_an_oaths_mending_ends_on(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(combat, "gifts_of", lambda state, data: [(None, MENDING)])
    force(HIT)
    sim = lay(stood(), "overgrown")
    sim.state.wounds = sim.state.max_hp // 2
    done = move(armed(sim, "guard"), move="guard")
    assert "Overgrown ground heals" in done["result"]["summary"]
    assert f"HP, to {sim.state.hp}." in done["result"]["summary"]


def test_a_guard_heals_nothing_under_a_stance_that_bars_it_or_when_down(force: Any) -> None:
    force(MISS)
    sim = lay(stood("hold_your_breath"), "overgrown")
    guard(sim, "hold_your_breath", "guard")
    sim.state.wounds = 20
    assert sim.state.mendable == 0
    done = move(armed(sim, "guard"), move="guard")
    assert [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"] == []
    sim = lay(stood(), "overgrown")
    sim.state.wounds = sim.state.max_hp - 1
    done = move(armed(sim, "heavy"), move="guard")
    assert sim.state.downed and [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"] == []


# Broken ----------------------------------------------------------------------------------------------------


def test_whoever_strikes_a_guard_on_broken_ground_falls(force: Any) -> None:
    force(MISS)
    plain = damage(guard(pair())["events"])
    sim = lay(foes(pair(), 30, 30, intents=("strike", "guard")), "broken")
    sim.state.wounds = 0
    done = move(sim, move="guard")
    assert marks(done) == [("f1", "prone", 2)] and "Ash is prone." in done["result"]["summary"]
    assert "Broken ground: prone (2) on Ash" in lines(done)
    first = damage(done["events"])
    assert 0 < damage(swing(sim, "strike")["events"]) < plain  # The next blow of the one that fell is halved.
    assert marks(swing(sim)) == []  # Only while guarding.
    sim = lay(foes(pair(), 30), "broken")
    bare = damage(guard(foes(pair(), 30))["events"])
    assert bare - first == pytest.approx(DATA.combat.blow_cost(1, 5), abs=1)  # 5 percent points off the blow.
    assert damage(swing(lay(stood(), "broken"))["events"]) == damage(swing(stood())["events"])


def test_the_defence_comes_off_each_blow(force: Any) -> None:
    force(MISS)
    two, one = damage(guard(pair())["events"]), damage(guard(lay(pair(), "broken"))["events"])
    assert two - one == pytest.approx(DATA.combat.blow_cost(1, 10), abs=1)


def test_a_wet_skill_guard_counts_as_a_guard_and_a_step_does_not(force: Any) -> None:
    force(MISS)
    sim = lay(stood("soak_the_ground"), "broken")
    assert marks(guard(sim, "soak_the_ground")) == []  # The ground is wet by the time the blow comes.
    sim = stood("break_the_ground")
    assert marks(guard(sim, "break_the_ground")) == [("f1", "prone", 2)]


# The skills that use it ------------------------------------------------------------------------------------


def test_through_the_ice_breaks_it(force: Any, slips: Dice) -> None:
    slips(4)
    force(HIT)
    sim = stood("through_the_ice")
    assert taken(hit(sim, "through_the_ice")) == 2  # An Uncommon Strike's 2.
    lay(sim, "icy")
    args = {"move": "attack", "skill": "through_the_ice", "stat": "agility", "target": "f1"}
    assert "Through the Ice: +70 HP" in move_rule(sim.state, DATA, args)
    done = hit(armed(sim), "through_the_ice")
    assert taken(done) == 4 and ground(sim) is None
    assert "The ice is gone." in done["result"]["summary"] and "The ice is gone" in lines(done)
    force(MISS)
    lay(sim, "icy")
    hit(armed(sim), "through_the_ice")
    assert ground(sim) == "icy"  # A miss breaks nothing.


def test_strike_in_the_dark_keeps_the_dark(force: Any, slips: Dice) -> None:
    slips(4)
    force(HIT)
    sim = stood("strike_in_the_dark")
    assert taken(hit(sim, "strike_in_the_dark")) == 2
    assert taken(hit(armed(lay(sim, "dark")), "strike_in_the_dark")) == 4 and ground(sim) == "dark"
    assert taken(hit(armed(lay(sim, "icy")), "strike_in_the_dark")) == 2


@pytest.mark.parametrize(
    ("skill", "to", "condition"),
    [("sweep_their_feet", "wet", "prone"), ("strangling_vines", "overgrown", "held")],
)
def test_two_that_reach_every_foe(skill: str, to: str, condition: str, force: Any) -> None:
    force(HIT)
    sim = foes(pair(skill), 30, 30, 30, 30)
    assert [m for m in marks(hit(armed(sim), skill)) if m[1] == condition] == []
    sim = lay(foes(pair(skill), 30, 30, 30, 30), to)
    done = hit(armed(sim), skill)
    assert marks(done) == [(f"f{n}", condition, 2) for n in (1, 2, 3, 4)]
    assert f"Dogwood is {condition}." in done["result"]["summary"]
    sim = lay(foes(pair(skill), 1, 30, 30), to)  # The one it fells is spared; the others are not.
    assert marks(hit(armed(sim), skill)) == [("f2", condition, 2), ("f3", condition, 2)]
    force(MISS)
    assert marks(hit(armed(lay(foes(pair(skill), 30, 30), to)), skill)) == []


def test_a_pit_holds_who_strikes_on_broken_ground(force: Any) -> None:
    force(MISS)
    sim = stood("open_a_pit")
    assert marks(guard(sim, "open_a_pit")) == []
    lay(foes(sim, 30, 30, intents=("strike", "guard")), "broken")
    sim.state.cooldowns.clear()
    done = move(sim, move="guard", skill="open_a_pit")
    assert ("f1", "held", 2) in marks(done) and "f2" not in {f for f, _, _ in marks(done)}
    assert damage(done["events"]) == 0


@pytest.mark.parametrize(
    ("to", "condition"),
    [
        (None, "prone"),
        ("icy", "prone"),
        ("wet", "prone"),
        ("broken", "prone"),
        ("dark", "blinded"),
        ("overgrown", "held"),
    ],
)
def test_the_ground_does_its_worst(to: str | None, condition: str, force: Any) -> None:
    force(HIT)
    sim = stood("slam_to_the_ground")
    if to:
        lay(sim, to)
    args = {"move": "attack", "skill": "slam_to_the_ground", "stat": "intellect", "target": "f1"}
    assert f"Slam to the Ground: {condition} (2) on a clean hit" in move_rule(sim.state, DATA, args)
    done = hit(sim, "slam_to_the_ground")
    assert marks(done) == [("f1", condition, 2)] and f"Titan is {condition}." in done["result"]["summary"]
    assert f"Slam to the Ground: {condition} (2) on Titan" in lines(done)


def test_a_foe_that_falls_to_it_is_spared_the_worst(force: Any) -> None:
    force(HIT)
    done = hit(armed(foes(pair("slam_to_the_ground"), 1, 30)), "slam_to_the_ground")
    assert marks(done) == []


def test_a_foe_is_thrown_into_the_next(force: Any) -> None:
    force(HIT)
    sim = foes(pair("knock_together"), 30, 30, 30)
    done = hit(armed(sim), "knock_together")
    assert lost(done, "f2") == 1 and lost(done, "f3") == 0
    assert "Ash is thrown into Birch, which loses 35 HP." in done["result"]["summary"]
    assert "Birch loses 35 HP (Knock Together), 980 left" in lines(done)
    sim = foes(pair("knock_together"), 1, 3, intents=("strike", "guard"))  # A body can be thrown too,
    xp = sim.state.xp
    done = hit(sim, "knock_together")  # and a guard does not help.
    assert lost(done, "f2") == 1
    sim.state.cooldowns.clear()
    done = hit(foes(sim, 30, 1, intents=("strike", "guard")), "knock_together")
    assert "Ash is thrown into Birch, which is down." in done["result"]["summary"] and sim.state.xp > xp


def test_with_no_one_to_be_thrown_into_it_is_a_plain_hit(force: Any) -> None:
    force(HIT)
    for sim in (stood("knock_together"), foes(pair("knock_together"), 30, 30)):
        if len(sim.state.fight.foes) == 2:  # type: ignore[union-attr]
            put(sim, "away", 2, "f2")
        args = {"move": "attack", "skill": "knock_together", "stat": "intellect", "target": "f1"}
        assert "there is no other foe to throw it into" in move_rule(sim.state, DATA, args)
        done = hit(armed(sim), "knock_together")
        assert taken(done) == 1 and lost(done, "f2") == 0
    sim = foes(pair("knock_together"), 30, 30, intents=("guard", "strike"))
    assert lost(hit(sim, "knock_together"), "f2") == 0  # The guard stopped the hit, so nothing flies.


# What ends it ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("to", "skill", "ends"),
    [
        ("icy", "tinderline", True),
        ("overgrown", "tinderline", True),
        ("dark", "tinderline", False),
        ("wet", "tinderline", False),
        ("broken", "tinderline", False),
        ("dark", "a light bolt", True),
        ("icy", "a light bolt", False),
        ("icy", None, False),
    ],
)
def test_what_ends_the_ground(to: str, skill: str | None, ends: bool, force: Any, slips: Dice) -> None:
    slips(4)
    light = next(
        s.id for s in DATA.skills if s.affinity == "light" and s.form == "bolt" and s.rarity == "common"
    )
    used = light if skill == "a light bolt" else skill
    sim = lay(stood(*([used] if used else [])), to)
    force(MISS)
    hit(sim, used)
    assert ground(sim) == to
    force(HIT)
    sim.state.cooldowns.clear()
    done = hit(armed(sim), used)
    assert ground(sim) == (None if ends else to)
    if ends:
        assert DATA.grounds[to].gone in lines(done)


def test_burning_growth_burns_every_foe(force: Any) -> None:
    force(HIT)
    sim = lay(foes(pair("tinderline"), 30, 30, 30), "overgrown")
    done = hit(sim, "tinderline")
    assert {f for f, c, _ in marks(done) if c == "burning"} == {"f1", "f2", "f3"}
    assert [lost(done, f, "burning") for f in ("f2", "f3")] == [1, 1]


# The two joined skills -------------------------------------------------------------------------------------


def test_the_joined_skills_use_the_ground(force: Any, slips: Dice) -> None:
    slips(4)
    force(HIT)
    for to, found in ((None, (0, 0)), ("icy", (1, 1)), ("wet", (0, 0))):
        sim = facing("frozen_lightning", foes=THREE)
        done = use(lay(sim, to) if to else sim, "frozen_lightning")
        assert (lost(done, "f2", "own"), lost(done, "f3", "own")) == found
    for to, turns in ((None, 2), ("icy", 2), ("wet", 3)):
        sim = facing("electrify_water", foes=TWO)
        done = use(lay(sim, to) if to else sim, "electrify_water")
        assert [m for m in marks(done) if m[1] == "held"] == [("f1", "held", turns), ("f2", "held", turns)]


# With the other rules of Part B ----------------------------------------------------------------------------


def test_beside_a_body_a_shell_and_held_harm(force: Any, slips: Dice) -> None:
    """A blow that misses wears no body, no shell, and leaves nothing to hold."""
    force(MISS)
    slips(1)
    sim = lay(stood("spread_the_pain"), "icy")
    assert sim.state.fight is not None
    up = Body(effect="own_stone_golem", name="golem", blows=3, max=3, every=0)
    sim.emit("body_changed", {"body": up.model_dump(), "tag": "set by the test"})
    shell = Shell(effect="own_rimecoat", name="Ice Armour", hp=50, max=50)
    sim.emit("shell_changed", {"shell": shell.model_dump(), "tag": "set by the test"})
    guard(sim, "spread_the_pain")
    assert sim.state.fight.body == up and sim.state.fight.shell == shell and not sum(sim.state.fight.harm)


def test_a_throw_goes_through_no_tie(force: Any) -> None:
    force(HIT)
    sim = foes(pair("tie_together", "knock_together"), 30, 30, 30)
    move(armed(sim), move="attack", target="f2", skill="tie_together")
    fight_now = sim.state.fight
    assert fight_now is not None
    (free,) = {"f1", "f2", "f3"} - {f.id for f in effects.tied(fight_now)}
    for foe in fight_now.standing:
        foe.intent = "strike" if foe.id == free else "guard"  # So the bolt itself reaches no tied foe.
    done = move(sim, move="attack", target=free, skill="knock_together")
    found = [(p["foe"] == free, p.get("source")) for p in of(done["events"], "foe_hit")]
    assert found == [(True, None), (False, "ground")]


def test_what_the_hit_puts_on_one_tied_foe_goes_on_the_other(force: Any) -> None:
    force(HIT)
    sim = foes(pair("link_minds", "slam_to_the_ground"), 30, 30)
    move(sim, move="attack", target="f1", skill="link_minds")
    done = hit(armed(sim), "slam_to_the_ground")
    assert {f for f, c, _ in marks(done) if c == "prone"} == {"f1", "f2"}


def test_an_exiled_foe_is_out_of_its_reach(force: Any) -> None:
    force(MISS)
    sim = lay(foes(pair(), 30, 30), "overgrown")
    swing(sim)
    swing(sim)
    put(sim, "away", 3, "f2")
    assert marks(swing(sim)) == [("f1", "held", 1)]


def test_a_second_move_rolls_once(force: Any, slips: Dice) -> None:
    """The blows wait for the second move of a turn, and so do the rolls."""
    force(HIT)
    asked = slips(4)
    quick = next(
        s
        for s in DATA.skills
        if s.form == "move" and s.path is None and not s.affinity_only and s.tier == 1
        and any(e.kind == "extra_move" for e in DATA.effects if e.id in s.effects)
    )  # fmt: skip
    sim = lay(stood(quick.id), "icy")
    first = move(armed(sim), move="flee", skill=quick.id)
    assert first["result"].get("second_move") and asked == []
    move(sim, move="attack", target="f1")
    assert asked in ([4], [])  # The target of a clean hit strikes nothing.
    force(MISS)
    swing(sim)
    assert asked[-1:] == [4]


# Words, saves and data -------------------------------------------------------------------------------------


def test_the_panel_and_the_skills_say_what_it_does() -> None:
    sim = lay(stood(), "icy")
    assert _panel(sim.state)["effects"] == [
        "Icy ground: a blow at you misses 1 time in 4; you get \u22122 to run away; "
        "a clean Flame hit melts it"
    ]
    state = character(rules=CANON).state
    for skill, says in {
        "sheet_ice": "Sheet Ice: the ground is icy when cast",
        "through_the_ice": "Through the Ice: +2 hits on a clean hit, if the ground is icy; Through the Ice: "
        "the ground is plain again on a clean hit, if the ground is icy",
        "sweep_their_feet": "Sweep Their Feet (2) on every foe on a clean hit, if the ground is wet",
        "open_a_pit": "Open a Pit (2) on each foe that strikes you, if the ground is broken",
        "strike_in_the_dark": "Strike in the Dark: +2 hits on a clean hit, if the ground is dark",
        "slam_to_the_ground": "Slam to the Ground: the ground does its worst; on plain ground, prone (2) "
        "on a clean hit",
        "knock_together": "Knock Together: thrown into the next foe, which loses 1 hit on a clean hit",
    }.items():
        assert says in skill_words(state, DATA, skill), skill_words(state, DATA, skill)


def test_what_a_row_says_is_what_it_does() -> None:
    """The words a player reads hold the numbers of the row."""
    for row in DATA.grounds.values():
        for shown, there in (
            ("1 time in 4", row.miss_one_in == 4),
            ("\u22122 to run away", row.flee == -10),
            ("+2", row.skills is not None and row.skills.bonus == 10),
            ("Storm hit does 1 more", row.feeds is not None and row.feeds.hits == 1),
            ("every third turn", row.holds is not None and row.holds.every == 3),
            ("heal 1 % HP", row.guard_heals == 1),
            ("take 5 more off", row.guard_defence == 5),
            ("falls, 2 turns", row.strikers is not None and row.strikers.exchanges == 2),
        ):
            assert (shown in row.says) is there, (row.name, shown)


def test_a_saved_fight_replays_and_the_ground_ends_with_it(force: Any, slips: Dice) -> None:
    slips(4)
    force(MISS)
    sim = pair("sheet_ice")
    guard(sim, "sheet_ice")
    folded = replay(sim.events)
    assert folded.fight is not None and folded.fight.ground == sim.state.fight.ground is not None  # type: ignore[union-attr]
    apply_tool(sim, "end_fight", {"reason": "they break off"})
    fight(sim, "strike", foes=(HOUND,))
    assert ground(sim) is None


def test_old_payloads_have_none(force: Any) -> None:
    """A fight saved before MP2.S12 stands on plain ground, and goes on the same."""
    sim = stood("dig_in")
    force(MISS)
    saved = sim.state.model_dump()
    del saved["fight"]["ground"]
    assert State.model_validate(saved) == sim.state
    done = hit(armed(sim))
    assert of(done["events"], "ground_changed") == [] and damage(done["events"]) > 0


def test_it_goes_on_over_a_character_who_is_down(force: Any) -> None:
    force(MISS)
    sim = lay(stood(), "overgrown")
    swing(sim)
    swing(sim)
    sim.state.wounds, sim.state.downed = sim.state.max_hp, True
    since = len(sim.events)
    downed_exchange(sim)
    assert marks({"events": sim.events[since:]}) == [("f1", "held", 1)]


@pytest.mark.parametrize(
    ("row", "change", "why"),
    [
        ("own_sheet_ice", {"to": "slushy"}, "unknown ground slushy"),
        ("own_strike_in_the_dark", {"when": {"ground": "dim"}}, "unknown ground dim"),
        ("own_electrify_water", {"longer": {"ground": "damp", "exchanges": 1}}, "unknown ground damp"),
        (
            "own_slam_to_the_ground",
            {"exchanges": 0},
            "a worst has a condition and its exchanges for plain ground",
        ),
        ("own_knock_together", {"hits": 0}, "a throw costs the next foe 1 hit or more"),
    ],
)
def test_the_loader_rejects_a_bad_effect(row: str, change: dict[str, Any], why: str) -> None:
    rows = tuple(
        e.model_copy(update={"params": {**e.params, **change}}) if e.id == row else e for e in DATA.effects
    )
    found = _effect_problems(DATA.model_copy(update={"effects": rows}), AFFINITIES)
    assert found == [f"effect {row}: {why}"]


@pytest.mark.parametrize(
    ("named", "change", "why"),
    [
        ("icy", {"ended_by": "lava"}, "unknown affinity lava"),
        ("icy", {"bars": "damp"}, "unknown condition damp"),
        ("wet", {"burst": {"condition": "burning", "exchanges": 1}}, "nothing sets off its burst"),
        ("plain", {}, "plain ground has no row"),
    ],
)
def test_the_loader_rejects_a_bad_ground(named: str, change: dict[str, Any], why: str) -> None:
    row = {**DATA.grounds.get(named, DATA.grounds["icy"]).model_dump(), **change}
    data = DATA.model_copy(update={"grounds": {**DATA.grounds, named: GroundRow.model_validate(row)}})
    assert _magic_problems(data, AFFINITIES, {c.id for c in DATA.classes}) == [f"ground {named}: {why}"]


def test_a_miss_needs_its_words() -> None:
    with pytest.raises(ValueError, match="says how"):
        GroundRow(name="Mud", says="", gone="", miss_one_in=4)


def test_the_skills_belong_to_no_class() -> None:
    rows = {s.id: s for s in DATA.skills if s.id in NEW}
    assert {i: s.affinity for i, s in rows.items()} == NEW and all(s.classes == () for s in rows.values())
    for i, s in rows.items():
        assert s.affinity is not None and i in set(DATA.shard_skills(s.affinity, s.rarity))
        assert all(effects.carries(s, e.kind) for e in DATA.effects if e.id in s.effects)


# The second offers -----------------------------------------------------------------------------------------


def test_every_common_part_b_skill_is_offered_once() -> None:
    listed = [s for row in SECOND.values() for s in row]
    assert len(listed) == len(set(listed)) and not set(listed) & {s for row in ROWS.values() for s in row}
    assert {i for i in NEW if next(s for s in DATA.skills if s.id == i).rarity == "common"} <= set(listed)
    # Spirit has nothing in Part B, and the affinities of MF15 may have no second offer.
    assert set(ROWS) - set(SECOND) - set(DATA.affinities.later) == {"spirit"}


def test_the_loader_checks_the_second_offer() -> None:
    def problems(row: tuple[str, ...]) -> list[str]:
        rules = DATA.affinity_rules.model_copy(update={"second_offer": {"frost": row}})
        data = DATA.model_copy(update={"affinity_rules": rules})
        return _magic_problems(data, AFFINITIES, {c.id for c in DATA.classes})

    assert problems(("through_the_ice",)) == [
        "second_offer frost: through_the_ice is not a Common frost skill"
    ]
    assert problems((ROWS["frost"][0],)) == [
        f"second_offer frost: {ROWS['frost'][0]} is in its first offer too"
    ]


def test_an_older_character_gets_the_second_offer_once_the_first_is_answered() -> None:
    sim = older(innate_affinity="tide")
    others = [m for a in ROWS if a != "tide" for m in (a, f"{a}:2")]
    sim.state.style_offered = [*(m for m in PATHS_MADE if m != "tide:2"), *others]
    start = len(sim.events)
    rest(sim)
    (first,) = offers(sim, start)
    assert set(first) <= set(ROWS["tide"]) and "tide:2" not in sim.state.style_offered
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == []  # The first still waits.
    pick_skill(sim, first[0])
    start = len(sim.events)
    rest(sim)
    ((second, beside),) = offers(sim, start)  # The other is for life outside fights (D-242).
    assert (
        second == "soak_the_ground"
        and usable.outside(DATA, next(s for s in DATA.skills_on(True) if s.id == beside))
        and sim.state.style_offered[-1] == "tide:2"
    )
    pick_skill(sim, "soak_the_ground")
    start = len(sim.events)
    rest(sim)
    assert offers(sim, start) == []  # Once ever.
    assert replay(sim.events).skills == sim.state.skills


def test_one_from_before_owes_none_and_one_that_wakes_later_does() -> None:
    new = from_before(made(innate_affinity="tide", second_affinity="blood"))
    woke = set(new.state.affinities)
    assert {f"{a}:2" for a in woke if a in SECOND} <= set(new.state.style_offered)
    new.state.skill_offers.clear()
    fresh = next(a for a in sorted(SECOND) if a not in woke and len(SECOND[a]) == 3)
    new.emit("affinity_woke", {"affinity": fresh, "value": 10, "rank": 1, "reason": "test"})
    new.state.style_offered.append(fresh)  # Its first offer was made and answered.
    start = len(new.events)
    rest(new)
    # Two of its three, as the third place is for life outside fights (D-242).
    assert [len(set(o) & set(SECOND[fresh])) for o in offers(new, start)].count(2) == 1


# What the narrator is told ----------------------------------------------------------------------------------


@pytest.mark.parametrize("laid", [*LAYS.values(), None])
def test_nar02_the_brief_says_what_the_fight_stands_on(laid: str | None) -> None:
    """D-201: on every turn it lasts, not only the one it was laid in."""
    sim = facing("sheet_ice")
    assert sim.state.fight is not None
    sim.state.fight.ground = Ground(id=laid, since=1) if laid else None
    due = due_material(sim.state, WORLD)
    assert (f"The fight stands on {laid} ground, until something ends it" in due) == bool(laid)
    assert laid or "The fight stands on" not in due
