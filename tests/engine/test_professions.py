"""Professions at work (M3.5 item 2, D-121 Assumed): profession levels and XP, `craft`, `gather`.

The recipes and gathering wait on the owner's form (`prof1`), so these tests use a fixture trade."""

from pantheon.engine.checks import Outcome
from pantheon.engine.professions import finish_craft, gain_profession_xp
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.world.loader import _craft_problems
from pantheon.world.schemas import Crafts, GameData, GatherFind, Gathering, Item, Recipe, Trade
from tests.engine.test_rest_skills_regions import DATA, call, make, refused, turn

HERB = Item(id="test_herb", name="Test herb", kind="material", value_cp=4)
RARE_HERB = Item(id="test_rare_herb", name="Rare herb", kind="material", value_cp=24, rarity="uncommon")
FINE_TONIC = Item(
    id="fine_healing_tonic",
    name="Fine tonic",
    kind="consumable",
    value_cp=72,
    rarity="uncommon",
    heal_percent=35,
)
TONIC = Recipe(
    id="test_tonic",
    profession="alchemist",
    output="healing_tonic",
    inputs={"test_herb": 2},
    hours=2,
    fine="fine_healing_tonic",
)
DRAUGHT = Recipe(
    id="test_draught", profession="alchemist", output="healing_tonic", inputs={"test_herb": 1}, level=5
)
CRAFTS = Crafts(
    trades={
        "alchemist": Trade(stat="intellect", category="craft"),
        "herbalist": Trade(stat="resolve", category="survival"),
    },
    recipes=(TONIC, DRAUGHT),
    gathering=(
        Gathering(
            profession="herbalist",
            hours=4,
            finds=(
                GatherFind(item="test_herb", weight=1),
                GatherFind(item="test_rare_herb", weight=1, level=3),
            ),
        ),
    ),
)
FIXTURE: GameData = DATA.model_copy(
    update={"crafts": CRAFTS, "items": (*DATA.items, HERB, RARE_HERB, FINE_TONIC)}
)


def alchemist(herbs: int = 4) -> Simulation:
    sim = make(profession="alchemist", data=FIXTURE)
    if herbs:
        sim.emit("item_changed", {"item": "test_herb", "quantity": herbs, "reason": "bought"})
    return turn(sim)


def assert_replays(sim: Simulation) -> None:
    assert replay([*getattr(sim, "history", []), *sim.events]) == sim.state


def test_d121_choosing_a_profession_starts_it_at_level_1() -> None:
    sim = make(profession="smith")
    assert sim.state.profession_level == 1 and sim.state.profession_xp == 0
    assert GameState().profession_level == 0


def test_d121_crafting_spends_materials_makes_the_item_and_passes_time() -> None:
    sim = alchemist()
    minutes = sim.state.minutes if hasattr(sim.state, "minutes") else None
    before = sim.state.inventory.get("healing_tonic", 0)
    result = call(sim, "craft", recipe="test_tonic", reason="a batch for the road")
    assert result["outcome"] in {o.value for o in Outcome}
    checks = [p for t, p in sim.events if t == "check_resolved"]
    assert checks[-1]["category"] == "craft" and checks[-1]["stat"] == "intellect"
    assert ["Alchemist level 1", 2] in checks[-1]["bonuses"]
    assert any(t == "time_advanced" and p["minutes"] == 120 for t, p in sim.events)
    if result["made"]:
        assert sim.state.inventory.get(result["made"], 0) == 1 + (
            before if result["made"] == "healing_tonic" else 0
        )
    assert result["profession_xp"] > 0 and sim.state.profession_xp == result["profession_xp"]
    assert minutes is None or sim.state.minutes != minutes
    assert_replays(sim)


def test_d121_outcomes_set_quality_and_what_is_lost() -> None:
    made = {}
    for outcome in Outcome:
        sim = alchemist(herbs=5)
        paid = finish_craft(sim, TONIC, outcome, "test")
        made[outcome] = (paid["made"], sim.state.inventory.get("test_herb", 0))
    assert made[Outcome.TRIUMPH] == ("fine_healing_tonic", 3)
    assert made[Outcome.SUCCESS] == ("healing_tonic", 3)
    assert made[Outcome.SUCCESS_AT_COST] == ("healing_tonic", 2)  # One more herb wasted.
    assert made[Outcome.FAILURE] == (None, 4)  # Half of 2 herbs lost.


