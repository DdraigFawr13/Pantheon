"""MF3.S1: a fated start, the owner's "chosen one" option (docs/specs/fated-start.md, D-206)."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import affinity, fate, talent_draw, talents
from pantheon.engine.commands import SIGN, create_character
from pantheon.engine.leftoff import left_off
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_affinity_rite import DATA, HUMAN, RULES, WILD, _choices, made

FATED = DATA.affinity_rules.fated
FLOOR = FATED.floor
RARE = set(DATA.affinities.rare)
STARTS = 2000
assert DATA.talents is not None
LEGENDS = {t.id for t in DATA.talents.talents if t.rarity == "legendary"}
FLAME: dict[str, Any] = {**HUMAN, "innate_affinity": "flame"}


def fated(seed: int = 1, **changes: Any) -> Simulation:
    return made(seed, **(FLAME | {"fate": "fated"} | changes))


def extras(sim: Simulation) -> tuple[str, ...]:
    return tuple(p["affinity"] for t, p in sim.events if t == "affinity_woke")[2:]


def rare_talents(sim: Simulation) -> int:
    return talent_draw.rare_count(DATA, sim.state.talent_offers)


def with_floor(**changes: Any) -> Any:
    """The rules with other numbers for the floor."""
    changed = FATED.model_copy(update={"floor": FLOOR.model_copy(update=changes)})
    table = DATA.affinity_rules.model_copy(update={"fated": changed})
    return replace(RULES, data=DATA.model_copy(update={"affinity_rules": table}))


def test_d206_the_odds_table() -> None:
    assert FATED.innate == DATA.affinity_rules.rite.strong == (25, 30)
    assert FATED.weaker == {"usual": (0, 2), "wild": (1, 2)} and FATED.rare_one_in == 4
    assert (FLOOR.least, FLOOR.tries) == (288, 20)


@pytest.mark.usefixtures("uncounted")
def test_d206_every_fated_start_is_in_the_lucky_quarter() -> None:
    """The spec's bands, on the usual rite, and a Legendary Talent in 1 offer of 4 after the floor (D-207)."""
    rare = legends = 0
    weaker = [0, 0, 0]
    for seed in range(1, STARTS + 1):
        sim = fated(seed)
        found, state = extras(sim), sim.state
        assert fate.points(state, DATA, found) >= FLOOR.least, seed
        assert rare_talents(sim) >= 1 and len(set(state.talent_offers)) == 3, seed
        assert FATED.innate[0] <= state.affinity_values["flame"] <= FATED.innate[1], seed
        weaker[len(found)] += 1
        rare += bool(set(found) & RARE)
        mine = [o for o in state.talent_offers if o in LEGENDS]
        assert len(mine) <= 1, seed
        legends += len(mine)
    assert all(0.30 <= n / STARTS <= 0.37 for n in weaker)  # "Each as likely" on the form (D-221).
    assert 0.19 <= rare / STARTS <= 0.26
    assert 0.22 <= legends / STARTS <= 0.28


@pytest.mark.parametrize("changes", [FLAME, WILD, {**FLAME, "second_affinity": "space"}])
def test_d206_the_same_seed_gives_the_same_fated_start(changes: dict[str, Any]) -> None:
    sim = made(5, **changes, fate="fated")
    assert sim.state.fated and sim.events == made(5, **changes, fate="fated").events
    replayed = GameState()  # A save read back from its events is the same character (ENG-08).
    for type_, payload in sim.events:
        apply_event(replayed, type_, payload)
    assert replayed == sim.state


def test_d206_tries_thrown_away_leave_no_event() -> None:
    """A floor nobody reaches: every try is made, and only the best one is on the record."""

    def worth(seed: int, tries: int) -> int:
        sim = Simulation(GameState(), RngStreams.from_seed(seed), with_floor(least=10**6, tries=tries), 0)
        create_character(sim, _choices(**FLAME, fate="fated"))
        kinds = [t for t, _ in sim.events]
        assert kinds.count("affinity_values_set") == kinds.count("talent_offered") == 1
        return fate.points(sim.state, DATA, extras(sim))

    pairs = [(worth(seed, 1), worth(seed, 6)) for seed in range(1, 11)]
    assert all(best >= first for first, best in pairs)  # Both start with the same try.
    assert any(best > first for first, best in pairs)


