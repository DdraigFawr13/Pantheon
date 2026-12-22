"""MF.S8a (D-176, ENG-01, ENG-02): one home, bought and grown with coin by the player's own commands."""

import ast
import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import home, tools
from pantheon.engine.calendar import MINUTES_PER_DAY
from pantheon.engine.state import GameState, RiftRun, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.loader import _home_problems
from tests.conftest import WORLD
from tests.engine import test_magic
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

ROOT = Path(__file__).resolve().parents[2]
assert DATA.home is not None
HOME = DATA.home
CHECK = {"stat": "vigor", "difficulty": "hard", "challenge_tier": 1, "stakes": "x"}
BASELINE = ROOT / "tests" / "fixtures" / "home" / "no_home_events.json"


def plain_run() -> list[list[Any]]:
    """What a home touches (checks, rest, craft, gather, train, a healer), played by someone with none."""
    log: list[list[Any]] = []
    for profession in ("alchemist", "herbalist"):
        sim = make(profession=profession)
        sim.emit("currency_changed", {"delta_cp": 50_000, "reason": "savings"})
        sim.emit("item_changed", {"item": "healing_herbs", "quantity": 6, "reason": "bought"})
        sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "a fall"})
        sim.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"})
        steps: list[tuple[str, dict[str, Any]]] = [
            ("advance_time", {"span": "rest"}),
            (
                "request_check",
                {"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "stakes": "x"},
            ),
            ("advance_time", {"span": "rest"}),
            ("craft", {"recipe": "healing_tonic"}) if profession == "alchemist" else ("gather", {}),
            ("train", {"skill": "lore", "days": 7}),
            ("cure_injury", {"healer": "shrine_priest"}),
            ("request_check", {"stat": "vigor", "difficulty": "hard", "challenge_tier": 1, "stakes": "x"}),
        ]
        for tool, args in steps:
            sim = turn(sim)
            call(sim, tool, **args, **({} if tool == "request_check" else {"reason": "x"}))
        sim = turn(sim)
        log += [[t, p] for t, p in sim.history]  # type: ignore[attr-defined]
    return json.loads(json.dumps(log))


def test_no_home_changes_nothing() -> None:
    assert plain_run() == json.loads(BASELINE.read_text(encoding="utf-8"))


def of(sim: Simulation, kind: str) -> list[dict[str, Any]]:
    return [p for t, p in sim.events if t == kind]


def rich(**kwargs: Any) -> Simulation:
    sim = make(**kwargs)
    sim.emit("currency_changed", {"delta_cp": 100_000, "reason": "savings"})
    return turn(sim)


def housed(*rooms: str, **kwargs: Any) -> Simulation:
    """At home in Cinder Ford, with these rooms built."""
    sim = rich(**kwargs)
    home.buy(sim)
    for room in rooms:
        home.build(sim, room)
    return turn(sim)


def away(sim: Simulation) -> Simulation:
    call(sim, "travel_to", place="greywater_shrine", reason="the road")
    return turn(sim)


def rest(sim: Simulation) -> Simulation:
    call(sim, "advance_time", span="rest", reason="a night's sleep")
    return sim


def says(sim: Simulation, step: Any, *args: Any) -> str:
    """A refused command's reason; it changed nothing."""
    before = len(sim.events)
    with pytest.raises(Rejected) as caught:
        step(sim, *args)
    assert len(sim.events) == before
    return str(caught.value)


# J1: buy it.


def test_eng01_buy_a_home() -> None:
    sim = rich()
    purse = sim.state.purse_cp
    home.buy(sim)
    assert sim.state.home is not None and sim.state.home.town == "cinder_ford"
    assert sim.state.home.rooms == [] and sim.state.home.spent_cp == HOME.place_cp
    assert purse - sim.state.purse_cp == HOME.place_cp
    assert any("Your home in Cinder Ford" in line for line in ledger_lines(sim.events, DATA))
    assert_replays(sim)


def test_eng01_a_home_costs_more_in_the_capitals_and_the_port() -> None:
    assert DATA.jobs is not None
    prices = {town: home.place_price(DATA, town) for town in DATA.jobs.towns}
    dear = {"halewick", "kaulgard", "saltmere"}
    assert {t for t, cp in prices.items() if cp == 2 * HOME.place_cp} == dear
    assert {cp for t, cp in prices.items() if t not in dear} == {HOME.place_cp}
    sim = rich()
    call(sim, "travel_to", place="halewick", reason="the road")
    sim = turn(sim)
    home.buy(sim)
    assert of(sim, "currency_changed")[0]["delta_cp"] == -2 * HOME.place_cp


def test_eng02_buy_refusals() -> None:
    poor = turn(make())
    assert "costs" in says(poor, home.buy)
    assert "town with a job board" in says(away(rich()), home.buy)
    assert "already" in says(housed(), home.buy)


@pytest.mark.parametrize("step", ["buy", "build", "sell"])
def test_eng02_no_home_commands_in_a_fight_a_rift_or_downed(step: str) -> None:
    start = rich if step == "buy" else housed

    def ask(sim: Simulation) -> str:
        return says(sim, getattr(home, step), *(["workshop"] if step == "build" else []))

    sim = start()
    call(sim, "start_fight", foes=[{"name": "a cutthroat", "tier": 1, "threat": "minion", "person": True}],
         reason="x")  # fmt: skip
    assert "fight" in ask(sim)
    sim = start()
    sim.emit("downed", {"reason": "x"})
    assert "Downed" in ask(sim)
    sim = start()
    sim.emit("rift_entered", {"rift": "sunken_stair"})
    assert "rift" in ask(sim)


def test_eng01_name_the_home() -> None:
    sim = away(housed())
    assert home.title(sim.state, DATA) == "Your home in Cinder Ford"
    home.rename(sim, "  The Dry Attic ")
    assert home.title(sim.state, DATA) == "The Dry Attic"
    assert "The Dry Attic" in "\n".join(ledger_lines(sim.events, DATA))
    for bad in ("", "   ", "x" * 41, "two\nlines"):
        assert "1 to 40" in says(sim, home.rename, bad)
    assert "no home" in says(rich(), home.rename, "Nowhere")
    assert_replays(sim)


# J2: it grows.


def test_eng01_build_a_room() -> None:
    sim = housed()
    purse = sim.state.purse_cp
    home.build(sim, "yard")
    room = HOME.room("yard")
    assert room is not None and sim.state.home is not None
    assert sim.state.home.rooms == ["yard"] and purse - sim.state.purse_cp == room.cost_cp
    assert sim.state.home.spent_cp == HOME.place_cp + room.cost_cp
    assert any("Practice yard" in line for line in ledger_lines(sim.events, DATA))
    assert_replays(sim)


def test_eng02_build_refusals() -> None:
    assert "no home" in says(rich(), home.build, "workshop")
    sim = housed("workshop")
    assert "already" in says(sim, home.build, "workshop")
    assert "workshop" in says(sim, home.build, "throne_room")  # It names what can be built.
    assert "Cinder Ford" in says(away(housed()), home.build, "workshop")
    sim.emit("currency_changed", {"delta_cp": -sim.state.purse_cp + 6_999, "reason": "spent"})
    assert "costs" in says(sim, home.build, "herb_bed")


def test_eng02_only_the_player_spends() -> None:
    """No narrator tool spends on the home: the engine's tools and the narrator never name such a command."""
    spenders = {
        node.name
        for node in ast.parse((ROOT / "src/pantheon/engine/home.py").read_text(encoding="utf-8")).body
        if isinstance(node, ast.FunctionDef)
        and {c.value for c in ast.walk(node) if isinstance(c, ast.Constant)}
        & {"home_bought", "home_built", "home_sold", "home_named"}
    }
    assert spenders == {"buy", "build", "sell", "rename"}
    source = ROOT / "src/pantheon"
    for path in [*(source / "engine").glob("*.py"), *(source / "narrator").glob("*.py")]:
        used = {
            n.attr
            for n in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "home"
        }
        assert not used & spenders, path
    assert not [name for name in tools._TOOLS if "home" in name]


# J3: it gives something back.


def test_eng04_rested_counts_once_in_odds_and_roll() -> None:
    sim = housed()
    plain = check_preview(sim.state, DATA, CHECK).chance
    rest(sim)
    sim = turn(sim)
    assert sim.state.rested and sim.state.home is not None and sim.state.home.rested_day == 0
    assert check_preview(sim.state, DATA, CHECK).chance == plain + HOME.rested_bonus
    call(sim, "request_check", **CHECK)
    rolled = of(sim, "check_resolved")[0]
    assert rolled["chance"] == plain + HOME.rested_bonus
    assert ["Rested at home", HOME.rested_bonus] in rolled["bonuses"]
    assert not sim.state.rested and check_preview(sim.state, DATA, CHECK).chance == plain
    assert_replays(sim)


def test_eng04_rested_comes_once_a_day_and_waits() -> None:
    sim = turn(rest(housed()))
    call(sim, "request_check", **CHECK)
    sim = turn(sim)
    assert not rest(sim).state.rested  # The second rest of day 0.
    sim = turn(sim)
    call(sim, "advance_time", span="day", reason="x")
    sim = turn(rest(turn(sim)))
    call(sim, "advance_time", span="days", count=2, reason="x")
    assert sim.state.rested
    sim = turn(rest(turn(sim)))  # A second one waiting does not add up.
    assert check_preview(sim.state, DATA, CHECK).chance == HOME.rested_bonus + (
        check_preview(sim.state.model_copy(update={"rested": False}), DATA, CHECK).chance or 0
    )


def test_eng04_healing_rest_counts_and_a_rest_elsewhere_does_not() -> None:
    sim = housed()
    sim.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"})
    call(sim, "apply_effect", kind="heal", source="rest", reason="sleep")
    assert sim.state.rested and sim.state.wounds == 0
    assert not rest(away(housed())).state.rested
    assert not rest(rich()).state.rested
    sim = housed()
    call(sim, "advance_time", span="day", reason="only a rest counts")
    call(sim, "advance_time", span="short_rest", reason="nor a short one")
    assert not sim.state.rested


def test_eng04_rested_leaves_other_rolls_alone() -> None:
    def keeps(sim: Simulation, tool: str, **args: Any) -> None:
        call(sim, tool, **args)
        assert sim.state.rested
        for check in of(sim, "check_resolved"):
            assert "Rested at home" not in [name for name, _ in check.get("bonuses", [])]

    sim = housed(profession="herbalist")
    sim = turn(rest(sim))
    trial = {**CHECK, "trial_hook": 1}
    plain = sim.state.model_copy(update={"rested": False})
    assert check_preview(sim.state, DATA, trial).chance == check_preview(plain, DATA, trial).chance
    keeps(sim, "gather", reason="x")
    sim = turn(sim)
    keeps(sim, "start_fight", foes=[{"name": "a cutthroat", "tier": 1, "threat": "minion", "person": True}],
          reason="x")  # fmt: skip
    keeps(sim, "fight_move", move="attack", stat="agility", target="f1")
    spell = test_magic.character("mending_tide")  # Its own data and no home: only the spell matters here.
    spell.emit("home_bought", {"town": "cinder_ford", "name": "", "cost_cp": 0})
    spell.emit("home_rested", {"day": 0})
    spell.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"})
    mend = {
        "skill": "mending_tide",
        "purpose": "mend",
        "target": "self",
        "stat": "resolve",
        "challenge_tier": 1,
    }
    odds = check_preview(spell.state, spell.rules.data, mend).chance
    spell.state.rested = False
    assert check_preview(spell.state, spell.rules.data, mend).chance == odds
    spell.state.rested = True
    keeps(spell, "cast", **mend)


@pytest.mark.parametrize(("profession", "tool"), [("alchemist", "craft"), ("herbalist", "gather")])
def test_eng04_workshop_bonus_only_at_home(profession: str, tool: str) -> None:
    def bonuses(sim: Simulation) -> list[list[Any]]:
        sim.emit("item_changed", {"item": "healing_herbs", "quantity": 6, "reason": "bought"})
        call(sim, tool, **({"recipe": "healing_tonic"} if tool == "craft" else {}), reason="x")
        return list(of(sim, "check_resolved")[0]["bonuses"])

    assert ["Workshop", 5] in bonuses(housed("workshop", profession=profession))
    assert "Workshop" not in str(bonuses(housed(profession=profession)))
    assert "Workshop" not in str(bonuses(away(housed("workshop", profession=profession))))


def test_eng09_herb_bed_once_a_day_and_never_past_three() -> None:
    def tonics(sim: Simulation) -> int:
        return sim.state.inventory.get("healing_tonic", 0)

    def carry(sim: Simulation, count: int) -> None:
        if count != tonics(sim):
            change = {"item": "healing_tonic", "quantity": count - tonics(sim), "reason": "set"}
            sim.emit("item_changed", change)

    sim = housed("herb_bed")
    carry(sim, 1)
    assert tonics(rest(sim)) == 2
    assert any("herb bed" in line for line in ledger_lines(sim.events, DATA))
    sim = turn(sim)
    assert tonics(rest(sim)) == 2  # Once a day.
    for held, after in ((2, 3), (3, 3), (5, 5)):
        sim = turn(sim)
        call(sim, "advance_time", span="day", reason="x")
        sim = turn(sim)
        carry(sim, held)
        assert tonics(rest(sim)) == after
    assert sim.state.home is not None and sim.state.home.tonic_day == 1  # A full pack uses up no day.
    assert_replays(sim)


@pytest.mark.parametrize(("days", "more"), [(2, 0), (3, 1), (5, 1), (6, 2), (7, 2)])
def test_eng09_yard_adds_points(days: int, more: int) -> None:
    def points(sim: Simulation) -> int:
        call(sim, "train", skill="lore", days=days, reason="x")
        trained = of(sim, "trained")[0]
        assert trained["days"] == days and sim.state.minutes == days * MINUTES_PER_DAY
        ranks = sum(range(1, sim.state.skills.get("lore", 0) + 1))
        return int(trained["progress"]) + ranks * DATA.rewards.training.points_per_rank

    assert points(housed("yard")) == days + more
    assert points(housed()) == days


def test_eng09_sickroom_cure_at_home() -> None:
    def hurt(sim: Simulation) -> Simulation:
        sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "a fall"})
        return turn(sim)

    for healer in ("shrine_priest", "physician"):
        sim = hurt(housed("sickroom"))
        purse, minutes = sim.state.purse_cp, sim.state.minutes
        assert call(sim, "cure_injury", healer=healer, reason="x")["paid"] == "5 lsp"
        assert sim.state.injuries == [] and purse - sim.state.purse_cp == 5_000
        assert sim.state.minutes - minutes == 3 * MINUTES_PER_DAY
        assert "5 lsp" in "\n".join(ledger_lines(sim.events, DATA))
        assert_replays(sim)
    assert "Tallyhouse" in refused(hurt(housed()), "cure_injury", healer="physician", reason="x")
    sim = hurt(away(housed("sickroom")))
    assert call(sim, "cure_injury", healer="shrine_priest", reason="x")["paid"] == "1 gp"


