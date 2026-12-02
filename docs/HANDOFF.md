# Handoff

Updated: 2026-12-02. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-02 **M3 memory S5 merged** (PR #73, D-096; owner approved form `storycard`): a "Story so far" card leads the Table page's Journal tab (every chapter, then the scenes after it, in story order, no cap; a grey line names owed scenes); The chronicle card folded into its "Every turn in full" link. `ui/cli/phone.py` `story_so_far`, screen doc `story`. Tests `tests/test_memory_s5.py`; full pytest 53.9 s.
- 2026-12-02 **M3 memory S4 merged** (PR #71, D-094; owner approved): `engine/reveal.py` `release` runs last in every commit and emits `secret_released` once a `world/secret/` gate holds (sealed never); `state.released` folds it, so forks and replays keep it. Quiet: no Ledger line. A secret released in the open scene leads the lore layer until its scene is summarised; summaries may then quote it. Tests `tests/test_memory_s4.py`, `test_nar02_sixty_turns_no_unreleased_text` (shares J4's 60-turn run). Full pytest 62.6 s on a slow container (main was 65.6 s there).
- 2026-12-02 **Tier 1 skills, batch 3 merged** (PR #70, D-093; owner took every recommendation on form `skills3`): 26 skills for Spellblade, Wildblood, Seer, Inquisitor, Fistsworn; class affinities Flame, Storm, Mind, Light, Wind; nine earlier skills also list them. Next batch: Oathknight, Marshal, Riftwalker, Gravewalker, Greenwarden.
- 2026-12-02 **M3 memory S3 merged** (PR #69, D-092): every turn's input (layers 3 to 8) is trimmed to `max_input_tokens_per_turn` (20,000 estimated tokens) by `memory/budget.py` `fit`: recent turns down to 2, then retrieved lore by rank, then the Story so far's least wanted end; still over logs `over_budget`. Session briefs print `Input estimate: N tokens (estimate)` and commit stores it as `tokens_in`. Tests `tests/test_memory_s3.py`, `test_mem04_sixty_turns_in_budget`; run log `docs/playtests/2026-12-02-memory-s3-budget.md`.
- 2026-12-02 **Tier 1 skills, batch 2 merged** (PR #67, D-090; owner took every recommendation on form `skills2`): 36 skills for Warden, Reaver, Wayfinder, Cantor, Arcanist in `world/data/skills.yaml`; class affinities Warden Stone, Reaver Blood, Wayfinder Wind, Cantor Song, Arcanist Space; batch 1 Stone and Wind skills also list Warden and Wayfinder. Next batch: Spellblade, Wildblood, Seer, Inquisitor, Fistsworn.
- M3 memory S2 (PR #68, D-091), M3 memory S1 (PR #66, D-089), Tide is called Water (PR #65, D-088), Skills batch 1 (PR #64, D-087), M3 memory spec (PR #63, D-086), Phone page S1 (PR #62, D-085), Unfallen and Iron Breath Talents (D-084), Table page after the fight playtest (D-082), narrator voice (D-083), fight tuning (PR #57), owner's fight playtest, Magic S3 (PR #52), Magic S7 (PR #51), Magic S2 (PR #50), Magic S6 (PR #49), Magic S4 (PR #48), Magic S5 (PR #47), Magic S1 (PR #46), Oath S5 (PR #45) and Oath S4 (PR #43) entries, with earlier ones (Oath S3, Oath S2, the canon engine slice, the canon gaps and drafts, Oath S1, PR #36, PR #35, PR #34, the Oath rethink): `docs/archive/handoff-2026-12.md`.

## Next

0. **M3 is built** (S1 to S5, D-089, D-091, D-092, D-094, D-096). Left: one manual Windows CI run checks FTS5 on Windows (spec Risks); the owner's long phone session. M3.5 skills batches 1 to 3 merged (D-087, D-090, D-093).
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
1. **Owner plays again** on the Table page once PR #56 (D-082: move rule lines, extras below choices, spell and stat descriptions, Talent card first) merges. Then M3.5.
2. Magic S1 to S7 and Talent kinds are built (D-072 to D-079).
3. Known gaps: foe tables (G-33), more Tier 1 items (G-34), Codex descriptions (G-35); Attuned does not require the element's affinity.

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
