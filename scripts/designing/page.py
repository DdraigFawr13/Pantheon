"""What is made from a design file: the owner's form, the spec, and the card a fresh reader is tested on."""

from __future__ import annotations

import html
import re
import time
from typing import Any

from designing.draft import Skill, skills

MAY_MOVE = "The build may still change the numbers, not the rules."
CELL = (
    'style="text-align:left;vertical-align:top;padding:6px 8px 6px 0;overflow-wrap:normal;word-break:normal;'
    'border-bottom:1px solid var(--line)"'
)
BLOCK = (
    "<b>1 hit</b> is the HP a foe loses to one good plain attack. <b>Block</b> means you use your turn to "
    "stop attacks. A <b>path</b> is a rule that works while you carry it into a fight; you carry two at most."
)


def _table(rows: list[list[str]], head: bool = True) -> str:
    def row(cells: list[str], tag: str) -> str:
        return (
            "<tr>"
            + "".join(f"<{tag} {CELL}>{html.escape(str(c), quote=False)}</{tag}>" for c in cells)
            + "</tr>"
        )

    body = "".join(row(r, "th" if head and i == 0 else "td") for i, r in enumerate(rows))
    return f'<table style="width:100%;border-collapse:collapse">{body}</table>'


def _info(*parts: str) -> dict[str, Any]:
    return {"type": "info", "html": "".join(parts)}


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]


def _title(affinity: str) -> str:
    return {"tide": "Water"}.get(affinity, affinity.capitalize())


def _keep(s: Skill, design: dict[str, Any], today: dict[str, str]) -> dict[str, Any]:
    where = {
        "path": f"{s.path}. {s.tag}",
        "outside": f"Outside fights. {s.tag}",
        "joined": f"{design['name']} + {_title(s.joins)}. {s.tag}",
    }.get(s.group, s.tag)
    if s.affinity:
        where = f"{_title(s.affinity)}. {where}"
    said = [
        s.text,
        f"Clever use: {s.clever}" if s.clever else "",
        f"Today: {today[s.replaces]}" if s.replaces else "",
    ]
    return {
        "type": "keep",
        "id": _slug(s.name),
        "name": s.name,
        "tag": where,
        "desc": " ".join(x for x in said if x),
    }


def _reply(row: dict[str, str]) -> dict[str, Any]:
    return {"type": "reply", "id": row["id"], "title": row["title"], "body": row["body"], "take": row["take"]}


def _path_reply(n: int, path: dict[str, Any]) -> dict[str, Any]:
    names = ", ".join(s["name"] for s in path["skills"])
    body = f"{' '.join(path['rule'].split())} Its skills: {names}."
    return {
        "type": "reply",
        "id": f"path-{n}",
        "title": f"Path {n}: {path['name']}",
        "body": body,
        "take": path["choice"],
    }


def _question(row: dict[str, Any]) -> dict[str, Any]:
    opts: list[Any] = list(row["opts"])
    if "rec" in row:
        opts[row["rec"]] = {"t": opts[row["rec"]], "rec": 1}
    return {
        "type": row.get("type", "single"),
        "id": row["id"],
        "q": row["q"],
        "why": row["why"],
        "opts": opts,
    }


def form(design: dict[str, Any], today: dict[str, str], now: int | None = None) -> dict[str, Any]:
    """The round for the form inbox, of the type `review`. `today` says what each old skill does now."""
    name, new = design["name"], list(skills(design))
    replies = [_path_reply(n, p) for n, p in enumerate(design.get("paths") or [], 1)]
    if design.get("meet"):
        both = {
            "id": "path-both",
            "title": "With both paths",
            "body": design["meet"],
            "take": design["meet_take"],
        }
        replies.append(_reply(both))
    replies += [_reply(r) for r in design.get("replies") or []]
    order = []
    if tests := design.get("tests"):
        said = f"<p><b>How the paths did in test fights.</b> {html.escape(tests['how'], quote=False)}</p>"
        order.append(
            said + _table(tests["rows"]) + f"<p>{html.escape(tests['so'], quote=False)} {MAY_MOVE}</p>"
        )
    if design.get("mixes"):
        rows = [["With", "You are a"]] + [[_title(a), n] for a, n in design["mixes"].items()]
        order.append(f"<p><b>Names for mixes with {name}</b></p>" + _table(rows))
    apart = design.get("apart")
    close = _table([["What was close", f"How {name} stays apart"], *apart]) if apart else ""
    sections: list[dict[str, Any]] = [
        {
            "id": "verdict",
            "title": f"What {name} is",
            "items": [_info(f"<p><b>{name} at heart.</b> {design['heart']}</p><p>{BLOCK}</p>", close)],
        },
        {"id": "keep", "title": "The skills", "items": [_keep(s, design, today) for s in new]},
        {
            "id": "findings",
            "title": "The two paths, and what I chose" if design.get("paths") else "What I chose",
            "items": replies,
        },
    ]
    if order:
        sections.append({"id": "order", "title": "Test fights and names", "items": [_info(*order)]})
    if design.get("questions"):
        title = "Your choices" if len(design["questions"]) > 1 else "One choice for you"
        sections.append({"id": "next", "title": title, "items": [_question(q) for q in design["questions"]]})
    missed = {"type": "text", "id": "missed", "q": "What did I miss?"}
    sections.append({"id": "missed", "title": "What did I miss?", "notes": False, "items": [missed]})
    intro = [
        design["intro"],
        "In the list of skills, tap Cut only on what you don't want. Any you leave blank stays in.",
        'Nothing is in the game yet. When you are done, say "review done".',
    ]
    config = {
        "type": "review",
        "round": design["round"],
        "heading": f"{name}: its skills" + (" and two paths" if design.get("paths") else ""),
        "intro": intro,
    }
    return {
        "config": {**config, "sections": sections},
        "status": "open",
        "at": now or int(time.time() * 1000),
    }


