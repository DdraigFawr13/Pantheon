# Handoff

Updated: 2026-12-26. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done
- 2026-12-26 **MF16 drafts of the copies** (D-251, docs only, each merged with its PR), as `docs/specs/varied-skills/s<n>.md` and `.yaml`; no fight played with them yet but S6a's, S8a's, S10a's and S13a's, and **every b half waits** for MF16.S2 and S3 and measures first. **S6a:** of 32 Common Flame, Frost, Water, Storm and Wind copies, 23 get a rule of their own (22 played, prototype `s6_rules.py`), 2 become outside-only, 4 stay and 3 are retired; Tailwind needs a new hook, and Ebb and four other wards get weaker. **S7a:** of 31 Common Stone, Iron, Growth and Beast copies, 27 get a rule of their own and 4 stay; its spec lists what the engine lacks. **S8a:** of 40 Common Life, Death, Blood, Light and Spirit copies, 33 get a rule of their own, 5 stay and 2 are retired; played with `s8_rules.py`; seven skills need a new hook, Spirit Guide's and Radiant Edge's the largest. **S9a:** of 34 Common Mind, Song, Shadow, Binding and Space copies, 26 get a rule of their own, 5 stay and 3 are retired; five skills need a small hook first. **S10a:** a rule each for the 19 Common weapon moves and skills without an affinity, 15 of them played with the prototype `s10_rules.py` (Brace is nearest the 97 % line); Back Way must open a fight again, five others need a smaller hook. **S11a:** a rule each for the 26 rarer Flame, Storm, Wind and Iron ones. **S12a:** a rule each for the 30 rarer Stone, Growth, Beast, Life, Death and Light ones; four new hooks first. **S13a:** a rule each for the 20 rarer Blood, Mind, Song, Shadow, Binding, Space, Spirit and joined ones, all played with `s13_rules.py` and none needing a new hook; Tripping Rope is over the 97 % line (99, as today) and must be turned down. **S14a:** a rule each for the 23 rarer weapon moves, 18 of them played (none over the line); a set number of hits and a price that changes need new hooks.
- 2026-12-26 **MF15.S0: groundwork for the eight new affinities, built** (D-247 "S0 as built", RULES_VERSION stays, merged with its PR): each has files of its own, closed until its build opens it. **Builders read `docs/specs/new-affinities.md` first.** The owner approved all the mix names (round `questions-new-mix-names-1`, closed).
- 2026-12-26 **Varied and clever skills approved** (D-251, docs only, merged with its PR 393): the owner took every recommendation, saved on round `questions-varied-skills-1` (closed). Milestone **MF16** in `docs/roadmap.md`: tricks in fights, a line on every card, 16 better rules in the new affinities, and 255 copies (`docs/specs/varied-skills-copies.md`). **May start now, docs only:** S1 (tricks spec), S5 (better rules), S6a to S14a (drafts of the copies). **Builds:** S2 and S3 after MF15.S0, then the affinities and the copies side by side.
- 2026-12-26 **MF15 designs approved and merged** (docs only, every recommendation stands): S3a Arcane (PR 391, `docs/specs/affinity-arcane.md`), S4a Poison (PR 389, `affinity-poison.md`), S5a Sand (PR 388, `affinity-sand.md`), S6a Illusion (D-248, PR 386, `affinity-illusion.md`). **Their builds (S3b to S6b) wait** for S0, MF16.S2 and S3, and all but Poison for MF16.S5 (D-251).
- 2026-12-26 **Eight new affinities planned** (D-247, milestone MF15, docs only): Force, Arcane, Poison, Sand, Illusion, Conjuring, Summoning and Time, and any affinity at the start. **S0 and S1 are built.** S2a Force and S9a Time: approved, `docs/specs/affinity-force.md` and `affinity-time.md`; S2b and S9b wait for MF16.S2, S3 and S5 too. S7a Conjuring and S8a Summoning: approved, `docs/specs/affinity-conjuring-summoning.md`; S7b and S8b wait for MF16.S2 and S3 too.

## Next

