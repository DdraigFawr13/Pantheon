"""MF16.S8a: the new rules of docs/specs/varied-skills/s8.yaml as test code on the engine's own hooks, for test
fights only. S8b writes the real ones (typed, tagged, tested). Not here: Radiant Edge, which needs a new hook."""

from pantheon.engine.effects import Spend, _set_harm
from pantheon.engine.own.joined import Joined, on_ground
from pantheon.engine.own.parts import AGAIN, burn, chosen, fight_of, heal, lose, mark, marked, note, put
from pantheon.engine.traits import skill_cost

HURTS = ("burning", "bleeding", "drowning")


def now(state):
    return fight_of(state).exchange


def up_to(state, last):
    return state.fight is not None and last is not None and now(state) <= last


def foe_by(state, foe_id):
    return next((f for f in fight_of(state).standing if f.id == foe_id), None) if state.fight else None


def ended(sim, foe, condition):
    if foe.conditions.get(condition):
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})


def mend_foe(sim, foe, hits):
    """A stand-in: the game has no event for a foe that gets HP back."""
    back = min(foe.max_hp - foe.hp, hits * foe.hit_hp)
    if back > 0 and foe.hp > 0:
        sim.emit("foe_hit", {"foe": foe.id, "name": foe.name, "hits": 0, "damage": -back, "left": foe.hp + back,
                             "source": "own", "tag": "gets HP back"})


class Hearthward(Joined):
    def cast(self, sim, row, acts, target):
        if fight_of(sim.state).own.get("warmth") is None:
            note(sim, "warmth", now(sim.state))
        return []

    def end(self, sim, row, turn):
        since, p = fight_of(sim.state).own.get("warmth"), row.params
        if since is not None and turn.damage and now(sim.state) > since:
            heal(sim, min(p["most"], p["heal"] + p["more"] * (now(sim.state) - since - 1)), row.name, skill=True)
            note(sim, "warmth", None)


class Calm(Joined):
    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        foe = foe_by(sim.state, target)
        if skill.id == row.id and foe is not None and foe.conditions.get("lulled"):
            mend_foe(sim, foe, row.params["mends"])
        return []


class LayOnHands(Joined):
    def options(self, state, data, row, skill):
        low = [f.id for f in fight_of(state).reachable if f.hp * 100 <= f.max_hp * row.params["below"]]
        return ("you", *(f"foe {i}" for i in low))

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id != row.id or outcome.value == "failure":
            return []
        if choice == "you":
            heal(sim, row.params["self"], row.name, skill=True)
        elif foe := foe_by(sim.state, choice.split()[1]):
            mend_foe(sim, foe, row.params["foe"])
            note(sim, "touched", 1, foe)
        return []

    def check_bonus(self, state, data, row, check):
        foe = foe_by(state, check.target) if check.move == "settle" else None
        return row.params["settle"] if foe is not None and foe.own.get("touched") else 0


class Blessing(Joined):
    KINDS = {"attacks": ("attack",), "blocks": ("guard",), "words": ("settle",)}

    def options(self, state, data, row, skill):
        return tuple(self.KINDS)

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            for k in self.KINDS:
                note(sim, f"blessed_{k}", now(sim.state) + row.params["turns"] if k == choice else None)
        return []

    def check_bonus(self, state, data, row, check):
        if state.fight is None:
            return 0
        own = fight_of(state).own
        hit = any(check.move in moves and up_to(state, own.get(f"blessed_{k}")) for k, moves in self.KINDS.items())
        return row.params["bonus"] if hit else 0


class StopBleeding(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "bandage", now(sim.state) + row.params["turns"] - 1)
        return []

    def acted(self, sim, row, act):
        if act.kind == "attack":
            note(sim, "bandage", None)
        return []

    def end(self, sim, row, turn):
        if up_to(sim.state, fight_of(sim.state).own.get("bandage")):
            heal(sim, row.params["heal"], row.name, skill=True)


class Vigour(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "vigour", row.params["skills"])
        return []

    def acted(self, sim, row, act):
        left = fight_of(sim.state).own.get("vigour", 0)
        if left and act.skill is not None and act.skill.pool == "stamina":
            cost = min(skill_cost(sim.state, sim.rules.data, act.skill), sim.state.stamina_spent)
            sim.emit("pools_restored", {"mana": 0, "stamina": cost, "reason": row.name})
            note(sim, "vigour", left - 1 or None)
        return []


class HealingStrike(Joined):
    def hit(self, sim, row, blow):
        if blow.hits:
            stood = len(fight_of(sim.state).standing) + blow.felled
            heal(sim, row.params["heal"] * stood, row.name, skill=True)
        return []


