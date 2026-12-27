# Telling scenes like a dungeon master (2026-12-27)

## Question and depth

The owner, two minutes after `MainG`'s turn 13 was saved (a fight turn, the first scene there in the plainer voice): "like you're the dungeon master in these scenarios so look up skills and see what could help here. Look up how the dialogue works in roleplaying games like this and maybe do a better job? The fights still feel a bit like they are lacking descriptiveness and like scene building and world building I guess." Depth: quick (the owner asked for the search itself), six web searches and fourteen pages, one of which failed to load. Pages were read through a summarising tool, so the quotes are the tool's. Methods only: no text and no skill was copied or installed.

## Answer

1. **The narrator never gets the place.** Each rift floor has a line of description and each foe a line in the Codex, and neither reaches a turn's brief. The narrator has been guessing at both. This is the cheapest fix and the surest.
2. **A fight turn tells the player's move and little else.** Dungeon masters use the turn between two moves for what the foes do, what the last blow did and how the place has changed.
3. **A talk works when each person wants something and the scene stops on a question to the player.** Then the choices are things to say.

## What our own scenes show

| Found | How |
|---|---|
| A floor's `text` ("A long stair with water running down every step; slick, dark, loud.") is not in the brief of a turn on that floor | `session begin` on a copy of `MainG` at turn 13: 38,501 characters, no match for the line. `_rift_view` (`narrator/assemble.py`) sends the floor's name, tier, feature and foe kinds, not `text`; no other code in `src/pantheon` reads a floor's `text` |
| A foe's `codex` line is not in the brief either | `codex` is read only in `ui/cli/session.py`, for the page |
| The same story summary is printed under each known person in it | about 2,000 of the 38,501 characters are lines given before; the two descriptions together are about 150 |
| The scenes of `MainG` run 263 to 345 words, 39 to 69 of them the closing choices and 14 to 75 of them speech | counted over its 13 scenes |
| In `MainG`'s five fight turns (6, 7, 8, 12, 13) the people beside the character call out and hold the lamp, and the light and sound of the place hardly come up | my reading, not a count |
| `MainG` has Violence on graphic, and its wounds are told mildly | the brief of turn 13; my reading |

## Findings

| Finding | Source | Used here |
|---|---|---|
| "Two or three sharp sensory details beat a paragraph of exposition every time"; every minor character gets one or two traits of their own; people "lie, withhold, pursue agendas independently" | [claude-dnd-skill](https://github.com/neuralinitiative/claude-dnd-skill/blob/main/skills/dnd/SKILL.md) (no licence shown, so nothing is taken from it but the idea) | few details, well chosen; people with aims |
| Another such project has a file on narration, but its public page doesn't show it | [claude-dnd-dungeon-master](https://github.com/owlot/claude-dnd-dungeon-master) (MIT) | nothing |
| Until something is described in the story, it hasn't happened. Short for most blows, more for a killing blow or a turning point. A foe's turn is scene-setting for the player's next one | [The Angry GM](https://theangrygm.com/manage-combat-like-a-master/) | longer at the start, turn and end of a fight |
| Tell the action as well as the result; a miss comes from the foe or the surroundings, never from a clumsy hero | [DMDavid](https://dmdavid.com/tag/narrating-combat-actions-and-outcomes/) | the rule on misses |
| Move people through the space, into and around things | [The Alexandrian](https://thealexandrian.net/wordpress/46805/roleplaying-games/random-gm-tip-visualizing-combat) | one change in the place each turn |
| Before each move, say what has just happened and what threatens now | [Sly Flourish](https://slyflourish.com/guide_to_narrative_combat.html) | the end of a fight turn |
| A person to play needs a look, a manner, an attitude and what the players should get from them | [The Alexandrian, NPC template](https://thealexandrian.net/?p=37916) | a want for each speaker |
| Larian worked as "weird Dungeon Masters": "The main character of the game is the person playing the game" | [PC Gamer](https://www.pcgamer.com/games/rpg/larian-gave-baldurs-gate-3-its-acclaimed-reactivity-by-approaching-it-as-weird-dungeon-masters/) | the scene waits for the player's answer |
| In Baldur's Gate 3 a talk is a fork, who you are opens lines, and a failed roll leads somewhere else | [CGMagazine](https://www.cgmagonline.com/articles/baldurs-gate-3-redefined-crpg-dialogue/) | choices to say; the `tag` for a line only this character has exists already |
| Small people have a life outside the plot, and answer small things the player did | [Game Developer on Disco Elysium](https://www.gamedeveloper.com/business/understanding-the-meaningless-micro-reactive-and-marvellous-writing-of-i-disco-elysium-i-) | Dunmore's own worry in the sample |
| Twelve players preferred an AI game master whose people had motives of their own over one that flattered them; one called the older one "more of a lush description" | [Static vs. Agentic Game Master AI](https://arxiv.org/pdf/2502.19519) (small sample, the authors warn) | aims before adjectives |

**Where sources disagree with the owner.** One of these skills asks for "sensory atmosphere" at every opening, and [praise for Baldur's Gate 3](https://www.katclay.com/why-baldurs-gate-3-is-a-masterclass-in-game-writing/) names subtext, people saying one thing and meaning another. The owner dislikes flowery text and lines that need decoding (D-235, "Plain talk"), so description is of things that matter to the fight or the talk, and people say what they mean, though they may hold something back and be seen to.

## Not searched, or not read

One study of players' views on generated dialogue refused to load (ACM, 3742413.3789221), the last part of the arXiv paper was not read, and neither were the skills' other files, any video of play, books on running games, or the text of Baldur's Gate 3 itself.

## Samples

`MainG` turn 13 and run `main` turn 15, each retold by hand at two lengths from the same moves and results: https://claude.ai/artifact/1XLpdeQK1d4LnuD8GJzMCs. Made with `/mnt/project-files/pantheon-plan/tools/dungeon-master/`. They were not written by the game's narrator, so whether it reaches them is for the build to show.
