"""MF9.S3: foes have HP, and a hit does damage by stat, weapon and level (D-222, growth.md J4 to J7)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import effects, foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import foretell
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.storage.db import Database
from pantheon.ui.cli import fight_cards, foe_lines, glossary
from pantheon.ui.cli.app import ledger_lines, rules_for
from pantheon.ui.cli.cards import as_text, plain
from tests.conftest import WORLD
from tests.engine import test_magic as magic
from tests.engine.test_adapted_s3 import facing as facing_mercy
from tests.engine.test_adapted_s9 import PAIR
from tests.engine.test_adapted_s9 import attack as use_grave
from tests.engine.test_adapted_s9 import tough as facing_grave
from tests.engine.test_magic import HOUND, character, fight, move, of

force = magic.force
DATA = magic.DATA
RAT = {**HOUND, "name": "Rift Rat", "threat": "minion"}
BOAR = {**HOUND, "name": "Old Boar", "threat": "elite"}
OLD = json.loads((Path(__file__).parents[1] / "fixtures" / "foe_hp" / "mid_fight.json").read_text("utf-8"))


def sized(
    sim: Simulation, stat: str = "presence", value: int = 33, level: int = 1, weapon: str = "dagger"
) -> int:
    """The character's hit with this stat, level and weapon."""
    sim.state.stats[stat], sim.state.level = value, level
    sim.state.equipped = {"weapon": weapon} if weapon else {}
    return foe_hp.hit(sim.state, DATA, stat)


def hp(sim: Simulation) -> list[int]:
    assert sim.state.fight is not None
    return [f.hp for f in sim.state.fight.foes]


# How big a hit is, and what a foe has (J4) ------------------------------------------------------------------


def test_eng12_a_hit_grows_with_stat_weapon_and_level(force: Any) -> None:
    """J4, the spec's worked case in S5's numbers: Presence 33, a dagger and Level 1 do 42; 55 at Level 10
    does 100. A level of Tier 2 adds more than one of Tier 1."""
    sim = fight(character(), "strike", "strike", foes=(HOUND, BOAR))
    assert sized(sim) == 42 and sized(sim, value=55, level=10) == 100
    assert [sized(sim, value=55, level=n) for n in (11, 20, 21)] == [107, 170, 180]
    assert sized(sim, value=18, weapon="") == 22  # The worst case: an off stat and no weapon.
    size = sized(sim)
    force(Outcome.SUCCESS)
    (hit,) = of(move(sim, move="attack", target="f1", stat="presence")["events"], "foe_hit")
    assert (hit["hits"], hit["damage"], hit["left"]) == (1, size, 70 - size) and hp(sim) == [28, 105]
    armed = foe_hp.weapon(sim.state, DATA)
    assert armed == next(i for i in DATA.items if i.id == "dagger").damage > 0


def test_eng12_a_foe_has_its_threats_hits_in_hp_by_its_tier() -> None:
    for tier, size in ((1, 35), (2, 98), (3, 182), (4, 282), (5, 382)):
        assert DATA.combat.hit_hp_at(tier) == size
    row = [{**f, "tier": 2} for f in (RAT, HOUND, BOAR)]
    sim = fight(character(), foes=tuple(row))
    assert hp(sim) == [98, 196, 294]
    assert sim.state.fight is not None and [f.hits_left for f in sim.state.fight.foes] == [1, 2, 3]


def test_eng12_a_blow_with_no_roll_behind_it_is_of_the_best_stat(force: Any) -> None:
    sim = fight(character(), "guard", "guard", foes=(BOAR, HOUND))
    best = max(sim.state.stats.values()) + foe_hp.weapon(sim.state, DATA) + 4
    sim.emit("condition_applied", {"foe": "f1", "condition": "burning", "exchanges": 2})
    force(Outcome.FAILURE)
    burned = of(move(sim, move="guard", stat="vigor")["events"], "foe_hit")
    assert [(b["source"], b["damage"]) for b in burned] == [("burning", best)]


# How it lands -----------------------------------------------------------------------------------------------


def test_eng12_a_triumph_does_two_hits_and_what_one_leaves_over_goes_on(force: Any) -> None:
    sim = fight(character(), "strike", "strike", foes=(RAT, HOUND))
    size = sized(sim)
    force(Outcome.TRIUMPH)
    first, second = of(move(sim, move="attack", target="f1", stat="presence")["events"], "foe_hit")
    assert (first["damage"], first["overkill"]) == (35, 1)  # Never more than it has.
    assert (second["source"], second["damage"]) == ("carry", size) and hp(sim) == [0, 70 - size]


