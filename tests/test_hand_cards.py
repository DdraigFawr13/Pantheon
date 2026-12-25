"""The cards written by hand say what the rules do (D-211 S3, docs/specs/ability-text.md): affinity paths and
their skills, joined skills, rarer abilities, and skills for life outside fights."""

import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli import cards, own_lines, path_cards, rare_cards, skill_cards, story_text
from tests.test_rules_cards import DATA, check_text, somebody
from tests.test_skill_cards import CARDS, _choice, facing, foe, lost_hp, use

SKILLS = {s.id for s in DATA.skills}
DOES = {e.params["does"] for e in DATA.effects if e.kind == "own"}
assert DATA.rare_skills is not None
HP = 60 * DATA.combat.hit_hp_at(1)  # What each foe here begins with.
RARE = {s.id: s for s in DATA.rare_skills.skills if s.live}


def ready(skill: str, *foes: Any, **more: Any) -> Simulation:
    """A fight in which the character knows this rarer ability and has it ready."""
    sim = facing(None, *foes)
    state = sim.state
    state.rare_known, state.rare_ready = [skill], [skill]
    for name, value in more.items():
        setattr(state, name, value)
    return sim


def rare_text(state: GameState, skill: str) -> str:
    made = rare_cards.rare_card(state, DATA, skill)
    assert made is not None
    return cards.as_text(made).replace("\u00a0", " ")


def call(sim: Simulation, skill: str, **args: Any) -> None:
    done = apply_tool(
        sim, "fight_move", {"move": "rare", "rare": {"skill": skill, **args}, "stat": "vigor", "stakes": "x"}
    )
    assert done.accepted, done


# Every row has its words ------------------------------------------------------------------------------------


def test_d211_every_hand_written_line_belongs_to_a_skill_of_the_game() -> None:
    for table in (story_text.SAYS, story_text.HELPS, own_lines.BY_SKILL):
        assert not set(table) - SKILLS, "a skill renamed or retired: move or remove its words"
    assert set(own_lines.OWN) >= set(own_lines.FOR) | set(own_lines.MORE_WHEN)
    assert not set(own_lines.OWN) - DOES
    assert set(rare_cards.SAYS) == set(RARE)
    assert set(rare_cards.OWN_LIMIT) == {
        i for i, s in RARE.items() if s.per_rest is None and s.per_fight is None and s.every_days is None
    }


def test_d211_every_path_and_pair_of_paths_has_a_card_in_plain_words() -> None:
    state = somebody()
    assert set(path_cards.PATHS) == set(path_cards.LEADS) == {t.id for t in DATA.own_things}
    for path in DATA.own_things:
        check_text(path_cards.path_card(state, DATA, path), state)
    pairs = {
        t.affinity for t in DATA.own_things if sum(o.affinity == t.affinity for o in DATA.own_things) > 1
    }
    assert set(path_cards.BOTH) == pairs


@pytest.mark.parametrize("skill", sorted(RARE))
def test_d211_every_rarer_ability_has_a_card_in_plain_words(skill: str) -> None:
    state, row = somebody(), RARE[skill]
    made = rare_cards.rare_card(state, DATA, skill)
    assert made is not None
    check_text(made, state)
    facts = {k: cards.plain(v) for k, v in made["facts"]}
    if row.every_days is not None:
        assert ("Once a day" if row.every_days == 1 else f"every {row.every_days} days") in facts["Limit"]
    if row.per_rest is not None:
        assert f"{row.per_rest} times for each full rest" in facts["Limit"]


# The rarer abilities against the engine ---------------------------------------------------------------------


def _hp_lost(sim: Simulation) -> list[int]:
    assert sim.state.fight is not None
    return [HP - f.hp for f in sim.state.fight.foes]


def _number(pattern: str, text: str) -> int:
    found = re.search(pattern, text)
    assert found is not None, (pattern, text)
    return int(found[1])


def test_d211_pocket_embers_and_swing_a_foe_take_the_hp_the_card_says() -> None:
    sim = ready("pocket_embers", foe(), foe(2, "guard"))
    n = _number(r"every foe loses (\d+) HP", rare_text(sim.state, "pocket_embers"))
    call(sim, "pocket_embers")
    assert _hp_lost(sim) == [n, n]
    sim = ready("swing_a_foe", foe(), foe(2, "guard"), foe(3))
    n = _number(r"Each loses (\d+) HP", rare_text(sim.state, "swing_a_foe"))
    begun = len(sim.events)
    call(sim, "swing_a_foe", target="f1", other="f2")
    assert _hp_lost(sim) == [n, n, 0]
    alone = facing(None, foe(3))
    use(alone, None, None, "item")
    assert lost_hp(sim, begun) == lost_hp(alone, 0), "only the third foe attacks"


