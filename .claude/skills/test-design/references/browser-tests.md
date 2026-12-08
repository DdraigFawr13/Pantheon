# Browser tests (Playwright)

Read with the `test-design` skill when writing, changing or fixing browser tests. Citations follow the skill's style: `terra:22` is line 22 of project-terra's `docs/LESSONS.md`.

## Waits

- Poll with a helper that calls `page.evaluate`.
- Never pass an async function to `waitForFunction`: Playwright treats the returned promise as truthy and doesn't wait (terra:22).

## Locators

- Use `getByRole` with the exact name copied from the source (controls-simulator:38).
- Anchor names: `/^Name/` (controls-simulator:37).
- Scope a locator to its row by the row's label, never "the first" (Vulcan:28).
- Follow the named item, not a fixed position (Vulcan:55).

## Race-free reads

- Read paired values in one `evaluate` (Vulcan:30).
- Time a worker by its own clock (Vulcan:14).
- Pause before comparing with a worker-side save (Vulcan:20).
- Measure redrawn elements in one `page.evaluate` that both finds and measures them. `$$eval` finds the elements in one round trip and measures them in a second, so an element the app redrew in between reads 0×0 and "shown" (cladis:24, ×2, reproduced on purpose); Vulcan:44 used `evaluateAll` for the same race.
- Tap well inside a square, not on an edge (terra:12).

## Config

- Set `retries: 0` (VER-04).
- Set an explicit per-test timeout with a margin over the local time.
- Turn on `reuseExistingServer` only when the port is known to be free (Vulcan:54).
- In cloud sessions, use the container's preinstalled Chromium (WEB-05 has the node-web setting); don't download browsers.
- Pin the Playwright driver and client to one version, and rebuild a fresh environment from the final file before pushing (dfma:10).
- Pin CI's runner image to one the pinned Playwright supports, and move them together (dfma:13).
