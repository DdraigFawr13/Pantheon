"""The affinity play types hold in the real engine (docs/specs/play-types.md, balance; D-180).

The tests marked `kit_fights` play whole fights. They have a run of their own (MF16.S16, D-251), `uv run
pytest -n auto -m kit_fights`: `kit-fights.yml` starts it when fight rules or skills change."""

from __future__ import annotations

import importlib
import sys
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from tests.world.test_data import ADAPTED, PROMISED

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
pytestmark = pytest.mark.usefixtures("uncounted")  # Held by their results, not by the lines they run.
ONE_MORE = ADAPTED | PROMISED  # Each has a kit that is another kit and this skill.
SEEDS = 20  # The full report uses 200 (docs/playtests/kits-*.md).
# In 20 fights two good kits can tie, and 100 fall on either side of a line the kit is close to: so few answer
# by luck there (D-259).
CLOSE, LINE = 100, 400


@cache
def _loaded() -> dict[str, Any]:
    """The two scripts, loaded once, so that the kits share the characters they start from (D-241)."""
    names = ("balance_sim", "balance_kits")
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(SCRIPTS))
        for name in names:  # Another test may have loaded the first by its path.
            patch.delitem(sys.modules, name, raising=False)
        return {name: importlib.import_module(name) for name in names}


@pytest.fixture
def kits(monkeypatch: pytest.MonkeyPatch) -> Any:
    found = _loaded()
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name, module in found.items():
        monkeypatch.setitem(sys.modules, name, module)
    return found["balance_kits"]


@pytest.mark.kit_fights
def test_frost_kits_hold(kits: Any) -> None:
    rules = kits.bench.load_rules()
    plays = [k for k in kits.KITS if k.affinity == "frost" and not (k.path or k.apart)]
    rows = {k.name: kits.measure(rules, k, SEEDS) for k in plays}
    assert set(rows) == {
        "Frost today", "Icebreaker", "Icicle Rack", "Long Freeze", "Cold Shell", "Cold Shell, Common",
        "Rink-maker", "Rink-maker, Common",
    }  # fmt: skip
    frost = [k for k in kits.KITS if k.name in rows]
    wrong = {k.name: kits.problems(k, rows[k.name], rows["Frost today"]) for k in frost}
    assert wrong["Icebreaker"] == wrong["Long Freeze"] == wrong["Rink-maker"] == [], rows
    # The Icicle Rack's one lead over today is about 2 points against an elite (1,000 seeds), too small for 20
    # seeds to show, so only its wins are held here; the 200-seed report holds the rest.
    assert [w for w in wrong["Icicle Rack"] if w.startswith("wins")] == [], rows


@pytest.mark.kit_fights
@pytest.mark.parametrize(("affinity", "size"), [("tide", 8), ("spirit", 7)])
def test_water_and_spirit_kits_hold(kits: Any, affinity: str, size: int) -> None:
    rules = kits.bench.load_rules()
    mine = [k for k in kits.KITS if k.affinity == affinity and not k.aside and not k.path]
    rows = {k.name: kits.measure(rules, k, SEEDS) for k in mine}
    (today,) = (rows[k.name] for k in mine if k.today)
    assert len(mine) == size
    wrong = {k.name: kits.problems(k, rows[k.name], today) for k in mine}
    assert {name: w for name, w in wrong.items() if w} == {}, rows


# One kit for each affinity of MP2 (D-198): the fewest elite wins in the 200-seed report among those that also
# hold at seeds 1 to 20. Wind's is from MF16.S6b: Shove leaves a foe down as long as Herder, Common's Slam to
# the Ground does, so that kit no longer beats today. Life's is from MF16.S8b, for its changed Hearthward.
# Iron's is from MF16.S7b: Magnet Pull puts no foe on the ground any more, so its kit beats today in nothing.
# Death's is from MF18.S1: with dearer skills Reaper, Common beats today at 200 seeds but not at 20.
PUSHED = {
    "shadow": "Terror, Common",
    "wind": "Arrow-turner, Common",
    "storm": "First Strike, Common",
    "stone": "Statue-maker",
    "iron": "Arms-breaker",
    "growth": "Seed-sower, Common",
    "beast": "Many-shapes",
    "light": "Judge, Common",
    "life": "Field Healer",
    "death": "Witherer, Common",
    "flame": "Smelter, Common",
    "mind": "Illusionist, Common",
    "song": "Lullabist, Common",
    "binding": "Jinx-layer, Common",
    "space": "Exiler",
    "blood": "Blood-payer",
}


