# Research: features from two blind playtests (2026-12-22)

## Question and method

The owner: "Ok do another round of features to add from two blind playtests, 2 independent blind reviewers, and one adversarial reviewer". This is round 2; round 1 is `2026-12-22-features-worth-adding.md` (D-161, all built).

- **Plays:** two player agents, each with a fresh narrator agent, on throwaway saves at `main` f837a5e. Both used the real Table page at phone size in Chromium, by its own buttons and text box. 17 committed turns each: the opening and 16 more. A break "until the next day" fell at turn 9. No run of the owner's was opened.
- **Blind reviewers:** two agents, each given only the two transcripts and the page's tabs at the end. They did not see the players' wish lists, round 1 or each other.
- **Adversarial reviewer:** one agent with the 15 combined ideas, the transcripts, the code and DECISIONS at `main` ef08d3f.
- **Cost:** 1,125,200 tokens as the agents reported them: plays 622,541, blind reviewers 268,925, adversarial reviewer 233,734. An earlier try at the plays stopped at a usage limit before its first turn; its cost is not counted.

**Limits.** All were Claude agents. The project's instruction files load into every agent, so none was fully blind: each said so, and each said it opened nothing else outside its brief. Both characters were Tier 1 and ended at Level 3 on the day they began. The plays never reached a week off, a home, a companion or a returning grudge. They say nothing about turn 200, and nothing about what is fun for the owner (GAME-06). In play A the narrator skipped a preview once and dropped part of a typed move once.

## Answer

**Picked (owner, 2026-12-22, form round `review-features-1`, D-185):** all ten kept, the three contested ones included; none cut. Build ideas 1, 2 and 5 now, the rest after the owner has played. The owner left no written notes. Build order: `docs/roadmap.md`, milestone MF2.

Ranked by judgement; sizes are estimates.

| Rank | Idea | Evidence | Gap in the code (at ef08d3f) | Size |
|---|---|---|---|---|
| 1 | Reasons beside the odds | A15 and B16 prepared and saw the same word | `preview.preview_text` gives stat, difficulty and word only; "possible" spans 35 to 64 (`checks.ODDS_BANDS`) | Small |
| 2 | Peaceful wins pay | B14 to B16 | `loot.pay_kills` pays only foes at 0 hits; `tools._grant_xp` refuses in the turn a fight ends | Small |
| 3 | Story things you hold, with their words | A17, B5 to B12 | `tools._adjust_inventory` refuses anything off the item list | Small to medium |
| 4 | One edge from groundwork | A15 to A16 | No groundwork in a scene gives a bonus to spend; a week's lead does (D-178) | Small to medium |
| 5 | Finish a vow early | A17: book in hand, vow at 1 of 4 | Rolls only, 3 turns apart; amends D-177 | Small |
| 6 | People take a part in a plan | B12 to B13 | Trust moves only a check that `asks` (D-167); prompt line first | Small |
| 7 | Class evolutions in the Codex | A8 | The Codex lists base classes | Small |

**Contested**, on the form with both sides, as ideas 8, 9 and 10 (all kept): the flaw as a paid temptation (both blind reviewers for, adversarial against), rivals' next steps on show (against: game days hardly pass, and it spoils surprises), more people in the home (parked until a home has been lived in).

**Dropped:** marks for failed rolls (pays for failing; it rests on one streak of six), a score with the rival, a page of town gossip, a theory board (the narrator would be the judge), named steps in a bond (trust and companion stories cover it), and a raised companion (the bonded beast, D-181, merged during the round).

**Protect:** failure that moves the story, typed ideas taken seriously, and people with their own wants. All four blind agents named some of these unprompted.

## Defects found

All fixed. The text box: PR #182. The double quote: already on `main`. The other seven: PR #183 (D-183), each reproduced by a failing test first.

- The page's text box stops at 300 characters with no warning (`docs/play/pantheon-table.html`, `ownText`); both players lost the end of a move. Fixed in PR #182: it takes 1,000 characters, counts down the last 200 and never cuts.
- A typed move holding a double quote threw in `showSent` and locked the page until a reload (three times in play B). Already fixed on `main` (`CSS.escape`); not replayed.
- `register_hook` descriptions are printed to the player ("Consequence noted"), and nothing in the tool's text says so: in play B one gave away who was behind a door. Fixed in PR #183.
- The Character tab still shows a debt after its thread is resolved (B9, B17). Fixed in PR #183.
- Reported by the narrators, reproduced and fixed in PR #183: `session tools` printing nothing in the middle of a turn; a refused `session finish` exiting 0; a `cast` with `vow` that moved no vow and gave no reason; cooldowns learned only from a refusal; a rift job that points to a rift the engine has no id for.

## Not searched

- Web sources and other games: round 1 covered them, and the owner asked for playtests.
- The affinity rules, Tier 2, and any run past turn 17.
- The narrator test suite was not run.
