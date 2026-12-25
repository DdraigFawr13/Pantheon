# Handoff

Updated: 2026-12-25. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done
- 2026-12-25 **Fix: skills used with no roll outside a fight** (D-227, merged with its PR): Edge Rune and the 31 other skills with such a use crashed the turn at its preview; they now run at once. Eight weaves (Feed, Judgement and others) now say what must be true of the foe. A turn stuck on the old crash is cleared with `session abandon`. Play and table threads update to `main` and restart; the page file did not change. Healing Berries can now be eaten in a fight, one a turn on top of the move, as their text says (D-228, its own PR).
- 2026-12-25 **MF8.S7: ending a story thread and closing a rift pay XP** (D-226, RULES_VERSION 2026.12.152, merged with its PR): a thread the character ended pays 69 XP once it was open 5 turns and 161 from 20, one a turn, only when nothing else paid; a small rift pays 161 and a written one 403. Tier 1 is about 4 % shorter in the pacing simulation. The play skill and the narrator prompt changed and the Table page file did not: play and table threads update to `main` and restart. This frees MF9.S2b, which still waits for the gear list (PR 301).
- 2026-12-25 **MF8.S6: wrong or unclear cards** (D-223 "S6 as built", RULES_VERSION 2026.12.151, merged with its PR): fight choices keep their clear card while a rarer ability is on, a used one is not "ready", Cursed Circle is listed once, loot names its floor or its owner, and a pick goes when its offer changes. The Table page file changed and the play skill did not: the table thread updates to `main`, republishes the page and writes the open screen again; play threads update and restart. Browser check: project files, `pantheon-plan/tools/clear-cards/`. This frees MF9.S3, once the owner approves its page.
- 2026-12-25 **MF8.S8: the Trial in the right order** (D-223 "S8 as built", merged with its PR): `session trial` now opens a turn that shows the odds, `session go` rolls, and the result card stands below the scene. No screen offers it in a fight, and it can't be taken back. No roll changed. The Table page file, the play skill and the narrator prompt changed: the table thread updates to `main`, reads the skill again, republishes the page and writes the open screen again; play threads update, read the skill again and restart. Browser check: project files, `pantheon-plan/tools/trial-order/`. MF8.S10 (the played Trial) now waits only for MF9.S3 and its form.
- 2026-12-25 **MF8.S5: a thread left alone rests, and the narrator is told its limits first** (D-225, RULES_VERSION 2026.12.150, merged with its PR): the way back to a due thread stops after three menus until the player is back in its region; the brief and the tool texts name what the engine refuses. The narrator check for S1, S4 and S5 ran on six scenes, two of them new (`docs/playtests/eval-2026-12-25.md`): everything the three slices promised was kept; two rows fail on older matters. The play skill and the narrator prompt changed and the Table page file did not: play and table threads update to `main` and restart.
- 2026-12-25 **Growth the player can feel: approved** (D-222, `docs/specs/growth.md`, milestone MF9, round `questions-growth-1`): foes get HP, damage grows, foe blows stop growing with your HP, a gear step every three levels. S1 is built (above). S2a (gear list, PR 301) and S3a (fight page mock-up, PR 300) wait for the owner.

## Next

0. **MF7 closed 2026-12-24** (D-216, round `milestone-close-mf7-1`): not tedious; audit at phase end; its 18 choices stand. The browse page (https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK) shows the game's own cards. **Next builds**: MF8, the playtest fixes, all approved 2026-12-25 (D-223; ten slices and their order in `docs/roadmap.md` MF8), beside growth (MF9, D-222). S1 to S8 are built, and so is MF9.S1. MF5.S3 to S6 wait until the owner has played.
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
