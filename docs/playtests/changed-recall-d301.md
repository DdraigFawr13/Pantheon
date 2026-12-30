# What Marrow remembers

The question on the return visit is the same in both saves. Wren asks about the boat. These are written examples of the difference a player should feel.

### Wren bought the oar back and returned it

> Marrow had one foot on the gunwale, holding the ferry against the steps while a woman wheeled her barrow ashore. He passed Wren the chipped oar. A strip of new leather covered the place where the shaft used to rub her thumb raw.
>
> “See if I got that in the right spot, will you?”
>
> The far bank was barely visible through the rain. Halfway across, where the river narrowed between two stone piers, the water ran fast enough to drag the ferry sideways. Marrow kept his foot planted until Wren had a chance to answer.

### Wren refused to return it

> Marrow had one foot on the gunwale, holding the ferry against the steps while a woman wheeled her barrow ashore. His new oar lay across the benches. When Wren came down the last step, he slid it under his knee.
>
> “I'll take you across. I'll do the rowing.”
>
> He left room for her in the bow. From there she'd be facing him the whole way.

Neither branch chooses whether Wren boards. The wrist has healed in both. The ferryman can still do business with someone he distrusts. His willingness to hand over an oar is a smaller and more personal question.

## What the test actually checks

Run `python -m pytest -q tests/narrator/test_changed_recall_d301.py`. The two 150-turn histories use scripted events and stored scene summaries. They exercise the engine's promise tools, trust changes, SQLite saves, the sheet, shared memory retrieval and the fallback summary. The prose above is illustrative. No model was graded on it.

| Turn | Evidence |
|---|---|
| 3 | Wren promises to return Marrow's oar. |
| 43 | The first reload still shows the obligation. |
| 53 | Marrow remembers the sale. A wrist injury reduces Agility by ten. Fork here. |
| 93 | The wrist heals. Keeping the promise after making amends or breaking it closes the obligation with a different memory and trust result. |
| 149 | Reload again. The outcome and restored Agility persist. The fork still has the injury and the open promise. |
| 150 | Limit retrieval to 60 estimated tokens beyond the core digests and ask about the boat. Check the answer to the promise survives. |

Each reload compares state and random streams with the uninterrupted values before continuing. The test injects injury and healing events directly. It does not test earning treatment, the cost of recovery or whether an unprompted narrator notices the change.

## Failures reproduced

- Three routine ferry trips displaced the latest remembered deed from a crowded dossier. The latest deed now survives longer than incidental mentions and carries its turn.
- The backup summary returned “the story went on” for the resolution. It now records the remembered deed and injury recovery. Older clauses give way to later outcomes when a summary overflows.
- An injury, recovery and repeat injury used to collapse into an apparent recovery once injury reporting was added. Repeated changes now stay in order.

The retrieval cap is deliberately tight. A whole dossier can still be omitted if there is too little room or another match wins priority. The narrator still has to interpret the evidence. Live campaign checks should include a return visit without naming the person and a promise that was only partly fulfilled.

### A promise partly kept

A separate two-turn save gives Marrow one of two borrowed oars. On reload the player asks him what else he needs. The preceding narration names Marrow. His memory includes the first oar and his promise remains open for the pair. This checks continuity across an immediate follow-up. Remote recall from a role alone remains untested.
