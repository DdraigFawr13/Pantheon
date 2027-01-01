"""MF20.S5 (D-266): skill cards say which stat they roll, no card says a thing twice, a path's skill says
whether you carry its path, an odds card gives the right reason, and a new affinity gets a card of its own."""

import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import affinity, offers, own_paths, preview
from pantheon.engine.checks import par
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import rolled_stat
from pantheon.ui.cli import cards, skill_cards, tide_cards, woke_cards
from tests.engine.test_affinity_rite import made
from tests.test_level_page_d256 import happens, screen
from tests.test_odds_keep_their_word_d242 import ask, check, scene
from tests.test_rules_cards import DATA, check_text, somebody
from tests.test_session import SUGGEST, Game
from tests.test_skill_cards import facing, use
from tests.test_table_page import TABLE_PAGE, _create, _page_function, _screen

ROWS = {s.id: s for s in DATA.skills}
STAT_OF = DATA.affinity_rules.stat_of
PAGE = TABLE_PAGE.read_text(encoding="utf-8")


def card(state: GameState, skill: str) -> cards.Card:
    made = skill_cards.skill_card(state, DATA, skill)
    assert made is not None, skill
    return made


def fact(state: GameState, skill: str, name: str) -> str | None:
    said = dict(card(state, skill)["facts"]).get(name)
    return None if said is None else cards.plain(said).replace("\u00a0", " ")


# The stat a skill rolls ---------------------------------------------------------------------------------


def test_nar04_every_card_with_a_roll_names_the_stat_the_engine_rolls() -> None:
    state, seen = somebody(), 0
    for skill in (s for s in DATA.skills if skill_cards.skill_card(state, DATA, s.id)):
        said = fact(state, skill.id, skill_cards.ROLLS)
        if "rolls" not in card(state, skill.id):
            assert said is None or said.startswith("Outside a fight, "), skill.id
            continue
        assert said is not None, skill.id
        if skill.id in ("mana_blade", "conjure_weapon"):
            for technique in ("agility", "vigor"):
                assert rolled_stat(state, DATA, skill.id, technique, "attack") == technique
                assert technique.capitalize() in said
            assert "Intellect adds" in said
            seen += 1
        elif any(a in STAT_OF for a in skill.affinities):
            stat = rolled_stat(state, DATA, skill.id, "vigor")
            assert f"{stat.capitalize()}. Yours is {state.stats[stat]}." in said, (skill.id, said)
            seen += 1
        else:
            assert "the stat that fits how you use it" in said, (skill.id, said)
    assert seen > 500


def test_nar04_a_card_follows_the_stat_not_the_best_one() -> None:
    """The playtest's own case: Water's skills roll one stat, whatever the character is best at."""
    skill = next(
        s.id for s in DATA.skills if list(s.affinities) == ["tide"] and "rolls" in card(somebody(), s.id)
    )
    mine = STAT_OF["tide"]
    state = somebody()
    state.stats = {s: 60 for s in state.stats} | {mine: 11}
    said = fact(state, skill, skill_cards.ROLLS)
    assert said == f"{mine.capitalize()}. Yours is 11. All Water skills use it."


def test_nar04_a_joined_skill_says_which_of_its_two_stats_it_takes() -> None:
    skill = next(
        s for s in DATA.skills
        if s.joins and len({STAT_OF[a] for a in s.affinities}) == 2 and "rolls" in card(somebody(), s.id)
    )  # fmt: skip
    one, two = (STAT_OF[a] for a in skill.affinities)
    for high, low in ((one, two), (two, one)):
        state = somebody()
        state.stats |= {high: 40, low: 10}
        said = fact(state, skill.id, skill_cards.ROLLS)
        assert said is not None and said.startswith(f"{high.capitalize()}. Yours is 40.")
        assert "the higher of two stats" in said and low.capitalize() in said


def test_nar04_the_class_rules_let_the_narrator_pick_so_a_card_names_no_stat() -> None:
    state = somebody(ruleset="classes", affinities={})
    assert not affinity.on(state)
    made = [skill_cards.skill_card(state, DATA, s.id) for s in DATA.skills]
    assert not [c for c in made if c and skill_cards.ROLLS in dict(c.get("facts", []))]


# Words --------------------------------------------------------------------------------------------------


