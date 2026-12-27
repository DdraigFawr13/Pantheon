"""The player's own vows: a goal in their words, counted and paid by the engine (MF.S9, D-177).

The narrator may only match a vow the player typed to one kind of proof (`offer`); the player swears it, and
from then on the engine counts what it sees happen. No tool keeps, breaks or moves one. When the story has
done the deed of a vow settled by rolls, the player may make its last roll early, for a share of the pay
(MF2.S3, D-190). The numbers live in `world/data/vows.yaml`.
"""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine import bestiary, grudges, jobs, rival, trust
from pantheon.engine.checks import Difficulty, Outcome
from pantheon.engine.loot import scaled_xp
from pantheon.engine.progression import gain_xp
from pantheon.engine.state import WON, Fight, Foe, GameState, Job, Vow
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Item, Rift, VowRule, Vows, VowSize

MAX_WORDS = 40
_PHRASE = re.compile(
    r"\bI(?:(?:'ll| will| do| now| here| hereby| solemnly)\b)*,? "
    r"(?:vow|swear|pledge|make (?:a|this|my) vow)\b",
    re.I,
)
_ENDS = re.compile(r"\s*(?:$|[.!?;:\"”)*]|,\s*[\"”])")  # What may follow a whole vow in the typed move.
# What comes anyway, by playing on, is no vow; a kind that is counted cannot name one of these.
_ANYWAY = re.compile(
    r"\b(?:reach|gain|hit|earn|get to|become|make it to|rise to)\b[^.]*\b(?:level|tier|rank|renown|xp)\b"
    r"|\blevel up\b"
    r"|\b(?:survive|wait|last|stay alive|live)\b[^.]*\b(?:days?|weeks?|months?|nights?|winter|summer)\b"
    r"|\b(?:earn|save|hold|own|have|gather|make|collect)\b[^.]*\b(?:coins?|sp|gp|cp"
    r"|(?:\d+|hundred|thousand|much|more|enough|some) (?:silver|gold|copper)"
    r"|(?:silver|gold|copper)(?=\s*(?:$|[,;]|and\b)))\b",
    re.I,
)
_EMPTY = {"it", "so", "that", "this", "to", "you", "do", "will", "i"}  # "I swear it" names no goal.
_HARDER = (Difficulty.ROUTINE, Difficulty.HARD, Difficulty.SEVERE, Difficulty.HEROIC)
_WORTHY = ("standard", "elite")  # A fight with only minions tries no rule.
_COUNT = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
_YOURS = {"i": "you", "my": "your", "me": "you", "mine": "yours", "myself": "yourself", "am": "are"}
_YOURS |= {"i'll": "you'll", "i'm": "you're", "i've": "you've", "i'd": "you'd"}


def _rules(data: GameData) -> Vows:
    if data.vows is None:
        raise Rejected("no vow can be sworn in this build")
    return data.vows


def find(state: GameState, vow_id: int) -> Vow | None:
    return next((v for v in state.vows if v.id == vow_id), None)


def _open(state: GameState, vow_id: int) -> Vow:
    vow = find(state, vow_id)
    if vow is None:
        raise Rejected(f"the character holds no vow {vow_id}")
    return vow


def _n(number: int) -> str:
    return _COUNT.get(number, str(number))


# Weighing one: the narrator matches the player's words to a kind of proof.


def _plain(text: str) -> str:
    """One kind of apostrophe, whatever the player's keyboard types."""
    return text.replace("\u2019", "'")


def typed(text: str) -> bool:
    """Whether the player's move holds a vow of their own; bracketed text is the game speaking."""
    return not text.startswith("[") and _PHRASE.search(_plain(text)) is not None


def _own_words(said: str, words: str) -> str:
    """The vow exactly as typed: one unbroken piece of the move, from "I vow" to the end of the sentence."""
    said, wanted = " ".join(said.split()), " ".join(words.split()).strip('"“”*').rstrip(".!?;:, ")
    if not typed(said):
        raise Rejected("the player swore nothing this turn; only their own typed words make a vow")
    if _PHRASE.match(_plain(wanted)) is None:
        raise Rejected('words start where the player\'s vow does, such as "I vow to"')
    if set(re.findall(r"[\w']+", _PHRASE.sub("", _plain(wanted), count=1).lower())) <= _EMPTY:
        raise Rejected("that names no goal; ask the player to say it as one sentence, from I vow to the goal")
    for match in re.finditer(re.escape(_plain(wanted)), _plain(said), re.I):
        if _ENDS.match(said, match.end()):
            if len(wanted.split()) > MAX_WORDS:
                raise Rejected(f"a vow is at most {MAX_WORDS} words; ask the player to say it shorter")
            return said[match.start() : match.end()]
    raise Rejected("words must be the player's vow exactly as typed, whole, with nothing left out or added")


