"""MF22.S8 (ENG-01, D-316): the moves on offer fit what the character is holding."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import foe_hp, in_hand, trials
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _die
from pantheon.engine.preview import shown_event, stamp_odds
from pantheon.engine.progression import carry_paths, pick_skill
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, equip_item, first_spell
from pantheon.narrator.assemble import due_lines, state_view
from pantheon.narrator.loop import SCRIBE_TOOLS, turn_tools
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.phone import CLOSED, shown_odds
from pantheon.ui.cli.skill_cards import skill_card
from pantheon.world.lookup import row_of
from tests.conftest import WORLD
from tests.engine.test_magic import DATA, force, move
from tests.engine.test_own import awake, facing
from tests.test_session import Game, _screen, _start_a_fight

__all__ = ["force"]
MAGIC = ("conjure_weapon", "mana_blade")
FLOOR = "on the wet floor by the stair"


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def armed(*skills: str, hits: int = 100) -> Simulation:
    """In a fight with a dagger in hand."""
    sim = facing(*skills, hits=hits)
    sim.state.inventory = {"dagger": 1}
    sim.state.equipped = {"weapon": "dagger"}
    return sim


def tell(sim: Simulation, now: str, where: str = FLOOR, said: str = "I drop my weapon") -> Any:
    sim.said = said
    return apply_tool(
        sim, "weapon_in_hand", {"now": now, "where": where if now not in ("back", "kept") else ""}
    )


def let_go(sim: Simulation, now: str = "dropped") -> None:
    done = tell(sim, now)
    assert done.accepted, done.reason


def why(sim: Simulation, tool: str, **args: Any) -> str:
    done = apply_tool(sim, tool, args)
    assert not done.accepted, done.data
    return done.reason or ""


def act(label: str, **fight: Any) -> dict[str, Any]:
    return {"label": label, "cost": "It is close", "fight": {"stat": "vigor", "target": "f1", **fight}}


BLOCK = {"label": "Brace on the stair", "fight": {"move": "guard", "stat": "vigor"}}
TALK = {"label": "Call for it to stop", "fight": {"move": "settle", "stat": "presence", "target": "f1"}}
PICK_UP = {"label": "Snatch it up again", "fight": {"move": "guard", "stat": "agility", "take_up": "it"}}
FISTS = act("Kick it in the knee", move="attack")


def menu(sim: Simulation, *actions: dict[str, Any]) -> Any:
    return apply_tool(sim, "suggest_actions", {"actions": list(actions)})


# The note: a dropped weapon's moves -------------------------------------------------------------------------


@pytest.mark.parametrize("skill", ["mana_blade", "cleave"])
def test_eng01_a_dropped_weapons_moves_are_not_offered_or_accepted_until_it_is_back(
    force: Any, skill: str
) -> None:
    force(Outcome.SUCCESS)
    sim = armed(skill)
    use = act("Strike with the skill", move="attack", skill=skill)
    let_go(sim)
    assert "needs a weapon in hand" in why(
        sim, "fight_move", move="attack", skill=skill, stat="vigor", target="f1"
    )
    done = menu(sim, use, TALK, PICK_UP)
    assert not done.accepted and "needs a weapon in hand" in done.reason
    assert menu(sim, FISTS, TALK, PICK_UP).accepted
    sim.suggested = False
    move(sim, move="guard", stat="agility", take_up="it")
    assert sim.state.equipped["weapon"] == "dagger" and sim.state.loose is None
    assert menu(sim, use, TALK, BLOCK).accepted
    move(sim, move="attack", skill=skill, stat="vigor", target="f1")


def test_eng01_the_hammer_of_the_note_comes_back_with_its_edge(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = armed(*MAGIC)
    move(sim, move="attack", skill="conjure_weapon", choice="hammer", target="f1")
    move(sim, move="attack", skill="mana_blade", target="f1")
    sharp = foe_hp.weapon(sim.state, DATA, edged=True)
    let_go(sim)
    s = sim.state
    assert s.conjured is None and not s.edge_attacks and s.equipped["weapon"] == "dagger"
    assert foe_hp.weapon(s, DATA, edged=True) < sharp
    done = menu(sim, act("Jerk the hammer up through it", move="attack"), TALK, BLOCK)
    assert not done.accepted and "out of the hand" in done.reason
    assert menu(sim, act("Cut with the dagger", move="attack", skill="mana_blade"), TALK, BLOCK).accepted
    again = GameState.model_validate_json(s.model_dump_json())
    assert again == s and again.loose is not None and again.loose.made
    move(sim, move="guard", stat="agility", take_up="it")
    assert s.conjured == "hammer" and s.edge_attacks == 2 and foe_hp.weapon(s, DATA, edged=True) == sharp


def test_eng01_bare_hands_lose_the_weapons_numbers_and_nothing_else(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = armed()
    held = foe_hp.weapon(sim.state, DATA, edged=True)
    let_go(sim, "thrown")
    assert held > 0 and foe_hp.weapon(sim.state, DATA, edged=True) == 0
    assert sim.state.inventory == {"dagger": 1}
    move(sim, move="attack", stat="vigor", target="f1")


def test_eng01_an_empty_hand_is_offered_a_way_to_a_weapon(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = armed()
    let_go(sim)
    done = menu(sim, FISTS, TALK, BLOCK)
    assert not done.accepted and "take_up: it" in done.reason
    sim.state.inventory["sword"] = 1
    draw = {
        "label": "Draw the other blade",
        "fight": {"move": "guard", "stat": "agility", "take_up": "sword"},
    }
    assert menu(sim, FISTS, TALK, draw).accepted
    move(sim, move="guard", stat="agility", take_up="sword")
    assert sim.state.equipped["weapon"] == "sword"
    assert in_hand.reachable(sim.state)  # The first still lies there.


def test_eng01_take_up_goes_with_a_plain_block_alone() -> None:
    sim = armed("cleave")
    sim.state.inventory["sword"] = 1
    guard = {"move": "guard", "stat": "agility"}
    assert "nothing to pick up" in why(sim, "fight_move", **guard, take_up="it")
    assert "a weapon in hand" in why(sim, "fight_move", **guard, take_up="sword")
    let_go(sim)
    assert "move guard" in why(sim, "fight_move", move="attack", target="f1", stat="vigor", take_up="it")
    for other in ("dagger", "axe of nowhere"):  # The one dagger is on the floor.
        assert "still carries" in why(sim, "fight_move", **guard, take_up=other)


# Who says so ------------------------------------------------------------------------------------------------


def test_eng01_in_a_fight_only_the_players_own_move_lets_go() -> None:
    sim = armed()
    assert "own move" in tell(sim, "dropped", said="I hit it again").reason
    assert "own move" in tell(sim, "taken", said="I drop my knife").reason
    assert "no digits" in tell(sim, "dropped", where="2 steps down").reason
    assert tell(sim, "kept", said="I hit it again").accepted and sim.state.equipped["weapon"] == "dagger"
    let_go(sim)
    assert "no weapon in hand" in tell(sim, "dropped").reason
    assert "player's move" in tell(sim, "back").reason


def test_eng01_outside_a_fight_the_story_gives_and_takes() -> None:
    sim = awake()
    sim.state.inventory, sim.state.equipped = {"dagger": 1}, {"weapon": "dagger"}
    let_go(sim, "taken")
    with pytest.raises(Exception, match="Get it back in the story"):
        equip_item(sim, "dagger")
    assert tell(sim, "back").accepted and sim.state.equipped["weapon"] == "dagger"
    let_go(sim)
    equip_item(sim, "dagger")  # Or with one tap on the page.
    assert sim.state.loose is None
    assert "a skill made" in tell(sim, "gone").reason


def test_eng01_a_made_weapon_that_is_let_go_for_good_is_gone() -> None:
    sim = awake(*MAGIC)
    sim.state.inventory, sim.state.equipped = {}, {}
    args = {"purpose": "other", "stat": "intellect", "challenge_tier": 0, "target": "hammer"}
    assert apply_tool(sim, "cast", {**args, "skill": "conjure_weapon"}).accepted
    assert tell(sim, "gone", where="").accepted
    assert sim.state.conjured is None and sim.state.loose is None
    assert "needs a weapon" in why(sim, "cast", **{**args, "skill": "mana_blade"})


@pytest.mark.parametrize(
    "text, gone",
    [
        ("He let go of the haft and dropped the hammer into the water.", True),
        ("Wren threw the dagger at it.", True),
        ("The dagger slipped and rang on the stone.", True),
        ("She laid down her old dagger.", True),
        ("A hammer dropped through the water would make no sound.", False),
        ("He drove the dagger home and held on.", False),
        ('"Drop the dagger," the guard said.', False),
        ("She dropped to one knee with the dagger up.", False),
    ],
)
def test_eng01_a_scene_that_lets_go_is_noticed(text: str, gone: bool) -> None:
    assert in_hand.lets_go(text, "hammer|dagger") is gone


def test_eng01_the_menu_waits_until_the_scene_has_said_where_the_weapon_is() -> None:
    sim = armed()
    sim.said, sim.prose = "I drop the dagger and wrestle it", "Wren dropped the dagger and grabbed it."
    done = menu(sim, FISTS, TALK, BLOCK)
    assert not done.accepted and "call weapon_in_hand first" in done.reason
    let_go(sim)
    assert menu(sim, FISTS, TALK, PICK_UP).accepted
    kept = armed()
    kept.said, kept.prose = "I hit it", "It wanted Wren to drop the dagger."
    assert not menu(kept, FISTS, TALK, BLOCK).accepted
    assert tell(kept, "kept").accepted and menu(kept, FISTS, TALK, BLOCK).accepted


# Nothing is lost --------------------------------------------------------------------------------------------


def test_eng01_after_the_fight_it_is_picked_up_but_not_what_was_given_away(force: Any) -> None:
    for now, back in (("dropped", True), ("given", False)):
        sim = armed()
        let_go(sim, now)
        assert apply_tool(sim, "end_fight", {"reason": "it ran off"}).accepted
        assert (sim.state.equipped.get("weapon") == "dagger") is back
    force(Outcome.SUCCESS)
    sim = armed(hits=1)
    let_go(sim)
    move(sim, move="attack", stat="vigor", target="f1")
    if sim.state.fight is not None:  # Bare hands hit for less: one more blow.
        assert "weapon" not in sim.state.equipped
        move(sim, move="attack", stat="vigor", target="f1")
    assert sim.state.fight is None and sim.state.equipped["weapon"] == "dagger"


def test_eng01_a_death_and_a_lost_item_leave_no_ghost_of_it() -> None:
    sim = armed()
    let_go(sim)
    kept = sim.state.model_copy(deep=True)
    _die(sim)
    assert sim.state.equipped["weapon"] == "dagger" and sim.state.loose is None
    apply_event(kept, "item_changed", {"item": "dagger", "quantity": -1, "reason": "sold"})
    assert kept.loose is None


def test_eng01_a_save_from_before_holds_its_weapon() -> None:
    old = json.loads(armed().state.model_dump_json())
    del old["loose"]
    state = GameState.model_validate(old)
    assert state.loose is None and in_hand.holds(state, DATA) == "Dagger"


# What everybody reads ---------------------------------------------------------------------------------------


def test_eng01_the_card_says_which_weapons_will_do() -> None:
    sim = armed("mana_blade", "cleave", "sand_spray")
    for skill, listed in (("mana_blade", True), ("cleave", True), ("sand_spray", False)):
        facts = dict(skill_card(sim.state, DATA, skill)["facts"])
        assert ("Works with" in facts) is listed
    said = dict(skill_card(sim.state, DATA, "mana_blade")["facts"])["Works with"]
    assert "Any weapon you hold" in said and "hammer" in said and said.endswith("In your hand now: Dagger.")
    let_go(sim)
    said = dict(skill_card(sim.state, DATA, "mana_blade")["facts"])["Works with"]
    assert "In your hand now: nothing." in said and FLOOR in said


def test_eng01_every_listed_skill_is_an_attack_or_a_block_of_the_game() -> None:
    for skill in DATA.weapon_skills:
        row = row_of(DATA.skills, skill)
        assert row is not None and row.weapon is None and in_hand.works_with_weapon(DATA, row)


def test_eng01_the_narrator_reads_where_it_is_and_has_the_tool() -> None:
    sim = armed()
    assert "weapon_out_of_hand" not in state_view(sim.state, DATA)
    let_go(sim)
    assert FLOOR in state_view(sim.state, DATA)["weapon_out_of_hand"]
    assert "weapon_in_hand" in SCRIBE_TOOLS and "weapon_in_hand" in trials.FIGHT_TOOLS
    assert "weapon_in_hand" in turn_tools(sim.state, "I drop it", narrated=True)
    assert "weapon_in_hand" not in turn_tools(sim.state, "I drop it")


def test_eng01_a_fight_played_through_the_session(game: Game, tmp_path: Path) -> None:
    """The Ledger, the gear list and the menu of a saved turn follow the hand."""
    _start_a_fight(game, tmp_path)
    state, _ = game.state()
    assert state.equipped.get("weapon")
    name = in_hand.holds(state, DATA)
    assert game("begin", f"I drop my {name} and grab the hound by the neck")[0] == 0
    grab = {"move": "attack", "stat": "vigor", "target": "f1"}
    code, out = game("tool", "fight_move", json.dumps(grab))
    assert code == 0 and "Rejected" not in out, out
    code, out = game.narrate(
        f"Wren dropped the {name} and took hold of the hound.\n\n<<CHECK>>\n\nIt twisted."
    )
    assert code == 0, out
    again = dict(PICK_UP, cost="It is right behind you")
    choices = json.dumps({"actions": [FISTS, TALK, again]})
    code, out = game("tool", "suggest_actions", choices)
    assert "call weapon_in_hand first" in out
    code, out = game("tool", "weapon_in_hand", json.dumps({"now": "dropped", "where": FLOOR}))
    assert code == 0 and "In hand now: nothing" in out, out
    code, out = game("tool", "suggest_actions", choices)
    assert code == 0 and "Rejected" not in out, out
    code, out = game("commit")
    assert code == 0 and "left your hand" in out, out
    state, _ = game.state()
    assert state.loose is not None and "weapon" not in state.equipped
    page = json.dumps(_screen(game, tmp_path))
    assert f"is not in hand (dropped: {FLOOR})" in page and "whatever you roll" in page


def test_eng01_the_ledger_names_both_ways() -> None:
    sim = armed()
    start = len(sim.events)
    let_go(sim)
    in_hand.back(sim)
    assert ledger_lines(sim.events[start:], DATA) == [
        f"Dagger left your hand: {FLOOR}",
        "Dagger is in your hand again",
    ]


# No choice uses a weapon the character doesn't have (Morgan, 2027-01-02) ------------------------------------


def strike(label: str, **fight: Any) -> dict[str, Any]:
    return act(label, move="attack", **fight)


CONJURE = {"skill": "conjure_weapon", "choice": "spear"}


@pytest.mark.parametrize(
    "choice, why_not",
    [  # The first three are from the run Stair, turns 65, 59 and 50.
        (strike("Chop at the strip with the axe"), "doesn't have"),
        (strike("Stab down into it with a conjured spear", **CONJURE), "its words don't say so"),
        (strike("Thrust under his arm with Inventive Formula", **CONJURE), "its words don't say so"),
        (strike("Conjure a spear and thrust"), "with skill conjure_weapon and choice spear"),
        (strike("Swing your hammer again", skill="mana_blade"), "doesn't have"),
        (strike("Conjure a spear and thrust", **CONJURE), None),
        (strike("Turn the dagger into a spear and hold it off", **CONJURE), None),
        (strike("Stab with the dagger", skill="mana_blade"), None),
        (strike("Get inside the swing of his axe"), None),
        (strike("Knock the guard's spear aside"), None),
        (strike("Duck in at the spear hand"), None),
    ],
)
def test_eng01_a_choice_uses_only_what_is_in_hand_or_says_it_makes_it(
    choice: dict[str, Any], why_not: str | None
) -> None:
    sim = armed(*MAGIC)
    done = menu(sim, choice, TALK, BLOCK)
    assert done.accepted is (why_not is None), done.reason
    assert why_not is None or why_not in done.reason


def scene(*skills: str) -> Simulation:
    sim = awake(*skills)
    sim.state.inventory, sim.state.equipped = {"dagger": 1}, {"weapon": "dagger"}
    return sim


def opens(label: str) -> list[dict[str, Any]]:
    """A scene's menu whose first choice goes straight at the foe."""
    go = {"label": label, "violent": True, "opens_fight": True, "cost": "It is close to your legs"}
    return [go, {"label": "Ask Benn about it"}, {"label": "Look for another way round"}]


