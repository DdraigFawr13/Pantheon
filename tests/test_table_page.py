"""The Table page's feed after the owner's fight playtest (D-080 (5), (17); D-082)."""

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pantheon.engine.state import VIOLENCE_LEVELS, Creature
from pantheon.storage.db import Database, TurnRecord
from pantheon.ui.cli import own_lines
from pantheon.ui.cli.rolls import affinity_words
from pantheon.ui.cli.session import Session, creature_entry
from pantheon.ui.cli.words import STAT_WORDS, skill_words
from pantheon.world.loader import World
from tests.conftest import WORLD
from tests.test_session import FIGHT_SUGGEST, Game, _start_a_fight, played_once


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _groups(world: World, state: Any) -> list[dict[str, Any]]:
    return Session.choice_groups(SimpleNamespace(world=world), state)  # type: ignore[arg-type]


def test_d211_each_fight_move_shows_what_it_does_now(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    attack, guard, shout = json.loads(page.read_text(encoding="utf-8"))["options"]
    rows = dict(attack["about"]["rolls"]["rows"])
    assert "Ash Hound loses " in rows["Triumph"] and rows["Failure"].startswith("No foe loses HP.")
    assert guard["about"]["rolls"]["rows"][0] == ["Triumph or Success", "You take no damage"]
    assert "rule" not in attack and "about" not in shout and shout["rule"] == ""  # Not a fight move.


def test_eng12_the_page_gets_each_foes_hp_its_attack_and_the_damage_of_a_choice(
    game: Game, tmp_path: Path
) -> None:
    """D-222: the bar, the HP you would lose, and the damage beside the odds; the page draws them."""
    _start_a_fight(game, tmp_path)
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    shown = json.loads(page.read_text(encoding="utf-8"))
    for foe in shown["fight"]["foes"]:
        assert foe["hp"] == foe["max_hp"] > 0 and foe["lost"] == 0 and "hits_left" not in foe
        assert foe["blow"] > 0 or "strike" not in foe["intent"]
    attack = shown["options"][0]
    found = re.search(r" · (\d+) damage$", attack["odds"])
    assert found and f"= {found[1]}. A Triumph does" in attack["detail"]
    html = (Path(__file__).parents[1] / "docs" / "play" / "pantheon-table.html").read_text(encoding="utf-8")
    for used in ("foe.hp", "foe.max_hp", "foe.lost", "foe.blow", "foe.down"):
        assert used in html
    assert "foe.hits_left" not in html


def test_eng12_a_beaten_foe_stays_on_the_page_for_its_last_turn_only(game: Game, tmp_path: Path) -> None:
    """D-222, the approved page: an empty bar and what it lost, then it is gone."""
    game.aftermath()
    assert game("begin", "I step out")[0] == 0 and game.narrate("Two shapes on the bank.")[0] == 0
    foes = [{"name": n, "tier": 1, "threat": "minion", "person": True} for n in ("Rift Rat", "Bank Rat")]
    tool = tmp_path / "tool.json"
    tool.write_text(json.dumps({"foes": foes, "reason": "they lunge"}), encoding="utf-8")
    assert "Rejected" not in game("tool", "start_fight", "--file", str(tool))[1]
    assert game("tool", "suggest_actions", FIGHT_SUGGEST)[0] == 0 and game("commit")[0] == 0
    hit = {"foe": "f2", "name": "Bank Rat", "hits": 1, "damage": 35, "left": 0}
    rows = []
    for events in ([("foe_hit", hit)], []):
        with Database.open(game.db) as db:
            tid = db.latest_timeline() or ""
            state, turn = db.load_state(tid), db.last_turn(tid) + (not events)
            record = TurnRecord(turn, "I wait", "Water runs.")
            if events:
                db.commit_events(tid, turn, events, db.rng_state(tid))
            else:
                db.commit_turn(tid, record, events, db.rng_state(tid), state)
        assert game("screen", str(tmp_path / "s.json"))[0] == 0
        rows.append(json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))["fight"]["foes"])
    assert [(f["name"], f["hp"], f["lost"], f.get("down")) for f in rows[0]] == [
        ("Rift Rat", 35, 0, None),
        ("Bank Rat", 0, 35, "Out of the fight"),
    ]
    assert [f["name"] for f in rows[1]] == ["Rift Rat"]


def test_d080_free_points_ask_for_every_point_with_what_each_stat_does(world: World, game: Game) -> None:
    game.create()
    state, _ = game.state()
    state.free_points = 2
    point = next(g for g in _groups(world, state) if g["kind"] == "point")
    assert point["count"] == 2 and point["title"] == "Place your free points (2)"
    assert [o["blurb"] for o in point["options"]] == [STAT_WORDS[o["id"]] for o in point["options"]]
    assert "2 max HP" in STAT_WORDS["vigor"]


