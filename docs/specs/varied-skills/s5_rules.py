"""MF16.S5: a prototype of the 18 rules in `s5.yaml`, on the engine's own hooks, to try them in fights.
It is no game code: the builds write the real ones, with their tests. `s5.md` has the numbers.
`patch()` makes the changes that no hook of `engine/own/parts.py` can make; the spec lists them."""

from __future__ import annotations

from collections import Counter

from pantheon.engine import combat, foe_hp, magic
from pantheon.engine.effects import Spend
from pantheon.engine.own.parts import Path, fight_of, heal, lose, note

DID: Counter[str] = Counter()  # How often each rule changed anything.


def now(state):
    return fight_of(state).exchange


def own_of(state):
    return fight_of(state).own


def mine(skill, row):
    return skill is not None and skill.id == row.id


def pay(sim, n):  # Stands in for the event a build adds: mana that a rule takes.
    sim.emit("pools_restored", {"mana": -n, "stamina": 0, "reason": "a rule"})


def others(sim, foe):
    return [f for f in fight_of(sim.state).reachable if f is not foe]


class ForceBolt(Path):
    """After a good hit: into another foe (its attack is halved), or off balance (its own next is less)."""

    def after_hit(self, sim, row, blow):
        if mine(blow.skill, row):
            left = [f for f in others(sim, blow.foe) if f.intent != "guard"]
            if left:
                worst = max(left, key=lambda f: combat.blow_percent(sim.state, sim.rules.data, f))
                note(sim, "bumped", now(sim.state), worst)
                DID["force_bolt: into another"] += 1
            elif blow.foe.hp > 0:
                note(sim, "off_balance", now(sim.state) + 1, blow.foe)
                DID["force_bolt: off balance"] += 1
        return []

    def blow(self, state, data, row, foe, percent):
        if foe.own.get("bumped") == now(state):
            percent = percent * row.params["cut"] // 100
        if foe.own.get("off_balance") == now(state):
            percent = percent * (100 - row.params["less"]) // 100
        return percent


class Soften(Path):
    """It waits for the first turn attacks get through, takes half, and gives it back with your next hit."""

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if mine(skill, row):
            note(sim, "cushion", 1)
        return []

    def soften(self, state, data, row, percent):
        if percent > 0 and own_of(state).get("cushion"):
            return percent - percent * row.params["cut"] // 100, "The cushion takes half."
        return percent, ""

    def end(self, sim, row, turn):
        if turn.damage and own_of(sim.state).get("cushion"):
            note(sim, "cushion", None)
            note(sim, "cushion_full", 1)
            DID["soften_the_blow"] += 1

    def extra_hits(self, state, data, row, foe, skill, acts):
        return (
            [Spend("Soften the Blow", "", 0, row.params["hits"])] if own_of(state).get("cushion_full") else []
        )

    def after_hit(self, sim, row, blow):
        if own_of(sim.state).get("cushion_full"):
            note(sim, "cushion_full", None)
            DID["soften_the_blow: back"] += 1
        return []


class Flooring(Path):
    """It falls if it was about to attack; it can't attack next turn either if that was heavy."""

    def after_hit(self, sim, row, blow):
        foe = blow.foe
        if mine(blow.skill, row) and foe.hp > 0 and foe.intent != "guard":
            combat.apply_condition(sim, foe, "prone", row.params["exchanges"])
            DID["flooring_punch: falls"] += 1
            if (
                foe.intent == "heavy"
                and combat.own.put(sim, foe, "held", 2, "Flooring Punch").find("can't be") < 0
            ):
                DID["flooring_punch: heavy"] += 1
        return []


class Press(Path):
    """The foe is heavy; its next fall costs it hits."""

    def after_hit(self, sim, row, blow):
        if mine(blow.skill, row) and blow.foe.hp > 0:
            note(sim, "weight", now(sim.state) + row.params["exchanges"] - 1, blow.foe)
            note(sim, "weight_from", now(sim.state), blow.foe)
        return []

    def end(self, sim, row, turn):
        fell = set()
        for t, p in reversed(sim.events):
            if t == "exchange_ended":
                break
            if t == "condition_applied" and p.get("condition") == "prone":
                fell.add(p["foe"])
        for f in list(fight_of(sim.state).standing):
            if f.id in fell and f.own.get("weight", 0) >= now(sim.state):
                note(sim, "weight", None, f)
                lose(sim, f, row.params["hits"], "Press Down")
                DID["press_down"] += 1


