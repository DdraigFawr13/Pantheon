# Handoff

Updated: 2026-12-25. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done
- 2026-12-25 **MF11.S3a: a mock-up of the Journal's story lines and the end card, approved, not built** (D-236 "S3a", merged with its PR): https://claude.ai/artifact/CNbhgQQpWz2Y8iHwxW5SmD. Mock-up and docs only: no thread must update. **Next: MF11.S3** builds it in a fresh thread; nothing holds it (MF11.S2 and MF9.S5 are merged).
- 2026-12-25 **MF12.S5a: crafting worth using, specified and approved, not built** (D-238, `docs/specs/crafting.md`, merged with its PR): buying as you work in a town, a use for what foes leave, and crafters who improve their own weapon or armour. The owner took all three recommendations, no veto, no change. Docs only: no thread must update. **Next: MF12.S5b** in a fresh thread; it waits on nothing. S5c after it.
- 2026-12-25 **MF8.S10b: a Trial can be fought** (D-233 "S10b as built", RULES_VERSION 2026.12.164, merged with its PR): at the opening the player can fight one elite foe of the next Tier in place of the scene. The plain character with found gear wins 46.8 in 100 in 5.8 turns (goal 40 to 60, 4 to 8). After a near miss the foe starts at 65 % HP, since 75 % made no difference. The Table page file, the narrator prompt and the play skill changed: the table thread updates to `main`, restarts, rereads the skill, republishes the page and writes the open screen again; play threads update, restart and reread the skill. It is the last slice of MF8. Its end was then played by a live narrator, a win and a near miss, and two wording faults were fixed (`docs/playtests/eval-2026-12-25-f.md`): play and table threads update to `main` and restart. **MF8 closed 2026-12-25** (round `milestone-close-mf8-1`: not tedious; audit at phase end; its fourteen choices stand, the 65 % too, D-223).
- 2026-12-25 **MF12.S4: the second move in the same turn, and days in bed as a full rest** (D-237 "S4 as built", RULES_VERSION 2026.12.163, merged with its PR): when the player names both moves, one turn takes both; when not, they are asked before the foes strike. Three days with a healer end in a full rest, so a second Trial can follow. The narrator prompt and the play skill changed, the Table page file did not: play and table threads update to `main`, restart and reread the skill. Narrator check: `docs/playtests/eval-2026-12-25-e.md`. **Next in MF12:** S5b and S6.
- 2026-12-25 **MF9.S5: levels that can be felt** (D-222 "S5 as built", RULES_VERSION 2026.12.162, merged with its PR): foe HP and what a level adds to a hit were tuned as a pair (4, 7 or 10 a level by tier), so with found gear every third level shortens a fight. Every kit, class build, Talent and rarer skill was run again (reports of 2026-12-25 in `docs/playtests/`); one Legendary Talent was turned down. The Table page file, the narrator prompt and the play skill did not change: play and table threads update to `main` and restart. **MF9 closed 2026-12-25** (round `milestone-close-mf9-1`): not tedious; audit at phase end; its seven choices stand. **Freed:** MF8.S10b, MF12.S4, S5 and S6a.
- 2026-12-25 **MF11.S2: a written story asks, holds its place and always ends** (D-236 "S2 as built", RULES_VERSION 2026.12.161, merged with its PR): it starts from a place, only on the player's yes; one runs at a time; a step closes on a roll, a won fight or the player's own words; it ends whatever fails, and asks when left alone. The story already in the game is repaired, and saves partway through it go on. The Table page file, the narrator prompt and the play skill changed: the table thread updates to `main`, restarts, rereads the skill, republishes the page and writes the open screen again; play threads update, restart and reread the skill. Narrator check: `docs/playtests/eval-2026-12-25-d.md`. **Next: MF11.S3** (truths, pay, the Journal), after S3a's approval and MF9.S5.

## Next

0. **MF12.S6 can start** (high stats outside fights; D-239, `docs/specs/outside-odds.md`, approved 2026-12-25 with one change: nobody fails a basic task). One PR in a fresh thread; it moves RULES_VERSION and changes the narrator prompt and the play skill.
0. **MF7 closed 2026-12-24** (D-216, round `milestone-close-mf7-1`): not tedious; audit at phase end; its 18 choices stand. The browse page (https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK) shows the game's own cards. **MF8, the playtest fixes, closed 2026-12-25** (D-223), and so did MF9, growth (D-222). **Next builds**: MF11 and MF12 (`docs/roadmap.md`). MF5.S3 to S6 wait until the owner has played.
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
- 2026-12-25 **One narrator voice: second try is with the owner, not built** (D-235 Proposed, `docs/specs/narrator-voice.md`, `docs/research/2026-12-25-narrator-voice.md`, draft PR 330): the owner liked none of the first voices and wants top LitRPG style, no AI-sounding metaphors, not flowery, not bare. Three new voices played and blind read; straight LitRPG and in between are a toss-up, so none is suggested. A rewrite against dry closing one-liners cut them by 28 % (straight) and 42 % (in between), about one a scene left; the page shows the rewritten passages and says so. **Waits on the owner:** round `questions-voice-2` (page https://claude.ai/artifact/5yjmzHTr8VVyEBueMtk22g). Then MV.S1 (the skill and the prompt) in a fresh thread.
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
