"""MF16.S6a: a prototype of the rules in `s6.yaml`, on the engine's own hooks, to try them in fights.

It is no game code: S6b writes the real one, with its tests. `s6.md` has the numbers measured with it. Spark
Dodge and Shove's wall were never played."""

from pantheon.engine import own
from pantheon.engine.effects import Spend
from pantheon.engine.own.joined import Joined, on_ground
from pantheon.engine.own.parts import burn, fight_of, heal, lose, mark, marked, note, put
from pantheon.engine.state import Ground


def others(sim, foe):
    return [f for f in fight_of(sim.state).reachable if f is not foe]


def ours(act, row):
    return act.skill is not None and act.skill.id == row.id


def now(state):
    return fight_of(state).exchange


def failed(sim):
    for t, p in reversed(sim.events):
        if t == "check_resolved":
            return p["outcome"] == "failure"
        if t == "exchange_ended":
            return False
    return False


class EmberBrand(Joined):
    def hit(self, sim, row, blow):
        for f in fight_of(sim.state).foes:
            note(sim, "brand", None, f)
        if blow.hits and not blow.felled:
            note(sim, "brand", now(sim.state), blow.foe)
        return []

    def _on(self, state):
        return [f for f in fight_of(state).reachable if f.own.get("brand") is not None]

    def orders(self, state, row):
        return ("wake the brand",) if self._on(state) else ()

    def ordered(self, sim, row, choice):
        if choice != "wake the brand":
            return []
        foe = self._on(sim.state)[0]
        note(sim, "brand", None, foe)
        lose(sim, foe, row.params["hits"], row.name)
        return (
            [put(sim, foe, "sundered", 1, row.name)]
            if foe.hp
            else [f"The brand flares and {foe.name} falls."]
        )


class EmberMantle(Joined):
    def cast(self, sim, row, acts, target):
        mark(sim, "mantle_up")
        return []

    def end(self, sim, row, turn):
        if marked(sim.state, "mantle_up") and turn.hitters:
            note(sim, "mantle_hits", min(row.params["most"], len(turn.hitters)))
            note(sim, "mantle_turn", now(sim.state) + 1)

    def extra_hits(self, state, data, row, foe, skill, acts):
        f = fight_of(state)
        if skill is None or "flame" not in skill.affinities or (f.own.get("mantle_turn") or 99) > f.exchange:
            return []
        return [Spend(row.name, "", 0, f.own.get("mantle_hits", 0))]

    def after_hit(self, sim, row, blow):
        if blow.skill is not None and "flame" in blow.skill.affinities:
            note(sim, "mantle_turn", None)
        return []


class Tinderline(Joined):
    def hit(self, sim, row, blow):
        if not blow.hits:
            return []
        for f in fight_of(sim.state).foes:
            note(sim, "lit", None, f)
        note(sim, "lit", 1, blow.foe)
        mark(sim, "fire_new")
        note(sim, "fire_goes", now(sim.state))
        return [put(sim, blow.foe, "burning", row.params["exchanges"], row.name)] if blow.foe.hp else []

    def after_tick(self, sim, row, found):
        if fight_of(sim.state).own.get("fire_goes") is None:
            return []
        fresh = [f for f in fight_of(sim.state).reachable if not f.own.get("lit")]
        if not fresh:
            note(sim, "fire_goes", None)
            return []
        note(sim, "lit", 1, fresh[0])
        return [own.Later(fresh[0], "burning", row.params["exchanges"], row.name)]


class GlowingHilt(Joined):
    def hit(self, sim, row, blow):
        if blow.foe.hp:
            note(sim, "hot", now(sim.state) + row.params["turns"] - 1, blow.foe)
        return []

    def _hot(self, state, foe):
        return foe.own.get("hot") is not None and now(state) <= foe.own["hot"]

    def blow(self, state, data, row, foe, percent):
        soft = self._hot(state, foe) and foe.intent == "heavy"
        return percent * (100 - row.params["less"]) // 100 if soft else percent

    def end(self, sim, row, turn):
        for f in [
            f for f in fight_of(sim.state).reachable if self._hot(sim.state, f) and f.intent == "guard"
        ]:
            lose(sim, f, row.params["hits"], row.name)


class DelayedBlast(Joined):
    def refusal(self, state, data, row, skill):
        return "the fire has not blown up yet" if fight_of(state).own.get("blast") is not None else None

    def cast(self, sim, row, acts, target):
        note(sim, "blast", now(sim.state) + row.params["turns"])
        return []

    def end(self, sim, row, turn):
        due = fight_of(sim.state).own.get("blast")
        if due is None or now(sim.state) < due:
            return
        for f in list(fight_of(sim.state).reachable):
            lose(sim, f, row.params["hits"], row.name)
        if "attack" in turn.acts:
            burn(sim, row.params["hp_percent"], row.name)
        note(sim, "blast", None)


