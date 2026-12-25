# The toll story's repair (spoilers, kept from the owner)

For the builders of MF11.S2 and S3. The rules are in `docs/specs/written-stories.md`; this is only what would give the story away (D-135, D-236).

- **Steps:** 1 to 5 open in turn. Step 6 keeps `clock.grain_war < 6`.
- **Endings, in file order:** the war has begun (`clock.grain_war >= 6`); an accord or a trial settled it (the ways of step 6, with step 6 done); neither (bare). They read the clock, not `flags.story.toll_war`: `fill_clocks` sets that flag after `stories.settle`, in the same turn.
- **`left`:** one step on `grain_war` and one rumour, whatever step it was at.
- **Worst case:** the clock starts at 2 of 6. Failed, steps 1, 2, 3 and 5 move it by 1 each (step 4 leaves a rumour), so it is full when step 5 closes. Step 6 does not open, and the story ends with the war begun. It pays a major, and the war stays.
- **Old save:** steps 1 to 5 closed and the clock full: over, no pay. If step 6 was already due before the clock filled, it stays open and the save is adopted.
- **Truths (S3):** `short_scales` opens step 1's `expose`, `the_copyist` step 2's `unmask`, `the_purse` step 4's `trace`. Each of those steps has a way that needs none, and steps 3, 5 and 6 turn on none. A save adopted at step 4 finds `the_purse` in play, or takes the other way.