@pytest.mark.kit_fights
@pytest.mark.parametrize("affinity", sorted(PUSHED))  # One test each, so `-n auto` can share them out.
def test_one_kit_for_each_affinity(kits: Any, affinity: str) -> None:
    (kit,) = (k for k in kits.KITS if k.name == PUSHED[affinity])
    (today,) = (k for k in kits.KITS if k.affinity == affinity and k.today)
    assert kit.affinity == affinity
    rules = kits.bench.load_rules()
    row, before = (kits.measure(rules, k, CLOSE) for k in (kit, today))
    assert kits.problems(kit, row, before) == [], row


def test_a_step_is_played_as_the_move_its_form_makes(kits: Any) -> None:
    from kit_base import step  # Beside the script.

    rules = kits.bench.load_rules()
    sim = kits.build(rules, kits.KITS[0], 1)
    for form, move in (("move", "flee"), ("ward", "guard"), ("guard", "guard")):
        skill = next(s.id for s in rules.data.skills if s.form == form)
        assert step(sim, "agility", skill) == {"move": move, "stat": "agility", "skill": skill}


def test_a_weak_kit_is_named(kits: Any) -> None:
    rack = next(k for k in kits.KITS if k.name == "Icicle Rack")
    row = dict.fromkeys((*kits.COLUMNS, kits.PAIR.id), 0.5)
    assert kits.problems(rack, row, row) == [
        "wins 50% of standard, under 75%",
        "wins 50% of minions, under 75%",
        "wins 50% of elite, under 75%",
        "beats its affinity's today row in nothing",
    ]
    better = {**row, "standard": 0.75, "minions": 0.75, "elite": 0.76}
    assert kits.problems(rack, better, {**better, "elite": 0.75}) == []