def test_eng12_a_weak_hit_needs_both_hits_of_a_triumph_and_carries_none(force: Any) -> None:
    sim = fight(character(), "strike", "strike", foes=(RAT, HOUND))
    assert sized(sim, value=18, weapon="") == 22
    force(Outcome.TRIUMPH)
    (hit,) = of(move(sim, move="attack", target="f1", stat="presence")["events"], "foe_hit")
    assert (hit["hits"], hit["damage"]) == (2, 35) and hp(sim) == [0, 70]


def test_eng12_1_hp_is_still_standing(force: Any) -> None:
    sim = fight(character(), "strike", foes=(RAT,))
    assert sized(sim, value=25) == 34
    force(Outcome.SUCCESS_AT_COST)
    done = move(sim, move="attack", target="f1", stat="presence")
    assert hp(sim) == [1] and not done["result"].get("fight_over") and magic.damage(done["events"]) > 0


def test_eng12_talking_takes_the_stat_and_the_level_but_never_less_than_a_hit_was(force: Any) -> None:
    """Amends D-189: a pass took one of its hits."""
    sim = fight(character(), "strike", foes=(BOAR,))
    sized(sim, value=40, level=5)
    force(Outcome.SUCCESS)
    (row,) = of(move(sim, move="settle", target="f1", stat="presence")["events"], "foe_settled")
    assert (row["hits"], row["damage"], row["left"]) == (1, 60, 45)  # No weapon helps to talk.
    sized(sim, value=10)
    (row,) = of(move(sim, move="settle", target="f1", stat="presence")["events"], "foe_settled")
    assert (row["damage"], row["left"]) == (35, 10)


def test_eng12_a_companions_hit_grows_with_the_characters_levels_in_its_tier() -> None:
    state = GameState(level=1)
    assert foe_hp.companion_hit(state, DATA, 1) == 35
    state.level = 10
    assert foe_hp.companion_hit(state, DATA, 1) == 71
    state.level = 11
    assert foe_hp.companion_hit(state, DATA, 2) == 98
    state.level = 20
    assert foe_hp.companion_hit(state, DATA, 2) == 161


def test_eng12_a_preview_says_what_the_commit_does(force: Any) -> None:
    """GAME-02: the choice's card, the number beside its odds and the blow itself agree on this stat."""
    sim = fight(character(), "strike", "strike", foes=(BOAR, HOUND))
    check = {"move": "attack", "target": "f1", "stat": "presence"}
    size = sized(sim)
    said = plain(as_text(fight_cards.fight_card(sim.state, sim.rules, check) or {}))
    promise = foe_lines.promise(sim.state, sim.rules, check)
    after, _ = foretell(sim.state, sim.rules, "f1", Outcome.SUCCESS, None, "presence")
    force(Outcome.SUCCESS)
    move(sim, **check)
    assert hp(sim)[0] == 105 - size == after.fight.foes[0].hp  # type: ignore[union-attr]
    assert f"Old Boar loses {size} HP ({105 - size} left)" in said
    assert promise.short == f"{size} damage"
    assert promise.full == (
        f"Damage: Presence 33 + Dagger 5 + 4 for Level 1 = {size}. A Triumph does {2 * size}. If {size} is "
        f"enough to beat the foe, the other {size} goes to the next foe."
    )
    talk = foe_lines.promise(sim.state, sim.rules, {**check, "move": "settle"})
    assert (
        talk.short == f"Old Boar: 37 of the {105 - size} needed to give in"
        and "Presence 33 + 4 for Level 1 = 37. A Triumph does 74" in talk.full
    )


def test_d254_a_talk_that_would_end_it_says_so() -> None:
    sim = fight(character("iron_strike"), "strike", foes=(RAT,))
    talk = foe_lines.promise(sim.state, sim.rules, {"move": "settle", "target": "f1", "stat": "presence"})
    foe = sim.state.fight.foes[0]  # type: ignore[union-attr]
    assert talk.short == f"{foe.name} gives up"


def test_eng12_the_damage_beside_the_odds_is_whole_when_the_foe_has_less_left(force: Any) -> None:
    sim = fight(character("iron_strike"), "strike", foes=(RAT,))
    size = sized(sim, "vigor", 24)
    check = {"move": "attack", "target": "f1", "stat": "vigor"}
    assert foe_lines.promise(sim.state, sim.rules, check).short == f"{size} damage"
    strike = foe_lines.promise(sim.state, sim.rules, {**check, "skill": "iron_strike"})
    assert strike.short == f"{2 * size} damage" and "for each hit" in strike.full
    sim.state.fight.foes[0].intent = "guard"  # type: ignore[union-attr]
    assert foe_lines.promise(sim.state, sim.rules, check).short == f"{size} damage on a Triumph"


# Rules that ask how weak a foe is (J7) ----------------------------------------------------------------------


