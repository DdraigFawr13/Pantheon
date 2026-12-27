# Handoff

Updated: 2026-12-27. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done
- 2026-12-27 **MF18.S8a: Ledger tasks are drawn, waits for the owner** (D-256 "S8a", nothing built, a draft PR; https://claude.ai/artifact/R6jmn9yw6j4LsujyoBzLj2, `mockups/ledger-tasks.html`): one big task that pays a new skill and three small ones, goal, count and reward shown first. Round `mockup-approval-ledger-tasks-1` on the form inbox. It asks for one change to the approved plan: a visible count of four big deeds in place of a growing chance. **Next:** the owner's answer, before S5; then S8b after S6b and S5.
- 2026-12-27 **MF18.S7a: skills that grow the way you use them, approved** (D-258, `docs/specs/skill-growth.md`, docs only, merged with its PR): 13 ways shared by all skills, three offered after 5 and 15 successful uses, tested with and without the new Talents. Every recommendation picked, nothing vetoed. The owner added ways that only one affinity's skills can take: S7d designs them, S7e builds them. **Next: S7b once S1 is in, not beside S3b;** S7d waits on nothing. For S2 or S3b: Ghost Form stops with an error after Loose Magic beats its target (in the report).
- 2026-12-27 **MF11.S4: the slow mystery is in the game** (D-236 "S4 as built", rules 2026.12.202, merged with its PR): asked for in Cinder Ford or Brannock from Level 4, about three sittings, no fight needed, no roll before a clue. Its text is kept from the owner. Three scenes told by fresh narrators held. Table threads update to `main` and restart. **Next: MF11.S5, a blind playtest of it, in a fresh thread.**
- 2026-12-27 **MF18 approved: levels, spells and Talents that feel like a LitRPG** (D-256, `docs/specs/levels-spells-talents.md`, PR 454, docs only): every recommendation picked, nothing vetoed. **Next: S1 (what a spell costs), then S2 and S4;** S3a, S6a, S7a and S8a come back to the owner with a form or a mock-up. Reading page: https://claude.ai/artifact/PhZqxWKpuE3XEBy4v5mpS8.
- 2026-12-27 **One voice for every game: MV.S3 is closed** (D-235 "The plainer voice for every game", no game rule changed, merged with its PR): the owner picked today's voice, made plainer ("Plain talk", PR 453). The `adventure-narration` skill, `session set voice` and `--voice` are gone; `prompts/narrator.md` is the voice's home. `MainF` follows by itself from its next scene. Each god's way of talking (`prompts/gods.md`) now reaches every game. Table threads update to `main`, reread the play skill and `session prompt`. **Next:** MV.S4 (the owner's copy), free to start.

## Next

0. **Faster turns** (D-252, milestone MF17, `docs/specs/faster-turns.md`): **all four slices are built, and S5 (fewer refused saves).** The table thread updates to `main`, rereads the play skill and republishes the page once more. **Next: time the live page after the owner has played on it;** then the owner decides on an app, and MF17 gets its close-out round.
0. **MF12 closed 2026-12-25** (D-237, round `milestone-close-mf12-1`): not tedious; audit at phase end; its eighteen choices stand. **MF13, the fixes from the ordinary fighter, closed 2026-12-25** (D-240, round `milestone-close-mf13-1`): not tedious; audit at phase end; its sixteen choices stand. **MF14, the fixes from the rule bender and the phone player, closed 2026-12-26** (D-242, round `milestone-close-mf14-1`): not tedious; audit at phase end; its fifteen choices stand. **MF15, the new affinities, closed 2026-12-26** (D-247, round `milestone-close-mf15-1`): audit at phase end; its six choices stand; on whether it was tedious the owner said only "Everything looks good to me". **MF16, clever skills, closed 2026-12-26** (D-251): audit at phase end; the same words on tedious. **Next: the three kits above once answered, MF17's timing, MV.S4, MF11.S4, and the playtests left** (`docs/roadmap.md` "Next playtests"; the rule bender and the phone player are done).
0. **MF7 closed 2026-12-24** (D-216, round `milestone-close-mf7-1`): not tedious; audit at phase end; its 18 choices stand. The browse page (https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK) shows the game's own cards. **MF8, the playtest fixes, closed 2026-12-25** (D-223), and so did MF9, growth (D-222). **Next builds**: MF11 (`docs/roadmap.md`). MF5.S3 to S6 wait until the owner has played.
0. **MF3 a fated start** (D-206, D-207): S1 and S2 are built, all 19 Legendary Talents are on. The owner starts Garin and Ddraig (runs `newtest`, `MainB`) again from scratch and plays. Left: the milestone's close-out round; growth for Legendaries waits for the Talents' growth round.
0. **MT Talents** (D-197, approved 2026-12-23): all three slices are built. Left: growth gets its own form round before a character nears Tier 2.
0. **After the playtest answers**: the owner's own play to Tier 2 decides the Trial odds (about 45 % at a main stat of 60) and the Stair's group sizes; unspent coin waits for later content.
0. **Balance: kit2 built** (D-114, owner form kit2): skill changes for the last 11 paths, the sim guards with the skill that defends best, and a class passes when one of its paths reaches the bar for the class's primary role. Before it: kit1 (D-113, 9 paths, fixed bars in `docs/playtests/role-bars.yaml`) and tuning round 1 (D-112). Re-graded at 200 runs (`docs/playtests/roles-2026-12-03-kit2`): every path and class passes, every class wins at least 81 % (Votary lowest); Seer leads Defense, Control and Sustain. Balance now waits on the owner's playtest.
0. **M3 is built** (S1 to S5, D-089, D-091, D-092, D-094, D-096). The manual Windows CI run is done (run 46932978348, 2026-12-02: its Windows job passed, so FTS5 works on Windows); left: the owner's long phone session. M3.5 skills batches 1 to 4 merged (D-087, D-090, D-093, D-095); batch 5 merged (D-097); next is a skills workshop over every skill.
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
2. **Skill designs and reworks start at `docs/specs/skill-design.md`** (D-253, built 2026-12-26 and merged with its PR, tools and docs only). Its `fight` command plays a design's paths. Left: time the first real design whole; practice ones took about 7 min 30 s against 13 min 30 s before.