class IceSkates(Joined):
    def cast(self, sim, row, acts, target):
        mark(sim, "skating")
        return []

    def quick(self, row, skill):
        return skill.id == row.id

    def blow(self, state, data, row, foe, percent):
        if not marked(state, "skating"):
            return percent
        return 0 if on_ground(state, "icy") else percent * (100 - row.params["less"]) // 100


class FrostbiteCut(Joined):
    def acted(self, sim, row, act):
        if act.kind == "attack" and act.target:
            mark(sim, "hit_" + act.target)
        return []

    def extra_hits(self, state, data, row, foe, skill, acts):
        return [Spend(row.name, "", 0, foe.own["bite"])] if foe.own.get("bite") else []

    def after_hit(self, sim, row, blow):
        if blow.hits:
            note(sim, "bite", None, blow.foe)
        return super().after_hit(sim, row, blow)

    def hit(self, sim, row, blow):
        if blow.hits and not blow.felled:
            note(sim, "bite", 0, blow.foe)
        return []

    def end(self, sim, row, turn):
        for f in fight_of(sim.state).standing:
            bite = f.own.get("bite")
            if bite is not None and not marked(sim.state, "hit_" + f.id):
                note(sim, "bite", min(row.params["most"], bite + row.params["each"]), f)


class Hairline(Joined):
    def _icy(self, conditions):
        return "chilled" in conditions or "held" in conditions

    def extra_hits(self, state, data, row, foe, skill, acts):
        icy = (
            skill is not None
            and skill.id == row.id
            and self._icy([c for c, n in foe.conditions.items() if n])
        )
        return [Spend(row.name, "", 0, row.params["hits"])] if icy else []

    def hit(self, sim, row, blow):
        if not blow.hits or not self._icy(blow.seen.conditions):
            return []
        for c in ("chilled", "held"):
            if blow.foe.conditions.get(c):
                sim.emit("condition_ended", {"foe": blow.foe.id, "name": blow.foe.name, "condition": c})
        up = Ground(id="icy", since=now(sim.state))
        sim.emit("ground_changed", {"ground": up.model_dump(), "tag": row.name})
        return ["The ice breaks off and covers the ground."]


class Ebb(Joined):
    def options(self, state, data, row, skill):
        return tuple(str(n) for n in range(1, row.params["most"] + 1))

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            note(sim, "ebb", now(sim.state) + int(choice) - 1)
        return []

    def _out(self, state):
        last = fight_of(state).own.get("ebb")
        return last is not None and now(state) <= last

    def bars(self, state, row, move):
        return "you are out of reach" if move == "attack" and self._out(state) else None

    def slips(self, state, row):
        return row.name if self._out(state) else None


class Lash(Joined):
    def options(self, state, data, row, skill):
        return ("feet", "front") if len(fight_of(state).reachable) > 1 else ("feet",)

    def hit(self, sim, row, blow):
        if blow.foe.hp:
            mark(sim, "lashed")
        return []

    def acted(self, sim, row, act):
        if not ours(act, row) or not marked(sim.state, "lashed"):
            return []
        foe = next(f for f in fight_of(sim.state).foes if f.id == act.target)
        if act.choice == "feet":
            return [put(sim, foe, "prone", row.params["exchanges"], row.name)]
        note(sim, "in_front", now(sim.state), foe)
        return [f"{foe.name} is dragged in front of the character."]

    def strays(self, sim, row, foe):
        shield = next(
            (f for f in fight_of(sim.state).standing if f.own.get("in_front") == now(sim.state)), None
        )
        if shield is None or shield is foe:
            return None
        note(sim, "in_front", None, shield)
        lose(sim, shield, row.params["hits"], row.name)
        return f"{foe.name}'s attack hits {shield.name}."


class Spring(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "spring", now(sim.state) + row.params["turns"] - 1)
        return []

    def end(self, sim, row, turn):
        last = fight_of(sim.state).own.get("spring")
        if last is None:
            return
        if turn.damage or now(sim.state) > last:
            note(sim, "spring", None)
        else:
            heal(sim, row.params["heal"], row.name, skill=True)


class Wave(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "wave", row.params["times"])
        mark(sim, "wave_new")
        return []

    def end(self, sim, row, turn):
        left = fight_of(sim.state).own.get("wave")
        if not left or marked(sim.state, "wave_new"):
            return
        if "guard" not in turn.acts:
            note(sim, "wave", None)
            return
        reach = fight_of(sim.state).reachable
        if reach:
            lose(sim, reach[0], row.params["hits"], row.name)
        note(sim, "wave", left - 1 or None)


