"""Every moment a path may act at, seen by made-up paths, and the rules all paths share: the cap of 3, the
lock, the choice and the target (docs/specs/affinity-own.md, Design and "The rules, exactly"; MP3.S2, D-199).

S3 to S10 fill these in without touching the shared engine, so a hook that fails here fails for all of them.
"""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import apply_condition
from pantheon.engine.own.parts import Blow, Found, Later, Path, Turn, can_stop, heal, lose, note, put
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import OWN_DOES, GameData, OwnThing, Skill
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, WOLF, damage, fight, force, move, of
from tests.engine.test_own import awake, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE


def row(path_id: str, affinity: str, *skills: str, **more: Any) -> OwnThing:
    plain = {"id": path_id, "affinity": affinity, "name": path_id.title(), "skills": skills, "text": "It is."}
    return OwnThing.model_validate({**plain, **more})


def playing(
    monkeypatch: pytest.MonkeyPatch,
    paths: dict[str, Path],
    rows: tuple[OwnThing, ...],
    *skills: str,
    foes: tuple[dict[str, Any], ...] = (BRUTE,),
    hits: int = 9,
) -> Simulation:
    """A fight for a character who carries these made-up paths and no other."""
    monkeypatch.setattr(own, "RULES", paths)
    data = DATA.model_copy(update={"own_things": rows})
    sim = awake(*(s for r in rows for s in r.skills), *skills, data=data)
    fight(sim, *["strike"] * len(foes), foes=foes)
    the(sim).foes[0].hits_left = hits
    return sim


def one(monkeypatch: pytest.MonkeyPatch, path: Path, *skills: str, **more: Any) -> Simulation:
    return playing(monkeypatch, {"probe": path}, (row("probe", "shadow", "slip_away"),), *skills, **more)


def attack(sim: Simulation, target: str = "f1", **more: Any) -> dict[str, Any]:
    return move(armed(sim), move="attack", target=target, **more)


# Seen at the right moment -----------------------------------------------------------------------------------


class Watcher(Path):
    """Writes down each call that tells of something."""

    def __init__(self) -> None:
        self.seen: list[Any] = []

    def started(self, sim: Simulation, row: OwnThing) -> None:
        self.seen.append("started")

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.seen.append(("hit", blow.foe.id, blow.skill.id if blow.skill else None, blow.hits, blow.felled))
        return ["It rings."]

    def after_cast(
        self, sim: Simulation, row: OwnThing, skill: Skill, outcome: Outcome, *rest: Any
    ) -> list[str]:
        self.seen.append(("cast", skill.id, outcome.value))
        return []

    def healed(self, sim: Simulation, row: OwnThing, skill: Skill | None, asked: int, given: int) -> None:
        self.seen.append(("healed", asked > given, given))

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self.seen.append(("between", [f.id for f in found.fell]))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self.seen.append(("end", sorted(turn.acts), turn.damage > 0, [f.id for f in turn.hitters]))

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self.seen.append(("ticked", [(f.id, c) for f, c in found.ended], [f.id for f in found.fell]))
        return []

    def won(self, sim: Simulation, row: OwnThing) -> None:
        self.seen.append("won")

    def drain(self) -> list[Any]:
        said, self.seen = self.seen, []
        return said


def test_no_two_paths_share_an_effect_word() -> None:
    """Each rule is asked about every skill used, so a shared word would set off both."""
    assert len(set(OWN_DOES)) == len(OWN_DOES)


