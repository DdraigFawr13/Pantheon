"""D-240, MF13.S1: words and counts on cards that exist. No rule outcome changes."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import combat, jobs, own, preview
from pantheon.engine.checks import Outcome
from pantheon.engine.state import EventRecord, GameState, Job, xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.storage.db import Database
from pantheon.ui.cli import cards, fight_cards, skill_cards, tier_cards
from pantheon.ui.cli.app import ledger_lines, pick_place
from tests.engine import one_talent
from tests.engine.test_jobs import JOBS, Play, _play, give, job_check
from tests.engine.test_magic import force
from tests.engine.test_promises import again, runed
from tests.test_rules_cards import DATA, check_text, somebody
from tests.test_session import Game, _screen, game
from tests.test_skill_cards import CANON, facing, foe
from tests.test_trial_d233 import due

__all__ = ["_play", "force", "game"]  # Fixtures, imported so pytest finds them here.


# held-spell: the card of a stored spell let go -------------------------------------------------------------

BOLT = "rime_dart"
STRIKE = next(s.id for s in DATA.skills if s.affinity and s.form == "strike" and s.pool == "mana")
WARD = next(s.id for s in DATA.skills if s.affinity == "frost" and s.form in ("ward", "guard"))


def stored(skill: str, *foes: Any, **more: Any) -> Simulation:
    sim = facing(skill, *foes, **more)
    one_talent.hold(sim.state, "spell_in_hand")
    sim.state.held_spell = skill
    return sim


def let_go(skill: str, move: str = "attack", target: str | None = "f1") -> dict[str, Any]:
    return {"move": move, "skill": skill, "target": target, "stat": "intellect", "talent": True}


def card_of(sim: Simulation, check: dict[str, Any]) -> cards.Card:
    made = fight_cards.fight_card(sim.state, CANON, check)
    assert made is not None
    check_text({**made, "lead": "A."}, sim.state)
    return made


def said(made: cards.Card) -> str:
    return cards.as_text(made).replace("\u00a0", " ")


@pytest.mark.parametrize("intent", ["strike", "guard"])
@pytest.mark.parametrize("skill", [BOLT, STRIKE])
def test_d240_a_stored_attack_says_the_hp_it_then_takes(skill: str, intent: str) -> None:
    sim = stored(skill, foe(1, intent), foe(2))
    text = said(card_of(sim, let_go(skill)))
    assert "You don't roll for it" in text and "You make your own move this turn as well" in text
    done = apply_tool(sim, "fight_move", let_go(skill))
    assert done.accepted, done.reason
    lost = sum(p["damage"] for t, p in sim.events if t == "foe_hit" and p["foe"] == "f1")
    assert f"Foe 1 loses {lost} HP" in text if lost else "Foe 1 loses no HP" in text
    assert ("Foe 1 is blocking this turn." in text) is (intent == "guard" and skill == BOLT)
    assert "Foe 2 can still attack you" in text
    assert not [p for t, p in sim.events if t == "condition_applied"]  # As the card says: nothing else.
    assert "Nothing else happens" in text


def test_d240_a_stored_attack_counts_none_of_its_other_effects() -> None:
    sim = stored("all_teeth", foe(), counts={"icicle": 2})  # On its own roll it throws the icicles too.
    text = said(card_of(sim, let_go("all_teeth")))
    assert apply_tool(sim, "fight_move", let_go("all_teeth")).accepted
    lost = sum(p["damage"] for t, p in sim.events if t == "foe_hit")
    assert lost and f"Foe 1 loses {lost} HP" in text and "icicle" not in text


def test_d240_a_stored_attack_that_ends_the_fight_promises_no_move_after_it() -> None:
    text = said(card_of(stored(BOLT, foe(hits=1)), let_go(BOLT)))
    assert "No foe is left." in text and "your own move" not in text


def test_d240_a_stored_guard_has_no_line_that_hangs_on_a_roll() -> None:
    made = card_of(stored(WARD), let_go(WARD, "guard", None))
    text = said(made)
    assert "rolls" not in made and "roll a Failure" not in text and "on any roll" not in text
    assert "You don't roll for it" in text and "You make your own move this turn as well" in text


def test_d240_the_same_attack_not_stored_keeps_its_results() -> None:
    assert "rolls" in card_of(stored(BOLT), {**let_go(BOLT), "talent": False})


# odds-target: whose odds they are --------------------------------------------------------------------------


def attack(target: str = "f1", **more: Any) -> dict[str, Any]:
    return {"move": "attack", "target": target, "stat": "vigor", **more}


def test_d240_odds_name_their_foe_and_the_others_where_they_differ() -> None:
    sim = facing(None, foe(), foe(2).model_copy(update={"tier": 3}), foe(3))
    odds = {t: check_preview(sim.state, DATA, attack(t)).words for t in ("f1", "f2", "f3")}
    assert odds["f1"] == odds["f3"] != odds["f2"]  # Else this shows nothing.
    assert fight_cards.whose_odds(sim.state, DATA, attack()) == f" against Foe 1; {odds['f2']} against Foe 2"
    assert (
        fight_cards.whose_odds(sim.state, DATA, attack("f2"))
        == f" against Foe 2; {odds['f1']} against Foe 1 and Foe 3"
    )


def test_d240_a_named_second_foe_is_in_the_card_and_keeps_its_odds() -> None:
    two = next(
        s.id
        for s in DATA.skills_on(True)
        if s.affinity and s.form == "bolt" and combat.further_targets(facing(s.id).state, DATA, s)
    )
    sim = stored(two, foe(), foe(2), foe(3).model_copy(update={"tier": 3}))
    check = {**let_go(two), "also": ["f3"]}
    text = said(card_of(sim, check))
    done = apply_tool(sim, "fight_move", check)
    assert done.accepted, done.reason
    for n in (1, 2, 3):
        lost = sum(p["damage"] for t, p in sim.events if t == "foe_hit" and p["foe"] == f"f{n}")
        assert (f"Foe {n} loses {lost} HP" in text) is bool(lost), (n, lost, text)
    rolled = facing(two, foe(), foe(2), foe(3).model_copy(update={"tier": 3}))
    assert " against Foe 3" in fight_cards.whose_odds(rolled.state, DATA, {**check, "talent": False})


def test_d240_after_an_ambush_a_stored_attack_names_nobody_who_can_attack() -> None:
    sim = stored(BOLT)
    assert sim.state.fight is not None
    sim.state.fight.ambush = True
    assert sim.state.fight.caught
    assert "can still attack you" not in said(card_of(sim, let_go(BOLT)))


def test_d240_odds_name_no_foe_where_there_is_nothing_to_tell() -> None:
    assert fight_cards.whose_odds(facing(None).state, DATA, attack()) == " against Foe 1"  # All the same.
    assert fight_cards.whose_odds(facing(None, foe()).state, DATA, attack()) == ""
    assert fight_cards.whose_odds(facing(None).state, DATA, {"move": "guard", "stat": "vigor"}) == ""
    assert fight_cards.whose_odds(stored(BOLT).state, DATA, let_go(BOLT)) == ""  # It never rolls.
    assert fight_cards.whose_odds(somebody(), DATA, attack()) == ""


# job-warning -----------------------------------------------------------------------------------------------


def terms(job: Job) -> dict[str, Any]:
    difficulty = "hard" if job.hard else "routine"
    return {"stat": "vigor", "difficulty": difficulty, "challenge_tier": job.tier, "job": job.id}


def test_d240_a_job_counts_its_failed_rolls_and_warns_before_the_last(play: Play) -> None:
    job = give(play, "puzzle")
    assert JOBS.misses == 3 and jobs.missed_words(play.state, DATA, job.id) == ""
    seen = []
    for _ in range(2):
        assert preview.LAST_CHANCE not in preview.preview_text(play.state, DATA, terms(job))
        job_check(play, job, Outcome.FAILURE)
        play.commit()
        seen.append(jobs.missed_words(play.state, DATA, job.id))
    assert seen == [
        "1 failed roll so far; 2 more and you lose this job",
        "2 failed rolls so far; one more and you lose this job",
    ]
    assert preview.preview_text(play.state, DATA, terms(job)).startswith(preview.LAST_CHANCE)
    assert any("2 checks failed (1 more ends it)" in line for line in jobs.lines(play.state, DATA))
    assert jobs.missed_words(play.state, DATA, None) == ""
    job_check(play, job, Outcome.FAILURE)
    play.commit()
    assert not play.state.jobs  # As the words said.


def _job(game: Game, missed: int) -> Job:
    """A puzzle job held in the open save, with this many failed checks."""
    play = Play()
    job = give(play, "puzzle", "F").model_copy(update={"missed": missed})
    state, _ = game.state()
    hook = {"id": 900, "turn": 1, "description": "A job", "due_condition": "when it is done", "job": job.id}
    region = str(state.region)
    events: list[EventRecord] = [
        ("hook_registered", hook),
        (
            "board_posted",
            {
                "region": region,
                "town": "Cinder Ford",
                "day": state.day,
                "jobs": [job.model_dump(mode="json")],
            },
        ),
        ("job_taken", {"job": job.id, "region": region, "hook_id": 900, "deadline_day": state.day + 9}),
    ]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    return job


@pytest.mark.parametrize("missed", [1, 2])
def test_d240_only_a_check_that_could_lose_the_job_waits_for_the_player(
    game: Game, tmp_path: Path, missed: int
) -> None:
    game.started()
    job = _job(game, missed)
    assert any("and you lose this job)" in line for line in _screen(game, tmp_path)["hooks"])
    assert game("begin", "I look again")[0] == 0
    code, out = game("tool", "request_check", json.dumps({**terms(job), "stakes": "the job"}))
    assert code == 0, out
    waiting = _screen(game, tmp_path).get("preview")
    if missed == 2:
        assert waiting and preview.LAST_CHANCE in waiting["text"], out
    else:
        assert not waiting, out  # A Routine check still rolls at once.


@pytest.mark.parametrize("missed", [1, 2])
def test_d240_a_choice_that_could_lose_the_job_waits_though_its_odds_were_shown(
    game: Game, tmp_path: Path, missed: int
) -> None:
    game.started()
    job = _job(game, missed)
    pick = {"label": "Try the lock", "check": {**terms(job), "stakes": "the job"}}
    assert game("begin", "I look at the lock")[0] == 0
    assert game.narrate("The lock waited. <<ODDS 1>>")[0] == 0
    actions = [pick, {"label": "Walk away"}, {"label": "Knock", "cost": "it may wake"}]
    code, out = game("tool", "suggest_actions", json.dumps({"actions": actions}))
    assert code == 0 and "Rejected" not in out, out
    code, out = game("commit")
    assert code == 0, out
    code, out = game("begin", "--option", "1")
    assert code == 0, out
    waiting = _screen(game, tmp_path).get("preview")
    assert bool(waiting) is (missed == 2), out
    if waiting:
        assert preview.LAST_CHANCE in waiting["text"]


# trial-ready, tailwind, pick-count, small-words ------------------------------------------------------------


def test_d240_the_card_before_a_trial_says_first_what_can_no_longer_be_done() -> None:
    does = tier_cards.before_trial(due(), DATA)["about"]["does"]
    assert does[0] == tier_cards.GET_READY and "can't rest" in does[0] and "back off now" in does[0]


def test_d240_a_move_that_only_gives_a_second_move_says_what_it_is_for() -> None:
    state = somebody(skills={"x_fistsworn_gale_step": 1}, affinities={"wind": 1}, created=True)
    made = skill_cards.skill_card(state, DATA, "x_fistsworn_gale_step")
    assert made is not None
    check_text(made, state)
    text = said(made)
    assert "It is not an attack" in text and "By itself it gains you nothing" in text
    assert "It is made to be changed" in text
    named = text.split("such as ")[1].split(". You get")[0].split(" or ")
    assert {n for part in named for n in part.split(", ")} <= {
        e.name for e in DATA.effects if e.affinity == "wind"
    }


def offered(turn: int, count: int = 1) -> list[dict[str, Any]]:
    return [{"type": "skill_offered", "turn": turn, "payload": {}}] * count


def test_d240_skill_picks_that_come_together_are_counted() -> None:
    def left(n: int) -> GameState:
        return somebody(skill_offers=[["a", "b"]] * n)

    log = [*offered(3), *offered(37, 4)]
    assert [pick_place(left(n), log) for n in (4, 3, 2, 1)] == [f" ({n} of 4)" for n in (1, 2, 3, 4)]
    assert pick_place(left(1), offered(3)) == "" == pick_place(left(1), []) == pick_place(left(0), log)
    cleared = [*log, {"type": "skill_offers_cleared", "turn": 40, "payload": {}}, *offered(37, 2)]
    assert pick_place(left(2), cleared) == " (1 of 2)"


def test_d240_a_full_bar_in_a_fight_says_when_the_level_comes() -> None:
    full = xp_to_next(9)
    state = facing(None).state
    state.level, state.xp = 9, full
    assert "level up after this fight" in tier_cards.after_fight(state)
    state.xp = full - 1
    assert tier_cards.after_fight(state) == ""
    state.level, state.xp = 10, xp_to_next(10)  # Its Trial comes first: `past_full` says so.
    assert tier_cards.after_fight(state) == "" and tier_cards.past_full(state)
    assert tier_cards.after_fight(somebody(level=9, xp=full)) == ""


@pytest.mark.parametrize(
    ("skill", "first", "second"),
    [
        ("x_runesmith_rune_of_edge", "attacks left", "attack left"),
        ("y_storm_rune", "attacks on you left", ""),
    ],
)
def test_d240_a_rune_counts_down_what_it_has_left(force: Any, skill: str, first: str, second: str) -> None:
    sim = runed(skill)

    def tag() -> str:
        return next((t for t in own.chips(sim.state, DATA) if "Rune" in t), "")

    counts = []
    force(Outcome.SUCCESS)
    for _ in range(4):
        counts.append(tag())
        again(sim)
    assert first in counts[0]
    numbers = [int(c.split(": ")[1].split()[0]) for c in counts if ":" in c]
    assert numbers == sorted(numbers, reverse=True)
    assert second in " ".join(counts)
    assert "yous" not in " ".join(counts)


def test_d240_loot_from_a_searched_place_has_its_name_not_its_id() -> None:
    pack: EventRecord = ("loot_granted", {"source": "cache:rat-nest pack"})
    rope: EventRecord = ("item_changed", {"item": "rope", "quantity": 1, "reason": "cache:rat-nest pack"})
    assert [cards.plain(line) for line in ledger_lines([pack, rope], DATA)] == [
        "[bold]Loot[/bold] from rat nest pack:",
        "+1 rope (rat nest pack)",
    ]
