# Handoff

Updated: 2027-01-01. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M0 to M6 and the feature milestones up to MF16 are built, but for what "Next" and "Open questions" name. In progress: **MF11** (written stories), **MF17** (faster turns, to be timed in play), **MF19** (ChatGPT's ideas), **MF20** (fixes from the growth playtest) and **MF21** (ChatGPT's work, brought in). `docs/roadmap.md` has every slice, `docs/DECISIONS.md` every decision.

## Just done
- 2027-01-01 **MF20.S7: building on its branch `claude/project-thread-incusv`, not merged** (D-266 "S7 so far", rules 2026.12.242): it merges after MF11.S17 (D-309). Built, and the local checks pass: the last hour told goes to the narrator, a word before a night in a rift, cruel foes, people who say no, quiet page endings. **Left:** the narrator test run (`evals/` `cruel`, `norest`, `errand`, `race`, `toll`, `talk`; none played yet), old saves checked against `main`, new tests seen failing on old code, "S7 as built", the roadmap line and its page, then the merge.
- 2027-01-01 **MF11.S17: the page says what it waits for** (D-263 "S17 as built", rules 2026.12.241, merged with its PR): a week in town waits for a quiet scene, by the narrator's new word `calm` or three quiet turns. The page says after a minute that the story is still being written; a line tells when a block takes a whole attack, when a foe's hour waits, and what the third Last Breath brings. No roll or reward changes; old saves load the same. **Table and play threads update to `main`, restart, reread the play skill, run `session prompt` and `session tools` again and republish the page.** **Next: MF20.S7, whose test run also checks that the narrator says `calm`.**
- 2027-01-01 **ChatGPT's branch and the live game audited** (D-309, docs only, merged with its PR; `docs/audit/2027-01-01-repo.md`): 25 findings, every fix approved, built as **MF21**. The live save is kept at turn 39 and runs only on ChatGPT's version for now.
- 2026-12-28 **MF11.S18: a second look at the strange rift and at unseen endings** (D-263 "S18 as played", docs only, merged with its PR; `docs/playtests/2026-12-28-second-look.md`, no spoilers): the rift's fight is on its mark (won 81 to 86 of 100 for 44 to 54 % of the HP), so it stays. A lost last fight is told to its end in both stories, and six endings were seen for the first time. **The PR holds story text, so never link it to the owner.** Recommended, not built: two lines for the narrator in MF20.S7, one card and one rumour (with the next change to that story, `docs/roadmap.md`).
- 2026-12-28 **MF20.S6: pointers to gear and to teachers** (D-266 "S6 as built", rules 2026.12.240, merged with its PR): the Ledger says once when a charm, better gear or a rare part lies unused and could help, and somebody in town speaks of the teachers. No roll, reward or price changes; old saves load the same. **Table and play threads update to `main` and restart;** the page's file didn't change. **Next: MF20.S7 (S8 waits on nothing either), and MF11.S17.**
- 2026-12-28 **MF11.S16: the stories say where they go on** (D-263 "S16 as built", rules 2026.12.239, merged with its PR): the Journal names the place, the Ledger says once that it is time, the card at the end names the story's own fights, no rumour of the rival while the rival is there, and a night's rest works in the last scene in a rift. Old saves load the same, also in the middle of a story. **The PR holds story text, so never link it to the owner.** **Table and play threads update to `main`, restart, reread the play skill and run `session prompt` again;** the page's file didn't change. S18 is done (above).
- 2026-12-28 **MF20.S5: clearer skill cards, and a card for a new affinity** (D-266 "S5 as built", rules 2026.12.238, merged with its PR): each skill card names the stat it rolls, an affinity that wakes in the story gets a card, and the playtest's word faults are mended. No roll or reward changes; old saves load the same. **Table and play threads update to `main`, restart and republish the page.** Next: MF20.S6, the same page.
- 2026-12-28 **MF11.S15: every choice in the text can be tapped** (D-263 "S15 as built", rules 2026.12.237, merged with its PR): a choice that can't fail no longer takes the buttons from the page, and no longer stops for its card. Old saves load the same, and a page without buttons has them again. **Table and play threads update to `main`, restart, reread the play skill and write the open screen again;** the page's file didn't change. S16 is built (above).
- 2026-12-28 **MF20.S4: choices wait until the danger is over** (D-266 "S4 as built", rules 2026.12.236, merged with its PR): in a fight, a Trial or a race the page shows one line instead of the choices, and none holds up a move; an Epic that was not picked stays away for 20 turns. Offers already dealt stay as they are. **Table and play threads update to `main`, restart, reread the play skill, run `session prompt` and `session tools` again and republish the page.** MF20.S7's eval run should see whether a narrator sets `pressing` unasked. **Next: MF20.S5** (the same page, so S5 and S6 go one after another).
- 2026-12-28 **MF20.S3: the fight page says more** (D-266 "S3 as built", rules 2026.12.235, merged with its PR): a fight roll's line names every bonus, and a unique Talent whose chance is this very turn says so above the foes. No roll or reward changes; old saves load the same. **Table and play threads update to `main`, restart and republish the page.**
- 2026-12-28 **MF20.S1: fights can hurt again** (D-266 "S1 as built", rules 2026.12.234, merged with its PR; `docs/playtests/fights-hurt-2026-12-28.md`): measured first, 7 characters over many seeds. A failed roll of Open a Portal opens none, and from Level 4 on foes bring company. Fights that cost no HP fall from 17 to 24 of 100 to 3 to 8, wins and the pace of levels stay. Old saves load the same. **Table and play threads update to `main` and restart.** MF20.S7's eval run should see whether a narrator brings the whole group.

