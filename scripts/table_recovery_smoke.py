"""Optional phone-width regression. Run with Python Playwright and Chromium on PATH."""

import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import Route, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    chromium = shutil.which("chromium")
    if not chromium:
        raise SystemExit("Install Chromium or put it on PATH.")
    with TemporaryDirectory() as folder:
        subprocess.run(
            [
                str(ROOT / ".venv/bin/python"),
                "-c",
                "import sys; from pathlib import Path; "
                "from scripts.table_timing import prepare; prepare(Path(sys.argv[1]))",
                folder,
            ],
            cwd=ROOT,
            check=True,
        )
        screen = json.loads((Path(folder) / "screen.json").read_bytes())

    html = (ROOT / "docs/play/pantheon-table.html").read_text()
    adapter = (ROOT / "scripts/cloud_table.js").read_text()
    html = html.replace(
        "<title>", '<meta name="viewport" content="width=device-width, initial-scale=1"><title>', 1
    )
    html = html.replace("<script>", f"<script>{adapter}</script><script>", 1)
    screen["check_move"] = True
    posts = 0
    errors = []

    def respond(route: Route) -> None:
        nonlocal posts
        url = route.request.url
        if url == "http://localhost/":
            route.fulfill(body=html, content_type="text/html; charset=utf-8")
        elif url == "http://localhost/screen":
            route.fulfill(json=screen)
        elif url == "http://localhost/move":
            posts += 1
            route.fulfill(json={"id": route.request.post_data_json["id"]})
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page(viewport={"width": 375, "height": 667}, is_mobile=True, has_touch=True)
        page.route("**/*", respond)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://localhost/")
        body = page.locator("body")
        expect(page.locator("#state")).to_contain_text("check the interrupted move")
        page.locator("#ownText").fill("Wait by the door.")
        send = page.locator("#ownBtn")
        expect(send).to_be_disabled()
        expect(body).not_to_contain_text("Continue my turn")
        screen.pop("check_move")
        expect(send).to_be_enabled(timeout=10000)
        assert posts == 0
        send.tap()
        expect(page.locator("#sent")).to_be_visible()
        screen.update(in_progress=True, version="pending")
        expect(body).to_contain_text("Continue my turn", timeout=10000)
        screen["check_move"] = True
        expect(body).not_to_contain_text("Continue my turn", timeout=10000)
        page.reload()
        expect(body).to_contain_text("interrupted move", timeout=10000)
        screen["preview"] = {"text": "Test the crossing."}
        buttons = page.locator("#preview button[data-msg]")
        expect(buttons).to_have_count(2, timeout=10000)
        for button in (buttons.first, buttons.last):
            expect(button).to_be_disabled()
        screen.pop("check_move")
        for button in (buttons.first, buttons.last):
            expect(button).to_be_enabled(timeout=10000)
        assert posts == 1 and not errors, (posts, errors)
        browser.close()
    print("One move, no automatic retry, preview unlocked after review.")


if __name__ == "__main__":
    main()
