# One narrator voice: what others do, where ours drifts, and a blind test (2026-12-25)

## Question and depth

The owner, 2026-12-25: "I just want the writing to connect with me more seamlessly and that just requires a consistent single style that we aren't quite on yet", with "deep research throughout GitHub and anywhere else online", also Dungeons and Dragons and Pathfinder, and "make sure this is high quality work and tested properly". Depth: deep, as asked. Cost, measured as agent tokens: 411,374 for three web sweeps, 1,575,618 for seven narrator runs, 1,682,087 for twelve readers. The main session's own tokens were not measured.

Pages were read through a summarising fetch tool, so quotes are as it returned them. We took techniques, not text, and copied no living author.

## Answer

**Use the in between voice as rewritten after the owner's answers: `narrator-voice/voices/mid-4.md` (see "After the owner's answers").** The owner liked none of the first voices. The first answer, superseded, was: use one voice, "plain and close" (`narrator-voice/voices/plain.md`): third person, past tense, a straightforward storyteller standing beside the character, clear on one reading, with the warmth and jokes in the talk. It came first with five of six blind readers in round 2 and second with the sixth. Put it in the prompt as a short positive guide with three samples and a short reminder at the end, take out the list of don'ts, and catch worn habits in code.

The owner picked in between on form round `questions-voice-2`; they approved the rewritten one to build on. Page https://claude.ai/artifact/5yjmzHTr8VVyEBueMtk22g. Plan: `docs/specs/narrator-voice.md`.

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

## Second try

The owner on the first voices: "They all have things I don't like too much"; "Some of the metaphors were dead giveaways of ai and some of them were too flowery while some lacked any engaging level of description and other things in between"; and "I like joe Abercrombie I think is my favourite author but I'd like a writing style more similar to top litrpg series like path of ascension, and primal hinter" (read as The Primal Hunter).

**Traits taken, in our own words.** Counts are a summarising tool's estimates, not ours.

