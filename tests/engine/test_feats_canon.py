"""The hidden titles in `world/feats/` (MF.S1, D-163). KEPT FROM THE OWNER, like the file they test: in chat,
commits, PRs and docs describe this file only by its name.

Each title has one run of engine events that earns it and near misses that do not, so every one is reachable.
"""

from collections.abc import Callable
from typing import Any

import pytest

from pantheon.engine import titles
from pantheon.engine.timeline import Simulation
from pantheon.world.feats import feat_problems
from tests.engine.test_rest_skills_regions import DATA, call, make, turn

HIDDEN = {t.id: t for t in DATA.titles if t.event is not None}
Script = Callable[[Simulation], None]


def fresh() -> Simulation:
    return turn(make())


def start(
    sim: Simulation, foes: int = 1, tier: int = 1, threat: str = "standard", ambush: bool = False
) -> None:
    listed = [
        {
            "id": f"f{n}",
            "name": f"Foe {n}",
            "tier": tier,
            "threat": threat,
            "hits_left": 1,
            "intent": "strike",
        }
        for n in range(1, foes + 1)
    ]
    sim.emit("fight_started", {"foes": listed, "ambush": ambush})


def hurt_to(sim: Simulation, percent: int) -> None:
    left = sim.state.max_hp * percent // 100
    amount = sim.state.hp - left
    sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": "exchange", "reason": "x"})
    if not left:
        sim.emit("downed", {"reason": "x"})


def heal(sim: Simulation) -> None:
    sim.emit(
        "effect_applied", {"kind": "heal", "amount": sim.state.wounds, "source": "item:x", "reason": "x"}
    )


def fell(sim: Simulation, *foes: str) -> None:
    for foe in foes:
        sim.emit("foe_hit", {"foe": foe, "name": foe, "hits": 1})


def exchange(sim: Simulation, times: int = 1, attacked: bool = True) -> None:
    for _ in range(times):
        sim.emit("exchange_ended", {"mana_regen": 0, "stamina_regen": 0, "intents": {}, "attacked": attacked})


def end(sim: Simulation, result: str = "victory") -> None:
    sim.emit("fight_ended", {"result": result})


def use(sim: Simulation, *skills: str) -> None:
    for skill in skills:
        sim.emit("skill_spent", {"skill": skill, "pool": None, "cost": 0, "cooldown": 0})


def check(sim: Simulation, chance: int, outcome: str = "success", **more: Any) -> None:
    sim.emit(
        "check_resolved",
        {
            "check_id": f"c{sim.state.checks_made + 1}",
            "stat": "presence",
            "chance": chance,
            "outcome": outcome,
            "automatic": False,
            "complication": False,
            "challenge_tier": 1,
            **more,
        },
    )


def won(hp: int = 100, before: Script | None = None, **fight: Any) -> Script:
    def script(sim: Simulation) -> None:
        start(sim, **fight)
        if hp < 100:
            hurt_to(sim, hp)
        if before is not None:
            before(sim)
        end(sim)

    return script


def fled(hp: int) -> Script:
    def script(sim: Simulation) -> None:
        start(sim)
        hurt_to(sim, hp)
        end(sim, "fled")

    return script


def rolled(chance: int, outcome: str = "success", **more: Any) -> Script:
    return lambda sim: check(sim, chance, outcome, **more)


def rift(hp: int, floor: int = 2) -> Script:
    def script(sim: Simulation) -> None:
        sim.emit("rift_entered", {"rift": "sunken_stair"})
        hurt_to(sim, hp)
        sim.emit("rift_left", {"rift": "sunken_stair", "from_floor": floor, "reason": "out"})

    return script


def refused_gods(*reasons: str) -> Script:
    def script(sim: Simulation) -> None:
        for reason, god in zip(reasons, ("kaul", "ysmere"), strict=True):
            sim.emit("oath_refused", {"oath": "x", "god": god, "reason": reason})

    return script


def disarmed(sim: Simulation) -> None:
    sim.emit("item_unequipped", {"slot": "weapon"})


def armed(sim: Simulation) -> None:
    sim.emit("item_equipped", {"slot": "weapon", "item": "x"})


def spent(sim: Simulation) -> None:
    for pool in ("mana", "stamina"):
        cost = getattr(sim.state, pool)
        sim.emit("skill_spent", {"skill": "x", "pool": pool, "cost": cost, "cooldown": 0})


def injured(sim: Simulation) -> None:
    sim.emit("injury_gained", {"stat": "presence", "amount": 10, "reason": "x"})


def up_again(sim: Simulation) -> None:
    hurt_to(sim, 0)
    heal(sim)


def hurt_before(tier: int) -> Script:
    def script(sim: Simulation) -> None:
        injured(sim)
        start(sim, tier=tier)
        end(sim)

    return script


def after_death(*results: str) -> Script:
    """A fight that ends in a Reckoning, then fights that end in `results`."""

    def script(sim: Simulation) -> None:
        start(sim)
        sim.emit("reckoning", {"count": 1})
        end(sim, "reckoning")
        for result in results:
            start(sim)
            end(sim, result)

    return script


