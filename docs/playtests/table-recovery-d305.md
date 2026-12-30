# Recovering an interrupted move

The Cloud reader could keep waiting forever when a screen request stalled. A move under review could also leave ordinary play controls available or tell the player to ask for the next scene. That was especially confusing after a reload.

| What the player sees | What to do |
|---|---|
| Saving to the Table | Wait for the submission to finish. |
| Move saved, with a request to continue in chat | Send “Continue my turn” once in the same conversation. |
| Move interrupted | Ask ChatGPT to check the last move. Leave the hold in place until the result is confirmed. |
| Reconnecting during a review | The review still takes priority. The page retries the screen read. |
| A roll preview after review clears | Choose Go or Back off. |

A failed read and an interrupted move are separate conditions. A ten-second timeout on a Cloud screen read lets the next scheduled poll request a full copy. The move submission timeout remains unchanged. A late poll cannot overwrite a newer displayed refresh. The [review procedure](../CHATGPT.md) still requires a private check of the actual receipt and saved game.

## Reproduce

Start in the repository root with the [testing guide](../TESTING.md) environment. Use Node for the adapter checks. The optional browser command uses a separate Python interpreter with Playwright and a Chromium executable on PATH.

```bash
.venv/bin/python -m pytest -o addopts='' -q tests/test_table_interrupt_d305.py tests/test_table_wait_s17.py tests/test_table_page.py tests/test_cloud_table.py tests/test_do_this_d240.py tests/test_chatgpt_table.py --tb=short
python -m scripts.table_recovery_smoke
```

Both new Node tests failed on the original code. One exercised an interrupted screen with a normal move, a note and a preview. The other held a read open and simulated expiry. The fixed reader kept the warning, retried without the old validator and accepted recovery at the same move version.

The first browser pass exposed a separate issue. Preview decisions looked enabled even though the submit function would refuse them. The shared control lock now covers both buttons. The final browser check generated an opening in a temporary directory, intercepted all browser requests, typed a move and changed the review status on the same screen. It checked the saved-move prompt, reloaded during an interruption and restored a preview after review. Exactly one move request occurred. All 90 focused tests passed.

The browser check uses desktop Chromium at 375 × 667 with touch enabled and simulated responses. It measures neither actual Android timing nor model generation. No player data, live server or production receipts are used.