def test_a_path_is_told_of_each_moment_of_a_turn(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    watch = Watcher()
    sim = one(monkeypatch, watch, "in_and_out", "scared_stiff", foes=TWO)
    assert watch.drain() == ["started"]
    force(HIT)
    apply_condition(sim, the(sim).foes[1], "cursed", 1)
    done = attack(sim)  # A plain attack is a clean hit too; the foe it stopped had no blow.
    assert "It rings." in done["result"]["summary"]
    assert watch.drain() == [
        ("hit", "f1", None, 1, False),
        ("end", ["attack"], True, ["f2"]),
        ("ticked", [("f2", "cursed")], []),
    ]
    move(armed(sim, "guard"), move="attack", target="f1")
    assert watch.drain()[0] == ("hit", "f1", None, 0, False)  # A guard took it.
    force(COST)
    attack(sim)
    assert [s[0] for s in watch.drain()] == ["end", "ticked"]  # Not a clean hit.
    force(MISS)
    move(armed(sim), move="flee", skill="slip_away")
    said = watch.drain()  # A step never rolls, so it succeeds.
    assert said[0] == ("cast", "slip_away", "success") and said[1][:2] == ("end", ["step"])
    force(HIT)
    move(armed(sim), move="flee", skill="in_and_out")
    assert [s[0] for s in watch.drain()] == ["cast", "between"]
    the(sim).foes[0].hits_left = 1
    attack(sim, skill="scared_stiff")
    said = watch.drain()
    assert said[0] == ("hit", "f1", "scared_stiff", 1, True)
    assert said[1][:2] == ("end", ["attack", "step"]) and said[2] == ("ticked", [], ["f1"])


def test_what_a_first_move_did_is_told_between(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    """A Surge's kind of second move: the foe the first one felled is read then, and not again at the end."""
    watch = Watcher()
    sim = one(monkeypatch, watch, foes=TWO, hits=1)
    force(HIT)
    begun = len(sim.events)
    sim.emit("foe_hit", {"foe": "f1", "name": "Brute", "hits": 1, "damage": 32})
    own.between(sim, begun)
    begun = len(sim.events)
    own.end(sim, "attack", 0, (), begun)
    own.after_tick(sim, begun)
    assert watch.drain() == [
        "started",
        ("between", ["f1"]),
        ("end", ["attack"], False, []),
        ("ticked", [], []),
    ]


def test_a_heal_is_told_with_what_there_was_room_for(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    class Brim(Watcher):
        def heals_past_full(self, *_: Any) -> bool:
            return True

    force(HIT)
    watch = Watcher()
    sim = one(monkeypatch, watch, "laying_on")
    assert "nothing to mend" in no(sim, "fight_move", move="cast", stat="resolve", skill="laying_on")
    brim = Brim()
    monkeypatch.setitem(own.RULES, "probe", brim)
    move(armed(sim), move="cast", skill="laying_on")
    assert ("healed", True, 0) in brim.drain()
    sim.state.wounds = sim.state.max_hp - 1
    sim.state.cooldowns.clear()
    move(armed(sim, "guard"), move="cast", skill="laying_on")
    assert any(s[0] == "healed" and not s[1] and s[2] > 0 for s in brim.drain())


def test_winning_is_told_once_and_no_end_runs_after_the_last_foe(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    force(HIT)
    watch = Watcher()
    sim = one(monkeypatch, watch, "in_and_out", hits=1)
    watch.drain()
    move(armed(sim), move="flee", skill="in_and_out")
    done = attack(sim)  # The second move fells the last foe.
    assert of(done["events"], "fight_ended")[0]["result"] == "victory"
    assert [s if isinstance(s, str) else s[0] for s in watch.drain()] == ["cast", "between", "hit", "won"]


def test_no_end_runs_for_one_who_is_downed_or_gone(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    watch = Watcher()
    sim = one(monkeypatch, watch)
    force(HIT)
    watch.drain()
    move(armed(sim), move="flee")
    assert watch.drain() == []
    sim = one(monkeypatch, watch)
    watch.drain()
    force(MISS)
    sim.state.wounds = sim.state.max_hp - 1
    attack(sim)
    assert sim.state.downed and watch.drain() == []


# What a path may change -------------------------------------------------------------------------------------


class Numbers(Path):
    def __init__(self, **gives: Any) -> None:
        self.gives = gives

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return int(self.gives.get("attack", 0))

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return int(self.gives.get("defence", 0))

    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        return int(self.gives.get("cut", 0)) if foe.id == "f1" else 0

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        return int(self.gives.get("block", 0)), "It helps."

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        return percent * (100 - int(self.gives.get("soften", 0))) // 100, "Softer." * bool(
            self.gives.get("soften")
        )

    def cap(self, state: GameState, data: GameData, row: OwnThing, amount: int) -> int:
        return int(self.gives.get("cap", amount))

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return self.gives.get("slips")

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        return f"{foe.name} hits nothing." if foe.id == self.gives.get("takes") else None

    def ignores_guard(self, *_: Any) -> bool:
        return bool(self.gives.get("through"))

    def counts_down(self, state: GameState, row: OwnThing, foe: Foe, condition: str) -> bool:
        return not self.gives.get("still")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return ["A tag"]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"ember": 2}


@pytest.mark.parametrize(
    ("gives", "percent"),
    [
        ({}, 60),  # Two heavy blows of 30 points.
        ({"defence": 10}, 40),
        ({"cut": 10}, 50),  # Off one foe's blow only.
        ({"block": 40}, 36),
        ({"soften": 50}, 30),
        ({"slips": "It bends"}, 0),
        ({"takes": "f1"}, 30),
        ({"cap": 1}, None),
    ],
)
def test_what_a_path_takes_off_the_blows(
    monkeypatch: pytest.MonkeyPatch, force: Any, gives: dict[str, Any], percent: int | None
) -> None:
    force(MISS)
    sim = one(monkeypatch, Numbers(**gives), foes=(HOUND, WOLF))
    done = move(armed(sim, "heavy"), move="attack", target="f1")
    want = 1 if percent is None else DATA.combat.blow_cost(sim.state.tier, percent)
    assert abs(damage(done["events"]) - want) <= 1
    if "takes" in gives:
        assert "hits nothing." in done["result"]["summary"]


def test_a_path_adds_to_an_attack_and_says_so_before_it(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = one(monkeypatch, Numbers(attack=15))
    assert own.attack_bonuses(sim.state, sim.rules.data, "attack") == [("Probe", 15)]
    assert own.attack_bonuses(sim.state, sim.rules.data, "guard") == []
    done = attack(sim)
    assert ["Probe", 15] in of(done["events"], "check_resolved")[0]["bonuses"]


def test_a_path_goes_through_a_guard_and_stops_the_clock(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    force(HIT)
    sim = one(monkeypatch, Numbers())
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 0
    sim = one(monkeypatch, Numbers(through=True, still=True))
    apply_condition(sim, the(sim).foes[0], "cursed", 2)
    apply_condition(sim, the(sim).foes[0], "frightened", 2)
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 1
    assert the(sim).foes[0].conditions == {"cursed": 2, "frightened": 1}  # One that stops a foe counts down.


def test_the_panel_shows_what_a_path_holds(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = one(monkeypatch, Numbers())
    assert own.chips(sim.state, sim.rules.data) == ["A tag"]
    assert own.foe_marks(sim.state, sim.rules.data, the(sim).foes[0]) == {"ember": 2}


# The extra hits ---------------------------------------------------------------------------------------------


class Hits(Path):
    def __init__(self, *spends: Spend) -> None:
        self.spends = list(spends)

    def extra_hits(self, *_: Any) -> list[Spend]:
        return self.spends


FREE, ALL, NEEDED = Spend("Free", "", 0, 2), Spend("All", "momentum", 3, 2), Spend("One", "heat", 3, 3, True)


def test_own_hits_stop_at_three(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    """Two made-up paths that add 2 each add 3 together, a `release` of a path's count included."""
    force(HIT)
    rows = (
        row("probe", "shadow", "slip_away"),
        row("speed", "wind", "stoop", "leave_the_ground", stock="momentum"),
    )
    paths = {"probe": Hits(FREE), "speed": Hits(ALL._replace(spent=0, kind=""))}
    sim = playing(monkeypatch, paths, rows)
    assert struck(attack(sim)) == 1 + 3
    sim = playing(monkeypatch, {"probe": Hits(FREE), "speed": Path()}, rows)
    sim.emit("count_changed", {"count": "momentum", "to": 3, "tag": "test"})
    done = attack(sim, skill="stoop")
    assert struck(done) == 1 + 3 and the(sim).counts["momentum"] == 2  # 2 free, so Dive Strike spends 1.


def test_the_order_when_the_cap_bites_and_what_is_needed(monkeypatch: pytest.MonkeyPatch) -> None:
    def settled(hits_left: int, base: int, *spends: Spend) -> list[tuple[str, int, int]]:
        sim = one(monkeypatch, Hits(*spends), hits=hits_left)
        state, data = sim.state, sim.rules.data
        found = own.spending(state, data, the(sim).foes[0], None, [], base, hits_left)
        return [(s.by, s.spent, s.hits) for s in found]

    assert settled(9, 1, NEEDED, ALL, FREE) == [("Free", 0, 2), ("All", 3, 1), ("One", 0, 0)]
    assert settled(9, 1, NEEDED) == [("One", 3, 3)]
    assert settled(3, 1, NEEDED) == [("One", 2, 2)]  # Only what the foe still needs.
    assert settled(1, 1, NEEDED, FREE) == [("Free", 0, 2), ("One", 0, 0)]
    assert settled(9, 0, NEEDED, ALL, FREE) == [("One", 0, 0), ("All", 0, 0)]  # A hit that does nothing.


# The lock ---------------------------------------------------------------------------------------------------


def test_a_foe_stopped_by_anything_is_free_of_paths_for_3_turns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sim = one(monkeypatch, Path(), foes=TWO)
    foe = the(sim).foes[0]
    assert can_stop(sim, foe)
    begun = the(sim).exchange
    apply_condition(sim, foe, "lulled", 1)
    foe.conditions.clear()
    free = []
    for later in range(6):
        the(sim).exchange = begun + later
        if can_stop(sim, foe):
            free.append(later)
    assert free == [4, 5]
    the(sim).exchange = begun
    assert "can't be stopped" in put(sim, foe, "held", 2, "Test") and foe.conditions == {}
    assert put(sim, foe, "cursed", 2, "Test") and foe.conditions == {"cursed": 2}  # Others still land.
    the(sim).exchange = begun + 9
    foe.conditions["held"] = 1
    assert not can_stop(sim, foe)  # A stop that is on is never lengthened.


# Far foes ---------------------------------------------------------------------------------------------------


class Reach(Path):
    def reaches(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None) -> bool:
        return skill is not None and skill.id == "scared_stiff"


def test_a_far_foe_neither_strikes_nor_is_reached(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    force(HIT)
    sim = one(monkeypatch, Reach(), "scared_stiff", foes=TWO)
    note(sim, "far", 1, foe=the(sim).foes[0])
    assert [f.id for f in the(sim).reachable] == ["f2"] and len(the(sim).standing) == 2
    assert "target must be one of ['f2']" in no(sim, "fight_move", move="attack", target="f1", stat="vigor")
    done = move(armed(sim), move="attack", target="f2")
    assert damage(done["events"]) == 0  # The one it stopped, and the one too far off.
    assert struck(attack(sim, skill="scared_stiff")) == 1  # This one gets there.


def test_with_every_foe_far_the_turn_still_runs(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    force(HIT)
    sim = one(monkeypatch, Path())
    note(sim, "far", 1, foe=the(sim).foes[0])
    why = no(sim, "fight_move", move="attack", target="f1", stat="vigor")
    assert why == "every foe is too far off this turn; guard, cast on yourself or flee"
    done = move(armed(sim), move="guard")
    assert damage(done["events"]) == 0 and sim.state.fight is not None
    note(sim, "far", None, foe=the(sim).foes[0])
    assert the(sim).foes[0].own == {} and the(sim).reachable


# What a path does at the end --------------------------------------------------------------------------------


class Ending(Path):
    def __init__(self, act: str) -> None:
        self.act = act

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.act == "lose":
            for foe in list(the(sim).reachable):
                lose(sim, foe, 1, "the test")
        elif self.act == "heal":
            heal(sim, 10, "the test")

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        return [Later(the(sim).foes[0], "cursed", 1, "Test: cursed (1)")] if self.act == "later" else []


def test_a_hit_a_path_costs_is_no_attack_and_may_win(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    force(MISS)
    sim = one(monkeypatch, Ending("lose"), foes=TWO)
    done = attack(sim)
    hits = of(done["events"], "foe_hit")
    assert [(h["foe"], h["hits"], h["source"]) for h in hits] == [("f1", 1, "own"), ("f2", 1, "own")]
    assert any("the test" in line for line in ledger_lines(done["events"], DATA))
    for foe in the(sim).foes:
        foe.hits_left = 1
    done = attack(sim)
    assert of(done["events"], "fight_ended")[0]["result"] == "victory"


def test_a_heal_at_the_end_never_passes_full(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    force(HIT)
    sim = one(monkeypatch, Ending("heal"))
    attack(sim)
    assert sim.state.wounds == 0
    sim.state.wounds = sim.state.max_hp // 2
    before = sim.state.hp
    done = move(armed(sim), move="attack", target="f1")
    assert sim.state.hp - before == -(-sim.state.max_hp * 10 // 100)
    assert of(done["events"], "effect_applied")[-1]["source"] == "own"


def test_what_a_path_puts_on_after_the_tick_lasts_the_next_exchange(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    force(HIT)
    sim = one(monkeypatch, Ending("later"))
    done = attack(sim)
    assert the(sim).foes[0].conditions == {"cursed": 1}
    assert any("Test: cursed (1)" in line for line in ledger_lines(done["events"], DATA))


# The choice and the target ----------------------------------------------------------------------------------


class Asks(Path):
    def choices(self, skill: Skill) -> tuple[str, ...]:
        return ("left", "right") if skill.id == "slip_away" else ()

    def aims(self, skill: Skill) -> bool:
        return skill.id == "wake_your_shadow"

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "not twice" if the_state(state).own.get("used") else None

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        note(sim, "used", 1)
        return [f"{skill.name}: {choice or target}."]


def the_state(state: GameState) -> Any:
    assert state.fight is not None
    return state.fight


def test_a_skill_may_ask_for_a_choice_or_a_target(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    force(HIT)
    rows = (row("probe", "shadow", "slip_away", "wake_your_shadow", "unseen_strike"),)
    sim = playing(monkeypatch, {"probe": Asks()}, rows, foes=TWO)
    slip = {"move": "flee", "stat": "agility", "skill": "slip_away"}
    wake = {"move": "guard", "stat": "agility", "skill": "wake_your_shadow"}
    assert "needs a choice: one of ['left', 'right']" in no(sim, "fight_move", **slip)
    assert "choice must be one of" in no(sim, "fight_move", **slip, choice="up")
    assert "has nothing to choose" in no(sim, "fight_move", **wake, target="f1", choice="left")
    assert "nothing to choose" in no(sim, "fight_move", move="guard", stat="vigor", choice="left")
    assert "needs a target: one of ['f1', 'f2']" in no(sim, "fight_move", **wake)
    assert "needs a target" in no(sim, "fight_move", **wake, target="f9")
    done = move(armed(sim), move="guard", skill="wake_your_shadow", target="f2")
    assert "Wake Your Shadow: f2." in done["result"]["summary"]
    sim.state.cooldowns.clear()
    assert no(sim, "fight_move", **slip, choice="left") == "not twice"
    note(sim, "used", None)
    result = apply_tool(sim, "fight_move", {**slip, "choice": "left"})
    assert result.accepted and "Slip Away: left." in result.data["summary"]


# When nothing is carried ------------------------------------------------------------------------------------


def test_without_a_path_nothing_is_asked(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    force(HIT)
    watch = Watcher()
    monkeypatch.setattr(own, "RULES", {"probe": watch})
    data = DATA.model_copy(update={"own_things": (row("probe", "shadow", "slip_away"),)})
    sim = awake("unseen")
    sim.rules = replace(CANON, data=data)
    fight(sim, "strike", foes=(BRUTE,))
    move(armed(sim), move="flee", skill="unseen")
    attack(sim)
    assert watch.seen == [] and of(sim.events, "own_changed") == []
