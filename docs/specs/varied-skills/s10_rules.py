"""MF16.S10a: a prototype of the rules in `s10.yaml`, on the engine's own hooks, to try them in fights. It is no
game code: S10b writes the real one, with its tests. Left out, as no simulated fight can judge them: Steal, Back Way,
Quick Fix's item and Grapple Line's way out. `s10.md` has the numbers measured with it."""

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Spend
from pantheon.engine.magic import apply_condition
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Later, fight_of, heal, lose, note
from pantheon.engine.state import RUSHES

CLEAN = (Outcome.TRIUMPH, Outcome.SUCCESS)
PRONE = "prone"


def foe_of(state, foe_id):
    return next((f for f in fight_of(state).standing if f.id == foe_id), None)


class Guard(Joined):
    """A block with a rule: `fully` is called at the turn's end if the block worked and nothing got through."""

    aimed = False

    def aims(self, skill):
        return self.aimed

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            note(sim, f"{row.id}_up", 1 if outcome in CLEAN else None)
            note(sim, f"{row.id}_failed", 1 if outcome is Outcome.FAILURE else None)
            sim.state.fight.own_words[f"{row.id}_at"] = target or ""
        return []

    def end(self, sim, row, turn):
        up = fight_of(sim.state).own.get(f"{row.id}_up")
        note(sim, f"{row.id}_up", None)
        note(sim, f"{row.id}_failed", None)
        if up and not turn.damage:
            self.fully(sim, row, turn, foe_of(sim.state, fight_of(sim.state).own_words.get(f"{row.id}_at")))

    def fully(self, sim, row, turn, foe):
        pass


class IronGuard(Guard):
    def block(self, sim, row, acts):
        return (row.params["least"], row.name) if fight_of(sim.state).own.get(f"{row.id}_failed") else (0, "")


class DuckAndWeave(Guard):
    aimed = True

    def fully(self, sim, row, turn, foe):
        if foe is not None and len(turn.hitters) >= row.params["attackers"]:
            lose(sim, foe, row.params["hits"], row.name)


class Brace(Guard):
    def fully(self, sim, row, turn, foe):
        for f in [f for f in turn.hitters if f.intent == "heavy" and f.hp]:
            note(sim, "braced", fight_of(sim.state).exchange, f)
            lose(sim, f, row.params["hits"], row.name)

    def after_tick(self, sim, row, found):
        now = fight_of(sim.state).exchange
        down = [f for f in fight_of(sim.state).standing if f.own.get("braced") == now]
        return [Later(f, PRONE, row.params["exchanges"], row.name) for f in down]


class TakeCover(Joined):
    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            note(sim, "cover", fight_of(sim.state).exchange)
        return []

    def acted(self, sim, row, act):
        now = fight_of(sim.state).exchange
        behind = fight_of(sim.state).own.get("cover") == now - row.params["exchanges"]
        care = act.kind == "still" and (act.skill is None or act.skill.form in ("mend", "sense"))
        note(sim, "covered", now if behind and care and not act.first else None)
        return []

    def slips(self, state, row):
        return row.name if fight_of(state).own.get("covered") == fight_of(state).exchange else None


class TurnTheBlade(Guard):
    aimed = True

    def fully(self, sim, row, turn, foe):
        if foe is not None and foe in turn.hitters:
            sim.emit("intents_scouted", {"foe": foe.id, "name": foe.name, "intents": ["guard"]})


class SpellParry(Guard):
    def fully(self, sim, row, turn, foe):
        magic = sum(f.affinity is not None for f in turn.hitters)
        back = min(magic * row.params["mana"], row.params["most"], sim.state.mana_spent)
        if back:
            sim.emit("pools_restored", {"mana": back, "stamina": 0, "reason": row.name})


class LightFoot(Joined):
    def quick(self, row, skill):
        return skill.id == row.id

    def aims(self, skill):
        return True

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            note(sim, "chased", fight_of(sim.state).exchange, foe_of(sim.state, target))
        return []

    def strays(self, sim, row, foe):
        fight = fight_of(sim.state)
        if foe.own.get("chased") != fight.exchange:
            return None
        if fight.ground is None and sim.rng.roll("world", row.params["miss_one_in"]) > 1:
            return None
        return f"{foe.name} runs after you and misses."

    def after_tick(self, sim, row, found):
        fight = fight_of(sim.state)
        after = [f for f in fight.standing if fight.ground is not None and f.own.get("chased") == fight.exchange]
        return [Later(f, PRONE, row.params["exchanges"], row.name) for f in after]


class GrappleLine(Joined):
    def choices(self, skill):
        return ("up", "trip")

    def aims(self, skill):
        return True

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            note(sim, f"line_{choice}", fight_of(sim.state).exchange)
            if choice == "trip":
                apply_condition(sim, foe_of(sim.state, target), PRONE, row.params["exchanges"], tag=row.name)
        return []

    def slips(self, state, row):
        return row.name if fight_of(state).own.get("line_up") == fight_of(state).exchange else None


