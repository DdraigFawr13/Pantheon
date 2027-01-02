"""MF21.S4 (D-293, D-296, D-297, D-309): the affinity rules' rival has two affinities and may come along."""

import re
from itertools import product
from typing import Any

import pytest

from pantheon.engine import allies, companion, own_story, rival, weeks
from pantheon.engine.state import Companion, GameState, Home, Housemate, Npc, Remembered, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.trust import person_line
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.tap import ORDER
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import DATA, _made
from tests.engine.test_companion import VALUES, WOLF, now, rig
from tests.engine.test_home import befriended
from tests.engine.test_rest_skills_regions import call, turn
from tests.engine.test_trust import who

pytestmark = pytest.mark.usefixtures("even_hits")

assert DATA.rival is not None
RIVAL = DATA.rival
PAIRS = {"stone_life": "mender", "wind_growth": "blade", "iron_light": "shield"}


def known(pair: str | None = "stone_life", word: str = "trusted") -> Simulation:
    """A character who knows the rival; without a pair, as a save from before D-293 has them."""
    sim = _made(1100)
    kind = {"affinities": pair.split("_")} if pair else {"class_id": "gravewalker"}
    sim.emit("rival_introduced", kind)
    card = {"id": RIVAL.id, "name": RIVAL.name, "role": "rival, Gravewalker", "tier": 1}
    sim.emit("npc_introduced", {**card, "disposition": word, "turn": sim.turn})
    return sim


def along(pair: str | None = "stone_life", word: str = "trusted") -> Simulation:
    sim = known(pair)
    companion.offer(sim, RIVAL.name, "blade", **VALUES)
    companion.answer(sim, yes=True)
    if word != "trusted":
        sim.emit("disposition_changed", {"id": RIVAL.id, "npc": RIVAL.name, "from": "trusted", "to": word})
    return sim


def fought(pair: str, word: str = "trusted") -> Simulation:
    sim = along(pair, word)
    call(sim, "start_fight", foes=[WOLF], reason="it comes")
    return sim


# The audit's three findings.


@pytest.mark.parametrize(("pair", "like"), list(PAIRS.items()))
def test_f9_a_pair_is_dealt_a_story_of_the_nearest_style(pair: str, like: str) -> None:
    sim = along(pair)
    person = companion.with_you(sim.state)
    assert person is not None
    dealt = own_story._deal(sim, person, pair)
    assert dealt is not None and like in dealt.styles


def test_f10_the_rival_may_share_a_week_and_move_in_only_while_they_are_the_companion() -> None:
    sim = befriended("workshop")
    person = who(sim)
    person.id = RIVAL.id
    with pytest.raises(Rejected, match="walks their own road"):
        weeks._check_person(sim.state, DATA, person.id, 7, None)
    sim.state.companion = Companion(npc=person.id, style="stone_life", since_day=0)
    assert weeks._check_person(sim.state, DATA, person.id, 7, None).target == person.id
    call(sim, "offer_housemate", npc="Tam", room="workshop")


@pytest.mark.parametrize("pair", PAIRS)
def test_f11_every_order_that_strikes_may_draw_a_blow(pair: str) -> None:
    sim = fought(pair)
    card = companion.fight_card(sim.state, DATA)
    ally = now(sim).ally
    assert card is not None and ally is not None
    strikes = []
    for order in [o["id"] for o in card["orders"]]:
        companion.order(sim, order)
        rig(sim, 1)
        before, left = now(sim).foes[0].hp, ally.hits_left
        companion.act(sim, None)
        if now(sim).foes[0].hp == before:
            continue
        strikes.append(order)
        companion.draw(sim, now(sim).foes)
        assert ally.hits_left < left, order
    assert "strike" in strikes


# Who the rival is.


def test_d293_a_new_affinity_rival_has_two_affinities_the_character_lacks() -> None:
    seen = set()
    for seed in range(1, 13):
        sim = _made(1100)
        sim.rng = type(sim.rng).from_seed(seed)
        rival.introduce(sim)
        state, person = sim.state, sim.state.npcs[-1]
        assert state.rival_class is None and "_".join(state.rival_affinities) in PAIRS
        assert not {*state.rival_affinities} & {*state.affinities}
        assert person.role == f"rival, {rival.kind_of(state, DATA)}" and " and " in person.role
        seen.add(tuple(state.rival_affinities))
        count = len(sim.events)
        rival.introduce(sim)
        assert len(sim.events) == count
        assert replay(sim.events).rival_affinities == state.rival_affinities
    assert len(seen) == 3


def test_d309_an_older_save_loads_as_it_was_and_learns_their_affinities_at_the_next_commit() -> None:
    sim = known(None)
    old = replay(sim.events)
    assert (old.rival_class, old.rival_affinities, old.npcs[-1].role) == (
        "gravewalker",
        [],
        "rival, Gravewalker",
    )
    assert f"Rival: {RIVAL.name}, Stone and Life" in due_material(sim.state, WORLD)  # Told so from the start.
    companion.settle(sim)
    assert sim.state.rival_affinities == ["stone", "life"] and sim.state.rival_class is None
    assert sim.state.npcs[-1].role == "rival, Stone and Life"
    count = len(sim.events)
    companion.settle(sim)
    assert len(sim.events) == count and replay(sim.events) == sim.state


def test_d293_on_the_class_rules_nothing_changes() -> None:
    state = GameState(rival_class="seer")
    assert rival.magic_of(state, DATA) == [] and rival.kind_of(state, DATA) == "Seer"


# Coming along.


def test_d296_the_narrator_hears_that_the_rival_may_come_along_only_when_they_may() -> None:
    hint = "offer_companion works for them"
    assert hint in due_material(known().state, WORLD)
    assert hint not in due_material(known(word="neutral").state, WORLD)
    assert hint not in due_material(along().state, WORLD)


