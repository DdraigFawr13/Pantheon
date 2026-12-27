"""The cards of items, titles, classes, Oaths and conditions (D-211 S4, docs/specs/ability-text.md).

A hidden title is never named here or in a failure's text (D-163)."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.checks import MINUS
from pantheon.engine.oaths import god_of
from pantheon.engine.state import GameState, Injury
from pantheon.engine.tools import use_item
from pantheon.engine.traits import bonuses, skill_cost, trait_of
from pantheon.ui.cli import cards, class_cards, glossary, item_cards, oath_cards
from pantheon.world.schemas import BaseClass, Evolution
from tests.engine.test_rest_skills_regions import make
from tests.engine.test_traits import KICK, STORM_BOLT, fight, of_class
from tests.test_rules_cards import BANNED, DATA, check_text, somebody
from tests.test_session import Game

CLASSES = (*DATA.classes, *DATA.evolutions)
PATHS = [p.id for c in DATA.classes for p in c.paths]
LEVELS = ("sworn", "favoured", "chosen")


def of(cls: BaseClass | Evolution, state: GameState) -> GameState:
    return state.model_copy(update={"class_id": cls.id}, deep=True)


def test_d211_every_item_has_a_card_in_plain_words() -> None:
    state = somebody()
    for item in DATA.items:
        card = item_cards.item_card(state, DATA, item)
        check_text(card, state)
        said = cards.as_text(card)
        for number in (item.attack_bonus, item.check_bonus if item.check else 0):
            assert not number or cards.adds(number) in said, item.id


def test_d211_an_item_that_is_used_up_gives_what_its_card_says() -> None:
    for item in (i for i in DATA.items if i.kind == "consumable"):
        sim = make()
        sim.state.inventory[item.id] = 1
        sim.state.wounds = sim.state.max_hp - 1
        sim.state.mana_spent, sim.state.stamina_spent = sim.state.max_mana, sim.state.max_stamina
        lead = item_cards.item_card(sim.state, DATA, item)["lead"]
        told = {k: int(n) for n, k in re.findall(r"(\d+) (HP|mana|stamina)", lead)}
        before = {"HP": sim.state.hp, "mana": sim.state.mana, "stamina": sim.state.stamina}
        use_item(sim, item.id)
        after = {"HP": sim.state.hp, "mana": sim.state.mana, "stamina": sim.state.stamina}
        assert {k: after[k] - before[k] for k in after if after[k] != before[k]} == told != {}, item.id


def test_d211_money_is_told_in_whole_words() -> None:
    assert item_cards.coins(0) == "0 copper"
    assert item_cards.coins(1) == "1 copper" and item_cards.coins(100) == "1 silver"
    assert item_cards.coins(123456) == (
        "1 large gold, 2 gold, 3 large silver, 4 silver, 5 large copper and 6 copper"
    )


def test_d211_every_title_has_a_card_in_plain_words() -> None:
    for n, title in enumerate(DATA.titles):
        card = item_cards.title_card(title)
        # The deed is canon, so only the rest is held to the standard; `fine` keeps a failure's text short.
        fine = not BANNED.search(" ".join(card["does"])) and card["lead"].endswith(".")
        gives = title.stat_bonus if title.stat else title.check_bonus if title.check_kind else 0
        fine = fine and (
            (str(gives) if title.stat else cards.adds(gives)) in card["does"][0]
            if gives
            else "no bonus" in card["does"][0]
        )
        if not fine:
            pytest.fail(f"title number {n}")


def test_d211_every_class_and_path_has_a_card_in_plain_words() -> None:
    state = somebody()
    for cls in CLASSES:
        check_text(class_cards.class_card(state, DATA, cls), state)
    for path in PATHS:
        check_text(class_cards.path_card(state, DATA, path), state)
    assert set(class_cards._LEADS) == {c.id for c in DATA.classes} and set(class_cards._PATHS) == set(PATHS)


def test_d211_a_class_card_promises_a_rule_or_says_there_is_none() -> None:
    """D-045: a class with no rule in the engine says so, so its card promises no more than the game."""
    state = somebody()
    for cls in DATA.classes:
        card = class_cards.class_card(state, DATA, cls)
        missing = "Not in the game yet" in dict(card.get("facts", []))
        assert card["does"] or missing, cls.id
        assert missing == (cls.id in class_cards._NOT_BUILT), cls.id


@pytest.mark.parametrize("cls", [c for c in CLASSES if c.id in DATA.combat.traits], ids=lambda c: c.id)
def test_d211_a_class_card_has_the_numbers_the_engine_uses(cls: BaseClass | Evolution) -> None:
    """Every bonus the engine gives in a fight is on the card, and every bonus on the card is given."""
    base = of(cls, fight(of_class("warden")).state)
    row = trait_of(base, DATA)
    assert row is not None and base.fight is not None
    given = {row.category_bonus[k] for k in row.category_bonus}
    given |= {row.attack_bonus_per_success, row.attack_bonus_cap}
    now = base.fight.model_copy(update={"exchange": 1})
    for change in ({}, {"exchange": 2}, {"ambush": True}, {"cursed": "f1"}, {"form": True}, {"hurt": True}):
        state = base.model_copy(update={"fight": now.model_copy(update=change)}, deep=True)
        if "hurt" in change:
            state.wounds = state.max_hp - 1
        for move in ("attack", "cast", "guard", "flee"):
            for stat in ("vigor", "agility"):
                found = bonuses(state, DATA, stat, None, move, "f1")
                given |= {n for name, n in found if name == row.name}
    if row.attuned_bonus:
        given.add(row.attuned_bonus)
    card = class_cards.class_card(base, DATA, cls)
    alone = [line for line in card["does"] if "companion" not in line]  # A companion's rolls are not these.
    told = " ".join(alone)
    said = {n for n in re.findall(rf"[+{MINUS}]\d+", told)}
    assert said == {cards.adds(n) for n in given if n}, told
    for skill, pool in ((STORM_BOLT, "mana"), (KICK, "stamina")):
        percent = row.pool_discount_percent.get(pool, 0)
        assert (f"{pool} cost {percent} % less" in cards.plain(told).replace("\u00a0", " ")) == bool(
            percent
        ), told
        plain = skill_cost(of(DATA.classes[2], base), DATA, skill)
        assert (skill_cost(base, DATA, skill) < plain) == bool(percent), cls.id


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("oath", DATA.oaths, ids=lambda o: o.id)
def test_d211_every_oath_has_a_card_in_plain_words(oath: Any, level: str) -> None:
    held = somebody(oaths=[oath.id], oath_levels={oath.id: level}, main_oath=oath.id)
    for choice in ("weapon", "shield"):
        state = held.model_copy(update={"boon_choice": choice})
        card = oath_cards.oath_card(state, DATA, oath)
        check_text(card, state)
        facts = dict(card["facts"])
        assert god_of(DATA, oath.god).name in card["lead"] and facts["Your rule"].endswith(".")
        assert f"goes down by {DATA.rewards.oath.breach_standing}." in cards.plain(facts["If you break it"])
        assert not any("You choose one." in line for line in card["does"])


def test_d211_an_oath_not_sworn_shows_only_what_swearing_gives() -> None:
    """The owner's Oath S2 form: the later levels stay unseen."""
    state = somebody()
    for oath in DATA.oaths:
        card = oath_cards.oath_card(state, DATA, oath)
        assert len(card["does"]) == len(oath.gifts.sworn), oath.id
        # A forged boon's later gift only makes it grow, so it has no line.
        after = [g for g in (*oath.gifts.favoured, *oath.gifts.chosen) if g.kind != "item"]
        later = {oath_cards.gift_line(state, DATA, g) for g in after}
        now = {oath_cards.gift_line(state, DATA, g) for g in oath.gifts.sworn}
        text = cards.as_text(card)
        assert not any(cards.plain(line) in text for line in later - now), oath.id