## Open questions

- Pace: D-080 keeps foe XP (565 for 3 Tier 1 foes); measured play rate about 25 turns an hour (fight playtest). The pacing sim covers Tier 2 now (D-134).
- Reward, loot and evolution numbers are engine data to tune (G-08). What does training give (G-27)? Known gap: Attuned does not require the element's affinity (G-33 to G-35 resolved, D-064, D-118).
- Do the D-038 clock rates hold in play?
- Does run `main`'s novel read as a story (`docs/specs/polish-export.md`, M6.S3)? The owner had not read it when M6 closed (2026-12-22). The owner's phone check of the M6 pages is also open.
- First guesses in the MF features wait for the owner's play: `docs/playtests/ask-after-play.md` (ask after two sittings, not before). So do D-065's numbers (training cost, short rest, which profession heals).

## Pages
- Progress page (`ledger` skill; the coordinator owns it; every track and row shows its plan number, AGENTS.md, 2026-12-26): https://claude.ai/artifact/1yhCna2WLvDyZhvQvRSwej
- Form inbox: https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT (title "Pantheon forms"; every new round goes here, WS-03).
- Plan (D-018): https://claude.ai/artifact/HkerL2UNT7oeQcFPW2dZmy, republish whenever the plan or roadmap changes.
- Chronicle (D-054): https://claude.ai/artifact/38YWQkoJp5EMmx7UDXVU2W, republish with the `/chronicle` skill after play.

## Design forms (owner's answers live in each page's database)

- M2.5 phone page (approved, D-069; collection `m25form`): https://claude.ai/artifact/VPbDZofQJm1BGX6mDrvoe1.
- Magic (D-056): round 1 https://claude.ai/artifact/XdSjaT6p9n6NaRSkGdQ989, round 2 https://claude.ai/artifact/AFzkN7dokoG6XfD67jsfx9, review https://claude.ai/artifact/WAczHUTtro8c2wJrFVD4V3, final (approved) https://claude.ai/artifact/Cqd5H3ujiTYAzgXRmwRL14, spec approval https://claude.ai/artifact/WrEmUa9VA62Kcv6RPieiPV (approved, D-058).
- Oath S1 canon wording (approved, D-062): https://claude.ai/artifact/DuXJkPZL8sKy8VtaQ2Tqbu
- Oath S2 mock-up https://claude.ai/artifact/WMjwajnmjpW78VAoHfCq8v, approval form https://claude.ai/artifact/R7DEesy53PzsFNCdkoyx87 (approved, D-066); Oath S4 mock-up https://claude.ai/artifact/Svo87pimxQJTfndiwBjT9w, approval form https://claude.ai/artifact/Nvmkw9Nxz8tqhLN13hyFxN (approved, D-068)
- Oaths (D-059): round 1 https://claude.ai/artifact/RbMcZNsWk8x6KKEkyunjw7, round 2 https://claude.ai/artifact/CtPKTDpKjTjKdFVBw9vXB1, gifts https://claude.ai/artifact/BAT9cyeDapfY3eb8bymjiu, final plan https://claude.ai/artifact/SRmHscWjv5hDxyfDUNzxqR, spec approval https://claude.ai/artifact/PxBrcbqQp1EbadVBt2YjvH (approved, D-060).
- M2 round 1: https://claude.ai/artifact/S1M8kTeHdi6pX1njM7FXvA; review and round 2 (approved in chat): https://claude.ai/artifact/LcHA2Zu4vbVaX4jYuhdBEP
- Round 1: https://claude.ai/artifact/JSEqjnAXHhNCrWkR4fXdwQ; review and round 2: https://claude.ai/artifact/RcPLtGKcnpqMVpqvQLtUtQ. Round 3 (the System): https://claude.ai/artifact/BwmhqfG5VXYAoR2hd4QwfC
- Final plan (approved): https://claude.ai/artifact/4uyMuu6Xa6dHD2Y9fXQa1s
- Style round 1: https://claude.ai/artifact/5fnPKcTrTudPap9ozbqjTV; round 2 (approved): https://claude.ai/artifact/3yHuM5FmjjJ7Pee81qzgnc

## Decisions since the last plan update

- 2026-11-06 D-007 to D-052 in `docs/DECISIONS.md` (D-022, D-023, D-027, D-028, D-030, D-031, D-037 to D-039, D-045 Assumed).
