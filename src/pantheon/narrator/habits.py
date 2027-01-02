"""How the last scenes closed and what they said was felt, for the next brief, so that scenes aren't all
alike (D-235, D-309). All of it is read from the scenes' own words, so it works for any save."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence

from pantheon.narrator.notices import NOTICE, ODDS_MARK

SCENES = 3  # How many of the last scenes the brief looks at, for how they closed,
FELT = 5  # and for the feelings they named.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _paragraphs(scene: str) -> list[str]:
    """A scene as the narrator wrote it, without dice lines and odds."""
    text = ODDS_MARK.sub("", NOTICE.sub("", scene))
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def endings_line(scenes: Sequence[str]) -> str:
    """The last scenes' closing sentences side by side: a narrator sees its own habit once it is laid out,
    and no list of words catches every threat (D-235, "Plain talk"). The newest is not quoted: the narrator
    has just written it, and a brief never reads it back (D-252)."""
    if len(scenes) < SCENES:
        return ""
    before = [_paragraphs(scene) for scene in scenes[-SCENES:-1]]
    shown = " / ".join(_SENTENCE_END.split(paragraphs[-1])[-1] for paragraphs in before if paragraphs)
    return (
        f"[The two scenes before the last one closed on: {shown} End this one on another kind of thing than "
        "those and the last.]"
    )


_SPEECH = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')
_FEELINGS = {
    "fear": r"afraid|frighten\w*|scared|scary|fear\w*|terrif\w+|dread\w*",
    "relief": r"relie(?:f|ved)",
    "gladness": r"glad|happy|happier|happily|delight\w*|pleased|joy",
    "pride": r"proud\w*|pride",
    "anger": r"angry|angrily|anger|furious\w*|annoyed|rage",
    "shame": r"ashamed|shame|guilty|guilt",
    "sorrow": r"sad|sadness|grief|grieved|felt sorry|was sorry",
    "worry": r"worr(?:y|ied)|nervous\w*|uneasy|anxious\w*",
    "being sick of something": r"sick of|fed up|hated",
}


def feelings(scene: str) -> list[str]:
    """The feelings a scene names outright, outside what people say."""
    told = _SPEECH.sub(" ", "\n".join(_paragraphs(scene)))
    return [name for name, words in _FEELINGS.items() if re.search(rf"\b(?:{words})\b", told, re.I)]


def feelings_line(scenes: Sequence[str]) -> str:
    """What the last scenes named, since a narrator who sees two of them names relief four times running."""
    counts = Counter(name for scene in scenes[-FELT:] for name in feelings(scene))
    if not counts:
        return ""
    shown = ", ".join(name if n == 1 else f"{name} ({n} times)" for name, n in counts.most_common())
    return (
        f"[Feelings that the last {min(FELT, len(scenes))} scenes named outright: {shown}. Name none of "
        "these now: what the character does, notices or says shows it.]"
    )


def asked(scene: str) -> bool:
    """Whether somebody asks something in a scene's last two paragraphs."""
    return any("?" in said for p in _paragraphs(scene)[-2:] for said in _SPEECH.findall(p))


def question_line(scenes: Sequence[str]) -> str:
    """At most every second scene closes on a question to the character (owner, 2027-01-01)."""
    if not scenes or not asked(scenes[-1]):
        return ""
    return (
        "[The last scene closed on a question. Let this one finish without one: what the player did comes to "
        "its end, the moment gets its room, and nobody asks the character anything as it closes.]"
    )


_SCORE = re.compile(
    r"\b(?:(?:one|two|three|four|five|six|seven|that's) (?:one )?(?:to|for) (?:me|you|us)\b"
    r"|(?:keep\w*|kept|the) score\b|the count (?:is|stands)\b"
    r"|call (?:it|that) even|(?:was|were|be|am|got|came) (?:the )?first\b"
    r"|(?:beat|race[ds]?) (?:you|me)\b|(?:I|you)(?:'d|'ve|'ll)? (?:win|won)\b)",
    re.I,
)


def keeps_score(scene: str) -> bool:
    """Whether somebody keeps score aloud: who was first, who leads, who won."""
    return any(_SCORE.search(said) for p in _paragraphs(scene) for said in _SPEECH.findall(p))


def score_line(scenes: Sequence[str]) -> str:
    """A rival's boast is good once and tiring in every scene: two of three player judges said so (D-309)."""
    count = sum(map(keeps_score, scenes[-FELT:]))
    if not count:
        return ""
    return (
        f"[Somebody kept score aloud, such as who was first or who leads, in {count} of the last "
        f"{min(FELT, len(scenes))} scenes. Leave that out of this one, unless the player brings it up: these "
        "people have other things to talk of.]"
    )


_BARE = 5  # Words told beside a spoken line that still show nobody: "said Benn, without looking up".


def bare_talk(scene: str) -> tuple[int, int]:
    """How many paragraphs with speech in them show next to nothing beside it, and how many there are."""
    spoken = [p for p in _paragraphs(scene) if _SPEECH.search(p)]
    return sum(len(_SPEECH.sub(" ", p).split()) <= _BARE for p in spoken), len(spoken)


def bare_talk_line(scenes: Sequence[str]) -> str:
    """Talk with nothing to see around it reads as choppy (owner, 2027-01-02, D-313). Told the count, a
    narrator mends it; half of a talk's lines may still be bare."""
    bare, spoken = bare_talk(scenes[-1]) if scenes else (0, 0)
    if spoken < 3 or bare * 2 <= spoken:
        return ""
    return (
        f"[In the last scene {bare} of {spoken} spoken passages had almost nothing around them to see. If "
        "people talk in this one, let fewer lines be spoken, and show the speaker while they say them.]"
    )