def test_eng12_execute_fells_whole_when_the_characters_hit_is_small() -> None:
    row = next(e for e in DATA.effects if e.kind == "execute")
    most = int(row.params["at_most"])
    sim = fight(character(), foes=({**BOAR, "tier": 2}, HOUND))
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    acts = [effects.Active(row, dict(row.params))]
    foe.hp = most * foe.hit_hp + 1
    assert effects.execute(sim, foe, acts)[0] == 0 and foe.hp > 0
    foe.hp -= 1
    assert foe_hp.hit(sim.state, DATA) < foe.hp and foe.hits_left == most
    effects.execute(sim, foe, acts)
    assert foe.hp == 0


def test_eng12_touch_of_the_grave_fells_none_however_big_the_hit(force: Any) -> None:
    sim = facing_grave("touch_of_the_grave", foes=PAIR)
    sim.state.stats = dict.fromkeys(sim.state.stats, 500)
    force(Outcome.TRIUMPH)
    use_grave(sim, "touch_of_the_grave")
    assert sim.state.fight is not None and sim.state.fight.foes[0].hp == 35


def test_eng12_final_mercy_reads_hp_and_takes_it_all() -> None:
    sim = facing_mercy("final_mercy", hits=2)
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    foe.threat = "standard"
    foe.hp = foe.hit_hp + 1
    aim = {"move": "attack", "target": "f1", "skill": "final_mercy", "stat": "resolve"}
    refused = apply_tool(sim, "fight_move", aim)
    assert not refused.accepted and f"{foe.hit_hp} HP or less" in (refused.reason or "")
    foe.hp, sim.state.stats["resolve"] = foe.hit_hp, 5
    assert apply_tool(sim, "fight_move", aim).accepted and foe.hp == 0


# Saves from before foes had HP (J5) -------------------------------------------------------------------------


def saved(tmp_path: Path, snapshot: bool) -> tuple[Database, str]:
    """The recorded fight as a save, with its state as the older build wrote it, or from its events alone."""
    db = Database.open(tmp_path / "old.db")
    events = [(kind, payload) for kind, payload in OLD["events"]]
    tid = db.create_timeline(7, RngStreams.from_seed(7).state(), events)
    if snapshot:
        with db.conn:
            db.conn.execute(
                "INSERT INTO snapshot (timeline_id, turn, state_json) VALUES (?, 0, ?)",
                (tid, json.dumps(OLD["state"])),
            )
    return db, tid


@pytest.mark.parametrize("snapshot", [True, False])
def test_eng06_a_save_from_before_foes_had_hp_goes_on_with_each_foes_share(
    tmp_path: Path, snapshot: bool, force: Any
) -> None:
    """J5. The save was made mid-fight at af6ee0d: an elite with 2 of 3 hits, a standard with 1 of 2, a minion
    down."""
    db, tid = saved(tmp_path, snapshot)
    with db:
        state = db.load_state(tid)
        assert state.fight is not None
        was = [f["hits_left"] for f in OLD["state"]["fight"]["foes"]]
        assert was == [2, 1, 0] == [f.hp for f in state.fight.foes] == [f.hits_left for f in state.fight.foes]
        assert [f.id for f in state.fight.standing] == ["f1", "f2"]
        shown = foe_hp.current(state, DATA)  # What the page draws before the next turn.
        sim = Simulation(state, RngStreams.from_seed(7), rules_for(WORLD), 1)
        assert sim.events[0][0] == "foes_grown" and shown == sim.state
        assert [(f.hp, f.max_hp) for f in sim.state.fight.foes] == [(70, 105), (35, 70), (0, 35)]  # type: ignore[union-attr]
        size = foe_hp.hit(sim.state, DATA, "vigor")
        force(Outcome.SUCCESS)
        move(sim, move="attack", target="f1", stat="vigor")
        assert hp(sim)[0] == 70 - size
        db.commit_events(tid, 1, sim.events, sim.rng.state())
        assert db.load_state(tid).fight == sim.state.fight  # The old turns and the new one replay as played.
        again = Simulation(db.load_state(tid), RngStreams.from_seed(7), rules_for(WORLD), 2)
        assert again.events == []  # Once is enough.


def test_eng06_an_old_blow_keeps_its_words_and_a_new_one_says_hp() -> None:
    old = [(k, p) for k, p in OLD["events"] if k == "foe_hit"]
    assert old and all("damage" not in p for _, p in old)
    assert all(
        re_hit in line for line, re_hit in zip(ledger_lines(old, DATA), ["takes"] * len(old), strict=True)
    )
    new = {"foe": "f1", "name": "Rift Rat", "hits": 1, "damage": 20, "left": 12}
    assert ledger_lines([("foe_hit", new)], DATA) == ["Rift Rat loses 20 HP, 12 left"]
    assert ledger_lines([("foe_hit", {**new, "left": 0})], DATA) == [
        "Rift Rat loses 20 HP and is out of the fight"
    ]


