"""MF15.S10a: the twelve rules of docs/specs/joined-new.md as test code on the engine's own hooks, for test
fights only. S10b writes the real ones (typed, tagged, tested). `patch` keeps a creature still while its turn is
borrowed: the build asks that in `YourCreature` itself."""

from pantheon.engine import foe_hp
from pantheon.engine.effects import Spend, active, helped_at
from pantheon.engine.own import arcane, conjuring, illusion, poison, summoning
from pantheon.engine.own.joined import Mine
from pantheon.engine.own.parts import Later, burn, can_stop, fight_of, lose, mark, move_stock, note, pay, put
from pantheon.engine.own.time import _points
from pantheon.engine.traits import skill_data


def now(state):
    return fight_of(state).exchange


def number(sim, key):
    return fight_of(sim.state).own.get(key, 0)


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


class Pendulum(Mine):
    def hit(self, sim, row, blow):
        if blow.hits:
            note(sim, "pendulum", now(sim.state) + 2)
            note(sim, "pendulum_hits", 1)
        return []

    def end(self, sim, row, turn):
        if number(sim, "pendulum") != now(sim.state):
            return
        hits, foe = number(sim, "pendulum_hits"), helped_at(fight_of(sim.state))
        note(sim, "pendulum", None)
        if not turn.guarded:
            burn(sim, row.params["costs"], row.name)
        elif foe is not None:
            lose(sim, foe, hits, row.name)
            if hits < row.params["most"]:
                note(sim, "pendulum", now(sim.state) + 2)
                note(sim, "pendulum_hits", hits + 1)


class BurstingDouble(Mine):
    def cast(self, sim, row, acts, target):
        note(sim, "bursting", now(sim.state))
        return []

    def end(self, sim, row, turn):
        since = number(sim, "bursting")
        if not since:
            return
        double = illusion._row(sim.rules.data, illusion.DOUBLES)
        for foe in struck_a_double(sim):
            lose(sim, foe, row.params["hits"], row.name)
        if since == now(sim.state) and not illusion._held(sim.state):
            move_stock(sim, double, 1)
        elif not illusion._held(sim.state):
            note(sim, "bursting", None)


def struck_a_double(sim):
    found = []
    for kind, p in reversed(sim.events):
        if kind == "exchange_ended":
            break
        if kind == "blow_strayed" and "strikes a double" in p["tag"]:
            found.append(p["foe"])
    return [f for f in fight_of(sim.state).standing if f.id in found]


KINDS = {"sword": conjuring.BLADES, "shield": ("shield",), "net": ("net",)}


def stands(state, kind):
    return next((t for t in conjuring.things(state) if t.kind in KINDS[kind]), None)


class ThrowWhatStands(Mine):
    def options(self, state, data, row, skill):
        return tuple(k for k in KINDS if stands(state, k))

    def refusal(self, state, data, row, skill):
        return "nothing stands beside you" if skill.id == row.id and not conjuring.things(state) else None

    def picked(self, sim, row, choice):
        note(sim, "thrown", choice)

    def _thrown(self, state):
        return fight_of(state).own_words.get("thrown")

    def ignores_guard(self, state, data, row, foe, skill):
        return self.is_mine(skill, row) and self._thrown(state) == "sword"

    def extra_hits(self, state, data, row, foe, skill, acts):
        if not self.is_mine(skill, row):
            return []
        return [Spend(row.name, "", 0, row.params["sword" if self._thrown(state) == "sword" else "hits"])]

    def hit(self, sim, row, blow):
        kind = self._thrown(sim.state)
        if not blow.hits or kind is None:
            return []
        conjuring._end(sim, stands(sim.state, kind))
        if not blow.foe.hp or kind == "sword":
            return []
        name, turns = ("prone", row.params["down"]) if kind == "shield" else ("held", row.params["held"])
        return [put(sim, blow.foe, name, turns, f"{row.name}: {name} ({turns})")]


def its_attack(sim):
    """The foe the creature attacked this turn, if it did and one still stands."""
    fight = fight_of(sim.state)
    struck = fight.own.get(summoning.TOLD) and fight.own.get(summoning.SINCE) == fight.exchange
    return helped_at(fight) if struck and summoning.creature(sim.state) else None


def marks_of(sim, skill_id):
    """What a spell leaves on a foe it hits."""
    skill = skill_data(sim.state, sim.rules.data, skill_id)
    acts = active(sim.state, sim.rules.data, skill)
    return [(str(a.params["condition"]), int(a.params["exchanges"])) for a in acts if a.kind == "condition"]