def test_eng01_a_choice_that_starts_a_fight_says_and_prices_the_weapon_it_makes() -> None:
    """Stair, turns 56 and 57: a conjured spear, and nothing said that making it costs mana."""
    sim = scene(*MAGIC)
    done = menu(sim, *opens("Go straight at the dark thing with a conjured spear"))
    assert not done.accepted and "such as Conjure a spear" in done.reason
    label = "Conjure a spear and go straight at it"
    assert menu(sim, *opens(label)).accepted
    first = sim.state.suggested[0]
    assert first.casts_first == "conjure_weapon"
    assert "10 mana" in (first_spell(sim.state, DATA, first) or "")
    assert first_spell(sim.state, DATA, sim.state.suggested[1]) == ""
    sim.said, sim.suggested = label, False
    foes = {"foes": [{"name": "Eel", "tier": 1, "threat": "standard", "creature": "eel"}], "reason": "x"}
    assert apply_tool(sim, "start_fight", foes).accepted
    assert "one action makes that weapon now" in menu(sim, FISTS, TALK, BLOCK).reason
    assert menu(sim, strike("Conjure a spear and thrust", **CONJURE), TALK, BLOCK).accepted


def test_eng01_a_weapon_nobody_could_pay_for_or_make_is_not_offered() -> None:
    label = "Conjure a spear and go straight at it"
    assert "doesn't have" in menu(scene(), *opens("Go at it with a conjured spear")).reason
    poor = scene(*MAGIC)
    poor.emit("skill_spent", {"skill": "x", "pool": "mana", "cost": poor.state.mana, "cooldown": 0})
    assert "can't pay" in menu(poor, *opens(label)).reason


