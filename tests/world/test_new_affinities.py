"""The files of `world/data/affinities/` (MF15.S0, D-247): closed until built, and what opening one does."""

import shutil
from collections.abc import Callable
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, mixes, own
from pantheon.engine.commands import create_character, innate_affinity_options, second_affinity_options
from pantheon.engine.own import joined, light
from pantheon.engine.progression import absorb_shard
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.ui.cli import new_cards
from pantheon.ui.cli.rolls import AFFINITY_WORDS, affinity_words
from pantheon.world import new_affinities
from pantheon.world.loader import CanonError, load_data
from pantheon.world.schemas import GameData
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import HUMAN, _choices, made
from tests.world.stand_in import fill, shut

assert WORLD.data is not None
DATA = WORLD.data
CANON = Path(__file__).resolve().parents[2] / "world" / "data"
FILES = {f.id: f for f in new_affinities.read(CANON / "affinities")}
CLOSED = [i for i, f in FILES.items() if not f.open]


@pytest.fixture(scope="module")
def loaded(tmp_path_factory: pytest.TempPathFactory) -> Callable[..., GameData]:
    """The canon tables with stand-ins for these alone, whatever is built; each set loaded once."""
    kept: dict[tuple[str, ...], GameData] = {}

    def load(*names: str) -> GameData:
        if names not in kept:
            folder = tmp_path_factory.mktemp("world") / "data"
            shutil.copytree(CANON, folder)
            for name in FILES:
                shut(folder, name)
            fill(folder, *names)
            kept[names] = load_data(folder)
        return kept[names]

    return load


def test_mf15_the_eight_are_listed_and_a_closed_one_is_nowhere_in_the_game() -> None:
    assert list(FILES) == ["force", "arcane", "poison", "sand", "illusion", "conjuring", "summoning", "time"]
    assert {i for i, f in FILES.items() if f.kind == "basic"} == {"force", "poison", "sand"}
    listed = DATA.affinities
    assert listed.closed == tuple(CLOSED) and listed.later == tuple(i for i in FILES if i not in CLOSED)
    known = {
        *listed.all_named(), *DATA.affinity_rules.stat_of, *DATA.affinity_kits, *listed.about,
        *affinity_words(DATA), *DATA.affinity_rules.choosable_rare,
        *(a for s in DATA.skills for a in s.affinities), *(t.affinity for t in DATA.own_things),
        *made().state.affinity_values,
    }  # fmt: skip
    assert not known & set(CLOSED)


def test_mf15_each_has_its_modules() -> None:
    assert [m.__name__.rpartition(".")[2] for m in own.NEW] == list(FILES)
    assert len(new_cards.ALL) == len(FILES)
    for module in own.NEW:
        assert module.RULES.items() <= own.RULES.items() and module.SKILLS.items() <= joined.RULES.items()


def test_mf15_every_pair_with_a_new_one_has_a_name_of_its_own() -> None:
    old = [a for a in DATA.affinities.all_named() if a not in FILES]
    names = [n for f in FILES.values() for n in f.mixes.values()]
    pairs = {frozenset((f.id, a)) for f in FILES.values() for a in f.mixes}
    assert pairs == {frozenset(p) for p in combinations([*old, *FILES], 2) if set(p) & set(FILES)}
    assert len(names) == len(set(names)) == len(pairs) == 180


@pytest.mark.parametrize("name", FILES)
def test_mf15_any_one_of_them_can_open_first(name: str, loaded: Callable[..., GameData]) -> None:
    data = loaded(name)
    listed = data.affinities
    assert name in listed.all_named() and listed.later == (name,)
    assert name in (listed.basic if FILES[name].kind == "basic" else listed.rare)
    assert name not in listed.basic_on(affinity_rules=False)
    assert set(affinity_words(data)) == set(listed.all_named()) == {*AFFINITY_WORDS, name}
    assert data.martial_affinities["heavy_cut"][-1] == name
    held = data.condition_of("shaken")
    assert held is not None and name in held.applied_by
    assert data.elements is not None and name in data.elements.affinities["iron"].weak_to
    assert data.backlash is not None and data.backlash.flavour[name]
    assert all(a in light.LEAVES or a in listed.colours or a in ("life", "light") for a in listed.all_named())
    for a in AFFINITY_WORDS:
        both = {mixes.name(data, {a: 20, name: 10}), mixes.name(data, {name: 20, a: 10})}
        assert both == {FILES[name].mixes[a]}


