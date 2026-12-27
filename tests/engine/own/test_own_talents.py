"""The nine Talents that bend the rules (docs/specs/affinity-own.md, "Talents" and J6; MP3.S13, D-199).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the rule, not
the dice.
"""

from typing import Any

import pytest

from pantheon.engine import own, own_talents, talent_draw, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import binding
from pantheon.engine.own.parts import note
from pantheon.engine.state import replay
from pantheon.engine.talents_held import every
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_terms
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import ledger_lines
from tests.engine import one_talent
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_companion import Dice
from tests.engine.test_magic import DATA, fight, force, move, of
from tests.engine.test_own import attack, awake, struck
from tests.engine.test_play_types_outside import no, rest
from tests.engine.test_talent_moves_d197 import hurt
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
assert DATA.talents is not None
NINE = {t.id: t for t in DATA.talents.talents if t.kind.startswith(("own_", "join_"))}
STEPS = {t.id: t for t in DATA.own_things if t.step}


def give(sim: Simulation, talent: str) -> Simulation:
    sim.emit("talent_offered", {"options": [talent], "draw": talent_draw.DRAW})
    talents.choose_talent(sim, talent)
    talents.name_talent(sim, "Mine")
    return sim


def meet(sim: Simulation, foes: Any = TWO, hits: int = 30) -> Simulation:
    fight(sim, *["strike"] * len(foes), foes=foes)
    the(sim).foes[0].hits_left = hits
    return sim


class Guess(Dice):
    """Fixed rolls for the world's stream."""

    def roll(self, stream: str, sides: int) -> int:
        return self.fixed if stream == "world" else self.inner.roll(stream, sides)


def holding(talent: str, *skills: str, **more: Any) -> Simulation:
    """A fight, for a character with this Talent and the paths these skills start."""
    return meet(give(awake(*skills), talent), **more)


def starts(path: str) -> str:
    """The first of a path's skills that starts it."""
    return next(s for s in STEPS[path].skills if s not in STEPS[path].older)


def setting(sim: Simulation, count: str, n: int) -> Simulation:
    sim.emit("count_changed", {"count": count, "to": n, "tag": "set by the test"})
    return sim


def held(sim: Simulation) -> dict[str, int]:
    """What there is of every path: the counts, the notes on the character and those on the first foe."""
    fight = the(sim)
    mine = {f"you: {k}": n for k, n in fight.own.items() if k in ("hidden", "thunder")}
    return {k: n for k, n in {**fight.counts, **mine, **fight.foes[0].own}.items() if n}


def same_again(sim: Simulation) -> None:
    """The events alone bring the same back; the helpers above set a foe's hits and intent by hand."""
    again = replay(sim.events)
    assert (again.own_kept, again.own_early) == (sim.state.own_kept, sim.state.own_early)
    assert (again.fight is None) == (sim.state.fight is None)
    if again.fight is not None:
        assert again.fight.counts == the(sim).counts and again.fight.own == the(sim).own
        assert [f.own for f in again.fight.foes] == [f.own for f in the(sim).foes]


def won(sim: Simulation) -> None:
    """The fight breaks off."""
    result = apply_tool(sim, "end_fight", {"reason": "they are called away"})
    assert result.accepted, result.reason


# One step ---------------------------------------------------------------------------------------------------

