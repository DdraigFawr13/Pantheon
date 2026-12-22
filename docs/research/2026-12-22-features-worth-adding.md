# Research: features worth adding (2026-12-22)

## Question and depth

The owner: "Do a round of research on any similar systems you can find and determine what features you could add that would add value to this game or deepen the player experience. Report back with a list ranked on value added."

Depth: Quick (web searches and pages in this session, plus a check of the code). The owner gave no depth, so I chose it. Cost not measured; Quick's measured range is $0.07 to $0.74 a task (research skill), and this run was longer than a typical one.

## Answer

Phone version, with what each idea looks like in play and its risk: https://claude.ai/artifact/Vxn3D93itobDg7nMSJBFJt

The owner approved all 11 on 2026-12-22 and set the build order (D-161): 4, 9, 8, 3, then 1, 2, 5, 10, then 6, 7, 11. The ranking below is judgement, not a measurement. Sizes are estimates (small about 1 build session, medium 2 to 3, large 4 or more).

| Rank | Feature | Size | Gap in the game today | Main risk |
|---|---|---|---|---|
| 1 | People who remember you | Medium | `Npc` holds name, role, tier, disposition and turn (`engine/state.py`); both `disposition_changed` emits in `engine/tools.py` move it one step up, none down | Slower turns |
| 2 | One companion | Large | No ally slot in fights (`docs/playtests/2026-12-01-fight-playtest.md` finding 8); 47 of 822 `skills.yaml` rows name an ally or companion in `fx`; Wildkin's Bonded Beast is not in `combat.yaml` traits; on D-015's "after" list | Balance is tuned solo |
| 3 | Bounties and rifts that don't run out | Medium | 4 bounties, each takeable once (`_take_bounty`); 1 rift, 6 floors, 9 foe kinds; 1 arc | Samey jobs |
| 4 | Titles for feats | Small | `titles.yaml` has 1 title; `grant_title` is called only from `engine/rifts.py`; canon promises "firsts and feats" | Bonus creep |
| 5 | Foes with a grudge | Medium | `Foe` lives only in the fight; only the written rival persists | Patent if ever public |
| 6 | The player's own vows | Small | Hooks come from the narrator or the engine only | XP farming |
| 7 | Time between adventures | Medium | `train`, `craft` and rest are separate actions | A menu feel |
| 8 | A bestiary that pays off | Small | The Codex shows tier, threat, met and brought down | Little |
| 9 | Where you left off | Small | Threads show `description` only; `source_choice` is stored but not shown | Little |
| 10 | A place of your own | Large | Holdings are on D-015's "after" list; no coin sink yet | Hollow without 1, 2 and 7 |
| 11 | Past characters live on | Medium | Runs are separate (D-149) | Pays off late |

My suggestion before the owner chose: 4 and 9 first (small), then 1 (2, 5 and 10 build on it), then 3, then 2 starting with the Wildkin's beast.

Left out: a full party, images and voice (deferred in the roadmap); AI-run lives for every character (turn time, D-160); hunger and thirst upkeep (short sessions).

## Findings

Pages were read through a summarising fetch tool. Quoted words are as that tool returned them; check the source before reusing one.

1. **Voyage** (Latitude, 2026-04): NPCs remember earlier dealings; a betrayed one may avoid you or become a rival (paraphrase). https://techcrunch.com/2026/04/21/voyage-is-an-ai-rpg-platform-for-creating-custom-gaming-worlds-with-ai-generated-npc-interactions
2. **NarrativeEngine**: three tiers of NPC wants; relations are "directed relationship edges (−3 to +3) that evolve based on goal outcomes and collisions." https://github.com/Sagesheep/NarrativeEngine-P/wiki
3. **Study of AI game masters**, 12 participants: the version that was "not just going to accept anything" was preferred. https://arxiv.org/html/2502.19519v1
4. **Everweave reviews**: "it forgets to apply some skills"; "my inventory doesn't change." The engine already guards against both (ENG-01). https://ca.trustpilot.com/review/everweave.ai
5. **RPG OS**, a 30-session test: old goals stayed active after completion, and "the saved state no longer matched what actually happened." https://forum.level1techs.com/t/i-built-a-file-backed-ai-game-system-and-stress-tested-it-for-30-sessions/256125
6. **Baldur's Gate 3**: "half of a percent of all players reached the final fight without having ever recruited any companions". https://gamesradar.com/under-1-of-baldurs-gate-3-players-reached-the-end-with-no-companions-but-this-still-has-unique-dialogue-we-are-chasing-that-feeling-of-absolute-freedom
7. **Against companions**: one author's subjective trope list of top-rated LitRPG puts a solo main character among the most common. https://redlib.belloworld.it/r/ProgressionFantasy/comments/1ayhz8j/are_these_are_most_popular_tropes_in_litrpg_a
8. **Dungeon Crawler Carl achievements**: liked for humour, a distinct voice and unpredictability (paraphrase). https://booksofbrilliance.com/2026/11/28/dungeon-crawler-carl-achievements-explained/
9. **Nemesis system**: "if you're just steamrolling everybody it doesn't emerge." https://gamedeveloper.com/design/upgrading-the-nemesis-system-for-i-middle-earth-shadow-of-war-i- . Patent reported to run until 2036; claims not read. https://www.techradar.com/gaming/shadow-of-mordors-nemesis-system-will-remain-warner-bros-property-until-2036
10. **Ironsworn**: "making and completing vows isn't just a setting detail"; it is how a character gains experience. https://gnomestew.com/ironsworn-review/
11. **Blades in the Dark**: six downtime activities, long-term projects on a clock. https://roll20.net/compendium/BITD/Rules:Downtime%20activities
12. **Quest logs after a break**: remind the player of "who wanted your help and why the unfinished task mattered." https://consolepulse.com/the-pulse/quest-logs-after-a-break

No strong outside evidence was found for 3, 8, 10 and 11; they rest on the gaps in the table and D-015.

## Inputs

Counts were taken at `main` 840ec99 by `grep` over `world/data/*.yaml` and `src/pantheon/`. The skill count matches `ally`, `allies` or `companion` as whole words inside `fx: "..."`. Sealed canon, secret canon and arc text were not read.

## Not searched

- AI Dungeon's own update list: the help page only links to a page I did not open.
- Friends & Fables beyond its changelog, which listed no such gameplay features.
- What LitRPG readers want, by survey: none found with a stated sample and method.
- Hands-on play of any of these games: out of Quick depth.
- GitHub issues of the open-source projects, and the patent's claims: out of Quick depth.
- Provider terms and pricing: no library or service is being chosen.
- Morgan's other repos' LESSONS: not searched; no shared mechanism to compare.
