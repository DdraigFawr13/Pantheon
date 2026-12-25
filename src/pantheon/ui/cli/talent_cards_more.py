"""The cards of the Talents about paths, and of the Legendary Talents (D-211 S1). See `talent_cards.py`."""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine import own_paths, talent_limits
from pantheon.ui.cli.cards import LIMIT as FOE_LIMIT
from pantheon.ui.cli.cards import Card, card, chances, count, listed
from pantheon.ui.cli.glossary import blow_hp, hp
from pantheon.ui.cli.talent_cards import GOOD, GROWS, LIMIT, Held

# Paths ------------------------------------------------------------------------------------------------------


def _step_line(t: Held, start: bool = False) -> str:
    """What one step is, with the character's own path if they have one that moves by steps."""
    said = (
        "One step is 1 of what the path counts, such as 1 momentum or 1 charge. If the path counts nothing, "
        "one step is the first thing it does, such as hiding you."
    )
    mine = own_paths.stepped(t.state, t.data, start)
    return f"{said} Your path for this is {mine.name}." if mine else said


_PATH = "This is about your [[path|path]], the special way of fighting that comes with an affinity."


def _own_start(t: Held) -> Card:
    return card(
        "You start each fight with your path already one step further.",
        [_PATH, _step_line(t, start=True), "This happens by itself."],
        facts=t.extra("Your attacks"),
    )


def _own_carry(t: Held) -> Card:
    return card(
        "You keep one step of your path from one fight to the next.",
        [
            f"{_PATH} Normally, what you build up is gone when the fight ends.",
            "If you still have some when a fight ends, you start the next fight with one step of it.",
            _step_line(t, start=True),
            "If you take a [[full_rest|full rest]] first, you lose it.",
        ],
        facts=t.extra("Your attacks"),
    )


def _own_on_miss(t: Held) -> Card:
    return card(
        "When your attack fails, your path still moves one step further.",
        [
            f"{_PATH} Normally, it only moves when a move works.",
            "This happens by itself when you roll a [[roll|Failure]] on an [[attack|attack]].",
            _step_line(t),
        ],
        facts=t.extra("Your attacks"),
    )


def _own_from_any(t: Held) -> Card:
    return card(
        "Attacks with your other affinities also move your path one step further.",
        [
            f"{_PATH} Normally, only skills of that [[affinity|affinity]] move it.",
            f"This happens by itself when you roll [[roll|{GOOD}]] on an [[attack|attack]] with a skill of "
            "another affinity. It happens once a [[turn|turn]] at most.",
            _step_line(t),
        ],
        facts=t.extra("Your attacks"),
    )


def _own_empty(t: Held) -> Card:
    more = t.extra("While your path is at 0, your attacks", "attack")
    now = more[0][1].split(" At a higher Tier: ")
    less = blow_hp(t.state, t.data, int(t.p["defence"]))
    return card(
        "While your path has nothing built up, you attack better and take less damage.",
        [
            f"{_PATH} Some paths count something, such as momentum or charge. This Talent works while "
            "you have 0 of it in a fight.",
            f"Your [[attack|attacks]] then get {chances(int(t.p['attack']))}.",
            f"Each attack on you then does about {less} HP less damage.",
        ],
        facts=[(GROWS, f"The chances your attacks get: {now[1]}")] if len(now) > 1 else [],
    )


def _own_heal(t: Held) -> Card:
    percent = int(t.p["percent"])
    return card(
        "When your path would add damage to an attack, you can heal instead.",
        [
            f"{_PATH} Some paths make an attack take more [[hits|HP]] from a foe.",
            "Choose this when you [[attack|attack]], before you roll. The foe loses only what the attack "
            f"normally takes. For every {t.damage(1)} HP your path would have added, you heal "
            f"{hp(t.state, percent)} HP.",
            "You can do it as often as you like, but only when you are hurt.",
        ],
        facts=t.extra("Your attacks"),
    )