class Grip(Path):
    """Held after the hit; each later turn, with any move: hold on for mana, or crush it."""

    def orders(self, state, row):
        up = any(f.own.get("grip", 0) for f in fight_of(state).standing)
        return ("hold", "crush") if up else ()

    def after_hit(self, sim, row, blow):
        if mine(blow.skill, row) and blow.foe.hp > 0:
            note(sim, "grip", row.params["exchanges"], blow.foe)
        return []

    def ordered(self, sim, row, choice):
        for f in list(fight_of(sim.state).standing):
            left = f.own.get("grip", 0)
            if not left:
                continue
            if choice == "hold" and sim.state.mana >= row.params["mana"]:
                pay(sim, row.params["mana"])
                note(sim, "gripped", now(sim.state), f)
                note(sim, "grip", left - 1 or None, f)
                DID["crushing_grip: hold"] += 1
            else:
                note(sim, "grip", None, f)
                if choice == "crush":
                    note(sim, "crushed", now(sim.state), f)
        return []

    def end(self, sim, row, turn):
        for f in list(fight_of(sim.state).standing):
            if f.own.get("crushed") == now(sim.state):
                lose(sim, f, row.params["hits"], "Crushing Grip")
                DID["crushing_grip: crush"] += 1

    def blow(self, state, data, row, foe, percent):
        return 0 if foe.own.get("gripped") == now(state) else percent


class FalseBlade(Path):
    """The foe waits for the second blade: next turn it blocks. Not two turns running."""

    def after_hit(self, sim, row, blow):
        foe, x = blow.foe, now(sim.state)
        if mine(blow.skill, row) and foe.hp > 0 and foe.own.get("waits_for_blade", -9) < x:
            note(sim, "waits_for_blade", x + 1, foe)
            DID["false_blade"] += 1
        return []


class FalsePit(Path):
    """It jumps back (no attack on you next turn, nor yours on it), or at you (+1 hit next turn)."""

    def after_hit(self, sim, row, blow):
        foe, x = blow.foe, now(sim.state)
        if foe.own.get("came_close") == x and blow.hits:
            DID["false_pit: close"] += 1
        if mine(blow.skill, row) and foe.hp > 0:
            key = "jumped_back" if others(sim, foe) and foe.hits_left > 1 else "came_close"
            note(sim, key, x + 1, foe)
            DID["false_pit: back"] += key == "jumped_back"
        return []

    def not_on_any(self, state, foe):
        return foe.own.get("jumped_back") == now(state)

    def ignores_guard(self, state, data, row, foe, skill):
        return foe.own.get("came_close") == now(state)

    def extra_hits(self, state, data, row, foe, skill, acts):
        return (
            [Spend("False Pit", "", 0, row.params["hits"])] if foe.own.get("came_close") == now(state) else []
        )

    def blow(self, state, data, row, foe, percent):
        return 0 if foe.own.get("jumped_back") == now(state) else percent


class Shimmer(Path):
    """Attacks miss 1 time in 3 for 3 turns, but a foe you hit sees you clearly."""

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if mine(skill, row):
            note(sim, "blurred", now(sim.state) + row.params["exchanges"] - 1)
            for f in fight_of(sim.state).standing:
                note(sim, "sees", None, f)
        return []

    def after_hit(self, sim, row, blow):
        if blow.hits:
            note(sim, "sees", 1, blow.foe)
        return []

    def strays(self, sim, row, foe):
        if own_of(sim.state).get("blurred", -1) < now(sim.state) or foe.own.get("sees"):
            return None
        if sim.rng.roll("world", row.params["one_in"]) == 1:
            DID["shimmer"] += 1
            return "It strikes at a blur."
        return None


class SlowMotion(Path):
    """The foe's next attack hangs in the air, and lands with the one after it."""

    def after_hit(self, sim, row, blow):
        foe = blow.foe
        if foe.own.get("late_points"):
            note(sim, "late_points", None, foe)  # A good hit stops both.
            DID["slow_motion: both stopped"] += 1
        if mine(blow.skill, row) and foe.hp > 0:
            note(sim, "slowed_from", now(sim.state), foe)
        return []

    def drawn(self, sim, row):
        """The next move is shown: an attack hangs, a block does not."""
        for f in fight_of(sim.state).standing:
            if f.own.get("slowed_from") is None:
                continue
            points = combat.blow_percent(sim.state, sim.rules.data, f)
            if points:
                note(sim, "late_points", points, f)
                note(sim, "hangs", now(sim.state), f)
                note(sim, "slowed_from", None, f)
                DID["slow_motion: hangs"] += 1

    def blow(self, state, data, row, foe, percent):
        if foe.own.get("hangs") == now(state):
            return 0
        return percent + foe.own.get("late_points", 0) * row.params["late"] // 100 if percent else 0

    def end(self, sim, row, turn):
        for f in turn.hitters:
            if f.own.get("late_points") and f.own.get("hangs") != now(sim.state):
                note(sim, "late_points", None, f)


