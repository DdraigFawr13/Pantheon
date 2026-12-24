"""The Chronicle page: the novel first, a chapter at a time, and the turn record folded below (D-162, D-174).

It only lays out what `novel.build` and `chronicle.build` read from the save (GAME-03). The page's one script
turns chapters and keeps the reader's place on that device; without it every chapter shows, in order.
Published by the `/chronicle` skill.
"""

from __future__ import annotations

import html
import re

from pantheon.ui.chronicle import Chronicle, Entry, _paragraphs
from pantheon.ui.novel import SCENE_BREAK, Novel

_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_ITALIC = re.compile(r"\*(.+?)\*", re.DOTALL)

_STYLE = """
:root {
  --bg: #e8e4ec; --page: #f8f6fa; --ink: #211b27; --muted: #6a6072; --line: #d6cfdc;
  --brass: #8a5a12; --brass-soft: #f3e7d2; --glow: rgb(214 160 70 / .22);
  --display: "Alegreya SC", "Palatino Linotype", Georgia, serif;
  --prose: "Spectral", Georgia, "Times New Roman", serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #16111a; --page: #211a26; --ink: #efe6dc; --muted: #ab9db0; --line: #3b2f42;
  --brass: #e3b562; --brass-soft: #34281b; --glow: rgb(227 181 98 / .13); color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #16111a; --page: #211a26; --ink: #efe6dc; --muted: #ab9db0; --line: #3b2f42;
  --brass: #e3b562; --brass-soft: #34281b; --glow: rgb(227 181 98 / .13); color-scheme: dark }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { background: radial-gradient(120% 60% at 50% 0%, var(--glow), transparent 70%) fixed, var(--bg);
  color: var(--ink); font: 17px/1.6 var(--prose); margin: 0; overflow-wrap: anywhere; }
.wrap { max-width: 680px; margin: 0 auto; padding: calc(24px + env(safe-area-inset-top, 0px))
  max(16px, env(safe-area-inset-right, 0px)) 64px max(16px, env(safe-area-inset-left, 0px)); }
h1, h2 { font: 700 1.15rem/1.2 var(--display); letter-spacing: .03em; margin: 0; }
h2 { color: var(--brass); }
h2 small { font: .8rem var(--mono); color: var(--muted); letter-spacing: 0; }
p { margin: 0 0 1em; }
header { text-align: center; border-bottom: 1px solid var(--line); padding-bottom: 14px; }
h1 { font-size: 2rem; line-height: 1.1; margin-bottom: 6px; }
header p { color: var(--muted); margin: 0; font-size: 1rem; }
header select { margin-top: 14px; }
select, .turnpage button { min-width: 44px; min-height: 44px; padding: 0 14px; cursor: pointer;
  font: 600 1rem var(--prose); color: var(--brass); background: var(--page); border: 1px solid var(--line);
  border-radius: 8px; }
select:focus-visible, button:focus-visible, summary:focus-visible { outline: 2px solid var(--brass);
  outline-offset: 2px; }
.chapter { font-size: 1.12rem; line-height: 1.65; max-width: 65ch; margin: 0 auto; }
.chapter h2 { font-size: 1.6rem; margin: 28px 0 0; outline: none; }
.chapter .date { color: var(--muted); font-style: italic; font-size: 1rem; margin-bottom: 1.2em; }
.chapter .date + p::first-letter { font: 700 3.1em/.8 var(--display); color: var(--brass); float: left;
  margin: .08em .1em 0 0; }
.untold { margin-top: 28px; }
.gap { text-align: center; color: var(--brass); }
.turnpage { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-top: 28px; }
.turnpage .end { color: var(--muted); font-style: italic; font-size: 1rem; }
#record { margin-top: 44px; border-top: 1px solid var(--line); padding-top: 18px; }
#record > p { color: var(--muted); font-size: 1rem; margin-top: 4px; }
details { border: 1px solid var(--line); border-radius: 8px; background: var(--page); margin-top: 8px; }
summary { min-height: 48px; display: flex; align-items: center; gap: 10px; padding: 0 14px; cursor: pointer;
  font: 700 1.05rem var(--display); letter-spacing: .03em; }
summary::before { content: "▸"; color: var(--brass); }
details[open] summary::before { content: "▾"; }
summary span { margin-left: auto; font: .95rem var(--prose); color: var(--muted); letter-spacing: 0; }
.in { padding: 0 14px 14px; }
.in section { padding-bottom: 14px; }
.in section + section { border-top: 1px dashed var(--line); padding-top: 14px; }
.in h2 { font-size: 1.05rem; margin-bottom: 6px; }
.said { font-style: italic; color: var(--muted); border-left: 3px solid var(--brass); padding-left: 12px; }
.notice { font: 600 .8rem/1.5 var(--mono); color: var(--brass); background: var(--brass-soft);
  border-radius: 8px; padding: 6px 10px; }
ul { list-style: none; padding: 0; margin: 0; font: .85rem/1.7 var(--mono); color: var(--muted); }
.ledger li { padding-left: 1.2em; text-indent: -1.2em; }
.threads li::before { content: "◆ "; color: var(--brass); }
.threads .done { text-decoration: line-through; opacity: .6; }
table { border-collapse: collapse; width: 100%; font: .85rem/1.7 var(--mono); }
th { text-align: left; color: var(--brass); font-weight: 600; padding-right: 12px; white-space: nowrap; }
td { color: var(--muted); }
pre { font: .8rem/1.45 var(--mono); overflow-x: auto; overflow-wrap: normal; margin: 0; }
footer { font: .8rem var(--mono); color: var(--muted); text-align: center; margin-top: 40px; }
"""