def _big_rifts(state: GameState, data: GameData, tier: int) -> list[Rift]:
    return [
        r
        for r in data.rifts
        if r.core is not None and r.id not in state.closed_rifts and r.floors[-1].tier >= tier
    ]


def _can_come(state: GameState, data: GameData, vow: Vow) -> bool:
    """Whether the engine can still see this vow kept: its grudge is open, its rift or job can appear."""
    match vow.kind:
        case "foes" if vow.target.isdigit():
            return grudges.find(state, int(vow.target)) is not None
        case "rift":
            big = _big_rifts(state, data, vow.tier)
            if vow.target:
                return any(r.id == vow.target for r in big)
            small = data.jobs is not None and data.jobs.rifts.max_tier >= vow.tier
            return bool(big) or (small and vow.size == "ordinary")
        case "jobs":
            if data.jobs is None:
                return False
            row = data.jobs.slots[min(state.tier, max(data.jobs.slots))]
            ranks = {data.jobs.rank(r) for slot in row for r in slot}
            top = data.jobs.ranks[-1]  # The top rank grows with the character (`jobs.py`).
            return any((max(r.tier, state.tier) if r is top else r.tier) >= vow.tier for r in ranks)
    return True


def _creature(state: GameState, name: str) -> str:
    """The bestiary's key; "wolves" is the wolf, unless the character has met something called a wolve."""
    key = bestiary.key_of(name)
    return key if key in state.creatures else re.sub(r"ve$", "f", key) if name.endswith("ves") else key


def _unmet(state: GameState, vow: Vow) -> bool:
    """A vow against a kind of creature the character has never fought: it may not exist, or be people, whom
    no fight counts. Letting it go is free, since nothing was tried."""
    return vow.kind == "foes" and not vow.target.isdigit() and vow.target not in state.creatures


def _aim(sim: Simulation, kind: str, target: str, size: VowSize) -> tuple[str, str]:
    """The target as the engine counts it, and as the player reads it."""
    state, data = sim.state, sim.rules.data
    target = " ".join(target.split())
    match kind:
        case "foes":
            if not target:
                raise Rejected("name the creature, or the foe who holds a grudge, in target")
            grudge = grudges.held_by(state, target)
            if grudge is not None:
                if size == "great":
                    raise Rejected(f"{grudge.name} is one foe: an ordinary vow")
                return str(grudge.id), grudge.name
            if trust.find(state, target) or rival.named(data, target):
                raise Rejected(
                    f"{target} is one person and holds no grudge: use rolls, or a creature's plain name"
                )
            if not bestiary.key_of(target).strip("-") or target.isdigit():
                raise Rejected("target is a creature's plain name, such as wolf")
            return _creature(state, target), target
        case "rift" if target:
            found = next((r for r in data.rifts if r.id == target), None)
            if found is None or size != "great":
                raise Rejected("only a great vow names a rift, by its id; leave target empty for any rift")
            return found.id, found.name
        case "rule":
            if target not in _rules(data).rules:
                raise Rejected(f"target is one of the rules: {', '.join(_rules(data).rules)}")
            return target, ""
    if target:
        raise Rejected(f"a vow of kind {kind} takes no target")
    return "", ""


def _free_place(state: GameState, data: GameData, size: str) -> None:
    rules = _rules(data)
    shut = sum(state.steps <= step for step in state.vow_shut)
    if len(state.vows) + shut >= rules.places:
        held = f"{len(state.vows)} open" + (f", {shut} shut until the next level" if shut else "")
        raise Rejected(f"there are {_n(rules.places)} places for vows and none is free ({held})")
    if size == "great" and sum(v.size == "great" for v in state.vows) >= rules.great_open:
        raise Rejected("one great vow at a time")


