# One narrator voice: what others do, where ours drifts, and a blind test (2026-12-25)

## Question and depth

The owner, 2026-12-25: "I just want the writing to connect with me more seamlessly and that just requires a consistent single style that we aren't quite on yet", with "deep research throughout GitHub and anywhere else online", also Dungeons and Dragons and Pathfinder, and "make sure this is high quality work and tested properly". Depth: deep, as asked. Cost, measured as agent tokens: 411,374 for three web sweeps, 1,575,618 for seven narrator runs, 1,682,087 for twelve readers. The main session's own tokens were not measured.

Pages were read through a summarising fetch tool, so quotes are as it returned them. We took techniques, not text, and copied no living author.

## Answer

**Use one voice, "plain and close"** (`narrator-voice/voices/plain.md`): third person, past tense, a straightforward storyteller standing beside the character, clear on one reading, with the warmth and jokes in the talk. It came first with five of six blind readers in round 2 and second with the sixth. Put it in the prompt as a short positive guide with three samples and a short reminder at the end, take out the list of don'ts, and catch worn habits in code.

The owner has not picked yet: form round `questions-voice-1`. Side by side: https://claude.ai/artifact/5yjmzHTr8VVyEBueMtk22g. Plan: `docs/specs/narrator-voice.md`.

## Findings: our own narration

Read: run `main` (22 turns), run `ashes`, and the saves of two blind playtests.

- **The owner has met several narrators.** Run `main` starts with italic jokes and stats that speak ("*Vigor 30. Apparently that is not quite enough Vigor.*", turn 7) and ends as careful reporting ("The clay split into two clean halves and fell apart on the table.", turn 19), after D-083 changed the rules in the middle. Run `ashes` is sparse. The playtest runs are whimsical.
- **The voice is defined by what it is not.** The Tone section is mostly "Not", "No", "Little", with one five-sentence sample, in the middle of a prompt of about 31,000 characters. The play skill asks the narrator to check itself; nothing measures the result.
- **Every scene has one shape.** In the 250-turn playtest the "He could... Or he could..." paragraph was in the last three paragraphs of 47 to 49 of every 50 scenes. Italics there rose from 1.2 to 12.6 per 1,000 words between the first and last fifth.

## Findings: what others do

