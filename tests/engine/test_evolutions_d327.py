"""Level 10 evolutions for characters with affinities (MF23.S6, D-327; docs/specs/evolutions.md): the two
picks, the choice of one of four, the stat, and what the first four do in a fight. Each check's outcome is
forced, and a player is never asked about a skill they can't grow."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import evolutions, prices, skill_growth, weapon_magic, weapon_words
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import conjuring, ways
from pantheon.engine.own import evolutions as rules
from pantheon.engine.state import Foe, GameState, HeldTalent, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli import evolution_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import BANNED, plain
from pantheon.ui.cli.skill_cards import skill_card
from pantheon.world.loader import _skill_evolution_problems
from scripts.waiting_ways import unwritten
from tests.engine.test_magic import damage, force, move, of
from tests.engine.test_own import DATA, awake
from tests.engine.test_skill_growth import facing, lost, refused, with_ways

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
TABLE = DATA.skill_evolutions
assert TABLE is not None
HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
BLADE, WEAPON, SHOT, SHELL = "mana_blade", "conjure_weapon", "cinder_shot", "frost_shell"
STEAL, THROUGH, COPY, EATER = "stealing_blade", "bloodless_blade", "copy_weapon", "weapon_eater"


def at(sim: Simulation, level: int, **uses: int) -> Simulation:
    """The character at this level, their skills used so often."""
    sim.emit("level_up", {"level": level, "xp_spent": 0, "gains": {}, "free_points": 0})
    sim.state.skill_clean_uses.update(uses)
    return sim


def number(evolution: str, name: str) -> int:
    row = evolutions.row_of(DATA, evolution)
    assert row is not None
    return row.params[name]


def evolved(evolution: str, *intents: str, foes: int = 1) -> Simulation:
    """A fight for a character with both skills and this evolution, a weapon on them and mana to gain."""
    sim = facing(BLADE, WEAPON, foes=max(foes, len(intents)), intents=intents or ("strike",) * foes)
    row = evolutions.row_of(DATA, evolution)
    assert row is not None
    sim.emit("skill_evolved", {"evolution": row.id, "skills": list(row.skills), "tier": 2})
    sim.state.equipped["weapon"] = "dagger"
    return sim


def shows(sim: Simulation, intent: str) -> None:
    """Every foe means this now, and the pools are full enough for any skill."""
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.intent = intent
    sim.state.stamina_spent = sim.state.wounds = 0
    sim.state.mana_spent = sim.state.max_mana // 2
    sim.state.cooldowns.clear()


def play(sim: Simulation, skill: str | None = BLADE, says: str | None = None, **more: Any) -> dict[str, Any]:
    sim.state.wounds = sim.state.stamina_spent = 0
    sim.state.mana_spent = sim.state.max_mana // 2
    sim.state.cooldowns.clear()
    said = {"grown": {"says": {BLADE: says}}} if says else {}
    args = {"move": "attack", "target": "f1", **({"skill": skill} if skill else {}), **said, **more}
    return move(sim, stat="vigor", **args)


def taken(done: dict[str, Any]) -> int:
    """The HP the foes' attacks cost the character in this turn."""
    return damage(done["events"])


def gave(done: dict[str, Any], name: str, pool: str) -> int:
    """What a rule of this name gave back in this turn."""
    return sum(e[pool] for e in of(done["events"], "pools_restored") if e["reason"] == name)


# The two picks ----------------------------------------------------------------------------------------------


def test_eng07_the_three_most_used_skills_are_shown_at_level_8_and_two_are_picked() -> None:
    sim = awake(BLADE, WEAPON, SHOT, SHELL)
    at(sim, 7, **{SHOT: 2, SHELL: 9, BLADE: 9})
    assert evolutions.to_pick(sim.state, DATA) == []
    at(sim, 8)
    assert evolutions.to_pick(sim.state, DATA) == [BLADE, SHELL, SHOT]  # A tie: the one learned first.
    evolutions.pick(sim, BLADE)
    assert evolutions.to_pick(sim.state, DATA) == [SHELL, SHOT]
    with pytest.raises(Rejected, match="choose one of"):
        evolutions.pick(sim, BLADE)
    evolutions.pick(sim, SHOT)
    with pytest.raises(Rejected, match="no skill is to be picked"):
        evolutions.pick(sim, SHELL)
    assert sim.state.evolution_picks == [BLADE, SHOT]
    assert replay(sim.events, GameState()).evolution_picks == [BLADE, SHOT]