def _not_again(state: GameState, kind: str, target: str) -> None:
    if kind != "rolls" and any((v.kind, v.target) == (kind, target) for v in state.vows):
        raise Rejected("a vow already open has this goal")
    if any((k.kind, k.target) == (kind, target) and state.steps <= k.step for k in state.vows_kept):
        raise Rejected("a vow with this goal was kept; it can't be sworn again until the next level")


def offer(
    sim: Simulation, words: str, kind: Any, target: str, size: VowSize, heard_by: str, against_oath: str
) -> dict[str, Any]:
    """Weigh the player's vow and put it to them. Nothing is sworn until they say so."""
    state, data = sim.state, sim.rules.data
    rules = _rules(data)
    if state.dead or state.downed or (state.level == 0 and not state.unwritten):
        raise Rejected("the character can swear nothing now")
    if state.fight is not None:
        raise Rejected("no vow is weighed in a fight; the player can swear it once the fight is over")
    if state.vow_offer is not None and state.vow_offer.turn == sim.turn:
        raise Rejected("one vow a turn")
    own = _own_words(sim.said, words)
    if kind == "rolls" and _ANYWAY.search(own):
        raise Rejected(
            "that comes with time and play, so it is no vow (a level, a tier, a rank, days, coin); say so in "
            "the story and offer a deed near it"
        )
    aim, named = _aim(sim, kind, target, size)
    _free_place(state, data, size)
    _not_again(state, kind, aim)
    person = trust.known(state, heard_by) if heard_by.strip() else None
    oath = next((o for o in data.oaths if against_oath.strip() in (o.id, o.name)), None)
    if against_oath.strip() and (oath is None or oath.id not in state.oaths):
        raise Rejected(f"against_oath names a sworn Oath: {', '.join(state.oaths) or 'none is sworn'}")
    vow = Vow(
        id=state.vows_made + 1,
        words=own,
        kind=kind,
        size=size,
        target=aim,
        named=named,
        tier=state.tier,
        need=1 if kind == "foes" and aim.isdigit() else rules.proof[kind][size],
        npc=person.id if person else None,
        heard=person.name if person else "",
        against=oath.id if oath else None,
        turn=sim.turn,
    )
    if not _can_come(state, data, vow):
        raise Rejected("nothing of the character's tier can prove that vow now; offer a goal near it")
    sim.emit("vow_offered", {"vow": vow.model_dump(mode="json"), "words": own})
    return {
        "offered": own,
        "kept_when": needs(data, vow),
        "next": "the game shows the terms and asks the player; do not write their answer",
    }


# The player's side.


def waiting(state: GameState) -> Vow | None:
    """The vow put to the player now. A god's offer, a clash, a story's card, or someone's offer to come
    along or move in goes first."""
    someone = state.companion_offer or state.housemate_offer or state.beast_offer or state.story_offer
    first = state.offered_on or state.clash or someone or not state.offer_resolved
    if first or state.vow_offer is None:
        return None
    return state.vow_offer.model_copy(update={"tier": state.tier})  # It may have waited through a rise.


def answer(sim: Simulation, swear: bool) -> None:
    """The player's word on the terms they were shown."""
    state, data = sim.state, sim.rules.data
    vow = waiting(state)
    if vow is None:
        raise Rejected("no vow is waiting for an answer")
    if not swear:
        sim.emit("vow_left", {"words": vow.words, "reason": "left"})
        return
    if state.downed or (state.fight is not None and state.fight.exchange > 1):
        raise Rejected("finish the fight first")
    _free_place(state, data, vow.size)
    _not_again(state, vow.kind, vow.target)
    if not _can_come(state, data, vow):
        raise Rejected("nothing can prove that vow any more; walk away from it, at no cost")
    proved = [j.id for j in state.jobs if not jobs.needs(j)] if vow.kind == "jobs" else []
    sworn = vow.model_copy(update={"turn": sim.turn, "paid_jobs": proved})
    sim.emit("vow_sworn", {"vow": sworn.model_dump(mode="json"), "words": vow.words})


def drop(sim: Simulation, vow_id: int) -> None:
    """The player gives a vow up, after seeing what it costs."""
    vow = _open(sim.state, vow_id)
    if _unmet(sim.state, vow):
        _release(sim, vow)
    else:
        _break(sim, vow, "given up")


