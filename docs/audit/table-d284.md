# Build 9 · Table delivery and replay

## What players see

A correction can now reach an open Table even when the move version stays the same. Previously the browser downloaded the whole screen every two seconds and discarded corrections with that version. The move version still controls submissions and retries.

The Cloud reader sends a content tag from the last successfully displayed snapshot. The server includes the interruption warning in the tagged content and keeps the receipt ID private. An unchanged screen returns HTTP 304 with no body. The server still reads the screen and checks receipts on each poll. A changed screen is sent in full. Responses retain `no-store`. Manual Refresh reads a full screen and a late poll cannot replace it. A connection failure clears the tag so recovery retrieves a complete snapshot.

Reload an already open page once to pick up the new adapter. The Table only displays what has been published to the screen. A rules edit alone won't regenerate that file. A submitted move still needs a chat request for narration.

## Measurements

Run `.venv/bin/python -m scripts.table_timing` from the checkout with development dependencies. It creates a temporary Wren campaign, checks the expected talent prompt, then exercises the opening and the next move. Each command includes process startup and loading. One local sample follows, rounded to milliseconds.

| Command | ms |
|---|---:|
| Create | 2,116 |
| Opening brief after choices | 1,824 |
| Record scripted prose | 1,679 |
| Suggest actions | 1,638 |
| Commit | 1,503 |
| Generate screen | 1,488 |
| Submit first suggested move | 1,611 |

The original opening response was 36,547 bytes. At 30 unchanged polls per minute that is 1,096,410 bytes of repeated JSON per tab, excluding headers. Conditional responses remove that body. At 375 × 667 in Chromium, a separate disposable martial character produced 200, 304, 200 and displayed a corrected sentence on the same version without a reload.

These command times exclude human response time and model generation. They do not isolate the cost of loading world data. Cloud invokes a fresh CLI process on each tap. Keep that isolation until repeated phase measurements justify a long-lived process and its invalidation rules.

[Main CI run 52206976667](https://github.com/DdraigFawr13/Pantheon/actions/runs/52206976667) on `b05a1f09` took 83 and 80 seconds for the two test jobs, 34 seconds for lint and 22 seconds for the final coverage check. This historical run provides a baseline. Keep both existing test groups and compare future runs before redistributing tests.

## Compatibility

Typed writers now cover guard stops and settlement. Old hit-only events still replay, new settlement events retain HP damage and remaining HP, and guard stops leave the state unchanged. The saved event format and fight balance are unchanged.

349 targeted tests passed locally in 52.47 seconds. After adding the manual refresh race check, the 80 Table and connector tests passed again in 18.70 seconds. The replay tests include an existing companion fight and a direct comparison of historical and current settlement units. Full hosted CI on these edits remains unverified.