def common_spells(state, data):
    found = [skill_data(state, data, i) for i in state.usable_skills]
    return [s for s in found if s and s.form == "bolt" and s.rarity == "common" and s.pool == "mana"]


class TeachASpell(Mine):
    def refusal(self, state, data, row, skill):
        if skill.id != row.id:
            return None
        ready = summoning.creature(state) and fight_of(state).own_words.get("last_spell")
        return None if ready else "you need a creature with you, and a Common attack spell used in this fight"

    def cast(self, sim, row, acts, target):
        note(sim, "taught", fight_of(sim.state).own_words["last_spell"])
        return []

    def acted(self, sim, row, act):
        if act.kind == "attack" and act.skill in common_spells(sim.state, sim.rules.data):
            note(sim, "last_spell", act.skill.id)
        return []

    def after_tick(self, sim, row, found):
        spell, foe = fight_of(sim.state).own_words.get("taught"), its_attack(sim)
        if not summoning.creature(sim.state):
            note(sim, "taught", None)
            return []
        if spell is None or foe is None or not pay(sim, "mana", row.params["mana"], row.name):
            return []
        lose(sim, foe, row.params["hits"], row.name)
        return [Later(foe, c, n, f"{row.name}: {c} ({n})") for c, n in marks_of(sim, spell) if foe.hp]


class BuriedSpell(Mine):
    def options(self, state, data, row, skill):
        return tuple(s.id for s in common_spells(state, data))

    def order_price(self, state, data, row, choice):
        spell = next((s for s in common_spells(state, data) if s.id == choice), None)
        return ("mana", spell.cost) if spell else None

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            note(sim, "buried_spell", choice)
            note(sim, "buried_at", now(sim.state))
        return []

    def acted(self, sim, row, act):
        spell = fight_of(sim.state).own_words.get("buried_spell")
        if spell is None or not act.last or number(sim, "buried_at") == now(sim.state):
            return []
        comes = [f for f in fight_of(sim.state).reachable if _points(sim.state, sim.rules.data, f) > 0]
        if not comes:
            return []
        foe = comes[0]
        note(sim, "buried_spell", None)
        note(sim, "sprung", now(sim.state), foe)
        mark(sim, arcane.CAST)
        lose(sim, foe, row.params["hits"], row.name)
        return [put(sim, foe, c, n, f"{row.name}: {c} ({n})") for c, n in marks_of(sim, spell) if foe.hp]

    def blow(self, state, data, row, foe, percent):
        return percent * (100 - row.params["cut"]) // 100 if foe.own.get("sprung") == now(state) else percent


class BrewPoison(Mine):
    def options(self, state, data, row, skill):
        return ("1 dose", "2 doses")

    def order_price(self, state, data, row, choice):
        return ("mana", row.params["mana"] * int(choice[0])) if choice.endswith(("dose", "doses")) else None

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        foe = helped_at(fight_of(sim.state))
        if skill.id == row.id and foe is not None:
            poison.give(sim, foe, int(choice[0]))
        return []


class ImaginaryPoison(Mine):
    def hit(self, sim, row, blow):
        if blow.hits and blow.foe.hp:
            note(sim, "imagined", now(sim.state) + row.params["exchanges"] - 1, blow.foe)
        return []

    def _faint(self, sim, row):
        worth = next(t for t in sim.rules.data.own_things if t.id == poison.DOSE).params["worth"]
        size = foe_hp.hit(sim.state, sim.rules.data)
        for foe in fight_of(sim.state).reachable:
            if foe.own.get("imagined", 0) >= now(sim.state):
                doses = foe.own.get(poison.DOSES, 0) + row.params["doses"]
                if doses * size * worth >= 100 * foe.hp:
                    foe_hp.fell(sim, foe, source="own", tag="poison it only believes in")

    def acted(self, sim, row, act):
        self._faint(sim, row)
        return []

    def end(self, sim, row, turn):
        self._faint(sim, row)


class PoisonedLongAgo(Mine):
    def hit(self, sim, row, blow):
        more = min(row.params["most"], now(sim.state)) - 1  # The path leaves the first.
        if not blow.hits or not blow.foe.hp or blow.foe.own.get("long_ago"):
            return []
        note(sim, "long_ago", 1, blow.foe)
        return [poison.give(sim, blow.foe, more)] if more else []