| Trait | Source |
|---|---|
| Close third person; thinking folded in; feelings named outright 15 to 20 times in about 2,600 words, shown by the body 3 to 5 times; 2 to 4 figures of speech per 1,000 words; fights step by step | [The Primal Hunter, chapter 4](https://www.royalroad.com/fiction/36049/the-primal-hunter/chapter/557914/chapter-4-first-battle) |
| Readers like clear fights and progress; they complain of repeated stat tables, padding and talk that is summarised | [Goodreads](https://www.goodreads.com/book/show/60111529), [FanFiAddict](https://fanfiaddict.com/review-the-primal-hunter-by-zogarth/) |
| Readers like clean prose without flourish, banter and a world that explains itself; they skip long power sums | The Path of Ascension on [Royal Road](https://www.royalroad.com/fiction/40920/the-path-of-ascension) and [Goodreads](https://www.goodreads.com/book/show/97458422) |
| The telling takes on the character's words and grudges; blunt, clumsy violence; comparisons from ordinary life; talk that dodges the question; flat last lines | Joe Abercrombie, [The Devils, chapters 1 to 3](https://reactormag.com/excerpt-the-devils-by-joe-abercrombie-chapters-1-3/) and [7 to 9](https://reactormag.com/excerpt-the-devils-by-joe-abercrombie-chapters-7-9/), [Red Country, chapter 1](https://www.hachette.co.uk/extract/2012/10/15/red-country-chapter-one/) |
| AI stories show emotion through the body 81 % of the time against 38 % for human ones, and name it 8 % against 29 % | [arXiv 2604.03136](https://arxiv.org/abs/2604.03136) |

The last row reverses a rule of the first voices, which told the narrator to show feelings only in deeds.

**Runs.** Same save and moves as before, 13 turns each, no fallbacks: straight (`voices/lit.md`), in between (`voices/mid.md`), with grit (`voices/grit.md`). **Readers:** four fresh agents on this session's model, given the owner's words, five stories without labels (the first 13 turns of "today" and of one "plain and close" run were the other two), and asked to list every line that sounds like AI. Marks out of 10, lower is better for "flowery" and "thin" (`scores-second-try.json`):

| Voice | Places | Reads like LitRPG | Good human author | Flowery | Thin | Next scene | Clear |
|---|---|---|---|---|---|---|---|
| **straight LitRPG** | 1, 1, 1, 2 | 7.0 | 7.0 | 1.2 | 2.2 | 7.8 | 9.0 |
| in between | 2, 2, 3, 1 | 5.8 | 6.8 | 2.2 | 2.2 | 7.8 | 7.8 |
| today | 4, 3, 2, 3 | 6.5 | 6.0 | 2.2 | 2.5 | 6.5 | 8.5 |
| with grit | 3, 5, 4, 4 | 4.5 | 6.5 | 2.8 | 3.0 | 6.8 | 6.5 |
| plain and close | 5, 4, 5, 5 | 2.5 | 6.0 | 3.8 | 3.2 | 6.0 | 6.0 |

**What didn't hold up.** Dry one-liners at the end of paragraphs, which every reader called a sign of AI, worst with grit and still there in the straight voice. The same short "He was delighted." each time. A menu of choices in 10 of 13 straight scenes. Scenes of 291 to 307 words against 250 asked. New skills named but hardly used.

**Limits.** One Primal Hunter chapter was read, through a summarising tool; other chapters, and all of The Path of Ascension, are closed to it, so that series is known only from reviews. No published human narration was among the blind stories. The marks were copied by hand from the readers' replies. The first round's readers misjudged the owner's taste, so these may too. Cost, measured as agent tokens: 614,783 for the runs and 525,215 for the readers.

### One rewrite against the dry one-liners

The three voice texts were rewritten at the source (`voices/lit-2.md`, `mid-2.md`, `grit-2.md`): a paragraph stops on something that happened or was worked out, humour stays in talk and plans, and no sample ends on a quip. Same save and moves, 13 turns each, no fallbacks. Four new blind readers compared them with the earlier straight and in between voices, counted the paragraphs that end on a quip, and quoted every line that sounds like AI (`scores-third-check.json`):

| Voice | Places | Quips a scene | AI-sounding lines per 1,000 words | Reads like LitRPG | Good human author | Next scene | Clear |
|---|---|---|---|---|---|---|---|
| straight | 3, 4, 3, 2 | 1.5 | 4.9 | 7.2 | 6.2 | 7.5 | 8.0 |
| in between | 5, 5, 5, 5 | 2.1 | 5.9 | 5.0 | 4.8 | 6.8 | 7.0 |
| straight, rewritten | 4, 1, 2, 4 | 1.1 | 3.2 | 6.2 | 7.2 | 7.5 | 8.2 |
| in between, rewritten | 1, 2, 1, 1 | 1.2 | 3.4 | 6.8 | 7.8 | 8.0 | 8.5 |
| with grit, rewritten | 2, 3, 4, 3 | 1.6 | 4.5 | 5.5 | 7.2 | 7.5 | 6.8 |

**Result: fewer, not gone.** Quips fell 28 % in the straight voice and 42 % in between; AI-sounding lines fell 35 % and 42 %. About one quip a scene is left, and the owner's page shows the rewritten passages and says so. It suggests no voice. The counts are the readers' own, from reading. The earlier grit voice was not in this check, so its change is unknown. The rewritten in between voice came first with three of four and the rewritten straight voice with one, so those two are close; the straight one lost some of its LitRPG feel (7.2 to 6.2). A menu of choices is still in 7 of 13 straight scenes and 12 and 13 of the others. The build should start from the rewritten text of the voice the owner picks, count quips in code, and give levels and new skills more room.

An official sample of The Path of Ascension was looked for again: the publisher's page has no excerpt, and the shop's sample refuses our tools. Cost in agent tokens: 654,559 for the runs and 517,700 for the readers.

## After the owner's answers

**Answers, round `questions-voice-2`, 2026-12-25.** Voice: in between. Description: the middle of three levels. Feelings: neither line, with the note "The second one is better but feels a little choppy" (the second showed the feeling, the first named it). Comparisons that bug them: the pond, the wasp and the river; not the cellar door. One-liners that bug them: both of the teller's sums about shards; not the one about fighting with his feet, nor a spoken joke. No default vetoed.

This goes against the arXiv row above and the "feelings named" rule of the second try. The owner's word decides: show the feeling, but in a joined sentence.

**The owner's own novel** (a private repository, read at their request; nothing is quoted here). What it adds: a paragraph carries one small piece of experience, in sentences of mixed length; feeling comes through what the person notices, does or chooses; people talk while they work, and finish a thought; a comparison is rare and homely; magic is a craft, with a felt sense given once, then effect, limit and cost; each step of a fight is a new problem; no scene or paragraph ends on a clever line. Our rough script counts, to be read as estimates: the novel's chapters name about 0 feelings per 1,000 words where the voice as picked named 3.2, and 42 to 54 % of its speech shares a paragraph with action against 24 %.

**Runs.** Same save and moves, 13 turns each, no fallbacks. `voices/mid-3.md` took in the answers and the novel's traits. Its readers liked it but counted 19 comparisons and 10 dry remarks, so `voices/mid-4.md` allows a comparison only for a new feeling in the body, gives sizes as sizes, and tells the teller to add no remark. Two fresh blind readers for each, against the voice as picked, in both orders (`scores-after-answers.json`; averages of two readers, counts over 13 scenes):

| | picked (`mid-2`), first pair | `mid-3` | picked (`mid-2`), second pair | `mid-4` |
|---|---|---|---|---|
| Preferred by | 0 of 2 | 2 of 2 | 0 of 2 | 2 of 2 |
| Feelings named outright | 13.5 | 4 | 11 | 2.5 |
| Comparisons | 7.5 | 19 | 5.5 | 6 |
| Dry remarks by the teller | 4.5 | 10 | 5 | 8 |
| Lines that sound like AI | 5 | 7 | 4.5 | 4 |
| Choppy (lower is better) | 3.5 | 1.5 | 3 | 1 |
| Thin (lower is better) | 3.5 | 1 | 3.5 | 1.5 |
| Good human author | 7 | 8 | 7 | 8 |
| Reads like LitRPG | 6.5 | 6.5 | 6 | 6 |
| Clear | 8.5 | 7 | 8 | 6.5 |

Most of the comparisons left in `mid-4` are sizes ("as big as a loaf"); by our script it has 0.2 similes per 1,000 words.

**What didn't hold up.** A list of what he could do next stands in 13 of 13 scenes, so the engine has to steer that (spec, item 4). Dry remarks are more than in the voice as picked, though the text now forbids them; the habits check counts them. The longer sentences cost clearness. Scenes ran to 319 words against 250 asked. One slip of fact: a dead crewman seemed to have talked to someone the night before. **Limits:** one run of each text, two AI readers each, no published human narration among the stories. Cost, measured as agent tokens: 429,979 for the two runs and 408,378 for the four readers.

## Inputs

- `docs/research/narrator-voice/`: the voice texts tested, the four score files and `tally.py`.
- Outside the repo, in the project's files under `pantheon-plan/tools/narrator-voice/`: the harness, briefs and transcripts. The transcripts hold story threads the owner hasn't reached, so don't show them.

## Not searched

- Cradle's text, and The Path of Ascension's (closed to the tool); only what readers say about them.
- Reddit (blocked), NovelAI and KoboldAI guides, Matt Colville, Dimension 20, tie-in novels, the Choice of Games style guide.
- Controlled studies of attention to read-aloud text: none found with the searches made. "Players stop after two or three sentences" is hearsay.
- Other models as the narrator. A cheaper or local one may hold the voice less well.