class TooLate(Path):
    """You let it act first: 1 more hit, but the hit doesn't stop its attack."""

    def extra_hits(self, state, data, row, foe, skill, acts):
        return [Spend("Too Late", "", 0, row.params["hits"])] if mine(skill, row) else []


class DaysOfHealing(Path):
    """It gathers, 4 % a turn to 16, until taken with any move."""

    def orders(self, state, row):
        return ("take",) if own_of(state).get("days") else ()

    def heals_past_full(self, state, data, row, skill):
        return mine(skill, row)

    def quick(self, row, skill):
        return mine(skill, row)

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if mine(skill, row):
            note(sim, "days", now(sim.state))
        return []

    def ordered(self, sim, row, choice):
        if choice == "take":
            turns = min(row.params["most"], now(sim.state) - own_of(sim.state)["days"])
            heal(sim, turns * row.params["percent"], row.name, skill=True)
            note(sim, "days", None)
            DID[f"days_of_healing: {turns}"] += 1
        return []


class StandStill(Path):
    """Out of time: it does nothing, and hits on it land together at the end, with 1 more."""

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if mine(skill, row) and outcome in combat.CLEAN:
            foe = next(f for f in fight_of(sim.state).foes if f.id == target)
            foe_end = now(sim.state) + row.params["exchanges"] - 1
            note(sim, "still_to", foe_end, foe)
            combat.apply_condition(sim, foe, "held", row.params["exchanges"])
        return []

    def after_tick(self, sim, row, found):
        for f in list(fight_of(sim.state).standing):
            if f.own.get("still_to") == now(sim.state):
                kept = f.own.get("still_hits", 0)
                note(sim, "still_to", None, f)
                note(sim, "still_hits", None, f)
                if kept:
                    lose(sim, f, kept + row.params["hits"], "Stand Still")
                    DID[f"stand_still: {kept}"] += 1
        return []


class SandSpray(Path):
    """Sand stays in the eyes until the foe gives up its next block to wipe them."""

    def after_hit(self, sim, row, blow):
        if mine(blow.skill, row) and blow.foe.hp > 0:
            note(sim, "sand_in_eyes", 1, blow.foe)
        return []

    def blow_cut(self, state, data, row, foe):
        return row.params["less"] if foe.own.get("sand_in_eyes") else 0

    def check_bonus(self, state, data, row, check):
        foe = next((f for f in fight_of(state).foes if f.id == check.target), None) if state.fight else None
        return row.params["surer"] if foe is not None and foe.own.get("sand_in_eyes") else 0

    def ignores_guard(self, state, data, row, foe, skill):
        return bool(foe.own.get("sand_in_eyes"))

    def end(self, sim, row, turn):
        for f in fight_of(sim.state).standing:
            if f.intent == "guard" and f.own.get("sand_in_eyes"):
                note(sim, "sand_in_eyes", None, f)
                DID["sand_spray: wiped"] += 1


class GritStrike(Path):
    """Grit in the joints: each heavy attack costs the foe a hit, for the fight."""

    def after_hit(self, sim, row, blow):
        if mine(blow.skill, row) and blow.foe.hp > 0 and not blow.foe.own.get("grit"):
            note(sim, "grit", now(sim.state), blow.foe)
        return []

    def end(self, sim, row, turn):
        for f in list(fight_of(sim.state).standing):
            since = f.own.get("grit")
            if since and since < now(sim.state) and f.intent == "heavy" and f in turn.hitters:
                lose(sim, f, row.params["hits"], "Grit Strike")
                DID[f"grit_strike: {f.intent}"] += 1


class DustCloak(Path):
    """Each foe that attacks kicks up dust: the more of them, the less next turn's attacks do."""

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if mine(skill, row):
            note(sim, "dust_at", now(sim.state))
        return []

    def end(self, sim, row, turn):
        if own_of(sim.state).get("dust_at") == now(sim.state):
            note(sim, "kicked_up", min(row.params["most"], len(turn.hitters)))
            DID[f"dust_cloak: {len(turn.hitters)}"] += 1

    def blow(self, state, data, row, foe, percent):
        own = own_of(state)
        if own.get("dust_at") != now(state) - 1:
            return percent
        return percent * (100 - own.get("kicked_up", 0) * row.params["less"]) // 100