def test_d080_skill_picks_describe_each_spell(
    world: World, game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    game.create()
    state, _ = game.state()
    state.skill_offers = [["spark_bolt", "mending_tide"]]
    skill = next(g for g in _groups(world, state) if g["kind"] == "skill")
    bolt, mend = skill["options"]
    assert bolt["detail"] == "Common · Bolt · Storm" and mend["detail"] == "Common · Mend · Water"
    # D-102: Static Dart has the Shock signature, which replaces Storm's old "held" hit rule.
    assert bolt["about"]["does"][1] == "The foe is [[held|Held]] this turn."
    facts = dict(mend["about"]["facts"])
    assert facts["Cost"] == "10 [[mana|mana]]" and facts["Wait"].startswith("2 turns.")
    assert facts["Also"].startswith("Outside a fight, once a day.")
    state.skill_offers = [["turn_the_tide"]]
    monkeypatch.setattr(own_lines, "known", lambda data, skill: False)  # No card yet: its old line stays.
    (option,) = next(g for g in _groups(world, state) if g["kind"] == "skill")["options"]
    assert option["blurb"] == skill_words(state, world.data, "turn_the_tide")  # type: ignore[arg-type]
    assert "about" not in option
    assert skill_words(state, world.data, "no_such_skill") == ""  # type: ignore[arg-type]


def test_d080_the_talent_is_asked_before_class(world: World, game: Game) -> None:
    game.create()
    state, _ = game.state()
    assert state.needs_class
    state.talent_offers = [t.id for t in world.data.talents.talents[:3]]  # type: ignore[union-attr]
    kinds = [g["kind"] for g in _groups(world, state)]
    assert kinds[0] == "talent" and "class" in kinds


TABLE_PAGE = Path(__file__).resolve().parents[1] / "docs" / "play" / "pantheon-table.html"


def test_d151_full_screen_button_asks_only_from_a_tap() -> None:
    """M5.S2: a Full screen button, hidden where the page cannot go full screen.

    Browsers grant full screen only inside a tap's handler, so the request lives in the click listener.
    """
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert '<button type="button" class="fsbtn" id="fsBtn" hidden' in html
    listener = html.index('$("fsBtn").addEventListener("click"')
    request = html.index("requestFullscreen")
    assert html.count("requestFullscreen(") == 0  # Called through `req.call`, never on page load.
    assert listener < request < html.index("start();", listener)
    assert "document.fullscreenEnabled" in html  # The button shows only where full screen works.
    assert '"fullscreenchange"' in html  # Back on Android leaves full screen; the label follows.


def test_d155_a_sent_move_survives_leaving_the_page() -> None:
    """D-155: a Go or move sent before leaving still shows as sent on return, until a new screen arrives."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    keep = html.index("function keepSent()")
    assert "sessionStorage.setItem(SENT_KEY" in html[keep : keep + 300]
    assert "if (sentAt === mine) keepSent();" in html  # Stored only once the send went through.
    render = html.index("function render() {")
    assert "restoreSent(s);" in html[render : render + 120]  # Restored before anything is drawn.
    restore = html.index("function restoreSent(s)")
    assert "kept.version !== s.version" in html[restore : restore + 500]  # A new screen ends it.


def test_d223_a_sent_move_survives_a_reload_in_the_middle_of_its_turn() -> None:
    """The narrator may write the same turn again, in progress, so its version alone does not end the wait."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "turn: sentTurn" in _page_function(html, "keepSent")
    restore = _page_function(html, "restoreSent")
    assert "kept.turn === turnOf(s) && s.in_progress && !s.preview" in restore
    assert "sessionStorage.removeItem(SENT_KEY)" in _page_function(html, "endSent")
    render = _page_function(html, "render")
    assert render.index("restoreSent(s);") < render.index("(!s.in_progress || s.preview)) endSent();")


def test_d223_a_new_turn_opens_at_its_first_line() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    render = _page_function(html, "render")
    assert render.count("status(); noteTurn(s);") == 2  # Drawn first, then moved; the new-character form too.
    assert "shownTurn !== turnOf(s)" in _page_function(html, "noteTurn")  # The same turn moves nothing.
    assert 'tab !== "story"' in _page_function(html, "openTurn")
    assert "openTurn();" in _page_function(html, "showTab")  # Another tab: when the player comes back.
    assert "shownTurn = null" in _page_function(html, "watchScreen")  # Another run is not a new turn.


def test_d223_a_free_point_is_a_line_that_blocks_nothing() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert html.index('id="earlier"') < html.index('id="waits"') < html.index('id="story"')
    render = _page_function(html, "render")
    assert "const blocked = groups.some((g) => !g.waits) ||" in render
    assert "all.filter((g) => !g.waits || g.kind === pointOpen)" in render
    assert '"waits"' in _page_function(html, "clearCharacter")


def test_d155_an_optional_talent_rename_can_be_kept_and_put_away() -> None:
    """D-155: the optional rename card (D-080 (11)) has a Keep this name button the page remembers."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    naming = html.index("function renderNaming(t, blocked)")
    body = html[naming : html.index("\n  }\n", naming)]
    assert '"Keep this name"' in body
    assert "const show = !!t && !blocked && !kept;" in body
    assert "pantheon-keepname:${screenPath}:${t.id}" in body  # Per run and per Talent.


def test_d157_the_move_box_and_status_line_share_a_dock_at_the_thumb() -> None:
    """D-157 (1): the move box and status line share one sticky dock that steps aside when idle."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    dock = html.index('<div class="dock" id="dock">')
    own = html.index('<form class="own" id="own"', dock)
    assert dock < own < html.index('<p class="state" id="state">', dock)
    assert html.index('<section class="sent" id="sent"') < dock < html.index('<section class="ledgerbox"')
    assert ".dock { position: sticky; bottom: 0;" in html
    fit = html.index("function fitDock()")
    body = html[fit : html.index("\n  }\n", fit)]
    assert 'sentMsg !== null && st.classList.contains("writing")' in body  # Sent ✓ already says it.
    assert '$("dock").hidden = $("own").hidden && (st.hidden || quiet);' in body  # Nothing to show: hidden.


def test_d157_an_optional_talent_rename_waits_on_the_character_tab() -> None:
    """D-157 (1), amending D-082 (7): an optional rename sits under the Talent with a dot on the tab;
    a required one stays on the Story tab after Sent."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    naming = html.index("function renderNaming(t, blocked)")
    body = html[naming : html.index("\n  }\n", naming)]
    assert "if (show && t.optional) dot.append(" in body
    place = html[html.index("function placeNaming()") :].split("\n  }\n")[0]
    assert "if (t.optional) placeNaming();" in body
    assert 'tab.querySelector(".card.talent")' in place and "tc.after(namingBox)" in place
    assert 'else if ($("sent").nextSibling !== box) $("sent").after(box);' in body  # Required: Story tab.
    assert '$("tabs").querySelectorAll(".dot").forEach((d) => d.remove());' in body  # Keep clears the dot.
    assert "const box = namingBox;" in body  # Kept by handle while the Character tab is rebuilt.


def test_d157_rebuilding_the_character_tab_keeps_the_rename_box_on_the_page() -> None:
    """The button on a level-up's card rebuilds the tab alone. The box was lost with it, the next send threw
    before the comment left, and the page still said Sent (blind playtest, 2026-12-24)."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    body = html[html.index("function renderCharacter(s)") :].split("\n  }\n")[0]
    held, wiped = body.index(".contains(namingBox)"), body.index("box.replaceChildren()")
    assert held < wiped < body.index("box.append(...[who") < body.index("if (named) placeNaming();")