@pytest.mark.kit_fights
@pytest.mark.parametrize("name", ["Raiser", "Raiser, Common"])
def test_a_kit_that_needs_a_fallen_foe_is_held_in_a_crowd(
    kits: Any, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """MP2.S11 (D-198): against four minions a raised corpse shows what it does; alone it never rises. At
    Level 1: from Level 2 on, plain Death wins every one of these 20 since MF16.S8b."""
    monkeypatch.setattr(kits.build, "__defaults__", (1,))
    (kit,) = (k for k in kits.KITS if k.name == name)
    (today,) = (k for k in kits.KITS if k.affinity == "death" and k.today)
    rules = kits.bench.load_rules()
    row, before = (kits.measure(rules, k, SEEDS) for k in (kit, today))
    assert row["crowd"] > before["crowd"] and kits.problems(kit, row, before) == [], (row, before)
    level = {**dict.fromkeys(kits.COLUMNS, 0.9), "crowd": 0.9, kits.PAIR.id: 0.5}
    assert kits.problems(kit, level, level) == ["beats its affinity's today row in nothing"]
    assert kits.problems(kit, {**level, "crowd": 0.91}, level) == []


# MP3's paths (docs/specs/affinity-own.md, Strength; D-199) --------------------------------------------------

OWN = (
    "Hidden", "Your shadow", "Hidden, with a shadow", "On the wind", "On the wind, at speed",
    "Charge", "Thunder", "Charge and thunder", "Charge with a rod", "Thunder with a rod",
    "Deep cold", "Kept on ice", "Deep cold, on ice",
    "A seed that doubles", "A vine that feeds", "A seed and a vine", "A moving tide",
    "A moving tide, Common", "A moving tide, at Low Water",
    "A fire you feed", "A fire you feed, Common", "Embers", "A fire and embers",
    "Metal you forge", "A magnet", "A magnet, alone", "Metal and a magnet",
    "Rooted", "Frenzy", "Hunger", "Frenzy and hunger", "Hunger with a wolf",
    "A heartbeat", "Life that spills over", "A heartbeat, spilling over",
    "What the light shows", "Coloured light", "Light, shown and coloured",
    "A thought", "A step ahead", "A thought, a step ahead",
    "Last breaths", "The hour", "Last breaths and the hour", "Last breaths with a corpse",
    "A debt", "On the edge", "A debt, on the edge",
    "A knot that tightens", "An oath: one foe", "An oath: never guard", "An oath: no mana",
    "A knot and an oath", "Verses that differ", "A note you hold", "Verses and a held note",
    "Spirits that ask", "Out of your body", "Spirits, out of your body",
    "Portals", "Near and far", "Portals, near and far",
    "Doses that add up", "The poison in you",
)  # fmt: skip


@pytest.mark.kit_fights
@pytest.mark.parametrize("name", OWN)
def test_a_paths_kit_wins_enough(kits: Any, name: str) -> None:
    """At 20 seeds only the floor can be held; the 200-seed report holds the whole band."""
    (kit,) = (k for k in kits.KITS if k.name == name)
    assert kit.path
    row = kits.measure(kits.bench.load_rules(), kit, SEEDS)
    assert [f for f in kits.FIGHTS if row[f] < kits.bench.FLOOR] == [], row


def test_a_path_out_of_its_band_is_named(kits: Any) -> None:
    kit = next(k for k in kits.KITS if k.name == "Hidden")
    today = {"offense": 0.7, "defense": 9.0, "control": 0.1, "sustain": 0.3,
             "standard": 1.0, "minions": 1.0, "elite": 0.8, "elites2": 0.4}  # fmt: skip
    better = {**today, "standard": 1.0, "offense": 0.75, "elite": 0.84}
    assert kits.problems(kit, better, today) == []  # Within 5 points of today.
    far = {**better, "elite": 0.9}
    assert kits.problems(kit, far, today) == [
        "wins 90.0% of elite, far from today's, and leads by a tenth in nothing"
    ]
    assert kits.problems(kit, {**far, "offense": 0.77}, today) == []
    assert kits.problems(kit, {**far, "offense": 0.8, "elite": 1.0}, today) == []  # No line of its own.
    assert kits.problems(kit, {**better, "control": 0.6}, today) == [
        "control 0.60, over twice the class bar of 0.22, which today is not"
    ]
    assert kits.problems(kit, {**better, "control": 0.6}, {**today, "control": 0.55}) == []
    named = replace(kit, point=("control",))
    assert kits.problems(named, {**better, "control": 0.6}, today) == []


def test_every_hand_is_held_to_the_line_against_two_elites(kits: Any) -> None:
    """MF16.S17 (D-251): at most 85 %: a path's kit, a plain one, today's, or one to compare."""
    row = {**dict.fromkeys(kits.COLUMNS, 0.9), "elite": 1.0, kits.PAIR.id: 0.86}
    before = {**row, "offense": 0.5, kits.PAIR.id: 0.99}  # What it is read against does not lift the line.
    said = "wins 86.0% of 2 elites, over 85%"
    for name in ("Hidden", "Icebreaker", "Frost today", "Wolf with Thick Hide"):
        (kit,) = (k for k in kits.KITS if k.name == name)
        assert said in kits.problems(kit, row, before), name
        assert said not in kits.problems(kit, {**row, kits.PAIR.id: 0.85}, before), name
    apart = next(k for k in kits.KITS if k.apart)  # Nobody can play it so.
    assert kits.problems(apart, row, before) == []


# One for each skill or pair MF16.S17 turned down that a kit holds (none holds Set Your Feet), then S19's.
CUT = ("Champion", "Furnace", "Wolf with Thick Hide", "Thunder with a rod", "Living Torch",
       "Iron Mountain", "Everywhere at Once", "Golem-maker")  # fmt: skip


@pytest.mark.kit_fights
@pytest.mark.parametrize("name", CUT)
def test_what_was_turned_down_stays_under_the_line(kits: Any, name: str) -> None:
    (kit,) = (k for k in kits.KITS if k.name == name)
    won = kits.pair_wins(kits.bench.load_rules(), kit, LINE)
    assert won <= kits.MOST_PAIR, won


@pytest.fixture
def gear(kits: Any) -> Any:
    return importlib.import_module("balance_gear")  # It plays the kits loaded above.


def test_level_1_opens_no_work_on_gear_so_the_line_holds_there(kits: Any, gear: Any) -> None:
    """The strongest kits stand at the line at Level 1 with no gear work at all (D-309, MF21.S3)."""
    rules, kit = kits.bench.load_rules(), kits.KITS[0]
    assert gear.opened(rules, kit, 1) == gear.Finish()
    assert gear.opened(rules, kit, 4) == gear.Finish(stars=2)
    assert gear.opened(rules, kit, 12) == gear.Finish(stars=5, rune=kit.stat)


def test_the_double_cast_is_cast_in_its_script(kits: Any) -> None:
    """Else the script would compare a kit with itself (2F12: a script comes with a test)."""
    double = importlib.import_module("balance_double_cast")
    rules, kit = kits.bench.load_rules(), next(k for k in kits.KITS if k.name == "Living Torch")
    sim = kits.build(rules, kit, 1, 1)
    sim.emit("talent_offered", {"options": [double.TALENT], "draw": double.talent_draw.DRAW})
    double.talents.choose_talent(sim, double.TALENT)
    kits.bench.fight_once(sim, kits.PAIR, kit.stat, double._casting(kit, set()))
    assert [p for t, p in sim.events if t == "unique_changed" and "formula" in str(p)]
    assert 0 <= double.wins(rules, kit, 1, 1, True) <= 1


@pytest.mark.kit_fights
@pytest.mark.parametrize("level", [4, 6, 12])
def test_worked_gear_leads_plain_gear_by_little(kits: Any, gear: Any, level: int) -> None:
    """D-309 (MF21.S3): on ChatGPT's numbers the lead at Level 12 was 24 points of 100."""
    rules = kits.bench.load_rules()
    chosen = kits.KITS[::45]
    plain, worked = (
        sum(gear.wins(rules, k, level, work(k), 40) for k in chosen) / len(chosen)
        for work in (lambda k: gear.Finish(), lambda k: gear.opened(rules, k, level))
    )
    assert 0 < worked - plain <= gear.LEAD + 0.05, (plain, worked)  # 13 kits by 40 fights: 3 points of luck.


def test_two_paths_together_may_not_lose_to_the_same_two_apart(kits: Any) -> None:
    row = {"standard": 1.0, "minions": 0.95, "elite": 0.9}
    assert kits.met_worse(row, {**row, "elite": 0.92}) == []
    assert kits.met_worse(row, {**row, "elite": 0.93}) == [
        "wins 90.0% of elite, and 93.0% with the paths apart"
    ]


def test_a_kit_played_apart_never_meets_and_leaves_the_rule_as_it_was(kits: Any) -> None:
    from pantheon.engine.own import wind

    (kit,) = (k for k in kits.KITS if k.apart and k.affinity == "wind")
    kept = wind.met
    with kits._apart(kit):
        assert wind.met is not kept and not wind.met(None, None, "wind")
    assert wind.met is kept


def test_a_kit_is_held_against_one_that_plays_no_path(kits: Any) -> None:
    """A path beside a rod is read against the rod alone, and one beside a wolf against the wolf:
    each is out of the band without any path. Blood's stand beside
    Bleeding Cuts, which wins more than today's attack."""
    named = {k.name: k for k in kits.KITS}
    path_skills = {s for t in kits.bench.load_rules().data.own_things for s in t.skills}
    joined = {s.id for s in kits.bench.load_rules().data.skills if s.joins is not None}
    one_more = {k.name for k in kits.KITS if k.without and ONE_MORE & set(k.skills)}  # Held below.
    beside = [k for k in kits.KITS if k.against and not joined & set(k.skills) and k.name not in one_more]
    assert [k.name for k in beside] == [
        "Charge with a rod", "Thunder with a rod",
        "Frenzy with a wolf", "Hunger with a wolf", "Hunger with a wolf, 3 meals",
        "A debt", "On the edge", "A debt, on the edge", "Smoke Burst",
    ]  # fmt: skip
    for kit in beside:
        base = named[kit.against]
        assert base.aside and not path_skills & set(base.skills) and set(base.skills) < set(kit.skills)


def test_a_joined_skills_kit_is_held_against_the_same_kit_without_it(kits: Any) -> None:
    """MP3.S11: each joined skill has its own, and what it is read against differs by that skill alone."""
    named = {k.name: k for k in kits.KITS}
    joined = {s.id for s in kits.bench.load_rules().data.skills if s.joins is not None}
    seen = []
    for kit in kits.KITS:
        if mine := joined & set(kit.skills):
            base = named[kit.without or kit.against]
            assert set(kit.skills) - set(base.skills) == mine and set(base.skills) < set(kit.skills)
            assert kit.path and (kit.stat, kit.affinity) == (base.stat, base.affinity)
            seen += mine
    assert sorted(seen) == sorted(joined)


def test_an_adapted_skills_kit_is_held_against_the_same_kit_without_it(kits: Any) -> None:
    """MF7 (D-216): what it is read against differs by that skill alone, and has the same stat."""
    named = {k.name: k for k in kits.KITS}
    held = [k for k in kits.KITS if k.without and ONE_MORE & set(k.skills)]
    assert held
    for kit in held:
        base = named[kit.without or kit.against]
        assert (
            set(kit.skills) - set(base.skills) == ONE_MORE & set(kit.skills)
            and len(ONE_MORE & set(kit.skills)) == 1
        )
        assert set(base.skills) < set(kit.skills) and (kit.stat, kit.affinity) == (base.stat, base.affinity)