def test_eng07_skills_not_used_yet_fill_the_places_and_one_that_cannot_grow_never_does() -> None:
    flat = next(s.id for s in DATA.skills_on(True) if not s.pool)
    sim = at(awake(BLADE, flat, WEAPON, SHELL), 8, **{SHELL: 4, flat: 9})
    assert evolutions.to_pick(sim.state, DATA) == [SHELL, BLADE, WEAPON]


def test_eng07_a_class_character_and_a_fight_bring_no_pick() -> None:
    sim = at(awake(BLADE), 8)
    sim.state.ruleset = "class"
    assert not evolutions.to_pick(sim.state, DATA)
    fighting = at(facing(BLADE), 8)
    assert not evolutions.to_pick(fighting.state, DATA) and not evolution_cards.groups(fighting.state, DATA)


# The choice -------------------------------------------------------------------------------------------------


def picked(first: str = BLADE, second: str = WEAPON, level: int = 11) -> Simulation:
    sim = at(awake(BLADE, WEAPON, SHOT), level, **{first: 9, second: 8})
    evolutions.pick(sim, first)
    evolutions.pick(sim, second)
    return sim


def test_eng07_one_of_four_is_chosen_after_the_trial_for_good() -> None:
    sim = picked(level=10)
    assert [p.row.id for p in evolutions.places(sim.state, DATA) if p.row] == [STEAL, THROUGH, COPY, EATER]
    assert not evolutions.is_open(sim.state, DATA)
    page = evolution_cards.page(sim.state, DATA)
    assert page is not None and len(page["rows"]) == 4 and "after the Level 10 Trial" in page["line"]
    with pytest.raises(Rejected):
        evolutions.choose(sim, STEAL)
    at(sim, 11)
    before = dict(sim.state.stats)
    evolutions.choose(sim, EATER)
    assert sim.state.skill_evolutions[0].skills == [BLADE, WEAPON]
    assert evolutions.stat_options(sim.state, DATA) == ["vigor", "agility"]  # What a weapon attack rolls.
    with pytest.raises(Rejected):
        evolutions.choose_stat(sim, "intellect")
    evolutions.choose_stat(sim, "agility")
    assert sim.state.stats == {**before, "agility": before["agility"] + 5}
    assert not evolution_cards.groups(sim.state, DATA)
    with pytest.raises(Rejected):
        evolutions.choose(sim, STEAL)
    again = replay(sim.events, GameState())
    assert again.skill_evolutions == sim.state.skill_evolutions
    assert not sim.state.skill_growth  # It takes no place among the growths.
    assert all(EATER not in skill_growth.rewrites(sim.state, DATA, s) for s in (BLADE, WEAPON))


def test_eng07_a_skill_that_rolls_one_stat_raises_it_at_once() -> None:
    assert evolutions.stats(awake(SHOT).state, DATA, (SHOT,)) == [DATA.affinity_rules.stat_of["flame"]]
    row = evolutions.row_of(DATA, STEAL)
    assert row is not None
    mine = row.model_copy(update={"id": "mine", "skills": (SHOT,)})
    new = mine.model_copy(update={"id": "new", "kind": "new"})
    data = DATA.model_copy(update={"skill_evolutions": TABLE.model_copy(update={"rows": (mine, new)})})
    sim = at(awake(SHOT), 11, **{SHOT: 9})
    sim.rules = replace(sim.rules, data=data)
    for other in [s for s in sim.state.skills if s != SHOT]:  # One skill that can grow: it has its two.
        sim.state.skills.pop(other)
    evolutions.pick(sim, SHOT)
    stat = data.affinity_rules.stat_of["flame"]
    had = sim.state.stats[stat]
    evolutions.choose(sim, "mine")
    assert sim.state.stats[stat] == had + 5 and evolutions.unplaced(sim.state) is None


def test_eng07_the_choice_waits_until_all_four_are_written() -> None:
    sim = picked(BLADE, SHOT)
    assert not evolutions.is_open(sim.state, DATA)
    assert [p.skills for p in evolutions.missing(sim.state, DATA)] == [(SHOT,), (BLADE, SHOT)]
    page = evolution_cards.page(sim.state, DATA)
    assert page is not None and page["line"].startswith("Two of these are still being written.")
    assert unwritten(sim.state, DATA) == [("Cinder Shot",), ("Mana Blade", "Cinder Shot")]
    assert unwritten(picked().state, DATA) == []


