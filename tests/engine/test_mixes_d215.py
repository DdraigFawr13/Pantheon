"""MF6.S1: what a character's mix of affinities is called (docs/specs/mix-names.md, D-215)."""

import itertools
import re
from math import comb
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import mixes
from pantheon.engine.affinity import maybe_wake
from pantheon.engine.progression import level_up
from pantheon.engine.state import GameState, apply_event, replay
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.rolls import card
from pantheon.world import new_affinities
from pantheon.world.loader import CanonError, _check_references
from pantheon.world.schemas import Mixes
from pantheon.world.yamlio import read_yaml
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import made

assert WORLD.data is not None and WORLD.data.mixes is not None
DATA, MIXES = WORLD.data, WORLD.data.mixes
ORDER = DATA.affinities.all_named()
CANON = Path(__file__).resolve().parents[2] / "world"
KEPT = {"feats", "jobs", "companions", "hunts", "arcs", "secret", "sealed"}  # Folders kept from the owner.


def _name(*strongest_first: str) -> str:
    return mixes.name(DATA, {a: 90 - n for n, a in enumerate(strongest_first)})


def _listed() -> list[str]:
    pairs = [n for row in MIXES.pairs.values() for n in row.values()]
    return [*pairs, *(n for _, n in MIXES.trios), *(f"{DATA.affinities.label(a)} Mage" for a in ORDER)]


def _waiting() -> list[str]:
    """The names of mixes with an affinity that is not built yet (MF15)."""
    closed = [f for f in new_affinities.read(CANON / "data" / "affinities") if not f.open]
    return [
        n for f in closed for n in (*f.mixes.values(), *(t for _, t in f.trios), f"{f.id.capitalize()} Mage")
    ]


def test_d215_every_single_pair_and_trio_gives_the_listed_name() -> None:
    count = comb(len(ORDER), 2) + len(MIXES.trios) + len(ORDER)
    assert len(MIXES.trios) >= 24 and len(_listed()) == count == len(set(_listed()))
    for a, b in itertools.combinations(ORDER, 2):
        assert _name(a, b) == _name(b, a) == MIXES.pairs[a][b]
    for three, said in MIXES.trios:
        assert {_name(*o) for o in itertools.permutations(three)} == {said}
    assert _name("tide") == "Water Mage" and _name() == ""


def test_d215_every_three_and_four_has_a_name() -> None:
    threes, fours = (list(itertools.combinations(ORDER, n)) for n in (3, 4))
    assert (len(threes), len(fours)) == (comb(len(ORDER), 3), comb(len(ORDER), 4)) and len(threes) >= 969
    trios = {frozenset(t) for t, _ in MIXES.trios}
    for mix in (*threes, *fours):
        words = len(mix) - (3 if frozenset(mix[:3]) in trios else 2)
        assert _name(*mix).count(" of ") == (words > 0) and _name(*mix).count(" and ") == (words == 2)


def test_d215_the_specs_own_examples() -> None:
    assert _name("tide", "mind", "flame") == "Fog Mage of Embers"
    assert _name("tide", "mind", "flame", "light") == "Fog Mage of Embers and Dawn"
    assert _name("light", "tide", "beast", "storm") == "White Whale of Thunder"
    assert (
        _name("light", "tide", "beast", "storm", "iron") == "White Whale of Thunder"
    )  # The fifth is silent.
    # The three strongest decide a trio: the same four, with Storm third, are no White Whale.
    assert _name("light", "tide", "storm", "beast") == "Pearl Mage of Thunder and Fangs"
    # A tie goes to the earlier affinity in `affinities.yaml`, however the values are stored.
    assert mixes.name(DATA, {"mind": 20, "flame": 20, "tide": 20}) == "Steam Mage of Dreams"


def test_d215_no_name_is_taken_elsewhere_in_the_game() -> None:
    """A match in a folder kept from the owner fails without naming the file."""

    def plain(text: str) -> str:
        return re.sub("[^a-z]", "", text.lower())

    def named(node: Any) -> list[str]:
        if isinstance(node, list):
            return [n for v in node for n in named(v)]
        if not isinstance(node, dict):
            return []
        own = [node[k] for k in ("name", "title") if isinstance(node.get(k), str)]
        return own + [n for v in node.values() for n in named(v)]

    names = [*_listed(), *_waiting()]
    listed = {plain(n): n for n in names}
    assert all(len(n.split()) <= 3 for n in names)
    clashes = []
    for path in sorted(CANON.rglob("*.yaml")):
        where = "a hidden file" if KEPT & set(path.parts) else path.name
        loaded = read_yaml(path.read_text(encoding="utf-8"))
        clashes += [f"{listed[plain(n)]}: {where}" for n in named(loaded) if plain(n) in listed]
    anyone = re.compile(rf"\b(?:{'|'.join(map(re.escape, names))})s?\b")
    for path in sorted(CANON.rglob("*.md")):
        where = "a hidden file" if KEPT & set(path.parts) else path.name
        clashes += [f"{m}: {where}" for m in anyone.findall(path.read_text(encoding="utf-8"))]
    assert clashes == []


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda m: m["pairs"]["flame"].pop("frost"), "flame and frost have no name"),
        (lambda m: m["pairs"]["frost"].update(flame="Odd Mage"), "frost and flame are not two affinities"),
        (lambda m: m["pairs"]["flame"].update(frost="Steam Mage"), "Steam Mage names two mixes"),
        (lambda m: m["pairs"]["flame"].update(frost="Water Mage"), "Water Mage names two mixes"),
        (lambda m: m["adds"].pop("song"), "song has no word"),
        (lambda m: m["trios"].append([["flame", "frost", "void"], "Odd Mage"]), "not three affinities"),
        (lambda m: m["trios"].append([["tide", "beast", "light"], "Odd Mage"]), "named twice"),
    ],
)
def test_d215_the_loader_refuses_a_broken_list(change: Any, problem: str) -> None:
    raw = read_yaml((CANON / "data" / "mixes.yaml").read_text(encoding="utf-8"))
    change(raw)
    broken = DATA.model_copy(update={"mixes": Mixes.model_validate(raw)})
    with pytest.raises(CanonError, match=problem):
        _check_references(broken, CANON / "data")