# The proof, counted where it happens.


def _progress(sim: Simulation, vow: Vow, add: int) -> None:
    done = max(0, min(vow.need, vow.done + add))
    if done == vow.done:
        return
    sim.emit(
        "vow_progressed",
        {"vow": vow.id, "words": vow.words, "done": done, "need": vow.need, "turn": sim.turn},
    )
    if done >= vow.need:
        _keep(sim, vow)


def _bodies(sim: Simulation, vow: Vow, fight: Fight) -> int:
    """How much this fight's fallen add to a vow to bring foes down. The one more foe a companion brings
    counts toward nothing (D-170), nor does a foe that was settled (D-189), nor one that was counted when the
    character left a fight they came back into (MF16.S10c)."""
    fallen = [f for f in fight.foes if f.hp <= 0 and not f.for_nothing and not f.settled and not f.before]
    if vow.target.isdigit():
        return sum(int(vow.target) in (f.grudge, f.sore) for f in fallen)
    counted = [f for f in fallen if f.creature == vow.target and f.tier >= vow.tier]
    worth = _rules(sim.rules.data).elite_counts if vow.size == "great" else 1
    return sum(worth if f.worth == "elite" else 1 for f in counted)


def _tried(sim: Simulation, vow: Vow, fight: Fight, result: str) -> bool:
    """Whether the rule was put to the test: a hard fight, won though it went badly, or settled with people
    worn down and spared."""
    data = sim.rules.data
    worthy = [f for f in fight.foes if f.threat in _WORTHY and f.tier >= vow.tier and not f.for_nothing]
    if vow.target == "people":
        return result in ("story", "settled") and any(_worn(data, f) for f in worthy)
    seen = sim.deeds.fight
    half = _rules(data).tried_below
    low = seen is not None and seen.low < half <= seen.start  # Walking in hurt is no trial.
    return result in WON and bool(worthy) and low


def _worn(data: GameData, foe: Foe) -> bool:
    if foe.settled:  # Every roll it took was passed while it fought back (D-189).
        return foe.creature is None
    return foe.creature is None and 0 < foe.hp * 2 <= data.combat.threats[foe.threat].hits * foe.hit_hp


def fight_ending(sim: Simulation, result: str) -> None:
    """Just before `fight_ended`, while the engine still knows what the fight did. `result` is the fight's, or
    `got_away` for a story ending the foe is still sore over."""
    fight = sim.state.fight
    if fight is None or fight.trial:  # A Trial's fight serves no vow and breaks none (D-233).
        return
    slain = any(
        f.creature is None and f.hp <= 0 and not (f.settled or f.spared or f.before) for f in fight.foes
    )
    for vow in list(sim.state.vows):
        if vow.kind == "foes":
            _progress(sim, vow, _bodies(sim, vow, fight))
        elif vow.kind == "rule":
            if (vow.target == "run" and result == "fled") or (vow.target == "people" and slain):
                _break(sim, vow, "rule")
            elif _tried(sim, vow, fight, result):
                _progress(sim, vow, 1)


def drank(sim: Simulation, item: Item) -> None:
    """A tonic or a draught used in a fight breaks the rule against it."""
    if item.heal_percent or item.mana_percent or item.stamina_percent:
        for vow in [v for v in sim.state.vows if (v.kind, v.target) == ("rule", "tonics")]:
            _break(sim, vow, "rule")


def rift_closed(sim: Simulation, rift: Rift) -> None:
    written = any(r.id == rift.id for r in sim.rules.data.rifts)
    for vow in [v for v in sim.state.vows if v.kind == "rift"]:
        if (
            rift.floors[-1].tier >= vow.tier
            and vow.target in ("", rift.id)
            and (written or vow.size != "great")
        ):
            _progress(sim, vow, 1)


def job_done(sim: Simulation, job: Job) -> None:
    for vow in [v for v in sim.state.vows if v.kind == "jobs"]:
        if job.tier >= vow.tier and job.id not in vow.paid_jobs:
            _progress(sim, vow, 1)