def _rows(new: list[Skill], joined: bool = False) -> str:
    first = "With | " if joined else ""
    out = [f"| {first}Skill | Rarity | Form | Cost | Wait or limit | What the player reads | A clever use |"]
    out.append("|---" * (8 if joined else 7) + "|")
    for s in new:
        cost = "" if s.cost is None else f"{s.cost} {s.pool}"
        more = ", ".join(x for x in (f"wait {s.wait}" if s.wait else "", s.limit, s.get) if x)
        was = f" Replaces `{s.replaces}`." if s.replaces else ""
        lead = f"{_title(s.joins)} | " if joined else ""
        out.append(
            f"| {lead}{s.name} | {s.rarity} | {s.form} | {cost} | {more} | {s.text}{was} | {s.clever} |"
        )
    return "\n".join(out)


def spec(design: dict[str, Any]) -> str:
    """The spec a build session reads. The design file stays its source: change that and write this again."""
    new = list(skills(design))
    of = {g: [s for s in new if s.group == g] for g in ("fight", "outside", "joined", "epic")}
    out = [
        f"# {design['name']}: skills and paths ({design['slice']})",
        f"- **Status:** {design.get('status', 'Proposed')}. Round `{design['round']}` on the form inbox.\n"
        f"- **Made from** `docs/specs/designs/{design['id']}.yaml` "
        "by `scripts/skill_design.py write`; edit that file, not this one.",
        f"## What {design['name']} is\n\n{design['heart']}\n\n"
        + "\n".join(f"- **{close}:** {how}" for close, how in design.get("apart") or []),
    ]
    for n, p in enumerate(design.get("paths") or [], 1):
        rows = _rows([s for s in new if s.path == p["name"]])
        out.append(
            f"## Path {n}: {p['name']} (`{p['id']}`)\n\n{' '.join(p['rule'].split())}\n\n{rows}\n\n"
            f"**Exactly.** {' '.join(p['exact'].split())}\n\n**The choice each turn.** {p['choice']}"
        )
    if design.get("meet"):
        out.append(f"## With both paths\n\n{design['meet']}")
    titles = {
        "fight": "Other skills for fights",
        "outside": "Skills outside fights",
        "joined": "Joined skills",
        "epic": "Epic",
    }
    out += [f"## {t}\n\n{_rows(of[g], g == 'joined')}" for g, t in titles.items() if of[g]]
    if tests := design.get("tests"):
        head, *rest = [[str(c) for c in r] for r in tests["rows"]]
        lines = [" | ".join(head), "|".join(["---"] * len(head)), *(" | ".join(r) for r in rest)]
        table = "\n".join(f"| {line} |" if "---" not in line else f"|{line}|" for line in lines)
        out.append(f"## Test fights\n\n{tests['how']}\n\n{table}\n\n{tests['so']}")
    if design.get("replies"):
        chosen = "\n".join(f"- **{r['title']}:** {r['body']} {r['take']}" for r in design["replies"])
        out.append(f"## What was chosen\n\n{chosen}")
    notes = [f"- {s.name}, exactly: {s.exact}" for s in new if s.exact]
    notes += [f"- {n}" for n in design.get("build") or []]
    if design.get("mixes"):
        notes.append(
            "- Mix names: " + "; ".join(f"{_title(a)} {n}" for a, n in design["mixes"].items()) + "."
        )
    if notes:
        out.append("## For the build\n\n" + "\n".join(notes))
    return "\n\n".join(out) + "\n"


def reader(design: dict[str, Any]) -> str:
    """The skills' text alone, for a fresh reader who has never played."""
    out = [re.sub(r"<[^>]+>", "", BLOCK)]
    out += [f"PATH {p['name']}: {' '.join(p['rule'].split())}" for p in design.get("paths") or []]
    out += [f"WITH BOTH PATHS: {design['meet']}"] if design.get("meet") else []
    out += [f"{s.name} ({s.tag}{', path ' + s.path if s.path else ''}): {s.text}" for s in skills(design)]
    return "\n\n".join(out) + "\n"