def test_eng01_one_in_hand_is_not_taken_for_a_new_one() -> None:
    """Stair, turn 58."""
    sim = scene(*MAGIC)
    args = {"purpose": "other", "stat": "intellect", "challenge_tier": 0, "target": "hammer"}
    assert apply_tool(sim, "cast", {**args, "skill": "conjure_weapon"}).accepted
    assert "or a new one" in menu(sim, *opens("Drop a conjured hammer, then stab it from above")).reason
    assert menu(sim, *opens("Drop your conjured hammer on it from above")).accepted


def test_eng01_a_carried_tool_will_do_where_nobody_is_struck() -> None:
    sim = scene(*MAGIC)
    args = {"purpose": "other", "stat": "intellect", "challenge_tier": 0, "target": "hammer"}
    assert apply_tool(sim, "cast", {**args, "skill": "conjure_weapon"}).accepted
    cut = opens("Go at it")
    assert menu(sim, cut[0], {"label": "Cut the rope with the dagger"}, cut[1]).accepted
    assert "doesn't have" in menu(sim, cut[0], {"label": "Pry it up with the spear"}, cut[1]).reason


def test_eng01_a_made_weapon_that_ends_is_told_with_why(force: Any) -> None:
    """Stair, turns 64 and 65: the axe ended when he went down, and the next scene still had it."""
    sim = armed(*MAGIC)
    force(Outcome.SUCCESS)
    move(sim, move="attack", stat="vigor", skill="conjure_weapon", choice="axe", target="f1")
    start = len(sim.events)
    force(Outcome.FAILURE)
    hurt = {"kind": "damage", "amount": sim.state.hp - 1, "source": "x", "reason": "x"}
    sim.emit("effect_applied", hurt)
    done = move(sim, move="attack", stat="vigor", target="f1")
    assert sim.state.downed
    assert "Conjured axe is gone: you went down" in ledger_lines(sim.events[start:], DATA)
    assert "Conjured axe is gone: you went down." in done["result"]["summary"]
    rested = scene(*MAGIC)
    args = {"purpose": "other", "stat": "intellect", "challenge_tier": 0, "target": "axe"}
    assert apply_tool(rested, "cast", {**args, "skill": "conjure_weapon"}).accepted
    assert apply_tool(rested, "advance_time", {"span": "rest", "reason": "sleep"}).accepted
    assert "Conjured axe is gone: you slept" in ledger_lines(rested.events, DATA)