class FlashStep(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "flash", 1)
        return []

    def quick(self, row, skill):
        return skill.id == row.id

    def acted(self, sim, row, act):
        if act.kind != "attack" or not fight_of(sim.state).own.get("flash") or not failed(sim):
            return []
        note(sim, "flash", None)
        mark(sim, "flashed")
        return ["Gone in a flash."]

    def slips(self, state, row):
        return row.name if marked(state, "flashed") else None


class StaticSkin(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "shock_from", now(sim.state) + 1)
        note(sim, "shock", now(sim.state) + row.params["turns"])
        return []

    def _held(self, state):
        o = fight_of(state).own
        return o.get("shock") is not None and o["shock_from"] <= now(state) <= o["shock"]

    def _give(self, sim, row, foe):
        said = put(sim, foe, "held", row.params["exchanges"], row.name)
        if foe.conditions.get("held"):
            note(sim, "shock", None)
        return said

    def after_hit(self, sim, row, blow):
        close = blow.skill is None or blow.skill.form == "strike"
        if not close or not blow.hits or blow.felled or not self._held(sim.state):
            return []
        return [self._give(sim, row, blow.foe)]

    def after_tick(self, sim, row, found):
        hurt = fight_of(sim.state).own_words.get("shock_foe")
        if not hurt:
            return []
        note(sim, "shock_foe", None)
        foe = next((f for f in fight_of(sim.state).standing if f.id == hurt), None)
        if foe is None or not own.parts.can_stop(sim, foe):
            return []
        note(sim, "shock", None)
        return [own.Later(foe, "held", row.params["exchanges"] - 1, row.name)]

    def end(self, sim, row, turn):
        if turn.damage and turn.hitters and self._held(sim.state):
            note(sim, "shock_foe", turn.hitters[0].id)


SURGES = ("strong", "wide", "shock", "kind")


class WildSurge(Joined):
    def _draw(self, sim):
        was = fight_of(sim.state).own.get("surge")
        left = [n for n in range(4) if n != was]
        note(sim, "surge", left[sim.rng.roll("world", 3) - 1])

    def started(self, sim, row):
        self._draw(sim)

    def drawn(self, sim, row):
        self._draw(sim)

    def now(self, state):
        return SURGES[fight_of(state).own.get("surge", 0)]

    def extra_hits(self, state, data, row, foe, skill, acts):
        strong = skill is not None and skill.id == row.id and self.now(state) == "strong"
        return [Spend(row.name, "", 0, row.params["hits"])] if strong else []

    def hit(self, sim, row, blow):
        kind = self.now(sim.state)
        if kind == "wide":
            for f in others(sim, blow.foe):
                lose(sim, f, row.params["hits"], row.name)
        elif kind == "shock" and blow.foe.hp:
            return [put(sim, blow.foe, "held", row.params["exchanges"], row.name)]
        elif kind == "kind":
            heal(sim, row.params["heal"], row.name, skill=True)
        return []


class Bang(Joined):
    def hit(self, sim, row, blow):
        for f in fight_of(sim.state).reachable:
            if f.intent == "heavy" and f.own.get("jumped") is None:
                note(sim, "jumped", now(sim.state), f)
                queue = {"foe": f.id, "name": f.name, "intents": ["heavy", *f.intent_queue]}
                sim.emit("intents_seen", queue)
        return []

    def blow(self, state, data, row, foe, percent):
        return 0 if foe.own.get("jumped") == now(state) else percent


class Kick(Joined):
    def acted(self, sim, row, act):
        if act.skill is not None and act.skill.form == "move":
            note(sim, "ran", now(sim.state))
        return []

    def _ran(self, state):
        last = fight_of(state).own.get("ran")
        return last is not None and now(state) - last <= 1

    def extra_hits(self, state, data, row, foe, skill, acts):
        mine = skill is not None and skill.id == row.id
        return [Spend(row.name, "", 0, row.params["hits"])] if mine and self._ran(state) else []

    def hit(self, sim, row, blow):
        if not self._ran(sim.state) or not blow.foe.hp:
            return []
        return [put(sim, blow.foe, "prone", row.params["exchanges"], row.name)]


class Pierce(Joined):
    def hit(self, sim, row, blow):
        foe = blow.foe
        while foe is not None and foe.hp <= 0:
            foe = next(iter(fight_of(sim.state).reachable), None)
            if foe is not None:
                lose(sim, foe, row.params["hits"], row.name)
        return []


