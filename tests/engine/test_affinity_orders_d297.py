"""ENG-04. A companion's paired order follows their affinities and trust at fight start."""

import pytest

from pantheon.engine import companion, rival
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected
from pantheon.ui.cli.tap import ORDER
from tests.engine.test_affinity_rite import DATA, _made
from tests.engine.test_companion import VALUES, WOLF, now, rig
from tests.engine.test_rest_skills_regions import call


@pytest.mark.parametrize("pair", ["stone_life", "wind_growth", "iron_light"])
@pytest.mark.parametrize("trusted", [False, True])
def test_eng04_pair_orders(pair: str, trusted: bool) -> None:
    sim = _made(1100)
    assert DATA.rival
    found = DATA.rival
    sim.emit("rival_introduced", {"affinities": pair.split("_")})
    sim.emit(
        "npc_introduced",
        dict(id=found.id, name=found.name, role="rival", tier=1, disposition="trusted", turn=sim.turn),
    )
    assert rival.rival_of(DATA, sim.state)
    companion.offer(sim, found.name, "blade", **VALUES)
    companion.answer(sim, yes=True)
    if not trusted:
        sim.emit(
            "disposition_changed", {"id": found.id, "npc": found.name, "from": "trusted", "to": "friendly"}
        )
    person = companion.with_you(sim.state)
    assert person
    assert "Trusted" in str(companion.person_card(sim.state, DATA, person))
    call(sim, "start_fight", foes=[WOLF], reason="the wolf charges")
    fight = now(sim)
    assert fight.ally and fight.ally.style == pair
    card = companion.fight_card(sim.state, DATA)
    assert card
    menu = {o["id"]: o for o in card["orders"]}
    assert all(name.title() in card["style"] for name in pair.split("_"))
    assert ("combine" in menu) == trusted
    if not trusted:
        with pytest.raises(Rejected):
            companion.order(sim, "combine")
        return
    assert ORDER.search("I guard; companion: combine")
    companion.order(sim, "combine")
    assert replay(sim.events) == sim.state
    assert menu["combine"]["next"] in " ".join(companion.lines(sim.state, DATA))
    sim.emit("effect_applied", {"kind": "damage", "amount": 20, "source": "hazard:x", "reason": "fall"})
    rig(sim, 1)
    hp, left, enemy = sim.state.hp, fight.ally.hits_left, fight.foes[0].hp
    companion.draw(sim, fight.foes)
    companion.act(sim, None)
    assert (sim.state.hp > hp) == (pair != "iron_light")
    assert (fight.foes[0].hp < enemy) == (pair != "stone_life")
    assert (fight.ally.hits_left < left) == (pair != "wind_growth")
    companion.order(sim, "back")
    assert replay(sim.events) == sim.state


def test_eng04_iron_light_trades_accuracy_for_protection() -> None:
    style = companion.style_of(DATA, "iron_light")
    combined = companion._combined(style)
    assert 0 < combined.hit < style.acts["strike"].hit
    assert style.acts["strike"].draw < combined.draw < style.acts["cover"].draw