def check_terms(state: GameState, data: GameData, vow_id: int, difficulty: Difficulty, tier: int) -> None:
    """Validate a roll made for a vow, from state alone, so the odds and the roll agree (GAME-02)."""
    vow = _open(state, vow_id)
    if vow.kind != "rolls":
        raise Rejected(f"no roll moves vow {vow_id}; it is kept when {needs(data, vow)}")
    if not vow.roll_ready and not vow.closing:
        raise Rejected(f"vow {vow_id} moved on lately; other things happen before its next roll")
    least = _least(data, vow)
    if tier < vow.tier or _HARDER.index(difficulty) < _HARDER.index(least):
        raise Rejected(f"this roll for vow {vow_id} is at least {least.value} at challenge_tier {vow.tier}")


def _least(data: GameData, vow: Vow) -> Difficulty:
    return Difficulty(_rules(data).last_roll[vow.size]) if is_last(vow) else Difficulty.HARD


def is_last(vow: Vow | None) -> bool:
    """Whether this vow's next roll keeps it: its count is one short, or the player finishes it early."""
    return vow is not None and vow.kind == "rolls" and (vow.closing or vow.done == vow.need - 1)


def roll_words(sim: Simulation, vow_id: int, outcome: Outcome) -> str | None:
    """What the roll means for the vow, for the prose; a reroll says it again."""
    vow = find(sim.state, vow_id)
    if vow is None:
        return None
    last = is_last(vow)
    if outcome is Outcome.FAILURE:
        return "The last step of the vow slips back." if last else "The vow comes no closer."
    return f"The vow is kept: “{vow.words}.”" if last else "The vow comes a step closer."


def _count_rolls(sim: Simulation) -> None:
    while sim.vow_checks:
        check_id, vow_id = sim.vow_checks.popitem()
        vow = find(sim.state, vow_id)
        if vow is None:
            continue
        if sim.checks[check_id] is not Outcome.FAILURE:
            if vow.closing:
                _keep(sim, vow)
            else:
                _progress(sim, vow, 1)
        elif is_last(vow):
            _progress(sim, vow, -1)


def keeping(sim: Simulation) -> bool:
    """Whether a vow was kept this turn, or is about to be by a roll that stands: its XP is the engine's."""
    if any(t == "vow_kept" for t, _ in sim.events):
        return True
    rolled = [(find(sim.state, v), sim.checks[c]) for c, v in sim.vow_checks.items()]
    return any(is_last(v) and o is not Outcome.FAILURE for v, o in rolled)


# Finishing one early (MF2.S3, D-190): the story does the deed, the player decides, one last roll settles it.


def _short(vow: Vow) -> bool:
    """Whether it has more than its last roll to go, so there is something to finish early."""
    return vow.kind == "rolls" and vow.done < vow.need - 1


def could_end(state: GameState) -> bool:
    """Whether the story may still do some open vow's deed early: when the tool for it is offered."""
    return state.fight is None and any(_short(v) and not v.deed_done for v in state.vows)


def deed_done(sim: Simulation, vow_id: int) -> dict[str, Any]:
    """The narrator says the deed is done in the story. That keeps nothing: the player is asked."""
    vow = _open(sim.state, vow_id)
    if sim.state.fight is not None:
        raise Rejected("no vow ends in a fight; say so once the fight is over")
    if vow.kind != "rolls":
        raise Rejected(f"vow {vow_id} is counted, and kept only when {needs(sim.rules.data, vow)}")
    if not _short(vow):
        raise Rejected(f"the next roll for vow {vow_id} is its last one anyway")
    if vow.deed_done:
        raise Rejected(f"the deed of vow {vow_id} is done already; the player decides when to finish")
    sim.emit("vow_deed_done", {"vow": vow.id, "words": vow.words})
    return {
        "deed_done": vow.words,
        "next": "the vow is not kept yet; once a step is passed the game asks the player whether to finish "
        "it, so do not write their answer",
    }


def _can_finish(vow: Vow) -> bool:
    return vow.deed_done and vow.done >= 1 and _short(vow)


def ending(state: GameState) -> Vow | None:
    """The vow whose early end the player is asked about now. A new vow's own card goes first."""
    if state.dead or state.downed or state.fight is not None or state.vow_offer is not None:
        return None
    return next((v for v in state.vows if _can_finish(v) and not v.closing and not v.carried), None)