def test_d157_the_theme_toggle_cycles_auto_light_dark_and_is_remembered() -> None:
    """D-157 (2): a header button cycles Auto, Light and Dark, saved per device, as data-theme on the root."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert '<button type="button" class="fsbtn" id="themeBtn"></button>' in html
    assert 'const THEMES = ["auto", "light", "dark"], THEME_KEY = "pantheon-theme";' in html
    apply = html.index("function applyTheme(t)")
    body = html[apply : html.index("\n  }\n", apply)]
    assert 'document.documentElement.removeAttribute("data-theme")' in body  # Auto follows the phone.
    assert 'document.documentElement.setAttribute("data-theme", t)' in body
    assert "localStorage.getItem(THEME_KEY)" in html and "localStorage.setItem(THEME_KEY, next)" in html
    assert html.index("applyTheme(theme);") < html.index("  start();\n})();")  # Set before the first screen.
    # The tokens read data-theme both ways: Light wins over a dark phone, Dark over a light one.
    assert ':root:not([data-theme="light"])' in html and ':root[data-theme="dark"]' in html


def test_d160_the_page_starts_a_new_comment_thread_after_ten_moves() -> None:
    """D-160: the narrator reads the whole thread for each move, so threads stay short. The count is kept
    beside the thread's id; a thread from before the count existed is left at once."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "const THREAD_MOVES = 10;" in html
    assert 'Number(localStorage.getItem("pantheon-thread-moves")) || THREAD_MOVES' in html
    send = html.index("async function send(")
    body = html[send : html.index('$("own").addEventListener("submit"', send)]
    assert "if (threadId && threadMoves < THREAD_MOVES)" in body
    assert body.index("threadMoves = 0;") < body.index("threadMoves += 1;")
    assert 'localStorage.setItem("pantheon-thread-moves", String(threadMoves))' in body


def test_mfs3_the_codex_draws_every_field_of_a_creature_entry(world: World) -> None:
    """D-165: a field the engine fills in and the page forgets would never be seen."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    start = html.index("bestiary: (c.bestiary || []).map(")
    row = html[start : html.index("classes: (c.classes", start)]
    learning, known = (creature_entry(world.data, Creature(name="ash hound", tier=1, down=n)) for n in (0, 3))
    fields = learning.keys() | known.keys()
    assert {"learned", "habits", "edge"} <= fields
    assert [f for f in fields if f"b.{f}" not in row] == []


def test_mf_s5_the_people_card_shows_the_word_and_the_newest_deeds() -> None:
    """D-167: how each person sees the character and why; deeds past the third fold away."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    start = html.index('const people = card("People"')
    card = html[start : html.index("const places = card(", start)]
    for field in ("n.name", "n.role", "n.tier", "n.disposition", "n.why", "d.up", "d.text", "d.date"):
        assert field in card
    assert "deeds.slice(0, 3)" in card and "why(deeds.slice(3))" in card
    assert 'd.up ? "Warmer:" : "Colder:"' in card  # Not by colour or arrow alone.
    assert "Nothing between you yet." in card


def test_table_page_sends_settings() -> None:
    """ENG-14, D-174: the form asks for both settings, and the Character tab changes the violence level."""
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "`permadeath=${death.dataset.value}`, `violence=${violence.dataset.value}`" in page
    assert "`Pantheon set violence: ${id}`" in page
    for level in VIOLENCE_LEVELS:
        assert f'["{level}", "{level.capitalize()}", "' in page
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    for words in ("Pantheon set violence: <level>", "permadeath=…", "violence=…"):
        assert words in skill


def test_d220_the_create_form_orders_the_stats_in_one_list(game: Game, tmp_path: Path) -> None:
    """D-220: the five stats are one list to reorder, so none is sent twice; each says what it does."""
    path = tmp_path / "screen.json"
    assert game("screen", str(path))[0] == 0
    setup = json.loads(path.read_text(encoding="utf-8"))["setup"]
    assert setup["stat_words"] == STAT_WORDS and list(setup["stat_words"]) == setup["stats"]
    words = json.loads(path.read_text(encoding="utf-8"))["words"]  # The names' pop-ups: before any character.
    assert list(words) == setup["stats"]
    assert "Each point gives you 2 full HP." in words["vigor"]["lines"]
    presence = " ".join(words["presence"]["lines"])
    assert (
        "no HP, stamina or mana" in presence and "skills of Song, Growth, Illusion and Summoning" in presence
    )
    assert (
        "gain 2 Presence if your strongest affinity is Song, Growth, Illusion or Summoning, and 1 if"
        in presence
    )
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "`[[${stat}|${cap(stat)}]]`" in page
    assert "statOrder(order, setup.stat_array, setup.stat_words || {})" in page  # An older feed has no words.
    assert '`stats=${order.join(" ")}`' in page and "c-stat" + '" + i' not in page
    draw = _page_function(page, "statOrder")
    assert "[order[i], order[i + by]] = [order[i + by], order[i]]" in draw  # A swap: no stat twice or lost.
    assert "`Move ${cap(stat)} ${way}`" in draw and 'el("select")' not in draw