# Each path's step as a fight starts, and after a failed attack in its first exchange: None is nothing.
ONE_STEP: dict[str, tuple[dict[str, int] | None, dict[str, int] | None]] = {
    "momentum": ({"momentum": 1}, {"momentum": 1}),  # A miss gives 1, the Talent 1, and the blow costs 1.
    "hidden": ({"you: hidden": 1}, {"you: hidden": 1}),
    "charge": ({"static": 1}, {"static": 1}),
    "thunder": ({"you: thunder": 1}, {"stopped": 1}),  # Due this turn, so it has rolled by its end.
    "cold": ({"cold": 1}, {"cold": 1}),
    "seed": ({"seed": 1}, {"seed": 1}),
    "tide": ({"tide": 3}, {"tide": 3}),  # Full already: a step never passes the most.
    "fire": ({"heat": 1}, {"heat": 1}),
    "embers": ({"embers": 1}, {"embers": 1}),
    "metal": ({"metal": 1}, {"metal": 1}),
    "magnet": ({"magnet": 1}, {"magnet": 1}),
    "dose": ({"doses": 1}, {"doses": 1}),
    "venom": ({"venom": 1}, {"venom": 1}),
    "in_a_row": ({"power": 1}, None),  # The turn of a plain attack has no spell, so all of it goes.
    "frenzy": ({"frenzy": 1}, {"frenzy": 1}),
    "beat": ({"beat": 1}, {"beat": 1}),
    "overflow": ({"overflow": 1}, {"overflow": 1}),
    "weak_spot": ({"weak_spot": 1}, {"weak_spot": 1}),
    "thought": ({"thought": 3}, {"thought": 2}),  # A turn of its wait has passed at the exchange's end.
    "breath": ({"breath": 1}, {"breath": 1}),
    "hour": ({"hour": 4}, {"hour": 3}),
    "knot": (None, None),  # Nobody is tied.
    "verse": ({"verse": 1}, {"verse": 1}),
    "portal": ({"portal": 1}, {"portal": 1}),
    "doubles": ({"double": 1}, None),  # The foe strikes at it in the same turn, and here it guesses wrong.
    "sinking": ({"sunk": 1}, {"sunk": 2}),  # A miss gives 1, as the foe attacks, and the Talent 1.
    "stored_force": ({"force": 1}, {"force": 2}),  # A miss gives 1, as the foe attacks, and the Talent 1.
}
UNTAUGHT = {
    "tide": {"tide": 3},
    "stored_force": {"force": 1},
    "sinking": {"sunk": 1},
}  # What a miss leaves without the Talent.


def test_every_path_with_a_step_has_its_own_line_here() -> None:
    assert set(STEPS) == set(ONE_STEP)
    base = own.parts.Path.step
    stock = {t.id for t in DATA.own_things if t.step and type(own.RULES[t.id]).step is base}
    assert all(STEPS[p].stock is not None for p in stock)  # The plain step is one more of a stock.


@pytest.mark.parametrize("path", ONE_STEP)
def test_head_start_begins_a_fight_one_step_in(path: str) -> None:
    sim = holding("head_start", starts(path))
    assert held(sim) == (ONE_STEP[path][0] or {})
    same_again(sim)


@pytest.mark.parametrize("path", ONE_STEP)
def test_learn_from_misses_moves_it_a_step(path: str, force: Any) -> None:
    force(MISS)
    plain = meet(awake(starts(path)))
    attack(plain)
    assert held(plain) == UNTAUGHT.get(path, {})
    sim = holding("learn_from_misses", starts(path))
    if path == "doubles":  # Which of the two the foe strikes at is a roll.
        sim.rng = Guess(sim, 2)  # type: ignore[assignment]
    done = attack(sim)
    assert held(sim) == (ONE_STEP[path][1] or {})
    same_again(sim)
    tags = [e["tag"] for e in of(done["events"], "count_changed")]
    assert all(t in ledger_lines(done["events"], DATA) for t in tags)


def test_a_clean_hit_is_no_miss(force: Any) -> None:
    force(HIT)
    sim = holding("learn_from_misses", "heat_burst")
    attack(sim)
    assert held(sim) == {}
    force(Outcome.SUCCESS_AT_COST)
    attack(sim)
    assert held(sim) == {}


def test_a_step_on_what_is_there_already(force: Any) -> None:
    force(MISS)
    sim = setting(holding("learn_from_misses", "plant_a_seed"), "seed", 2)
    attack(sim)
    assert held(sim)["seed"] == 4  # Doubled, as the spec has it.
    sim = setting(holding("learn_from_misses", "recall_the_tide"), "tide", 1)
    attack(sim)
    assert held(sim)["tide"] == 2  # 1 drawn back.
    sim = holding("learn_from_misses", "set_the_hour")
    note(sim, "hour", 4, the(sim).foes[0])
    attack(sim)
    assert held(sim)["hour"] == 2  # 1 closer by the step, and 1 by the turn.
    sim = setting(holding("learn_from_misses", "resounding_chorus"), "verse", 3)
    attack(sim)
    assert held(sim)["verse"] == 3  # Never past its most.