class ShiftingStep(Path):
    """No attack lands this turn; next turn only the foe you chose can reach you."""

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if mine(skill, row):
            note(sim, "shifted", now(sim.state))
            up = [f for f in fight_of(sim.state).reachable]
            best = min(up, key=lambda f: f.hits_left)
            note(sim, "between", now(sim.state) + 1, best)
        return []

    def slips(self, state, row):
        return "Shifting Step" if own_of(state).get("shifted") == now(state) else None

    def blow(self, state, data, row, foe, percent):
        x, up = now(state), fight_of(state).standing
        if own_of(state).get("shifted") != x - 1 or foe.own.get("between") == x:
            return percent
        return 0 if any(f.own.get("between") == x for f in up) else percent


class ArcaneBolt(Path):
    """A bolt that misses circles, and joins your next attack that hits."""

    def acted(self, sim, row, act):
        if mine(act.skill, row):
            for t, p in reversed(sim.events):
                if t == "exchange_ended":
                    break
                if t == "foe_hit" and p["foe"] == act.target:
                    return []
            if own_of(sim.state).get("arcane_landed") != now(sim.state):
                note(sim, "circling", 1)
                DID["arcane_bolt: circles"] += 1
        return []

    def extra_hits(self, state, data, row, foe, skill, acts):
        return [Spend("Arcane Bolt", "", 0, row.params["hits"])] if own_of(state).get("circling") else []

    def after_hit(self, sim, row, blow):
        note(sim, "arcane_landed", now(sim.state))
        if own_of(sim.state).get("circling"):
            note(sim, "circling", None)
            DID["arcane_bolt: joins"] += 1
        return []


class ArcaneWard(Path):
    """A quiet turn does not use it up: it blocks with the same roll on the first turn a foe attacks."""

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if mine(skill, row):
            stops = (
                100
                if outcome in combat.CLEAN
                else 50
                if outcome.name == "COST" or "COST" in outcome.name
                else 0
            )
            note(sim, "ward_up", stops or None)
            note(sim, "ward_at", now(sim.state))
        return []

    def soften(self, state, data, row, percent):
        own = own_of(state)
        if percent > 0 and own.get("ward_up") and own.get("ward_at") != now(state):
            return percent - percent * own["ward_up"] // 100, "The ward that waited blocks it."
        return percent, ""

    def end(self, sim, row, turn):
        own = own_of(sim.state)
        if turn.hitters and own.get("ward_up"):
            DID[
                "arcane_ward: waited" if own.get("ward_at") != now(sim.state) else "arcane_ward: at once"
            ] += 1
            note(sim, "ward_up", None)


RULES = {
    "force_bolt": ForceBolt(), "soften_the_blow": Soften(), "flooring_punch": Flooring(), "press_down": Press(),
    "crushing_grip": Grip(), "false_blade": FalseBlade(), "false_pit": FalsePit(), "shimmer": Shimmer(),
    "slow_motion": SlowMotion(), "too_late": TooLate(), "days_of_healing": DaysOfHealing(),
    "stand_still": StandStill(), "sand_spray": SandSpray(), "grit_strike": GritStrike(),
    "dust_cloak": DustCloak(), "shifting_step": ShiftingStep(), "arcane_bolt": ArcaneBolt(),
    "arcane_ward": ArcaneWard(),
}  # fmt: skip


def patch():
    """What no hook can do today: change a foe's next move, a heal that gives nothing at once, and a hit that
    lands later."""
    next_intent, size, land = combat._next_intent, magic.mend_size, foe_hp.land

    def _next(sim, foe, used, lost_partner=False):
        if foe.own.get("waits_for_blade") == fight_of(sim.state).exchange + 1:
            return "guard"
        return next_intent(sim, foe, used, lost_partner)

    def _land(sim, foe, hits, size=None, **said):
        if foe.own.get("still_to") and hits > 0:
            note(sim, "still_hits", foe.own.get("still_hits", 0) + hits, foe)
            return foe_hp.Landed()
        return land(sim, foe, hits, size, **said)

    combat._next_intent = _next

    def _size(sim, skill, outcome, percent=None):
        return 0 if skill.id == "days_of_healing" else size(sim, skill, outcome, percent)

    combat.mend_size = _size
    foe_hp.land = _land
