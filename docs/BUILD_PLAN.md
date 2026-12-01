<title>Pantheon Build Plan</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600&family=Source+Sans+3:wght@400;600;700&display=swap">
<style>
:root { --bg:#f3f1ec; --surface:#fbfaf7; --ink:#1d2326; --muted:#5a6266; --line:#d9d4c8; --accent:#7a3b1d; --code:#ece7dc;
  --display:"Cormorant Garamond", Georgia, serif; --body:"Source Sans 3", system-ui, sans-serif; --mono:ui-monospace, Menlo, Consolas, monospace; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#15191b; --surface:#1c2124; --ink:#e6e2d9; --muted:#9aa1a4; --line:#30373a; --accent:#e0956a; --code:#252b2e; color-scheme:dark } }
:root[data-theme="dark"] { --bg:#15191b; --surface:#1c2124; --ink:#e6e2d9; --muted:#9aa1a4; --line:#30373a; --accent:#e0956a; --code:#252b2e; color-scheme:dark }
body { background:var(--bg); color:var(--ink); font:16px/1.55 var(--body); }
header { padding-block:20px 8px; padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); max-width:760px; margin:0 auto; }
header h1 { font:600 2rem/1.1 var(--display); margin:0; letter-spacing:.01em; }
header p { color:var(--muted); margin:6px 0 0; font-size:.9rem; }
nav { display:flex; gap:8px; margin-top:12px; }
nav a { font-weight:600; font-size:.9rem; color:var(--accent); text-decoration:none; border:1px solid var(--line); border-radius:999px; padding:5px 12px; background:var(--surface); }
main { max-width:760px; margin:0 auto; padding-block:8px 64px; padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }
section { background:var(--surface); border:1px solid var(--line); border-radius:8px; padding:4px 18px 14px; margin-top:18px; min-width:0; }
h2 { font:600 1.6rem/1.2 var(--display); text-wrap:balance; color:var(--accent); }
h3 { font:600 1.3rem/1.25 var(--display); text-wrap:balance; margin:22px 0 6px; }
h4 { font-size:1rem; margin:16px 0 4px; }
p, li { max-width:68ch; } ul, ol { padding-left:22px; } li { margin:3px 0; }
code { font:.86em var(--mono); background:var(--code); border-radius:4px; padding:1px 4px; overflow-wrap:anywhere; }
pre { background:var(--code); border-radius:6px; padding:12px; overflow-x:auto; } pre code { background:none; padding:0; }
.table { overflow-x:auto; } table { border-collapse:collapse; font-size:.9rem; width:100%; }
th, td { text-align:left; vertical-align:top; padding:6px 8px; border-bottom:1px solid var(--line); } th { color:var(--muted); font-weight:600; }
strong { font-weight:700; }
</style>
<header><h1>Pantheon build plan</h1><p>Rendered from <code>docs/BUILD_PLAN.md</code> and <code>docs/roadmap.md</code> at 198cd7b 2026-12-01 plus uncommitted changes.</p><nav><a href="#plan">Build plan</a><a href="#roadmap">Roadmap</a></nav></header>
<main><section id="plan"><h2>Build plan: M0 to M3.5 (first playable version)</h2>
<p>Status: Accepted (2026-10-30; owner: &quot;go with your recommendations&quot;). This plan breaks the approved roadmap (<code>docs/roadmap.md</code>) into ordered tasks. The requirements live in <code>docs/SPEC.md</code>; the rules in <code>world/power_tiers.md</code>; the design decisions in <code>docs/DECISIONS.md</code> (D-001 onward). This file links to them and does not repeat them.</p>
<p>Session estimates are estimates (REP-01), assuming 1 session is about 2 to 3 hours of agent work.</p>
<h3>How each milestone runs</h3>
<ol><li>
Cut a branch from the latest <code>main</code>; open a draft PR at the first reviewable checkpoint (CI-02).
</li><li>
For every ENG requirement, write the failing test first; put the requirement ID in the test name and commit message.
</li><li>
Spec&#x27;d modules go to the <code>implementer</code> agent (Sonnet) with a self-contained brief; long check runs to <code>test-runner</code>; large diffs to <code>reviewer</code>. Design and canon stay in the main session (DEL-01 to DEL-05).
</li><li>
Canon changes (<code>world/</code>) go in their own <code>canon:</code> commits for the owner to approve. Sealed changes (<code>world/sealed/</code>) go through the reviewer agent instead (WLD-04).
</li><li>
Local checks before every push: AGENTS.md &quot;Local checks&quot; (the one copy).
</li><li>
The milestone closes with a report (requirements met, deferred, known defects), a playtest transcript in <code>docs/playtests/</code> when the narrator loop is touched, and HANDOFF and DECISIONS updated.
</li></ol>
<h3>Dependencies</h3>
<div class="table"><table><thead><tr><th>Package</th><th>Why</th><th>From</th><th>Status</th></tr></thead><tbody><tr><td>pydantic v2, rich, pytest, pytest-cov, hypothesis, ruff, mypy</td><td>SPEC section 3</td><td>M0</td><td>Approved</td></tr><tr><td>fastapi</td><td>SPEC section 3 &quot;Second UI&quot;; needed early for the phone page (D-015); server-sent events written by hand</td><td>M2.5</td><td>Approved</td></tr><tr><td>uvicorn</td><td>The server that runs FastAPI</td><td>M2.5</td><td>Approved (D-019)</td></tr><tr><td>PyYAML</td><td>Parse YAML frontmatter (WLD-01) and data tables</td><td>M0</td><td>Approved (D-019)</td></tr><tr><td>anthropic</td><td>LLM adapter for both Anthropic and Ollama (OPS-01, D-020)</td><td>M2</td><td>Approved (D-019)</td></tr><tr><td>jinja2</td><td>Server-rendered HTML for the phone page</td><td>M2.5</td><td>Approved (D-019)</td></tr></tbody></table></div>
<p>HTMX loads from a pinned CDN script on the phone page; no build step.</p>
<h3>Data layout</h3>
<p>Game content is data, not engine code (GAME-04). Tables live beside the lore as canon:</p>
<pre><code>world/
  *.md                 lore (WLD-01 frontmatter)
  data/                game tables, YAML, validated by Pydantic schemas
    affinities.yaml    20 affinities, gods&#x27; pairs
    peoples.yaml       5 peoples
    classes.yaml       25 base classes (D-042), Tier 1 skill offers, Level 10 evolutions
    skills.yaml        skills: affinity, rarity, cost, cooldown, effect kind
    oaths.yaml         7 Oaths: affinity, perk, Burden
    professions.yaml   15 professions; recipes for the first-version ones
    titles.yaml        titles: condition, bonus, witness needed
    rewards.yaml       XP, Standing, damage and loot tables by tier (G-08)
    flags.yaml         flag registry: kind, who sets it, accept rule (D-024)
    rifts/sunken_stair.yaml
  sealed/              sealed lore and sealed/data/ tables (WLD-04)
  secret/              secret lore</code></pre>
<p>The prose in <code>world/power_tiers.md</code> stays the readable rulebook; <code>world/data/</code> holds the numbers the engine loads. A test checks that the two agree on names (classes, affinities, Oaths, professions).</p>
<h3>Package layout</h3>
<pre><code>src/pantheon/
  engine/     dice.py, checks.py, character.py, progression.py, skills.py, shards.py,
              combat.py, oaths.py, standing.py, calendar.py, clocks.py, events.py,
              state.py (fold), timeline.py (log, snapshot, fork), tools.py (tool schemas
              and validation), commands.py (player commands), rewards.py
  world/      loader.py, schemas.py, gates.py (reveal-gate grammar)
  sealed/     sealed rules, loaded through the same registry (WLD-04)
  llm/        client.py (LLMClient protocol), mock.py, anthropic_adapter.py
  narrator/   assemble.py, loop.py, validators.py, fallback.py
  memory/     summaries.py, retrieval.py, budget.py
  storage/    db.py (SQLite, WAL, schema_version, upgraders)
  ui/cli/     app.py
  ui/web/     app.py, templates/
  config.py   config.toml and environment
tests/        mirrors src/; fixtures/ holds recorded MockClient transcripts</code></pre>
<h3>M0: Scaffold (1 session)</h3>
<ol><li>
<code>uv init</code>, <code>pyproject.toml</code> with the package layout (Windows-safe paths and line endings, D-021), ruff, mypy (<code>--strict</code> on <code>engine/</code>), pytest, pytest-cov.
</li><li>
<code>config.py</code>: load <code>config.toml</code> and environment (OPS-02); fail clearly when a model id is missing only for commands that need one.
</li><li>
<code>world/schemas.py</code> + <code>loader.py</code>: parse every <code>world/**/*.md</code> frontmatter except <code>README.md</code> (id, type from a closed list, visibility, tags, reveal_gate) and every <code>world/data/*.yaml</code> and <code>world/sealed/data/*.yaml</code> against Pydantic models (WLD-01, WLD-02, D-024).
</li><li>
<code>world/gates.py</code>: the restricted reveal-gate grammar (comparison, and, or, not, parentheses, dotted paths, bare truthy paths); no <code>eval</code>.
</li><li>
<code>storage/db.py</code>: SQLite in WAL mode, <code>meta.schema_version</code>, the tables in <code>docs/architecture.md</code> section 5.
</li><li>
CLI: <code>pantheon new</code> creates a timeline with a seed and rules version (ENG-10), and draws the opening&#x27;s two gods from the seed (D-017).
</li><li>
Tests: every world file loads; a malformed fixture fails the schema; every reveal gate (secret and sealed) parses and every path in it is a registered flag or a state field (NAR-02); no <code>README.md</code> is in the lore index; a sealed-type file outside <code>world/sealed/</code>, or the reverse, fails the load (WLD-04); the engine import-boundary test.
</li><li>
CI: add the uv, ruff, mypy and pytest steps to the existing <code>check</code> job with the <code>efficient-github-actions</code> skill (CI-06). A <code>windows-latest</code> job runs the tests from &quot;Run workflow&quot; only (D-023).
</li><li>
Canon batch 2 (<code>canon:</code>): first <code>world/data/</code> tables for affinities, peoples, Oaths, professions (names only, from canon). <code>flags.yaml</code> already exists (D-024); the loader adopts its format.
</li></ol>
<p><strong>Acceptance:</strong> roadmap M0. <strong>You test:</strong> nothing to play; read the M0 report.</p>
<h3>M1.5: Thin narrator loop (first fun check, D-029)</h3>
<p>Built right after M1a, before the rest of M1, so the plan&#x27;s top risks are tested first. The remaining M1 and M2 items land behind the same tool and event pattern.</p>
<ul><li>
Thin M1c: events, pure fold, snapshot every 10 turns, one atomic turn commit. No forks yet.
</li><li>
Six narrator tools plus <code>request_check</code>: <code>apply_effect</code>, <code>grant_xp</code>, <code>adjust_standing</code>, <code>set_flag</code>, <code>register_hook</code>, <code>suggest_actions</code>. The Dual Offer, class, profession and free points are player commands.
</li><li>
<code>llm/</code> (protocol, <code>MockClient</code>, Anthropic adapter), <code>narrator/</code> (referee, narrator and scribe steps, validators, fallback; D-031), first-guess reward tables, character creation, CLI play and <code>start.bat</code>. The narrator is Claude Haiku 5.5 (D-032).
</li><li>
Not in the slice: class skills, shards, combat exchanges, Last Breath and death, items, coin changes, the calendar, forks, summaries, and streaming prose.
</li></ul>
<p><strong>Acceptance:</strong> the roadmap M2 acceptance against <code>MockClient</code>, plus a saved live transcript. <strong>You test:</strong> run <code>start.bat</code>, play the opening and a few scenes, and say whether it is fun.</p>
<h3>M1.6: Writing style (D-033, D-034)</h3>
<p><strong>First build, merged in PR #11:</strong> new narrator prompt and turn instructions (third person, past tense, plain prose, engine numbers allowed), 3 to 4 options tagged with what the character really has, plain Oath terms on the menu, the drawn sheet on swearing and level-up, commands on screen.</p>
<p>**Second build, on <code>style-pass-2</code> (D-036):** real odds on options that roll exactly what they show, mid-story Ledger notices with chance and roll, and <code>inspect</code>. Titles move to M1b; the moment for high-stakes rolls waits for M2.5.</p>
<p><strong>You test:</strong> play the opening and a few scenes with <code>start.bat</code>, and say whether it reads right and is fun.</p>
<h3>M1.7: Play in Claude Code (D-041)</h3>
<p><code>pantheon session</code> runs each step of a turn as its own command, so this Claude Code session is the narrator and play costs nothing beyond the subscription. The <code>/play</code> skill holds the steps; the play guard keeps secret and sealed canon out of the narrator&#x27;s context; <code>scripts/saves.sh</code> keeps the save on the <code>saves</code> branch. <code>pantheon play</code> with Haiku stays.</p>
<p>Odds without an option menu (D-050): the closing thought carries each approach&#x27;s odds, and a typed action that rolls is previewed first (<code>session go</code> or back off). Mock-up: <code>mockups/odds-without-menus.html</code>.</p>
<p><strong>You test:</strong> say &quot;play&quot; in a Claude Code session on this repo, create a character, and play the opening and a few scenes.</p>
<h3>M1: Engine core (4 to 6 sessions)</h3>
<p>M1a to M1f are merged (M1d to M1f in PR #19). Ordered so each step is testable alone.</p>
<p><strong>M1a Dice and checks</strong> (ENG-03, ENG-04, ENG-05)</p>
<ul><li>
Seeded RNG per timeline, split into named streams (checks, loot, opening draw, rival, world) so rolls in one system never shift another; stream state serialisable for forks (D-022).
</li><li>
d100 check: chance formula, outcome bands, 01 to 05 and 96 to 00, tier-gap automatic rules, Overcome Conditions (the parts the engine can verify).
</li><li>
Tests: table-driven tests at every band edge; tier gaps -4 to +4; one fixed-seed determinism test that compares a hash of the event log (GAME-06).
</li></ul>
<p><strong>M1b Character and progression</strong> (ENG-01, ENG-07). Engine built on <code>m1b-progression</code> (D-037). Skills, titles and evolutions wait for M3.5&#x27;s canon batches, and shards for loot, so most of it cannot appear in play yet.</p>
<ul><li>
Character: people, class, profession, five stats, free points, HP/mana/stamina formulas, affinities, skills (rarity, rank), titles, Injuries, Oaths, age.
</li><li>
Caps: skill rank by tier and affinity; affinity by <code>tier + 1</code>; Unwritten caps (D-013).
</li><li>
XP curve, level-ups, class skill offers (1 of 3 at levels 1, 3, 5, 7, 9), Level 10 gate, Ascension Trial, evolution choice.
</li><li>
Shards: absorb, fuse fragments, skill evolution at rank 5.
</li><li>
Player commands (<code>allocate_point</code>, <code>pick_skill</code>, <code>absorb_shard</code>, <code>fuse_fragments</code>, <code>choose_evolution</code>).
</li></ul>
<p><strong>M1c Event log, replay, fork, versions</strong> (ENG-06, ENG-08, ENG-10, ENG-11). Merged in PR #15 (D-038). Oath timers and daily Boons wait for canon rules, and training gains for G-27.</p>
<ul><li>
One command funnel: validate, then roll, then mutate, then append. A rejected tool call fails at validate and consumes no randomness (D-022).
</li><li>
Events store resolved outcomes; state is a pure fold; snapshots every 10 turns.
</li><li>
Save versions upgrade one step at a time through a migration chain; a save newer than the game is refused, never overwritten (ENG-10, GAME-05).
</li><li>
Fork copies events, turns, snapshots and summaries up to turn N with the RNG state.
</li><li>
Calendar (1 Seedtide 1,140 AS start, Blank Days), <code>advance_time</code>, clocks (one segment per season, neglect rule), petitions as hooks.
</li><li>
Tests: <code>hypothesis</code> generates action sequences; replay equals live state; bounds hold.
</li></ul>
<p><strong>M1d Combat and death</strong>. Built on <code>m1d-combat</code> (D-039), merged into PR #19 with nine solo fight traits (D-045) and fights in session play. The other traits and real foe tables wait for M3.5.</p>
<ul><li>
Exchanges, enemy intents as data, skill costs and cooldowns, pool regeneration, overspend and Injury roll (D-009), Downed, Last Breath per hostile exchange, Reckoning escalation (fourth is final).
</li></ul>
<p><strong>M1e Reward tables v0</strong> (ENG-09, G-08). Built on PR #19 with the owner&#x27;s numbers (D-047): tier-scaled XP, foe XP, loot, coin, five canon items and gear.</p>
<ul><li>
<code>rewards.yaml</code>: XP per kind scaled by tier to hit D-014 pacing; Standing deltas; damage by outcome; Tier 1 loot tables. Damage is sized by outcome only; damage by rarity waits for skill content (M3.5). Numbers live in <code>rewards.yaml</code>; the pace target is D-014. <code>scripts/pacing_sim.py</code> estimates the time to the Tier 2 Trial (its result and inputs: D-047 (8)).
</li></ul>
<p><strong>M1f Dev CLI</strong>. Built on PR #19.</p>
<ul><li>
<code>pantheon roll</code>, <code>pantheon sheet</code>, <code>pantheon log</code>, no LLM. <code>pantheon fork N</code> came early, with M1c.
</li></ul>
<p><strong>Acceptance:</strong> roadmap M1; engine coverage at least 90 %. <strong>You test:</strong> read the scripted fight and level-up transcript (<code>docs/playtests/2026-11-06-m1-fight-check.md</code>); optional: run the CLI. Shard absorption and evolution evidence moves to M3.5, since their content waits for canon.</p>
<h3>M2: Narrator loop (4 to 6 sessions, estimate; D-051, D-052)</h3>
<p>Already built in M1.5 to M1.7: the <code>llm/</code> layer with <code>MockClient</code> and the Anthropic adapter, prompt assembly, the API turn loop with retry cap and fallback, the validators, character creation, CLI play and session play, odds without a menu (PR #25, D-050), and 17 engine tools (<code>src/pantheon/engine/tools.py</code>). M2 is the remaining work, in four parts; the owner plays after M2a.</p>
<p><strong>M2a The feel</strong> (NAR-03, NAR-08; 1 session). Merged as PR #27.</p>
<ul><li>
PR #25 built odds without a menu (D-050): closing-thought odds, a preview with <code>session go</code> or <code>session abandon</code>, and the Go and Back off card on the Table page.
</li><li>
Only Hard checks or harder stop at the preview; Routine checks roll at once and show their chance and roll (D-051).
</li><li>
Scenes of 150 to 250 words, longer for big moments, with the number in one home (now in <code>prompts/narrator.md</code> and <code>narrator/assemble.py</code>).
</li><li>
Your playtest moved to the end of M2 (D-052, amended).
</li></ul>
<p><strong>M2b Reliability</strong> (NAR-06, NAR-07; 1 session)</p>
<ul><li>
Session play counts rejections in the pending turn, allows 2 retries, records a dropped-call event at commit and has a fallback turn that commits without new suggestions (D-049 (1)).
</li><li>
<code>pantheon play</code> gets D-050&#x27;s design (closing-thought odds and the preview) through the same engine function.
</li><li>
A scripted 10-turn run on both paths: <code>MockClient</code> for <code>pantheon play</code>, a scripted command run for session play.
</li></ul>
<p><strong>M2c Story tools</strong> (ENG-02; 1 to 2 sessions)</p>
<ul><li>
<code>introduce_npc</code>, <code>introduce_location</code>. <code>offer_oath</code> and <code>test_burden</code> (S2) moved to the Oath spec (D-060).
</li><li>
<code>advance_clock</code>, with each clock&#x27;s allowed causes added to <code>world/data/clocks.yaml</code> as a <code>canon:</code> change for your approval.
</li></ul>
<p><strong>M2d Bounty board</strong> (NAR-05; 1 session, plus a canon round)</p>
<ul><li>
3 to 5 Tallyhouse bounties as data (hooks, beats, witnessed Standing, rumours), as a <code>canon:</code> change for your approval, and <code>record_beat</code> for their beats with a minimal schema that M4 may extend.
</li></ul>
<p><strong>Cut or moved (D-052):</strong> the Ollama side-by-side (D-032), streaming prose (D-029), gear commands on <code>pantheon play</code>, the cost-estimate step (SAFE-01 still applies before any paid Haiku playtest), and <code>begin_trial</code> and <code>resolve_trial</code> (<code>session trial</code>, D-037). <code>grant_title</code> moves to M3.5 with titles data; <code>resolve_oath_conflict</code> becomes a player command once canon defines Oath conflicts.</p>
<p><strong>Acceptance:</strong> roadmap M2. <strong>You test:</strong> after M2d, play a session with a fight in Claude Code. Does choosing read like a book or like optimizing? If the closing thought still pulls you toward its listed approaches, D-051 (4) has the next steps. Your call is the measure (GAME-06).</p>
<h3>M2.5: Phone page (1 session)</h3>
<ul><li>
FastAPI app on the owner&#x27;s Windows PC (D-021): one page with the prose stream (SSE), a text box, suggested-action buttons, and the status panel (HTMX partial) rendered from state. No accounts; reachable on home Wi-Fi and through Tailscale only.
</li><li>
<code>start.bat</code> one-click launcher for the game (it no longer starts Ollama, D-032) and a short setup guide: install uv and Tailscale (and Ollama only for a local model, started with <code>OLLAMA_CONTEXT_LENGTH=32768</code>, D-027), allow the port in Windows Firewall.
</li></ul>
<p><strong>Acceptance:</strong> roadmap M2.5. <strong>You test:</strong> play the opening on your phone, at home and once over Tailscale.</p>
<h3>M3: Memory (2 to 3 sessions)</h3>
<ul><li>
Scene and chapter summaries stored, never regenerated (MEM-02); FTS5 retrieval keyed on tags, names and location (MEM-03); token budget and trimming order (MEM-04); reveal-gate evaluation and <code>secret_released</code> events (NAR-02); a test that no unreleased secret or sealed string appears in any assembled prompt.
</li></ul>
<p><strong>Acceptance:</strong> roadmap M3 (60-turn run within budget; turn-3 fact recalled at turn 55). <strong>You test:</strong> one long session on your phone.</p>
<h3>Canon engine slice (D-063, D-064, D-065; built 2026-12-01)</h3>
<p>The engine side of the answered canon gaps and approved drafts: 6-hour full rest and a 1-hour short rest; the ten everyday skills as data and check categories (Kitcraft&#x27;s +10 on craft checks); Origin kits at creation; <code>world/data/factions.yaml</code> as the Standing list; the character&#x27;s region and place as state with <code>travel_to</code>; <code>train</code> (G-27), <code>cure_injury</code> (G-18), <code>sell_shard</code> (G-37); an Overcome Condition helps any approach (G-24); attuning opens the element&#x27;s affinity (G-36); god lines in the Codex tab. Numbers are first guesses (D-065).</p>
<p><strong>You test:</strong> in your next session, take a short rest after a fight, travel to the Long Wall, and train a skill for a few days; check the Ledger lines.</p>
<h3>Oaths (D-059, D-060; after M2d, before magic; 5 sessions, estimate)</h3>
<p>Spec: <code>docs/specs/oaths.md</code> (approved 2026-12-01). It replaces M2c S2. One build session per slice, each with its own tests: S1 the new opening (Level 1, no god, no Dual Offer); S2 notice, offers, swearing, Burdens and Breaches; S3 Sworn gifts in play; S4 Favoured and Chosen; S5 Burden tests and priced breaking options. S2 and S4 start with a mock-up you approve. Old saves keep their Oath as a Sworn main Oath. <strong>S1 to S4 built 2026-12-01</strong> (D-062, D-066, D-067, D-068).</p>
<p><strong>You test:</strong> each slice&#x27;s &quot;Morgan tries&quot; line in the spec; after S2, a scripted run from a new character to a sworn Oath.</p>
<h3>Magic (D-056 to D-058; after the Oaths, before M3.5; 7 sessions, estimate)</h3>
<p>Spec: <code>docs/specs/magic.md</code> (approved 2026-11-30). One build session per slice, each with its own tests: S1 forms and sizes in fights, with <code>held</code>; S2 Talents; S3 conditions and foe elements; S4 backlash; S5 magic outside fights; S6 discoveries; S7 branches at Tier 2. S2 to S6 need only S1; S7 needs S1 and S6. S2 and S3 start with a mock-up you approve.</p>
<p><strong>You test:</strong> each slice&#x27;s &quot;Morgan tries&quot; line in the spec; after S3, a recorded fight playtest. M3.5&#x27;s skill batches are then written as element + form + size.</p>
<h3>M3.5: First content pass (2 to 3 sessions, plus canon review rounds)</h3>
<p>Canon batches for your approval (<code>canon:</code>), each a small PR:</p>
<ol><li>
Tier 1 skill lists for the 25 base classes (D-042; about 8 to 10 skills each) and their Level 10 evolution options (2 to 4 each), in batches of about 5 classes (D-044).
</li><li>
Profession skills and recipes for the first-version professions; the Tier 1 shard and item catalogue.
</li><li>
The Sunken Stair rift: floors 1 to 6, tier by depth, affinity, foes and intents, loot tables, core.
</li><li>
Cinder Ford NPCs, the rival, bounty templates, god petition templates.
</li><li>
The Unwritten path&#x27;s first steps (G-38).
</li><li>
The skill-rank form of Injury and the Injury cure, once G-18 is answered (D-009, D-039 (12)).
</li><li>
Sealed: the trace beat and its data (reviewer agent, not you). No player command takes the sealed affinity in the first version (D-012); the engine lock is a missing command, not the reveal gate, and a data test checks that no first-version loot table or shard source grants it.
</li></ol>
<p>Then the engine wiring and a full playtest from a new timeline to Tier 2, including a shard absorption and a Level 10 evolution (moved from M1&#x27;s acceptance).</p>
<p><strong>Acceptance:</strong> roadmap M3.5. <strong>You test:</strong> play to Tier 2 (D-014&#x27;s target); your notes go into <code>docs/playtests/</code> and decide what &quot;fun&quot; means here (GAME-06).</p>
<h3>Total and order</h3>
<p>M0 1 session, M1 4 to 6, M2 4 to 6, M2.5 1, M3 2 to 3, M3.5 2 to 3: about 14 to 20 sessions of agent work to the first playable version (estimate), plus your canon reviews and playtests.</p>
<h3>Risks</h3>
<ul><li>
<strong>Balance:</strong> the reward tables are guesses until M3.5 playtests. Mitigation: tables are data, and the M1e simulation checks pacing before any play.
</li><li>
<strong>Narrator obedience:</strong> the model may describe effects it never requested through tools. Mitigation: NAR-04 validator, tool-only state changes, the eval suite in M6.
</li><li>
<strong>Content volume:</strong> about 200 to 250 skills and 50 to 100 evolution options for Tier 1 alone across 25 classes (estimate: 25 × 8 to 10 skills, 25 × 2 to 4 evolutions). Mitigation: Claude drafts in batches; you approve each batch.
</li><li>
<strong>Sealed content drift:</strong> nobody human reads it. Mitigation: reviewer agent on every change; reachability tests (WLD-04).
</li><li>
<strong>Model cost:</strong> live playtests cost money per turn. Mitigation: MockClient for all automated tests; estimates before any live run.
</li></ul></section><section id="roadmap"><h2>Roadmap</h2>
<p>Each milestone is playable or testable on its own. Do not begin a milestone until the previous one meets its acceptance criteria.</p>
<h3>M0: Scaffold (1 session)</h3>
<ul><li>
<code>uv</code> project, package layout from <code>docs/BUILD_PLAN.md</code>, <code>ruff</code>, <code>mypy</code>, <code>pytest</code> configured.
</li><li>
World loader parses every lore file in <code>world/</code> (not <code>README.md</code>) and every <code>world/data/</code> table, and validates frontmatter (WLD-01).
</li><li>
<code>uv run pantheon new</code> creates an empty timeline in SQLite.
</li></ul>
<p><strong>Acceptance:</strong> all world files load; every reveal-gate path resolves to a registered flag or a state field (NAR-02); a schema test fails on a deliberately malformed file; CI-equivalent local command passes.</p>
<h3>M1.5: Thin narrator loop (first fun check, D-029)</h3>
<ul><li>
After the dice from M1: events and fold, seven narrator tools, the LLM adapter, the turn loop, character creation and CLI play on Claude Haiku 5.5 (D-032). Details: <code>docs/BUILD_PLAN.md</code>.
</li></ul>
<p><strong>Acceptance:</strong> a 10-turn scripted playtest against <code>MockClient</code> with an outage produces no invariant violations, no lost events and no unsupplied numbers; a live transcript is saved; the owner plays it and reports whether it is fun.</p>
<h3>M1.6 and M1.7: Real odds and session play</h3>
<ul><li>
M1.6 (D-036): options show the real odds of their check, and mid-story Ledger notices land where the narrator marks them. Scope in <code>docs/BUILD_PLAN.md</code>.
</li><li>
M1.7 (D-041): play in a Claude Code session, with the session as the narrator, the play guard and saves on the <code>saves</code> branch. Scope in <code>docs/BUILD_PLAN.md</code>.
</li></ul>
<h3>M1: Engine core (ENG-01 to ENG-11, OPS-05)</h3>
<ul><li>
Character model per <code>world/power_tiers.md</code>: people, class, profession, stats and free points, HP/mana/stamina, affinities, skills (rarity, rank, caps), shards, titles, Injuries.
</li><li>
Dice with seeded RNG; d100 <code>request_check</code> resolution (ENG-04, ENG-05).
</li><li>
Class offers, evolutions and Ascension Trials as data; shard absorb and fusion; overspend and Injury.
</li><li>
Event log of resolved outcomes, snapshots, replay, fork (copies turns and summaries); schema and rules versions.
</li><li>
In-world calendar and <code>advance_time</code>; reward and loot tables for XP, Standing, damage and shards, tuned to D-014 pacing.
</li><li>
Combat exchanges with enemy intents, Downed and Last Breath, Reckonings.
</li><li>
XP curve and Ascension gating.
</li><li>
CLI commands to roll checks and inspect state, without any LLM.
</li></ul>
<p><strong>Acceptance:</strong> replay equivalence holds under <code>hypothesis</code>; seeded determinism test passes; tier-gap rules covered at gaps -4 to +4; d100 outcome bands covered at their edges; engine coverage at least 90 %.</p>
<h3>M2: Narrator loop (NAR-01 to NAR-08, OPS-01 to OPS-04)</h3>
<p>Built in M1.5 to M1.7: the <code>LLMClient</code> protocol, the Anthropic adapter, <code>MockClient</code>, prompt assembly, the API loop with retry cap and fallback, the validators, character creation and session play. Remaining (D-050 to D-052):</p>
<ul><li>
M2a: odds without a menu (built in PR #25, D-050); only Hard checks or harder stop at the preview (D-051); 150 to 250 word scenes.
</li><li>
M2b: retry cap, dropped-call log and fallback turn in session play; D-050&#x27;s design in <code>pantheon play</code>.
</li><li>
M2c: <code>introduce_npc</code>, <code>introduce_location</code>, <code>offer_oath</code>, <code>test_burden</code>, <code>advance_clock</code>.
</li><li>
M2d: a first Tallyhouse bounty board and <code>record_beat</code>.
</li><li>
Status panel rendered from state (built); no streaming (D-029).
</li></ul>
<p><strong>Acceptance:</strong> a 10-turn scripted playtest on both play paths completes with no engine invariant violations; rejected tool calls are surfaced and retried at most twice; no unsupplied numeric outcomes in prose; a model outage produces a fallback turn and no lost events; a preview draws no random numbers before confirm; the owner plays a session with a fight and records the findings.</p>
<h3>M2.5: Phone page</h3>
<ul><li>
Minimal web page served locally: prose stream, text input, suggested actions, status panel rendered from state (D-015).
</li></ul>
<p><strong>Acceptance:</strong> the opening plays end to end on a phone browser on the local network.</p>
<h3>M3: Memory (MEM-01 to MEM-04)</h3>
<ul><li>
Scene and chapter summarization with stored results.
</li><li>
FTS5 retrieval for lore and NPC dossiers.
</li><li>
Token budgeting and trimming order: recent turns, then retrieved lore, then scene summaries.
</li><li>
Reveal-gate evaluator and secret-release events (NAR-02).
</li></ul>
<p><strong>Acceptance:</strong> a 60-turn playtest keeps input context at or below the configured budget; the test that scans assembled prompts for unreleased secret strings passes; the narrator recalls a fact introduced in turn 3 at turn 55.</p>
<h3>M3.5: First content pass (first playable version)</h3>
<ul><li>
The Sunken Stair as the first rift (data template: floors, tier, affinity, loot tables, core).
</li><li>
Tier 1 class skill lists and the Level 10 evolution options for the 25 base classes (D-042); profession recipes for the first-version professions.
</li><li>
One rival (D-013), Tallyhouse bounty board, the Unwritten path, god petitions, witnessed deeds and rumours.
</li><li>
The sealed affinity&#x27;s first trace (WLD-04).
</li></ul>
<p><strong>Acceptance:</strong> a playtest reaches Tier 2 from a new timeline; the sealed reviewer and the reveal-gate reachability test pass; the owner&#x27;s playtest notes are recorded.</p>
<h3>M4: Branching structure</h3>
<ul><li>
Arc skeleton format (beats with preconditions) and beat scheduler.
</li><li>
Soft guidance back to the story (owner, 2026-11-06; D-048): when the player strays, the scheduler keeps open threads that lead to planned story lines and progression in reach. A due beat or hook gets one way back in each turn&#x27;s options and closing thought, in the scene&#x27;s own terms. It is never forced and never labelled &quot;main quest&quot;, and if the player ignores it the world moves on. It replaces D-048&#x27;s prompt rule with an engine-chosen thread.
</li><li>
Global clocks and a faction tick (clocks advance on elapsed in-world time and on events).
</li><li>
Hook ledger surfaces due hooks to the narrator.
</li><li>
Oath conflict detection producing forced-choice scenes.
</li><li>
Timeline fork command in the CLI.
</li></ul>
<p><strong>Acceptance:</strong> after five turns spent off the planned threads, each turn still offers one way back to the most urgent due beat or hook; two forks from the same turn with different choices diverge in clock state and available beats; an unresolved hook from turn 5 produces a due-hook entry by its condition; an oath conflict generates a Trial or Breach decision.</p>
<h3>M5: Web UI</h3>
<ul><li>
FastAPI app, server-sent event streaming, HTMX status panel, Ledger view (character sheet), Journal view (chronicle), timeline picker with fork.
</li></ul>
<p><strong>Acceptance:</strong> playable on a phone browser on the local network; a session resumes after a server restart at the exact turn.</p>
<h3>M6: Polish and export</h3>
<ul><li>
Eval harness (section 9 of the architecture doc) with a saved scenario suite.
</li><li>
Export a timeline&#x27;s chronicle to a Markdown &quot;novelization&quot;.
</li><li>
Content settings in <code>config.toml</code> (violence level, permadeath on or off).
</li></ul>
<p><strong>Acceptance:</strong> the eval suite runs from one command and reports pass or fail per rule; export of a 60-turn timeline produces a readable chapterized document.</p>
<h3>Deferred (not scheduled)</h3>
<p>Embedding retrieval, image generation, multi-character parties, multiplayer, voice.</p></section></main>