def test_second_affinity_field() -> None:
    """MP.S2 (D-180): the create form offers a second affinity on the affinity rules only, and sends a chosen
    one."""
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'select("c-second", setup.second_affinities || [["", "Rolled"]])' in page
    assert 'secondField.hidden = !setup.second_affinities || rules.value !== "affinity"' in page
    assert "second.value && !wild() ? [`second=${second.value}`] : []" in page
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "`second=spirit` as `--second spirit`" in skill


def test_d247_the_create_form_offers_every_affinity(game: Game, tmp_path: Path) -> None:
    """The second lists every one and the page leaves the first out; a rare first is listed apart, because
    only the affinity rules take one."""
    setup, data = _screen(game, tmp_path)["setup"], WORLD.data
    assert data is not None
    basic, rare = list(data.affinities.basic), list(data.affinity_rules.choosable_rare)
    assert [a for a, _ in setup["second_affinities"]] == ["", *basic, *rare]
    lists = {p["id"]: (p["affinities"], p["rare_affinities"]) for p in setup["peoples"]}
    common = list(data.affinities.basic_on(affinity_rules=False))  # What the class rules offer.
    apart = [a for a in (*basic, *rare) if a not in common]
    assert lists["humans"] == lists["riftborn"] == (common, apart)
    assert all(not lists[p][1] for p in ("fenfolk", "saltborn", "stonekin"))
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'rules.value === "affinity" ? p.rare_affinities || [] : []' in page  # An older feed has none.
    assert "seconds.filter((o) => !o.value || o.value !== affinity.value)" in page


def test_d247_session_create_takes_a_rare_first(game: Game) -> None:
    create = ["create", "--name", "Wren", "--people", "riftborn", "--origin", "toll_ferry_orphan"]
    code, out = game(*create, "--affinity", "space")
    assert code == 1 and "innate affinity must be one of" in out  # The class rules keep the common list.
    code, out = game(*create, "--ruleset", "affinity")
    assert code == 1 and "space" in out
    code, out = game(*create, "--ruleset", "affinity", "--affinity", "space", "--second", "space")
    assert code == 1 and "other than the first" in out
    code, out = game(*create, "--ruleset", "affinity", "--affinity", "space", "--second", "song")
    assert code == 0 and {"space", "song"} <= set(game.state()[0].affinities)


def test_d194_wild_rite_on_the_create_form(game: Game, tmp_path: Path) -> None:
    """The form offers both rites on the affinity rules; a wild one sends no chosen affinity."""
    path = tmp_path / "screen.json"
    assert game("screen", str(path))[0] == 0
    setup = json.loads(path.read_text(encoding="utf-8"))["setup"]
    assert [row[0] for row in setup["rites"]["rows"]] == ["usual", "wild", "twin"]
    assert WORLD.data is not None
    rite = WORLD.data.affinity_rules.rite  # The table's odds and values, in words.
    usual, wild, twin = (row[2] for row in setup["rites"]["rows"])
    assert f"1 time in {rite.extra.more_one_in} a third one wakes" in usual
    for text in (usual, wild):
        assert f"1 time in {rite.strong_one_in} it is strong" in text
        assert "at {} to {}".format(*rite.innate) in text and "at {} to {}".format(*rite.second) in text
    assert all("at {} to {}".format(*rite.strong) in text for text in (usual, wild, twin))
    assert f"at {rite.strong[0]} or more is strong" in setup["rites"]["hint"]
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'setPick("c-rite", "The rite", setup.rites.rows, "usual", setup.rites.hint)' in page
    assert (
        '`affinity=${wild() ? "random" : affinity.value}`' in page
        and "[`rite=${rite.dataset.value}`]" in page
    )
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "`rite=wild` as `--rite wild`" in skill and "`rite=twin` as `--rite twin`" in skill


def test_d206_fated_start_on_the_create_form(game: Game, tmp_path: Path) -> None:
    """The form offers a fated start on the affinity rules and sends it; the sheet marks who has one."""
    path = tmp_path / "screen.json"
    assert game("screen", str(path))[0] == 0
    fates = json.loads(path.read_text(encoding="utf-8"))["setup"]["fates"]
    assert [row[0] for row in fates["rows"]] == ["ordinary", "fated"]
    assert WORLD.data is not None
    rite = WORLD.data.affinity_rules.rite
    texts = fates["rites"]  # Every rite has a line for the fated: two strong, up to two weaker (D-221).
    assert list(texts) == ["usual", "wild", "twin"]
    assert all("at {} to {}".format(*rite.strong) in text for text in texts.values())
    assert all("at {} to {}".format(*rite.second) in texts[r] for r in ("usual", "wild"))
    assert "None, one or two weaker" in texts["usual"] and "One or two weaker" in texts["wild"]
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'setPick("c-fate", "Your fate", setup.fates.rows, "ordinary", setup.fates.hint)' in page
    assert 'fate.dataset.value === "fated" ? ["fate=fated"] : []' in page
    assert 's.fated ? " · Fated" : ""' in page
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "`fate=fated` as `--fate fated`" in skill
    create = ["create", "--name", "Wren", "--people", "humans", "--people-stat", "vigor"]
    create += ["--origin", "toll_ferry_orphan", "--affinity", "mind", "--second", "space", "--seed", "3"]
    code, out = game(*(a for a in create if a not in ("--second", "space")), "--fate", "fated")
    assert code == 1 and "only for the affinity ruleset" in out
    assert game(*create, "--ruleset", "affinity", "--fate", "fated")[0] == 0
    assert game("screen", str(path))[0] == 0
    screen = json.loads(path.read_text(encoding="utf-8"))
    assert screen["fated"] is True and {"Mind", "Space"} <= set(screen["affinities"])


