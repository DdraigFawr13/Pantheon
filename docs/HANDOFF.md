# Handoff

Updated: 2026-12-01. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-01 **Oath S2 merged as PR #38** (D-066 Assumed): a god notices a witnessed notable or grave deed at Standing 20+ and offers its Oath (one offer at a time; a refusal waits 30 days; an offer lapses after 30); `session swear <oath> [weapon|shield]`, `session refuse <oath>`; the Held Line's forged boon (Kaul's Blade or Shield, bound); rival hook on the first Oath; second Oath stays Sworn; `test_burden`, Breach (gifts suspended, Standing -20) and atonement petitions (90 days). Game page: offer box, Journal Oaths card, Codex shows Sworn only until reached (owner's answer). Canon (`canon:`): gifts and tests in `oaths.yaml`, god factions, boon items, Oath terms, `power_tiers.md` Oaths section. Mock-up https://claude.ai/artifact/WMjwajnmjpW78VAoHfCq8v, form https://claude.ai/artifact/R7DEesy53PzsFNCdkoyx87 (all approved). Playtest `docs/playtests/2026-12-01-oath-s2-notice.md`; `scripts/pacing_sim.py` estimates the first Oath offer at about day 20 and Tier 2 at about day 99 (estimates). Next: Oath S3 (Sworn gifts work in play) in a fresh session.
- 2026-12-01 **Canon engine slice built (D-065 Assumed)**: full rest 6 h and `short_rest`; everyday skills as check categories; Origin kits; `factions.yaml`; region and place as state with `travel_to`; tools `train`, `cure_injury`, `sell_shard`; Overcome for any approach; attuning grants rank 1; Codex god lines. `RULES_VERSION` 2026.12.1. New gaps G-44, G-45.
- 2026-12-01 **Canon gaps answered (D-063) and the drafts approved (D-064)**: forms https://claude.ai/artifact/Aq1F7UgapWy5ndgA1s5oX4 and https://claude.ai/artifact/AXBH2fNTcGU6AF9xZtbk9V. Engine work waits for one build slice: D-063 (1) (G-18, G-24, G-27, G-36, G-37) and D-064 (3) (rest, skills, kits, factions.yaml, region state, Codex). M3.5 keeps G-17, G-29, G-33, G-34 and the Unwritten round.
- Earlier entries (Oath S1, earlier canon-slice notes, PR #36, master v5.3.0 PR #35, M2c S3 and M2d PR #34, the Oath rethink): `docs/archive/handoff-2026-12.md`.

## Next

0. **M2.5 spec drafted (draft PR, branch `claude/project-thread-9ahhbb`)**: waits on the owner's form above; then one build slice (mock-up first) after the fight playtest, and a small G-44/G-45 slice.
1. **Next (D-060): Oath S3 to S5 (S1 and S2 built) (`docs/specs/oaths.md`, BUILD_PLAN "Oaths"); then magic S1 to S7 (`docs/specs/magic.md`); one fresh session per slice, before M3.5.**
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

- M2.5 phone page (2026-12-01, collection `m25form`; path, Table page details, G-44, G-45, approval): https://claude.ai/artifact/VPbDZofQJm1BGX6mDrvoe1. Draft spec `docs/specs/phone-page.md` recommends the Table page as the phone page.
- Magic (D-056): round 1 https://claude.ai/artifact/XdSjaT6p9n6NaRSkGdQ989, round 2 https://claude.ai/artifact/AFzkN7dokoG6XfD67jsfx9, review https://claude.ai/artifact/WAczHUTtro8c2wJrFVD4V3, final (approved) https://claude.ai/artifact/Cqd5H3ujiTYAzgXRmwRL14, spec approval https://claude.ai/artifact/WrEmUa9VA62Kcv6RPieiPV (approved, D-058).
- Oath S1 canon wording (approved, D-062): https://claude.ai/artifact/DuXJkPZL8sKy8VtaQ2Tqbu
- Oath S2 mock-up https://claude.ai/artifact/WMjwajnmjpW78VAoHfCq8v, approval form https://claude.ai/artifact/R7DEesy53PzsFNCdkoyx87 (approved, D-066)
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
