"""Song's two paths: verses that must differ, and a note you hold (docs/specs/affinity-own.md J4; MP3.S9,
D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import song
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_joined import pair, with_
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of
from tests.engine.test_own import awake, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
VERSE = ("bring_it_home", "resounding_chorus")  # Without Sing a Verse no fight starts with one.
NOTE = ("hold_the_note", "let_it_ring")
SONGS = ("cracking_note", "right_note")
THREE = (*TWO, HOUND)


def play(sim: Simulation, how: str, skill: str | None = None, target: str = "f1") -> dict[str, Any]:
    """An attack on foes that strike, or a guard in which no blow comes."""
    sim.state.wounds = 30
    aim, intent = ({"target": target}, "strike") if how == "attack" else ({}, "guard")
    return move(armed(sim, intent), move=how, **aim, **({"skill": skill} if skill else {}))


def verses(sim: Simulation) -> int:
    return the(sim).counts.get("verse", 0)


def grown(sim: Simulation) -> int:
    return the(sim).counts.get("note", 0)


def setting(sim: Simulation, count: str, n: int) -> Simulation:
    sim.emit("count_changed", {"count": count, "to": n, "tag": "set by the test"})
    return sim


def healed(sim: Simulation, done: dict[str, Any]) -> list[int]:
    """The percents of HP given back."""
    percents = {-(-sim.state.max_hp * p // 100): p for p in (2, 4, 6)}
    return [percents[e["amount"]] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"]


# Verses that must differ ------------------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", [HIT, MISS])
def test_verse_rule(force: Any, outcome: Outcome) -> None:
    force(outcome)
    sim = facing(*VERSE, *SONGS, hits=30)
    done = play(sim, "attack", "cracking_note")
    assert verses(sim) == 1 and "Verses: 1 of 3" in ledger_lines(done["events"], DATA)
    assert done["result"]["summary"].count("Verses: 1 of 3") == 1
    play(sim, "attack", "cracking_note")
    assert verses(sim) == 1  # The same again.
    play(sim, "attack")
    play(sim, "attack", "cracking_note")
    assert verses(sim) == 1  # A turn without a song between changes nothing.
    for n, skill in ((2, "right_note"), (3, "cracking_note"), (3, "right_note")):
        play(sim, "attack", skill)
        assert verses(sim) == n


def test_sing_a_verse_always_adds_one_and_no_second(force: Any) -> None:
    force(HIT)
    sim = facing("pick_a_verse", *VERSE, *SONGS, hits=30)
    assert verses(sim) == 1  # As today: held with what builds and what spends.
    play(sim, "guard", "pick_a_verse")
    assert verses(sim) == 2
    play(sim, "guard", "pick_a_verse")
    assert verses(sim) == 3
    setting(sim, "verse", 0)
    play(sim, "attack", "cracking_note")
    assert verses(sim) == 1


def test_only_a_songs_skill_counts(force: Any) -> None:
    force(HIT)
    sim = facing(*VERSE, "knotted_spite", *SONGS, hits=30)
    play(sim, "attack", "cracking_note")
    play(sim, "attack", "knotted_spite")
    play(sim, "attack", "cracking_note")
    assert verses(sim) == 1


def test_a_joined_skill_of_song_is_a_song(force: Any) -> None:
    """MP3.S11: it counts as both its affinities, the second one too."""
    force(HIT)
    skill = pair("t_storm_song", "storm", "song")
    sim = awake(skill.id, *VERSE, *NOTE, data=with_(skill))
    fight(sim, "strike", foes=(BRUTE,))
    the(sim).foes[0].hits_left = 30
    play(sim, "attack", skill.id)
    assert verses(sim) == 1


def test_a_turn_adds_one_verse_at_most(force: Any) -> None:
    force(HIT)
    sim = facing(*VERSE, *SONGS, "marching_song", hits=30)
    play(sim, "flee", "marching_song")
    done = play(sim, "attack", "cracking_note")
    assert verses(sim) == 1, done["result"]["summary"]
    play(sim, "attack", "cracking_note")
    assert verses(sim) == 1
    play(sim, "flee", "marching_song")  # Only the first of the two moves is a song.
    play(sim, "attack")
    assert verses(sim) == 2


def test_verse_skills_resounding_chorus(force: Any) -> None:
    force(HIT)
    sim = facing(*VERSE, *SONGS, hits=30, foes=THREE)
    for foe in the(sim).foes:
        foe.hits_left = 30
    setting(sim, "verse", 1)
    done = play(sim, "attack", "resounding_chorus")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 1, 0]  # A plain Uncommon Bolt.
    assert verses(sim) == 1
    setting(sim, "verse", 3)
    done = play(sim, "attack", "resounding_chorus")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 2, 1] and verses(sim) == 0
    setting(sim, "verse", 2)
    force(MISS)
    play(sim, "attack", "resounding_chorus")
    assert verses(sim) == 2


def test_the_choruses_add_no_verse_but_are_the_last_song(force: Any) -> None:
    force(HIT)
    sim = facing(*VERSE, *SONGS, hits=30)
    play(sim, "attack", "cracking_note")
    assert struck(play(sim, "attack", "bring_it_home")) == 2 and verses(sim) == 0
    play(sim, "attack", "cracking_note")
    assert verses(sim) == 1


# A note you hold --------------------------------------------------------------------------------------------


def test_note_rule(force: Any) -> None:
    force(MISS)
    sim = facing(*NOTE, *SONGS, hits=30)
    done = play(sim, "guard", "hold_the_note")  # Whatever the roll.
    assert "The character holds a note." in done["result"]["summary"]
    assert grown(sim) == 0 and healed(sim, done) == [] and "Holding a note" in own.chips(sim.state, DATA)
    why = no(sim, "fight_move", move="guard", stat="resolve", skill="hold_the_note")
    assert "you are holding a note already" in why
    for n, how in ((1, "attack"), (2, "guard"), (3, "attack"), (3, "attack")):
        done = play(sim, how)
        assert grown(sim) == n and healed(sim, done) == [2 * n]
    assert own.attack_bonuses(sim.state, DATA, "attack") == [("A Note You Hold", 15)]


@pytest.mark.parametrize("skill", ["cracking_note", "knotted_spite"])
def test_any_skill_ends_the_note(force: Any, skill: str) -> None:
    force(MISS)
    sim = facing(*NOTE, "cracking_note", "knotted_spite", hits=30)
    play(sim, "guard", "hold_the_note")
    play(sim, "attack")
    done = play(sim, "attack", skill)
    assert grown(sim) == 0 and healed(sim, done) == [] and "Holding a note" not in own.chips(sim.state, DATA)
    assert "The held note ends." in done["result"]["summary"]
    play(sim, "attack")
    assert grown(sim) == 0  # It has to be started again.


def test_a_skill_in_the_first_of_two_moves_ends_it_too(force: Any) -> None:
    force(HIT)
    sim = facing(*NOTE, "marching_song", hits=30)
    play(sim, "guard", "hold_the_note")
    play(sim, "attack")
    play(sim, "flee", "marching_song")
    play(sim, "attack")
    assert grown(sim) == 0 and not the(sim).own.get("holding")


def test_note_skills_let_it_ring(force: Any) -> None:
    force(HIT)
    sim = facing(*NOTE, hits=30)
    assert struck(play(sim, "attack", "let_it_ring")) == 1  # A plain Bolt.
    play(sim, "guard", "hold_the_note")
    for _ in range(3):
        play(sim, "guard")
    assert struck(play(sim, "attack", "let_it_ring")) == 1 + 3
    assert grown(sim) == 0 and not the(sim).own.get("holding")


# Together, and off ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("together", "more"), [(True, 1), (False, 0)])
def test_song_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch, together: bool, more: int) -> None:
    force(HIT)
    if not together:
        monkeypatch.setattr(song, "met", lambda state, data, affinity: False)
    sim = facing(*VERSE, *NOTE, hits=30)
    play(sim, "guard", "hold_the_note")
    assert verses(sim) == 1  # A Song skill, and not the last one.
    play(sim, "attack")
    assert grown(sim) == 1 and verses(sim) == 1 + more
    setting(setting(sim, "note", 3), "verse", 0)
    play(sim, "attack")
    assert verses(sim) == 0  # It has stopped growing.


def test_song_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing(*SONGS, hits=30)
    for skill in SONGS:
        play(sim, "attack", skill)
    assert not the(sim).own and not the(sim).own_words and not verses(sim)
