# Handoff

Updated: 2026-12-01. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase

M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done

- 2026-12-01 **Oath S2 mock-up published** (`mockups/oath-s2.html`, https://claude.ai/artifact/WMjwajnmjpW78VAoHfCq8v; the game page copy with sample screens is `mockups/oath-s2-table.html`): offer box, Journal Oath card with level, gifts and suspended state, Codex ladder, bound boon; plus the gift lines, item names and power_tiers.md wording. Approval form https://claude.ai/artifact/R7DEesy53PzsFNCdkoyx87 (collection `oaths2mock`; Morgan says "oath mock-up done"). Fresh check: 5 findings, fixed. Next: read the answers, then build S2 on branch `claude/project-thread-o0w7jz`.
- 2026-12-01 **All 31 open canon gaps answered** on the owner's form (D-063, https://claude.ai/artifact/Aq1F7UgapWy5ndgA1s5oX4): each line in `docs/canon_gaps.md` records its answer; two `canon:` edits (road distances on foot, G-19; alchemy gated for makers only, G-30). Still to do: Claude's drafts for approval (G-12, G-13/G-14, G-15, G-25, G-28, G-32, G-35, G-40) on one form; engine changes G-18, G-24, G-27, G-36, G-37 in a later slice; G-17, G-29, G-33, G-34 and the Unwritten round (G-10, G-16, G-38, G-41) in M3.5.
- 2026-12-01 **Oath S1 (the new opening) merged as PR #36** (55fe645; D-062 Assumed): a new character is Level 1 at creation (`awakened` event), no god and no Dual Offer, class and profession first; `pantheon new` draws no gods; `RULES_VERSION` 2026.12.0; old saves keep the Dual Offer and read their Oath as a Sworn main Oath. Canon (`canon:`): `world/00_overview.md` Ledger line, `world/protagonist_seed.md` opening ("The Awakening"), `world/data/flags.yaml` `unwritten_path`, `world/power_tiers.md` awakening line (G-43); the owner approved the extra wording on https://claude.ai/artifact/DuXJkPZL8sKy8VtaQ2Tqbu. Playtest `docs/playtests/2026-12-01-oath-s1-opening.md`. Next: Oath S2, which starts with a `ui-mockups` mock-up the owner approves.
- 2026-12-01 **Shared rules upgraded to AI-Master-Instructions v5.3.0, merged as PR #35** (owner's standing rule: PRs merge when ready). New VER-10, VER-11, REP-05; design sessions run `node .claude/hooks/guards/design-session.mjs` and may not edit `src/` or tests (WS-02); questions with options go on a fillable form (WS-03); new `test-design` and `refactor` skills. Not done: `docs/harness/drift/.gitkeep`. M2c S1 follow-ups done: Journal cards screenshotted at 390 px in both themes, Table page republished (version 14), fresh review found 4 low items, fixed in PR #34.
- 2026-12-01 **M2c S3 and M2d merged as PR #34** (owner approved the canon on its form). M2c S3 (clocks with causes): `advance_clock` moves a clock one segment for a witnessed Standing change with a god or faction its `causes` list (`world/data/clocks.yaml`, `canon:`, spec A2's proposed causes, for the owner's approval), once per clock per season. M2d (bounty board) built on the same PR #34: 4 Tallyhouse bounties (`world/data/bounties.yaml`, `canon:`), `take_bounty`, `record_beat` (D-061 Assumed); also the S1 review's fixes (Vessel role case, canon-derived tool hints, stronger tests). The owner approved the clock causes and bounties on the form https://claude.ai/artifact/Vx9iGy6mPcWgnJFnRqw4F9; The Grain War is renamed The Toll War (owner's choice; id `grain_war` kept). Next: the owner's fight playtest (M2 is built), then Oath S1 (D-060).
- 2026-12-01 Oath rethink with the owner (four forms, links under Design forms): D-059 (earned Oaths, three levels, a ladder per god) and D-060 (spec assumptions, build order). Spec `docs/specs/oaths.md` checked in three rounds, approved, merged as PR #33. It replaces M2c S2.
- 2026-11-30 Magic rework planned with the owner (four forms, links under Design forms): D-056 (magic is tuned: element + form skills, Talents, discovered skills, sub-affinities, foe elements, conditions, out-of-fight spells, one backlash table) and D-057 (M2c S2 waits for an Oath rethink). Spec `docs/specs/magic.md` approved by the owner (D-058) and merged as PR #32. Oath round 1 form to follow.
- 2026-11-06 M2c spec written and checked (`docs/specs/m2c-story-tools.md`, page https://claude.ai/artifact/GfdX54qwRPPpbFnmqNV6Sz, PR #31 draft): three fresh checks plus two re-checks, findings sorted in the spec; canon gaps G-40 to G-42; three questions for the owner (Open questions). `scripts/render_doc.py` renders any docs Markdown file to a phone page. S1 (people and places) is built on PR #31 (D-055 Assumed): tools, data, folds, prompt, Ledger, screen `cast` and `places`, Journal cards; local checks green. Follow-ups done 2026-12-01 (see above).

## Next

1. **M2a merged as PR #27; M2b merged as PR #28** (owner approved 2026-11-06; D-053 Accepted): both play paths cap retries at a try plus 2, record dropped calls and fall back after three refused narrations; `pantheon play` has D-050's odds and preview through `engine/preview.py`. Spec `docs/specs/m2b-reliability.md` (shipped). **Next (D-060): Oath S2 to S5 (S1 built 2026-12-01; M2c S3 and M2d merged) (`docs/specs/oaths.md`, BUILD_PLAN "Oaths"); then magic S1 to S7 (`docs/specs/magic.md`); one fresh session per slice, before M3.5.** M2c S2 is replaced by the Oath spec.
2. After M2d, the owner plays a session with a fight: `choose attunement storm` comes first (the story already says Storm). Watch foe XP (two levels from one early fight in the scripted check) and loot rates.
3. Record the turn-5 sack hook (Tam says the humming sack brought the Stair down; do not open it) at the start of the next play turn.
4. Known gaps: foe tables (G-33), more Tier 1 items (G-34), Codex descriptions (G-35); Attuned does not require the element's affinity.

## Open questions

- Pace: 9.9 h to Tier 2 against D-014's 7 h (estimate, D-047 (8)); the owner's fight playtest decides, with no preferred lever yet.
- Reward, loot and evolution numbers are engine data to tune (G-08). What does training give (G-27)?
- Do the D-038 clock rates hold in play?
- Canon gaps answered (D-063); the drafts in D-063 (2) go to the owner on one form before M3.5.

## Pages

- Plan (D-018): https://claude.ai/artifact/HkerL2UNT7oeQcFPW2dZmy, republish whenever the plan or roadmap changes.
- Chronicle (D-054): https://claude.ai/artifact/38YWQkoJp5EMmx7UDXVU2W, republish with the `/chronicle` skill after play.

## Design forms (owner's answers live in each page's database)

- Magic (D-056): round 1 https://claude.ai/artifact/XdSjaT6p9n6NaRSkGdQ989, round 2 https://claude.ai/artifact/AFzkN7dokoG6XfD67jsfx9, review https://claude.ai/artifact/WAczHUTtro8c2wJrFVD4V3, final (approved) https://claude.ai/artifact/Cqd5H3ujiTYAzgXRmwRL14, spec approval https://claude.ai/artifact/WrEmUa9VA62Kcv6RPieiPV (approved, D-058).
- Oath S1 canon wording (approved, D-062): https://claude.ai/artifact/DuXJkPZL8sKy8VtaQ2Tqbu
- Oath S2 mock-up https://claude.ai/artifact/WMjwajnmjpW78VAoHfCq8v, approval form https://claude.ai/artifact/R7DEesy53PzsFNCdkoyx87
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
