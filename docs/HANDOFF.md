# Handoff

Updated: 2026-12-23. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-23 **MF2.S3 Finish a vow early merged** (D-190): once the story has done the deed of a vow settled by rolls, the player may make its last roll now, for the share of the steps passed. `engine/vows.py`, tool `offer_vow_end`, tests `tests/engine/test_vow_early.py`. Rules 2026.12.77. MF2.S2 shares its pay rules and builds next. Left: the table thread updates to `main`, rereads the narrator prompt and the play skill and republishes the page; the next narrator suite run covers `offer_vow_end`.
- 2026-12-23 **MP.S3 Spells outside fights merged** (D-180): a spell can ask a river or a spirit, look ahead, or keep one harm off until a rest; one offer of the new skills for an older character with Frost, Water or Spirit awake. `engine/lasting.py`, tests `tests/engine/test_play_types_outside.py`. Rules 2026.12.76. To try it: rest with Sarina and pick a Frost skill. Left: the table thread updates to `main`, rereads the narrator prompt and the play skill and republishes the page; the next narrator suite run covers a `Lasting:` line.
- 2026-12-22 **MF.S6d Written companions merged** (D-184, PR #177): four people written in advance, met by following word of them, with a story of five steps, a choice and an ending; every companion's story now counts turns, not days. `engine/written.py`, `engine/own_story.py`, tests `tests/engine/test_written_companions.py` on made-up people. `world/companions/` is kept from the owner: give only counts. Rules 2026.12.75. Left: the table thread updates to `main`, rereads the narrator prompt and the play skill and republishes the page; the next narrator suite run covers `branch` and the warning, with a made-up person.
- 2026-12-22 **MP.S2 Stances, Water and Spirit in fights merged** (D-180, PR #184): 12 skills; on the affinity rules a new character may choose Spirit as the second affinity. `engine/effects.py` (`stance`), tests `tests/engine/test_play_types.py`, report `docs/playtests/kits-2026-12-22.md`. Rules 2026.12.74. To try it: Saltborn, affinity rules, Spirit, seed 1 offers Turn the Tide and Let the Bear In. Left: the table thread updates to `main`, rereads the play skill and republishes the page (move box too); the next narrator suite run covers a stance.

## Next

0. **MF new features** (D-161; gaps and risks in `docs/research/2026-12-22-features-worth-adding.md`): S1 titles for feats, S2 where you left off, S3 bestiary, S4 bounties and rifts, S5 people who remember, S6 companion, S7 grudges, S8 a home, S9 to S11 vows, downtime, past characters. S1 to S5, S7, S8 (the home, both builds) and S9 (vows) are merged; S6 is in four builds (`docs/specs/companion.md`): all four are merged, so MF is built and its close-out round is next. S10 (time between adventures, D-178) and S11 (past characters, D-179) are merged. **Round 2** (2026-12-22, `docs/research/2026-12-22-features-from-blind-playtests.md`): the owner kept all ten (D-185, milestone MF2 in `docs/roadmap.md`). S3 (finish a vow early, D-190) is merged. Now: S1 reasons beside the odds, S2 peaceful wins pay, a fresh thread each, starting with its form or mock-up. S4 to S10 wait until the owner has played two sittings.
0. **MP play types for Spirit, Water and Frost** (spec `docs/specs/play-types.md` approved 2026-12-22, D-180, PR #171): 20 skills, three new rules. S1 the count and Frost, S2 stances with Water and Spirit, S3 uses outside fights; all merged. The milestone closes when the owner answers round `milestone-close-mp-1` on the form inbox; round `questions-mp-strength-1` asks whether to raise the Icicle Rack and the Bear (measured options in D-180), and nothing changes before its answer. The other 16 affinities wait until the owner has played these.
0. **M4 Branching structure** (spec `docs/specs/branching.md` approved 2026-12-14, D-135, PR #120): S1 to S6 built (D-143 to D-148). M4 closed 2026-12-14 (close-out: not tedious; audit at phase end). Arc beats live in `world/arcs/`, kept from the owner like sealed canon.
0. **After the playtest answers**: the owner's own play to Tier 2 decides the Trial odds (about 45 % at a main stat of 60) and the Stair's group sizes; unspent coin waits for later content.
0. **Balance: kit2 built** (D-114, owner form kit2): skill changes for the last 11 paths, the sim guards with the skill that defends best, and a class passes when one of its paths reaches the bar for the class's primary role. Before it: kit1 (D-113, 9 paths, fixed bars in `docs/playtests/role-bars.yaml`) and tuning round 1 (D-112). Re-graded at 200 runs (`docs/playtests/roles-2026-12-03-kit2`): every path and class passes, every class wins at least 81 % (Votary lowest); Seer leads Defense, Control and Sustain. Balance now waits on the owner's playtest. Full pytest takes about 80 s here.
0. **M3 is built** (S1 to S5, D-089, D-091, D-092, D-094, D-096). The manual Windows CI run is done (run 46932978348, 2026-12-02: its Windows job passed, so FTS5 works on Windows); left: the owner's long phone session. M3.5 skills batches 1 to 4 merged (D-087, D-090, D-093, D-095); batch 5 merged (D-097); next is a skills workshop over every skill.
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
1. **Owner plays again** on the Table page once PR #56 (D-082: move rule lines, extras below choices, spell and stat descriptions, Talent card first) merges. Then M3.5.

## Open questions

- Pace: D-080 keeps foe XP (565 for 3 Tier 1 foes); measured play rate about 25 turns an hour (fight playtest). The pacing sim covers Tier 2 now (D-134).
- Reward, loot and evolution numbers are engine data to tune (G-08). What does training give (G-27)? Known gap: Attuned does not require the element's affinity (G-33 to G-35 resolved, D-064, D-118).
- Do the D-038 clock rates hold in play?
- Does run `main`'s novel read as a story (`docs/specs/polish-export.md`, M6.S3)? The owner had not read it when M6 closed (2026-12-22). The owner's phone check of the M6 pages is also open.
- D-065's first-guess numbers (training cost, short rest, which profession heals) wait for the owner's playtest.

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
- Round 1: https://claude.ai/artifact/JSEqjnAXHhNCrWkR4fXdwQ; review and round 2: https://claude.ai/artifact/RcPLtGKcnpqMVpqvQLtUtQ
- Round 3 (the System): https://claude.ai/artifact/BwmhqfG5VXYAoR2hd4QwfC
- Final plan (approved): https://claude.ai/artifact/4uyMuu6Xa6dHD2Y9fXQa1s
- Style round 1: https://claude.ai/artifact/5fnPKcTrTudPap9ozbqjTV; round 2 (approved): https://claude.ai/artifact/3yHuM5FmjjJ7Pee81qzgnc

## Decisions since the last plan update

- 2026-11-06 D-007 to D-052 in `docs/DECISIONS.md` (D-022, D-023, D-027, D-028, D-030, D-031, D-037 to D-039, D-045 Assumed).