def _quiet_turns(sim: Simulation, turns: int = 6) -> list[bool]:
    """For each turn after the first, whether no foe hurt the character while they did nothing."""
    found = []
    for _ in range(turns):
        assert sim.state.fight is not None
        for f in sim.state.fight.standing:
            f.intent = "strike"
        sim.state.wounds, begun = 10, len(sim.events)
        use(sim, None, None, "item")
        found.append(lost_hp(sim, begun) == 0)
    return found


@pytest.mark.parametrize(
    ("skill", "args"),
    [
        ("split_the_field", {"foes": ["f1"]}),
        ("turn_into_a_hare", {"target": "f1"}),
        ("lead_the_dance", {}),
        ("kneel", {}),
    ],
)
def test_d211_foes_stay_quiet_for_as_many_turns_as_the_card_says(skill: str, args: dict[str, Any]) -> None:
    sim = ready(skill, foe(intent="guard"), foe(2)) if skill == "split_the_field" else ready(skill, foe())
    text = rare_text(sim.state, skill)
    said = (
        2 if "this turn and next turn" in text else 1 + _number(r"this turn and the next (\d+) turns", text)
    )
    begun = len(sim.events)
    call(sim, skill, **args)
    assert lost_hp(sim, begun) == 0
    if sim.state.fight is None:  # One hare alone has given in.
        assert skill == "turn_into_a_hare"
        return
    if skill == "split_the_field":  # Only who was behind the wall is asked about.
        fight = sim.state.fight
        away = [fight.foes[1].walled]
        for _ in range(4):
            use(sim, None, None, "item")
            away.append(fight.foes[1].walled)
        assert away == [n < said - 1 for n in range(5)], text
        return
    assert _quiet_turns(sim) == [n < said - 1 for n in range(6)], text


def test_d211_what_comes_down_later_comes_when_the_card_says_and_blocking_saves_you() -> None:
    for skill, last in (("falling_star", 3), ("fall_upward", 2), ("gathering_storm", 4)):
        text = rare_text(somebody(), skill)
        hits = _number(r"[Ee]very foe loses (\d+) HP", text)
        for act in ("item", "guard"):
            sim = ready(skill, foe(intent="guard"))
            call_free(sim, skill)
            for turn in range(1, last + 1):
                assert sim.state.fight is not None
                sim.state.fight.foes[0].intent = "guard"
                assert _hp_lost(sim) == [0], (skill, turn)
                begun = len(sim.events)
                last_act = act if turn == last else "item"
                use(sim, None, Outcome.FAILURE if last_act == "guard" else None, last_act)
            assert _hp_lost(sim) == [hits], (skill, text)
            if skill != "gathering_storm":
                own = _number(r"you lose (\d+) HP too", text)
                assert lost_hp(sim, begun) == (own if act == "item" else 0), (skill, act)


def call_free(sim: Simulation, skill: str) -> None:
    """Use one that goes on top of a move, without the move."""
    from pantheon.engine import rare, rare_use

    rare_use.use(sim, rare.RareUse(skill=skill))


def test_d211_one_law_costs_who_breaks_it_what_the_card_says() -> None:
    sim = ready("one_law", foe(), foe(2))
    text = rare_text(sim.state, "one_law")
    hits, mine = _number(r"did it loses (\d+) HP", text), _number(r"you lose (\d+) HP", text)
    call(sim, "one_law", choice="striking")
    assert _hp_lost(sim) == [hits, 0]
    sim = ready("one_law", foe(intent="guard"))
    call(sim, "one_law", choice="guarding")
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = "heavy"
    begun = len(sim.events)
    use(sim, None, Outcome.SUCCESS, "guard")
    assert lost_hp(sim, begun) == mine


# Paths and joined skills ------------------------------------------------------------------------------------


def test_d211_a_fight_choice_shows_what_a_path_leaves_on_the_foe() -> None:
    """Frost's cold: nothing else of the attack shows it, so its result has to name it."""
    skill, path = "rime_dart", next(t for t in DATA.own_things if t.id == "cold")
    sim = facing(skill)
    sim.state.skills = {skill: 1, path.skills[0]: 1}
    sim.state.own_carried = [path.id]
    card = _choice(sim, "attack", skill)
    rows = dict(card["rolls"]["rows"])
    assert "[[path_cold|cold]]" in repr(rows), rows


def test_d211_a_card_of_a_path_skill_names_the_path_and_when_it_works() -> None:
    state = somebody()
    for path in DATA.own_things:
        for skill in (i for i in path.skills if i in CARDS):
            card = skill_cards.skill_card(state, DATA, skill)
            assert card is not None
            fact = cards.plain(dict(card["facts"])["Path"])
            older = skill in path.older
            assert path.name in fact and ("or without it" in fact) is older, skill
            assert (f"carry {own_paths.CARRIED} paths" in fact) is not older


def test_d211_the_page_shows_the_cards_of_paths_and_rarer_abilities() -> None:
    page = (Path(__file__).parent.parent / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    assert "skillRow(`path:${x.id}`, head, x.about)" in page
    assert "skillRow(`rare:${x.id}`, head, x.about)" in page
