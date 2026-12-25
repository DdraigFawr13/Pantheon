"""Worn habits, counted after each scene, and how this scene gives its choices (D-235, MV.S2).

Nothing here refuses a scene: a refusal costs the player the wait. What is found goes into the next brief,
one line for the choices and at most one for a habit. The counts are rough on purpose, made from the words
alone. A scene is the prose as saved, with the engine's dice lines and odds in it.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from pantheon.engine.state import STATS
from pantheon.narrator.notices import NOTICE, ODDS_MARK

SCENES = 3  # How many of the last scenes a count looks at.
WORN = 2  # More than this many across them is a habit.
_SPEECH = re.compile(r'"[^"\n]*(?:"|$)', re.M)
_QUOTES = str.maketrans({0x201C: '"', 0x201D: '"', 0x2019: "'", 0x2018: "'"})
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_BE = r"(?:was|were|felt|looked|seemed|grew|got|is|are|feels?)"
_VERY = r"(?:(?:so|very|too|rather|quite|almost|suddenly|still|a little|more|not) )*"
_FEELING = (
    r"(?:afraid|frightened|scared|terrified|nervous|worried|anxious|uneasy|angry|furious|annoyed|irritated"
    r"|relieved|pleased|delighted|happy|glad|proud|ashamed|embarrassed|guilty|sad|sorry|lonely|jealous"
    r"|excited|surprised|astonished|disappointed)"
)
_THING = (
    r"(?:steps?|stairs?|stones?|rock|door|gate|wall|floor|rope|cable|sack|bag|clay|knot|cord|blade|knife"
    r"|dagger|sword|spear|lantern|lamp|fire|river|water|current|ice|wind|rain|fog|mist|dark|darkness"
    r"|silence|room|house|road|bridge|boat|cart|tree|trees|forest|hum|shard|rift|night|morning)"
)
_MIND = (
    r"(?:thought|waited|wanted|decided|considered|reconsidered|refused|agreed|disagreed|listened|remembered"
    r"|forgot|knew|watched|hesitated|objected|minded|chose|answered|breathed|had (?:other|its own) ideas"
    r"|made up its mind|changed its mind|seemed to (?:think|wait|want|listen|watch))"
)
_PATTERNS: Mapping[str, re.Pattern[str]] = {
    "comparison": re.compile(
        r"(?<!sounded )(?<!sound )(?<!looked )(?<!would )(?<!not )\blike "
        r"(?:a|an|the|some|something|someone|somebody|\w+ing)\b"
        r"|\bas if\b|\bas though\b|\bthe way (?:a|an|some|people|you)\b"
        # A size is given as a size ("as big as a loaf"), which the voice asks for.
        r"|\bas (?!long|soon|far|well|much|many|big|small|wide|large|thick|tall|high|deep|heavy)"
        r"\w+ as (?:a|an|the)\b",
        re.I,
    ),
    "feeling": re.compile(rf"\b{_BE} {_VERY}{_FEELING}\b", re.I),
    "aside": re.compile(
        r"\b(?:considering[.,]|at any rate|more or less|to be fair|all things considered|apparently"
        r"|evidently|it was a (?:very )?good (?!deal|way|size|while)\w+(?: of \w+)?[.,]"
        r"|for once\b|nobody had ever|in fairness|which was (?:something|more than|at least)"
        r"|(?:he|she|they) supposed\b|(?:he|she|they) had to admit"
        r"|not (?:his|her|their|the) (?:best|finest|worst)|as (?:plans|mornings|days|jobs) go"
        r"|could do that sum)|(?:^|(?<=[.!?] ))(?:So )?[Tt]hat (?:was|made) (?:that|no|one|two|three|four)\b",
        re.I | re.M,
    ),
    "mind": re.compile(rf"\b(?:the|its|his|her|their) {_THING} (?:just |only |still )?{_MIND}\b", re.I),
}
_ITALIC = re.compile(r"(?<![*\w])\*(?![*\s])([^*\n]+?)(?<!\s)\*(?![*\w])|(?<!\w)_(?!\s)([^_\n]+?)_(?!\w)")
_STAT = re.compile(r"\b(?:" + "|".join(s.capitalize() for s in STATS) + r")\b")
_QUIP_WORDS = 7
_JUST_SAID = re.compile(r'[.,!?]" ?[^.!?"\n]{0,60}$')  # `"Go round," said Tam (no roll).` is Tam's way.


def _prose(scene: str) -> str:
    """A scene as the narrator wrote it: no dice lines, straight quotes. The odds marks stay."""
    return NOTICE.sub("", scene).translate(_QUOTES).strip()


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def telling(scene: str) -> str:
    """The teller's own words: no speech, dice lines or odds. People may joke and compare as they like."""
    return re.sub(r"[ \t]{2,}", " ", _SPEECH.sub(" ", ODDS_MARK.sub("", _prose(scene))))