def test_eng07_a_forgotten_skill_is_picked_anew_and_takes_its_evolution_with_it() -> None:
    sim = facing(BLADE, WEAPON)
    sim.state.talents, sim.state.evolution_picks = [HeldTalent(id="x")], [BLADE, WEAPON]
    sim.emit("skill_evolved", {"evolution": EATER, "skills": [BLADE, WEAPON], "tier": 2})
    assert evolutions.has(sim.state, EATER) and len(rules.running(sim.state, DATA)) == 1
    sim.emit("skill_forgotten", {"skill": WEAPON, "heal": 0, "talent": "x"})
    assert sim.state.evolution_picks == [BLADE]
    assert not evolutions.has(sim.state, EATER) and not rules.running(sim.state, DATA)


def test_eng07_old_games_load_with_none() -> None:
    old = GameState().model_dump()
    del old["evolution_picks"], old["skill_evolutions"]
    state = GameState.model_validate(old)
    assert state.evolution_picks == [] and state.skill_evolutions == []


def test_eng07_every_evolution_has_its_rule_and_reads_as_a_card() -> None:
    assert {r.id for r in TABLE.rows} == set(rules.RULES)
    assert not {r.id for r in TABLE.rows} & {w.id for w in DATA.skill_growth.rows}  # type: ignore[union-attr]
    assert _skill_evolution_problems(DATA) == []
    for row in TABLE.rows:
        said = plain(evolutions.text(row))
        assert not BANNED.findall(said) and "{" not in said
        assert set(row.says) == {*rules.RULES[row.id].later, *rules.RULES[row.id].optional}
    bad = TABLE.rows[0].model_copy(update={"text": "{none}", "outside": "", "skills": ("nobody",)})
    data = DATA.model_copy(update={"skill_evolutions": TABLE.model_copy(update={"rows": (bad, bad)})})
    assert len(_skill_evolution_problems(data)) == 7


def test_eng07_the_ledger_the_card_and_the_narrator_say_what_was_chosen() -> None:
    sim = picked()
    evolutions.choose(sim, EATER)
    evolutions.choose_stat(sim, "vigor")
    said = " ".join(ledger_lines(sim.events, DATA))
    assert "is the first skill you pick" in said and "Weapon-Eater" in said and "Vigor +5" in said
    for skill in (BLADE, WEAPON):
        card = skill_card(sim.state, DATA, skill)
        assert card is not None and any("Weapon-Eater" in line for line in card["does"])
    told = skill_growth.told(sim.state, DATA)
    assert told[BLADE]["evolved"] == told[WEAPON]["evolved"] == ["Weapon-Eater"]
    assert "Weapon-Eater: The blade can swallow" in told[BLADE]["outside_fights"]
    assert "outside_fights" not in told[WEAPON]  # Said once, under the skill its words go with.


# Stealing Blade ---------------------------------------------------------------------------------------------


def test_eng12_a_stolen_heavy_attack_is_weaker_and_goes_into_the_next_weapon_attack(force: Any) -> None:
    force(COST)  # After a better roll the foe doesn't attack at all.
    plain_one, sim = evolved(THROUGH, "heavy"), evolved(STEAL, "heavy")
    assert 0 < taken(play(sim)) < taken(play(plain_one))
    force(HIT)
    shows(sim, "strike")
    shows(plain_one, "strike")
    usual, more = lost(play(plain_one, None)), lost(play(sim, None))
    assert more == pytest.approx(usual * (100 + number(STEAL, "more")) / 100, abs=1)
    shows(sim, "strike")
    shows(plain_one, "strike")
    assert lost(play(sim, None)) == lost(play(plain_one, None))  # Used up.


def test_eng12_a_miss_keeps_what_was_stolen(force: Any) -> None:
    sim = evolved(STEAL, "heavy")
    force(HIT)
    play(sim)
    force(MISS)
    shows(sim, "strike")
    play(sim, None)
    assert any("next weapon attack" in t for t in rules.RULES[STEAL].tags(sim.state, DATA, row(sim)))


def row(sim: Simulation) -> Any:
    return rules.running(sim.state, DATA)[0][1]


def foe_of(sim: Simulation) -> Foe:
    assert sim.state.fight is not None
    return sim.state.fight.foes[0]


