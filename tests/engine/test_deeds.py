"""Hidden titles for feats (MF.S1, D-163): the tally, the claim, the award and the bonus ceiling.

The titles here are made up for the tests. The real ones (`world/feats/`) are tested in
`test_feats_canon.py`, which is kept from the owner."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import titles
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import bonuses
from pantheon.world.feats import FeatError, feat_problems, load_feats
from pantheon.world.schemas import GameData, Title
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, make, turn
from tests.test_finish_d160 import HOOK, PROSE, SUGGESTED, Game, climbed, finish

PUBLIC = tuple(t for t in DATA.titles if t.event is None)


def feat(id_: str, on: str, when: str, **more: Any) -> Title:
    return Title(id=id_, name=id_.title(), needs_witness=False, deed="a test", event=on, when=when, **more)


def with_feats(*feats: Title) -> GameData:
    return DATA.model_copy(update={"titles": (*PUBLIC, *feats), "rare_deeds": ()})


LUCKY = feat("lucky", "check_resolved", "event.odds <= 10 and event.passed", stat="vigor", stat_bonus=2)
WINNER = feat("winner", "fight_ended", 'event.result == "victory" and fight.damage == 0')


def check(n: int = 1, chance: int = 5, outcome: str = "success", **more: Any) -> dict[str, Any]:
    return {
        "check_id": f"c{n}", "stat": "agility", "chance": chance, "outcome": outcome,
        "automatic": False, "complication": False, **more,
    }  # fmt: skip


def fight(sim: Simulation, hurt: int = 0, result: str = "victory") -> None:
    foe = {"id": "f1", "name": "Rat", "tier": 1, "threat": "minion", "hits_left": 1, "intent": "strike"}
    sim.emit("fight_started", {"foes": [foe]})
    end_fight(sim, hurt, result)


def end_fight(sim: Simulation, hurt: int = 0, result: str = "victory") -> None:
    if hurt:
        sim.emit("effect_applied", {"kind": "damage", "amount": hurt, "source": "exchange", "reason": "x"})
    sim.emit("fight_ended", {"result": result})


def earned(sim: Simulation) -> list[str]:
    return [p["title"] for t, p in sim.events if t == "title_earned"]


def test_eng01_a_feat_in_the_record_earns_its_title_and_bonus() -> None:
    sim = turn(make(data=with_feats(LUCKY)))
    vigor = sim.state.stats["vigor"]
    sim.emit("check_resolved", check())
    assert earned(sim) == []  # Nothing is announced until the turn ends.
    titles.settle(sim)
    assert earned(sim) == ["lucky"] and sim.state.stats["vigor"] == vigor + 2
    assert titles.label(sim.rules.data, "lucky") == "Lucky (+2 Vigor), for a test"


@pytest.mark.parametrize(
    "event", [check(chance=11), check(outcome="failure"), check(automatic=True, chance=None)]
)
def test_eng01_a_near_miss_earns_nothing(event: dict[str, Any]) -> None:
    sim = turn(make(data=with_feats(LUCKY)))
    sim.emit("check_resolved", event)
    titles.settle(sim)
    assert earned(sim) == [] and sim.state.deeds.waiting == []


def test_eng01_a_rerolled_check_takes_its_claim_with_it() -> None:
    sim = turn(make(data=with_feats(LUCKY)))
    sim.emit("check_resolved", check())
    sim.emit("check_rerolled", {"check_id": "c1", "outcome": "failure"})
    titles.settle(sim)
    assert earned(sim) == []


def test_eng01_a_reroll_can_earn_what_the_first_roll_did_not() -> None:
    sim = turn(make(data=with_feats(LUCKY)))
    sim.emit("check_resolved", check(outcome="failure"))
    sim.emit("check_rerolled", {"check_id": "c1", "outcome": "triumph"})
    titles.settle(sim)
    assert earned(sim) == ["lucky"]


def test_eng01_one_title_a_turn_and_each_only_once() -> None:
    sim = turn(make(data=with_feats(LUCKY, WINNER)))
    sim.emit("check_resolved", check())
    fight(sim)
    titles.settle(sim)
    assert earned(sim) == ["lucky"] and sim.state.deeds.waiting == ["winner"]
    sim = turn(sim)
    sim.emit("check_resolved", check(2))
    fight(sim)
    titles.settle(sim)
    assert earned(sim) == ["winner"]
    sim = turn(sim)
    fight(sim)
    titles.settle(sim)
    assert earned(sim) == [] and sim.state.titles == ["lucky", "winner"]


def test_eng01_a_command_shows_no_ledger_so_its_title_waits_for_the_next_turn() -> None:
    sim = turn(make(data=with_feats(feat("proud", "oath_refused", "deeds.offers_refused >= 1"))))
    sim.emit("oath_refused", {"oath": "x", "god": "kaul", "reason": "refused"})
    titles.settle(sim, award=False)
    assert earned(sim) == [] and sim.state.deeds.waiting == ["proud"]
    sim = turn(sim)
    titles.settle(sim)
    assert earned(sim) == ["proud"]


def test_eng01_a_fight_is_tallied_across_turns_and_replays() -> None:
    sim = turn(make(data=with_feats(WINNER)))
    foe = {"id": "f1", "name": "Rat", "tier": 1, "threat": "minion", "hits_left": 1, "intent": "strike"}
    sim.emit("fight_started", {"foes": [foe]})
    sim.emit("effect_applied", {"kind": "damage", "amount": 3, "source": "exchange", "reason": "x"})
    titles.settle(sim)
    sim = turn(sim)
    assert sim.deeds.fight is not None and sim.deeds.fight.damage == 3
    end_fight(sim)
    titles.settle(sim)
    assert earned(sim) == [] and sim.state.deeds.fight is None  # The first turn's wound still counts.
    assert replay([*sim.history, *sim.events]) == sim.state  # type: ignore[attr-defined]


def test_d163_a_save_from_before_counts_only_new_deeds() -> None:
    """Old events carry no tally, and a fight half fought when the rules changed earns nothing."""
    old = turn(make(data=with_feats()))
    old.emit("check_resolved", check())
    old.emit("fight_started", {"foes": [
        {"id": "f1", "name": "Rat", "tier": 1, "threat": "minion", "hits_left": 1, "intent": "strike"}
    ]})  # fmt: skip
    titles.settle(old)
    assert not any(t == "deeds_noted" for t, _ in old.events)
    any_win = feat("winner", "fight_ended", 'event.result == "victory"')
    sim = turn(make(data=with_feats(LUCKY, any_win)))
    sim.state = old.state.model_copy(deep=True)
    end_fight(sim)
    titles.settle(sim)
    assert earned(sim) == []
    fight(sim)
    titles.settle(sim)
    assert earned(sim) == ["winner"]


def test_d163_the_dead_are_given_no_title() -> None:
    sim = turn(make(data=with_feats(LUCKY)))
    sim.emit("check_resolved", check())
    sim.emit("died", {"reckonings": 3})
    titles.settle(sim)
    assert earned(sim) == []


def test_d163_a_titles_check_bonus_applies_to_its_kind_of_check() -> None:
    sly = feat(
        "sly", "check_resolved", "event.odds <= 10 and event.passed", check_kind="stealth", check_bonus=5
    )
    sim = turn(make(data=with_feats(sly)))
    sim.emit("check_resolved", check())
    titles.settle(sim)
    assert ("Sly", 5) in bonuses(sim.state, sim.rules.data, "agility", None, category="stealth")
    assert ("Sly", 5) not in bonuses(sim.state, sim.rules.data, "agility", None, category="lore")


def test_d163_a_turn_shows_the_title_on_the_ledger_the_sheet_and_the_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    met = feat("met", "hook_registered", "event.id >= 1", check_kind="stealth", check_bonus=5)
    monkeypatch.setattr(WORLD, "data", with_feats(met))
    game = Game(tmp_path, capsys)
    climbed(game)
    code, out = finish(game, f"{PROSE}\n\n<<CHECK>>\n\nIt held.", [HOOK, SUGGESTED])
    shown = "Met (+5 on Stealth checks), for a test"
    assert code == 0 and f"Title: {shown}" in " ".join(out.split())
    assert shown in " ".join(game("sheet")[1].split())
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    screen = json.loads(page.read_text(encoding="utf-8"))
    assert [t["name"] for t in screen["titles"]] == ["Met"] and f"Title: {shown}" in screen["ledger"]
    assert "5 more chances in 100" in screen["titles"][0]["about"]["does"][0]


BASE = DATA.model_copy(update={"titles": PUBLIC})


@pytest.mark.parametrize(
    ("rows", "problem"),
    [
        ((feat("a", "x", "event.y", stat="vigor", stat_bonus=3),), "a bonus is +2"),
        ((feat("a", "x", "event.y", stat="vigor", stat_bonus=2, rare=True),), "a bonus is +4"),
        ((feat("a", "x", "event.y", rare=True),), "a rare title carries a bonus"),
        ((LUCKY, LUCKY.model_copy(update={"id": "b"})), "vigor: more than one"),
        ((LUCKY, LUCKY), "id used twice"),
        ((PUBLIC[0],), "id used twice"),
        (
            (feat("a", "x", "event.y", check_kind="juggling", check_bonus=5),),
            "unknown check category juggling",
        ),
        (
            (feat("a", "x", "event.y", stat="vigor", stat_bonus=2, check_kind="lore", check_bonus=5),),
            "not both",
        ),
        ((feat("a", "x", "state.luck"),), "when reads state.luck"),
        ((feat("a", "x", "fight.damage == 0"),), "only a title on fight_ended"),
        ((feat("a", "x", "and and"),), "when does not parse"),
        ((Title(id="a", name="A"),), "names no deed"),
        ((Title(id="a", name="A"),), "needs both event and when"),
    ],
)
def test_d163_the_loader_holds_hidden_titles_to_the_ceiling(rows: tuple[Title, ...], problem: str) -> None:
    assert any(problem in p for p in feat_problems(rows, BASE)), feat_problems(rows, BASE)


def test_d163_a_bad_file_fails_at_load(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("- {id: a, name: A, event: x}\n", encoding="utf-8")
    with pytest.raises(FeatError, match="names no deed"):
        load_feats(tmp_path, BASE)
    (tmp_path / "a.yaml").write_text("- {name: 3}\n", encoding="utf-8")
    with pytest.raises(FeatError, match=r"a\.yaml"):
        load_feats(tmp_path, BASE)


def test_d163_an_unknown_title_reads_as_its_id() -> None:
    assert titles.label(None, "old") == "old" and titles.label(DATA, "old") == "old"
    assert titles.label(DATA, "stairbreaker") == (
        "Stairbreaker (+5 on Athletics checks), for closing the Sunken Stair"
    )
    assert GameState().deeds.fight is None