def test_game04_no_skill_card_says_a_line_twice() -> None:
    for skill in DATA.skills:
        if made := skill_cards.skill_card(somebody(), DATA, skill.id):
            whole = Counter(cards.plain(line) for line in made["does"])
            assert max(whole.values(), default=0) < 2, (skill.id, whole.most_common(1))
            told = " ".join(cards.plain(line) for line in made["does"])
            assert told.count("If the foe is blocking, that doesn't protect it.") < 2, skill.id


def test_game04_two_equal_bonuses_are_one_line_of_both() -> None:
    """The engine adds both, so the card says their sum."""
    skill = "x_skinchanger_thick_fur"
    acts = [e for i in ROWS[skill].effects if (e := DATA.effect_of(i)) and e.kind == "bonus"]
    assert len(acts) > 1
    assert len(card(somebody(), skill)["does"]) < len(acts) + 1


def test_game04_turn_the_tide_says_when_to_use_each_side() -> None:
    state = somebody()
    made = card(state, "turn_the_tide")
    check_text(made, state)
    assert set(tide_cards.WRITTEN) == {"turn_the_tide"}
    told = cards.as_text(made)
    assert "save up water" in told and "You carry the path" not in told
    path = own_paths.path_of(DATA, ROWS["turn_the_tide"])
    assert path is not None
    state.skills, state.own_carried = {i: 1 for i in path.skills}, [path.id]
    assert "You carry the path" in cards.as_text(card(state, "turn_the_tide"))


def test_game04_turn_the_tide_does_what_its_card_says() -> None:
    """Its first use saves water, its second spends it."""
    sim = facing("turn_the_tide")
    names = []
    for _ in range(2):
        use(sim, "turn_the_tide", None)
        names.append(repr([p for t, p in sim.events if t.startswith("effect")][-1]))
    assert names[0] != names[1]


# A path's skill -----------------------------------------------------------------------------------------


def pathed() -> tuple[Any, Any, str]:
    """An affinity's two paths that shut each other out, and a skill that needs the first."""
    for path in DATA.own_things:
        other = next((t for t in DATA.own_things if t.affinity == path.affinity and t.id != path.id), None)
        needs = [
            i for i in path.skills if i not in path.older and skill_cards.skill_card(somebody(), DATA, i)
        ]
        if other and needs and own_paths.is_open(knows(), DATA, other):
            return path, other, needs[0]
    raise AssertionError("no such path")


def knows(*skills: str) -> GameState:
    return somebody(skills={i: 1 for i in skills})


def test_game04_a_path_skill_says_what_learning_it_does_to_the_other_path() -> None:
    path, other, skill = pathed()
    said = fact(knows(), skill, "Path")
    assert said is not None and "You start this path when you learn the skill" in said
    assert (
        f"You then can't learn skills of {DATA.affinities.label(path.affinity)}'s other path, {other.name}"
        in said
    )
    after = knows(skill)
    after.own_carried = [path.id]
    assert not own_paths.is_open(after, DATA, other)  # What it says is so.
    now = fact(after, skill, "Path")
    assert (
        now is not None and "You carry this path, so you can use the skill." in now and "You then" not in now
    )


def test_game04_a_path_skill_says_when_two_others_are_carried() -> None:
    path, _, skill = pathed()
    others: list[Any] = []
    for t in DATA.own_things:
        if t.affinity != path.affinity and t.affinity not in {o.affinity for o in others}:
            others.append(t)
    state = knows(*(o.skills[0] for o in others[: own_paths.CARRIED]))
    state.own_carried = [o.id for o in others[: own_paths.CARRIED]]
    assert len(own_paths.carried(state, DATA)) == own_paths.CARRIED
    said = fact(state, skill, "Path")
    assert said is not None and f"You carry {own_paths.CARRIED} others now" in said


# The odds card ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("value", "told"), [(19, True), (35, False), (60, False)])
def test_nar04_a_low_stat_says_why_it_takes_away(value: int, told: bool) -> None:
    sim = scene()
    sim.state.stats["presence"] = value
    says = preview.modifier(sim.state, DATA, check("presence")).says
    want = f"Presence takes some away because {value} is under {par(1)}, which is usual at Tier 1."
    assert (want in says) is told


