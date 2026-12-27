"""MF.S8 (D-176, ENG-01, ENG-02): one home, bought and grown with coin by the player's own commands, the
housemate who runs a room (S8b), and trouble that shuts one."""

import ast
import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import home, tools
from pantheon.engine.calendar import MINUTES_PER_DAY
from pantheon.engine.checks import Outcome
from pantheon.engine.rng import STREAMS, RngStreams
from pantheon.engine.state import Companion, GameState, Grudge, Hook, RiftRun, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines, offer_choices, offer_terms, settle_offer
from pantheon.world.loader import _home_problems
from tests.conftest import WORLD
from tests.engine import test_magic
from tests.engine.test_companion import without_modifier
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn
from tests.engine.test_trust import deed, next_day, who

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
            if tool == "train":  # Seven days is past a call's limit now (MF.S10); the same training.
                tools.train_days(sim, tools.Train(**args, reason="x"))
            else:
                call(sim, tool, **args, **({} if tool == "request_check" else {"reason": "x"}))
        sim = turn(sim)
        log += [[t, p] for t, p in sim.history]  # type: ignore[attr-defined]
    return json.loads(json.dumps(log))


@pytest.mark.usefixtures("before_unique")
def test_no_home_changes_nothing() -> None:
    played = plain_run()
    for kind, p in played:
        if kind == "character_created":
            assert p.pop("prices") == 2 and p.pop("bars") == 2  # New prices and slower levels (D-256).
            assert p.pop("growth") == 1  # Skills that grow as they are used (D-258).
            assert p.pop("deeds") == 1  # New skills for big deeds (D-256).
            assert p.pop("feats") == 1  # Feats from levels (D-261).
    recorded = json.loads(BASELINE.read_text(encoding="utf-8"))
    for (kind, p), (_, was) in zip(played, recorded, strict=True):
        if kind == "check_resolved":  # Told as a modifier, its chance in whole steps of 5 (D-259).
            without_modifier(p)
            assert abs(p["chance"] - was.pop("chance")) <= 2 and p.pop("chance")
    assert played == recorded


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


def counted_already(sim: Simulation) -> Simulation:
    """As in a save from before D-223, where a second rest could end on a day that already had one."""
    assert sim.state.home is not None
    sim.state.home.rested_day = sim.state.home.tonic_day = sim.state.day + 1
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
        & {"home_bought", "home_built", "home_sold", "home_named", "home_repaired", "housemate_joined"}
    }
    assert spenders == {"buy", "build", "sell", "rename", "repair", "answer"}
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
    assert (
        sim.state.rested and sim.state.home is not None and sim.state.home.rested_day == 1
    )  # The next morning.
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
    assert not rest(counted_already(sim)).state.rested  # The second rest of one day.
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
    assert_replays(sim)
    sim = turn(sim)
    assert tonics(rest(counted_already(sim))) == 2  # Once a day.
    for held, after in ((2, 3), (3, 3), (5, 5)):
        sim = turn(sim)
        call(sim, "advance_time", span="day", reason="x")
        sim = turn(sim)
        carry(sim, held)
        assert tonics(rest(sim)) == after
    assert sim.state.home is not None and sim.state.home.tonic_day == 4  # A full pack uses up no day.


@pytest.mark.parametrize(("days", "more"), [(2, 0), (3, 1), (5, 1), (6, 2), (7, 2)])
def test_eng09_yard_adds_points(days: int, more: int) -> None:
    def points(sim: Simulation) -> int:
        tools.train_days(sim, tools.Train(skill="lore", days=days, reason="x"))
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


# J5: someone lives there (S8b).


def befriended(*rooms: str, word: str = "friendly", tier: int = 1, **kwargs: Any) -> Simulation:
    """At home with these rooms and a guest room, and Tam known from an earlier turn."""
    sim = housed(*rooms, "guest_room", **kwargs)
    call(sim, "introduce_npc", name="Tam", role="rifter", tier=tier, disposition="friendly")
    if word != "friendly":
        sim.emit("disposition_changed", {"id": who(sim).id, "npc": "Tam", "from": "friendly", "to": word})
    return turn(sim)


def offered(sim: Simulation, room: str) -> Simulation:
    call(sim, "offer_housemate", npc="tam", room=room)
    return turn(sim)


def kept(room: str, **kwargs: Any) -> Simulation:
    """Tam lives there and runs this room."""
    sim = offered(befriended(room, **kwargs), room)
    home.answer(sim, yes=True)
    return turn(sim)