def test_a_knot_tightens_only_with_a_foe_tied(force: Any) -> None:
    force(MISS)
    sim = holding("learn_from_misses", starts("knot"))
    foe = the(sim).foes[0]
    sim.emit("condition_applied", {"foe": foe.id, "name": foe.name, "condition": "bound", "exchanges": 3})
    tied = binding.tied(sim.state, DATA, STEPS["knot"])
    attack(sim)
    assert bool(held(sim).get("knot")) == bool(tied)


def test_the_step_is_put_on_the_moves_target(force: Any) -> None:
    force(MISS)
    sim = holding("learn_from_misses", "deep_chill")
    move(armed(sim), move="attack", target="f2")
    assert [f.own.get("cold", 0) for f in the(sim).foes] == [0, 1]


def test_your_path_is_the_first_carried_with_a_step(force: Any) -> None:
    """Wind's second path has none, so the next one carried is moved; and of two that have one, the first."""
    sim = holding("head_start", "wind_drop", "heat_burst")
    assert held(sim) == {"heat": 1}
    sim = give(awake("heat_burst", "plant_a_seed"), "head_start")
    sim.emit("own_carried", {"paths": ["seed", "fire"]})
    assert held(meet(sim)) == {"seed": 1}


# Joined skills ----------------------------------------------------------------------------------------------


def test_free_combination_pays_for_the_first_joined_skill(force: Any) -> None:
    force(HIT)
    sim = holding("free_combination", "molten_blade", "cinder_shot")
    costs = [10, 0, 16]
    paid = []
    for skill in ("cinder_shot", "molten_blade", "molten_blade"):  # The first is not joined, and pays.
        sim.state.cooldowns.clear()
        paid.append(sum(e["cost"] for e in of(attack(sim, skill)["events"], "skill_spent")))
    assert paid == costs


def test_repeat_combination_uses_one_again_once(force: Any) -> None:
    force(HIT)
    sim = holding("repeat_combination", "molten_blade", "cinder_shot")
    again = {"move": "attack", "target": "f1", "stat": "vigor", "skill": "molten_blade", "talent": True}
    assert "is not waiting" in no(sim, "fight_move", **again)
    attack(sim, "molten_blade")
    assert sim.state.cooldowns["molten_blade"]
    assert "cooling down" in no(sim, "fight_move", **{**again, "talent": False})
    assert "uses a joined skill" in no(sim, "fight_move", **{**again, "skill": "cinder_shot"})
    done = move(armed(sim), **again)
    assert struck(done) and of(done["events"], "talent_used")[0]["act"] == "again"
    assert sim.state.cooldowns["molten_blade"]  # It waits anew.
    assert not apply_tool(sim, "fight_move", again).accepted  # Once a fight.


# Shared Power -----------------------------------------------------------------------------------------------


def test_shared_power_takes_a_step_from_another_affinity(force: Any) -> None:
    force(HIT)
    sim = holding("shared_power", "heat_burst", "rime_dart")
    attack(sim)  # A plain attack is of no affinity.
    assert "heat" not in held(sim)
    done = attack(sim, "rime_dart")
    assert held(sim)["heat"] == 1 and "Heat: 1 of 3." in done["result"]["summary"]
    force(MISS)
    attack(sim, "rime_dart")
    assert held(sim).get("heat", 0) <= 1  # Only a clean hit.