class RefuseToFall(Joined):
    def sure(self, state, data, row, move, skill, target):
        low = state.hp * 100 < state.max_hp * row.params["below"]
        return move == "guard" and skill is not None and skill.lower() == row.id and low


class TakeTheirPain(Joined):
    def healed(self, sim, row, skill, asked, given):
        harm = fight_of(sim.state).harm if sim.state.fight else []
        if harm and harm[0]:
            _set_harm(sim, [0, *harm[1:]], f"{row.name}: this turn's part is gone")


class GraveChill(Joined):
    def hit(self, sim, row, blow):
        if blow.foe.hp > 0 and not blow.foe.own.get("grave_cold"):
            note(sim, "grave_cold", row.params["cut"], blow.foe)
        return []

    def acted(self, sim, row, act):
        if act.kind == "attack" and (foe := foe_by(sim.state, act.target)):
            note(sim, "was_hit", now(sim.state), foe)
        return []

    def blow(self, state, data, row, foe, percent):
        return percent * (100 - foe.own.get("grave_cold", 0)) // 100

    def end(self, sim, row, turn):
        for f in fight_of(sim.state).standing:
            cold = f.own.get("grave_cold")
            if cold and f.own.get("was_hit") != now(sim.state):
                most = row.params["elite" if f.threat == "elite" else "most"]
                note(sim, "grave_cold", min(most, cold + row.params["cut"]), f)


class WitherhandBlow(Joined):
    def hit(self, sim, row, blow):
        if blow.foe.hp <= 0:
            return []
        long = 99 if blow.foe.conditions.get("withered") else row.params["turns"]
        return [put(sim, blow.foe, "withered", long, row.name)]


class GraveShroud(Joined):
    def cast(self, sim, row, acts, target):
        mark(sim, "dusty")
        return []

    def end(self, sim, row, turn):
        for f in turn.hitters if marked(sim.state, "dusty") else ():
            note(sim, "dust", 1, f)

    def after_tick(self, sim, row, found):
        fight = fight_of(sim.state)
        fallen = sum(f.hp <= 0 for f in fight.foes)
        if fallen > fight.own.get("dust_fell", 0):
            for f in list(fight.standing):
                if f.own.get("dust"):
                    lose(sim, f, row.params["hits"], row.name)
            for f in fight.foes:
                note(sim, "dust", None, f)
        note(sim, "dust_fell", sum(f.hp <= 0 for f in fight.foes) or None)
        return []


class BorrowedBreath(Joined):
    def hit(self, sim, row, blow):
        if blow.hits:
            heal(sim, row.params["heal"], row.name, skill=True)
            if not blow.felled:
                note(sim, "breath_due", now(sim.state) + row.params["turns"], blow.foe)
        return []

    def end(self, sim, row, turn):
        for f in fight_of(sim.state).standing:
            if f.own.get("breath_due") == now(sim.state):
                burn(sim, row.params["heal"], row.name)


class GraveStep(Joined):
    def cast(self, sim, row, acts, target):
        mark(sim, "open_grave")
        return []

    def end(self, sim, row, turn):
        weak = [f for f in turn.hitters if 0 < f.hits_left <= row.params["hits"] and f.threat != "elite"]
        if marked(sim.state, "open_grave") and weak:
            lose(sim, weak[0], weak[0].hits_left, row.name)


class HastenRot(Joined):
    def _due(self, data, foe):
        return {c: n for c, n in foe.conditions.items() if n > 0 and c in HURTS}

    def asks_of(self, state, skill, foe):
        return ("armour", "wounds") if self._due(None, foe) else ()

    def hit(self, sim, row, blow):
        foe, p = blow.foe, row.params
        if foe.hp <= 0:
            return []
        if chosen(sim.state, row.id) != "wounds":
            return [put(sim, foe, "sundered", p["turns"], row.name)]
        due = self._due(None, foe)
        for c in due:
            ended(sim, foe, c)
        lose(sim, foe, min(p["most"], sum(due.values())), row.name)
        return []


class GraveBond(Joined):
    def options(self, state, data, row, skill):
        return tuple(f"foe {f.id}" for f in fight_of(state).reachable)

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id and outcome.value != "failure":
            heal(sim, row.params["now"], row.name, skill=True)
            for f in fight_of(sim.state).foes:
                note(sim, "bonded", now(sim.state) if choice == f"foe {f.id}" else None, f)
        return []

    def after_tick(self, sim, row, found):
        for f in fight_of(sim.state).foes:
            since = f.own.get("bonded")
            if since is not None and f.hp <= 0:
                note(sim, "bonded", None, f)
                held = max(1, now(sim.state) - since)
                heal(sim, min(row.params["most"], row.params["heal"] * held), row.name, skill=True)
        return []


