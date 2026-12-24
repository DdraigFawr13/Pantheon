# Handoff

Updated: 2026-12-24. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M1.7 (D-041) and the 25-class roster (D-042) merged as PR #18. M1a to M1c are merged. PR #20 (master v4.11.0, D-043, two audits) and PR #21 (every audit finding fixed or recorded; the play guard denies by default, D-044) are merged. Still open from the audit: canon gaps G-28 to G-32 (the owner answers them); MEM-01 to MEM-04 have no tests until M3.

**M1 is complete: M1d, M1e and M1f merged as PR #19** (owner approved 2026-11-06), which brought in #16 (D-039); #16 is closed as superseded. **M2 (narrator loop) is planned** (D-051, D-052): four parts, M2a first, then the owner plays a session with a fight.

D-048: a due hook or a moved clock always gets one suggested action leading back to it (prompt rule; M4's beat scheduler enforces it later). D-050 (design audit F3): no option menu outside fights; the closing thought carries the odds, a typed action that rolls is previewed first (`session go`); the owner may move to preview-only (shape A) later. Mock-up: https://claude.ai/artifact/8jXbpgTg7zXjRk7bhfWZxb

## Just done
- 2026-12-24 **At most three affinities at the start, and more strong ones** (D-217, RULES_VERSION 2026.12.128, merged with its PR): four are gone; any start may have two or three at 25 or more; a new twin rite gives two strong and never a third. The Table page file, the play skill and `screen.json` changed: the table thread updates to `main`, rereads the skill, republishes the page and sends the screen again to a run with no character yet. Characters already made keep what they have.
- 2026-12-24 **Names for affinity mixes built** (D-215 "As built", MF6.S1, `engine/mixes.py`, `world/data/mixes.yaml`, merged with its PR; no new rules version): the name heads the rolls card and stands under the character's name; saved characters have theirs on loading. The Table page file, the narrator prompt and `screen.json` changed, the play skill did not: the table thread updates to `main`, republishes the page and sends the screen again. MF6 is built. Left: any name the owner changes on round `spec-approval-mix-names-1` (edit `mixes.yaml`).
- 2026-12-24 **MF4.S5 deeds, hunts and the balance report** (D-208 "S5 as built", RULES_VERSION 2026.12.125, `engine/rare_finds.py`, merged with its PR): each Epic has a deed that earns it, each Legendary its own hunt (kept from the owner). None of the 30 is over the balance limit at its real use (`docs/playtests/rare-all-2026-12-24.md`), so nothing was tuned. **MF4 is built (S1 to S5).** The play skill changed; the Table page file did not: play threads update to `main` and reread the skill. Left: MF4's close-out round; Frozen Sleep and seven more are untried with a narrator.
- 2026-12-24 **MF5.S1 spells cast over two turns** (D-210 "S1 as built", RULES_VERSION 2026.12.127, `engine/casting.py`, merged with its PR): the rule and the first six long versions, tuned (`docs/playtests/casting-2026-12-24.md`). The skill cards and fight choices say what each turn does (D-211). The play skill changed (one line on `long`); the Table page file did not: play threads update to `main` and restart. Next: MF5.S2 (the other 13) in a fresh session. S3 to S6 wait until the owner has played.
- 2026-12-24 **Skill and spell cards from the rules** (D-211 S2, spec `docs/specs/ability-text.md` "S2 as built", merged with its PR): 771 of 1,120 skills have a card at the picks, in lessons, the skill list and the rolls, and each fight choice says what it does now (`ui/cli/skill_cards.py`, `fight_cards.py`). Wording only: no rule or number changed. The spec says what a new skill must fill in to get its card, lists the 349 left for S3 and where old text and rules disagree. The Table page file and `screen.json` changed, the play skill did not: the table thread updates to `main`, republishes the page and sends the screen again.
- 2026-12-24 **Clearer rules text, S4 built** (D-211, spec `docs/specs/ability-text.md` "S4 as built", merged with its PR): items, titles, conditions, classes, class paths, Oaths and the page's help text on the card (`ui/cli/item_cards.py`, `class_cards.py`, `oath_cards.py`). Wording only. The spec lists where old text promised what no rule runs. The Table page file and `screen.json` changed, the play skill did not: the table thread updates to `main`, republishes the page and sends the screen again. Next for D-211: S3.
- 2026-12-24 **MF7.S1 Pathfinder groundwork built** (D-216, spec `docs/specs/pathfinder.md`, page to browse and veto https://claude.ai/artifact/48pgXBMTXMyYWDjJJYfBUK, merged with PR 263): 433 ideas mapped, 111 abilities to build, 75 repeated ones retired on the affinity rules. S1 (D-216 "S1 as built", RULES_VERSION 2026.12.129, merged with its PR): `world/data/adapted/`, `engine/own/adapted_<slice>.py`, limits and switches, five repairs, 35 repeats no longer offered. Neither the Table page file nor the play skill changed. Next: S2 to S7 side by side (read the spec's "Adding one"), then S8 and S9. The second reading (792 ideas now) added S11 (plays for any mix) and S12 (six more pairs), after S7; S10 is last.
- 2026-12-24 **MF7.S3 New plays, the other ten affinities, built** (D-216 "S3 as built" and "S3 measured", RULES_VERSION 2026.12.130, `engine/own/adapted_s3.py`, merged with its PR): twelve skills, rolling twice or again for any skill, and cards by hand for skills with a rule of their own (`ui/cli/own_cards/`, tested in `tests/test_own_cards.py`; the next slices add theirs there). Neither the Table page file nor the play skill changed: play threads update to `main`.

## Next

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