_SCRIPT = """{
  const chapters = [...document.querySelectorAll(".chapter")], pick = document.getElementById("chapter-pick");
  const KEY = "pantheon-novel-" + document.body.dataset.run;
  const keep = (place) => { try { localStorage.setItem(KEY, JSON.stringify(place)); } catch {} };
  const kept = () => { try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; } };
  const paragraphs = () => [...chapters[now - 1].querySelectorAll("p")];
  let now = 1, ready = false, timer;
  function show(n) {
    now = n; pick.value = String(n);
    chapters.forEach((chapter, i) => { chapter.hidden = i !== n - 1; });
  }
  function go(n) {
    show(n); keep({ c: n, p: 0 });
    const heading = chapters[n - 1].querySelector("h2");
    heading.focus({ preventScroll: true }); heading.scrollIntoView();
  }
  // A link to #turns opens that part of the record; it never moves the kept place by itself.
  function openRecord() {
    const fold = document.getElementById(location.hash.slice(1));
    if (!fold || !fold.matches("details")) return false;
    fold.open = true; fold.scrollIntoView();
    return true;
  }
  addEventListener("hashchange", openRecord);
  if (chapters.length) {
    document.addEventListener("click", (ev) => {
      const button = ev.target.closest("[data-go]");
      if (button) go(Number(button.dataset.go));
    });
    pick.addEventListener("change", () => go(Number(pick.value)));
    addEventListener("scroll", () => {
      clearTimeout(timer);
      timer = setTimeout(() => { // The first paragraph still in view; past the story's end, nothing changes.
        const p = paragraphs().findIndex((x) => x.getBoundingClientRect().bottom > 0);
        if (ready && p >= 0) keep({ c: now, p });
      }, 200);
    }, { passive: true });
    const place = kept();
    show(place && chapters[place.c - 1] ? place.c : 1);
    if (!openRecord() && place && place.p > 1) paragraphs()[place.p]?.scrollIntoView();
    setTimeout(() => { ready = true; }, 400);
  } else openRecord();
}"""


def _rich(paragraph: str) -> str:
    """The narrator's own bold and italic, and nothing else, as HTML."""
    text = html.escape(paragraph, quote=False)
    text = _ITALIC.sub(r"<em>\1</em>", _BOLD.sub(r"<strong>\1</strong>", text))
    return text.replace("\n", "<br>")