def test_eng01_what_is_in_hand_stands_by_the_moves_and_in_every_fight_brief() -> None:
    sim = armed(*MAGIC)
    assert in_hand.by_the_moves(sim.state, DATA) == "In your hand: Dagger."
    assert any(line.startswith("In hand now: Dagger.") for line in due_lines(sim.state, WORLD))
    let_go(sim)
    assert in_hand.by_the_moves(sim.state, DATA).startswith("In your hand: nothing. Dagger is not in hand")
    assert in_hand.by_the_moves(scene().state, DATA) == ""


# A pick between turns (MF22.S17) ----------------------------------------------------------------------------

HOLE = "Conjure a spear and drop on it"


def at_the_hole() -> tuple[Simulation, str]:
    """Stair, turn 75: a full rest, three paths started, and a scene whose choices are marked in its words."""
    sim = scene(*MAGIC, "slip_away")
    sim.emit("affinity_woke", {"affinity": "arcane", "value": 25, "rank": 2, "reason": "rite"})
    sim.emit("time_advanced", {"minutes": 600, "span": "rest", "reason": "sleep"})
    sim.emit("skill_gained", {"skill": "mana_shield", "rank": 1, "rarity": "common"})
    sim.emit("skill_offers_cleared", {})
    sim.emit("skill_offered", {"level": 0, "options": ["held_edge"], "taught": True, "rest": True})
    carry_paths(sim, ["right_weapon", "hidden"])
    assert menu(sim, *opens(HOLE)).accepted
    told = "He could drop on it <<ODDS 1>>, ask Benn <<ODDS 2>>, or look round <<ODDS 3>>."
    text, shown, _ = stamp_odds(told, sim.state, DATA)
    sim.emit("odds_shown", shown_event(sim.state, DATA, shown, text))
    return sim, text