def test_eng06_a_fight_replays_from_its_events(force: Any) -> None:
    sim = fight(character(), "strike", "strike", "guard", foes=(BOAR, HOUND, RAT))
    for outcome, how in (
        (Outcome.TRIUMPH, "attack"),
        (Outcome.SUCCESS, "settle"),
        (Outcome.SUCCESS, "attack"),
    ):
        force(outcome)
        move(sim, move=how, target="f1" if how == "attack" else "f2", stat="vigor")
    again = replay(sim.events)
    assert again.fight is not None and sim.state.fight is not None
    assert [(f.hp, f.max_hp) for f in again.fight.foes] == [(f.hp, f.max_hp) for f in sim.state.fight.foes]


# What the player reads --------------------------------------------------------------------------------------


def test_eng12_the_page_keeps_a_foe_that_fell_for_one_turn(force: Any) -> None:
    sim = fight(character(), "strike", "strike", foes=(RAT, HOUND))
    sized(sim)
    force(Outcome.SUCCESS)
    last = move(sim, move="attack", target="f1", stat="presence")["events"]
    assert sim.state.fight is not None
    rat, hound = sim.state.fight.foes
    lost = foe_lines.last_losses(sim.state.fight, last)
    assert foe_lines.fell_now(last, rat) and lost == {"f1": 35}
    row = foe_lines.hp_row(sim.state, DATA, rat, lost["f1"])
    assert row == {"hp": 0, "max_hp": 35, "lost": 35, "down": "Out of the fight"}
    row = foe_lines.hp_row(sim.state, DATA, hound, 0)
    assert row["hp"] == 70 and row["blow"] == {"strike": 9, "heavy": 18}.get(hound.intent, 0)
    last = move(sim, move="settle", target="f2", stat="presence")["events"]
    assert not foe_lines.fell_now(last, rat)
    assert foe_lines.last_losses(sim.state.fight, last) == {"f2": 37}
    last = move(sim, move="settle", target="f2", stat="presence")["events"] if sim.state.fight else last
    assert (
        foe_lines.hp_row(sim.state, DATA, hound.model_copy(update={"hp": 0, "settled": True}), 29)["down"]
        == "Gave up"
    )


def test_eng12_the_words_for_hp_give_the_characters_own_numbers() -> None:
    sim = fight(character(), foes=(HOUND,))
    size = sized(sim)
    said = plain(" ".join(glossary.WORDS["hits"][1](sim.state, DATA)))
    assert glossary.WORDS["hits"][0] == "HP"
    assert "At Tier 1, a minion has 35 HP, a standard foe 70 and an elite 105." in said
    assert "the stat you roll, plus 5 for your Dagger, plus 4 for Level 1 (4 more each level)" in said
    assert f"are for Presence, your best stat: with it, a plain attack does {size}." in said


def test_eng05_a_level_says_what_the_attack_does_now() -> None:
    sim = character()
    start, was = len(sim.events), foe_hp.hit(sim.state, DATA)
    level_up(sim)
    (row,) = of(sim.events[start:], "level_up")
    assert row["attack"] == [was, foe_hp.hit(sim.state, DATA)] and row["attack"][1] > was
    assert any(
        f"Your attack does {was} to {row['attack'][1]} damage." in x for x in ledger_lines(sim.events, DATA)
    )


def test_eng12_needs_counts_hits_of_a_size() -> None:
    sim = fight(character(), foes=(BOAR,))
    foe = sim.state.fight.foes[0]  # type: ignore[union-attr]
    assert [foe_hp.needs(foe, n) for n in (34, 35, 53, 105, 200)] == [4, 3, 2, 1, 1]


def test_game04_one_attack_can_drop_two_foes_without_a_second_use(force: Any) -> None:
    sim = fight(character(), "strike", "strike", foes=({**RAT, "name": "Bank"}, {**RAT, "name": "Brook"}))
    sized(sim, value=35)
    check = {"move": "attack", "target": "f2", "stat": "presence"}
    preview = foe_lines.promise(sim.state, sim.rules, check)
    assert "Brook" in preview.full and "extra hit can reach Bank" in preview.full
    force(Outcome.TRIUMPH)
    events = move(sim, **check)["events"]
    lines = ledger_lines([(k, p) for k, p in events if k == "foe_hit"])
    assert len(lines) == 2
    assert "Brook loses 35 HP" in lines[0] and "bonus" not in lines[0]
    assert "Bank loses 35 HP" in lines[1] and "Triumph bonus hit from the same attack" in lines[1]