def test_d206_a_chosen_second_is_kept_and_does_not_count_as_rare() -> None:
    for seed in range(1, 30):
        sim = fated(seed, innate_affinity="mind", second_affinity="space")
        assert list(sim.state.affinities)[:2] == ["mind", "space"] and "space" not in extras(sim)
    starts = (made(seed, **FLAME, second_affinity="space").state for seed in range(1, 30))
    state = next(s for s in starts if len(s.affinities) == 2)  # Others wake a third.
    weaker, first = sorted(state.affinity_values[a] for a in ("flame", "space"))
    assert fate.points(state, DATA, ()) == (
        FLOOR.first[first]
        + FLOOR.awake[2]
        + FLOOR.strong[int(weaker >= 25)]
        + FLOOR.rare_extras[0]
        + FLOOR.rare_talents[talent_draw.rare_count(DATA, state.talent_offers)]
    )


def test_d206_a_wild_rite_takes_it() -> None:
    for seed in range(1, 30):
        sim = made(seed, **WILD, fate="fated")
        assert len(sim.state.affinities) in (3, 4) and rare_talents(sim) >= 1
        assert max(affinity.awake(sim.state).values()) >= FATED.innate[0]


@pytest.mark.parametrize(
    ("changes", "weaker"),
    [
        (FLAME, {0, 1, 2}),
        ({**FLAME, "second_affinity": "space"}, {0, 1, 2}),
        (WILD, {1, 2}),
        ({**FLAME, "rite": "twin"}, {0}),
    ],
)
def test_d221_a_fated_start_has_two_strong_affinities_and_up_to_two_weaker(
    changes: dict[str, Any], weaker: set[int]
) -> None:
    """The owner's rule, 2026-12-24. The first two are the strong ones, so a chosen second is too."""
    rite, seen = DATA.affinity_rules.rite, set()
    for seed in range(1, 61):
        sim = made(seed, **changes, fate="fated")
        values = affinity.awake(sim.state)
        found = extras(sim)
        assert len(set(found)) == len(found) == len(values) - 2, seed
        assert all(rite.strong[0] <= values[a] <= rite.strong[1] for a in values.keys() - set(found)), seed
        assert all(rite.second[0] <= values[a] <= rite.second[1] for a in found), seed
        assert len(sim.state.skill_offers) == len(values), seed  # One starting skill for each (D-214).
        assert "second_affinity" not in changes or values["space"] >= rite.strong[0]
        seen.add(len(found))
    assert seen == weaker


def test_d221_the_fated_table_must_score_every_start_it_can_roll() -> None:
    three = FATED.model_dump() | {"weaker": {"usual": (0, 3), "wild": (1, 2)}}
    with pytest.raises(ValueError, match="points for everything"):
        type(FATED).model_validate(three)


def test_d206_the_class_rules_refuse_it() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    with pytest.raises(Rejected, match="only for the affinity ruleset"):
        create_character(sim, _choices(ruleset="classes", fate="fated"))
    assert sim.events == []


def test_d206_an_ordinary_start_reads_none_of_it() -> None:
    """The fated numbers can change without moving an ordinary character's dice, and nothing marks one."""
    rules = with_floor(least=0, tries=1)
    for changes in (FLAME, WILD, {"ruleset": "classes"}):
        sim = Simulation(GameState(), RngStreams.from_seed(7), rules, 0)
        create_character(sim, _choices(**changes))
        assert sim.events == made(7, **changes).events and not sim.state.fated
        assert all("fated" not in p for _, p in sim.events)
        assert SIGN not in [h.description for h in sim.state.hooks]


def test_d206_an_offer_drawn_again_still_holds_a_rare_talent() -> None:
    """An offer nobody has picked from is redrawn when the list changes (D-197); the sure Rare one stays."""
    sim = fated()
    for _ in range(40):
        sim.state.talent_draw = 0
        talents.ensure_talent_offer(sim)
        assert rare_talents(sim) >= 1 and len(set(sim.state.talent_offers)) == 3


def test_d206_the_sign() -> None:
    """A Ledger line at the rite, and an open thread like the Debt: someone noticed. No more than that."""
    sim = fated()
    (rite,) = [p for t, p in sim.events if t == "affinity_values_set"]
    (line,) = ledger_lines([("affinity_values_set", rite)], DATA)
    assert line.endswith("It marks one line twice, and does not say why.")
    debt, _, sign = sim.state.hooks
    assert sign.description == sign.shown == SIGN
    assert (sign.source_choice, sign.due_condition) == (debt.source_choice, debt.due_condition)
    assert not left_off(sim.state, DATA).waiting  # Nobody waits on the player for it.
    (plain,) = [p for t, p in made(1, **FLAME).events if t == "affinity_values_set"]
    assert "twice" not in ledger_lines([("affinity_values_set", plain)], DATA)[0]