def _own_early(t: Held) -> Card:
    steps = t.later(lambda p, _: int(p["bonus"]))
    more = listed([f"{n} from Tier {tier}" for tier, n in steps]) if steps else ""
    return card(
        "Outside a fight, make one roll better. Your next fight then starts with less.",
        [
            f"{_PATH} Some paths start each fight with something, such as 1 charge.",
            "Outside a fight, you can use that up early. Your next [[roll|roll]] outside a fight gets "
            f"{chances(int(t.p['bonus']))}.",
            "Your next fight then starts with 1 less of it.",
        ],
        facts=[
            (LIMIT, "Once before each fight."),
            *([(GROWS, f"The chances that roll gets: {more}.")] if more else []),
        ],
    )


def _join_free(t: Held) -> Card:
    n = int(t.p["casts"])
    first = "first joined skill" if n == 1 else f"first {n} joined skills"
    return card(
        f"The {first} you use in each fight {'is' if n == 1 else 'are'} free.",
        [
            "A [[joined|joined skill]] belongs to two affinities at once.",
            f"You pay no [[mana|mana]] or [[stamina|stamina]] for {'it' if n == 1 else 'them'}. This happens "
            "by itself.",
        ],
        facts=[*t.higher("casts", lambda k: f"the first {k} joined skills"), *t.extra("Your joined skills")],
    )


def _join_again(t: Held) -> Card:
    return card(
        f"{t.often()}, use a joined skill again without waiting.",
        [
            "A [[joined|joined skill]] belongs to two affinities at once. After you use one, you have to "
            "[[wait|wait]] some turns before you can use it again.",
            "With this Talent, you can use one while you should still be waiting. You pay its cost as usual.",
        ],
        facts=[t.limit(), *t.extra("Your joined skills")],
    )


# Legendary: in a fight --------------------------------------------------------------------------------------


def _late_wounds(t: Held) -> Card:
    return card(
        "In a fight, damage from foes reaches you one turn late.",
        [
            "When a foe's attack gets through, you lose no HP this [[turn|turn]]. You lose it at the end of "
            "the next turn.",
            "If that foe is out of the fight by then, you never lose that HP.",
            "If you win or get away first, you never lose it either.",
        ],
    )


def _never_twice(t: Held) -> Card:
    return card(
        "In a fight, moves you haven't used yet work more often, and moves you repeat work less often.",
        [
            "The first time you use a [[skill|skill]] in a fight, its roll gets "
            f"{chances(int(t.p['new']))}. Each time after that in the same fight, it gets "
            f"{chances(int(t.p['used']))}.",
            "A move without a skill, such as a plain [[attack|attack]] or a plain [[block|block]], counts "
            "the same way.",
            "Each new fight starts fresh.",
        ],
    )


def _skill_for_life(t: Held) -> Card:
    percent = int(t.p["hp_percent"])
    return card(
        "When an attack would take you to 0 HP, you can give up a skill for good to stay up.",
        [
            "The game asks you when it happens. You choose one of your skills for fights, or you say no and "
            "[[zero_hp|fall]].",
            f"If you give one up, you stay up with {hp(t.state, percent)} HP, {percent} % of your "
            "[[full_hp|full HP]].",
            "The skill is gone, and you can never learn it again.",
        ],
        facts=[(LIMIT, "Once in each fight.")],
    )


def _all_or_nothing(t: Held) -> Card:
    hits, n = t.data.combat.attack_hits, int(t.p["times"])
    nothing = f"The foe loses none. The foes' attacks do {t.p['worse']} % more damage to you this turn."
    return card(
        "Before an attack, choose to risk it: it does twice the damage, or none.",
        [
            "Choose it when you [[attack|attack]], before you roll.",
            f"You can only do it to a foe that has more than {t.foes(1)} left. {FOE_LIMIT}",
            "You can do it as often as you like.",
        ],
        rolls=(
            "Your [[roll|roll]] then decides:",
            {
                "triumph": f"The foe loses {t.damage(hits['triumph'] * n)} HP.",
                "success": f"The foe loses {t.damage(hits['success'] * n)} HP.",
                "success_at_cost": nothing,
                "failure": nothing,
            },
        ),
    )


