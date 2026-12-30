"""ENG-04. A Stone and Life ally can change duties without taking two turns."""

import pytest

from pantheon.engine import companion, rival
from pantheon.engine.timeline import Rejected, Simulation
from tests.engine.test_affinity_rite import DATA, _made
from tests.engine.test_companion import VALUES, WOLF, now, rig
from tests.engine.test_rest_skills_regions import call, turn


def recruit() -> Simulation:
    sim = _made(1100)
    rival.introduce(sim)
    assert DATA.rival is not None
    person = next(n for n in sim.state.npcs if n.id == DATA.rival.id)
    sim.state.rival_affinities = ["stone", "life"]
    person.disposition, person.trust = "trusted", 80
    companion.offer(sim, person.name, "blade", **VALUES)
    return sim


def test_eng04_offer_and_refusal() -> None:
    sim = recruit()
    assert "Stone" in companion.offer_choices(sim.state, DATA)[0][2]
    companion.answer(sim, yes=False)
    assert sim.state.companion is None


def test_eng04_stone_or_life() -> None:
    sim = recruit()
    companion.answer(sim, yes=True)
    sim = turn(sim)
    call(sim, "start_fight", foes=[WOLF], reason="they come")
    card = companion.fight_card(sim.state, DATA)
    assert card
    labels = {row["id"]: row["label"] for row in card["orders"]}
    assert "Stone" in labels["cover"] and "Life" in labels["tend"]
    fight = now(sim)
    assert fight.ally is not None
    rig(sim, 1)
    sim.emit("effect_applied", {"kind": "damage", "amount": 20, "source": "hazard:x", "reason": "fall"})
    hurt = sim.state.hp
    hp = fight.foes[0].hp
    companion.order(sim, "cover")
    companion.draw(sim, fight.foes)
    companion.act(sim, None)
    assert sim.state.hp == hurt and fight.ally.hits_left == 2
    companion.order(sim, "tend")
    companion.act(sim, None)
    assert sim.state.hp > hurt and fight.foes[0].hp == hp
    companion.order(sim, "back")
    before = sim.state.hp
    companion.act(sim, None)
    assert sim.state.hp == before
    fight.ally.hits_left = 0
    with pytest.raises(Rejected, match="down"):
        companion.order(sim, "tend")


def test_eng04_legacy_pair_can_part_and_replay() -> None:
    from pantheon.engine.state import replay

    sim = _made(1100)
    assert DATA.rival is not None
    found = DATA.rival
    sim.emit("rival_introduced", {"class_id": "gravewalker"})
    sim.emit(
        "npc_introduced",
        {
            "id": found.id,
            "name": found.name,
            "role": "rival, Gravewalker",
            "tier": 1,
            "disposition": "trusted",
            "turn": sim.turn,
        },
    )
    companion.offer(sim, found.name, "mender", **VALUES)
    companion.answer(sim, yes=True)
    person = companion.with_you(sim.state)
    assert person is not None
    rows = companion.person_card(sim.state, DATA, person)
    assert rows and "Stone and Life" in rows[0][1]
    assert replay(sim.events) == sim.state
    companion.part(sim)
    assert companion.with_you(sim.state) is None and not person.gone
    assert replay(sim.events) == sim.state


def test_eng04_ordinary_ally_cannot_claim_the_rivals_style() -> None:
    from tests.engine.test_companion import someone

    sim = someone("trusted")
    with pytest.raises(Rejected, match="matching survivor"):
        companion.offer(sim, "Tam", "stone_life", **VALUES)


def test_eng04_rival_presence_follows_the_party() -> None:
    from pantheon.narrator.assemble import _rival_lines

    sim = recruit()
    companion.answer(sim, yes=True)
    state = sim.state
    state.rival_god = "veshra"
    assert rival.due_scene(state, DATA) is not None
    assert "already travelling" in " ".join(_rival_lines(state, DATA))
    person = companion.with_you(state)
    assert person and state.companion
    state.companion.search_until = state.day + 1
    assert rival.due_scene(state, DATA) is None and not _rival_lines(state, DATA)
    state.companion.search_until = None
    assert rival.due_scene(state, DATA) is not None
    companion.part(sim)
    person.gone = True
    state.minutes += 10 * 1440
    assert rival.due_scene(state, DATA) is None and not _rival_lines(state, DATA)
    rival.rumour(sim)
    assert not state.rival_rumours