def commit(sim: Simulation, story: bool = True) -> Simulation:
    home.settle(sim, story=story)
    return sim


def left(sim: Simulation) -> list[str]:
    return [p["reason"] for p in of(commit(sim), "housemate_left")]


def test_eng01_offer_housemate() -> None:
    sim = befriended("workshop")
    call(sim, "offer_housemate", npc="tam", room="workshop")
    assert sim.state.home is not None and sim.state.home.housemates == []
    assert [c for c, _ in offer_choices(sim.state, WORLD)] == ["housemate:yes", "housemate:no"]
    terms = offer_terms(sim.state, WORLD)["housemate:yes"]
    assert "workshop" in terms and "+10" in terms and "+5 without Tam" in terms
    assert "never answer" in "\n".join(home.lines(sim.state, DATA))
    commit(sim)
    assert sim.state.housemate_offer is not None  # It waits past the commit of its own turn.
    said = settle_offer(sim, "housemate:yes")
    assert "Tam" in said and sim.state.housemate_offer is None
    assert [(h.npc, h.room) for h in sim.state.home.housemates] == [(who(sim).id, "workshop")]
    assert any("Tam" in line and "workshop" in line for line in ledger_lines(sim.events, DATA))
    assert_replays(sim)


def test_eng02_only_the_player_welcomes() -> None:
    """No tool but the offer touches a housemate, and an offer never moves anyone in."""
    assert [name for name in tools._TOOLS if "housemate" in name] == ["offer_housemate"]
    sim = offered(befriended("workshop"), "workshop")
    home.answer(sim, yes=False)
    assert sim.state.housemate_offer is None and of(sim, "housemate_declined")[0]["reason"] == "refused"
    assert "nobody" in says(sim, home.answer, True)
    sim = offered(befriended("workshop"), "workshop")
    commit(sim, story=False)  # A command is no story turn.
    assert sim.state.housemate_offer is not None
    commit(sim)
    assert sim.state.housemate_offer is None and of(sim, "housemate_declined")[0]["reason"] == "lapsed"
    assert sim.state.home is not None and sim.state.home.housemates == []
    assert_replays(sim)


def test_eng02_offer_housemate_refusals() -> None:
    def no(sim: Simulation, room: str = "workshop", npc: str = "Tam") -> str:
        return refused(sim, "offer_housemate", npc=npc, room=room)

    sim = rich()
    call(sim, "introduce_npc", name="Tam", role="rifter", tier=1, disposition="friendly")
    assert "no home" in no(sim)
    home.buy(sim)
    home.build(sim, "workshop")
    assert "guest room" in no(sim)
    sim = befriended("workshop")
    assert "not built" in no(sim, "yard") and "not built" in no(sim, "throne_room")
    assert "guest room" in no(sim, "guest_room")
    assert "not someone" in no(sim, npc="Nobody")
    for word in ("neutral", "wary", "hostile"):
        assert word in no(befriended("workshop", word=word))
    assert "above" in no(befriended("workshop", tier=3)) and call(
        befriended("workshop", tier=2), "offer_housemate", npc="Tam", room="workshop"
    )
    call(sim, "offer_housemate", npc="Tam", room="workshop")
    assert "already" in no(sim)
    assert "one" in no(kept("workshop"))


def spoil(sim: Simulation, how: str) -> None:
    """Make Tam someone who cannot move in, on the state alone."""
    tam, state = who(sim), sim.state
    assert state.home is not None and DATA.rival is not None
    match how:
        case "betrayal":
            tam.betrayed = True
        case "Neutral":
            tam.disposition, tam.trust = "neutral", 0
        case "rival":
            tam.id = DATA.rival.id
            if state.housemate_offer is not None:
                state.housemate_offer.npc = tam.id
        case "grudge":
            state.grudges.append(
                Grudge(
                    id=1,
                    name="Tam",
                    person=True,
                    tier=1,
                    threat="standard",
                    cause="fled",
                    day=0,
                    returns_on=9,
                )
            )
        case "left behind":
            state.companion = Companion(npc=tam.id, style="blade", since_day=0, search_until=7)
        case "lost":
            tam.gone = True
        case "shut":
            state.home.shut = "guest_room"
        case "Downed":
            state.downed = True