def _italic_thoughts(scene: str) -> int:
    """Italics in the telling. One word leaned on (*knew*) is no thought."""
    found = (m[1] or m[2] for m in _ITALIC.finditer(telling(scene)))
    return sum(len(words.split()) > 1 for words in found)


def _quips(scene: str) -> int:
    """Paragraphs of telling that end on a very short sentence after a longer one."""
    count = 0
    for paragraph in _paragraphs(ODDS_MARK.sub("", _prose(scene))):
        sentences = _SENTENCE_END.split(paragraph)
        if '"' in paragraph or len(sentences) < 2:
            continue
        count += len(sentences[-1].split()) <= _QUIP_WORDS
    return count


def _named_stats(scene: str) -> int:
    """Stats named in the telling. One that opens a sentence may be the plain word (Presence, Resolve)."""
    text = telling(scene)
    return sum(
        1 for m in _STAT.finditer(text) if m.start() and not re.search(r"[.!?\n]\s*$", text[: m.start()])
    )


def ending(scene: str) -> str:
    """What the last paragraph stops on, when it is one of the endings that wear thin; else empty."""
    paragraphs = _paragraphs(ODDS_MARK.sub("", _prose(scene)))
    if not paragraphs:
        return ""
    last = paragraphs[-1]
    if re.search(r'\?"\W*$', last):
        return "a question"
    stop = _SENTENCE_END.split(last)[-1]
    if re.search(r"\b(?:knock\w*|bang\w*|rang|bell|horn|shout\w*|scream\w*|footsteps|hoof\w*)\b", stop, re.I):
        return "a noise"
    if re.search(r"\b(?:waited|waiting|looked at|watched|watching|held out|kept (?:it|his|her) \w+)\b", stop):
        return "somebody waiting or looking"
    return "a line of talk" if last.endswith('"') else ""


def counts(scene: str) -> Counter[str]:
    """How often each habit turns up in one scene."""
    text = telling(scene)
    found = Counter({name: len(pattern.findall(text)) for name, pattern in _PATTERNS.items()})
    found["italic"] = _italic_thoughts(scene)
    found["quip"] = _quips(scene)
    found["stat"] = _named_stats(scene)
    return found


def _grams(text: str, size: int) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z']+", text.translate(_QUOTES).lower())
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


def borrowed(scene: str, samples: str, size: int = 6) -> str:
    """Words in a row that the scene took from the voice's samples, or empty."""
    shared = _grams(telling(scene), size) & _grams(samples, size)
    return " ".join(min(shared)) if shared else ""


# How a scene gave its choices ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Given:
    """Where the marked approaches stand in a scene, and who brings them up."""

    late: bool  # None of them before the scene's last third.
    together: bool  # All of them in one paragraph, or in two side by side.
    said: bool  # Most of them are in somebody's speech.

    def words(self) -> str:
        where = "near the end" if self.late else "from early on"
        how = "all together" if self.together else "spread out"
        return f"{where}, {how}, {'in talk' if self.said else 'in the telling'}"


def given(scene: str) -> Given | None:
    """How a scene gave its choices, or None when it marked fewer than two approaches."""
    text = _prose(scene)
    marks = [m.start() for m in ODDS_MARK.finditer(text)]
    if len(marks) < 2:
        return None
    speech = [m.span() for m in _SPEECH.finditer(text)]
    at = [text.count("\n\n", 0, m) for m in marks]
    said = sum(any(a <= m < b for a, b in speech) or bool(_JUST_SAID.search(text[:m])) for m in marks)
    whole = len(text.split())
    return Given(
        late=len(text[: marks[0]].split()) >= whole * 0.6,
        together=at[-1] - at[0] <= 1,
        said=said * 2 > len(marks),
    )