class Hourglass(Mine):
    def refusal(self, state, data, row, skill):
        up = fight_of(state).own.get("hourglass") or fight_of(state).own.get("glass_turned", 0) >= now(state)
        return "your hourglass still stands" if skill.id == row.id and up else None

    def cast(self, sim, row, acts, target):
        note(sim, "hourglass", now(sim.state))
        return []

    def _ran(self, state, row):
        since = fight_of(state).own.get("hourglass")
        return min(row.params["most"], now(state) - since) if since else 0

    def orders(self, state, row):
        return ("turn it over",) if self._ran(state, row) else ()

    def ordered(self, sim, row, choice):
        if choice == "turn it over":
            note(sim, "glass_turned", now(sim.state) + self._ran(sim.state, row) - 1)
            note(sim, "hourglass", None)
        return []

    def blow(self, state, data, row, foe, percent):
        since = fight_of(state).own.get("hourglass")
        runs = since and now(state) - since < row.params["most"]
        return percent * (100 - row.params["less"]) // 100 if runs else percent

    def extra_hits(self, state, data, row, foe, skill, acts):
        up = fight_of(state).own.get("glass_turned", 0) >= now(state)
        return [Spend(row.name, "", 0, row.params["hits"])] if up else []


class SandCopy(Mine):
    def options(self, state, data, row, skill):
        return tuple(k for k in KINDS if stands(state, k))

    def refusal(self, state, data, row, skill):
        return "nothing stands beside you" if skill.id == row.id and not conjuring.things(state) else None

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id != row.id:
            return []
        if choice == "sword":
            note(sim, "sand_sword", now(sim.state) + 1)
        else:
            up = conjuring.things(sim.state)
            conjuring._keep(sim, [*up, conjuring.Thing(choice, now(sim.state))])
        return []

    def end(self, sim, row, turn):
        foe = helped_at(fight_of(sim.state))
        if number(sim, "sand_sword") == now(sim.state) and foe is not None:
            lose(sim, foe, row.params["hits"], row.name)


class ArmYourCreature(Mine):
    def options(self, state, data, row, skill):
        return tuple(KINDS)

    def refusal(self, state, data, row, skill):
        return "you have no creature with you" if skill.id == row.id and not summoning.creature(state) else None

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id != row.id:
            return []
        if choice == "shield":
            note(sim, summoning.USES, number(sim, summoning.USES) + 1)
        else:
            note(sim, f"creature_{choice}", 1)
        return []

    def after_tick(self, sim, row, found):
        foe, fight = its_attack(sim), fight_of(sim.state)
        if fight.own.get("creature_sword") and foe is not None:
            note(sim, "creature_sword", None)
            lose(sim, foe, row.params["hits"], row.name)
        met = [f for f in fight.standing if f.own.get(summoning.TOOK) == now(sim.state)]
        if fight.own.get("creature_net") and met and can_stop(sim, met[0]):
            note(sim, "creature_net", None)
            return [Later(met[0], "held", 1, f"{row.name}: held (1)")]
        return []


STILL = "creature_still"


class TakeItsTurn(Mine):
    def refusal(self, state, data, row, skill):
        if skill.id != row.id:
            return None
        if not summoning.creature(state) or fight_of(state).own.get(STILL, 0) >= now(state):
            return "you need a creature that isn't standing still"
        return "a second move can't borrow a turn" if fight_of(state).extra_move else None

    def again(self, state, data, row, act):
        mine = act.skill is not None and act.skill.id == row.id and act.kind == "attack"
        return "Your creature stands still, and you make another move" if mine else None

    def acted(self, sim, row, act):
        if act.again == row.id:
            note(sim, STILL, now(sim.state) + row.params["exchanges"] - 1)
        return []


def patch():
    kept = summoning.YourCreature.takes_blow, summoning.YourCreature._wait

    def takes_blow(self, sim, row, foe):
        return None if number(sim, STILL) >= now(sim.state) else kept[0](self, sim, row, foe)

    def _wait(self, state, data):
        return max(kept[1](self, state, data), fight_of(state).own.get(STILL, 0) - now(state) + 1)

    summoning.YourCreature.takes_blow, summoning.YourCreature._wait = takes_blow, _wait


RULES = {
    "pendulum": Pendulum(),
    "bursting_double": BurstingDouble(),
    "throw_what_stands": ThrowWhatStands(),
    "teach_a_spell": TeachASpell(),
    "buried_spell": BuriedSpell(),
    "brew_poison": BrewPoison(),
    "imaginary_poison": ImaginaryPoison(),
    "poisoned_long_ago": PoisonedLongAgo(),
    "hourglass": Hourglass(),
    "sand_copy": SandCopy(),
    "arm_your_creature": ArmYourCreature(),
    "take_its_turn": TakeItsTurn(),
}