def taps(sim: Simulation, text: str) -> list[int | None]:
    return [row.get("n") for row in shown_odds(text, sim.state, DATA)]


def test_eng01_a_pick_between_turns_keeps_the_scenes_choices() -> None:
    sim, text = at_the_hole()
    before = [a.label for a in sim.state.suggested]
    pick_skill(sim, "held_edge")
    assert "held_edge" in sim.state.skills
    carry_paths(sim, ["right_weapon", "pour"])
    assert [a.label for a in sim.state.suggested] == before and taps(sim, text) == [1, 2, 3]


def test_eng01_a_swapped_out_path_closes_the_choice_that_fights_with_its_spell() -> None:
    sim, text = at_the_hole()
    carry_paths(sim, ["hidden", "pour"])
    assert taps(sim, text) == [None, 2, 3]
    assert shown_odds(text, sim.state, DATA)[0]["text"] == CLOSED
    assert "whose path they don't carry" in menu(sim, *opens(HOLE)).reason
    # Typed all the same: the fight's menu doesn't ask for the spell that it refuses.
    sim.said, sim.suggested = HOLE, False
    foes = {"foes": [{"name": "Eel", "tier": 1, "threat": "standard", "creature": "eel"}], "reason": "x"}
    assert apply_tool(sim, "start_fight", foes).accepted
    assert (
        "aren't carrying this path"
        in menu(sim, strike("Conjure a spear and thrust", **CONJURE), TALK, BLOCK).reason
    )
    done = menu(sim, FISTS, TALK, BLOCK)
    assert done.accepted, done.reason