# What the next brief says ----------------------------------------------------------------------------------

# Ways to bring the choices up, and the shape each makes. The first is the furthest from a list at the end.
WAYS: tuple[tuple[Given, str], ...] = (
    (
        Given(late=False, together=False, said=False),
        "the first way is in plain sight in the opening paragraph, and each other way turns up later, in a "
        "paragraph of its own, as the character gets on with what the player typed",
    ),
    (
        Given(late=False, together=True, said=True),
        "somebody argues for one way in the first half of the scene, and the character sees the other ways "
        "then and there; then the scene goes on and something else happens",
    ),
    (
        Given(late=False, together=False, said=True),
        "somebody offers or asks for one thing early on, and the character sees the other ways "
        "for themselves in later paragraphs, from what is in the room",
    ),
    (
        Given(late=False, together=True, said=False),
        "halfway through, something goes wrong or turns up, and the ways to meet it are told right there; "
        "the rest of the scene shows what is changing meanwhile",
    ),
)
CURES: Mapping[str, tuple[str, str]] = {
    "italic": ("put thoughts in italics", "write every thought as a plain sentence in ordinary type"),
    "mind": ("gave things a mind, such as a door that waits", "say what the thing did"),
    "aside": (
        "let the teller pass dry remarks",
        "report what happened; leave any joke to somebody's talk",
    ),
    "quip": ("ended paragraphs on a short clever line", "stop each paragraph on the deed before it"),
    "comparison": ("leaned on comparisons", "say what the thing is, with none"),
    "feeling": ("named feelings outright", "show each one in what the person does, in the same sentence"),
    "stat": ("named stats in the telling", "give the plain reason a thing is easy or hard"),
}
_LIMITS = {"italic": 0}


def way_for(scenes: Sequence[str], turn: int) -> str:
    """How this scene brings its choices up: a way the last scenes did not use, a different one each turn."""
    used = {g for g in map(given, scenes[-SCENES:]) if g is not None}
    left = [way for shape, way in WAYS if shape not in used] or [way for _, way in WAYS]
    return left[turn % len(left)]


def choices_line(scenes: Sequence[str], turn: int, *, fight: bool = False) -> str:
    """How the last scenes gave their choices, and another way for this one. In a `fight` the game lists the
    moves, so the way is only for a turn that ends it."""
    way = (
        f"{way_for(scenes, turn)}. If that cannot fit what the player typed, find another way, but no run of "
        "choices near the end. Each way is one short sentence of its own with its mark at the end, and its "
        "price is the next short sentence, said outright, never a tail with though, if, unless, but or which"
    )
    if fight:
        return f"[If this turn ended the fight, the scene has choices again: {way}.]"
    past = [g.words() for g in map(given, scenes[-SCENES:]) if g is not None]
    told = ""
    if past:
        told = f"The last {_scenes(len(past))} with choices gave them "
        told += past[0] if len(set(past)) == 1 else f"like this, oldest first: {'; '.join(past)}"
        told += ". "
    return f"[{told}Choices in this scene: {way}.]"


def habit_line(scenes: Sequence[str], samples: str = "") -> str:
    """The one worn habit most worth curing, or empty. It must be in the last scene too, so that the line
    goes away once the narrator has dropped it."""
    last = scenes[-SCENES:]
    if not last:
        return ""
    if samples and (words := borrowed(last[-1], samples)):
        return f'[The last scene took "{words}" from the samples. Reuse nothing from them.]'
    each = [counts(scene) for scene in last]
    total = sum(each, Counter[str]())
    over = {h: total[h] - _LIMITS.get(h, WORN) for h in CURES if each[-1][h]}
    worst = max(over, key=lambda h: over[h], default="")
    if worst and over[worst] > 0:
        did, cure = CURES[worst]
        return f"[The last {_scenes(len(last))} {did}. In this one, {cure}.]"
    ends = [ending(scene) for scene in last]
    if len(last) == SCENES and ends[0] and len(set(ends)) == 1:
        return f"[The last three scenes ended on {ends[0]}. End this one another way.]"
    return ""


def _scenes(n: int) -> str:
    return {1: "scene", 2: "two scenes", 3: "three scenes"}[n]