def answer_end(sim: Simulation, finish: bool, vow_id: int | None = None) -> None:
    """The player finishes a vow early, or carries on; either can be changed until the last roll is made."""
    if vow_id is None:
        shown = ending(sim.state)
        if shown is None:
            raise Rejected("no vow is waiting to be finished")
        vow_id = shown.id
    vow = _open(sim.state, vow_id)
    if sim.state.fight is not None or sim.state.downed:
        raise Rejected("finish the fight first")
    if not _short(vow):
        raise Rejected(
            "its next roll is the last one anyway"
            if vow.kind == "rolls"
            else "only a vow settled by rolls can end early"
        )
    if not vow.deed_done:
        raise Rejected("its deed is not done in the story yet")
    if vow.done < 1:
        raise Rejected("pass one step first; then it can be finished early")
    if finish == vow.closing and finish != vow.carried:
        raise Rejected("that is settled already")
    sim.emit("vow_closing", {"vow": vow.id, "words": vow.words, "on": finish})


# Its end.


def _swore(words: str) -> str:
    """As someone else remembers it: "I vow to bring my sister home" is "You swore to bring ..."."""
    rest = _PHRASE.sub("", _plain(words), count=1).strip(" ,:")
    told = " ".join(_YOURS.get(w.lower(), w) for w in rest.split())
    if not told or re.search(r"\d", told) or len(told.split()) > trust.MAX_WORDS - 8:
        return "You swore a vow in front of them"
    return f"You swore {told}"


def _heard(sim: Simulation, vow: Vow, kind: str, end: str) -> None:
    person = next((n for n in sim.state.npcs if n.id == vow.npc), None)
    text = f"{_swore(vow.words)}, and {end}."
    if person is not None and not person.away:
        trust.remember(sim, person, kind, text)


def _untest(sim: Simulation, vow: Vow) -> None:
    for hook in [h for h in sim.state.hooks if h.tests_vow == vow.id and not h.resolved]:
        sim.emit("hook_closed", {"hook_id": hook.id, "reason": "the vow is settled"})


def pays(state: GameState, data: GameData, size: VowSize) -> int:
    return scaled_xp(data.rewards.xp[_rules(data).xp[size]], state, data)


def pays_early(state: GameState, data: GameData, vow: Vow) -> int:
    """The share for the steps passed and the last roll: 1 of 4 passed pays 2 of 4."""
    return pays(state, data, vow.size) * (vow.done + 1) // vow.need


def _keep(sim: Simulation, vow: Vow) -> None:
    state, data = sim.state, sim.rules.data
    amount = pays_early(state, data, vow) if vow.closing else pays(state, data, vow.size)
    early = {"early": f"{vow.done + 1} of {vow.need}"} if vow.closing else {}
    sim.emit("vow_kept", {"vow": vow.id, "words": vow.words, "xp": amount, "step": state.steps, **early})
    _untest(sim, vow)
    gain_xp(sim, amount, "vow", f"vow kept: {vow.words}")
    _heard(sim, vow, "help", "kept your word")


def _break(sim: Simulation, vow: Vow, how: str) -> None:
    sim.emit("vow_broken", {"vow": vow.id, "words": vow.words, "how": how, "step": sim.state.steps})
    _untest(sim, vow)
    _heard(sim, vow, "harm", "gave it up" if how == "given up" else "broke it")


# Around every commit.


def settle(sim: Simulation, story: bool = True) -> None:
    """Before a commit, and before titles read the turn: count its rolls once a reroll has had its say, then
    see what the next turn may bring. `story` is False for a player command, which is no turn."""
    state, data = sim.state, sim.rules.data
    if state.dead or data.vows is None:
        return
    _count_rolls(sim)
    kept = sum(t == "vow_kept" for t, _ in sim.events)
    if kept and state.vows_kept[-1].step < state.steps:  # A level its own pay brought frees nothing.
        sim.emit("vows_rested", {"count": kept, "step": state.steps})
    if not story:
        return
    if state.vow_offer is not None and waiting(state) is not None and state.vow_offer.turn < sim.turn:
        sim.emit("vow_left", {"words": state.vow_offer.words, "reason": "lapsed"})
    for vow in state.vows:
        after = sim.turn + 1
        if not vow.roll_ready and after - (vow.counted or 0) >= data.vows.roll_gap:
            sim.emit("vow_ready", {"vow": vow.id, "what": "roll"})
        if not vow.test_ready and after - (vow.tested or vow.turn) >= data.vows.test_gap:
            sim.emit("vow_ready", {"vow": vow.id, "what": "test"})