class SparkDodge(Joined):
    def options(self, state, data, row, skill):
        return tuple(str(n) for n in range(1, fight_of(state).counts.get("static", 0) + 1))

    def refusal(self, state, data, row, skill):
        if fight_of(state).extra_move:
            return "can't be a second move"
        return None if fight_of(state).counts.get("static", 0) else "no charge"

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):
        if skill.id == row.id:
            held = fight_of(sim.state).counts.get("static", 0)
            sim.emit("count_changed", {"count": "static", "to": held - int(choice), "tag": row.name})
            note(sim, "dodges", int(choice))
            mark(sim, "dodging")
        return []

    def quick(self, row, skill):
        return skill.id == row.id

    def takes_blow(self, sim, row, foe):
        left = fight_of(sim.state).own.get("dodges") or 0
        if not marked(sim.state, "dodging") or not left:
            return None
        note(sim, "dodges", left - 1 or None)
        return f"{foe.name}'s attack misses."


class Shove(Joined):
    def options(self, state, data, row, skill):
        spent = fight_of(state).own.get("shoved")
        near = ("foe",) if len(fight_of(state).reachable) > 1 else ()
        return ("nothing", *near, *(() if spent else ("wall", "drop")))

    def hit(self, sim, row, blow):
        if blow.foe.hp:
            mark(sim, "shove_hit")
        return []

    def acted(self, sim, row, act):
        if not ours(act, row) or not marked(sim.state, "shove_hit"):
            return []
        foe, turns = next(f for f in fight_of(sim.state).foes if f.id == act.target), row.params["exchanges"]
        if act.choice in ("wall", "drop"):
            note(sim, "shoved", 1)
        if act.choice == "foe":
            return [put(sim, f, "prone", 1, row.name) for f in (foe, others(sim, foe)[0])]
        if act.choice == "wall":
            lose(sim, foe, row.params["hits"], row.name)
            return ["The wall stops it."]
        if act.choice == "drop" and foe.threat != "elite":
            lose(sim, foe, 9, row.name)
            return ["It goes over the edge."]
        return [put(sim, foe, "prone", turns, row.name)]


class Tailwind(Joined):
    """Next turn's second move needs a hook the engine lacks: here `granted` stands in, by the test player."""

    def cast(self, sim, row, acts, target):
        mark(sim, "running")
        return []

    def blow(self, state, data, row, foe, percent):
        return percent * (100 - row.params["less"]) // 100 if marked(state, "running") else percent

    def drawn(self, sim, row):
        if fight_of(sim.state).own.get("running") == now(sim.state) - 1:
            fight_of(sim.state).free_move = True  # Second Wind's own flag.


class TurningWind(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "wind", now(sim.state) + row.params["turns"] - 1)
        return []

    def blow(self, state, data, row, foe, percent):
        last = fight_of(state).own.get("wind")
        up = last is not None and now(state) <= last and foe.intent != "heavy"
        return 0 if up else percent


class DustDevil(Joined):
    def cast(self, sim, row, acts, target):
        note(sim, "whirl", now(sim.state) + row.params["turns"] - 1)
        mark(sim, "whirl_new")
        return []

    def _up(self, state):
        last = fight_of(state).own.get("whirl")
        return last is not None and now(state) <= last

    def orders(self, state, row):
        return ("throw the dust",) if self._up(state) else ()

    def ordered(self, sim, row, choice):
        if choice != "throw the dust":
            return []
        note(sim, "whirl", None)
        return [
            put(sim, f, "blinded", row.params["exchanges"], row.name) for f in fight_of(sim.state).reachable
        ]

    def blow(self, state, data, row, foe, percent):
        return percent * (100 - row.params["less"]) // 100 if self._up(state) else percent


RULES = {
    "ember_brand": EmberBrand(), "ember_mantle": EmberMantle(), "tinderline": Tinderline(),
    "glowing_hilt": GlowingHilt(), "delayed_blast": DelayedBlast(), "y_ice_skates": IceSkates(),
    "frostbite_cut": FrostbiteCut(), "hairline": Hairline(), "tideward": Ebb(), "water_lash": Lash(),
    "clear_spring": Spring(), "round_again": Wave(), "thunderstep": FlashStep(), "static_skin": StaticSkin(),
    "x_wildblood_wild_surge": WildSurge(), "y_bang": Bang(), "thunderclap_kick": Kick(),
    "before_the_thunder": Pierce(), "spark_dodge": SparkDodge(), "hard_gust": Shove(), "tailwind": Tailwind(),
    "turning_wind": TurningWind(), "y_dust_devil": DustDevil(),
}  # fmt: skip