def long_odds(at: int, **kind: Any) -> tuple[Script, list[Script]]:
    """Earned at `at` odds in its kind of check; not one point easier, not failed, not in another kind."""
    return rolled(at, **kind), [
        rolled(at + 1, **kind),
        rolled(at, "failure", **kind),
        rolled(at, stat="vigor", category="medicine"),
    ]


SCRIPTS: dict[str, tuple[Script, list[Script]]] = {
    "still_standing": (won(10, tier=2), [won(20, tier=2), won(10), won(0, up_again, tier=2)]),
    "gone_like_smoke": (fled(20), [fled(40), fled(0)]),
    "every_tool_in_the_box": (
        won(before=lambda s: use(s, "a", "b", "c", "d")),
        [won(before=lambda s: use(s, "a", "b", "c", "a", "b"))],
    ),
    "above_your_station": (won(tier=2, threat="elite"), [won(tier=2), won(threat="elite")]),
    "the_room_went_quiet": (rolled(30), [rolled(31), rolled(30, category="persuasion")]),
    "against_the_fall": long_odds(30, category="athletics"),
    "never_there_at_all": (
        won(foes=3, ambush=True),
        [won(foes=3), won(foes=2, ambush=True), won(90, foes=3, ambush=True)],
    ),
    "read_like_a_page": (
        won(before=lambda s: exchange(s, 5)),
        [
            won(before=lambda s: exchange(s, 4)),
            won(before=lambda s: exchange(s, 9, attacked=False)),
            won(90, lambda s: exchange(s, 5)),
        ],
    ),
    "up_from_the_dark": (rift(20), [rift(50), rift(20, floor=1), rift(0)]),
    "the_buried_answer": long_odds(30, category="lore"),
    "a_friend_of_a_friend": long_odds(30, category="streetwise"),
    "answered_anyway": long_odds(15, category="ritual"),
    "a_word_uphill": long_odds(30, category="persuasion"),
    "better_than_it_had_any_right_to_be": long_odds(30, category="craft"),
    "twice_risen": (won(before=up_again), [won(10), won(0)]),
    "that_should_not_have_worked": (
        rolled(-20),
        [rolled(11), rolled(5, "success_at_cost"), rolled(5, "failure")],
    ),
    "nothing_could_go_wrong": (rolled(120, complication=True), [rolled(94, complication=True), rolled(99)]),
    "bare_hands_bad_idea": (
        won(before=disarmed, threat="elite"),
        [
            won(before=armed, threat="elite"),
            won(before=disarmed),
            won(before=lambda s: (disarmed(s), use(s, "a"))[0], threat="elite"),
        ],
    ),
    "no_thank_you": (refused_gods("refused", "refused"), [refused_gods("refused", "left unanswered")]),
    "one_breath": (
        won(foes=3, before=lambda s: fell(s, "f1", "f2", "f3")),
        [won(foes=3, before=lambda s: (fell(s, "f1", "f2"), exchange(s), fell(s, "f3"))[0])],
    ),
    "the_long_quarrel": (
        won(90, lambda s: exchange(s, 12)),
        [won(90, lambda s: (exchange(s, 11), exchange(s, 9, attacked=False))[0])],
    ),
    "the_last_drop": (won(before=spent), [won()]),
    "the_debt_answered": (after_death("victory"), [after_death(), after_death("fled", "victory"), won()]),
    "walking_wounded": (hurt_before(2), [hurt_before(1), won(tier=2), won(before=injured, tier=2)]),
}


def claimed(script: Script) -> set[str]:
    sim = fresh()
    script(sim)
    titles.settle(sim, award=False)
    return set(sim.state.deeds.waiting)


def test_d163_every_hidden_title_has_a_script() -> None:
    assert set(SCRIPTS) == set(HIDDEN)


@pytest.mark.parametrize("title", sorted(SCRIPTS))
def test_d163_the_feat_earns_the_title(title: str) -> None:
    earns, misses = SCRIPTS[title]
    assert title in claimed(earns)
    for miss in misses:
        assert title not in claimed(miss)


def test_d163_the_ceiling_and_the_outline() -> None:
    public = DATA.model_copy(update={"titles": tuple(t for t in DATA.titles if t.event is None)})
    assert feat_problems(tuple(HIDDEN.values()), public) == []
    assert len(HIDDEN) == 24 and sum(t.rare for t in HIDDEN.values()) == 3


def test_d163_the_facts_come_from_real_fights() -> None:
    """Through the narrator's own tools: the engine's real events feed the tally, not only built ones."""
    sim = fresh()
    foes = [{"name": f"Thug {n}", "tier": 1, "threat": "minion", "person": True} for n in (1, 2, 3)]
    call(sim, "start_fight", foes=foes, ambush=True, reason="x")
    wounds = sim.state.wounds
    exchanges = 0
    while sim.state.fight is not None and not sim.state.downed:
        standing = sim.state.fight.standing
        call(sim, "fight_move", move="attack", target=standing[0].id, stat="agility", reason="x")
        exchanges += 1
        titles.settle(sim, award=False)
        if sim.state.fight is None:
            break
        tally = sim.state.deeds.fight
        assert tally is not None and tally.ambush and tally.foes == 3
        assert tally.damage == sim.state.wounds - wounds
        assert tally.felled == 3 - len(sim.state.fight.standing) and tally.attacks == exchanges
        sim = turn(sim)
    assert exchanges >= 1
