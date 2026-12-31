"""The unique Talent itself (D-261): its parts in canon, the three on offer, its gift, a game with none."""

import random
from itertools import combinations

import pytest

from pantheon.engine import rerolls, talent_draw
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.talents import first_offer, offer_talents
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.engine.unique import kept, parts
from pantheon.world.schemas import UniqueTalents
from tests.engine.test_magic import DATA, HOUND, move, of
from tests.engine.test_talent_moves_d197 import _skill, held
from tests.engine.unique.scene import GUARD, HIT_AT, scene

TALENT = "unique_{}_{}_{}"
GIFTS = [f"{a}{n}" for a in (DATA.unique_talents.affinities if DATA.unique_talents else ()) for n in (1, 2)]


def table() -> UniqueTalents:
    assert DATA.unique_talents is not None
    return DATA.unique_talents


def split(talent: str) -> list[str]:
    return talent.split("_")[1:]


# Canon ------------------------------------------------------------------------------------------------------


def test_d261_every_affinity_has_two_moments_two_changes_and_two_gifts() -> None:
    known = {*DATA.affinities.basic, *DATA.affinities.rare}
    assert {*table().affinities} == known and len(known) == 27
    for row in table().affinities.values():
        assert (len(row.moments), len(row.changes), len(row.gifts)) == (2, 2, 2)
    names = [p.name for row in table().affinities.values() for p in (*row.moments, *row.changes)]
    assert len({*names}) == len(names) == 108


def test_d261_the_pairs_set_apart_are_pairs_of_this_table() -> None:
    rows = table()
    for pair in (*rows.taken, *rows.once, *rows.never):
        moment, change = pair.split()
        assert moment in rows.moments and change in rows.changes, pair


def test_d261_no_pair_has_the_name_of_something_else_in_the_game() -> None:
    used = {
        str(getattr(row, "name", "")).lower()
        for rows in (DATA.skills, DATA.titles, DATA.talents.talents if DATA.talents else ())
        for row in rows
    }
    closed = {*table().taken, *table().never}
    for moment, (_, when) in table().moments.items():
        for change, (_, then) in table().changes.items():
            if f"{moment} {change}" not in closed:
                assert f"{when.name} {then.name}".lower() not in used


def test_d261_every_change_and_moment_reads_as_one_sentence() -> None:
    for talent in ("unique_kind_seed_flame1", "unique_outnumbered_visitor_beast2"):
        row = table().talent(talent)
        assert row is not None and row.name and row.rarity == "rare"
        text = str(row.params["text"])
        assert text.startswith("When ") and ", " in text and "Once a day, outside a fight, you can " in text
    for wrong in ("unique_kind_seed", "unique_kind_kind_flame1", "unique_kind_seed_flame3", "wide_awake"):
        assert table().talent(wrong) is None


# The three on offer -----------------------------------------------------------------------------------------


def own_three(affinities: list[str]) -> bool:
    """Whether any two picks of their own pairs leave a third that shares no part with them."""
    own = parts.pairs(table(), affinities)

    def apart(*rows: tuple[str, str]) -> bool:
        return len({m for m, _ in rows}) == len({c for _, c in rows}) == len(rows)

    twos = [(a, b) for a, b in combinations(own, 2) if apart(a, b)]
    return bool(twos) and all(any(apart(a, b, c) for c in own) for a, b in twos)


def test_d261_three_talents_with_nothing_in_common() -> None:
    rng, dice = RngStreams.from_seed(261), random.Random(261)
    names = [*table().affinities]
    for _ in range(60):
        mine = dice.sample(names, dice.choice((1, 2, 3)))
        three = parts.deal(mine, DATA, rng)
        assert len({*three}) == 3
        rows = [split(t) for t in three]
        for moment, change, gift in rows:
            pair = {table().moments[moment][0], table().changes[change][0]}
            if own_three(mine):
                assert {*pair, gift[:-1]} <= {*mine}
                assert len({*pair, gift[:-1]}) == len(mine)  # One part from each of three.
            else:  # Too few of their own that are worth having: one part is still theirs.
                assert pair & {*mine}
        assert len({(m, c) for m, c, _ in rows}) == 3  # Never two that differ in the gift alone.
        if len(mine) > 1:
            assert len({m for m, _, _ in rows}) == len({c for _, c, _ in rows}) == 3
            assert len({gift for _, _, gift in rows}) == 3


