# Handoff

Updated: 2026-12-02. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-02 **Skills rework S3 built** (D-102, branch `claude/skills-rework-s3`): `engine/effects.py` with 10 effect kinds (condition, extra_hit, ignore_guard, slip, retaliate, bonus, spread, chain, extra_move, story), `world/data/effects.yaml` (57 signatures), 10 new conditions, `Fight.self_effects`/`sustain_used`/`extra_move`, sizing by rarity row (insight 0 until S5), 37 flame, frost, tide, storm, wind and stone skills carry `effects` (a `canon:` change), preview and Ledger tags match, fight panel chips. `RULES_VERSION` 2026.12.7. Tests `tests/test_skills_rework_s3.py`, `tests/test_effects.py`.
- 2026-12-02 **Skills rework S2 merged** (D-101): `engine/paths.py` (`offer_paths` at level 5 and for old saves, `choose_path`), `GameState.path`/`path_offers`, only the chosen path's skills offered, the level-5 skill offer waits for the pick, `session choose path`, path choice group, sheet Path line, narrator line. `RULES_VERSION` 2026.12.6. Tests `tests/test_skills_rework_s2.py`.
- 2026-12-02 **Skills rework S1 merged** (D-099, D-100): all 466 workshop skills in `world/data/skills.yaml` with `fx`, `path`, `cut`; 75 paths in `classes.yaml`; offers use `_class_ids`, skip cut and (until S2) path skills; shards don't teach cut skills; the sheet and Table page show each skill's effect text. `RULES_VERSION` 2026.12.5. Tests `tests/test_skills_rework_s1.py`.
- 2026-12-02 **M3 memory S5 merged** (PR #73, D-096; owner approved form `storycard`): a "Story so far" card leads the Table page's Journal tab (every chapter, then the scenes after it, in story order, no cap; a grey line names owed scenes); The chronicle card folded into its "Every turn in full" link. `ui/cli/phone.py` `story_so_far`, screen doc `story`. Tests `tests/test_memory_s5.py`; full pytest 53.9 s.
- Earlier: the owner's fight playtest (D-080), M3 memory S4 (PR #71), S3 (PR #69) and S2 (D-091) and S1 (PR #66), Skills batches 3 (PR #70), 2 (PR #67) and 1 (PR #64), Water (PR #65), memory spec (PR #63), Phone page S1 (PR #62), D-082 to D-084, fight tuning (PR #57), Magic S1 to S7 (PR #46 to #52), Oath S1 to S5, the canon engine slice, PR #34 to #36 and the Oath rethink: `docs/archive/handoff-2026-12.md`.

## Next

0. **Skills rework S4: effect kinds part 2 and the other 13 elements** (D-099, spec `docs/specs/skills-rework.md` S4) in a fresh session, after S3 merges; S3 left `drain`, `regrow`, `sustain`, `cleanse`, `tether`, `blood_price` and `sure_flee` unbuilt (D-102). Then S5 to S8 as the spec orders. Full pytest with coverage takes about 72 s here (35 s without): check `--durations=10` before adding more.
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