@pytest.mark.parametrize(
    "how", ["betrayal", "Neutral", "rival", "grudge", "left behind", "lost", "shut", "Downed"]
)
def test_eng02_who_may_not_move_in_is_read_at_the_offer_and_at_the_yes(how: str) -> None:
    sim = befriended("workshop")
    spoil(sim, how)
    assert how.lower() in refused(sim, "offer_housemate", npc="Tam", room="workshop").lower()
    sim = offered(befriended("workshop"), "workshop")
    spoil(sim, how)
    assert how.lower() in says(sim, home.answer, True).lower()
    home.answer(sim, yes=False)  # No is always free.
    assert sim.state.housemate_offer is None


def test_eng04_a_kept_workshop_gives_more() -> None:
    sim = kept("workshop", profession="herbalist")
    call(sim, "gather", reason="x")
    assert ["Workshop", 10] in of(sim, "check_resolved")[0]["bonuses"]


def test_eng09_a_kept_herb_bed_gives_more_and_never_past_three() -> None:
    for held, after in ((0, 2), (1, 3), (2, 3), (3, 3)):
        sim = kept("herb_bed")
        change = held - sim.state.inventory.get("healing_tonic", 0)
        if change:
            sim.emit("item_changed", {"item": "healing_tonic", "quantity": change, "reason": "set"})
        rest(sim)
        assert sim.state.inventory.get("healing_tonic", 0) == after


@pytest.mark.parametrize(("days", "more"), [(1, 0), (2, 1), (5, 2), (6, 3)])
def test_eng09_a_kept_yard_gives_more(days: int, more: int) -> None:
    assert home.yard_points(kept("yard").state, DATA, days) == more


def test_eng09_a_kept_sickroom_costs_less() -> None:
    sim = kept("sickroom")
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "a fall"})
    purse = sim.state.purse_cp
    call(sim, "cure_injury", healer="physician", reason="x")
    assert purse - sim.state.purse_cp == 2_500


def test_eng09_someone_left_behind_runs_nothing() -> None:
    sim = kept("workshop")
    spoil(sim, "left behind")
    assert home.work_bonus(sim.state, DATA) == [("Workshop", 5)] and left(sim) == []
    assert "left behind" in home.lines(sim.state, DATA)[0]


def test_eng09_only_the_room_they_run_gives_more() -> None:
    sim = kept("workshop")
    home.build(sim, "yard")
    assert home.yard_points(sim.state, DATA, 6) == 2 and home.work_bonus(sim.state, DATA) == [
        ("Workshop", 10)
    ]


def test_eng09_every_room_with_an_effect_gives_more_when_kept() -> None:
    better = {"work_bonus": 1, "tonics": 1, "training_days": -1, "cure_cost_cp": -1}
    for room in HOME.rooms:
        if room.gives == "housemate":
            assert room.value == room.kept == 0
        else:
            assert room.value and room.kept and (room.kept - room.value) * better[room.gives] > 0


def test_eng09_housemate_moves_out() -> None:
    sim = kept("workshop")
    assert left(sim) == []
    deed(sim, "harm", "You sold their boots")  # Friendly to Neutral: they stay.
    assert who(sim).disposition != "wary" and left(sim) == []
    sim = next_day(sim)
    sim.emit("disposition_changed", {"id": who(sim).id, "npc": "Tam", "from": "friendly", "to": "wary"})
    assert left(sim) == ["trust"]
    assert sim.state.home is not None and sim.state.home.housemates == [] and who(sim)
    assert any("Tam" in line and "trust" in line for line in ledger_lines(sim.events, DATA))
    assert home.work_bonus(sim.state, DATA) == [("Workshop", 5)]
    assert_replays(sim)

    sim = kept("workshop", word="trusted")
    deed(sim, "betrayal", "You burned their letters")
    assert left(sim) == ["betrayal"]  # Even while the word itself is still a warm one.

    sim = kept("workshop")
    said = home.part(sim)
    assert "Tam" in said and of(sim, "housemate_left")[0]["reason"] == "choice"
    assert "nobody" in says(sim, home.part)

    sim = kept("workshop")
    home.sell(sim)
    assert of(sim, "housemate_left")[0]["reason"] == "sold" and sim.state.home is None and who(sim)
    assert_replays(sim)

    sim = kept("workshop")
    who(sim).gone = True  # A companion left behind and never found.
    assert left(sim) == ["lost"]


def test_eng02_selling_closes_an_open_offer() -> None:
    sim = offered(befriended("workshop"), "workshop")
    home.sell(sim)
    assert sim.state.housemate_offer is None and offer_choices(sim.state, WORLD) == []


# J6: trouble at the door (S8b).

