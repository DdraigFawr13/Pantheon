"""The skill lab finds what it is there to find (docs/skill-testing.md, D-255): each fault here is planted."""

from __future__ import annotations

import importlib
import sys
from functools import cache
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
NAMES = ("balance_sim", "balance_kits", "skill_lab")
pytestmark = pytest.mark.usefixtures("uncounted")  # Held by their results, not by the lines they run.

DRAFT = """
effects:
  - {id: own_mf7_try, affinity: frost, name: Try, kind: own, params: {does: rule, says: "more"}, grows: {}}
changes:
  - {id: rime_dart, to: {effects: [own_mf7_try]}}
rules: rules.py
"""
CODE = """
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import lose

class Try(Joined):
    def __RULE__

RULES = {"rime_dart": Try()}
"""


@cache
def _loaded() -> dict[str, Any]:
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(SCRIPTS))
        for name in NAMES:  # Another test may have loaded one by its path.
            patch.delitem(sys.modules, name, raising=False)
        return {name: importlib.import_module(name) for name in NAMES}


@pytest.fixture
def lab(monkeypatch: pytest.MonkeyPatch) -> Any:
    found = _loaded()
    monkeypatch.syspath_prepend(str(SCRIPTS))
    monkeypatch.setattr(found["skill_lab"].choice, "FIGHTS_SEEN", 3)  # 40 in real use.
    for name, module in found.items():
        monkeypatch.setitem(sys.modules, name, module)
    return found["skill_lab"]


@pytest.fixture
def rules(lab: Any) -> Any:
    return lab.bench.load_rules()


def _drafted(lab: Any, folder: Path, rules: Any, rule: str) -> Any:
    (folder / "rules.py").write_text(CODE.replace("__RULE__", rule), encoding="utf-8")
    (folder / "draft.yaml").write_text(DRAFT, encoding="utf-8")
    return lab.draft.load(folder / "draft.yaml", rules)


def _checked(lab: Any, rules: Any, skill: str, each: int = 1) -> Any:
    hand = lab.hand_of(rules.data, skill)
    plan = lab.plans.start_plan(rules, hand)
    return lab.checks.check(rules, hand, plan, skill, lab.choice.moments(rules, hand, plan, skill, each))


@pytest.mark.parametrize(
    ("rule", "fault"),
    [
        ("hit(self, sim, row, blow): return []", "never changed anything"),
        ("hit(self, sim, row, blow): raise RuntimeError('planted')", "it crashed: RuntimeError (planted)"),
        ("hit(self, sim, row, blow): return ['It has cold_snap now.']", "the summary holds an id: cold_snap"),
        ("hit(self, sim, row, blow): return ['It lasts 1 turns.']", "holds a wrong plural: 1 turns"),
        ("hit(self, sim, row, blow): sim.state.xp += 1; return []", "do not replay to the same state"),
        ("refusal(self, state, data, row, skill): state.xp += 1; return 'no'", "a refusal left a trace"),
        ("refusal(self, state, data, row, skill): return 'never'", "too few to judge: never"),
    ],
)
def test_a_planted_fault_is_found(lab: Any, rules: Any, tmp_path: Path, rule: str, fault: str) -> None:
    planted = _drafted(lab, tmp_path, rules, rule)
    with planted.running():
        checked = _checked(lab, planted.rules, "rime_dart")
    hand = lab.hand_of(planted.rules.data, "rime_dart")
    found = lab.look_at(lab.Result("rime_dart", "Icicle", False, hand, "", [], checked))
    assert any(fault in line for line in found), found