class PressurePoint(Joined):
    """The order is given with any move of a later turn; the foe pressed is the only one marked."""

    def hit(self, sim, row, blow):
        if not blow.felled:
            note(sim, "point", fight_of(sim.state).exchange, blow.foe)
        return []

    def orders(self, state, row):
        ready = [f for f in fight_of(state).standing if 0 <= f.own.get("point", -1) < fight_of(state).exchange]
        return tuple(f"press_{f.id}" for f in ready)

    def ordered(self, sim, row, choice):
        if choice and choice.startswith("press_"):
            foe = foe_of(sim.state, choice.removeprefix("press_"))
            note(sim, "point", None, foe)
            note(sim, "pressed", fight_of(sim.state).exchange, foe)
        return []

    def strays(self, sim, row, foe):
        return f"{foe.name}'s arm gives way." if foe.own.get("pressed") == fight_of(sim.state).exchange else None


class WeaponMaster(Joined):
    def _seen(self, state):
        return [s for s in fight_of(state).own_words.get("master", "").split() if s]

    def extra_hits(self, state, data, row, foe, skill, acts):
        n = min(len(self._seen(state)) * row.params["hits"], row.params["most"])
        return [Spend(row.name, "", 0, n)] if skill is not None and skill.id == row.id and n else []

    def after_hit(self, sim, row, blow):
        if blow.skill is not None:
            seen = [] if blow.skill.id == row.id else sorted({*self._seen(sim.state), blow.skill.id})
            sim.state.fight.own_words["master"] = " ".join(seen)
        return []


class Edgecast(Joined):
    """The choice is the Bolt. Its cost is taken here; S10b takes both before the roll."""

    def options(self, state, data, row, skill):
        bolts = [s for s in data.skills_on(True) if s.id in state.skills and s.form == "bolt"]
        return tuple(s.id for s in bolts if s.pool == "mana" and s.cost <= state.mana)

    def rolled(self, sim, row, check):
        if check.skill == row.id:
            bolt = sim.state.fight.own_words.get("edge")
            cost = next((s.cost for s in sim.rules.data.skills_on(True) if s.id == bolt), 0)
            sim.emit("pools_restored", {"mana": -cost, "stamina": 0, "reason": row.name})

    def hit(self, sim, row, blow):
        bolt = next(s for s in sim.rules.data.skills_on(True) if s.id == sim.state.fight.own_words["edge"])
        for a in effects.active(sim.state, sim.rules.data, bolt):
            if a.kind == "condition" and blow.foe.hp:
                apply_condition(sim, blow.foe, a.params["condition"], a.params["exchanges"], tag=row.name)
        return []


class FirstShot(Joined):
    def hit(self, sim, row, blow):
        if blow.felled and fight_of(sim.state).standing and not fight_of(sim.state).extra_move:
            sim.state.fight.free_move = True
        return []


class Disengage(Joined):
    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id and outcome is Outcome.FAILURE:
            note(sim, "disengaged", fight_of(sim.state).exchange)
        return []

    def slips(self, state, row):
        return row.name if fight_of(state).own.get("disengaged") == fight_of(state).exchange else None


class BoundAway(Joined):
    def check_bonus(self, state, data, row, check):
        return row.params["bonus"] if check.skill == row.id else 0


class QuickFix(Joined):
    """Only the armour half."""

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            note(sim, "mended", 1)
        return []

    def soften(self, state, data, row, percent):
        if percent > 0 and fight_of(state).own.get("mended"):
            return percent * (100 - row.params["less"]) // 100, row.name
        return percent, ""

    def end(self, sim, row, turn):
        if turn.damage:
            note(sim, "mended", None)


class RallyCry(Joined):
    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id and outcome is not Outcome.FAILURE:
            more = len(fight_of(sim.state).standing) - 1
            if more:
                heal(sim, row.params["heal"] * more, row.name, skill=True)
        return []


class Taunt(Joined):
    def quick(self, row, skill):
        return skill.id == row.id

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        foe = foe_of(sim.state, target)
        if skill.id == row.id and outcome in CLEAN and foe is not None:
            note(sim, RUSHES, 1, foe)
            note(sim, "taunted", fight_of(sim.state).exchange, foe)
        return []


RULES = {
    "iron_guard": IronGuard(), "duck_and_weave": DuckAndWeave(), "brace": Brace(), "take_cover": TakeCover(),
    "turn_the_blade": TurnTheBlade(), "x_spellblade_spell_parry": SpellParry(), "light_foot": LightFoot(),
    "disengage": Disengage(), "bound_away": BoundAway(), "grapple_line": GrappleLine(),
    "x_fistsworn_pressure_point": PressurePoint(), "x_sellsword_weapon_master": WeaponMaster(),
    "x_spellblade_edgecast": Edgecast(), "x_wayfinder_first_shot": FirstShot(),
    "x_hearthwright_quick_fix": QuickFix(), "x_marshal_rally_cry": RallyCry(), "x_warden_taunt": Taunt(),
}