def test_shared_power_is_once_a_turn_and_not_twice_for_its_own(force: Any) -> None:
    force(HIT)
    for talent in ("head_start", "shared_power"):  # A Flame hit feeds the fire the same with it.
        sim = holding(talent, "heat_burst", "cinder_shot")
        setting(sim, "heat", 0)
        attack(sim, "cinder_shot")
        assert held(sim)["heat"] == 1, talent
    sim = holding("shared_power", "heat_burst", "molten_blade")  # Iron and Flame: it feeds the fire itself.
    attack(sim, "molten_blade")
    assert held(sim)["heat"] == 1


@pytest.mark.parametrize("path", ["momentum", "metal", "frenzy"])
def test_shared_power_does_nothing_for_what_any_hit_moves(path: str, force: Any) -> None:
    force(HIT)
    got = []
    for talent in ("carry_over", "shared_power"):
        sim = holding(talent, starts(path), "rime_dart")
        attack(sim, "rime_dart")
        got.append(held(sim))
    assert got[0] == got[1]


def test_shared_power_gives_nothing_back_on_the_hit_that_uses_it(force: Any) -> None:
    force(HIT)
    sim = holding("shared_power", starts("hidden"), "rime_dart")
    note(sim, "hidden", 1)
    attack(sim, "rime_dart")
    assert "you: hidden" not in held(sim)
    attack(sim, "rime_dart")
    assert held(sim)["you: hidden"] == 1


# Heal Instead -----------------------------------------------------------------------------------------------


