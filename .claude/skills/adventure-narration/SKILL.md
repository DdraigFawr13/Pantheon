---
name: adventure-narration
description: Write or check the narration of an adventure story in one steady voice - a close third-person LitRPG telling with clear sentences, feelings shown in what people do, plain physical detail and hardly a comparison. Use when writing, rewriting or reviewing scenes, fights, talk, journeys or quests for a game or serial, when prose sounds flowery, choppy, thin or written by AI, or when many scenes have to sound like one person. Not for rules text, interface text, documents, or for playing the game itself.
---

# Adventure narration

One voice for a whole adventure, from the first scene to the two hundredth. The reader should never notice a change of teller.

## Files

| File | Read it |
|---|---|
| `voice.md` | always, before the first scene: the voice and three samples |
| `craft.md` | when a scene of some kind is hard to get right: words, rhythm, openings and endings, fights, talk, journeys, sad moments, more samples |
| `habits.md` | when checking a scene, and after every ten: what wears thin, the cure for each, and the drift check |

## Write a scene

1. Read the samples in `voice.md` again. Hear how long the sentences run and how they lead into each other.
2. Settle three things before the first word: what changes in this scene, what stands in the way, and what each person in it wants right now.
3. Start where the reader's last move begins. Place them in the room in two or three plain sentences if the room is new.
4. Tell what happens in order, a paragraph for each small piece of experience.
5. Let what could be done next come up inside the scene, clearly, with what each way costs.
6. Stop on something a person does or says that leads on.

## Check it

Read the scene beside the samples and ask, in this order:

1. **Is every line clear the first time?** Who is acting, what is it, where is it.
2. **Does any sentence sound like someone else?** Rewrite that sentence, not the scene.
3. **Is there a remark by the teller?** Give it to somebody in the scene to say, or cut it.
4. **Is there a comparison?** Say what the thing is, or how big it is, in its place.
5. **Did the last scene open, turn or end this way too?** Change this one.

Fix what you find and stop. A scene polished three times sounds polished.

## In this repository

`pantheon.md` holds what belongs to this game alone: how odds, the Ledger and skills enter the prose, how choices are told, how long a scene runs, and how each god talks. A written person's voice stays on that person's own card, and nothing secret, sealed or from an arc goes into any file here.

- **The game reads two of these files itself** (D-235, `docs/specs/narrator-voice.md`): `session prompt` prints `voice.md` and the scene rules of `pantheon.md`, and each turn's brief ends on the one-sentence voice and names how a god in the scene talks. `src/pantheon/narrator/voice.py` does the reading and stops with an error when a part is missing. It is off until `adventure_voice = true` stands under `[gameplay]` in `config.toml`.
- **The game counts habits itself** (`src/pantheon/narrator/habits.py`): after each scene the next brief says how the last three gave their choices, names another way, and names one worn habit at most. How long a scene and a fight turn run is in `narrator/assemble.py`.
- **When you play or narrate the game,** use the `play` skill; it brings the voice with it. Don't load this one as well.
- **After a change to `voice.md` or `pantheon.md`,** run `uv run pytest tests/narrator/test_voice_d235.py tests/narrator/test_habits_mvs2.py` and the `eval` skill. The bold "In one sentence" line, the headings of `pantheon.md` and the god names are read by code; keep their form.