VISIT = {"description": "Ode came to the door.", "due_condition": "now", "who": "Ode",
         "wants": "Wants the toll you owe.", "visit": True}  # fmt: skip


def troubled(*rooms: str, word: str = "wary", where: str = "home") -> Simulation:
    """Ode's visit is open, and a later turn has begun at home."""
    sim = housed(*rooms)
    call(sim, "introduce_npc", name="Ode", role="toll-man", tier=1, disposition=word)
    deed(sim, "harm" if word == "wary" else "kindness", "You did something Ode remembers", name="Ode")
    sim = next_day(sim)
    if where == "away":
        sim = away(sim)
    call(sim, "register_hook", **VISIT)
    return turn(sim)


def rolled(sim: Simulation, outcome: Outcome) -> Simulation:
    """A plain check this turn that came out as this."""
    check = call(sim, "request_check", **CHECK)["check_id"]
    sim.checks[check] = outcome
    return sim


def visit(sim: Simulation) -> Hook:
    return next(h for h in sim.state.hooks if h.visit)


def harm(sim: Simulation) -> dict[str, Any]:
    return call(sim, "resolve_hook", hook_id=visit(sim).id, reason="Ode broke the shelves", home_harmed=True)


def no_harm(sim: Simulation) -> str:
    reason = refused(sim, "resolve_hook", hook_id=visit(sim).id, reason="Ode broke it", home_harmed=True)
    assert not visit(sim).resolved
    return reason


def test_eng03_trouble_shuts_a_room() -> None:
    assert "home" in STREAMS
    sim = rolled(troubled("workshop", "herb_bed"), Outcome.FAILURE)
    assert visit(sim).at_home and "home_harmed" in "\n".join(home.lines(sim.state, DATA))
    others = {k: v for k, v in sim.rng.state().items() if k != "home"}
    shut = harm(sim)["home_harmed"]
    assert {k: v for k, v in sim.rng.state().items() if k != "home"} == others  # Its own stream.
    assert sim.state.home is not None and sim.state.home.shut in ("workshop", "herb_bed")
    assert HOME.room(sim.state.home.shut).name == shut  # type: ignore[union-attr]
    line = next(x for x in ledger_lines(sim.events, DATA) if shut in x)
    assert "1 lsp 7 sp 5 lcp" in line  # A quarter of 70 sp.
    assert_replays(sim)


def test_eng03_which_room_is_the_seeds_choice() -> None:
    picked = set()
    for seed in range(1, 13):
        sim = rolled(troubled("workshop", "herb_bed", "yard"), Outcome.FAILURE)
        sim.rng = RngStreams.from_seed(seed)
        picked.add(harm(sim)["home_harmed"])
    assert picked == {"Workshop", "Herb bed", "Practice yard"}


def test_eng02_harm_needs_a_failed_check() -> None:
    sim = troubled("workshop")
    assert "failed" in no_harm(sim)
    for passed in (Outcome.SUCCESS_AT_COST, Outcome.SUCCESS):
        assert "failed" in no_harm(rolled(troubled("workshop"), passed))
    call(
        sim, "resolve_hook", hook_id=visit(sim).id, reason="Ode was paid"
    )  # It can still close without harm.
    assert sim.state.home is not None and sim.state.home.shut is None


def test_eng02_a_failed_craft_is_not_a_failed_defence() -> None:
    sim = troubled("workshop")
    sim.checks["c99"] = Outcome.FAILURE  # What a fight move, a craft or a gather leaves.
    assert "failed" in no_harm(sim)


def test_eng09_a_failed_cast_counts() -> None:
    spell = test_magic.character("mending_tide")
    spell.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"})
    mend = {"skill": "mending_tide", "purpose": "mend", "target": "self", "stat": "resolve",
            "challenge_tier": 1}  # fmt: skip
    cast = call(spell, "cast", **mend)["check_id"]
    spell.checks[cast] = Outcome.FAILURE
    assert spell.failed_plainly()


def test_eng02_harm_refusals() -> None:
    def ready(*rooms: str, **kwargs: Any) -> Simulation:
        return rolled(troubled(*rooms, **kwargs), Outcome.FAILURE)

    assert "trouble" in no_harm(ready("workshop", word="friendly"))  # Help never harms.
    assert "at home" in no_harm(ready("workshop", where="away"))
    assert "no open room" in no_harm(ready())
    sim = ready("workshop", "herb_bed")
    assert sim.state.home is not None
    sim.state.home.shut = "herb_bed"
    assert "already" in no_harm(sim)
    sim = ready("workshop")
    home.sell(sim)
    assert "at home" in no_harm(sim)
    home.buy(sim)  # Another place: the trouble did not come to its door.
    home.build(sim, "yard")
    assert "at home" in no_harm(sim)