def _with(values: dict[str, int], level: int = 1) -> Simulation:
    """A character on the affinity rules, awake in exactly these."""
    sim = made()
    state = sim.state
    state.level = level
    state.affinities = dict.fromkeys(values, 1)
    state.affinity_values = dict.fromkeys(state.affinity_values, 1) | values
    state.mix = dict(values)
    sim.events.clear()
    return sim


def _raise(sim: Simulation, name: str, value: int) -> None:
    payload = {
        "affinity": name,
        "value": value,
        "tenths": 0,
        "rank": 1,
        "day": 1,
        "grown": 0,
        "reason": "use",
    }
    sim.emit("affinity_value_changed", payload)


def _said(sim: Simulation) -> list[str]:
    return [line for line in ledger_lines(sim.events, DATA) if "You are now" in line]


def test_d215_the_rite_names_the_character_and_no_line_says_so() -> None:
    sim = made()
    assert sim.state.mix == sim.state.awake_values and mixes.of(sim.state, DATA)
    assert _said(sim) == []
    shown = card(sim.state, DATA, begun=False)
    assert shown is not None and shown["mix"] == mixes.of(sim.state, DATA)


def test_d215_values_that_cross_change_the_name_only_at_a_new_tier() -> None:
    sim = _with({"tide": 30, "mind": 20, "flame": 10}, level=9)
    _raise(sim, "flame", 40)
    sim.state.xp = 10**6
    level_up(sim)
    assert sim.state.level == 10 and mixes.of(sim.state, DATA) == "Fog Mage of Embers" and _said(sim) == []
    level_up(sim)
    assert sim.state.tier == 2 and mixes.of(sim.state, DATA) == "Steam Mage of Dreams"
    assert _said(sim) == ["[bold]You are now a Steam Mage of Dreams.[/bold]"]


def test_d215_a_new_affinity_changes_the_name_with_one_line() -> None:
    sim = _with({"tide": 30, "light": 20})
    sim.state.affinity_values["beast"] = DATA.affinity_rules.awake_at
    maybe_wake(sim, "use")
    assert mixes.of(sim.state, DATA) == "White Whale"
    assert _said(sim) == ["[bold]You are now a White Whale.[/bold]"]


def test_d215_a_tier_that_also_wakes_an_affinity_says_only_the_last_name() -> None:
    sim = _with({"tide": 30, "mind": 20, "flame": 10}, level=10)
    _raise(sim, "flame", 40)
    sim.state.affinity_values["frost"] = DATA.affinity_rules.awake_at
    sim.state.xp = 10**6
    level_up(sim)
    assert "frost" in sim.state.affinities
    assert _said(sim) == [f"[bold]You are now a {mixes.of(sim.state, DATA)}.[/bold]"]
    assert sum("mix" in p for t, p in sim.events if t in ("level_up", "affinity_woke")) == 2


def test_d215_a_name_that_starts_with_a_vowel_reads_right() -> None:
    assert ledger_lines([("level_up", {"level": 11, "gains": {}, "mix": "Ice Sailor"})], DATA)[-1] == (
        "[bold]You are now an Ice Sailor.[/bold]"
    )


def test_d215_an_older_log_names_its_character_when_replayed() -> None:
    """Its events carry no `mix`; the name comes from the ones it has."""
    sim = made()
    assert all("mix" not in p for t, p in sim.events if t == "affinity_woke")
    again = replay(sim.events)
    assert again.mix == sim.state.mix and mixes.of(again, DATA) == mixes.of(sim.state, DATA)


def test_d215_class_rules_have_no_mix_name() -> None:
    sim = made(ruleset="classes")
    state = sim.state
    apply_event(state, "level_up", {"level": 11, "xp_spent": 0, "free_points": 0, "gains": {}})
    assert state.mix == {} and mixes.of(state, DATA) == "" and "mix_name" not in state_view(state, DATA)
    shown = card(state, DATA, begun=False)
    assert shown is not None and shown["mix"] == ""


def test_d215_the_narrators_sheet_carries_it() -> None:
    sim = _with({"tide": 30, "light": 20, "beast": 10})
    assert state_view(sim.state, DATA)["mix_name"] == "White Whale"
    prompt = (CANON.parent / "prompts" / "narrator.md").read_text(encoding="utf-8")
    assert "`mix_name`" in prompt


def test_d215_a_past_character_is_called_by_their_mix() -> None:
    from pantheon.engine import past  # Here: imported before `tools`, it meets an import cycle.

    sim = _with({"tide": 30, "light": 20, "beast": 10})
    who = past.record(sim.state, DATA, ended="retired")
    assert " White Whale, Level 1" in past.summary(who, DATA)
    older = who.model_copy(update={"mix": {}})  # A game begun before MF6 holds a record without it.
    assert " adventurer, Level 1" in past.summary(older, DATA)


def test_d215_a_state_without_the_mix_is_an_older_builds() -> None:
    assert "mix" in GameState.model_fields  # `Database.load_state` then replays every event (D-196).