def test_nar08_a_harder_idea_does_not_borrow_the_easy_ones_reason() -> None:
    """The scene's reason says why the offered way was easy, so it can't be why the player's is hard."""
    easy = {"label": "Cross the ford", "check": check("agility", sign="the stones are dry")}
    sim = scene(easy)
    same = ask(sim, check("agility", "hard", sign="the stones are dry"), "Cross the ford, but carrying Ilse")
    assert same is not None
    told = preview.preview_text(sim.state, DATA, same)
    assert "What you added makes this harder than what the scene offered" in told
    assert "stones are dry" not in told and preview.NOT_SEEN not in told
    own = ask(sim, check("agility", "hard", sign="she weighs a lot"), "Cross the ford, but carrying Ilse")
    assert own is not None and own[offers.CHANGED]
    assert "She weighs a lot." in preview.preview_text(sim.state, DATA, own)


# A new affinity -----------------------------------------------------------------------------------------


def woke(name: str, reason: str = "shard", **more: Any) -> tuple[str, dict[str, Any]]:
    return "affinity_woke", {"affinity": name, "value": 11, "rank": 1, "reason": reason, **more}


def wakes(sim: Simulation) -> None:
    rare = next(a for a in DATA.affinities.basic if a not in sim.state.affinities)
    sim.emit(*woke(rare))


def test_game04_a_new_affinity_gets_a_card(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    assert game("create", "--name", "Wren", "--quick", "vigor")[0] == 0
    assert game("begin")[0] == 0
    assert game.narrate("The stair goes down.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    had = set(game.state()[0].affinities)
    assert screen(game)["awoke"] == []  # The rite has the rolls card.
    happens(game, wakes)
    (name,) = set(game.state()[0].affinities) - had
    (made,) = screen(game)["awoke"]
    assert made["name"] == DATA.affinities.label(name) and made["about"]
    told = " ".join(made["lines"])
    assert f"Its skills use your {STAT_OF[name].capitalize()}." in told
    assert "Teachers in towns" in told


def test_game04_the_card_says_how_the_first_skill_comes() -> None:
    sim = made()
    state = sim.state
    name = next(a for a in DATA.affinities.basic if a not in state.affinities)
    sim.emit(*woke(name, mix="Stormglass"))
    events = sim.events[-1:]

    def last(at: int) -> str:
        return str(woke_cards.cards(state, DATA, events)[0]["lines"][at])

    assert last(-1) == "Your mix has a new name: Stormglass."
    state.one_start = True
    assert last(2).startswith("After your next full rest you can choose your first")
    mine = next(s for s in DATA.skills if list(s.affinities) == [name])
    state.skills[mine.id] = 1
    assert last(2).startswith(f"You already have {mine.name}.")
    assert woke_cards.cards(state, DATA, [woke(name, "rite")]) == []
    state.dead = True
    assert woke_cards.cards(state, DATA, events) == []


def test_game04_the_page_draws_the_card_and_clears_it() -> None:
    assert "renderAwoke(s.awoke || [])" in _page_function(PAGE, "render")
    assert '"awoke"' in _page_function(PAGE, "clearCharacter")
    assert PAGE.index('id="story"') < PAGE.index('id="awoke"') < PAGE.index('id="levelup"')


def test_game04_the_setup_and_the_rolls_say_which_stat_an_affinity_uses(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    for _, does in _screen(game, tmp_path)["setup"]["affinity_words"].values():
        assert re.search(r"Its skills use (Vigor|Agility|Intellect|Resolve|Presence)\.$", does), does
    for row in _create(game, tmp_path, "--ruleset", "affinity")["rolled"]["affinities"]:
        assert row["learns"].startswith("Its skills use your "), row


# The reroll's line --------------------------------------------------------------------------------------


def test_nar04_a_reroll_in_view_changes_the_ledgers_line_too(tmp_path: Path, capsys: Any) -> None:
    first = _create(Game(tmp_path, capsys), tmp_path, "--ruleset", "affinity")
    (line,) = [x for x in first["ledger"] if "The Ledger reads: " in x]
    assert re.search(r"The Ledger reads: [^.]*", line)  # What the page's own pattern swaps.
    drawn = _page_function(PAGE, "render")
    assert "The Ledger reads: )[^.]*" in drawn and drawn.index("openStart(s)") < drawn.index("riteLine")