| Finding | Source | Here |
|---|---|---|
| Say what to do, not what not to do; 3 to 5 varied examples in tags | [Anthropic, prompting best practices](https://platform.claude.com/en/docs/build-with-claude/prompt-engineering/claude-prompting-best-practices) | positive guide, samples for talk, fight and quiet |
| A model drifts from a persona within about eight rounds (older models) | [arXiv 2402.10962](https://arxiv.org/abs/2402.10962) | a reminder at the end of every turn's message |
| Fidelity to a role declines over 100 rounds and more | [arXiv 2512.12775](https://arxiv.org/abs/2512.12775) (CC BY 4.0) | the long test before release |
| A model's own earlier replies carry its habits forward | [arXiv 2602.24287](https://arxiv.org/abs/2602.24287) | old scenes in an old voice are a risk at the switch |
| Lists of banned phrases in a prompt work poorly and can backfire | [arXiv 2510.15061](https://arxiv.org/abs/2510.15061) | habits are caught in code |
| A short author's note near the end, 3 to 4 sentences | [Voyage help](https://help.voyage.io/faq/ai-instructions) | same |
| AI stories state their theme far more often than human ones (77 % against 52 %) | [arXiv 2603.04136](https://arxiv.org/abs/2603.04136) | scenes end on an event or a line of talk |
| "three details, never five"; end on an image, a question or a decision | [agentic-rpg](https://github.com/karimn/agentic-rpg) (MIT) | two or three details a scene |
| Length by the kind of scene; never repeat the player's words back | [NarrativeEngine-P](https://github.com/Sagesheep/NarrativeEngine-P) (MIT) | shorter fight turns, on the form |
| "Do not mention dice, rolls, target numbers" | [Andromeda](https://github.com/danielrod36/Andromeda) (MIT) | already our rule (NAR-04) |
| "Don't tell them they're scared; scare them." | Failbetter, writing guidelines | feelings show in deeds and talk |
| Boxed text should not say what the players' characters feel or do | The Alexandrian, on boxed text | already our rule |
| A miss is the foe's skill, not the hero's clumsiness; win first, then the cost | game-master advice for D&D and Blades in the Dark | the "roll landing" line |
| Give each person one habit of speech | common game-master advice | a card for each god and written person |

Readers of The Path of Ascension praise clear prose, side characters and easy daily life; they complain of summary in place of talk, and of lists of stats. Where sources disagree: person (most tools use "you", popular progression fantasy "he" or "she"), length, and whether to show numbers.

## The blind test

**Runs.** Ddraig's save, set back to turn 7 with earlier prose replaced by flat notes, so no run could copy an old voice. The real engine, prompt and tools; a script typed the owner's real moves and then new ones, 18 to 22 turns. One fresh agent a run, on this session's model. No turn fell back to the engine's text. Voices: today's prompt; close (over the shoulder); table (second person, present); fireside (an amused teller); lean (hard and quick). After round 1, plain, which takes today's clearness, lean's order of a blow and close's view of people. Plain was played twice, by two agents.

**Readers.** Twelve fresh agents, eight on this session's model and four on Sonnet. Each read whole playthroughs in a different order, not told which was which. Half were told the owner's taste in the owner's words, half only that they enjoy fantasy. Marks out of 10; `python docs/research/narrator-voice/tally.py` prints every average.

| Round 2, six new readers | One person throughout | Wants the next scene | Close to the people | Clear on one reading | Places given |
|---|---|---|---|---|---|
| **plain** | 8.8 | 8.8 | 9.0 | 8.4 | 1, 1, 1, 2, 1, 1 |
| today | 6.8 | 7.2 | 6.4 | 8.5 | 4, 4, 2, 1, 4, 2 |
| close | 7.8 | 7.5 | 7.1 | 6.4 | 2, 2, 3, 4, 2, 4 |
| lean | 7.8 | 7.2 | 6.5 | 5.9 | 3, 3, 4, 3, 3, 3 |

| Round 1, six readers | One person throughout | Wants the next scene | Close to the people | Clear on one reading | Places given |
|---|---|---|---|---|---|
| close | 8.5 | 8.1 | 8.2 | 6.9 | 1, 1, 1, 3, 3, 4 |
| lean | 8.9 | 8.1 | 7.4 | 6.9 | 3, 3, 3, 2, 2, 2 |
| table | 8.2 | 8.0 | 7.3 | 7.0 | 2, 2, 2, 4, 4, 3 |
| today | 8.2 | 7.5 | 6.7 | 9.2 | 5, 5, 5, 1, 1, 1 |
| fireside | 8.0 | 6.7 | 6.0 | 6.3 | 4, 4, 4, 5, 5, 6 |
| the owner's scenes as played | 3.8 | 5.0 | 4.8 | 8.2 | 6, 6, 6, 6, 6, 5 |

In round 1 the last three readers, who knew the owner's taste, put today's clear prompt first; the first three put it fifth. No voice was both clear and warm, hence the blend.

### What didn't hold up

- **The closing choices.** Asking for variety was not enough: a "could... or" paragraph was in 15 of 22 and 20 of 21 scenes of the plain runs (17 of 18 with today's prompt). It is the habit readers named most.
- **Length.** 315 and 295 words a scene on average, against about 250 asked.
- **Ysmere.** Chatty in one run, grand in another, in capitals in today's. A voice for the telling doesn't fix a voice for a person.
- **Small slips.** One plain run invented an inn before canon's name for it reached the brief, and got a day wrong. One run ended with the clock behind the story.
- **Clearness.** Plain is not above today's prompt there (8.4 against 8.5).

### Limits of the test

- Readers are AI, and share habits with the narrator. They can say that a voice changes, not that it connects with the owner.
- One start and one story, about 20 turns. Nothing here shows turn 200. Sarina's run was not replayed.
- Plain was written after reading round 1, though its readers were new. It has two runs and the others have one. The taste readers were given D-083's words, which today's prompt was written from, so round 1 leans its way with them.
- Marks compare stories read side by side: the same "today" text got 8.2 for consistency in round 1 and 6.8 in round 2.

## Inputs

- `docs/research/narrator-voice/`: the five voice texts tested, `scores.json` and `tally.py`.
- Outside the repo, in the project's files under `pantheon-plan/tools/narrator-voice/`: the harness, briefs and transcripts. The transcripts hold story threads the owner hasn't reached, so don't show them.

## Not searched

- The Path of Ascension, Cradle or any novel's text; only what readers say about them.
- Reddit (blocked), NovelAI and KoboldAI guides, Matt Colville, Dimension 20, tie-in novels, the Choice of Games style guide.
- Controlled studies of attention to read-aloud text: none found with the searches made. "Players stop after two or three sentences" is hearsay.
- Other models as the narrator. A cheaper or local one may hold the voice less well.
