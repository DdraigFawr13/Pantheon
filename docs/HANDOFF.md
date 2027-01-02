# Handoff

Updated: 2027-01-02. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M0 to M6 and the feature milestones up to MF16 are built, but for what "Next" and "Open questions" name. In progress: **MF11** (written stories), **MF17** (faster turns, to be timed in play), **MF19** (ChatGPT's ideas), **MF20** (fixes from the growth playtest) and **MF21** (ChatGPT's work, brought in). `docs/roadmap.md` has every slice, `docs/DECISIONS.md` every decision.

## Just done
- 2027-01-02 **MF21.S7c: the page parts are built** (D-309 "S7c as built", no rules change, merged with its PR; drawn as in the approved mock-up https://claude.ai/artifact/686rnWAbmeMXXQZLZkDH7v): jump buttons and a Deadlines card in the Journal, promises under a companion, "Your week" above its button, a filter over six or more skills, and links to the told story only for a run that has a story page. **The table thread updates to `main`, restarts, pulls its run again (this brings `data/story.url`), rereads the play skill and republishes the page.** The prompt and the tools didn't change. Only `main` has a story page; the `chronicle` skill makes one for another run.
- 2027-01-02 **MF21.S7: the live game is here** (D-309 "S7 as done", no rules change, merged with its PR): the owner's ChatGPT game is the run `Stair` at turn 39, told by Claude on the shared Table page. **Waits on the owner:** compare the Character tab with ChatGPT's page, then play one turn. No thread plays one before that. ChatGPT plays this game no further.
- 2027-01-02 **MF21.S7d: the skill Held Edge** (D-309 "S7d as built", rules 2026.12.251, merged with its PR; measured in `docs/specs/joined-new.md`): for Conjuring with Arcane, with ChatGPT's id and numbers. A save from there that has it on offer or learned opens here. Who has both affinities may be offered it at a full rest. Old saves load the same. **Table and play threads update to `main` and restart;** the page, the play skill and the prompt didn't change.
- 2027-01-02 **MF21.S5: the narrator and the opening** (D-281, D-290, D-292, D-298, D-299, D-309 "S5 as built", rules 2026.12.250, merged with its PR): a new game opens on a morning at the mill, and the fall waits for the character. The narrator is told when dice, time or a new level have been missing, keeps where things are, lets scenes finish, closes on short choices and lets friends be warm (`docs/playtests/eval-2027-01-02.md`). Old saves load the same. **Table and play threads update to `main`, restart, reread the play skill and run `session prompt` and `session tools` again.** The Table page's file is the same. All six judges of the 39 turns liked it better than before. **S5b** (merged with its own PR) makes scenes shorter, 180 to 270 words and 300 to 400 at big moments, and lets a boast rest.
- 2027-01-02 **MF21.S7b: a newer save from ChatGPT's version opens here** (D-309 "S7b as built", no rules change, merged with its PR): also after fights, and `scripts/chatgpt_save.py` checks such a save and brings its story notes along (`docs/CHATGPT.md`). **Found:** the first full rest there offers Held Edge, which has no rules here; the script then stops. The Table page, the play skill and the prompt didn't change, so the table and play threads have nothing to do.
- 2027-01-02 **MF21.S7a: the plan for moving the live game, approved** (D-309 "S7a", docs only, merged with its PR; `docs/specs/live-game-move.md`): the save at turn 39 loads on `main` with the same numbers. Nothing is moved. The owner chose Claude on the shared Table page, a public backup with notes, and all of ChatGPT's further skills. **After S5 and S7d the owner sends a fresh zip** (words in the spec, step 2).
- 2027-01-01 **MF21.S6b: each people's trait counts in the rules** (D-309 "S6b as built", rules 2026.12.249, merged with its PR; measured in `docs/playtests/people-traits-2027-01-01.md`): Humans pick one more starting skill, the other seven get +2 on the rolls their trait is for. None counts in a fight or a Trial. A Human already made gets the extra pick at the next full rest. Old saves load the same. **Table and play threads update to `main`, restart, run `session prompt` and `session tools` again and republish the page.** **Next: S5.**
- 2027-01-01 **MF21.S4: the rival may come along** (D-288, D-293, D-296, D-297, D-309 "S4 as built", rules 2026.12.248, merged with its PR; measured in `docs/playtests/rival-companion-2027-01-01.md`): on the affinity rules the rival has two affinities, can be won over as a companion, has orders for each affinity (and both at once when Trusted) and a story of their own. An open betrayal keeps its reason. Old saves load the same. **Table and play threads update to `main`, restart, reread the play skill and run `session tools` again;** the page's file didn't change. **Next: S5.**
- 2027-01-01 **MF21.S6: three more peoples, customs, origins and pair names** (D-285 to D-287, D-309 "S6 as built", rules 2026.12.247, merged with its PR): Galecrest, Duskkin and Kilnborn; a custom and a trainable skill for each of the eight peoples; three origins with a memory in place of a complication; the pair names as the owner answered. The three pictures stay out. Old saves load the same. **Table and play threads update to `main`, restart, run `session prompt` and `session tools` again and republish the page.** **Next: S6b.**

## Next

0. **First: MF21** (D-309, `docs/roadmap.md`): S1 to S7, S7b, S7c and S7d are done. Next: S7e (before the character reaches Tier 2), then the milestone's close-out. Don't merge `codex/chatgpt-table` whole.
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
- Storm Wizard (Storm with Arcane) is Claude's pick: the owner may still change it. So is taking Fenwise's +2 on sneaking away.
- Pace: D-080 keeps foe XP (565 for 3 Tier 1 foes); measured play rate about 25 turns an hour (fight playtest). The pacing sim covers Tier 2 now (D-134).
- Reward, loot and evolution numbers are engine data to tune (G-08). What does training give (G-27)? Known gap: Attuned does not require the element's affinity (G-33 to G-35 resolved, D-064, D-118).
- Do the D-038 clock rates hold in play?
- Does run `main`'s novel read as a story (`docs/specs/polish-export.md`, M6.S3)? The owner had not read it when M6 closed (2026-12-22). The owner's phone check of the M6 pages is also open.
- First guesses in the MF features wait for the owner's play: `docs/playtests/ask-after-play.md` (ask after two sittings, not before). So do D-065's numbers (training cost, short rest, which profession heals).

## Pages
- Progress page (`ledger` skill; the coordinator owns it; every track and row shows its plan number, AGENTS.md, 2026-12-26): https://claude.ai/artifact/1yhCna2WLvDyZhvQvRSwej
- Form inbox: https://claude.ai/artifact/M8rEDoH7JKNmdHw3AVY4kT (title "Pantheon forms"; every new round goes here, WS-03).
- Plan (D-018): https://claude.ai/artifact/HkerL2UNT7oeQcFPW2dZmy, republish whenever the plan or roadmap changes.
- Chronicle (D-054) of the run `main`: https://claude.ai/artifact/38YWQkoJp5EMmx7UDXVU2W, republish with the `/chronicle` skill after play. Each run's own link is in `data/story.url`.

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

- 2026-11-06 D-007 to D-052 in `docs/DECISIONS.md` (D-022, D-023, D-027, D-028, D-030, D-031, D-037 to D-039, D-045 Assumed). 2027-01-01, no number: threads say what they are doing while they work (AGENTS.md; proposed to the master as D-119).