def test_d296_the_rival_is_asked_like_anyone_and_fights_with_their_pair() -> None:
    with pytest.raises(Rejected, match="neutral"):
        companion.offer(known(word="neutral"), RIVAL.name, "blade", **VALUES)
    sim = known()
    companion.offer(sim, RIVAL.name, "blade", **VALUES)
    assert "Stone and Life" in companion.offer_choices(sim.state, DATA)[0][2]
    companion.answer(sim, yes=False)
    assert sim.state.companion is None
    sim = along()
    assert f"[bold]{RIVAL.name} travels with you[/bold], with Stone and Life" in ledger_lines(sim.events)
    person = companion.with_you(sim.state)
    assert person is not None
    assert "Stone and Life" in str(companion.person_card(sim.state, DATA, person))
    companion.part(sim)
    assert companion.with_you(sim.state) is None and not person.gone
    assert replay(sim.events) == sim.state


def test_d296_nobody_else_fights_with_a_pair() -> None:
    sim = known()
    sim.state.npcs.append(
        Npc.model_validate(
            {"id": "tam", "name": "Tam", "role": "x", "tier": 1, "disposition": "trusted", "turn": 0}
        )
    )
    with pytest.raises(Rejected, match="style must be one of"):
        companion.offer(sim, "Tam", "stone_life", **VALUES)


@pytest.mark.parametrize(("pair", "trusted"), list(product(PAIRS, (True, False))))
def test_d297_both_at_once_only_for_someone_trusted_as_the_fight_began(pair: str, trusted: bool) -> None:
    sim = fought(pair, "trusted" if trusted else "friendly")
    card, ally = companion.fight_card(sim.state, DATA), now(sim).ally
    assert card is not None and ally is not None
    label = companion.style_of(DATA, pair).label
    assert card["style"] == f"{label} · with you"
    assert ("combine" in [o["id"] for o in card["orders"]]) == trusted
    assert ("order combine" in " ".join(allies.lines(sim.state, DATA))) == trusted
    if not trusted:
        with pytest.raises(Rejected, match="can "):
            companion.order(sim, "combine")
        return
    assert ORDER.search("I guard; companion: combine")
    companion.order(sim, "combine")
    sim.emit("effect_applied", {"kind": "damage", "amount": 20, "source": "hazard:x", "reason": "fall"})
    rig(sim, 1)
    hp, left, foe = sim.state.hp, ally.hits_left, now(sim).foes[0].hp
    companion.draw(sim, now(sim).foes)
    companion.act(sim, None)
    assert (sim.state.hp > hp) == (pair != "iron_light")
    assert (now(sim).foes[0].hp < foe) == (pair != "stone_life")
    assert ally.hits_left < left
    assert replay(sim.events) == sim.state


@pytest.mark.parametrize("pair", PAIRS)
def test_d297_both_at_once_is_half_of_each(pair: str) -> None:
    acts = companion.style_of(DATA, pair).acts
    both, others = acts["combine"], [a for name, a in acts.items() if name not in ("combine", "strike")]
    assert both.hit in (0, acts["strike"].hit // 2)
    assert both.heal in (0, max(a.heal for a in others) // 2)
    assert bool(both.hit) + bool(both.heal) + bool("cover" in acts) == 2


# The story while they are there, and while they are not.


def test_d296_no_scene_or_rumour_shows_a_rival_who_is_missing() -> None:
    sim = along()
    state = sim.state
    state.rival_god = "veshra"
    assert rival.due_scene(state, DATA) is not None
    assert "already travels with the character" in due_material(state, WORLD)
    assert state.companion is not None
    state.companion.search_until = state.day + 1
    assert rival.due_scene(state, DATA) is None
    state.companion.search_until = None
    companion.part(sim)
    assert "already travels" not in due_material(state, WORLD)
    state.npcs[-1].gone = True
    state.minutes += 30 * 1440
    rival.rumour(sim)
    assert rival.due_scene(state, DATA) is None and not state.rival_rumours


def test_d309_a_rival_who_lives_with_the_character_is_in_no_rumour_and_can_share_a_week() -> None:
    sim = known()
    state = sim.state
    state.minutes += 30 * 1440
    state.home = Home(town="cinder_ford", name="", rooms=["guest_room"])
    assert rival.own_road(state, DATA, RIVAL.id)
    state.home.housemates.append(Housemate(npc=RIVAL.id, room="guest_room"))
    later = turn(sim)
    later.turn += 40
    rival.rumour(later)
    assert not later.state.rival_rumours and not rival.own_road(later.state, DATA, RIVAL.id)


# What a betrayal was (D-288).


def test_d288_an_open_betrayal_keeps_its_reason_once_newer_deeds_push_it_out() -> None:
    def deed(text: str, kind: str) -> Remembered:
        return Remembered(text=text, up=kind == "help", day=0, turn=0, kind=kind)

    fields: dict[str, Any] = {"id": "tam", "name": "Tam", "role": "x", "tier": 1, "turn": 0}
    person = Npc.model_validate({**fields, "disposition": "wary"})
    person.deeds, person.betrayed = [deed("You sold the map.", "betrayal")], True
    assert person_line(person).count("You sold the map.") == 1  # Told among the last three.
    person.deeds += [deed(f"You helped {n}.", "help") for n in range(3)]
    assert person_line(person).endswith("Holds a betrayal not made right: You sold the map.")
    person.deeds[0].kind = ""  # An older save never wrote the kind down.
    assert re.search(r"not made right\.$", person_line(person))
    person.betrayed = False
    assert "You sold the map." not in person_line(person)