def test_eng09_the_sickroom_works_in_a_town_with_no_shrine() -> None:
    sim = rich()
    call(sim, "travel_to", place="tallyhouse_of_brannock", reason="the road")
    sim = turn(sim)
    home.buy(sim)
    home.build(sim, "sickroom")
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "a fall"})
    call(sim, "cure_injury", healer="shrine_priest", reason="x")
    assert sim.state.injuries == []


def test_eng09_an_inn_in_the_home_town_counts_as_home() -> None:
    sim = housed()
    inn = {"name": "The Wet Lantern", "description": "an inn by the ford", "within": "cinder_ford"}
    call(sim, "introduce_location", region="ford_reaches", **inn)
    sim = turn(sim)
    call(sim, "travel_to", place=sim.state.locations[-1].id, reason="x")
    assert home.at_home(sim.state, DATA)
    in_a_rift = sim.state.model_copy(update={"rift": RiftRun(rift="sunken_stair")})
    assert not home.at_home(in_a_rift, DATA)
    assert rest(turn(sim)).state.rested


# J4: let it go.


def test_eng01_sell_asks_then_pays_half() -> None:
    sim = away(housed("workshop"))
    back = (HOME.place_cp + 7_000) // 2
    assert home.sale_price(sim.state, DATA) == back
    purse = sim.state.purse_cp
    home.sell(sim)
    assert sim.state.home is None and sim.state.purse_cp == purse + back
    assert any("Sold" in line for line in ledger_lines(sim.events, DATA))
    assert "no home" in says(sim, home.sell)
    assert_replays(sim)
    sim = turn(sim)
    call(sim, "travel_to", place="cinder_ford", reason="back")
    sim = turn(sim)
    home.buy(sim)
    assert sim.state.home is not None and sim.state.home.rooms == []


