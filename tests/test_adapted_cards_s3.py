"""The cards of skills with a rule of their own (D-211, D-216, `ui/cli/adapted_cards_s3.py`).

Their words are written by hand, so each number and claim in them is played here through the engine.
"""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import adapted_s3
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import cards, fight_cards, skill_cards
from pantheon.ui.cli.adapted_cards_s3 import WRITTEN
from tests.engine.test_adapted_s3 import blow, bonus, guard, the, used
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import do, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

TOP, HIT, COST, MISS = Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
ALL = (TOP, HIT, COST, MISS)
ONE = DATA.combat.hit_hp_at(1)  # HP in one hit, with `even_hits`.
WHOLE = ("unseen_by_one", "final_mercy", "marching_song", "boil_the_blood")


def says(sim: Simulation, skill: str) -> str:
    made = skill_cards.skill_card(sim.state, DATA, skill)
    assert made is not None
    check_text(made, sim.state)
    return cards.as_text(made).replace("\u00a0", " ")


def choice(sim: Simulation, how: str, skill: str) -> str:
    check = {"move": how, "skill": skill, "target": "f1", "stat": "resolve"}
    made = fight_cards.fight_card(sim.state, sim.rules, check)
    assert made is not None
    return cards.as_text(made).replace("\u00a0", " ")


def test_every_rule_of_the_slice_has_its_words() -> None:
    assert set(WRITTEN) == set(adapted_s3.RULES) <= set(skill_cards.whole_cards())


def test_the_words_read_their_numbers_from_the_rule() -> None:
    """Every number of a rule is in its words: changed in the data, the card changes."""
    sim = awake(*(i for i in adapted_s3.RULES if i != "marching_song"))
    unsaid = {("final_mercy", "no_hit"), ("boil_the_blood", "no_hit"), ("boil_the_blood", "lets_strike")}
    for skill in adapted_s3.RULES:
        row = next(e for e in DATA.effects if e.id == f"own_mf7_{skill}")
        for key, n in row.params.items():
            if not isinstance(n, int) or (skill, key) in {*unsaid, ("move_by_thought", "turns")}:
                continue
            other = row.model_copy(update={"params": {**row.params, key: n + 40}})
            data = DATA.model_copy(update={"effects": [other if e is row else e for e in DATA.effects]})
            now = skill_cards.skill_card(sim.state, data, skill)
            assert now is not None and cards.as_text(now) != says(sim, skill).replace(" %", "\u00a0%"), (
                skill,
                key,
            )


def test_the_class_rules_keep_the_old_marching_song() -> None:
    state = GameState(level=1, stats=somebody().stats)
    made = skill_cards.skill_card(state, DATA, "marching_song")
    assert made is not None
    assert "You then make a second move" in cards.as_text(made) and "run away" not in cards.as_text(made)


@pytest.mark.parametrize("outcome", ALL)
def test_mark_with_light_as_its_card_says(force: Any, outcome: Outcome) -> None:
    sim = facing("mark_with_light", hits=30)
    words = says(sim, "mark_with_light")
    assert f"The foe you choose loses {ONE} HP." in words and "glows for the next 3 turns" in words
    assert "The foe glows for the next 3 turns" in choice(sim, "attack", "mark_with_light")
    force(outcome)
    assert struck(attack(sim, "mark_with_light")) == {TOP: 2, HIT: 1, COST: 1, MISS: 0}[outcome]
    seen = []
    for _ in range(4):
        seen.append(bonus(sim, "attack", "f1"))
        sim.state.wounds = 0
        attack(sim)
    assert seen == ([10, 10, 10, 0] if outcome in (TOP, HIT) else [0] * 4)
    assert "get 10 more chances" in words