def test_table_page_links_to_the_novel_and_the_record() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert '["Read it as a novel", ""], ["Every turn in full", "#turns"]' in page
    assert 's.story_page + "#turns"; link.target' in page  # The Story tab's older turns.


def test_screen_says_when_the_character_is_dead(game: Game, tmp_path: Path) -> None:
    """The engine refuses a dead character's change (D-172), so the page must know not to offer it."""
    game.create()
    path = tmp_path / "screen.json"
    assert game("screen", str(path))[0] == 0
    assert json.loads(path.read_text(encoding="utf-8"))["dead"] is False
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, 0, [("died", {"final": True})], db.rng_state(tid))
    assert game("screen", str(path))[0] == 0
    assert json.loads(path.read_text(encoding="utf-8"))["dead"] is True
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "off = Boolean(screen.dead || screen.retired) ||" in page and "This run is over" in page


def test_housemate_on_home_card() -> None:
    """MF.S8b (D-176): the card draws who runs a room, a shut room and its Repair button from the engine's
    strings, and the offer to move in is answered by a tap."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    start = html.index("function homeCard(s)")
    drawn = html[start : html.index("function renderGear(", start)]
    for part in ("h.sub", "r.pill", "r.gives", "r.off", 'act(r.repair, "Pantheon home: repair", r.off)'):
        assert part in drawn
    assert "`Pantheon home: welcome ${o.id.slice(10)}`" in html


def test_mf_s6_companion_row_draws_every_field_and_sends_the_order_with_the_move() -> None:
    """D-170: the row, the order buttons, and the entry in People read what the engine fills in."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    start = html.index("function allyRow(a)")
    row = html[start : html.index("function renderFight(", start)]
    for field in ("a.name", "a.style", "a.hits_left", "a.state", "a.orders", "o.label", "now.next", "o.on"):
        assert field in row
    assert "`; companion: ${act}${place === " in html and "version: screen.version" in row
    assert 'told = message.startsWith("Pantheon move:") ? ordersSaid()' in html
    assert "exact || message + told +" in html
    people = html[html.index('const people = card("People"') :]
    assert "n.companion" in people and "n.gone" in people and '"With you"' in people


def test_mf_s6c_the_page_draws_a_beast_and_a_class_trait() -> None:
    """D-181: the naming card, the People entry's one button, and the trait that goes along with a move."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    row = html[html.index("function allyRow(a)") : html.index("function renderFight(")]
    for field in ("a.up", "a.trait.label", "a.trait.does", "a.trait.on"):
        assert field in row
    assert "`; ally trait: ${trait}`" in html
    assert (
        '`Pantheon beast: name "${name}"`' in html
        and "mustName ? s.talent_naming : s.beast_naming || s.talent_naming" in html
    )
    assert "CSS.escape(sentMsg)" in html  # A name is sent in quotes, which once broke the selector.
    people = html[html.index('const people = card("People"') :]
    for part in ("n.is_beast", "n.waiting", "`Pantheon beast: ${n.beast.do}`"):
        assert part in people


def test_mf_s9_the_vow_card_and_journal_draw_what_the_engine_fills_in() -> None:
    """D-177: the page decides nothing; it shows the terms and sends the player's answer."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "renderOffer(s.oath_offer || s.vow_offer, blocked)" in html  # A god's offer goes first.
    box = html[html.index("function renderOffer(o, blocked)") :][:1200]
    for part in ("o.vow", "o.title", "o.terms", "o.foot", "o.choices", "`Pantheon choose: vow ${c.id}`"):
        assert part in box
    journal = html[html.index('const vows = card("Your vows"') : html.index('const hooks = card("Threads"')]
    for field in ("v.words", "v.needs", "v.done", "v.of", "v.count", "v.pays", "v.heard", "v.end"):
        assert field in journal


def test_mf_s10_the_week_row_and_card_draw_what_the_engine_fills_in() -> None:
    """D-178: the page shows the engine's strings, sends the two picks and decides nothing."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    for part in (
        'id="week"',
        'tag: "WEEK", odds: s.week.hint',
        "renderWeek(s.week, blocked);",
        '"Pantheon week: " + weekPicks.map((id) => [id, weekFor[id]].filter(Boolean).join(" ")).join("; ")',
        '"Choose two. To change one, tap it again first."',
        '"Take the week"',
        '"Not now"',
    ):
        assert part in html
    box = html[html.index("function renderWeek(w, blocked)") : html.index("let clashPick")]
    for field in (
        "w.title",
        "w.cost",
        "w.warns",
        "w.picks",
        "p.name",
        "p.off || (full",
        "p.targets",
        "p.ask",
    ):
        assert field in box
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert 'Pantheon week: <picks>` (→ `session week "<picks>" --go`' in skill


def test_lasting_card() -> None:
    """MP.S3 (D-180): each spell's own words, only when there is one, right under who the character is."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    at = html.index("const lasting = (s.lasting || []).length ? card(")
    card = html[at : html.index("charEmpty = [", at)]
    for part in (
        '"Spells still with you"',
        '"These spells still work. They stop when you take a full rest or a new day starts."',
        "x.name",
        "x.does",
        "[who, mine, lasting, talent,",
    ):
        assert part in card


def test_the_move_box_never_cuts_text_and_its_limit_fits_a_comment() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    box = re.search(r'<textarea id="ownText"[^>]*>', page)
    assert box is not None and "maxlength" not in box[0]  # The browser would drop the rest without a word.
    limit = re.search(r"OWN_MAX = (\d+)", page)
    assert limit is not None and int(limit[1]) == 1000
    around = "Pantheon move: ; companion: strike; ally trait: bulwark; run: " + "x" * 32
    assert int(limit[1]) * 3 + len(around) <= 4096  # A comment holds 4 KiB of UTF-8.
    assert "if (!text || tooLong() > 0) return;" in page and 'id="ownLeft" aria-live="polite"' in page