def test_d261_no_talent_is_dealt_twice() -> None:
    """Ten thousand characters of one player, a third of whom share their affinities."""
    rng, dice = RngStreams.from_seed(1), random.Random(1)
    names, had = [*table().affinities], set[str]()
    for n in range(10_000):
        mine = ["flame", "frost", "storm"] if n % 3 == 0 and n < 300 else dice.sample(names, 3)
        three = parts.deal(mine, DATA, rng, had)
        assert len({*three}) == 3 and had.isdisjoint(three)
        had.add(dice.choice(three))
    assert len(had) == 10_000


def test_d261_a_mix_that_runs_out_takes_other_gifts_and_then_other_parts() -> None:
    mine = next([a, b] for a, b in combinations(table().affinities, 2) if own_three([a, b]))
    rng, own = RngStreams.from_seed(2), {f"{m} {c}" for m, c in parts.pairs(table(), mine)}
    had: set[str] = set()

    def next_three() -> tuple[bool, bool]:
        """Whether their moments and changes are the affinity's own, and whether their gifts are too."""
        rows = [split(t) for t in parts.deal(mine, DATA, rng, had)]
        assert len(rows) == 3
        return all(f"{m} {c}" in own for m, c, _ in rows), all(g[:-1] in mine for *_, g in rows)

    assert next_three() == (True, True)
    had |= {TALENT.format(*pair.split(), g) for pair in own for g in GIFTS if g[:-1] in mine}
    assert next_three() == (True, False)
    had |= {TALENT.format(*pair.split(), g) for pair in own for g in GIFTS}
    assert next_three()[0] is False
    for talent in parts.deal(mine, DATA, rng, had):  # One part is still theirs.
        moment, change, _ = split(talent)
        assert {table().moments[moment][0], table().changes[change][0]} & {*mine}
    half = {f"{m} {c}" for m, c in parts.pairs(table(), mine, half=True)}
    had |= {TALENT.format(*pair.split(), g) for pair in half for g in GIFTS}
    assert len({*parts.deal(mine, DATA, rng, had)} - had) == 3  # Then any two parts.


def test_d261_pairs_that_are_closed_never_come(monkeypatch: pytest.MonkeyPatch) -> None:
    few = parts.pairs(table(), ["flame", "frost"])
    shut = " ".join(few[0])
    monkeypatch.setitem(table().__dict__, "never", [shut])
    assert few[0] not in parts.pairs(table(), ["flame", "frost"])
    for pair in table().taken:
        moment, change = pair.split()
        both = {table().moments[moment][0], table().changes[change][0]}
        assert (moment, change) not in parts.pairs(table(), both)


def test_d261_nobody_is_dealt_a_part_that_does_nothing_for_them() -> None:
    """Somebody who only strikes for stamina is asked for no spell."""
    strike = next(s for s in DATA.skills if s.pool == "stamina" and s.form == "strike" and not s.effects)
    for part in ("costly", "called", "bargain", "kind", "layered", "formula"):
        assert not parts.suits(DATA, part, [strike]) and parts.suits(DATA, part, None)
    rng = RngStreams.from_seed(3)
    for _ in range(40):
        for talent in parts.deal(["storm", "tide", "radiance"], DATA, rng, (), [strike]):
            assert all(parts.suits(DATA, p, [strike]) for p in split(talent)[:2])


# A new character --------------------------------------------------------------------------------------------


def fresh(seed: int = 5) -> Simulation:
    """Somebody just made, with no Talent yet."""
    sim = held("saved_luck", seed=seed)
    sim.state.talents = []
    sim.state.talent_offers = []
    return sim


def test_d261_a_new_character_chooses_from_three_unique_ones() -> None:
    sim = fresh()
    offer_talents(sim)
    three = [*sim.state.talent_offers]
    assert len(three) == 3 and all(t.startswith("unique_") for t in three)
    chosen = three[0]
    sim.emit("talent_chosen", {"talent": chosen})
    assert sim.state.talent_ids == [chosen] and DATA.talent_of(chosen) is not None
    assert not parts.dealt(sim.state, DATA)  # What Levels bring is a feat.


def test_d261_what_another_character_has_is_never_on_offer() -> None:
    sim = fresh()
    first = first_offer(sim.state, DATA, RngStreams.from_seed(8), ())
    again = first_offer(sim.state, DATA, RngStreams.from_seed(8), first)
    assert len({*again}) == 3 and {*again}.isdisjoint(first)


def test_d261_rerolls_are_new_and_fit_the_affinities() -> None:
    sim = fresh()
    offer_talents(sim)
    own = [*sim.state.talent_offers]
    hands = rerolls.talent_hands(sim.state, DATA, 9, 5, {own[0]})
    assert len(hands) == 5 and all(own[0] not in hand for hand in hands)
    assert rerolls.hands_of(sim.state, DATA, 9, 5, {own[0]}) == [own, *hands]
    skills = talent_draw.in_reach(sim.state, DATA)
    dealt = [t for hand in hands for t in hand if t.startswith("unique_")]
    assert len(dealt) > 10 and all(parts.suits(DATA, p, skills) for t in dealt for p in split(t)[:2])


