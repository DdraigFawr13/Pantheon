# Handoff

Updated: 2026-12-26. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done
- 2026-12-26 **MF15.S0: groundwork for the eight new affinities, built** (D-247 "S0 as built", RULES_VERSION stays, merged with its PR): each has files of its own, closed until its build opens it. **Builders read `docs/specs/new-affinities.md` first.** 91 mix names are on the form inbox for vetoes (round `questions-new-mix-names-1`; nothing waits on it).
- 2026-12-26 **MF15.S4a Poison designed and approved** (docs only, `docs/specs/affinity-poison.md`, merged with its PR). **Not to be built yet:** S4b waits for S0, S1 and the review of varied and clever skills, which may change the design.
- 2026-12-26 **MF15.S5a Sand designed and approved** (docs only, `docs/specs/affinity-sand.md`, merged with its PR): every recommendation stands. **Not to be built yet:** S5b waits for S0, S1 and the outcome of the owner's review of varied and clever skills, which may change the design.
- 2026-12-26 **Eight new affinities planned** (D-247, milestone MF15, docs only): Force, Arcane, Poison, Sand, Illusion, Conjuring, Summoning and Time, and any affinity at the start. **Next: S0 (groundwork), S1 (the longer lists) and every content form may run at once; builds wait for S0 and S1.** S2a Force and S9a Time: approved, `docs/specs/affinity-force.md` and `affinity-time.md`; S2b and S9b wait for the review of varied, clever skills too. S7a Conjuring and S8a Summoning: approved, `docs/specs/affinity-conjuring-summoning.md`; S7b and S8b wait for that review too.
- 2026-12-26 **Reroll affinities, Talents and skills apart, built** (D-246, the owner's ask, RULES_VERSION stays, merged with its PR): each has its own button until the opening begins, and new affinities keep the Talents in view. **The Table page file, the game's screens and the play skill changed** (`Pantheon remake: <n> of <id>; talents <t>`): the table thread updates to `main`, restarts, rereads the skill, republishes the page and writes the open screen again. A character waiting on its picks keeps its roll. Browser check: `tools/reroll-parts/` in the project files.
- 2026-12-26 **Reroll the starting skills on their own, built** (D-245, the owner's ask, RULES_VERSION stays, merged with its PR): each starting skill pick shows the affinity's other skills three at a time. **The Table page file and the game's screens changed:** the table thread updates to `main`, restarts, republishes the page and writes the open screen again. A character waiting on its picks keeps them all.
- 2026-12-26 **A Reroll button for a new character, built** (D-244, the owner's ask, RULES_VERSION stays, merged with its PR): until the opening begins, the page looks through 20 rerolls with no wait and sends only the one taken (`session remake`). **The Table page file, the play skill and the session steps changed:** the table thread updates to `main`, restarts, rereads the skill, republishes the page and writes the open screen again. A character made before this gets the button once it is made again with the same choices and seed.
- 2026-12-26 **MF14.S8: the fuller "Where you left off" card and the Carried list, built** (D-242 "S8 as built", RULES_VERSION stays, merged with its PR): after a break the card always shows, with the moment, who is there and what is new, as one line in a fight or over an odds card; story things stand first under Carried. **Only the Table page file changed:** the table thread updates to `main`, republishes the page and writes the open screen again. Browser check: `tools/left-off-card/` in the project files. **MF14 is all built. Next: the owner answers `milestone-close-mf14-1` on the form inbox.**
- 2026-12-26 **MF15.S3a Arcane designed and approved** (D-247, docs only, `docs/specs/affinity-arcane.md`, merged with its PR 391): every recommendation stands. **S3b waits** for S0, S1 and the outcome of the review of varied and clever skills, which these skills go through first.
- 2026-12-26 **MF15.S6a Illusion designed and approved** (D-248, PR 386, docs only, `docs/specs/affinity-illusion.md`): nothing cut. **S6b waits** for S0, S1 and the outcome of the review "Make skills varied and clever", which these skills go through first (owner).

## Next

0. **MF12 closed 2026-12-25** (D-237, round `milestone-close-mf12-1`): not tedious; audit at phase end; its eighteen choices stand. **MF13, the fixes from the ordinary fighter, closed 2026-12-25** (D-240, round `milestone-close-mf13-1`): not tedious; audit at phase end; its sixteen choices stand. **Next: MF14's close-out round (D-242), the owner's sittings in `MainF` (MV.S3), MF11, and the playtests left** (`docs/roadmap.md` "Next playtests"; the rule bender and the phone player are done).
0. **MF7 closed 2026-12-24** (D-216, round `milestone-close-mf7-1`): not tedious; audit at phase end; its 18 choices stand. The browse page (https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK) shows the game's own cards. **MF8, the playtest fixes, closed 2026-12-25** (D-223), and so did MF9, growth (D-222). **Next builds**: MF11 (`docs/roadmap.md`). MF5.S3 to S6 wait until the owner has played.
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
