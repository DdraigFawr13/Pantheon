# Scenes, talks and fights like a dungeon master (MV.S5)

- **Status:** Approved 2026-12-27 (D-260; round `questions-dungeon-master-1`, closed: every recommendation taken, nothing vetoed). Nothing is built yet.
- **Evidence:** `docs/research/2026-12-27-dungeon-master.md`. **Samples:** https://claude.ai/artifact/1XLpdeQK1d4LnuD8GJzMCs
- **Stays:** the plainer voice (D-235). This adds what a scene shows, not how it sounds.

## Goals

- The player can picture a fight: where everyone stands, what the foe does, what a blow did.
- A talk feels like one: people with aims of their own, who answer each other and wait for the player.
- The world shows in passing.

## Non-goals

New rules, new odds, new canon, or the choices' numbers (MF18.S10a owns those).

## What changes

1. **The place reaches the narrator.** On a rift floor the brief gives the floor's `text` beside its `feature`; in a fight each foe's line gives its `codex`. Sealed and secret text stays out, as now. To pay for it, a story summary is printed once a brief and not again under each person.
2. **A fight turn**, in `prompts/narrator.md`: what the foe does; what the last blow did to it, as openly as the Violence line allows; one thing in the place that changed or matters now; what one person beside the character does. The turn that starts a fight says where everyone stands, the light and the footing. A miss comes from the foe or the ground.
3. **People beside the character** act in the story only: they hold a light, shout, pull somebody back. They never hurt a foe or change its state unless the engine said so (a companion's own acts stay the engine's, D-170).
4. **A talk:** each person who speaks wants something from it, and the reader can tell what. They may disagree with each other. When somebody asks the character something the player hasn't answered, the scene stops there. When somebody has asked the character something, the closing choices are mostly things to say (owner).
5. **The world:** one small true thing a scene, from the lore in the brief, through what somebody does, says or pays. Never a lecture, and no new canon.
6. **What is hard:** before a choice that rolls, the scene shows one plain, physical reason that it is easy or hard. With several ways in, the scene says it for each way: one shared fact can be read as making either of them the harder one (found in S10a's review). It is never a grade, a number or a comparison. MF18.S10a adds the field `sign` to a check, and `sign` copies those words exactly. In a fight the reason is how the foe looks, one for the foe and not one for each move. Each approach is judged by itself; no spread is asked for. If S10a changes, this follows it.
7. **Length:** a mix (owner): the longer length when a fight starts, turns or ends, in a talk that matters (a big ask, a secret, a first meeting) and in the first scene of a new place; the shorter one otherwise. `SCENE_LENGTH` and `SCENE_AIM` (`narrator/assemble.py`) are one pair today; a pair for each kind of scene is chosen by code from the state (fight on, started or ended this turn; first scene in a place; first meeting). Whether a talk matters can't be read from the state, so there the prompt gives both lengths and the narrator chooses.

**Turn time:** about 1 second for each 100 words more (estimate), on turns of about 34 s.

## Slices

- **S5b the brief:** item 1. Code and tests only: a test reads the brief on a rift floor and in a fight for the two lines, and one that no summary is in it twice. **Built 2026-12-27** (D-260 "S5b as built").
- **S5c the telling:** first settles the known gap in D-260: the scene that reaches a floor or starts a fight is written before the brief describes it. Then items 2 to 7 in the prompt, the reminder and the play skill, with the length pairs. A new talk sample for the prompt is made from the longer telling, with made-up people. **Waits on:** S5b. Never beside MF18.S10b, since both change the prompt: S5c goes first unless S10b has already started (Assumed; S10b still waits on three other builds).

**Acceptance (S5c):** `MainG` turn 13 and `main` turn 15 are played again by a fresh narrator on copies of the saves; the owner reads those two beside the samples and decides (AI readers misjudged the owner's taste twice, D-235). The `eval` scenes `fight`, `talk`, `hounds` and `parley` keep every rule. Ten story turns are timed before and after.

## Risks

- A list of things to show turns into a checklist in every scene. The prompt says to choose what matters now, and the replay checks two scenes in a row for the same pattern.
- More words with nothing in them. Description must be of something that somebody can use, fear or want.
- A narrator lets a friend do the player's work. Item 3, and the `eval` scene `fight`, watch for it.