def _page(game: Game, tmp_path: Path) -> dict[str, Any]:
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    screen: dict[str, Any] = json.loads(page.read_text(encoding="utf-8"))
    return screen


def test_d188_nar08_the_scene_and_the_card_give_the_same_reasons(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    screen = _page(game, tmp_path)
    (climb,) = screen["odds"]
    assert climb["label"] == "Climb the broken stair" and climb["parts"]
    assert f"({climb['mark']})" in " ".join(screen["prose"])
    assert screen["preview"] is None
    check = json.dumps({"stat": "agility", "difficulty": "hard", "challenge_tier": 0, "stakes": "a fall"})
    assert game("begin", "I climb the stair")[0] == 0
    code, out = game("tool", "request_check", check)
    assert code == 0 and f"Preview: The scene hasn't shown you how this would go.\n  {climb['sum']}\n" in out
    card = _page(game, tmp_path)["preview"]
    assert (card["sum"], card["parts"]) == (climb["sum"], climb["parts"])  # One reading, two places.
    assert game("go")[0] == 0


def test_d188_fight_moves_carry_their_reasons_without_nothing_yet(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    screen = _page(game, tmp_path)
    attack, _, shout = screen["options"]
    assert ["You are Tier 1", 4] in attack["parts"] and shout["parts"] == []
    assert sum(n for _, n in attack["parts"]) == int(attack["odds"].split("+")[1].split(" ")[0])
    menu = game("status")[1]
    assert attack["odds"].split(" · ")[0] in menu  # The chat's menu says the same as the page.


def test_d188_the_page_draws_the_reasons_the_feed_sends() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "markOdds(story, s.odds || [])" in html  # An older feed has no `odds`.
    assert "if (s.preview.sum || s.preview.says) preview.append(whyLines(s.preview))" in html
    assert 'b.setAttribute("aria-expanded", "false")' in html


def _page_function(html: str, name: str) -> str:
    start = html.index(f"  function {name}(")
    return html[start : html.index("\n  }\n", start)]


def test_d191_a_new_run_clears_the_last_character_from_the_page() -> None:
    """D-191: a run coming into view, or a new character's setup, shows nothing of the last character."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    clear = _page_function(html, "clearCharacter")
    boxes = ["name", "bars", "tabs", "tab-character", "tab-journal", "story", "choices", "ledger"]
    boxes += [
        "leftoff",
        "newturn",
        "earlier",
        "waits",
        "roll",
        "fight",
        "due",
        "preview",
        "offer",
        "clash",
        "week",
        "pathbox",
    ]
    assert [b for b in boxes if f'"{b}"' not in clear] == []
    watch = _page_function(html, "watchScreen")  # Before the new run's screen is asked for.
    assert watch.index("clearCharacter(); clearCreate();") < watch.index("listenScreen(path);")
    setup = html[html.index("if (!s.created) {") : html.index("renderCreate(s.setup")]
    assert "clearCharacter();" in setup and 'showTab("story");' in setup


def test_d191_each_new_run_gets_its_own_empty_form() -> None:
    """D-191: the form kept the last new run's name and list of past characters."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "delete box.dataset.ready" in html[html.index("function clearCreate()") :].split("\n", 1)[0]
    assert 'clearCreate(); $("tabs").hidden = false;' in _page_function(html, "render")


def test_d192_a_run_is_deleted_after_one_question_and_never_the_one_being_played() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    rows = html[
        html.index("runNames().forEach((name) => {") : html.index(
            'const form = el("form"); form.autocomplete'
        )
    ]
    here, delete = rows.index("if (here) { box.append(b); return; }"), rows.index('"Delete", "del"')
    assert here < delete  # The run being played returns before the button is made.
    assert "doomed = name;" in rows and "moveSave(" not in rows  # The first tap only asks.
    ask = html[html.index("function askDelete(") : html.index("function renderGone(")]
    assert 'runButton("Yes, delete", "yes", () => moveSave(name, false)' in ask
    skill = (TABLE_PAGE.parents[2] / ".claude" / "skills" / "play" / "SKILL.md").read_text(encoding="utf-8")
    for message in ("Pantheon delete run: ", "Pantheon bring back run: "):
        assert f"`{message}${{name}}`" in html and f"**`{message}<name>`**" in skill


def test_d192_the_new_list_ends_the_wait_even_after_a_reload() -> None:
    """No turn passes, so the screen's version never moves: without this the page would stay locked."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "showRuns(snap);" in _page_function(html, "listenRuns")
    listener = _page_function(html, "showRuns")
    assert "moveDone();" in listener[: listener.index("renderRuns();")]
    done = html[html.index("function moveDone()") : html.index("function goneNames()")]
    assert "sentAt = null;" in done and "sessionStorage.removeItem(SENT_KEY)" in done
    restore = html[html.index("function restoreSent(s)") : html.index("function render() {")]
    assert restore.index("sentAt = kept.version") < restore.index("moveDone();")


def test_d203_the_paths_list_and_card_draw_what_the_engine_fills_in() -> None:
    """D-203: two taps and a confirm send the two ids; the play skill runs them as `session carry`."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    for part in (
        'id="pathbox"',
        "renderPaths(s.paths, pathsHeld(s));",
        '"Choose which two paths to carry"',
        'send(`Pantheon paths: ${pathPicks.join(" ")}`',
        "talent, stats, pathsCard(s), rareCard(s), skills",
    ):
        assert part in html
    drawn = _page_function(html, "renderPaths") + _page_function(html, "pathsCard")
    for field in (
        "p.open",
        "p.when",
        "p.both",
        "x.name",
        "x.affinity",
        "x.does",
        "x.rule",
        "x.carried",
        "x.idle",
    ):
        assert field in drawn
    held = next(line for line in html.splitlines() if "const pathsHeld" in line)
    for wait in ("s.choice_groups", "s.oath_clash", "s.preview", "s.fight", "s.dead", "s.retired"):
        assert wait in held
    assert "closePaths();" in _page_function(html, "clearCharacter")
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "Pantheon paths: <path> <path>` (→ `session carry <path> <path>`" in skill


def test_d208_the_rarer_abilities_card_draws_what_the_engine_fills_in() -> None:
    drawn = _page_function(TABLE_PAGE.read_text(encoding="utf-8"), "rareCard")
    for field in ("x.name", "x.rarity", "x.ready", "x.text", "x.limit", "x.status", "x.note", "x.can_ready"):
        assert field in drawn
    assert "send(`Pantheon ready: ${x.id}`" in drawn
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "`Pantheon ready: <id>` (→ `session ready <id>`" in skill


def test_d209_a_tapped_run_shows_at_once_and_its_moves_wait_for_the_narrator() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    opened = _page_function(html, "openRun")
    assert opened.index("watchScreen(`game/${name}`);\n    window") < opened.index("askFor(name, note)")
    assert "return away !== null || sentAt !== null" in _page_function(html, "busy")
    assert "if (!comments || busy()) return;" in html[html.index("async function send(") :][:200]
    listener = _page_function(html, "showRuns")
    assert "runIndex.current === away" in listener  # Only the run list unlocks it.


def test_d209_every_message_names_the_run_it_was_sent_for() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    send = html[html.index("async function send(") : html.index("const NOT_POSTED")]
    assert "`; run: ${runIndex.current}`" in send and "+ forRun;" in send
    skill = (TABLE_PAGE.parents[2] / ".claude" / "skills" / "play" / "SKILL.md").read_text(encoding="utf-8")
    assert "`; run: <name>` at the end of a message" in skill
    switch = skill[skill.index("**`Pantheon run: <name>`** (switch)") :].split("\n", 1)[0]
    assert switch.index("the screen to `game/<name>`") < switch.index("`data/runs.json` to `game/runs`")


def test_d209_a_message_that_did_not_send_is_kept_until_the_player_acts() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    send = html[html.index("async function send(") : html.index("const NOT_POSTED")]
    failed = send[send.index("} catch (e) {") :]
    assert "keepUnsent({" in failed and "setTimeout" not in failed  # No timer takes the reason away.
    assert "send(u.message, again, u.label, u.text)" in _page_function(html, "renderUnsent")
    assert "sessionStorage.getItem(UNSENT_KEY)" in html


def test_d214_the_lessons_card_draws_what_the_engine_fills_in() -> None:
    drawn = _page_function(TABLE_PAGE.read_text(encoding="utf-8"), "lessonsCard")
    for field in (
        "l.says",
        "l.groups",
        "g.affinity",
        "g.count",
        "x.name",
        "x.price",
        "x.can_pay",
        "x.blurb",
        "x.about",
    ):
        assert field in drawn
    assert "send(`Pantheon learn: ${x.id}`" in drawn
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "`Pantheon learn: <id>` (→ `session learn <id>`" in skill


def test_d212_refresh_draws_only_what_changed_and_never_reloads_the_page() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    refresh = html[html.index("async function refresh()") : html.index('$("freshBtn").addEventListener')]
    assert 'id="freshBtn"' in html and '$("freshBtn").addEventListener("click", refresh);' in html
    assert refresh.count("!== JSON.stringify(") == 2  # The same list or screen is not drawn again.
    assert "keepUnsent" not in refresh and "watchScreen(" not in refresh  # Those would clear the page.
    assert "location.reload" not in html
    assert "metadata.fromCache" in refresh and "checkLink()" in refresh


def _create(game: Game, tmp_path: Path, *extra: str) -> dict[str, Any]:
    create = [
        "create",
        "--name",
        "Wren",
        "--people",
        "humans",
        "--people-stat",
        "vigor",
        "--affinity",
        "mind",
    ]

    def play() -> None:
        code, out = game(*create, "--origin", "toll_ferry_orphan", "--seed", "3", *extra)
        assert code == 0, out
        _screen(game, tmp_path)

    played_once(tmp_path, ("mind", extra), play)
    return dict(json.loads((tmp_path / "screen.json").read_text(encoding="utf-8")))


def _screen(game: Game, tmp_path: Path) -> dict[str, Any]:
    path = tmp_path / "screen.json"
    assert game("screen", str(path))[0] == 0
    return dict(json.loads(path.read_text(encoding="utf-8")))


def test_d213_a_new_characters_rolls_are_told_before_the_picks(game: Game, tmp_path: Path) -> None:
    screen = _create(game, tmp_path, "--ruleset", "affinity", "--second", "space")
    rolled, state = screen["rolled"], game.state()[0]
    assert {a["name"] for a in rolled["affinities"]} == set(screen["affinity_values"])
    values = [screen["affinity_values"][a["name"]] for a in rolled["affinities"]]
    assert values == sorted(values, reverse=True)
    for a, value in zip(rolled["affinities"], values, strict=True):
        assert (
            a["strength"]
            == f"{value} of 100, {'strong' if value >= 25 else 'steady' if value >= 18 else 'faint'}"
        )
        assert a["about"] and all(k.get("about") or k["fx"] for k in a["came"])
        opens = (
            "Common and Uncommon skills. Rare ones open at 50."
            if value >= 25
            else "Uncommon ones open at 25."
        )
        assert a["learns"].endswith(opens)
    assert {x["name"].lower(): x["value"] for x in rolled["stats"]} == state.stats
    first, second = sorted(
        state.affinities, key=lambda a: (-screen["affinity_values"][WORLD.data.affinities.label(a)], a)
    )[:2]
    main, other = (WORLD.data.affinity_rules.stat_of[a].capitalize() for a in (first, second))  # type: ignore[union-attr]
    grows = f"{main} +3" if main == other else f"{main} +2 and {other} +1"  # Whatever the dice woke.
    assert f"gives {grows}, from" in rolled["grows"]
    # What came with an affinity is read from the skills held, so a kit that shrinks leaves no false line.
    kits = {i for k in state.affinities for i in WORLD.data.affinity_kits.get(k, ()) if i in state.skills}  # type: ignore[union-attr]
    assert sum(len(a["came"]) for a in rolled["affinities"]) == len(kits)
    # Every value the character has asleep stays in the engine (J2).
    asleep = {WORLD.data.affinities.label(a) for a in state.affinity_values if a not in state.affinities}  # type: ignore[union-attr]
    assert asleep and not asleep & {a["name"] for a in rolled["affinities"]}


def test_d213_the_rolls_stay_until_the_opening_then_go(game: Game, tmp_path: Path) -> None:
    screen = _create(game, tmp_path)
    assert screen["rolled"]["affinities"][0]["strength"] == "Rank 1" and screen["rolled"]["grows"] == ""
    game.choose_start()
    assert _screen(game, tmp_path)["rolled"] is not None
    game.opening(create=False)
    assert _screen(game, tmp_path)["rolled"] is None


def test_d213_every_named_affinity_has_its_words() -> None:
    assert WORLD.data is not None
    assert set(affinity_words(WORLD.data)) == {*WORLD.data.affinities.basic, *WORLD.data.affinities.rare}


def test_d213_the_page_shows_the_rolls_alone_first_and_folded_over_the_picks() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "reading = !!rolled && rollsSeen !== s.timeline" in page
    assert "(reading ? [] : groups).forEach((g)" in page and "if (groups.length && !reading)" in page
    for field in ("affinities_note", "affinities", "grows", "stats_note", "stats"):
        assert f"r.{field}" in page
    for field in ("name", "strength", "about", "learns", "came", "short"):
        assert f"a.{field}" in page


def test_d215_the_page_shows_the_mix_name_in_both_places(game: Game, tmp_path: Path) -> None:
    screen = _create(game, tmp_path, "--ruleset", "affinity", "--second", "space")
    assert screen["mix"] and screen["rolled"]["mix"] == screen["mix"]
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "r.mix ?" in page and "if (s.mix)" in page


def test_d242_an_origin_keeps_the_affinity_that_was_picked() -> None:
    """Only a change of people rebuilds the affinity list; an origin did too, and put it back to the first."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'people.addEventListener("change", sync);' in html
    assert 'origin.addEventListener("change", tellOrigin);' in html
    tell = html[html.index("function tellOrigin()") :].split("\n    }\n")[0]
    assert "originText.textContent" in tell and "affinity." not in tell


def test_d242_the_page_goes_to_the_next_pick_after_a_confirm() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "pickNext = true" in _page_function(html, "endSent")
    pick = _page_function(html, "openPick")
    assert "pickNext && sameTurn" in pick and '["due", "clash", "naming"]' in pick
    assert 'next.scrollIntoView({ block: "start" })' in pick
    assert "openPick(sameTurn && !heard)" in _page_function(html, "render")


def test_d242_a_new_turn_keeps_a_point_in_hand() -> None:
    """The card folds to its line, which names the pick; only its own message or "Not now" uses it up."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    end = _page_function(html, "endSent")
    assert 'if (kinds.includes(k.split("#")[0])) delete picks[k]' in end and "picks = {}" not in end
    render = _page_function(html, "render")
    assert "if (!all.some((g) => slotOf(g) === k" in render  # On offer counts, open or folded.
    assert "ready && !(pointOpen && s.in_progress)" in render  # No confirming while a turn is written.
    assert 'Picked but not ${skill ? "confirmed" : "placed"} yet:' in _page_function(html, "pointLine")
    assert "pointOpen === g.kind && inHand(g).length" in _page_function(html, "pointWaits")


def test_d242_a_free_point_stands_on_the_character_page() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "pointLine(point, false)" in _page_function(html, "renderCharacter")


def test_d242_a_half_typed_move_is_kept_for_its_own_run() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    keep = _page_function(html, "keepDraft")
    assert "all[screenPath] = text" in keep and "localStorage.setItem(DRAFT_KEY" in keep
    assert 'keepDraft($("ownText").value)' in html  # With each letter, not when the page closes.
    assert '$("ownText").value = drafts()[path] || "";' in _page_function(html, "watchScreen")
    assert 'if (sentAt !== null) setOwn("");' in html  # A failed send keeps the words.


def test_d242_an_odds_card_comes_into_view_clear_of_the_move_box() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    ask = _page_function(html, "openAsk")
    assert '$("dock").offsetHeight' in ask and 'tab !== "story"' in ask
    assert "openAsk();" in _page_function(html, "showTab")  # Another tab: when the player comes back.
    render = _page_function(html, "render")
    assert (
        "noteAsk(s, answered, sceneFirst)" in render and "returning()" in render
    )  # After a break: the scene.


def test_d242_the_move_box_grows_and_enter_still_sends() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "box.scrollHeight" in _page_function(html, "fitOwn")
    assert "fitOwn();" in _page_function(html, "fitDock")  # Measured once the box is in sight.
    assert "e.shiftKey || e.isComposing" in html and '$("own").requestSubmit()' in html
    assert '.replace(/\\s*\\n\\s*/g, " ")' in html  # A move goes out as one line.