def _no_wasted_blow(t: Held) -> Card:
    return card(
        "When an attack fails, your next good attack does more damage.",
        [
            f"Each time you roll a [[roll|Failure]] on an [[attack|attack]], the next "
            f"attack on which you roll {GOOD} takes {t.more(1)} from the foe. This adds up, to at most "
            f"{t.damage(int(t.p['most']))} HP.",
            "A Success at a cost adds nothing and uses nothing up.",
            "What has added up is gone when the fight ends.",
        ],
    )


def _who_is_next(t: Held) -> Card:
    return card(
        "When you beat a foe, no other foe can attack you that turn.",
        [
            "This happens by itself when your [[attack|attack]] takes a foe's last [[hits|HP]].",
            "All the other foes' attacks do nothing that [[turn|turn]].",
            "There is no limit to how often this happens.",
        ],
    )


def _two_at_once(t: Held) -> Card:
    return card(
        "Once in each fight, attack twice in one turn.",
        [
            "Choose it when you [[attack|attack]]. You then make a second attack before the foes attack.",
            "If the first attack uses a [[skill|skill]], the second must use a different one, or none. You "
            "pay for each skill you use.",
            f"The second attack gets {chances(int(t.p['second']))}.",
        ],
        facts=[(LIMIT, "Once in each fight.")],
    )


def _swear_off(t: Held) -> Card:
    return card(
        "Give up one thing you do. In return, all your rolls in fights are better.",
        [
            "Outside a fight, you choose one thing you use now: [[block|blocking]], healing, "
            "[[get_away|running away]], or one of your [[affinity|affinities]].",
            f"While you do without it, all your [[roll|rolls]] in fights get {chances(int(t.p['bonus']))}.",
            "The game stops you before you do it by mistake. You can choose to break your promise at any "
            f"time. This Talent then does nothing for {t.p['silent_days']} days. After that, you can choose "
            "again.",
        ],
    )


# Legendary: people and beasts -------------------------------------------------------------------------------


def _every(t: Held) -> tuple[str, str]:
    days = int(t.p[talent_limits.EVERY])
    return (LIMIT, "Once a day." if days == 1 else f"Once every {days} days.")


def _deal(t: Held) -> Card:
    return card(
        "Make a deal that the other person can't break.",
        [
            "You and someone you have met agree what each of you will do. The Talent can't make them agree.",
            "They then do exactly what was agreed, and nothing more. Nothing can stop them, not even if they "
            "change their mind.",
            "You can break your side. That counts as betraying them, they are free of their side, and this "
            f"Talent does nothing for {t.p['silent_days']} days.",
            "You can't make such a deal with someone who speaks for a god.",
        ],
        facts=[_every(t), ("Can't use", "In a fight.")],
    )


def _truth(t: Held) -> Card:
    return card(
        "Ask someone a question. They can't lie to you.",
        [
            "Ask someone you have met. They tell you the truth, or they say that they won't answer.",
            "Then they may ask you one question. You can't lie either: you tell the truth, or you say that "
            "you won't answer.",
        ],
        facts=[_every(t), ("Can't use", "In a fight.")],
    )


def _befriend(t: Held) -> Card:
    n, share = int(t.p["blows"]), int(t.p["percent"])
    return card(
        "A foe you get to give in helps you in your next fight.",
        [
            "In a fight, you can try to [[calm|get a foe to give in]] instead of beating it.",
            "That foe then stands with you in your next fight. If several gave in, the last one comes.",
            f"It takes {share} % of the damage for you from each of the first {n} attacks that get through. "
            "Then it leaves.",
            "It doesn't attack anyone.",
        ],
    )


def _beast_bond(t: Held) -> Card:
    assert t.data.companions is not None
    act = t.data.companions.ways["fang" if t.p["way"] == "fang" else "hide"].acts["cover"]
    return card(
        "A beast becomes your companion, whatever your affinities are.",
        [
            "Early in your story, a beast offers to stay with you. You can say no.",
            "It fights beside you. While it covers you, each attack meant for you has "
            f"{chances_of(act.draw)} to go for the beast instead.",
            "You can only have one companion. While the beast is with you, a person can't be your companion.",
        ],
    )


def chances_of(n: int) -> str:
    return f"about {count(n, 'chance')} in 100"


# Legendary: rolls, trades and learning ----------------------------------------------------------------------


