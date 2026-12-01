# Handoff

Updated: 2026-12-01. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-01 **Talent kinds built** (D-079, spec PR #53, `docs/specs/talent-kinds.md`): kinds `second_element`, `rider`, `innate` (`cast` skill `gift`), `turncoat` in `engine/talents.py`, `magic.py`, `combat.py`, `tools.py`; 8 canon Talents; every offer's first pick is featured; one swap offer (`choose talent <id>|keep`) for a Talent chosen before. Tests: `tests/engine/test_talent_kinds.py`. Later (owner: Soon): `last_stand`, `pool_swap`.
- 2026-12-01 **Magic S3 merged as PR #52** (D-078, owner approved the form): conditions burning, blinded, shaken; `world/data/elements.yaml` (weak +1, resists -1 floor 1; pairs shatter, conduct); `Foe.affinity` from `start_fight`; a hit's held, blinded or shaken lasts 2 exchanges, burning 1 (`hit_exchanges`); 3 new Bolts (Rime Dart, Glare, Dread Word); fight panel element line, intent notes and condition chips. Playtest `docs/playtests/2026-12-01-magic-s3-fight.md`.
- 2026-12-01 **Magic S7 merged as PR #51** (D-077 Assumed): branches. Canon `world/data/branches.yaml` (12, two per Attuned element) and power_tiers' sub-affinity line. `engine/branches.py`: `level_up` to level 11 records `branch_offered` (main affinity by A9, falls back to the next with branches); `session choose branch <id>` records `branch_chosen`; `size_up` moves `size_of`'s row up one, `adds_condition` puts its condition on clean hits (Quake and Squall wait for S3's `shaken` and `blinded`).
- 2026-12-01 **Magic S2 merged as PR #50** (D-076, owner approved the mock-up): Talents. Canon `world/data/talents.yaml` (9 Talents, growth per kind); `engine/talents.py` offers three at the start of a turn, `session choose talent <id>` then `talent_name "<name>"`, a facet per tier from Tier 2. Table page: naming card and Talent card.
- Magic S6 (PR #49), Magic S4 (PR #48), Magic S5 (PR #47), Magic S1 (PR #46), Oath S5 (PR #45) and Oath S4 (PR #43) entries, with earlier ones (Oath S3, Oath S2, the canon engine slice, the canon gaps and drafts, Oath S1, PR #36, PR #35, PR #34, the Oath rethink): `docs/archive/handoff-2026-12.md`.

## Next

0. **M2.5 spec approved (D-069, PR #42)**: the Table page is the phone page. After the fight playtest: S1 of `docs/specs/phone-page.md` in a fresh session, mock-up first. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
1. **Magic S1 to S7 are built (D-072 to D-078; `docs/specs/magic.md`).** Next: **Talent kinds slice TK** (D-079, `docs/specs/talent-kinds.md`, owner approved 2026-12-01): 4 new kinds, 8 Talents, featured first pick, one swap offer; S3 is now merged. Then the owner's recorded fight playtest (BUILD_PLAN, Magic), then M3.5.
2. After M2d, the owner plays a session with a fight: `choose attunement storm` comes first (the story already says Storm). Watch foe XP (two levels from one early fight in the scripted check) and loot rates.
3. Record the turn-5 sack hook (Tam says the humming sack brought the Stair down; do not open it) at the start of the next play turn.
4. Known gaps: foe tables (G-33), more Tier 1 items (G-34), Codex descriptions (G-35); Attuned does not require the element's affinity.

## Open questions

- Pace: 9.9 h to Tier 2 against D-014's 7 h (estimate, D-047 (8)); the owner's fight playtest decides, with no preferred lever yet.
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
