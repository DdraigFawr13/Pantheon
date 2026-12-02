# Run log 2026-12-02: the per-turn input budget (M3 S3, D-086, D-092)

Scripted check, not the owner's play. The 60-turn `MockClient` harness (`tests/narrator/test_memory_run.py`) on the API path, through a scratch save. Estimates are `ceil(characters / 4)` over every message sent to the first model call of the turn (layers 3 to 8; the cached system blocks are not counted). All numbers below are estimates, measured in this container on 2026-12-02.

## Findings

- Short scenes (one sentence a turn, the J4 run): 3,306 to 3,721 estimated tokens a turn, median 3,590. Nothing trimmed.
- Long scenes (about 2,000 estimated tokens a turn, a rambling narrator) without the trim: median 19,278, max 25,292; 26 of 60 turns over 20,000.
- The same run with the trim: median 19,242, max 19,341; 0 turns over; 26 turns trimmed, each only recent turns (1 to 3 of the 6 to 11 the history window sends). Lore and the Story so far were never touched.
- Session play: the brief now ends with `Input estimate: N tokens (estimate)`, and `session commit` stores N as the turn's `tokens_in`. A scratch save's second turn read 2,917 (test `test_mem04_session_brief_prints_the_estimate_and_commit_stores_it`).
- Not measured: the owner's own save (it lives on the owner's device). The next play session's briefs show its numbers.

## Long-scene run, every fifth turn (with the trim)

- Turn 5: 9,322
- Turn 10: 19,273
- Turn 15: 19,223
- Turn 20: 17,258
- Turn 25: 15,275
- Turn 30: 19,262, trimmed 3 recent turns
- Turn 35: 19,282, trimmed 2 recent turns
- Turn 40: 19,282, trimmed 1 recent turn
- Turn 45: 19,301
- Turn 50: 17,337
- Turn 55: 15,354
- Turn 60: 19,341, trimmed 3 recent turns

The saw-tooth is the history window (D-031): it grows from 6 to 11 turns, then resets so the cache survives.