def _saved_luck(t: Held) -> Card:
    return card(
        "Save a good roll now, and use it later when you need it.",
        [
            f"After you roll [[roll|{GOOD}]], you can save that roll. What you were doing then fails.",
            "Later, you can choose to use the saved roll in place of a new one. You choose before the dice "
            "are rolled.",
            "The saved roll was good, but a harder task may still need a better one. The game tells you what "
            "it is good enough for.",
        ],
        facts=[(LIMIT, "1 saved roll at a time. You keep it until you use it.")],
    )


def _another_way(t: Held) -> Card:
    return card(
        "When you can't get in or get past something, you find another way.",
        [
            "Use it when a way is shut, or after a [[roll|roll]] to get past something fails.",
            "It always works. You don't roll for it.",
            "You come out somewhere you didn't expect. The game picks where.",
        ],
        facts=[_every(t), ("Can't use", "In a fight.")],
    )


def _take_back(t: Held) -> Card:
    return card(
        "Undo your last turn and do something else instead.",
        [
            "Everything in that turn is undone, good and bad. Only your character remembers it.",
            "If you then do the same thing again, the dice are rolled again, so it may go another way.",
            "It doesn't work once you are at [[zero_hp|0 HP]].",
        ],
        facts=[_every(t)],
    )


def _master_day(t: Held) -> Card:
    return card(
        "Do one job in your profession as if you were a master of it.",
        [
            "Make or gather one time. For that job, your [[job_level|profession level]] counts as high "
            "enough for anything in your profession.",
            f"If you make something and roll [[roll|{GOOD}]], you get the [[fine|fine]] version, if there is "
            "one. Normally that takes a Triumph.",
            "You still need the materials.",
        ],
        facts=[_every(t)],
    )


def _hurt_lesson(t: Held) -> Card:
    return card(
        "After you win against a foe that hurt you, you can learn a skill of its affinity.",
        [
            "The foe must have an [[affinity|affinity]], and its attacks must have taken HP from you.",
            "After the fight, the game offers you up to 3 [[rarity|Common]] skills of that affinity. You "
            "learn one of them for good, or none.",
            "You don't need to have that affinity.",
            "If you learn none, the days below don't start. You get an offer after the next such fight.",
        ],
        facts=[_every(t)],
    )


def _equal_strength(t: Held) -> Card:
    return card(
        "All your affinities count as strong as your strongest one when you learn skills.",
        [
            "How strong an [[affinity|affinity]] is decides which of its skills you can learn, and how good "
            "they can become.",
            "With this Talent, every affinity you have [[awake|awake]] counts as strong as your strongest.",
            "It doesn't change anything else about your affinities.",
        ],
    )


def _morning_gift(t: Held) -> Card:
    return card(
        "After each full rest, you can use one new skill until the next one.",
        [
            "When you take a [[full_rest|full rest]], the game picks a [[skill|skill]] at random that you "
            "never learned. It can be of any [[affinity|affinity]], also one you don't have.",
            "You can use it as if you had learned it. You pay its cost as usual.",
            "At your next full rest, it is gone, and you get a different one.",
        ],
    )


MORE: dict[str, Callable[[Held], Card]] = {
    "own_start": _own_start,
    "own_carry": _own_carry,
    "own_on_miss": _own_on_miss,
    "own_from_any": _own_from_any,
    "own_empty": _own_empty,
    "own_heal": _own_heal,
    "own_early": _own_early,
    "join_free": _join_free,
    "join_again": _join_again,
    "late_wounds": _late_wounds,
    "never_twice": _never_twice,
    "skill_for_life": _skill_for_life,
    "all_or_nothing": _all_or_nothing,
    "no_wasted_blow": _no_wasted_blow,
    "who_is_next": _who_is_next,
    "two_at_once": _two_at_once,
    "swear_off": _swear_off,
    "deal": _deal,
    "truth": _truth,
    "befriend": _befriend,
    "beast_bond": _beast_bond,
    "saved_luck": _saved_luck,
    "another_way": _another_way,
    "take_back": _take_back,
    "master_day": _master_day,
    "hurt_lesson": _hurt_lesson,
    "equal_strength": _equal_strength,
    "morning_gift": _morning_gift,
}
