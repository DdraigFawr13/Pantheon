# Handoff

Updated: 2026-12-04. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-04 **Tier 2 class skills, batch 2, drafted** (D-129 Proposed, draft PR on `claude/project-thread-h11jll`): 60 skills for the Warden, Reaver, Wayfinder, Cantor and Arcanist, every Rare with a Rare-only kind; canon built from `pantheon-plan/tools/t2s2-draft.json`. Waits on owner form `t2s2` https://claude.ai/artifact/AAbVpqTBoKyNr2WEuhBpB6 (phrase "tier 2 batch 2 done"); then apply answers with `t2-build.py`, accept D-129, merge. `RULES_VERSION` 2026.12.31.
- 2026-12-04 **Tier 2 class skills, batch 1** (PR #112, D-128, owner forms `t2s1`, `t2s1b`, `t2s1r`, all as recommended): skills carry `tier` and may name an `evolution`; Tier 2 offers come from Tier 2 lists. Owner form `t2s1b` added 7 Rare-only effect kinds (detonate, execute, steal, trigger, field, summon, overdrive): every Rare skill uses one. 67 skills for the Sellsword, Cutpurse, Elementalist, Votary and Hexer. `RULES_VERSION` 2026.12.30. Next: batch 2 (Warden, Reaver, Wayfinder, Cantor, Arcanist).
- 2026-12-03 **Cinder Ford people, the rival and god petitions** (D-124, owner form `ford1`, all as recommended): 8 townsfolk in `regions.yaml` notables (met through `introduce_npc`), 42 petition templates (`petitions.yaml`, 10-day gap), the rival (`rival.yaml`, `engine/rival.py`: class at the profession, Level by days within 2, 3 scenes, rumours every 10 days, no fight before Tier 2). `RULES_VERSION` 2026.12.26. Owner wants few spoilers: report these by count only.
- 2026-12-03 **Professions and shards canon built (M3.5 item 2)** (D-123, owner form `prof1`): 24 recipes, gathering, 15 perks in `world/data/crafts.yaml`; 49 items (materials, goods, fine versions) with draughts and charms; skill fragments, the fused-skill pick, `buy_shard`, Uncommon skill shards from cores and elites. `session fuse|pick|absorb`. Tests `tests/engine/test_professions_canon.py`. `RULES_VERSION` 2026.12.25.
- 2026-12-03 **First sealed trace built (M3.5 item 7)** (D-120, Assumed): the engine readies the trace beat on the first done bounty in the Ford Reaches, the narrator gets it as due material, `record_beat` marks it seen; absorbing an unlisted affinity is refused. Reviewer agent: pass with fixes, fixes made; one later-build note in D-120 (5). Tests `tests/engine/test_sealed_trace.py`. `RULES_VERSION` 2026.12.22. Next: foe Codex lines on the Table page.
- 2026-12-04 **Level 10 evolutions batch 5, the last** (D-127, owner forms `evo5` https://claude.ai/artifact/DiSCu2PBPazdUoK4Sg28yv and `evo5b` https://claude.ai/artifact/PsGkC4rDmcavhKoWRKLhKw): 15 evolved classes for the Wildkin, Skinchanger, Hearthwright, Runesmith and Gearwright; every base class now has Level 10 evolutions (D-117, D-122, D-125, D-126 before it). `RULES_VERSION` 2026.12.29. Tests `tests/engine/test_evolutions_d127.py`. Next (owner's pick on `evo5`): Tier 2 skills, then the playtest to Tier 2.
- Earlier: Level 10 evolutions batch 4 (D-126, PR #110), batch 3 (D-125, PR #108), batch 2 (D-122, PR #105), the Unwritten path (D-119, PR #101), Professions engine (D-121, PR #104), the Sunken Stair canon (D-118, PR #100), Level 10 evolutions batch 1 (D-117, PR #99), skill-rank Injury (D-115, PR #97), Rift engine (D-116, PR #98), Skills rework S8 (D-108), S7 (D-107), S6 (D-105), S4b (D-106) and S1 (D-100), Tier 1 skills batch 5 (D-097), the owner's fight playtest (D-080), M3 memory S4 (PR #71), S3 (PR #69) and S2 (D-091) and S1 (PR #66), Skills batches 3 (PR #70), 2 (PR #67) and 1 (PR #64), Water (PR #65), memory spec (PR #63), Phone page S1 (PR #62), D-082 to D-084, fight tuning (PR #57), Magic S1 to S7 (PR #46 to #52), Oath S1 to S5, the canon engine slice, PR #34 to #36 and the Oath rethink: `docs/archive/handoff-2026-12.md`.

## Next

0. **Balance: kit2 built** (D-114, owner form kit2): skill changes for the last 11 paths, the sim guards with the skill that defends best, and a class passes when one of its paths reaches the bar for the class's primary role. Before it: kit1 (D-113, 9 paths, fixed bars in `docs/playtests/role-bars.yaml`) and tuning round 1 (D-112). Re-graded at 200 runs (`docs/playtests/roles-2026-12-03-kit2`): every path and class passes, every class wins at least 81 % (Votary lowest); Seer leads Defense, Control and Sustain. Balance now waits on the owner's playtest. Full pytest takes about 80 s here.
0. **M3 is built** (S1 to S5, D-089, D-091, D-092, D-094, D-096). The manual Windows CI run is done (run 46932978348, 2026-12-02: its Windows job passed, so FTS5 works on Windows); left: the owner's long phone session. M3.5 skills batches 1 to 4 merged (D-087, D-090, D-093, D-095); batch 5 merged (D-097); next is a skills workshop over every skill.
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
1. **Owner plays again** on the Table page once PR #56 (D-082: move rule lines, extras below choices, spell and stat descriptions, Talent card first) merges. Then M3.5.
2. Known gaps: foe tables (G-33), more Tier 1 items (G-34), Codex descriptions (G-35); Attuned does not require the element's affinity.

## Open questions

- Pace: D-080 keeps foe XP (565 for 3 Tier 1 foes); measured play rate about 25 turns an hour (fight playtest). Rerun the pacing sim with it.
- Reward, loot and evolution numbers are engine data to tune (G-08). What does training give (G-27)?
- Do the D-038 clock rates hold in play?
- D-065's first-guess numbers (training cost, short rest, which profession heals) wait for the owner's playtest.

## Pages

- Plan (D-018): https://claude.ai/artifact/HkerL2UNT7oeQcFPW2dZmy, republish whenever the plan or roadmap changes.
- Chronicle (D-054): https://claude.ai/artifact/38YWQkoJp5EMmx7UDXVU2W, republish with the `/chronicle` skill after play.

## Design forms (owner's answers live in each page's database)

- M2.5 phone page (approved, D-069; collection `m25form`): https://claude.ai/artifact/VPbDZofQJm1BGX6mDrvoe1.
- Magic (D-056): round 1 https://claude.ai/artifact/XdSjaT6p9n6NaRSkGdQ989, round 2 https://claude.ai/artifact/AFzkN7dokoG6XfD67jsfx9, review https://claude.ai/artifact/WAczHUTtro8c2wJrFVD4V3, final (approved) https://claude.ai/artifact/Cqd5H3ujiTYAzgXRmwRL14, spec approval https://claude.ai/artifact/WrEmUa9VA62Kcv6RPieiPV (approved, D-058).
- Oath S1 canon wording (approved, D-062): https://claude.ai/artifact/DuXJkPZL8sKy8VtaQ2Tqbu
- Oath S2 mock-up https://claude.ai/artifact/WMjwajnmjpW78VAoHfCq8v, approval form https://claude.ai/artifact/R7DEesy53PzsFNCdkoyx87 (approved, D-066)
- Oath S4 mock-up https://claude.ai/artifact/Svo87pimxQJTfndiwBjT9w, approval form https://claude.ai/artifact/Nvmkw9Nxz8tqhLN13hyFxN (approved, D-068)
- Oaths (D-059): round 1 https://claude.ai/artifact/RbMcZNsWk8x6KKEkyunjw7, round 2 https://claude.ai/artifact/CtPKTDpKjTjKdFVBw9vXB1, gifts https://claude.ai/artifact/BAT9cyeDapfY3eb8bymjiu, final plan https://claude.ai/artifact/SRmHscWjv5hDxyfDUNzxqR, spec approval https://claude.ai/artifact/PxBrcbqQp1EbadVBt2YjvH (approved, D-060).
- M2 round 1: https://claude.ai/artifact/S1M8kTeHdi6pX1njM7FXvA
- M2 review and round 2 (approved in chat): https://claude.ai/artifact/LcHA2Zu4vbVaX4jYuhdBEP
- Round 1: https://claude.ai/artifact/JSEqjnAXHhNCrWkR4fXdwQ
- Review and round 2: https://claude.ai/artifact/RcPLtGKcnpqMVpqvQLtUtQ
- Round 3 (the System): https://claude.ai/artifact/BwmhqfG5VXYAoR2hd4QwfC
- Final plan (approved): https://claude.ai/artifact/4uyMuu6Xa6dHD2Y9fXQa1s
- Style round 1: https://claude.ai/artifact/5fnPKcTrTudPap9ozbqjTV
- Style round 2 (approved): https://claude.ai/artifact/3yHuM5FmjjJ7Pee81qzgnc

## Decisions since the last plan update

- 2026-11-06 D-007 to D-052 in `docs/DECISIONS.md` (D-022, D-023, D-027, D-028, D-030, D-031, D-037 to D-039, D-045 Assumed).