def _chapters(novel: Novel) -> str:
    out = []
    last = len(novel.chapters)
    for n, chapter in enumerate(novel.chapters, start=1):
        told = "\n".join(
            '<p class="gap">✦</p>' if p == SCENE_BREAK else f"<p>{_rich(p)}</p>" for p in chapter.paragraphs
        )
        back = (
            f'<button type="button" data-go="{n - 1}">Chapter {n - 1}</button>' if n > 1 else "<span></span>"
        )
        on = (
            f'<button type="button" data-go="{n + 1}">Chapter {n + 1}</button>'
            if n < last
            else '<span class="end">The story so far ends here.</span>'
        )
        out.append(
            f'<article class="chapter" id="chapter-{n}">\n<h2 tabindex="-1">Chapter {n}</h2>\n'
            f'<p class="date">{html.escape(chapter.date)}</p>\n{told}\n'
            f'<div class="turnpage">{back}{on}</div>\n</article>'
        )
    return "\n".join(out) or '<p class="untold">Nothing to tell yet.</p>'


def _ledger(lines: list[str]) -> str:
    items = "".join(f"<li>▸ {html.escape(line)}</li>" for line in lines)
    return f'<ul class="ledger">{items}</ul>' if items else ""


def _turn(entry: Entry) -> str:
    # A bracketed input is the game's direction to the narrator, not the player's words.
    said = (
        ""
        if entry.player_input.startswith("[")
        else f'<p class="said">{html.escape(entry.player_input)}</p>\n'
    )
    mark = " <small>fallback</small>" if entry.is_fallback else ""
    mark += " <small>taken back</small>" if entry.taken_back else ""
    return (
        f'<section id="t{entry.turn}"><h2>Turn {entry.turn}{mark}</h2>\n{said}'
        f"{_paragraphs(entry.narration)}\n{_ledger(entry.ledger)}</section>"
    )


def _fold(name: str, title: str, note: str, body: str) -> str:
    head = f"<summary>{title}<span>{note}</span></summary>"
    return f'<details id="{name}">{head}<div class="in">{body}</div></details>'


def _record(chronicle: Chronicle) -> str:
    e = html.escape
    turns = "\n".join(map(_turn, chronicle.entries))
    if chronicle.prologue:
        turns = f"<section><h2>Before the first turn</h2>{_ledger(chronicle.prologue)}</section>\n{turns}"
    threads = "".join(f"<li>{e(t)}</li>" for t in chronicle.open_threads) or "<li>None open.</li>"
    threads += "".join(f'<li class="done">{e(t)}</li>' for t in chronicle.settled_threads)
    tally = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in chronicle.tally)
    count = len(chronicle.entries)
    folds = [
        _fold("turns", "Every turn", f"{count} turn{'' if count == 1 else 's'}", turns),
        _fold(
            "threads", "Threads", f"{len(chronicle.open_threads)} open", f'<ul class="threads">{threads}</ul>'
        ),
        _fold("tally", "The tally", "", f"<table>{tally}</table>"),
        _fold("sheet", "The Ledger now", "", f"<pre>{e(chronicle.sheet)}</pre>"),
    ]
    return "\n".join(folds)


def render_html(chronicle: Chronicle, novel: Novel) -> str:
    """A reading page in the Pantheon Table's style: the story, then what the engine kept."""
    name = html.escape(chronicle.name)
    dates = novel.first_date + ("" if novel.last_date == novel.first_date else f" to {novel.last_date}")
    total = len(novel.chapters)
    options = "".join(f'<option value="{n}">Chapter {n} of {total}</option>' for n in range(1, total + 1))
    picker = f'<select id="chapter-pick" aria-label="Go to a chapter">{options}</select>' if total else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{name} Chronicle</title>
<meta name="description" content="The story so far of {name}, read from the Pantheon save.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Alegreya+SC:wght@500;700&family=Spectral:ital,wght@0,400;0,600;1,400&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{_STYLE}</style>
</head>
<body data-run="{html.escape(chronicle.timeline)}">
<div class="wrap">
<header>
<h1>{name}</h1>
<p>{html.escape(dates)}</p>
{picker}
</header>
<main>
{_chapters(novel)}
</main>
<section id="record" aria-label="The record">
<h2>The record</h2>
<p>What the engine kept: every turn with its Ledger lines, and where {name} stands now.</p>
{_record(chronicle)}
</section>
<footer>Timeline {html.escape(chronicle.timeline)}</footer>
</div>
<script>{_SCRIPT}</script>
</body>
</html>
"""
