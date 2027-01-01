"""Lore and dossiers retrieved by FTS5 (M3 slice S2, MEM-03, D-086): what matters this turn, not everything.

The index lives in memory and is rebuilt from `world/` once per process (D-086 changes architecture section 5,
which listed `lore` as a save table that play never wrote). Static rows are the `##` sections of the public
lore files; each turn adds the known people and places (engine fields plus every summary that names them),
the chapter summaries and any released secret, then asks for the terms this turn puts in play.

Each public lore file's opening, the text before its first `##` heading, is always sent (the core digest).
A section's table of places is sent in part: what lies near, and what is named now. So a new place in canon
takes no room from other lore. So are the lists with a line for each people (D-309): the character's own, and
those named now.
Nothing secret or sealed is indexed unless the engine has released it (NAR-02).
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from pantheon.engine.state import GameState
from pantheon.engine.trust import fate_words
from pantheon.memory.budget import estimate
from pantheon.storage.db import Summary
from pantheon.world.loader import World

LORE_CAP = 4_000  # Estimated tokens for the whole layer, the core digest included (D-086 Builder notes).
PLACES_NEAR = 10  # Rows of one region's places sent unasked, first in canon first; others wait to be named.
_MORE_PLACES = "(Canon has more places; these are the ones near or named now.)"
_MORE_PEOPLES = "(Canon has more peoples; these are the character's own and those named now.)"
# Sent whole in the cached system block (layer 2) or at the opening, so never indexed again here.
_NOT_INDEXED = ("overview", "power_tiers", "pantheon", "protagonist_seed")
_STATIC = "section"
_HOOK_WORD = re.compile(r"[A-Za-z][A-Za-z'-]{3,}")
# Common words a hook's description uses that would match half the canon and say nothing about it.
_STOP = frozenset(
    {
        "about",
        "after",
        "again",
        "also",
        "back",
        "been",
        "before",
        "being",
        "came",
        "come",
        "could",
        "does",
        "done",
        "down",
        "each",
        "even",
        "from",
        "have",
        "here",
        "into",
        "just",
        "like",
        "made",
        "make",
        "more",
        "most",
        "much",
        "must",
        "near",
        "never",
        "next",
        "only",
        "other",
        "over",
        "said",
        "same",
        "says",
        "should",
        "some",
        "still",
        "such",
        "than",
        "that",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "until",
        "upon",
        "very",
        "wants",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "will",
        "with",
        "within",
        "would",
        "your",
    }
)


@dataclass(frozen=True)
class Section:
    entry: str  # The lore file's id.
    heading: str
    body: str


def _sections(world: World) -> tuple[list[str], list[Section]]:
    """Every indexed file's core digest, and its `##` sections (a `###` stays inside its `##`)."""
    digests: list[str] = []
    sections: list[Section] = []
    for entry in world.lore:
        if entry.visibility != "public" or entry.id in _NOT_INDEXED:
            continue
        parts = re.split(r"(?m)^## ", entry.body)
        digests.append(parts[0].strip())
        for part in parts[1:]:
            heading, _, body = part.partition("\n")
            sections.append(Section(entry.id, heading.strip(), body.strip()))
    return digests, sections


def _quote(term: str) -> str:
    return '"' + term.replace('"', '""') + '"'


def _contains(text: str, name: str) -> bool:
    """The whole name, in any case; a possessive ("Mara Venn's") still names it."""
    return re.search(rf"(?<![\w']){re.escape(name)}(?!\w|['\u2019](?!s\b))", text, re.IGNORECASE) is not None


# A name's first word when it is a title or a common word, so not what people call them.
_TITLES = frozenset(
    [
        "the",
        "a",
        "an",
        "old",
        "young",
        "big",
        "little",
        "captain",
        "sergeant",
        "brother",
        "sister",
        "father",
        "mother",
        "aunt",
        "uncle",
        "master",
        "mistress",
        "lord",
        "lady",
        "ser",
        "sir",
        "dame",
        "saint",
        "warden",
        "elder",
        "priest",
        "doctor",
        "widow",
    ]
)