def test_mf15_with_all_open_every_mix_has_a_name_and_the_rite_can_roll_each(
    loaded: Callable[..., GameData],
) -> None:
    data = loaded(*FILES)
    order = data.affinities.all_named()
    assert len(order) == 27 and data.affinities.closed == ()
    pairs = [mixes.name(data, {a: 20, b: 10}) for a, b in combinations(order, 2)]
    assert len(pairs) == len(set(pairs)) == 351 and "" not in pairs
    rules, woke = Rules(data, {}), set()
    for seed in range(150):
        sim = Simulation(GameState(), RngStreams.from_seed(seed), rules, 0)
        create_character(sim, _choices(rite="wild"))
        assert set(sim.state.affinity_values) == set(order) and mixes.of(sim.state, data)
        woke |= set(sim.state.affinities)
    assert woke >= {a for a in FILES if a in data.affinities.basic} and woke & set(data.affinities.rare)


def _made(data: GameData, **changes: Any) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(1), Rules(data, {}), 0)
    create_character(sim, _choices(**changes))
    return sim


def test_mf15_an_open_one_can_be_chosen_first_or_second_but_never_on_the_class_rules(
    loaded: Callable[..., GameData],
) -> None:
    data, before = loaded(*FILES), loaded()
    sim = Simulation(GameState(), RngStreams.from_seed(1), Rules(data, {}), 0)
    named = set(data.affinities.all_named())
    assert set(second_affinity_options(data)) == set(innate_affinity_options(sim, "humans", "affinity")) == named
    assert innate_affinity_options(sim, "humans") == before.affinities.basic
    picks = {"innate_affinity": "time", "second_affinity": "sand"}
    woke = _made(data, **{**HUMAN, **picks}).state.affinities
    assert {"time", "sand"} <= set(woke)


def _in(data: GameData, sim: Simulation) -> Simulation:
    """The character's log replayed by a build in which `data` holds."""
    return Simulation(replay(sim.events), RngStreams.from_seed(2), Rules(data, {}), 1)


def test_mf15_a_save_from_before_keeps_its_affinities_and_can_wake_a_new_one(
    loaded: Callable[..., GameData],
) -> None:
    before = _made(loaded(), people="saltborn")
    sim = _in(loaded(*FILES), before)
    state, data = sim.state, sim.rules.data
    assert state == before.state and "force" not in state.affinity_values
    assert affinity.value_of(state, "force") == 0 and mixes.of(state, data) == mixes.of(before.state, loaded())
    skill = next(s for s in data.skills if s.id == "t_force_hit")
    affinity.grow(sim, skill)  # A clean use, of a skill lent by a Talent: a hidden one grows as any does.
    assert state.affinity_tenths["force"] + 10 * state.affinity_values["force"] == 10
    affinity.rift_floor(sim, "sand")
    assert state.affinity_values["sand"] == data.affinity_rules.rift_floor_points
    affinity.raise_value(sim, "force", 80, "shard")
    assert state.affinity_values["force"] == 9 and "force" not in state.affinities
    affinity.raise_value(sim, "force", 10, "shard")
    assert state.affinities["force"] == 1 and "force" in state.mix and mixes.of(state, data)
    assert replay([*before.events, *sim.events]) == state


def test_mf15_a_shard_raises_one_that_has_no_value_yet(loaded: Callable[..., GameData]) -> None:
    sim = _in(loaded(*FILES), _made(loaded()))
    sim.emit("shard_gained", {"kind": "affinity", "target": "time", "rarity": "common", "fragment": False})
    absorb_shard(sim, len(sim.state.shards) - 1)
    assert sim.state.affinity_values["time"] == sim.rules.data.affinity_rules.shard_points
    assert "time" in sim.state.affinities


@pytest.mark.parametrize(
    ("changes", "why"),
    [
        ({"stat": None}, "force: open, but has no stat"),
        ({"kit": []}, "force: open, but has no kit"),
        ({"colour": None}, "force: open, but has no colour, and `without` does not say why"),
        ({"without": {}}, "force: open, but has no epics, and `without` does not say why"),
        ({"martial": ["no_such"]}, "force: martial names no_such, which the tables lack"),
        ({"applies": ["no_such"]}, "force: applies names no_such"),
        ({"element": {"weak_to": ["void"]}}, "force: element names unknown affinity void"),
        ({"counts": {"tide": {}}}, "counts tide: already in the game"),
        ({"does": []}, "an own effect does one of"),
        ({"place": 2}, "two new affinities have one place"),
        ({"mixes": {}}, "force: no name for its mix with flame"),
        ({"trios": [[["force", "flame", "void"], "Odd Mage"]]}, "force, flame, void are not three affinities"),
        ({"trios": [[["force", "flame", "sand"], "Steam Mage"]]}, "Steam Mage: names two mixes"),
        ({"nonsense": 1}, "nonsense"),
        ({"id": "sand"}, "its id is sand"),
    ],
)
def test_mf15_the_loader_refuses(tmp_path: Path, changes: dict[str, Any], why: str) -> None:
    shutil.copytree(CANON, tmp_path / "data")
    for name in FILES:
        shut(tmp_path / "data", name)
    fill(tmp_path / "data", "force", **changes)
    with pytest.raises(CanonError, match=why):
        load_data(tmp_path / "data")
