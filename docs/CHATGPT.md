# Playing on the Cloud page

For a narrator that can't reach claude.ai, such as ChatGPT. The Cloud page is the Table page on a server of its own, for one run (MF21.S2, D-274, D-309). The rules of play and the steps of a turn are in `.claude/skills/play/SKILL.md`; only what differs is here.

**The owner's live game moved on 2027-01-02 (MF21.S7):** it is the run `Stair` on the shared Table page, and Claude tells it. Don't play it on ChatGPT's own version as well: two stories from one turn can't be joined.

## Bring a game here

A save from ChatGPT's own version is checked first, on a copy (MF21.S7b). The files you give are never changed.

1. Keep the zip that ChatGPT gave as it is. It needs `game.db`, `game.story-notes.db`, `receipts.sqlite`, `game.turn.json` if there is one, and any file beside them that ends in `-wal` or `-shm`: the newest turns may be in those.
2. Make a checkout of its version: `git worktree add ../chatgpt origin/codex/chatgpt-table`, then `uv sync` in it.
3. `uv run python scripts/chatgpt_save.py <zip> --turn <last turn> --other ../chatgpt --out data/moved/game.db`

It writes the save only if nothing is wrong. Each line that begins with STOP is a reason not to move the game: tell the owner. A skill "which has no rules here" must be built first. Never put the save on GitHub to ask about it.

## Start it

1. `uv sync --python 3.14`, then put the save at `data/cloud/game.db` (git ignores the folder). With no save, the page opens on a new character.
2. `uv run python scripts/cloud_table.py`. The page is at http://localhost:3000 and only this machine can open it.

**Behind a preview link** the server must listen to other machines, and the page holds the whole story. Set two environment variables first, and never commit, print or repeat the secret:

- `PANTHEON_TABLE_SECRET`: 16 or more letters, digits, `-` or `_`, made at random.
- `PANTHEON_TABLE_HOST`: the link's host name, without `https://`. Several are parted by spaces.

The owner then opens `https://<host>/#key=<secret>` once in each browser; it is kept there. Without the secret the page shows nothing of the game. A public deploy of any kind waits for the `security-check` skill and the owner's approval (SAFE-01).

## A turn

1. The owner taps a move. The server plays it at once (`session tap`), and the page asks the owner to send "Continue my turn" in your chat.
2. Read `data/cloud/latest.txt`, privately: it holds the step's words for you. **Never send the move again.**
3. Finish the turn with the steps it names, each as `uv run pantheon session --db data/cloud/game.db <step>`. The page follows by itself.
4. To ask the owner something within a turn, use `session note "<words>"`. The answer goes to the end of `latest.txt`, as "The player answers: …", and plays nothing. They send "Continue my turn" again.

If the page waits for the owner's choice or shows a preview, stop there. Never confirm for them.

## A move that was cut off (D-305)

The page locks and asks the owner to have you check the last move. It stays locked until you have looked:

1. `uv run python scripts/cloud_table.py inspect` gives the move's id.
2. Compare the save's last turn, the turn in progress, the page and `latest.txt`. Don't play the move again to find out.
3. `uv run python scripts/cloud_table.py reconcile <id> applied` if the save holds the move, or `refused` if it doesn't. It plays nothing, writes the page anew and frees it. If you can't tell, leave it locked and say so.

## Reading and keeping the story

Journal, "Story so far", "Read it as a novel" shows the told chapters and saves them as one file (D-279). For a file by hand: `uv run pantheon chronicle --db data/cloud/game.db --format novel --out <path>`. Keep the save and `latest.txt` private.
