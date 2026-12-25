# Handoff

Updated: 2026-12-25. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done
- 2026-12-25 **MV.S1: the narrator's voice as a skill, off by default** (D-235 "S1 as built", merged with its PR): `.claude/skills/adventure-narration/`, read into the prompt, the reminder and the brief by `narrator/voice.py` when `adventure_voice = true`. Off, the prompt is the same to the letter. Only the play skill's voice check was reworded; the Table page file did not change, so no thread must update. Check: `docs/playtests/eval-2026-12-25-j.md`. **Next: MV.S2** (habits check, choices, fight length) in a fresh thread, not beside MF13.S4 or another slice that edits the narrator prompt.
- 2026-12-25 **MF13.S2: the "Do this" button, and the story before the level card** (D-240 "S2 as built", merged with its PR): the box under an idea ends in "Do this", also for an idea with no roll; a level, Tier, class or Oath card stands below the scene and opens no tab, and a story's end no longer drops the level's card. No rule outcome changed, `RULES_VERSION` stays. **The Table page file changed:** the table thread updates to `main` and republishes the page, then writes the open screen again; play threads update and restart. The narrator prompt and the play skill did not change. **Next:** S4 (after the voice build) and S5a.
- 2026-12-25 **MF13.S1: clearer words on the Table page** (D-240 "S1 as built", merged with its PR): a stored spell's button says what it does, odds name their foe, a job warns before the failed roll that loses it, and small counts. No rule outcome changed, `RULES_VERSION` stays; the Table page file, the narrator prompt and the play skill did not change: play and table threads only update to `main` and restart. **Next:** S2, done.
- 2026-12-25 **MF13.S3: rules that keep their word** (D-240 "S3 as built", RULES_VERSION 2026.12.169, merged with its PR): no foe strikes in the first exchange after an ambush; `fight_move` takes `also`, the other foes the player named; a spell held or used with no roll leaves the check open in the same turn; nobody new has the first name of somebody known. The play skill, the tool descriptions and the narrator's brief changed; the narrator prompt and the Table page file did not: play and table threads update to `main`, restart and reread the skill. **No narrator check was run:** S4 changes the prompt and has the next one; one scene (`evals/rare.yaml`) has a renamed person, so its last score is no baseline.
- 2026-12-25 **MF11.S3: clues in the Journal, and written stories that pay at their end** (D-236 "S3 as built", RULES_VERSION 2026.12.168, merged with its PR): the running story leads Threads with what the character found out, past stories fold below, and an ending pays once, shows a card and changes a place for good. **The Table page file, the narrator prompt and the play skill all changed:** the table thread updates to `main`, rereads the skill and republishes the page; play threads update and restart. Narrator check: `docs/playtests/eval-2026-12-25-i.md` (two scenes; the other 29 not played on the new prompt). **Next in MF11: S4, the slow mystery**, which waits on the new narrator voice (MV.S3, D-235).

## Next

0. **MF12 closed 2026-12-25** (D-237, round `milestone-close-mf12-1`): not tedious; audit at phase end; its eighteen choices stand. **MF13, the fixes from the ordinary fighter, is approved** (D-240): S4 (not beside the voice build) and S5a can start now, each in a fresh thread; S1, S2a, S2 and S3 are done.
0. **MF7 closed 2026-12-24** (D-216, round `milestone-close-mf7-1`): not tedious; audit at phase end; its 18 choices stand. The browse page (https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK) shows the game's own cards. **MF8, the playtest fixes, closed 2026-12-25** (D-223), and so did MF9, growth (D-222). **Next builds**: MF11 and MF13 (`docs/roadmap.md`). MF5.S3 to S6 wait until the owner has played.
0. **MF3 a fated start** (D-206, D-207): S1 and S2 are built, all 19 Legendary Talents are on. The owner starts Garin and Ddraig (runs `newtest`, `MainB`) again from scratch and plays. Left: the milestone's close-out round; growth for Legendaries waits for the Talents' growth round.
0. **MT Talents** (D-197, approved 2026-12-23): all three slices are built. Left: growth gets its own form round before a character nears Tier 2.
0. **MF new features closed 2026-12-23** (D-161, S1 to S11 merged; close-out `milestone-close-mf-1`: not tedious; one audit at phase end covers MF, MP, MP2 and MP3; nothing added). Its mock-ups stay until the phase closes. **Round 2** (2026-12-22, `docs/research/2026-12-22-features-from-blind-playtests.md`): the owner kept all ten (D-185, milestone MF2 in `docs/roadmap.md`). S1 (reasons beside the odds, D-188), S2 (peaceful wins pay, D-189) and S3 (finish a vow early, D-190) are merged. S4 to S10 wait until the owner has played two sittings.
0. **After the playtest answers**: the owner's own play to Tier 2 decides the Trial odds (about 45 % at a main stat of 60) and the Stair's group sizes; unspent coin waits for later content.
0. **Balance: kit2 built** (D-114, owner form kit2): skill changes for the last 11 paths, the sim guards with the skill that defends best, and a class passes when one of its paths reaches the bar for the class's primary role. Before it: kit1 (D-113, 9 paths, fixed bars in `docs/playtests/role-bars.yaml`) and tuning round 1 (D-112). Re-graded at 200 runs (`docs/playtests/roles-2026-12-03-kit2`): every path and class passes, every class wins at least 81 % (Votary lowest); Seer leads Defense, Control and Sustain. Balance now waits on the owner's playtest.
0. **M3 is built** (S1 to S5, D-089, D-091, D-092, D-094, D-096). The manual Windows CI run is done (run 46932978348, 2026-12-02: its Windows job passed, so FTS5 works on Windows); left: the owner's long phone session. M3.5 skills batches 1 to 4 merged (D-087, D-090, D-093, D-095); batch 5 merged (D-097); next is a skills workshop over every skill.
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
1. **Owner plays again** on the Table page once PR #56 (D-082: move rule lines, extras below choices, spell and stat descriptions, Talent card first) merges. Then M3.5.

## Open questions

- Pace: D-080 keeps foe XP (565 for 3 Tier 1 foes); measured play rate about 25 turns an hour (fight playtest). The pacing sim covers Tier 2 now (D-134).
- Reward, loot and evolution numbers are engine data to tune (G-08). What does training give (G-27)? Known gap: Attuned does not require the element's affinity (G-33 to G-35 resolved, D-064, D-118).
- Do the D-038 clock rates hold in play?
- Does run `main`'s novel read as a story (`docs/specs/polish-export.md`, M6.S3)? The owner had not read it when M6 closed (2026-12-22). The owner's phone check of the M6 pages is also open.
- First guesses in the MF features wait for the owner's play: `docs/playtests/ask-after-play.md` (ask after two sittings, not before). So do D-065's numbers (training cost, short rest, which profession heals).

## Pages
- Progress page (`ledger` skill; the coordinator owns it): https://claude.ai/artifact/1yhCna2WLvDyZhvQvRSwej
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
