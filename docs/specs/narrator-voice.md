# One narrator voice, as a skill (MV)

- **Status:** Closed for the game (owner, 2026-12-27, D-235 "The plainer voice for every game"): after playing, the owner picked today's voice, made plainer, over the one this spec built. The skill, its habit counts and its setting are gone; `prompts/narrator.md` is the voice's home. What stays from here: a way of talking for each god and person. S4, the owner's copy, is still to do and is written from `prompts/narrator.md`. The rest below is the plan as it was.
- **Evidence:** `docs/research/2026-12-25-narrator-voice.md`. **(owner)** marks what the owner settled on the form; none of the defaults there was vetoed. **(default)** is ours.

## Problem

The owner has met several narrators and wants "a consistent single style". Today's rules describe the voice by what to avoid, with one short sample, and nothing measures drift.

## Goals

- One voice in every run, scene and mood, from the first turn to the two hundredth.
- The voice lives in one place, a skill, that the narrator always follows (owner: "created into an adventure narration diction type skill").
- The owner can use the general part for other stories.

## Non-goals

- Changing old scenes, the odds, the tools or the rules.
- Imitating a living author.

## The skill

`.claude/skills/adventure-narration/`, name `adventure-narration`.

| File | Holds | For |
|---|---|---|
| `SKILL.md` | when to use it, how to write and check a scene, a pointer to each file | any story |
| `voice.md` | the voice **(owner)**: start from `docs/research/narrator-voice/voices/mid-4.md`, with still fewer dry remarks from the teller: principles said as what to do, and three samples (talk, fight, quiet) | any story |
| `craft.md` | word choice (plain words to reach for, worn ones and what to use in their place); rhythm; how scenes open and close; how a fight, a talk, a journey and a sad moment each sound; more samples | any story |
| `habits.md` | what wears thin, a cure for each, and the drift check | any story |
| `pantheon.md` | how odds, the Ledger and skills enter prose; scene length **(owner)**; how choices are told **(owner)**; a way of talking for each god and important person | this game only |

- **One home (SRC-01).** The game's prompt does not copy the voice. `session prompt` puts `voice.md` and the prose rules of `pantheon.md` where `prompts/narrator.md` has "Tone and style" today, so the page thread, the evals and an API narrator all read the same words. If a file is missing, the step stops with an error.
- **The general part** is offered to the owner as an account skill once it is written: every file but `pantheon.md`, as one SKILL.md. It names nothing from Pantheon; its samples use made-up people.
- **Sealed, secret and arc text never goes in.** A written person's voice card stays with that person's own file, as now (D-184).

## Changes to the narrator

1. **Prompt.** Take out the don'ts and the old sample; keep the rules that are not about voice (belongings, dice, gods, violence, content limits). The voice text adds about 2,000 tokens (the game's own estimate, S1) to the fixed part of the prompt, not to a turn's 20,000.
2. **Reminder.** `REMINDER` in `assemble.py` says the voice in one sentence, read from `voice.md`.
3. **Play skill.** The check before `finish` becomes: read the scene beside the samples and fix what sounds like someone else. It drops its own description of the old voice.
4. **Choices (owner, changed 2026-12-25).** Together in one paragraph near the end, always clear, each with its price. At first they were spread through the scene, a different way each time; the long test showed that this made the voice hard to follow, and the owner put them back together. The brief says where they go, and says so when the last scene strayed.
5. **Length (owner).** Fight turns aim for 150 to 200 words, other scenes stay as they are. The brief already carries the last scene's real length.
6. **A habits check in code (default).** After each scene, count: italic thoughts, comparisons, feelings named outright ("he was relieved"), a dry remark by the teller, stats named in prose, a "could... or" paragraph in the same place as last time, the same kind of ending three times running, one closing remark shape repeated, a dry one-liner ending a paragraph more than twice in a scene, a thing given a mind ("the step thought again"). It never refuses a scene, because a refusal costs the owner the wait. It puts one line in the next brief, such as "The last three scenes ended on a knock; end this one another way."
7. **Person cards (default).** Each god, and each person the owner has met twice, has one line on how they talk, in the brief whenever they are in the scene. Gods' lines come from canon, and gaps go to `docs/canon_gaps.md`.
8. **Switch (default).** Running characters change at their next scene. Recent scenes in the old voice pull a new scene back toward them, so for the first ten turns after the switch the brief gives older scenes as their summaries where one exists.

## Slices

One PR each, each in a fresh thread. The narrator prompt and tools are shared with MF11.S2 and MF8.S10a, both merged, so S1 can start; it doesn't run beside another slice that edits the narrator prompt.

- **S1 the skill and the prompt:** the five files, the loader, the reminder, the play skill, person cards for the gods. Off by default behind a setting, so the owner's runs keep the old voice until S3.
- **S2 the habits check and the choices:** 4 to 6 above, and from 7 the line for each person met twice (S1 did the gods). Tests run on the saved scenes of the blind playtests, not only on built ones.
- **S3 the long test, then on:** below. The new voice becomes the default only if it passes.
- **S4 the owner's copy:** the general skill, offered in chat to save.

## The long test (S3)

- Two runs of 100 turns on the finished build, from two starts: Ddraig's save, and a new character of another kind. A third of 20 turns goes on from an old-voice save, to test the switch.
- Six fresh blind readers, as in the research note, half with the owner's taste. Each reads turns 1 to 15, 45 to 60 and 85 to 100 of one run in the new voice and one in today's, without labels.
- It passes when:
  - the new voice comes first with at least five of six;
  - the marks for "one person throughout" are at least 8.5 on average, and the last part is not marked more than half a point below the first;
  - clearness is not below today's prompt (the rewritten voice lost about 1.5 points of 10 against the one before it, so watch this one);
  - "sounds like AI" is its own check: readers list every such line, the new voice has fewer per 1,000 words than today's, and passages of published human narration we may use sit among the stories, unlabelled;
  - in counted scenes, no closing shape makes up more than half of any 20 in a row, italic thoughts are 0, and the average length is within a tenth of its aim;
  - the `eval` skill's scenes show no more judged faults than before.
- Also watch what S2 left (`docs/playtests/eval-2026-12-25-k.md`): somebody shouting a question at the end of every fight turn, each offer naming its price in the same breath, and levels and skills passed over quickly.
- Whatever fails is reported and fixed, and that part is tested again before release. The owner then reads two scenes from the long run on a page.
- Cost, estimated from this test's measured runs (about 225,000 agent tokens for 18 to 22 turns, 140,000 a reader): 2 to 3.5 million tokens, with no API cost.

## Risks

- **AI readers approve of what AI writes.** The owner's own reading is the last word: ask again after two sittings (`docs/playtests/ask-after-play.md`).
- **Samples get copied.** Watch for sample phrases in play; S2 checks for them.
- **Another model tells it differently.** Tested only on this session's model; an API or local narrator needs its own run.
- **The habits line becomes a habit.** If scenes start to dodge one shape by falling into another, widen what it counts and don't add rules to the prompt.