def test_heal_instead_turns_its_own_extra_hits_into_healing(force: Any) -> None:
    force(HIT)
    asked = {"move": "attack", "target": "f1", "stat": "vigor", "talent": True}
    sim = holding("heal_instead", starts("hidden"))
    note(sim, "hidden", 1)
    assert "HP is full" in no(sim, "fight_move", **asked)
    hurt(sim, 50)
    before = sim.state.hp
    done = move(armed(sim), **asked)
    eight = -(-sim.state.max_hp * 8 // 100)
    assert struck(done) == 1  # The plain hit, and not the one from hiding.
    assert [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"] == [eight]
    assert sim.state.hp >= before + eight - sum(
        e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "damage"
    )
    assert f"Mine: 1 extra hit not struck, {eight} HP healed instead." in done["result"]["summary"]
    assert "you: hidden" not in held(sim)  # Spent all the same.
    assert "adds hits to" in no(sim, "fight_move", **asked)  # Nothing to turn now.


def test_heal_instead_is_a_choice(force: Any) -> None:
    force(HIT)
    sim = holding("heal_instead", starts("hidden"))
    note(sim, "hidden", 1)
    hurt(sim, 50)
    assert struck(attack(sim)) == 2


def test_heal_instead_leaves_a_joined_skills_own_hit(force: Any) -> None:
    force(HIT)
    sim = holding("heal_instead", starts("hidden"), "frozen_lightning")
    foe = the(sim).foes[0]
    note(sim, "hidden", 1)
    sim.emit("condition_applied", {"foe": foe.id, "name": foe.name, "condition": "chilled", "exchanges": 3})
    hurt(sim, 50)
    done = move(armed(sim), move="attack", target="f1", skill="frozen_lightning", talent=True)
    assert struck(done) == 2 and "1 extra hit not struck" in done["result"]["summary"]


def test_heal_instead_at_its_worst_is_three_hits(force: Any) -> None:
    """At most 3 extra hits from what is one's own, so at most 24 % healed."""
    force(HIT)
    sim = holding("heal_instead", starts("breath"), "exhale")
    setting(sim, "breath", 3)
    hurt(sim, 70)
    done = move(armed(sim), move="attack", target="f1", skill="exhale", talent=True)
    healed = sum(e["amount"] for e in of(done["events"], "effect_applied") if e["reason"] == "Mine")
    assert 0 < healed <= -(-sim.state.max_hp * 24 // 100)


# Empty Reserves ---------------------------------------------------------------------------------------------


def test_empty_reserves_help_while_none_is_held() -> None:
    sim = armed(holding("empty_reserves", "heat_burst"), "heavy")
    asked = {"move": "attack", "target": "f1", "stat": "vigor"}

    def reasons() -> dict[str, int]:
        return dict(check_terms(sim.state, DATA, asked).found)

    def percent() -> int:
        return blow_percent(sim.state, DATA, the(sim).foes[0])

    assert reasons()["Mine"] == 5
    empty = percent()
    setting(sim, "heat", 1)
    assert "Mine" not in reasons() and percent() == empty + 5
    setting(sim, "heat", 0)
    asked = {"move": "guard", "stat": "vigor"}
    assert "Mine" not in reasons()  # The defence is its own part.


# Spend Early ------------------------------------------------------------------------------------------------


def test_spend_early_is_one_roll_for_one_step(force: Any) -> None:
    sim = give(awake("recall_the_tide"), "spend_early")
    view = state_view(sim.state, DATA)["talent"]
    assert view["can_spend_early"] is True
    asked = {"stat": "vigor", "difficulty": "hard", "challenge_tier": 1, "stakes": "x"}
    plain = check_terms(sim.state, DATA, asked)
    own_talents.spend_early(sim)
    assert "+10 on the next roll" in ledger_lines(sim.events[-1:], DATA)[0]
    with pytest.raises(Rejected, match="ready for the next roll"):
        own_talents.spend_early(sim)
    more = check_terms(sim.state, DATA, asked)
    assert dict(more.found)["Mine"] == 10
    assert (more.odds.chance or 0) > (plain.odds.chance or 0)
    assert apply_tool(sim, "request_check", asked).accepted
    after = check_terms(sim.state, DATA, asked)
    assert "Mine" not in dict(after.found)
    with pytest.raises(Rejected, match="until the next fight"):
        own_talents.spend_early(sim)
    meet(sim)
    assert held(sim) == {"tide": 2} and sim.state.own_early == ""  # 1 less than the 3 it starts with.
    with pytest.raises(Rejected, match="outside a fight"):
        own_talents.spend_early(sim)
    won(sim)
    assert held(meet(sim)) == {"tide": 3}  # Only the next fight.
    same_again(sim)


def test_spend_early_not_rolled_costs_nothing() -> None:
    sim = give(awake("recall_the_tide"), "spend_early")
    own_talents.spend_early(sim)
    assert held(meet(sim)) == {"tide": 3} and sim.state.own_early == ""


def test_spend_early_needs_something_a_fight_starts_with() -> None:
    sim = give(awake("deep_chill"), "spend_early")
    with pytest.raises(Rejected, match="nothing to spend early"):
        own_talents.spend_early(sim)
    with pytest.raises(Rejected, match="no Talent"):
        own_talents.spend_early(give(awake("recall_the_tide"), "head_start"))


# Carry Over -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("path", [p for p in ONE_STEP if STEPS[p].step == "any"])
def test_carry_over_keeps_a_step_until_a_full_rest(path: str) -> None:
    def ended(with_some: bool) -> Simulation:
        sim = holding("carry_over", starts(path))
        if with_some:
            row = STEPS[path]
            own.RULES[path].step(sim, row, the(sim).foes[0], True)
            assert held(sim) == ONE_STEP[path][0]
        won(sim)
        return sim

    sim = ended(True)
    assert sim.state.own_kept == path and "is kept" in "\n".join(ledger_lines(sim.events, DATA))
    assert held(meet(sim)) == ONE_STEP[path][0] and sim.state.own_kept is None
    same_again(sim)
    sim = ended(True)
    rest(sim)
    assert sim.state.own_kept is None and not held(meet(sim))
    assert ended(False).state.own_kept is None


def test_carry_over_keeps_what_the_winning_blow_left(force: Any) -> None:
    force(HIT)
    sim = holding("carry_over", "heat_burst", foes=(BRUTE,), hits=1)
    setting(sim, "heat", 2)
    attack(sim)
    assert sim.state.fight is None and sim.state.own_kept == "fire"


# Offers, words and growth -----------------------------------------------------------------------------------


def offered(*skills: str) -> set[str]:
    sim = awake(*skills)
    known = [s for s in DATA.skills if s.id in sim.state.usable_skills]
    return {t.id for t in NINE.values() if own_talents.fits(sim.state, DATA, t, known)}


def test_only_what_would_work_is_offered() -> None:
    steps = {"head_start", "learn_from_misses", "carry_over"}
    alone = offered()
    assert not alone & {*steps, "shared_power", "empty_reserves", "heal_instead", "spend_early"}
    assert steps | {"shared_power", "empty_reserves"} <= offered("heat_burst", "rime_dart")
    assert "spend_early" in offered("recall_the_tide") and "spend_early" not in offered("deep_chill")
    assert not {"head_start", "carry_over"} & offered("recall_the_tide")  # It starts full.
    assert "empty_reserves" not in offered("deep_chill")  # No stock.
    assert "shared_power" not in offered("crashing_winds", "rime_dart")  # Any attack moves it.
    assert not offered("wind_drop") & {*steps, "shared_power"}  # A path with no step.
    assert "heal_instead" in offered(starts("hidden")) and "heal_instead" not in offered("recall_the_tide")
    both = {"free_combination", "repeat_combination"}
    assert not alone & both  # Tide and Frost, awake here, join in nothing yet.
    sim = awake()
    sim.state.affinities["storm"] = sim.state.affinities["frost"]  # Frozen Lightning, and Electrify Water.
    assert both <= {t.id for t in NINE.values() if own_talents.fits(sim.state, DATA, t, [])}


def test_a_path_that_a_skill_on_offer_starts_counts() -> None:
    """The one Talent offer comes before the first skill is picked, so a carried path alone would never do."""
    sim = awake()
    on_offer = [s for s in DATA.skills if s.id in ("heat_burst", "rime_dart")]
    got = {t.id for t in NINE.values() if own_talents.fits(sim.state, DATA, t, on_offer)}
    assert {"head_start", "learn_from_misses", "carry_over", "shared_power", "empty_reserves"} <= got


def test_a_character_of_the_old_rules_is_never_offered_one() -> None:
    sim = awake("heat_burst", "rime_dart", "molten_blade")
    sim.state.ruleset = "classes"
    known = [s for s in DATA.skills if s.id in sim.state.usable_skills]
    assert not any(own_talents.fits(sim.state, DATA, t, known) for t in NINE.values())


def test_the_nine_in_words() -> None:
    said = {
        "head_start": "You start every fight one step in: a portal open, a seed planted, or already hidden.",
        "free_combination": "Your first joined skill each fight costs nothing.",
        "learn_from_misses": "A failed attack still moves your own thing one step.",
        "empty_reserves": "While you hold none of your own thing, your attacks and defence gain 5. "
        "Spending everything is now a plan.",
        "repeat_combination": "Once a fight, use a joined skill again without waiting.",
        "shared_power": "Clean hits from your other affinities work your own thing too, "
        "so a Frost dart can feed your fire.",
        "heal_instead": "When your own thing would add damage to an attack, "
        "you may heal instead: 8 % for each plain attack's worth.",
        "spend_early": "Outside a fight, use up the step you would start the next one with, "
        "for +10 on one roll.",
        "carry_over": "One step of what you still hold when a fight ends carries into the next.",
    }
    assert {k: talents.rule(t.kind, t.params) for k, t in NINE.items()} == said
    common = {k for k, t in NINE.items() if t.rarity == "common"}
    assert common == {"head_start", "free_combination"}


@pytest.mark.parametrize("talent", sorted(NINE))
def test_each_grows_at_every_tier(talent: str) -> None:
    sim = give(awake("heat_burst"), talent)
    seen = {talents.rule(NINE[talent].kind, one_talent.params(sim.state, DATA))}
    for tier in range(2, 8):
        sim.state.level = tier * 10
        assert talents.next_facet(sim.state, DATA, every(sim.state, DATA)[0]) or tier == 7
        talents.gain_facets(sim, tier - 1)
        seen.add(talents.rule(NINE[talent].kind, one_talent.params(sim.state, DATA)))
    assert len(seen) == 7