def _first_name(name: str) -> str:
    """The one word people use for "Captain Mara Venn" ("Mara"), or empty when the name has no spare word."""
    words = [w for w in name.split() if w.lower() not in _TITLES]
    return words[0] if len(words) > 1 and len(words[0]) > 2 and words[0][0].isupper() else ""


def _named(text: str, name: str, first: str) -> bool:
    """The text has the full name, or the first name with its capital ("Reed", not "a reed")."""
    return _contains(text, name) or bool(first and re.search(rf"(?<!\w){re.escape(first)}(?!\w)", text))


def _short(name: str) -> str:
    """A name as people say it: "The Tallyhouse of Brannock" is also "Tallyhouse of Brannock"."""
    return name[4:] if name.lower().startswith("the ") else name


def _row_name(line: str) -> str:
    """The first cell of a Markdown table's row, without its bold marks; empty for any other line."""
    return line.split("|")[1].strip(" *") if line.startswith("|") else ""


def _line_name(line: str) -> str:
    """The bold name that a list's line starts with ("- **Riftborn** have", "- **Riftborn:** You")."""
    found = re.match(r"- \*\*([^*]+?):?\*\*", line)
    return found.group(1) if found else ""


class LoreIndex:
    """The in-memory FTS5 index over public lore, rebuilt from `world/` once per process."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.digests, self.sections = _sections(world)
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE VIRTUAL TABLE lore USING fts5(kind UNINDEXED, ref UNINDEXED, heading, body, tags, "
            "tokenize = 'unicode61')"
        )
        tags = {e.id: " ".join(e.tags) for e in world.lore}
        self.conn.executemany(
            "INSERT INTO lore (kind, ref, heading, body, tags) VALUES (?, ?, ?, ?, ?)",
            [(_STATIC, str(n), s.heading, s.body, tags[s.entry]) for n, s in enumerate(self.sections)],
        )
        self.names = self._canon_names()

    def _canon_names(self) -> tuple[str, ...]:
        """Names the canon data gives: places, regions, factions, gods and peoples."""
        data = self.world.data
        if data is None:
            return ()
        found = [p.name for p in data.regions.places] + [r.name for r in data.regions.regions]
        found += [f.name for f in data.factions] + [g.name for g in data.gods]
        found += [p.name for p in data.peoples]
        return tuple(found)

    def known_names(self, state: GameState) -> list[str]:
        """Every name the game knows now: canon's, and the people and places met in play."""
        names = [*self.names, *(n.name for n in state.npcs), *(p.name for p in state.locations)]
        out: list[str] = []
        for name in names:
            for form in {name, _short(name)}:
                if form and form not in out:
                    out.append(form)
        return out

    @staticmethod
    def first_names(state: GameState) -> dict[str, str]:
        """Each known person's first name by id, or empty when two people share it."""
        firsts = {n.id: _first_name(n.name) for n in state.npcs}
        every = [w.lower() for n in state.npcs for w in n.name.split()]
        return {i: first if every.count(first.lower()) == 1 else "" for i, first in firsts.items()}

    def where(self, state: GameState) -> list[str]:
        """The character's place and region names."""
        data = self.world.data
        out = []
        if data is not None:
            out += [p.name for p in data.regions.places if p.id == state.place]
            out += [r.name for r in data.regions.regions if r.id == state.region]
        out += [p.name for p in state.locations if p.id == state.place]
        return [_short(n) for n in out]

    def terms(self, state: GameState, player_input: str, last_scene: str) -> list[str]:
        """The query's terms: where the character is, known names in play, and open hooks' words."""
        said = f"{player_input}\n{last_scene}"
        terms = self.where(state)
        terms += [n for n in self.known_names(state) if _contains(said, n)]
        firsts = self.first_names(state)
        terms += [n.name for n in state.npcs if _named(said, n.name, firsts[n.id])]
        for hook in state.hooks:
            if not hook.resolved:
                terms += [w for w in _HOOK_WORD.findall(hook.description) if w.lower() not in _STOP]
        out: list[str] = []
        for term in terms:
            if term.lower() not in (t.lower() for t in out):
                out.append(term)
        return out

    def places_now(self, state: GameState, said: str) -> set[str]:
        """The places worth a row this turn: where the character is, each one that `said`, an open hook or the
        written story at hand names, and the first `PLACES_NEAR` of this region and of any region named."""
        data = self.world.data
        if data is None:
            return set()
        texts = [said, *(h.description for h in state.hooks if not h.resolved)]
        held = state.story or state.story_near
        if held is not None and (arc := data.arc_of(held.id)) is not None:
            texts.append(arc.model_dump_json())
        text = "\n".join(texts)
        places = data.regions.places
        now = {p.name for p in places if p.id == state.place or _contains(text, _short(p.name))}
        for region in data.regions.regions:
            if region.id == state.region or _contains(text, _short(region.name)):
                now.update([p.name for p in places if p.region == region.id][:PLACES_NEAR])
        return now

    def _only_places(self, body: str, now: set[str]) -> str:
        """The section without the table rows of places that are not in `now`."""
        data = self.world.data
        every = {p.name for p in data.regions.places} if data is not None else set()
        lines = body.split("\n")
        kept = [ln for ln in lines if (name := _row_name(ln)) not in every or name in now]
        return "\n".join([*kept, "", _MORE_PLACES]) if len(kept) < len(lines) else body

    def peoples_now(self, state: GameState, said: str) -> set[str]:
        """The peoples worth a line this turn: the character's own, and each `said` or an open hook names."""
        data = self.world.data
        text = "\n".join([said, *(h.description for h in state.hooks if not h.resolved)])
        peoples = data.peoples if data is not None else ()
        return {
            p.name
            for p in peoples
            if p.id == state.people or _contains(text, p.name) or _contains(text, p.name.removesuffix("s"))
        }

    def _only_peoples(self, body: str, now: set[str]) -> str:
        """The section without the lines of peoples that are not in `now`."""
        data = self.world.data
        every = {p.name for p in data.peoples} if data is not None else set()
        lines = body.split("\n")
        kept = [ln for ln in lines if (name := _line_name(ln)) not in every or name in now]
        return "\n".join([*kept, "", _MORE_PEOPLES]) if len(kept) < len(lines) else body

    def _dynamic_rows(
        self, state: GameState, summaries: list[Summary], skip: str
    ) -> list[tuple[str, str, str, str, str]]:
        scenes = [s.text for s in summaries]
        firsts = self.first_names(state)
        rows = []
        for npc in state.npcs:
            told = [t for t in scenes if _named(t, npc.name, firsts[npc.id])]
            head = f"{npc.name}, {npc.role}, Tier {npc.tier}, {npc.disposition} (met turn {npc.turn})."
            head += fate_words(npc)
            # The cap drops the first detail first. Keep the latest trust change ahead of
            # incidental mentions in priority, with dates so past deeds stay in the past.
            deeds = [f"Remembers: turn {d.turn}, {d.text}" for d in npc.deeds[-3:]]
            told = deeds[:-1] + told + deeds[-1:]
            rows.append(("person", npc.id, npc.name, "\n".join([head, *told]), "person dossier"))
        for place in state.locations:
            told = [t for t in scenes if _contains(t, place.name)]
            head = f"{place.name}, {place.region_name}: {place.description}"
            rows.append(("place", place.id, place.name, "\n".join([head, *told]), "place dossier"))
        for chapter in summaries:
            if chapter.level == "chapter" and chapter.text not in skip:
                heading = f"Chapter, turns {chapter.span_start} to {chapter.span_end}"
                rows.append(("chapter", heading, heading, chapter.text, "chapter story"))
        for secret_id in state.released:
            entry = self.world.by_id(secret_id)
            if entry.visibility == "secret" and entry.type != "sealed-lore":  # Sealed never (NAR-02).
                rows.append(("secret", entry.id, entry.id, entry.body, " ".join(entry.tags)))
        return rows

    def retrieve(
        self,
        state: GameState,
        summaries: list[Summary],
        player_input: str,
        last_scene: str = "",
        *,
        skip: str = "",
        cap: int = LORE_CAP,
    ) -> str:
        """The lore layer: every core digest, then matches by `bm25` rank while they fit under `cap`.

        `skip` is text already sent this turn (the Story so far): a chapter found in it is not sent twice.
        """
        digests, found = self.retrieve_parts(state, summaries, player_input, last_scene, skip=skip, cap=cap)
        return "\n\n".join([*digests, *found])

    def retrieve_parts(
        self,
        state: GameState,
        summaries: list[Summary],
        player_input: str,
        last_scene: str = "",
        *,
        skip: str = "",
        cap: int = LORE_CAP,
        fresh: Sequence[str] = (),
    ) -> tuple[list[str], list[str]]:
        """`retrieve` in two parts: the core digests, then the matches, best rank first (S3 trims the end).

        `fresh` are secrets released in the open scene: they come first, matched or not (D-094).
        A summary is printed once: a dossier leaves out what `skip`, a chapter found or a better match has
        (D-260)."""
        self.conn.execute("DELETE FROM lore WHERE kind != ?", (_STATIC,))
        self.conn.executemany(
            "INSERT INTO lore (kind, ref, heading, body, tags) VALUES (?, ?, ?, ?, ?)",
            self._dynamic_rows(state, summaries, skip),
        )
        digests = list(self.digests)
        used = sum(estimate(p) + 1 for p in digests)
        found: list[str] = []
        pinned = [i for i in fresh if i in state.released and self.world.by_id(i).type != "sealed-lore"]
        rows = [("secret", i, i, self.world.by_id(i).body) for i in pinned]
        terms = self.terms(state, player_input, last_scene)
        rows += [r for r in self._search(terms) if not (r[0] == "secret" and r[1] in pinned)]
        now = self.places_now(state, f"{player_input}\n{last_scene}")
        peoples = self.peoples_now(state, f"{player_input}\n{last_scene}")
        texts = {s.text for s in summaries}
        told = {t for t in texts if t in skip} | {body for kind, _, _, body in rows if kind == "chapter"}
        for kind, ref, heading, body in rows:
            if kind == _STATIC:
                body = self._only_peoples(self._only_places(body, now), peoples)
            if kind in ("person", "place"):  # The search read all of it; what is told already stays out.
                body = "\n".join(ln for ln in body.split("\n") if ln not in told)
            text = self._render(kind, ref, heading, body)
            cost = estimate(text) + 1
            if kind in ("person", "place"):  # Too long: who they are and the newest scenes, not nothing.
                lines = body.split("\n")
                while used + cost > cap and len(lines) > 1:
                    del lines[1]
                    text = self._render(kind, ref, heading, "\n".join(lines))
                    cost = estimate(text) + 1
            if used + cost > cap:
                continue
            found.append(text)
            used += cost
            told |= texts.intersection(text.split("\n"))
        return digests, found

    def _search(self, terms: Iterable[str]) -> list[tuple[str, str, str, str]]:
        query = " OR ".join(_quote(t) for t in terms)
        if not query:
            return []
        rows = self.conn.execute(
            "SELECT kind, ref, heading, body FROM lore WHERE lore MATCH ? ORDER BY bm25(lore)", (query,)
        ).fetchall()
        return [(str(r[0]), str(r[1]), str(r[2]), str(r[3])) for r in rows]

    def _render(self, kind: str, ref: str, heading: str, body: str) -> str:
        if kind == _STATIC:
            entry = self.sections[int(ref)].entry
            return f"## {heading} ({entry})\n{body}"
        if kind in ("person", "place"):
            return f"Dossier: {body}"
        if kind == "chapter":
            return f"{heading}: {body}"
        return f"Released secret:\n{body}"


_INDEXES: dict[int, tuple[World, LoreIndex]] = {}


def index_for(world: World) -> LoreIndex:
    """The process's index for this world, built on first use (D-086: rebuilt per process)."""
    held = _INDEXES.get(id(world))
    if held is None or held[0] is not world:
        held = (world, LoreIndex(world))
        _INDEXES[id(world)] = held
    return held[1]