# The gift ---------------------------------------------------------------------------------------------------

CAST = {
    **{"skill": "gift", "purpose": "other", "target": "the ferry", "stat": "presence"},
    **{"challenge_tier": 1, "stakes": "none"},
}


def holder(gift: str = "flame1", talent: str = "unique_merciful_gust_{}") -> Simulation:
    sim = held(talent.format(gift))
    assert parts.held(sim.state, DATA) is not None
    return sim


@pytest.mark.parametrize("gift", GIFTS)
def test_d261_every_gift_can_be_used_once_a_day(gift: str) -> None:
    sim = holder(gift)
    done = apply_tool(sim, "cast", CAST)
    assert done.accepted, done.reason
    (used,) = [p for t, p in sim.events if t == "unique_gift_used"]
    assert used["text"] == table().gift(gift) and used["text"] in done.data["summary"]
    assert not of(sim.events, "check_resolved") and not of(sim.events, "skill_spent")
    again = apply_tool(sim, "cast", CAST)
    assert not again.accepted and "used today" in str(again.reason)


def test_d261_the_gift_is_back_the_next_day() -> None:
    sim = holder()
    assert apply_tool(sim, "cast", CAST).accepted
    assert apply_tool(sim, "advance_time", {"span": "day", "reason": "a day goes by"}).accepted
    assert apply_tool(sim, "cast", CAST).accepted


def test_d261_the_gift_never_fails_and_not_in_a_fight() -> None:
    assert check_preview(holder().state, DATA, CAST).chance is None
    sim = scene("merciful", "gust")
    done = apply_tool(sim, "cast", CAST)
    assert not done.accepted and "fight" in str(done.reason)


def test_d261_no_gift_without_the_talent() -> None:
    done = apply_tool(held("long_hold"), "cast", CAST)
    assert not done.accepted


# Kept, and gone ---------------------------------------------------------------------------------------------


@pytest.mark.usefixtures("even_hits")
def test_d261_a_fight_with_the_talent_is_saved_whole() -> None:
    sim = scene("wayward", "ember", _skill("flame", "bolt"))
    for turn in (HIT_AT, GUARD, HIT_AT):
        move(sim, **turn)
    again = GameState.model_validate_json(sim.state.model_dump_json())
    assert again == sim.state and kept.of(again) == kept.of(sim.state) and kept.of(again) is not None


def test_d261_somebody_without_one_has_nothing_of_it_in_the_save() -> None:
    sim = scene("wayward", "ember")
    assert kept.of(sim.state) is not None
    plain = held("saved_luck")
    assert apply_tool(plain, "start_fight", {"foes": [HOUND], "reason": "a hound"}).accepted
    move(plain, **HIT_AT)
    assert kept.of(plain.state) is None and not of(plain.events, kept.CHANGED)


def test_formula_field_pair_and_hour() -> None:
    sim = held("unique_inventive_formula_arcane1", "conjure_weapon", "mana_blade")
    pair = {
        **CAST,
        "skill": "conjure_weapon",
        "target": "spear",
        "formula": {"skill": "mana_blade", "target": "spear", "purpose": "other"},
    }
    assert not apply_tool(sim, "cast", CAST).accepted
    assert not apply_tool(sim, "cast", {**pair, "skill": "mana_blade"}).accepted
    start = len(sim.events)
    result = apply_tool(sim, "cast", pair)
    assert result.accepted, result.reason
    assert sim.state.conjured == "spear" and sim.state.edge_attacks == 2
    assert len(of(sim.events[start:], "skill_spent")) == 2
    assert not of(sim.events[start:], "check_resolved")
    sim.state = GameState.model_validate_json(sim.state.model_dump_json())
    sim.state.minutes += 59
    assert not apply_tool(sim, "cast", pair).accepted
    sim.state.minutes += 1
    assert apply_tool(sim, "cast", pair).accepted


def test_formula_rejects_an_unaffordable_pair_without_spending() -> None:
    sim = held("unique_inventive_formula_arcane1", "conjure_weapon", "mana_blade")
    sim.state.stamina_spent = sim.state.max_stamina
    pair = {
        **CAST,
        "skill": "conjure_weapon",
        "target": "axe",
        "formula": {"skill": "mana_blade", "target": "axe", "purpose": "other"},
    }
    start = len(sim.events)
    assert not apply_tool(sim, "cast", pair).accepted
    assert not sim.events[start:] and not sim.state.talents[0].formula_until