# J7 and the words the narrator and the page get.


def test_eng10_old_payloads_have_no_home() -> None:
    old = GameState().model_dump(mode="json")
    del old["home"], old["rested"]
    state = GameState.model_validate(old)
    assert state.home is None and not state.rested
    assert replay([]).home is None


def test_nar01_home_line() -> None:
    assert "Home:" not in due_material(rich().state, WORLD)
    sim = housed("workshop", "sickroom")
    line = next(x for x in due_material(sim.state, WORLD).splitlines() if x.startswith("Home:"))
    assert "Your home in Cinder Ford" in line and "is there now" in line
    assert "Workshop" in line and "Sickroom" in line and "5 lsp" in line and "Herb bed" not in line
    line = next(x for x in due_material(away(sim).state, WORLD).splitlines() if x.startswith("Home:"))
    assert "is away" in line


def test_eng02_home_table_problems_are_named() -> None:
    items = {i.id for i in DATA.items}
    assert _home_problems(DATA, items) == []
    rooms = HOME.rooms
    bad = HOME.model_copy(
        update={"tonic_item": "nectar", "rooms": (*rooms, rooms[0]), "place_percent": {"atlantis": 200}}
    )
    found = " ".join(_home_problems(DATA.model_copy(update={"home": bad}), items))
    assert "nectar" in found and rooms[0].id in found and "atlantis" in found


def test_canon_home_prices_match_the_price_list() -> None:
    text = (ROOT / "world" / "economy.md").read_text(encoding="utf-8")
    names = [(r.name, r.cost_cp) for r in HOME.rooms]
    for name, cost in names:
        assert f"| A room at home: {name} | {cost // 100} sp |" in text
    assert f"| A place of your own | {HOME.place_cp // 100} sp;" in text