def release(sim: Simulation) -> None:
    """Let go of a vow the engine can no longer see kept, at no cost. After grudges, which may just have
    ended (`due.mark_due`)."""
    for vow in list(sim.state.vows):
        if not _can_come(sim.state, sim.rules.data, vow):
            _release(sim, vow)


def _release(sim: Simulation, vow: Vow) -> None:
    _untest(sim, vow)
    sim.emit("vow_released", {"vow": vow.id, "words": vow.words})


def check_test(sim: Simulation, vow_id: int) -> None:
    """Whether the story may test this vow now: one test at a time, and only now and then."""
    vow = _open(sim.state, vow_id)
    if any(h.tests_vow is not None and not h.resolved for h in sim.state.hooks):
        raise Rejected("a vow is already being tested; one test at a time")
    if not vow.test_ready:
        raise Rejected(f"it is too soon to test vow {vow_id}; the due material says when")


# What the player and the narrator read.


def needs(data: GameData, vow: Vow) -> str:
    """What keeps it, to the player: "you bring down three foes of this kind: wolf"."""
    many = _n(vow.need)
    match vow.kind:
        case "foes" if vow.target.isdigit():
            return f"you bring down {vow.named}, who holds a grudge against you"
        case "foes":
            more = f" (an elite counts as {_n(_rules(data).elite_counts)})" if vow.size == "great" else ""
            return f"you bring down {many} foes of this kind: {vow.named}{more}"
        case "rift":
            if vow.named:
                return f"you destroy the core of {vow.named}"
            return "you close a rift" if vow.size == "ordinary" else "you close one of the old, named rifts"
        case "jobs":
            return f"you finish {many} Tallyhouse jobs"
        case "rule":
            return _rule(data, vow).needs.format(n=many)
    last = _rules(data).last_roll[vow.size]
    tail = "then a last one" if last == "hard" else f"then a last one that is {last}"
    return f"you pass {_n(vow.need - 1)} hard rolls made for this vow, {tail}"


def _rule(data: GameData, vow: Vow) -> VowRule:
    return next(rule for name, rule in _rules(data).rules.items() if name == vow.target)


def _broken_when(data: GameData, vow: Vow) -> str:
    return f"{_rule(data, vow).broken}, or give it up" if vow.kind == "rule" else "you give it up"


def _least_tier(vow: Vow) -> str:
    return (
        f" Only what is Tier {vow.tier} or above counts."
        if vow.tier and vow.kind not in ("rule", "rolls")
        else ""
    )


def drop_price(state: GameState, vow: Vow) -> str:
    """What giving this open vow up costs, in one line."""
    return "nothing, since you have met no such creature" if _unmet(state, vow) else price(vow)


def price(vow: Vow) -> str:
    """What breaking it costs, in one line."""
    colder = f"{vow.heard} trusts you less, and " if vow.heard else ""
    return f"no XP, {colder}no new vow in its place until your next level"


def _end_card(state: GameState, data: GameData, vow: Vow) -> dict[str, Any]:
    trusts = f", and {vow.heard}, who heard you, trusts you more" if vow.heard else ""
    last = f"one last roll, {_rules(data).last_roll[vow.size]}, with your next move for it"
    return {
        "title": "Finish this vow now?",
        "vow": f"“{vow.words}.”",
        "terms": [
            ["So far", f"{vow.done} of {vow.need}. The deed is done in the story."],
            ["If you finish now", f"{last}. It pays {pays_early(state, data, vow)} XP{trusts}."],
            ["If that roll fails", "you lose a step."],
            [
                "If you carry on",
                f"nothing changes. All {_n(vow.need)} steps pay {pays(state, data, vow.size)} XP.",
            ],
        ],
        "foot": "Carrying on costs nothing, and you can still finish early later.",
        "choices": [{"id": "finish", "label": "Finish it now"}, {"id": "carry", "label": "Carry on"}],
    }