@pytest.mark.parametrize("outcome", ALL)
def test_unseen_by_one_as_its_card_says(force: Any, outcome: Outcome) -> None:
    sim = facing("unseen_by_one", hits=30)
    words = says(sim, "unseen_by_one")
    assert "for 3 turns (this turn and the next 2)" in words and f"loses {ONE} more HP" in words
    assert "You don't roll for it" in choice(sim, "flee", "unseen_by_one")
    assert "still attacks you" not in choice(sim, "flee", "unseen_by_one")  # It can't see the character.
    done = move(armed(sim), move="flee", skill="unseen_by_one", target="f1")
    assert not of(done["events"], "check_resolved") and not damage(done["events"])
    for _ in range(2):
        assert blow(sim) == 0
        move(armed(sim), move="guard")
    assert blow(sim)
    sim = facing("unseen_by_one", hits=30)
    move(armed(sim), move="flee", skill="unseen_by_one", target="f1")
    force(outcome)
    assert struck(attack(sim)) == {TOP: 3, HIT: 2, COST: 1, MISS: 0}[outcome]
    assert blow(sim)  # Hit or miss, it sees the character again.


def test_do_no_harm_as_its_card_says(force: Any) -> None:
    sim = facing("do_no_harm", hits=30)
    words = says(sim, "do_no_harm")
    assert "misses 1 time in 2" in words and "10 more chances" in words and "Uses: Once a fight." in words
    force(MISS)  # Whatever the block's roll was.
    guard(sim, "do_no_harm")
    assert bonus(sim, "settle", "f1") == 10
    force(HIT)
    attack(sim)
    assert bonus(sim, "settle", "f1") == 0