def test_eng12_a_stolen_block_stops_half_of_one_turn_when_the_player_says_so(force: Any) -> None:
    force(HIT)
    sim = evolved(STEAL, "guard")
    assert "keeps no block" in refused(sim, move="attack", target="f1", grown={"says": {BLADE: "block"}})
    play(sim)
    shows(sim, "strike")
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    full = blow_percent(sim.state, DATA, foe)
    force(MISS)
    done = play(sim, None, says="block")
    assert "stole" in done["result"]["summary"]
    shows(sim, "strike")
    usual = play(sim, None)
    assert 0 < taken(done) < taken(usual) and blow_percent(sim.state, DATA, foe) == full
    assert "keeps no block" in refused(sim, move="attack", target="f1", grown={"says": {BLADE: "block"}})


# Bloodless Blade --------------------------------------------------------------------------------------------


def test_eng12_the_blade_goes_through_a_foe_once_and_it_cannot_attack_for_some_turns(force: Any) -> None:
    force(COST)  # So its attack this turn would come, were it not stopped.
    sim = evolved(THROUGH, "heavy")
    done = play(sim, says="through")
    assert lost(done) == 0 and taken(done) == 0
    back = gave(done, "Bloodless Blade", "mana")
    assert 0 < back <= prices.now(sim.state, number(THROUGH, "mana"))
    force(MISS)
    for turn in range(number(THROUGH, "turns") + 1):
        shows(sim, "heavy")
        assert (taken(play(sim, None)) > 0) == (turn == number(THROUGH, "turns"))
    force(HIT)
    assert "been through" in refused(
        sim, move="attack", target="f1", skill=BLADE, grown={"says": {BLADE: "through"}}
    )


def test_eng12_a_foe_it_went_through_is_easier_to_talk_to(force: Any) -> None:
    from pantheon.engine.own import check_bonuses
    from pantheon.engine.own.parts import Check

    force(HIT)
    sim = evolved(THROUGH, foes=2)
    play(sim, says="through")
    asks = {f: dict(check_bonuses(sim.state, DATA, Check("settle", None, f, None))) for f in ("f1", "f2")}
    assert asks["f1"].get("Bloodless Blade") == number(THROUGH, "chances")
    assert "Bloodless Blade" not in asks["f2"]


def test_eng12_without_the_word_mana_blade_cuts_as_ever(force: Any) -> None:
    force(HIT)
    sim = evolved(THROUGH)
    done = play(sim)
    assert lost(done) > 0 and not rules.RULES[THROUGH].foe_marks(sim.state, row(sim), foe_of(sim))


# Copy Weapon ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("intent", "more"), [("heavy", True), ("strike", False)])
def test_eng12_a_copy_answers_what_the_foe_does(force: Any, intent: str, more: bool) -> None:
    force(HIT)
    sim, other = evolved(COPY, intent), evolved(STEAL, intent)
    done, usual = play(sim, WEAPON, choice="copy"), play(other, WEAPON, choice="hammer")
    assert sim.state.conjured == "copy" and "Conjured copy" in weapon_magic.describe(sim.state, DATA)
    size = (100 + number(COPY, "more")) / 100 if more else 1
    assert lost(done) == pytest.approx(lost(usual) * size, abs=1)
    assert "must be one of" in refused(sim, move="attack", target="f1", skill=WEAPON, choice="copy")


def test_eng12_a_copy_meets_the_foes_attack_hit_or_miss(force: Any) -> None:
    force(MISS)
    sim, other = evolved(COPY), evolved(STEAL)
    done, usual = play(sim, WEAPON, choice="copy"), play(other, WEAPON, choice="hammer")
    assert taken(done) == pytest.approx(taken(usual) * (100 - number(COPY, "less")) / 100, abs=1)


def test_eng12_a_copy_goes_through_a_block_and_only_with_the_evolution(force: Any) -> None:
    force(HIT)
    sim = evolved(COPY, "guard")
    hammer = play(evolved(STEAL, "guard"), WEAPON, choice="hammer")
    assert lost(play(sim, WEAPON, choice="copy")) == lost(hammer) > 0
    plain_one = evolved(STEAL)
    refused(plain_one, move="attack", target="f1", skill=WEAPON, choice="copy")