class GatherBones(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "bones", 1)
        return []

    def acted(self, sim, row, act):
        s = sim.state
        up = s.fight.shell
        thick = up is not None and up.hp * 100 >= row.params["least"] * s.max_hp
        note(sim, "thick_shell", 1 if thick else None)
        return []

    def end(self, sim, row, turn):
        fight = fight_of(sim.state)
        if fight.own.get("bones") and fight.shell is None:
            note(sim, "bones", None)
            up = [f for f in turn.hitters if f.hp > 0]
            if up and fight.own.get("thick_shell"):
                lose(sim, up[-1], row.params["hits"], row.name)


class BloodlettingCut(Joined):
    def hit(self, sim, row, blow):
        if blow.foe.hp <= 0:
            return []
        note(sim, "cut_on", now(sim.state), blow.foe)
        return [put(sim, blow.foe, "bleeding", row.params["turns"], row.name)]

    def end(self, sim, row, turn):
        for f in fight_of(sim.state).standing:
            cut = f.own.get("cut_on")
            if cut is not None and cut < now(sim.state) and f.intent == "guard":
                ended(sim, f, "bleeding")
                note(sim, "cut_on", None, f)


class BloodLash(Joined):
    def hit(self, sim, row, blow):
        p, s = row.params, sim.state
        turns = min(p["most"], p["turns"] + p["quarter"] * (4 * (s.max_hp - s.hp) // s.max_hp))
        return [put(sim, blow.foe, "bleeding", turns, row.name)] if blow.foe.hp > 0 else []


def free_price(sim):
    """Clot: one HP price of a skill of yours is not taken."""
    left = fight_of(sim.state).own.get("clotted", 0)
    if left:
        note(sim, "clotted", left - 1 or None)
    return bool(left)


def give_back(sim, amount, name):
    sim.emit("effect_applied", {"kind": "heal", "amount": min(amount, sim.state.wounds), "source": "own", "reason": name})


def paid_now(sim):
    for t, p in reversed(sim.events):
        if t == "exchange_ended":
            return 0
        if t == "effect_applied" and p.get("source") == "blood_price":
            return p["amount"]
    return 0


class Clot(Joined):
    def heals_past_full(self, state, data, row, skill):
        return skill.id == row.id

    def cast(self, sim, row, acts, target):
        heal(sim, row.params["now"], row.name, skill=True)
        note(sim, "clotted", row.params["times"])
        return []

    def acted(self, sim, row, act):
        if act.kind == "attack" and (paid := paid_now(sim)) and free_price(sim):
            give_back(sim, paid, row.name)
        return []


class TasteOfBlood(Joined):
    def cast(self, sim, row, acts, target):
        turns = 0
        for f in fight_of(sim.state).standing:
            turns += f.conditions.get("bleeding", 0)
            ended(sim, f, "bleeding")
        if turns:
            heal(sim, min(row.params["most"], row.params["heal"] * turns), row.name, skill=True)
        return []


class ThickBlood(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "thick", 1)
        return []

    def blow(self, state, data, row, foe, percent):
        if not fight_of(state).own.get("thick"):
            return percent
        stop = {"held", "frightened", "lulled", "away", "kneeling"}
        coming = [f for f in fight_of(state).reachable if f.intent != "guard" and not stop & {c for c, n in f.conditions.items() if n}]
        return percent if not coming or foe is coming[0] else percent * (100 - row.params["less"]) // 100


class WarmBlood(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "warm", now(sim.state) + row.params["turns"])
        return []

    def acted(self, sim, row, act):
        if act.kind == "attack" and up_to(sim.state, fight_of(sim.state).own.get("warm")):
            heal(sim, row.params["heal"], row.name, skill=True)
        return []


class PainToPower(Joined):
    def asks_of(self, state, skill, foe):
        price = 8
        free = fight_of(state).own.get("clotted", 0)
        can = [n for n in (1, 2, 3) if free or state.hp > -(-state.max_hp * price * n // 100)]
        return ("nothing", *(f"pay {n}" for n in can)) if can else ()

    def _n(self, state, row):
        said = chosen(state, row.id)
        return int(said[-1]) if said and said != "nothing" else 0

    def extra_hits(self, state, data, row, foe, skill, acts):
        mine = skill is not None and skill.id == row.id
        n = self._n(state, row) if mine else 0
        return [Spend(row.name, "", 0, n)] if n else []

    def hit(self, sim, row, blow):
        n = self._n(sim.state, row)
        if n and not free_price(sim):
            burn(sim, n * row.params["price"], row.name)
        return []


class CostlyStrike(Joined):
    def brought_down(self, sim, row, foe):
        give_back(sim, paid_now(sim), row.name)
        return []


class Glare(Joined):
    def hit(self, sim, row, blow):
        if not (on_ground(sim.state, "icy") or on_ground(sim.state, "wet")):
            return []
        others = [f for f in fight_of(sim.state).reachable if f is not blow.foe]
        return [put(sim, f, "blinded", row.params["exchanges"], row.name) for f in others]


class OathboundStrike(Joined):
    def _on(self, state):
        return [f for f in fight_of(state).standing if up_to(state, f.own.get("duel"))]

    def hit(self, sim, row, blow):
        if blow.foe.hp > 0:
            for f in fight_of(sim.state).foes:
                note(sim, "duel", None, f)
            note(sim, "duel", now(sim.state) + row.params["turns"] - 1, blow.foe)
            return [put(sim, blow.foe, "sundered", row.params["turns"], row.name)]
        return []

    def blow(self, state, data, row, foe, percent):
        return 0 if foe.intent == "heavy" and up_to(state, foe.own.get("duel")) else percent

    def bars(self, state, row, move):
        return "you fight a fair duel: you can't block" if move == "guard" and state.fight and self._on(state) else None


class GhostHand(Joined):
    def reaches(self, state, data, row, foe, skill):
        return skill is not None and skill.id == row.id

    def extra_hits(self, state, data, row, foe, skill, acts):
        mine = skill is not None and skill.id == row.id and (foe.far or foe.walled or foe.under)
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []


class GhostpalmStrike(Joined):
    def hit(self, sim, row, blow):
        if blow.hits and blow.foe.hp > 0:
            more = blow.foe.own.get("palmed", 0) + row.params["bonus"]
            note(sim, "palmed", min(row.params["most"], more), blow.foe)
        return []

    def check_bonus(self, state, data, row, check):
        foe = foe_by(state, check.target) if check.move == "settle" else None
        return foe.own.get("palmed", 0) if foe is not None else 0


class SpiritGuide(Joined):
    """A stand-in: a second roll. The draft gives another move, which may be a different one."""

    def cast(self, sim, row, acts, target):
        note(sim, "guide", now(sim.state) + row.params["turns"])
        return []

    def luck(self, state, data, row, check):
        up = state.fight is not None and up_to(state, fight_of(state).own.get("guide"))
        return AGAIN if up and check.skill and check.skill.lower() != row.id else ""

    def lucky(self, sim, row, check):
        note(sim, "guide", None)


class SpiritsWarning(Joined):
    ORDER = ("attack", "mana", "block")

    def refusal(self, state, data, row, skill):
        return "the spirit will not come again in this fight" if fight_of(state).own.get("ignored") else None

    def cast(self, sim, row, acts, target):
        n = fight_of(sim.state).own.get("warned", 0) + 1
        note(sim, "warned", n)
        note(sim, "warned_for", now(sim.state) + 1)
        return []

    def acted(self, sim, row, act):
        own = fight_of(sim.state).own
        if own.get("warned_for") == now(sim.state):
            no = self.ORDER[(own["warned"] - 1) % 3]
            did = {"attack": act.kind == "attack", "block": act.kind == "guard",
                   "mana": act.skill is not None and act.skill.pool == "mana"}
            if did[no]:
                note(sim, "ignored", 1)
        return []


RULES = {
    "hearthward": Hearthward(), "bid_stillness": Calm(), "x_oathknight_lay_on_hands": LayOnHands(),
    "x_votary_blessing": Blessing(), "y_soothe": Joined(), "y_stop_bleeding": StopBleeding(), "y_vigour": Vigour(),
    "give_and_take": HealingStrike(), "one_more": RefuseToFall(), "take_their_pain": TakeTheirPain(),
    "grave_chill": GraveChill(), "witherhand_blow": WitherhandBlow(), "grave_shroud": GraveShroud(),
    "borrowed_breath": BorrowedBreath(), "grave_step": GraveStep(), "hasten_rot": HastenRot(),
    "x_gravewalker_grave_bond": GraveBond(), "gather_bones": GatherBones(), "bloodletting_cut": BloodlettingCut(),
    "blood_lash": BloodLash(), "scab_over": Clot(), "x_reaver_taste_of_blood": TasteOfBlood(),
    "thick_blood": ThickBlood(), "y_warm_blood": WarmBlood(), "y_pain_to_power": PainToPower(),
    "pay_up_front": CostlyStrike(), "glare": Glare(), "x_oathknight_oathbound_strike": OathboundStrike(),
    "cold_hand": GhostHand(), "ghostpalm_strike": GhostpalmStrike(), "y_lend_a_spirit": SpiritGuide(),
    "aunts_warning": SpiritsWarning(),
}