def test_final_mercy_as_its_card_says() -> None:
    sim = facing("final_mercy", hits=2)
    words = says(sim, "final_mercy")
    assert "elite" in words and "Triumph or a Success" in words
    the(sim).foes[0].threat = "standard"
    aim = {"move": "attack", "target": "f1", "skill": "final_mercy", "stat": "resolve"}
    assert f"{ONE} HP or less left" in words and f"{ONE} HP or less" in no(sim, "fight_move", **aim)
    the(sim).foes[0].hits_left, sim.state.wounds = 1, 30
    heals = next(int(w) for w in words.split("You heal ")[1].split() if w.isdigit())
    done = attack(sim, "final_mercy")
    assert not of(done["events"], "check_resolved") and not sim.state.fight
    assert next(e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal") == heals


@pytest.mark.parametrize("outcome", ALL)
def test_move_by_thought_as_its_card_says(force: Any, outcome: Outcome) -> None:
    sim = facing("move_by_thought", hits=30)
    words = says(sim, "move_by_thought")
    assert "is Disarmed this turn" in words and "whatever you roll" in words
    force(outcome)
    done = guard(sim, "move_by_thought", "f1")
    assert [c["condition"] for c in of(done["events"], "condition_applied")] == ["disarmed"]
    assert not the(sim).foes[0].conditions.get("disarmed")
    assert "as much as a chair" in words
    out = awake("move_by_thought")
    assert not of(do(out, "cast", **used("move_by_thought", "a cup"))["events"], "check_resolved")


def test_marching_song_as_its_card_says() -> None:
    sim = facing(hits=30)
    sim.state.skills["marching_song"] = 1
    words = says(sim, "marching_song")
    assert "second move this turn" in words and "run away, it always works" in words
    assert "it always works" in choice(sim, "flee", "marching_song")
    first = move(armed(sim), move="flee", skill="marching_song")
    assert first["result"]["second_move"] and not damage(first["events"])
    second = move(armed(sim), move="flee")
    assert not of(second["events"], "check_resolved") and sim.state.fight is None


def test_big_finish_as_its_card_says(force: Any) -> None:
    """With a verse and none, on the first Failure that has one."""
    sim = facing("big_finish", "bring_it_home", "resounding_chorus", hits=30)
    words = says(sim, "big_finish")
    assert "rolls again" not in words and "you roll again, and the new result counts" in words
    force(MISS)
    guard(sim, "big_finish")
    the(sim).counts["verse"] = 0
    assert "second" not in of(attack(sim)["events"], "check_resolved")[0]
    sim.state.wounds = 0
    sim.emit("count_changed", {"count": "verse", "to": 3, "tag": "set by the test"})
    force(MISS, COST)
    [check] = of(attack(sim)["events"], "check_resolved")
    assert check["outcome"] == "success_at_cost" and not the(sim).counts.get("verse")


def test_lend_luck_as_its_card_says(force: Any) -> None:
    sim = facing("lend_luck", hits=30)
    assert "Your next 2 rolls in this fight are each rolled twice" in says(sim, "lend_luck")
    force(MISS)
    assert "second" not in of(guard(sim, "lend_luck")["events"], "check_resolved")[0]
    rolls = []
    for _ in range(3):
        sim.state.wounds = 0
        rolls.append("second" in of(attack(sim)["events"], "check_resolved")[0])
    assert rolls == [True, True, False]


@pytest.mark.parametrize("outcome", ALL)
def test_boil_the_blood_as_its_card_says(force: Any, outcome: Outcome) -> None:
    sim = facing("boil_the_blood", foes=(BRUTE,), hits=30)
    words, foe = says(sim, "boil_the_blood"), the(sim).foes[0]
    assert f"For 3 turns (this turn and the next 2), the foe loses {ONE} HP" in words and "25 % more" in words
    assert "loses no HP and now loses HP when it attacks" in choice(sim, "attack", "boil_the_blood")
    whole, lost = blow(sim), []
    foe.conditions["bleeding"] = 1
    force(outcome)
    done, clean = attack(sim, "boil_the_blood"), outcome in (TOP, HIT)
    assert damage(done["events"])  # It still attacks in the turn the skill is used.
    lost.append(sum(h["hits"] for h in of(done["events"], "foe_hit") if h["source"] != "bleeding"))
    for _ in range(3):
        sim.state.wounds, left = 0, foe.hits_left
        assert blow(sim) == (whole * 125 // 100 if clean and len(lost) < 3 else whole)
        move(armed(sim), move="guard")
        lost.append(left - foe.hits_left)
    assert lost == ([1, 1, 1, 0] if clean else [0] * 4)


def test_the_three_for_outside_a_fight_as_their_cards_say() -> None:
    sim = awake("hidden_room", "spirit_helper", "host_a_teacher")
    room, helper, teacher = (says(sim, i) for i in ("hidden_room", "spirit_helper", "host_a_teacher"))
    assert "up to 4 people" in room and "Uses: Once a day." in room and "not in a rift" in room
    assert "for 24 hours" in helper and "15 more chances" in teacher and "for 7 days" in teacher
    for skill, target in (("hidden_room", "here"), ("spirit_helper", "help"), ("host_a_teacher", "thief")):
        done = do(sim, "cast", **used(skill, target))
        assert not of(done["events"], "check_resolved")
    notes, now = sim.state.skill_notes, sim.state.minutes
    assert 12 * 60 <= notes["hidden_room"]["until"] - now < 36 * 60
    assert notes["spirit_helper"]["until"] - now == 24 * 60
    assert (
        dict(own.check_bonuses(sim.state, DATA, own.Check(None, None, None, "stealth")))["Host a Teacher"]
        == 15
    )
    rest(sim)
    assert notes["host_a_teacher"]["thief_back"] == sim.state.day + 7


def test_the_fight_choice_of_a_whole_card_is_the_card_itself() -> None:
    """Nothing in it is worked out for this fight, so it says what the skill's card does."""
    for skill in WHOLE:
        sim = facing(*([] if skill == "marching_song" else [skill]))
        sim.state.skills[skill] = 1
        made = skill_cards.skill_card(sim.state, DATA, skill)
        assert made is not None
        text = choice(sim, "flee" if skill in ("unseen_by_one", "marching_song") else "attack", skill)
        assert all(cards.plain(line).replace("\u00a0", " ") in text for line in made["does"])
        assert "- In a fight." not in text  # Nothing a choice in a fight has to say.