def shut(sim: Simulation, room: str) -> Simulation:
    price = home.repair_price(DATA, room)
    sim.emit("home_harmed", {"room": room, "name": "x", "cost_cp": price})
    return turn(sim)


def test_eng09_a_shut_room_gives_nothing() -> None:
    sim = kept("workshop")
    home.build(sim, "yard")
    assert home.work_bonus(shut(sim, "workshop").state, DATA) == []
    assert home.yard_points(sim.state, DATA, 6) == 2


def test_eng09_a_shut_guest_room_keeps_its_housemate_but_nobody_runs_a_room() -> None:
    sim = shut(kept("workshop"), "guest_room")
    assert left(sim) == [] and home.work_bonus(sim.state, DATA) == [("Workshop", 5)]
    home.repair(sim)
    assert home.work_bonus(sim.state, DATA) == [("Workshop", 10)]


def test_eng01_repair_opens_the_room() -> None:
    sim = housed("workshop", "yard")
    assert "nothing" in says(sim, home.repair)
    sim = shut(sim, "yard")
    assert "Cinder Ford" in says(away(shut(housed("yard"), "yard")), home.repair)
    purse, spent = sim.state.purse_cp, sim.state.home.spent_cp  # type: ignore[union-attr]
    home.repair(sim)
    assert sim.state.home is not None and sim.state.home.shut is None
    assert purse - sim.state.purse_cp == 2_250 and sim.state.home.spent_cp == spent  # Repairs earn nothing.
    assert any("Practice yard" in line for line in ledger_lines(sim.events, DATA))
    assert_replays(sim)
    poor = shut(housed("workshop"), "workshop")
    poor.emit("currency_changed", {"delta_cp": 1_749 - poor.state.purse_cp, "reason": "spent"})
    assert "costs" in says(poor, home.repair)
    down = shut(housed("workshop"), "workshop")
    down.state.downed = True
    assert "Downed" in says(down, home.repair)


def test_eng01_a_repair_is_rounded_up_to_the_copper() -> None:
    odd = HOME.model_copy(
        update={"rooms": tuple(r.model_copy(update={"cost_cp": 7_001}) for r in HOME.rooms)}
    )
    assert home.repair_price(DATA.model_copy(update={"home": odd}), "workshop") == 1_751


# J7 and the words the narrator and the page get.


def test_eng10_s8a_homes_load_with_nobody_and_nothing_shut() -> None:
    old = housed("workshop").state.model_dump(mode="json")
    del old["housemate_offer"], old["home"]["shut"], old["home"]["housemates"]
    state = GameState.model_validate(old)
    assert state.home is not None and state.home.shut is None and state.home.housemates == []
    assert not Hook(id=1, turn=1, description="x", due_condition="y").at_home


def test_nar01_home_line_names_the_housemate_and_the_shut_room() -> None:
    line = home.lines(kept("workshop").state, DATA)[0]
    assert "Tam lives there" in line and "+10" in line
    line = home.lines(shut(kept("workshop"), "workshop").state, DATA)[0]
    assert "Workshop [workshop] (shut" in line and "+10" not in line
    assert len(home.lines(housed("workshop").state, DATA)) == 1  # No word of harm with no trouble.


def test_mf_s8b_home_screen_shows_who_runs_a_room_and_what_is_shut() -> None:
    sim = kept("workshop")
    home.build(sim, "yard")
    card = home.screen(shut(sim, "yard").state, DATA)
    assert card is not None and "Tam lives with you" in card["sub"]
    rooms = {r["name"]: r for r in card["rooms"]}
    assert rooms["Workshop"]["pill"] == "Tam runs it" and "+5 without Tam" in rooms["Workshop"]["gives"]
    yard = rooms["Practice yard"]
    assert yard["pill"] == "shut" and yard["repair"] == "Repair · 2 lsp 2 sp 5 lcp" and yard["off"] == ""
    assert yard["gives"].startswith("Gives nothing until repaired. Then: 1 extra")
    assert "Tam lives here and runs the workshop" in rooms["Guest room"]["gives"]
    gone = home.screen(away(sim).state, DATA)
    assert gone is not None and "Cinder Ford" in next(r["off"] for r in gone["rooms"] if r["repair"])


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
