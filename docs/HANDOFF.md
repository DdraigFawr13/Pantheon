# Handoff

Updated: 2026-12-02. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-02 **M3 memory spec drafted** (`docs/specs/memory.md`, D-086 reserved, draft PR): summaries written by the narrator in the next scribe step, FTS5 lore and dossiers in the latest message, a 20,000-token budget with a trim order, secret release in the engine; 5 slices. Three fresh checks run and applied. Questions on form `mem1` https://claude.ai/artifact/KFtadUJwGy8CnJBQdhvhF8 (owner says "memory form done").
- 2026-12-02 **Phone page S1 merged** (PR #62, D-085): screen doc `earlier`, `roll`, `moment` (`src/pantheon/ui/cli/phone.py`, tests `test_m25_*` in `tests/test_session.py`); the Table page folds the last 3 turns, reveals a Hard check (outside fights) before the prose, opens the Character tab once on level, class or Oath, and drops the Sheet button, moves Gear to Character, one header line, quiet status line. Owner approved every part (form `phone1`, mock-up https://claude.ai/artifact/4w6nvEyzsjHSFtjYWqd9nQ). Table page republished. J4 (the opening on Morgan's phone) waits for the owner's play.
- 2026-12-01 **Unfallen and Iron Breath Talents** (D-084, owner approved 2026-12-02 on form `soon1`; PR #61): kinds `last_stand` (Stubborn Heart, Spite: a fight blow that would Down leaves 1 HP, once a fight) and `pool_swap` (Iron Breath: `pay_with_stamina` on `fight_move` and `cast`), both featured. Tests: `tests/engine/test_talent_soon_kinds.py`. Later: Blood Price (HP), with its own growth.
- 2026-12-01 **Narrator voice: straightforward storyteller** (D-083): the owner found the prose "a bit too literary" with too much inner monologue; `prompts/narrator.md` Tone, its example, the per-turn REMINDER in `narrator/assemble.py` and the play skill now ask for concrete description, actions carrying the story, and no italic thoughts.
- 2026-12-01 **Table page after the fight playtest** (D-082; engine side D-081): a rule line under each fight move (`ui/cli/words.py`), spell and stat descriptions at picks, every free point placed in one message, the Talent asked first, an optional Talent rename that never blocks. Then: a sent choice stays marked until the next turn, and Go on a preview is no longer blocked (D-082 (8), (9)). Tests: `tests/test_table_page.py`. Republish the Table page (https://claude.ai/artifact/WoBEwUTajnMQTrPV1NBJ3b) after any change to `docs/play/pantheon-table.html`.
- 2026-12-01 **Fight tuning built** (D-080, D-081 Assumed; PR #57): threat damage `damage_percent` per threat, Triumph carry (`foe_hit` source `carry`), intent `then` (guard then heavy), XP per kill (`loot.pay_kills`, levels at fight end via `progression.settle_levels`), `grant_xp` refused in a turn a fight ended, standard foes loot twice, Talent offered at creation and name optional, Talent offers fit affinities (`talents.fits`), missed class skill picks (`progression.offer_missed_picks`), HP after mending in the summary, odds bands (`checks.odds_band`). Tests: `tests/engine/test_fight_tuning.py`. RULES_VERSION 2026.12.3.
- Owner's fight playtest, Magic S3 (PR #52), Magic S7 (PR #51), Magic S2 (PR #50), Magic S6 (PR #49), Magic S4 (PR #48), Magic S5 (PR #47), Magic S1 (PR #46), Oath S5 (PR #45) and Oath S4 (PR #43) entries, with earlier ones (Oath S3, Oath S2, the canon engine slice, the canon gaps and drafts, Oath S1, PR #36, PR #35, PR #34, the Oath rethink): `docs/archive/handoff-2026-12.md`.

## Next

0. **M3 memory:** read form `mem1`, settle the spec (D-086), then build S1 in a fresh session. M3.5 canon batch 1 (Tier 1 skills for 5 classes, `class-design` skill) can run beside it.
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
