# Handoff

Updated: 2027-01-02. A fresh session must be able to continue from this file alone. Keep it to 60 lines; move finished entries to `docs/archive/handoff-YYYY-MM.md`.

## Phase
M0 to M6 and the feature milestones up to MF16 are built, but for what "Next" and "Open questions" name. In progress: **MF11** (written stories), **MF17** (faster turns, to be timed in play), **MF19** (ChatGPT's ideas), **MF20** (fixes from the growth playtest) and **MF22** (small jobs after MF21). `docs/roadmap.md` has every slice, `docs/DECISIONS.md` every decision.

## Just done
- 2027-01-02 **MF23.S5: the design of Level 10 evolutions for characters with affinities, approved** (D-327, docs only, merged with its PR, `docs/specs/evolutions.md`): the owner took every recommendation on round `questions-evolutions-1` (closed). One much-used skill evolves, with four choices written for that character; clearly stronger than a growth, up to 10 more hard fights won in 100.
- 2027-01-02 **MF22.S17: a pick between turns keeps the choices** (D-316 "MF22.S17", rules 2026.12.263, merged with its PR): it always did; outside a fight they are tapped in the words of the scene. New: a choice that starts a fight with a conjured weapon closes when its path is swapped out. Old saves load the same. **Table and play threads update to `main`, restart and reread the play skill;** the page's file, the prompt and the tools didn't change.
- 2027-01-02 **MF22.S16: every skill will grow in its own ways, approved** (D-325, docs only, merged with its PR): the owner took every recommendation on round `questions-true-growth-1` (closed). Five ways a skill, written when a character learns it; a growth waits until they exist; evolutions for characters with affinities get a design of their own.
- 2027-01-02 **MF22.S15: a fight you would probably lose is told first** (D-323, rules 2026.12.262, merged with its PR; `docs/playtests/forecast-2027-01-02.md`): before a floor or a fight where the chance to win is under 55 in 100, a card says so, with the chance and what would help, and waits for Go or Back off. In a fight that goes badly the page and one of the choices show a way out. No foe changed. Old saves load the same. **Table and play threads update to `main`, restart, reread the play skill, run `session prompt` and `session tools` again and republish the Table page.**
- 2027-01-02 **MF22.S11: Conjure Weapon makes more** (D-319, rules 2026.12.261, merged with its PRs; `docs/playtests/conjure-weapon-2027-01-02.md`): no roll outside a fight; a thin sword and a round shield for everybody who has it; two weapons at once with Inventive Formula; five ways to grow of its own. A use of any skill that takes no roll now counts toward its growth, 3 a day. Old saves load the same. **Table and play threads update to `main`, restart and run `session prompt` and `session tools` again;** the page and the play skill didn't change. In `Stair` the open story thread about the weapon's shapes can close.
- 2027-01-02 **MF22.S14: allies take turns of their own in fights** (D-322, rules 2026.12.260, merged with its PR): anyone who would fight joins for that fight alone, companion or not, at most three beside the character; `start_fight` and `session finish` stop when one is forgotten; help outside the rolls heals twice a fight. Old saves load the same, in a fight too; `Stair` can call `join_fight` for Sorrel now. **Table and play threads update to `main`, restart, reread the play skill, run `session prompt` and `session tools` again and republish the Table page.**
- 2027-01-02 **MF22.S13: a day of rest brings people and duties** (D-321, rules 2026.12.259, merged with its PR; `docs/playtests/eval-2027-01-02-d.md`): the engine names a thread or a person for each day of rest or away, now and then a quiet day with its reason, and `finish` asks once when the scene has none of it. What ran out meanwhile is told, and people named without a card are listed. Old saves load the same. **Table and play threads update to `main`, restart and run `session prompt` again;** the page, the tools and the play skill didn't change.
- 2027-01-02 **MF22.S12: new skills work right after a rest** (D-320, rules 2026.12.258, merged with its PR): a skill learned between a full rest and the next fight or day may bring its path at once, and an offer says first when its path isn't carried. Old saves load the same; `Stair` has moved on into a fight, so it gets that choice after its next full rest. **Table and play threads update to `main`, restart, reread the play skill and write the open screen again;** the page's file, the prompt and the tools didn't change.
- 2027-01-02 **MF22.S9: Mana Blade grows in its own ways** (D-317, rules 2026.12.256, merged with its PR): five ways built on its core (through blocks, siphons mana) take the place of the shared ones, and Rewrite It gives Mana Blade these at each full rest. The owner's rule for every skill: growth, evolutions included, stays true to what the skill is for. The other skills still wait for it (D-317 "Not done"). Old saves load the same. **Table and play threads update to `main`, restart and republish the Table page;** the prompt, the tools and the play skill didn't change.

## Next

0. **MF22:** S1 and S4 to S17 are built. S2 (Held Edge) and S3 (faster tests) wait for their conditions in `docs/roadmap.md`. The owner reads the new narrator in play. From MF21 the owner still compares `Stair`'s Character tab with ChatGPT's page, then plays one turn. Don't merge `codex/chatgpt-table` whole. **MF23, growth true to each skill, is next** (`docs/specs/true-growth.md`): S1 first, before `MainG` is played on (Feeding Vine grows after 1 more use), then S2 for `Stair`'s skills. S6, the evolutions, is designed (D-327) and is built before `Stair` (Level 5) reaches Level 8, when the picks come.
0. **Faster turns** (D-252, milestone MF17, `docs/specs/faster-turns.md`): **all four slices are built, and S5 (fewer refused saves).** The table thread updates to `main`, rereads the play skill and republishes the page once more. **Next: time the live page after the owner has played on it;** then the owner decides on an app, and MF17 gets its close-out round.
0. **Closed, with an audit at the phase's end:** MF7 to MF10, MF12 to MF16, MF18 and MF21 (rounds `milestone-close-*`; their old lines are in the archive). MF5.S3 to S6 wait until the owner has played. **Next: MF17's timing, MF11, MF19, MF20, MV.S4 and the playtests left** (`docs/roadmap.md`).
0. **MF3 a fated start** (D-206, D-207): S1 and S2 are built, all 19 Legendary Talents are on. The owner starts Garin and Ddraig (runs `newtest`, `MainB`) again from scratch and plays. Left: the milestone's close-out round; growth for Legendaries waits for the Talents' growth round.
0. **MT Talents** (D-197, approved 2026-12-23): all three slices are built. Left: growth gets its own form round before a character nears Tier 2. **MF18.S11a (2026-12-27): one unique Talent at the start, feats from levels, the design, approved** (D-261, `docs/specs/unique-talents.md`, docs only, merged with its PR; page https://claude.ai/artifact/SnNjqANkJqbu3S9XHZMp5h). **S11b is built. S11c (2026-12-27): the parts of all 27 affinities are written, played in test fights and approved, texts only** (D-261 "S11c", `docs/specs/unique-talent-parts.md`). Merged with its PR 488. **S11d and S11e are built, so every character has one (above).** How a unique Talent grows with a new Tier is not settled.
0. **After the playtest answers**: the owner's own play to Tier 2 decides the Trial odds (about 45 % at a main stat of 60) and the Stair's group sizes; unspent coin waits for later content.
0. **Balance** (kit2, D-114) waits on the owner's playtest.
0. **M3** (memory): left is the owner's long phone session.
0. **M2.5 S1 merged** (D-085). Left: J4, the owner plays the opening on the phone page. G-44/G-45 built (D-070): `cure_injury healer=shrine_priest|physician` (5 gp, 3 days), `last_shrine` set by a full rest at a shrine, Reckonings wake there.
2. **Skill designs and reworks start at `docs/specs/skill-design.md`** (D-253, built 2026-12-26 and merged with its PR, tools and docs only). Its `fight` command plays a design's paths. Left: time the first real design whole; practice ones took about 7 min 30 s against 13 min 30 s before.

## Open questions
- Did MF21 make developing ideas more tedious? Asked on its close-out round, which recommends no answer; the owner hasn't said.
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