def test_eng12_a_copy_is_asked_for_in_words() -> None:
    sim = awake(BLADE, WEAPON)
    made = next(s for s in DATA.skills if s.id == WEAPON)
    label = "Conjure a copy of the guard's spear"
    assert weapon_words.shapes_in(label, conjuring.weapon_shapes(sim.state, DATA, made)) == ["spear"]
    sim.emit("skill_evolved", {"evolution": COPY, "skills": [WEAPON], "tier": 2})
    assert weapon_words.shapes_in(label, conjuring.weapon_shapes(sim.state, DATA, made)) == ["copy"]
    found = weapon_words.check(sim.state, DATA, label, None, blow=False, rolls=False)
    assert found is not None and found.id == WEAPON
    letter = "Make a copy of the letter"
    assert weapon_words.check(sim.state, DATA, letter, None, blow=False, rolls=False) is None
    sim.state.conjured, sim.state.conjured_by = "copy", WEAPON
    weapon_words.check(sim.state, DATA, "Thrust your spear at the guard", None, blow=True, rolls=True)


# Weapon-Eater -----------------------------------------------------------------------------------------------


def fed(shape: str, intent: str = "strike") -> Simulation:
    """A character whose blade has swallowed this weapon, before a new turn."""
    sim = evolved(EATER, intent)
    sim.state.conjured, sim.state.conjured_by = shape, WEAPON
    play(sim, says="swallow")
    shows(sim, intent)
    return sim


def test_eng12_the_blade_swallows_the_weapon_gives_mana_and_keeps_its_work(force: Any) -> None:
    force(HIT)
    sim = evolved(EATER)
    assert "no weapon that you made" in refused(
        sim, move="attack", target="f1", skill=BLADE, grown={"says": {BLADE: "swallow"}}
    )
    sim.state.conjured, sim.state.conjured_by = "axe", WEAPON
    done = play(sim, says="swallow")
    assert sim.state.conjured is None
    assert gave(done, "Weapon-Eater", "mana") > 0
    shows(sim, "strike")
    other = evolved(STEAL)
    play(other)
    shows(other, "strike")
    size = (100 + number(EATER, "axe")) / 100
    assert lost(play(sim)) == pytest.approx(lost(play(other)) * size, abs=1)


def test_eng12_its_edge_goes_on_the_next_weapon_made(force: Any) -> None:
    force(HIT)
    sim, other = fed("hammer"), fed("hammer")
    other.state.skill_notes.clear()
    found = lost(play(sim, WEAPON, choice="axe"))
    assert found > lost(play(other, WEAPON, choice="axe"))
    assert sim.state.edge_attacks > 0 and sim.state.edge_by == BLADE and other.state.edge_attacks == 0


@pytest.mark.parametrize("shape", ["spear", "sword", "hammer", "copy"])
def test_eng12_each_weapon_it_swallowed_works_in_its_own_way(force: Any, shape: str) -> None:
    force(HIT)
    intent = {"hammer": "guard", "copy": "heavy"}.get(shape, "strike")
    sim, other = fed(shape, intent), fed("axe", intent)
    other.state.skill_notes.clear()
    force(MISS if shape in ("spear", "sword") else HIT)
    done, usual = play(sim), play(other)
    if shape == "spear":
        assert taken(done) < taken(usual)
    elif shape == "sword":
        assert lost(done, source="own") > lost(usual, source="own")
    else:
        assert lost(done) > lost(usual)


def test_eng12_a_swallowed_staff_gives_stamina(force: Any) -> None:
    force(HIT)
    sim = fed("staff")
    sim.state.stamina_spent = 8
    done = move(sim, move="attack", target="f1", skill=BLADE, stat="vigor")
    assert gave(done, "Weapon-Eater", "stamina") > 0


def test_eng12_what_it_swallowed_outlasts_the_fight(force: Any) -> None:
    force(HIT)
    sim = fed("spear")
    sim.emit("fight_ended", {"result": "fled"})
    assert "swallowed a weapon: the spear" in str(skill_growth.told(sim.state, DATA)[BLADE]["now"])


def test_eng12_an_evolution_stands_beside_the_ways_of_its_skill(force: Any) -> None:
    force(HIT)
    sim = with_ways(evolved(STEAL, "guard"), BLADE, "drink_the_block", "drain_strength")
    other = evolved(STEAL, "guard")
    assert lost(play(sim)) > lost(play(other))
    assert {r.id for _, r, _ in ways.rules_of(sim.state, DATA, BLADE)} == {
        f"{BLADE}__{w}" for w in ("drink_the_block", "drain_strength", STEAL)
    }