@pytest.mark.parametrize("kind", ["Joined", "Path"])
def test_a_working_rule_has_no_fault_and_runs_for_the_draft_alone(
    lab: Any, rules: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    as_kind = CODE.replace("Joined", "Path").replace("own.joined import", "own.parts import")
    monkeypatch.setitem(globals(), "CODE", CODE if kind == "Joined" else as_kind)
    hook = "hit" if kind == "Joined" else "after_hit"  # A path's hook, called for every skill.
    code = f"{hook}(self, sim, row, blow): lose(sim, blow.foe, 1, row.name); return []"
    planted = _drafted(lab, tmp_path, rules, code)
    table = lab.draft.joined.RULES
    before = dict(table)
    with planted.running():
        assert "rime_dart" in table
        checked = _checked(lab, planted.rules, "rime_dart")
    assert table == before
    assert (checked.faults, checked.idle) == ({}, [])
    assert checked.uses >= lab.checks.FEW
    assert planted.skills == ("rime_dart",)
    assert planted.replaced == {"rime_dart"}
    assert lab.skill_of(rules.data, "rime_dart").effects != ("own_mf7_try",)


def test_a_draft_adds_rows_and_names_its_own_hand(lab: Any, rules: Any, tmp_path: Path) -> None:
    file = tmp_path / "draft.yaml"
    file.write_text(
        "skills: [{id: lab_push, name: Push, affinity: force, rarity: common, form: strike, pool: mana, "
        "cost: 5, fx: Hit}]\nwith: {lab_push: [rimecoat]}\n",
        encoding="utf-8",
    )
    drafted = lab.draft.load(file, rules)
    assert (drafted.skills, drafted.replaced) == (("lab_push",), frozenset())
    assert lab.hand_of(drafted.rules.data, "lab_push", drafted.hands).skills == ("rimecoat", "lab_push")
    file.write_text("skils: []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="skils"):
        lab.draft.load(file, rules)


def test_every_draft_of_the_reworked_skills_loads(lab: Any, rules: Any) -> None:
    """Each build of MF16 starts from its draft, so a key the lab doesn't know is found before that."""
    drafts = sorted((SCRIPTS.parent / "docs/specs/varied-skills").glob("s*.yaml"))
    assert drafts
    for file in drafts:
        assert lab.draft.load(file, rules).skills, file.name


def test_an_effect_with_no_words_is_named_and_still_tested(lab: Any, rules: Any, tmp_path: Path) -> None:
    code = "hit(self, sim, row, blow): lose(sim, blow.foe, 1, row.name); return []"
    _drafted(lab, tmp_path, rules, code)
    file = tmp_path / "draft.yaml"
    file.write_text(DRAFT.replace(', says: "more"', ""), encoding="utf-8")
    planted = lab.draft.load(file, rules)
    assert planted.wordless == ("own_mf7_try",)
    with planted.running():
        assert _checked(lab, planted.rules, "rime_dart").faults == {}


def test_the_same_skill_with_other_numbers_is_a_copy(lab: Any, rules: Any) -> None:
    skill = lab.skill_of(rules.data, "rime_dart")
    twin = skill.model_copy(update={"id": "lab_twin", "name": "Twin", "cost": skill.cost + 3})
    data = rules.data.model_copy(update={"skills": (*rules.data.skills, twin)})
    assert "Twin" in [s.name for s in lab.same.copies_of(data, skill)]
    assert "Twin" not in [s.name for s in lab.same.copies_of(data, lab.skill_of(data, "rimecoat"))]


def test_changed_sees_a_new_number_and_not_a_new_word(lab: Any, rules: Any) -> None:
    def with_row(**update: Any) -> Any:
        rows = [s.model_copy(update=update) if s.id == "rime_dart" else s for s in rules.data.skills]
        return rules.data.model_copy(update={"skills": tuple(rows)})

    cost = lab.skill_of(rules.data, "rime_dart").cost
    assert lab.changed(with_row(fx="other words"), rules.data) == ([], set())
    assert lab.changed(with_row(cost=cost + 1), rules.data) == (["rime_dart"], {"rime_dart"})


@pytest.mark.parametrize(
    ("better", "adds", "wins", "said"),
    [
        (0, 0.0, 0.8, "not worth a turn"),
        (0, 0.3, 0.8, None),  # Seldom surely best, and still the fights go better with it.
        (7, 0.3, 0.8, "one button"),
        (3, 0.3, 0.86, "strong"),
        (3, 0.3, 0.85, None),
    ],
)
def test_what_the_numbers_point_at(lab: Any, better: int, adds: float, wins: float, said: str | None) -> None:
    result = lab.Result("x", "X", False, lab.Hand(("x",), "intellect", 1), "", [])
    result.found = lab.choice.Found(allowed=10, better=better)
    result.adds, result.error = adds, 0.02
    result.with_it, result.without = {"1 elite": 1.0, "2 elites": wins}, {"1 elite": 0.8, "2 elites": 0.7}
    found = lab.look_at(result)
    assert found == [] if said is None else [f for f in found if f.startswith(said)] == found != []


def test_a_study_repeats_and_knows_a_strong_move_from_a_wasted_one(lab: Any, rules: Any) -> None:
    """A Bolt that does four hits is the best move, and one that does nothing at all never is."""
    hand = lab.hand_of(rules.data, "rime_dart")
    plan = lab.plans.start_plan(rules, hand)
    seen = lab.choice.moments(rules, hand, plan, "rime_dart", 1)
    first, again = (lab.choice.study(hand, plan, "rime_dart", 1, seen) for _ in range(2))
    assert first == again
    assert first.allowed == len(lab.choice.FIGHTS)
    waste = lab.choice.study(hand, plan, "rimecoat", 1, seen)
    assert waste.better < waste.allowed


def test_part_of_the_kit_report_reads_every_row_its_verdicts_need(lab: Any) -> None:
    kits = _loaded()["balance_kits"]
    assert kits.chosen([]) == list(kits.KITS)
    for affinity in {k.affinity for k in kits.KITS}:
        asked = kits.chosen([affinity])
        played = kits._with_those_held_against(asked)
        names = {k.name for k in played}
        for kit in asked:
            assert {n for n in (kit.name, kit.against, kit.without) if n} <= names
            assert any(k.today and k.affinity == kit.affinity for k in played)
            assert [k for k in kits.KITS if k.apart == kit.name] == [k for k in played if k.apart == kit.name]
    with pytest.raises(SystemExit, match="no_such_thing"):
        kits.chosen(["no_such_thing"])


def test_part_of_the_kit_report_says_so_and_agrees_with_its_rows(lab: Any, rules: Any) -> None:
    kits = _loaded()["balance_kits"]
    text = kits.report(rules, 2, "2026-12-26", only=["Icebreaker"])
    row = kits.measure(rules, kits.chosen(["Icebreaker"])[0], 2)
    lines = [line for line in text.splitlines() if line.startswith("| ") and "Kit |" not in line]
    assert len(lines) == 1
    assert f"| {row['offense']:.2f} | {row['defense']:.1f} |" in lines[0]
    assert f"Only 1 of {len(kits.KITS)} kits: Icebreaker." in text


def test_a_hand_is_given_what_a_refusal_asks_for(lab: Any, rules: Any) -> None:
    hand = lab.Hand(("rimecoat", "rime_dart"), "intellect", 1)
    helped = lab.with_help(rules.data, hand, "rime_dart", "it works only on a bleeding foe")
    assert set(hand.skills) < set(helped.skills)
    assert lab.with_help(rules.data, hand, "rime_dart", "you have not enough mana") == hand


def test_the_game_before_a_change_has_neither_its_rule_nor_its_card(lab: Any, rules: Any) -> None:
    """A card written for a rule finds no numbers in older data, and made its old row crash (D-251 S9b)."""
    from pantheon.engine.own import joined
    from pantheon.ui.cli import skill_cards

    effects = tuple(e for e in rules.data.effects if e.id != "own_mf7_dread_word")
    older = rules.data.model_copy(update={"effects": effects})
    with lab._without_later_rules(older):
        assert "dread_word" not in joined.RULES and "dread_word" not in skill_cards.whole_cards()
        assert "foreseen_blow" in joined.RULES
    assert "dread_word" in joined.RULES and "dread_word" in skill_cards.whole_cards()


def test_all_playable_forms_get_a_combat_check(lab: Any) -> None:
    from lab.play import MOVE_OF

    assert set(lab.FIGHT_FORMS) == set(MOVE_OF)


@pytest.mark.parametrize(
    "name",
    [
        "slip_the_knot",
        "x_arcanist_counterspell",
        "take_its_shape",
        "call_them_back",
        "mana_to_health",
        "mending_tide",
    ],
)
def test_prerequisites_are_replayed_separately(lab: Any, rules: Any, name: str) -> None:
    hand = lab.hand_of(rules.data, name)
    checked = lab.checks.check(rules, hand, lab.plans.start_plan(rules, hand), name, [])
    assert checked.prepared == checked.cases == 10
    assert checked.uses == 0 and not checked.refused and not checked.faults
    if name in ("call_them_back", "mana_to_health"):
        assert checked.companion_effects
    if name == "mana_to_health":
        skill = lab.skill_of(rules.data, name)
        assert lab.same.kind_of(rules.data, skill, 0) != lab.same.PLAIN


def test_ghost_form_selects_both_fields(lab: Any, rules: Any) -> None:
    checked = _checked(lab, rules, "thin")
    assert checked.uses >= lab.checks.FEW and not checked.faults


def test_story_effects_require_a_separate_review(lab: Any, rules: Any) -> None:
    checked = _checked(lab, rules, "pinned_in_light")
    assert "light_reveal" in checked.story and "light_reveal" not in checked.idle


def test_conditional_fights_keep_the_control_and_check_every_target(lab: Any, rules: Any) -> None:
    opportunities = importlib.import_module("skill_opportunities")
    assert opportunities.run(rules, opportunities.SPELL, "mundane", 1)["seen"] == 0
    mixed = opportunities.run(rules, opportunities.SPELL, "mixed", 1)
    assert mixed["usable"] == mixed["fights"] == 5
    assert mixed["legal"] <= mixed["met"] <= mixed["moves"]
    hunting = opportunities.run(rules, opportunities.SHAPE, "hunting", 1)
    assert 0 < hunting["usable"] < hunting["fights"]
    assert opportunities.run(rules, opportunities.REVIVE, "solo", 1)["seen"] == 0


def test_rescue_comparison_counts_paired_outcomes(lab: Any, rules: Any) -> None:
    study = importlib.import_module("skill_opportunities")
    results = study.rescue_comparison(rules, "blade", 2)
    assert results["pairs"] == 10
    for mode in ("reserve", "ordinary"):
        assert results[mode + " rescues"] <= results[mode + " attempts"] <= results["pairs"]
    assert (
        results["reserve wins"] - results["ordinary wins"]
        == results["reserve alone won"] - results["ordinary alone won"]
    )
