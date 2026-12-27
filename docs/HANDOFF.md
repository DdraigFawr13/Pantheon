# Handoff

Updated: 2026-12-27. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M0 to M6 and the feature milestones up to MF16 are built, but for what "Next" and "Open questions" name. In progress: **MF11** (written stories), **MF17** (faster turns, to be timed in play) and **MF18** (levels, spells and Talents). `docs/roadmap.md` has every slice, `docs/DECISIONS.md` every decision.

## Just done
- 2026-12-27 **Lore that new places pushed out is back** (no slice number; D-091 "Amended", no rules change, merged with its PR): the narrator gets the places near or named now, not the whole table, so new stories' places can't crowd out other lore. A new place needs nothing more than its rows in `world/`; if `tests/test_lore_room.py` fails, canon has outgrown the lore layer. Table threads update to `main`; nothing to reread.
- 2026-12-27 **MF18.S11d: the unique Talent in the engine, switched off** (D-261 "S11d as built", rules 2026.12.223, merged with its PR): all 27 affinities' parts work, three are dealt with nothing in common and never one that was picked before, and one small button beside the moves says what its holder chooses. Every pair was played (`docs/playtests/unique-talents-build-2026-12-27.md`). Nothing changes for players until S11e; copies of all 11 saves load with nothing lost. Table threads update to `main`, restart, reread the play skill, run `session prompt` again and republish the page.
- 2026-12-27 **MF11.S8c: the villain's story** (D-263 "S8c as built", rules 2026.12.222, merged with its PR): three meetings with other adventures in between, warm, funny and then not, several sittings, asked for from Level 5 in the Ford Reaches' two towns, before the other stories there. Data only. His last fight is won 77 to 86 times in 100 at Levels 5 to 11, for about half the HP. Its text is in the PR, so never link that to the owner. Copies of the saves load the same. **Table threads update to `main`, restart, reread the play skill and run `session prompt` again. Next: S9b (the rift's rules) can start; a blind playtest of this story whole, with other adventures in between, comes with S6's and S7's.**
- 2026-12-27 **MF11.S8b: a written story can step aside and come back** (D-263 "S8b as built", rules 2026.12.221, merged with its PR): the rules for a story told in several meetings, with other stories in between, and for one person in it who can be fought early for real. Made-up stories only, so nothing new shows in play yet. Copies of the saves load with nothing lost. **Table threads update to `main`, restart, reread the play skill, run `session prompt` again and republish the page. S8c is built (above).** The outline is kept from the owner (D-263).
- 2026-12-27 **MF11.S9a: the strange rift, the design** (D-264, approved the same day, docs only, merged with its PR): it needs new rules, so two builds follow. The rules and the story are kept from the owner, in `docs/research/spoilers/2026-12-27-rift-*.md`, so never link that PR to the owner. **Next: S9b (the rules) in a fresh thread, now that S8b and S8c are merged; have a fresh reader check rules L25 and L26 first. Then S9c (the story).**
- 2026-12-27 **MF11.S7: two short written stories** (D-236 "S7 as built", rules 2026.12.220, merged with its PR): one sitting each, one funny and one odd, asked for from Level 2 and Level 5 in the Ford Reaches' two towns, so a short one falls between two long ones. Data only. Their text is in the PR, so never link that to the owner. Copies of the saves load with nothing lost. Table threads update to `main` and restart. **Next: a blind playtest of S6 and S7.**
- 2026-12-27 **MF11.S6: the written story "one grand evening"** (D-236 "S6 as built", rules 2026.12.219, merged with its PR): one sitting or two, warm and funny with a real danger, asked for from Level 5 in the Ford Reaches' two towns; a story's steps can now come by themselves some turns after another. Its text is in the PR, so never link that to the owner. Copies of the saves load with nothing lost. Table threads update to `main`, restart, reread the play skill and run `session prompt` again.
- 2026-12-27 **MF18.S3d: the 6 feats for outside fights, and every way to grow that was left** (D-257 "S3d as built", rules 2026.12.218, merged with its PR): an hour instead of a price, a recovery after a fight, a rumour, what a person wants, a friend who turns up, a skill left behind; and 38 ways of older ones, so every feat can grow. Copies of all 11 saves load with nothing lost. **Table threads update to `main`, restart, reread the play skill, run `session prompt` again and republish the page. Next: S11d (S11c is merged), then S11e.**

## Next

0. **Faster turns** (D-252, milestone MF17, `docs/specs/faster-turns.md`): **all four slices are built, and S5 (fewer refused saves).** The table thread updates to `main`, rereads the play skill and republishes the page once more. **Next: time the live page after the owner has played on it;** then the owner decides on an app, and MF17 gets its close-out round.
0. **Closed, with an audit at the phase's end:** MF7 to MF10 and MF12 to MF16 (rounds `milestone-close-*`; their old lines are in the archive). MF5.S3 to S6 wait until the owner has played. **Next: MF17's timing, MF11, MF18, MV.S4 and the playtests left** (`docs/roadmap.md`).
0. **MF3 a fated start** (D-206, D-207): S1 and S2 are built, all 19 Legendary Talents are on. The owner starts Garin and Ddraig (runs `newtest`, `MainB`) again from scratch and plays. Left: the milestone's close-out round; growth for Legendaries waits for the Talents' growth round.
0. **MT Talents** (D-197, approved 2026-12-23): all three slices are built. Left: growth gets its own form round before a character nears Tier 2. **MF18.S11a (2026-12-27): one unique Talent at the start, feats from levels, the design, approved** (D-261, `docs/specs/unique-talents.md`, docs only, merged with its PR; page https://claude.ai/artifact/SnNjqANkJqbu3S9XHZMp5h). **S11b is built. S11c (2026-12-27): the parts of all 27 affinities are written, played in test fights and approved, texts only** (D-261 "S11c", `docs/specs/unique-talent-parts.md`). Merged with its PR 488. S11d is built (above). **Next: S11e (Fated and Legendary, characters in play, switched on for everyone) in a fresh thread;** what it needs stands at the end of D-261 "S11d as built".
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
