# Handoff

Updated: 2026-12-28. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M0 to M6 and the feature milestones up to MF16 are built, but for what "Next" and "Open questions" name. In progress: **MF11** (written stories), **MF17** (faster turns, to be timed in play), **MF19** (ChatGPT's ideas) and **MF20** (fixes from the growth playtest). `docs/roadmap.md` has every slice, `docs/DECISIONS.md` every decision.

## Just done
- 2026-12-28 **MF20.S1: fights can hurt again** (D-266 "S1 as built", rules 2026.12.234, merged with its PR; `docs/playtests/fights-hurt-2026-12-28.md`): measured first, 7 characters over many seeds. A failed roll of Open a Portal opens none, and from Level 4 on foes bring company. Fights that cost no HP fall from 17 to 24 of 100 to 3 to 8, wins and the pace of levels stay. Old saves load the same. **Table and play threads update to `main` and restart.** MF20.S7's eval run should see whether a narrator brings the whole group. **Next: MF20.S3.**
- 2026-12-28 **MF19.S3b: notes on clever moves** (D-265 "S3b as built", rules 2026.12.233, merged with its PR): a skill's card notes each trick, and each pair of skills where one did more because of the other, that worked in a fight; tricks without a skill get a short list. No roll or reward changes. **Table threads update to `main`, restart and republish the page.** MF19's three approved slices are built; the other ideas wait until the owner has played on, and are asked again first. **Next: MF20.S3.**
- 2026-12-28 **MF20.S2: a finished job counts** (D-266 "S2 as built", rules 2026.12.232, merged with its PR): a step that a scene settled with no roll counts through the new tool `job_step`, a finished job no longer lapses, and the Journal and Ledger say what is left. The playtest's own lost job is paid now, on a copy of its save. **Table threads update to `main`, restart, reread the play skill, run `session prompt` and `session tools` again and republish the page.** MF20.S7's eval run should see whether a narrator calls `job_step` unasked.
- 2026-12-28 **MF11.S14: the villain's story and the strange rift played blind** (D-263 "S14 as played", docs only, merged with its PR; `docs/playtests/2026-12-28-blind-villain-rift.md`, no spoilers): eleven testers, 321 turns. Both stories work and are the best loved so far. First to fix: pages whose choices can't be tapped, and a story that waits without saying where. **The PR holds story text, so never link it to the owner.** Nothing is built. **Next: the owner answers round `review-playtest-stories-2` on the form inbox.**
- 2026-12-27 **MF19.S2b: your weapon has a history** (D-265 "S2b as built", rules 2026.12.231, merged with its PR): a weapon's card says where it came from, how it was improved and the three best foes you brought down with it, also in games already running. No roll or reward changes. **Table threads update to `main`, restart and republish the page.**
- 2026-12-27 **MF18.S9: levels, spells and Talents played blind** (D-256 "S9 as played", docs only, merged with its PR; `docs/playtests/2026-12-27-blind-growth.md`, no spoilers): one tester, 88 turns, Level 7. Growing is fun, new skills most of all; after the first fight nothing hurt. The owner approved every recommendation the same day: **MF18 is closed, and the fixes are MF20** (D-266, `docs/roadmap.md`); S1 and S2 are built (above). Save, screens and raw notes hold story text: project files, `playtest-growth/`.
- 2026-12-27 **MF11.S13: the other five fixes from the story playtest** (D-236 "S13 as built", rules 2026.12.230, merged with its PR): two people can share a first name, words count beside a roll about something else, one evening stays one evening, nobody asks while somebody else waits, strong foes no longer stand alone (measured), and small faults on the page. **The PR holds story text, so never link it to the owner.** The table threads update to `main`, restart, reread the play skill, run `session prompt` again and republish the page. Later: the page says when a story is still being written (`waiting`).
- 2026-12-27 **MF11.S12: end cards agree, and quitting a story counts** (D-236 "S12 as built", rules 2026.12.229, merged with its PR): the scene that tells an end gets every line of its card, 60 card lines of the seven stories no longer name what the player could settle otherwise, "I am done with this story" is heard in a fight and asked about once it is over, and letting go has a short card. **The PR shows story text, so never link it to the owner.** The round `review-playtest-stories-1` is answered and closed. **Next: S13, the other five fixes.** Table threads update to `main`, restart, reread the play skill, run `session prompt` again and republish the page.
- 2026-12-27 **MF19.S1: four faults from ChatGPT's audit, and a home's rooms before you buy** (D-265 "S1 as built", rules 2026.12.228, merged with its PR): a lost companion's visit no longer keeps everyone else away, the same promise kept twice counts twice, the level road keeps what a crafter really got, a week at the trade shows what both tries can cost. Copies of the saves load with nothing lost. **Table threads update to `main`, restart and republish the page.** Next: mock-ups for MF19.S2 (a weapon's history) and S3 (notes on clever moves).
- 2026-12-27 **MF18.S11e: a unique Talent for every character** (D-261 "S11e as built", rules 2026.12.227, merged with its PR): new characters choose one of three made from their affinities; running games keep all they have and are offered three, once. Copies of all saves load with nothing lost. **Table threads update to `main`, restart, reread the play skill, run `session prompt` again, republish the page, and push at once when a step prints "A Talent offer was dealt".** Five parts are too weak to be dealt. **Next in MF18: S9.**

## Next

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