def card(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The vow waiting for the player's word, to swear it or to finish it early, as the page and the
    terminal show it."""
    vow = waiting(state)
    if vow is None:
        end = ending(state)
        return _end_card(state, data, end) if end is not None else None
    oath = next((o.name for o in data.oaths if o.id == vow.against), None)
    single = vow.kind == "foes" and vow.target.isdigit()
    who = f", and {vow.heard}, who heard you, trusts you more" if vow.heard else ". Nobody heard you swear it"
    terms = [
        ["Kept when", f"{needs(data, vow)}.{'' if single else _least_tier(vow)}"],
        ["Broken when", f"{_broken_when(data, vow)}."],
        ["Pays", f"{pays(state, data, vow.size)} XP{who}."],
        ["If broken", f"{price(vow)}."],
        *([["Take care", f"This goes against your {oath}."]] if oath else []),
    ]
    return {
        "title": "Swear this vow?",
        "vow": f"“{vow.words}.”",
        "terms": terms,
        "foot": "To change it, type it again in other words. Walking away costs nothing.",
        "choices": [{"id": "swear", "label": "Swear it"}, {"id": "leave", "label": "Walk away"}],
    }


def rows(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The open vows as the page's Journal lists them."""
    return [
        {
            "n": v.id,
            "words": f"“{v.words}.”",
            "needs": needs(data, v),
            "done": v.done,
            "of": v.need,
            "count": f"{v.done} of {v.need}",
            "pays": f"{pays(state, data, v.size)} XP",
            "heard": f"{v.heard} heard you swear it" if v.heard else "",
            "end": _end_words(state, data, v),
        }
        for v in state.vows
    ]


def _end_words(state: GameState, data: GameData, vow: Vow) -> str:
    """What the Journal says of a vow whose deed is done before its count."""
    if vow.closing:
        return f"Your next move for it makes the last roll, for {pays_early(state, data, vow)} XP."
    if _can_finish(vow):
        return (
            f"The deed is done. To finish it early for {pays_early(state, data, vow)} XP, type that you do."
        )
    if vow.deed_done and vow.done < 1:
        return "The deed is done. Pass one step, and you can finish it early."
    return ""  # One short of its count, its next roll is the last one anyway.


def _opens(vow: Vow, gap: int, turn: int | None) -> str:
    """When a vow that moved on takes its next roll, so that nobody offers one before (D-225)."""
    left = 0 if turn is None else (vow.counted or 0) + gap - turn
    if left <= 0:
        return "yet"
    return "this turn; the next turn may have one" if left == 1 else f"for {left} turns, this one included"


def lines(state: GameState, data: GameData, turn: int | None = None) -> list[str]:
    """The open vows, what moves each on, and whether the story may test one, for the narrator."""
    if not state.vows:
        return []
    assert data.vows is not None
    out = ["The player's own vows (the engine counts them; never say one is kept or broken unless it does):"]
    for vow in state.vows:
        line = (
            f"- vow {vow.id}: “{vow.words}.” Kept when {needs(data, vow)}; {vow.done} of {vow.need} so far."
        )
        if vow.heard:
            line += f" {vow.heard} heard it."
        if vow.closing:
            line += (
                " The player finishes it now: their next action that serves it makes the last roll, "
                f"request_check with vow {vow.id}, {_least(data, vow).value} or harder at challenge_tier "
                f"{vow.tier}."
            )
        elif vow.kind == "rolls":
            line += (
                " Its deed is done; the player decides when to finish it."
                if vow.deed_done and _short(vow)
                else ""
            )
            line += (
                f" When an action truly serves it, request_check with vow {vow.id}, {_least(data, vow).value}"
                f" or harder at challenge_tier {vow.tier}."
                if vow.roll_ready
                else f" It moved on lately: no roll for it {_opens(vow, data.vows.roll_gap, turn)}."
            )
        out.append(line)
    ready = [v for v in state.vows if v.test_ready]
    if ready and not any(h.tests_vow is not None and not h.resolved for h in state.hooks):
        out.append(
            f"A vow may be tested (vow {' or '.join(str(v.id) for v in ready)}): a chance to move it on, or "
            "a temptation to break it. Only if this scene has room; then register_hook with tests_vow. The "
            "player may turn it down at no cost."
        )
    return out