def test_d211_every_condition_has_a_line_and_its_name_opens_a_meaning() -> None:
    state = somebody()
    for row in DATA.conditions:
        for left, turns in ((1, "(this turn)"), (2, "(2 turns)")):
            line = item_cards.condition_line(row, left)
            assert (
                line.startswith(f"[[{row.id}|") and turns in line and not BANNED.search(cards.plain(line[4:]))
            )
        assert glossary.meanings(state, DATA, [{"lead": line, "does": []}])[row.id]["lines"]


def test_d211_an_injury_is_told_in_whole_words() -> None:
    line = item_cards.injury_line
    assert line(Injury(stat="agility", amount=10), {}) == "Agility is 10 lower"
    assert line(Injury(skill="kick", amount=1), {"kick": "Kick"}) == "Kick is 1 rank lower"


def test_d211_the_page_draws_the_s4_cards(tmp_path: Path, capsys: Any) -> None:
    game, page = Game(tmp_path, capsys), tmp_path / "screen.json"
    game.aftermath()
    assert game("screen", str(page))[0] == 0
    shown = json.loads(page.read_text(encoding="utf-8"))
    assert shown["class_card"]["about"]["lead"] and all(g["about"]["lead"] for g in shown["gear"])
    assert len(shown["codex"]["classes"]) == len(DATA.classes)
    assert set(shown["words"]) >= set(cards.marked(cards.shown_in(shown)))
    table = Path(__file__).resolve().parents[1] / "docs" / "play" / "pantheon-table.html"
    html = table.read_text(encoding="utf-8")
    for part in (
        "mine.append(about(s.class_card.about))",
        "cardRow(`item:${g.id}`, itemHead(head, g.about), g.about, false)",
        'c.append(rich("span", "cond", k.line))',
        "if (t.about) li.append(about(t.about))",
        "li.append(about(o.about))",
        'box.append(about(o.about), el("div", "sub", o.later))',
    ):
        assert part in html, part
