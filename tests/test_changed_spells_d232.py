"""MF10.S2 (D-232): a weave asks for its price only once, and says what it gives and which skills take it."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, effects, foe_hp
from pantheon.engine.preview import needs_preview
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import KnownWeave
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, known_weave_rows, weave_takers
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.narrator.assemble import state_view
from pantheon.storage.db import Database
from pantheon.ui.cli.app import main, rules_for
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.weave_cards import change_cards, weave_card
from tests.engine.test_affinity_learning import _set
from tests.engine.test_weaves import DATA, MOVE, SHOT, _woven_sim
from tests.test_play import narration, scripted
from tests.test_session import WORLD, _affinity_fight

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

WOVEN = {
    "move": "attack",
    "stat": "intellect",
    "target": "f1",
    "skill": "y_douse",
    "weave": ["tide_undertow"],
}
CAST = {"skill": "y_douse", "effects": ["tide_undertow"], "cost": 8, "risk": 5, "roll": 90, "row": "none"}
LABEL = "Douse it and sweep its legs"


def _choices(fight: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"label": LABEL, "violent": True, "fight": fight},
        {"label": "Raise your guard", "cost": "time", "fight": {"move": "guard", "stat": "vigor"}},
        {
            "label": "Talk the hound down",
            "fight": {"move": "settle", "stat": "presence", "target": "f1"},
        },
    ]


def _in_play(tmp_path: Path, *, known: bool, offered: dict[str, Any] | None = None) -> tuple[list[str], Path]:
    """A saved fight whose choices hold a weave, cast before or not."""
    base, db_path = _affinity_fight(tmp_path, *([("weave_cast", CAST)] if known else []))
    with Database.open(db_path) as db:
        tid = db.latest_timeline() or ""
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, rules_for(WORLD), db.last_turn(tid) + 1)
        result = apply_tool(sim, "suggest_actions", {"actions": _choices(offered or WOVEN)})
        assert result.accepted, result.reason
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())
    return base, db_path


def _screen(base: list[str], tmp_path: Path) -> dict[str, Any]:
    assert main([*base, "screen", str(tmp_path / "s.json")]) == 0
    shown: dict[str, Any] = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    return shown


# The price is asked for once ----------------------------------------------------------------------


def test_a_known_weave_goes_at_once_when_picked(tmp_path: Path, capsys: Any) -> None:
    base, _ = _in_play(tmp_path, known=True)
    row = _screen(base, tmp_path)["options"][0]
    assert row["label"] == LABEL and row["rule"].startswith("15 mana · backlash unlikely. ")
    assert row["tag"] == "DOUSE"  # Not the skill's id, "Y Douse".
    assert "Undertow: the foe is [[prone|Prone]] this turn." in row["about"]["does"]
    capsys.readouterr()
    assert main([*base, "begin", "--option", "1"]) == 0
    said = capsys.readouterr().out
    assert "Engine fight" in said and "Preview:" not in said, said


@pytest.mark.parametrize("confirmed", [False, True])
def test_a_new_weave_picked_from_the_choices_shows_its_price_first(
    tmp_path: Path, capsys: Any, confirmed: bool
) -> None:
    """It crashed (KeyError: 'outcome'); and a narrator's `confirmed` on a choice is not the player's yes."""
    base, _ = _in_play(tmp_path, known=False, offered={**WOVEN, "confirmed": confirmed})
    capsys.readouterr()
    assert main([*base, "begin", "--option", "1"]) == 0
    said = capsys.readouterr().out
    assert "Preview: Douse + Undertow: 15 mana" in said and "Engine fight" not in said, said
    assert "Undertow: the foe is Prone this turn." in said
    shown = _screen(base, tmp_path)["preview"]
    assert "prone" in _screen(base, tmp_path)["words"] and "Undertow" in shown["about"]["does"][0]
    capsys.readouterr()
    assert main([*base, "go"]) == 0
    assert "Engine fight" in capsys.readouterr().out


def test_a_known_weave_goes_at_once_when_typed(tmp_path: Path, capsys: Any) -> None:
    base, _ = _affinity_fight(tmp_path, ("weave_cast", CAST))
    assert main([*base, "begin", "I sweep its legs with the water again"]) == 0
    capsys.readouterr()
    assert main([*base, "tool", "fight_move", json.dumps(WOVEN)]) == 0
    said = capsys.readouterr().out
    assert "Engine fight" in said and "Preview:" not in said, said


def test_only_the_same_skill_with_the_same_changes_is_known() -> None:
    sim = _woven_sim()
    assert apply_tool(sim, "fight_move", {**MOVE, "weave": ["flame_spread"], "confirmed": True}).accepted
    state = sim.state
    assert affinity.knows_weave(state, SHOT, ["flame_spread"])
    assert not affinity.knows_weave(state, SHOT, ["flame_spread", "flame_melt"])
    assert not affinity.knows_weave(state, "y_douse", ["flame_spread"])
    assert state.fight is not None
    seen = apply_tool(
        sim, "fight_move", {**MOVE, "target": state.fight.standing[0].id, "weave": ["flame_melt"]}
    )
    assert set(seen.data) == {"preview"}


def test_outside_a_fight_only_the_odds_can_still_hold_up_a_known_weave() -> None:
    state = _woven_sim().state
    check = {"skill": SHOT, "weave": ["flame_melt", "flame_spread"], "difficulty": "routine"}
    assert needs_preview(check, state)
    known = KnownWeave(skill=SHOT, effects=["flame_melt", "flame_spread"])
    state = state.model_copy(update={"known_weaves": [known]})
    assert not needs_preview({**check, "weave": ["flame_spread", "flame_melt"]}, state)
    assert needs_preview({**check, "difficulty": "hard"}, state)  # As any Hard check does (D-051).


def test_play_in_the_terminal_asks_for_a_new_weave_only(tmp_path: Path, capsys: Any) -> None:
    _in_play(tmp_path, known=False)
    out = _terminal(tmp_path, ["1", "n", "/quit"], capsys)
    assert "Douse + Undertow: 15 mana" in out and "You back off" in out
    out = _terminal(tmp_path, ["1", "y", "/quit"], capsys)
    assert "Douse + Undertow: 15 mana" in out and "Woven: Douse + Undertow" in out


def _terminal(tmp_path: Path, lines: list[str], capsys: Any) -> str:
    """`pantheon play` on the saved fight, with the choices the last turn left."""
    capsys.readouterr()
    prose, _ = narration()[1:]
    suggest = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": _choices(WOVEN)}),))
    argv = ["play", "--db", str(next(tmp_path.glob("*.db"))), "--config", str(tmp_path / "none.toml")]
    client = MockClient([prose, suggest, *narration()[1:]])
    assert main(argv, ask=scripted(lines), client=client) == 0
    return str(capsys.readouterr().out)


# What each change gives, and which skills take it -------------------------------------------------


def _words(sim: Simulation, skill: str, *ids: str) -> str:
    made = weave_card(sim.state, DATA, skill, ids, "8 mana")
    assert made is not None
    return as_text(made)


def test_every_change_names_the_kinds_of_skill_the_engine_lets_it_on() -> None:
    from pantheon.engine.tools import _weave_skill

    sim = _woven_sim()
    signatures = [e for e in DATA.effects if affinity.signature(e)]
    assert len(signatures) == 82
    forms = {s.form: s for s in DATA.skills if s.rarity == "common" and s.form}
    for row in signatures:
        taken = set()
        for form, skill in forms.items():
            plain = skill.model_copy(update={"id": "x", "affinity": row.affinity, "effects": ()})
            data = DATA_WITH(plain)
            state = sim.state.model_copy(update={"skills": {"x": 1}, "affinities": {row.affinity: 5}})
            try:
                _weave_skill(state, data, "x", [row.id])
            except Rejected as exc:
                if "already has" in str(exc):
                    taken.add(form)
                continue
            taken.add(form)
        assert taken == set(effects.forms_for(row.kind)), row.id


def DATA_WITH(skill: Any) -> Any:
    from dataclasses import is_dataclass, replace

    skills = [*DATA.skills, skill]
    return replace(DATA, skills=skills) if is_dataclass(DATA) else DATA.model_copy(update={"skills": skills})


def test_the_character_tab_says_which_of_your_skills_take_a_change() -> None:
    sim = _woven_sim()
    cards = {c["name"]: as_text(c["about"]) for c in change_cards(sim.state, DATA)["Flame"]}
    assert "Goes on: Bolt and Strike skills." in cards["Spread"]
    assert "Your skills: Cinder Shot." in cards["Spread"]
    assert "Your skills: None yet. Cinder Shot always has it." in cards["Burn"]
    assert "On an attack: " in cards["Burn"] and "On a block: " in cards["Burn"]
    assert "Goes on: Ward, Guard, Wall, Move and Mend skills." in cards["Forge"]
    assert [s.id for s in weave_takers(sim.state, DATA, "flame_spread")] == [SHOT]
    assert state_view(sim.state, DATA)["weaves"]["Flame"]["flame_spread"] == (
        "Spread: to 1 more foe, if the foe is burning. Skills: cinder_shot"
    )


def test_every_change_says_what_it_gives_on_every_kind_of_skill() -> None:
    sim = _woven_sim()
    seen = 0
    for skill in {
        s.form: s for s in DATA.skills if s.rarity == "common" and s.form and not s.effects
    }.values():
        for row in DATA.effects:
            if affinity.signature(row) and skill.form in effects.forms_for(row.kind):
                text = _words(sim, skill.id, row.id)
                assert re.match(rf"^- {row.name}: \S.*\.$", text.strip().splitlines()[0]), (skill.id, row.id)
                seen += 1
    assert seen > 200


def test_overcharge_says_the_hit_it_adds() -> None:
    sim = _woven_sim(foe={"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True})
    said = _words(sim, SHOT, "storm_overcharge")
    more = foe_hp.hit(sim.state, DATA)
    assert f"Overcharge: the foe loses {more} more HP." in said and "Cost: 8 mana" in said


def test_a_change_paid_in_hp_shows_hp_on_its_row() -> None:
    sim = _woven_sim()
    sim.emit("fight_ended", {"result": "story", "reason": "over"})
    _set(sim, "blood", 30)
    skill = next(
        s for s in DATA.skills if s.affinity == "blood" and s.form == "bolt" and s.rarity == "common"
    )
    sim.emit("skill_gained", {"skill": skill.id, "rank": 1, "rarity": "common"})
    cast = {
        "skill": skill.id,
        "effects": ["blood_bloodprice"],
        "cost": 8,
        "risk": 5,
        "roll": 90,
        "row": "none",
    }
    sim.emit("weave_cast", cast)
    (row,) = known_weave_rows(sim.state, DATA)
    assert re.match(r"\d+ HP · backlash", row["price"]), row["price"]


def test_a_woven_flight_stays_in_the_fight_as_its_card_says() -> None:
    sim = _woven_sim()
    sim.emit("affinity_woke", {"affinity": "space", "value": 30, "rank": 2, "reason": "test"})
    sim.emit("skill_gained", {"skill": "y_long_step", "rank": 1, "rarity": "common"})
    assert "doesn't get you out of the fight" in _words(sim, "y_long_step", "space_displace")
    flee = {
        "move": "flee",
        "stat": "agility",
        "skill": "y_long_step",
        "weave": ["space_displace"],
        "confirmed": True,
    }
    done = apply_tool(sim, "fight_move", flee)
    assert done.accepted, done.reason
    assert "stays in the fight" in done.data["summary"] and "Displace" in done.data["summary"]


def test_a_hold_that_is_no_longer_says_it_adds_nothing() -> None:
    sim = _woven_sim()
    binds = [s for s in DATA.skills_on(True) if s.form == "bind" and s.rarity == "common"]
    bind = next(s for s in binds if not any("own_" in e for e in s.effects))  # One that only holds.
    assert "adds nothing here" in _words(sim, bind.id, "storm_shock")
    assert "Held this turn and next turn" in _words(sim, bind.id, "death_dead_hands")