def test_d121_a_failure_pays_a_third_of_the_xp() -> None:
    success, failure = alchemist(), alchemist()
    full = finish_craft(success, TONIC, Outcome.SUCCESS, "test")["profession_xp"]
    part = finish_craft(failure, TONIC, Outcome.FAILURE, "test")["profession_xp"]
    assert full == 60 and part == 19


def test_d121_crafting_is_refused_without_trade_level_or_materials() -> None:
    sim = alchemist(herbs=1)
    assert "missing materials: 1 test_herb (no town sells that)" in refused(
        sim, "craft", recipe="test_tonic", reason="x"
    )
    assert "level 5" in refused(sim, "craft", recipe="test_draught", reason="x")
    assert "no recipe" in refused(sim, "craft", recipe="nothing", reason="x")
    smith = turn(make(profession="smith", data=FIXTURE))
    assert "no recipes or gathering yet" in refused(smith, "craft", recipe="test_tonic", reason="x")
    herbalist = turn(make(profession="herbalist", data=FIXTURE))
    herbalist.emit("item_changed", {"item": "test_herb", "quantity": 2, "reason": "found"})
    assert "alchemist's recipe" in refused(herbalist, "craft", recipe="test_tonic", reason="x")


def test_d121_crafting_happens_once_a_turn_and_never_in_a_fight() -> None:
    sim = alchemist()
    call(sim, "craft", recipe="test_tonic", reason="one")
    sim.emit("item_changed", {"item": "test_herb", "quantity": 2, "reason": "more"})
    assert "once a turn" in refused(sim, "craft", recipe="test_tonic", reason="two")
    fighting = alchemist()
    call(
        fighting,
        "start_fight",
        foes=[{"name": "Rat", "tier": 1, "threat": "minion", "person": True}],
        reason="ambush",
    )
    assert "in a fight" in refused(fighting, "craft", recipe="test_tonic", reason="x")


def test_d121_profession_levels_cost_50_times_the_level_and_stop_at_70() -> None:
    sim = alchemist()
    gain_profession_xp(sim, 50 + 100 + 30, "test")
    assert sim.state.profession_level == 3 and sim.state.profession_xp == 30
    gain_profession_xp(sim, 10**7, "test")
    assert sim.state.profession_level == 70
    assert_replays(sim)


def test_d121_gathering_finds_items_open_at_the_profession_level() -> None:
    finds: set[str] = set()
    for seed in range(1, 15):
        sim = make(profession="herbalist", data=FIXTURE)
        sim.rng = type(sim.rng).from_seed(seed)
        sim = turn(sim)
        result = call(sim, "gather", reason="the riverbank")
        assert sim.state.inventory.get("test_herb", 0) == len(result["found"])
        assert any(t == "time_advanced" and p["minutes"] == 240 for t, p in sim.events)
        finds.update(result["found"])
        assert_replays(sim)
    assert finds == {"test_herb"}  # The rare herb needs level 3.


def test_d121_only_gatherers_gather() -> None:
    assert "does not gather" in refused(alchemist(), "gather", reason="x")


def test_d121_craft_data_is_checked() -> None:
    items = {i.id for i in FIXTURE.items}
    assert _craft_problems(FIXTURE, items) == []
    bad = CRAFTS.model_copy(
        update={
            "trades": {**CRAFTS.trades, "baker": Trade(stat="vigor", category="baking")},
            "recipes": (TONIC, TONIC.model_copy(update={"output": "nothing", "profession": "smith"})),
        }
    )
    problems = _craft_problems(FIXTURE.model_copy(update={"crafts": bad}), items)
    assert "crafts: unknown profession baker" in problems
    assert "crafts: trade baker has unknown category baking" in problems
    assert "recipe test_tonic: id used twice" in problems
    assert "recipe test_tonic: profession smith has no trade" in problems
    assert "recipe test_tonic: unknown item nothing" in problems


def test_d121_the_game_runs_without_crafts_yaml() -> None:
    assert DATA.crafts == Crafts() or DATA.crafts.trades
    sim = turn(make(profession="alchemist"))
    if not DATA.crafts.trades:
        assert "no recipes or gathering yet" in refused(sim, "craft", recipe="x", reason="x")


def test_d121_the_narrator_sees_the_recipes_open_at_the_level() -> None:
    from pantheon.narrator.assemble import state_view

    view = state_view(alchemist().state, FIXTURE)
    assert view["profession_level"] == 1
    assert view["trade"] == {"recipes": ["test_tonic: healing_tonic from 2 test_herb"]}
    assert "trade" not in state_view(make(profession="smith").state, DATA) or DATA.crafts.trades