## Next

0. **First: MF20.S7, then MF21** (D-309, `docs/roadmap.md`): S3 waits also on the second check of items, magic and enchantments. Don't merge `codex/chatgpt-table` whole.
0. **Faster turns** (D-252, milestone MF17, `docs/specs/faster-turns.md`): **all four slices are built, and S5 (fewer refused saves).** The table thread updates to `main`, rereads the play skill and republishes the page once more. **Next: time the live page after the owner has played on it;** then the owner decides on an app, and MF17 gets its close-out round.
0. **Closed, with an audit at the phase's end:** MF7 to MF10, MF12 to MF16 and MF18 (rounds `milestone-close-*`; their old lines are in the archive). MF5.S3 to S6 wait until the owner has played. **Next: MF17's timing, MF11, MF19, MF20, MV.S4 and the playtests left** (`docs/roadmap.md`).
0. **MF3 a fated start** (D-206, D-207): S1 and S2 are built, all 19 Legendary Talents are on. The owner starts Garin and Ddraig (runs `newtest`, `MainB`) again from scratch and plays. Left: the milestone's close-out round; growth for Legendaries waits for the Talents' growth round.
0. **MT Talents** (D-197, approved 2026-12-23): all three slices are built. Left: growth gets its own form round before a character nears Tier 2. **MF18.S11a (2026-12-27): one unique Talent at the start, feats from levels, the design, approved** (D-261, `docs/specs/unique-talents.md`, docs only, merged with its PR; page https://claude.ai/artifact/SnNjqANkJqbu3S9XHZMp5h). **S11b is built. S11c (2026-12-27): the parts of all 27 affinities are written, played in test fights and approved, texts only** (D-261 "S11c", `docs/specs/unique-talent-parts.md`). Merged with its PR 488. **S11d and S11e are built, so every character has one (above).** How a unique Talent grows with a new Tier is not settled.
0. **After the playtest answers**: the owner's own play to Tier 2 decides the Trial odds (about 45 % at a main stat of 60) and the Stair's group sizes; unspent coin waits for later content.
0. **Balance** (kit2, D-114) waits on the owner's playtest.
0. **M3** (memory): left is the owner's long phone session.
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
2. **Skill designs and reworks start at `docs/specs/skill-design.md`** (D-253, built 2026-12-26 and merged with its PR, tools and docs only). Its `fight` command plays a design's paths. Left: time the first real design whole; practice ones took about 7 min 30 s against 13 min 30 s before.

## Open questions
- Pace: D-080 keeps foe XP (565 for 3 Tier 1 foes); measured play rate about 25 turns an hour (fight playtest). The pacing sim covers Tier 2 now (D-134).
- Reward, loot and evolution numbers are engine data to tune (G-08). What does training give (G-27)? Known gap: Attuned does not require the element's affinity (G-33 to G-35 resolved, D-064, D-118).
- Do the D-038 clock rates hold in play?
- Does run `main`'s novel read as a story (`docs/specs/polish-export.md`, M6.S3)? The owner had not read it when M6 closed (2026-12-22). The owner's phone check of the M6 pages is also open.
- First guesses in the MF features wait for the owner's play: `docs/playtests/ask-after-play.md` (ask after two sittings, not before). So do D-065's numbers (training cost, short rest, which profession heals).

## Pages
- Progress page (`ledger` skill; the coordinator owns it; every track and row shows its plan number, AGENTS.md, 2026-12-26): https://claude.ai/artifact/1yhCna2WLvDyZhvQvRSwej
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