0. **Faster turns approved** (D-252, milestone MF17 in `docs/roadmap.md`, `docs/specs/faster-turns.md`, merged with its PR 396; round closed): no refactor. **S1 (one command for each tap) may start now,** then S2 (a new character in two sends). S3 goes with MF16.S4; S4 (result first, in fights) after S1. Tricks add no step to a turn.
0. **MF12 closed 2026-12-25** (D-237, round `milestone-close-mf12-1`): not tedious; audit at phase end; its eighteen choices stand. **MF13, the fixes from the ordinary fighter, closed 2026-12-25** (D-240, round `milestone-close-mf13-1`): not tedious; audit at phase end; its sixteen choices stand. **MF14, the fixes from the rule bender and the phone player, closed 2026-12-26** (D-242, round `milestone-close-mf14-1`): not tedious; audit at phase end; its fifteen choices stand. **Next: MF15 and MF16 (above), the owner's sittings in `MainF` (MV.S3), MF11, and the playtests left** (`docs/roadmap.md` "Next playtests"; the rule bender and the phone player are done).
0. **MF7 closed 2026-12-24** (D-216, round `milestone-close-mf7-1`): not tedious; audit at phase end; its 18 choices stand. The browse page (https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK) shows the game's own cards. **MF8, the playtest fixes, closed 2026-12-25** (D-223), and so did MF9, growth (D-222). **Next builds**: MF11 (`docs/roadmap.md`). MF5.S3 to S6 wait until the owner has played.
0. **MF3 a fated start** (D-206, D-207): S1 and S2 are built, all 19 Legendary Talents are on. The owner starts Garin and Ddraig (runs `newtest`, `MainB`) again from scratch and plays. Left: the milestone's close-out round; growth for Legendaries waits for the Talents' growth round.
0. **MT Talents** (D-197, approved 2026-12-23): all three slices are built. Left: growth gets its own form round before a character nears Tier 2.
0. **MF new features closed 2026-12-23** (D-161, S1 to S11 merged; close-out `milestone-close-mf-1`: not tedious; one audit at phase end covers MF, MP, MP2 and MP3; nothing added). Its mock-ups stay until the phase closes. **Round 2** (2026-12-22, `docs/research/2026-12-22-features-from-blind-playtests.md`): the owner kept all ten (D-185, milestone MF2 in `docs/roadmap.md`). S1 (reasons beside the odds, D-188), S2 (peaceful wins pay, D-189) and S3 (finish a vow early, D-190) are merged. S4 to S10 wait until the owner has played two sittings.
0. **After the playtest answers**: the owner's own play to Tier 2 decides the Trial odds (about 45 % at a main stat of 60) and the Stair's group sizes; unspent coin waits for later content.
0. **Balance: kit2 built** (D-114, owner form kit2): skill changes for the last 11 paths, the sim guards with the skill that defends best, and a class passes when one of its paths reaches the bar for the class's primary role. Before it: kit1 (D-113, 9 paths, fixed bars in `docs/playtests/role-bars.yaml`) and tuning round 1 (D-112). Re-graded at 200 runs (`docs/playtests/roles-2026-12-03-kit2`): every path and class passes, every class wins at least 81 % (Votary lowest); Seer leads Defense, Control and Sustain. Balance now waits on the owner's playtest.
0. **M3 is built** (S1 to S5, D-089, D-091, D-092, D-094, D-096). The manual Windows CI run is done (run 46932978348, 2026-12-02: its Windows job passed, so FTS5 works on Windows); left: the owner's long phone session. M3.5 skills batches 1 to 4 merged (D-087, D-090, D-093, D-095); batch 5 merged (D-097); next is a skills workshop over every skill.
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
1. **Owner plays again** on the Table page once PR #56 (D-082: move rule lines, extras below choices, spell and stat descriptions, Talent card first) merges. Then M3.5.
2. **Skill designs and reworks start at `docs/specs/skill-design.md`** (D-253, built 2026-12-26 and merged with its PR, tools and docs only). Left: name the fight test in its step 4 once `scripts/skill_lab.py` is merged, and time the first real batch whole.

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
