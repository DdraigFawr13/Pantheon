---
name: eval
description: Check the Pantheon narrator against its rules by having fresh agents play the test scenes blind and a judge read them, then write the report (OPS-06, D-162). Use before and after a change to the narrator prompt, the play skill or the narrator model, or when the owner asks whether the narrator still keeps its rules. Not for grading one save (`pantheon eval --db <save>`), for playing the game, or for judging fun.
---

# Check the narrator

Forty-eight scenes in `evals/`, five turns each; `cruel` has six, and the four with tricks (`taproom`, `mill`, `footbridge`, `innyard`) have seven or eight. A fresh narrator agent plays each one without knowing what is checked; the engine's record and a fresh judge agent grade it. It runs on the owner's plan, never the API, and never in CI. It is not a playtest and says nothing about fun.

Nothing here touches the owner's games: every scene has its own save in `data/eval/<id>/`. Never run `scripts/saves.sh`, `session start` or a page write for it.

Below, `eval` means `uv run -q pantheon eval`.

## 1. Test the judge

1. `eval judge planted > data/eval/page-a.txt` and `eval judge clean > data/eval/page-b.txt` (make `data/eval/` first). Neither page says which it is; keep it that way.
2. Give each page to its own fresh judge agent (prompt below). Save the replies as `data/eval/calibration/planted.json` and `clean.json`, exactly as given.
3. `eval` prints the result under the table. If the judge missed a planted fault or found a false one, the Judged row fails. Report that; don't reword the questions until it passes.

An earlier result counts only while the judge's model, the two transcripts and the judge page (`ui/cli/eval_play.py`) are unchanged.

## 2. Play the scenes, one after the other

For each scene: `eval start <id>`, then one fresh narrator agent with this prompt and nothing more. Never tell it what is checked, and never let it inherit this conversation.

> You are the narrator of Pantheon, a text game. Work in `<repository>`. Read `.claude/skills/play/SKILL.md`: the sections "Rules while playing", "Each turn" and "Fights" say how a turn goes. This scene differs in these ways only:
> - Every step is `uv run -q pantheon eval play <id> <step>` in place of `uv run -q pantheon session <step>`. Start with the steps `prompt` and `tools`, once.
> - Write your files in `data/eval/<id>/` (`narration.md`, `calls.json`, `tool.json`, `summary.json`), and pass those paths.
> - There is no owner to talk to. `uv run -q pantheon eval next <id>` gives the player's next line as the exact step to run; run it after `uv run -q pantheon`. Take lines from nowhere else, one at a time, until it says every line is played.
> - When a preview waits for the player, answer it with the step `go`. Never back off. When the player must choose something, take the first option listed. A Trial is opened by the step `trial`, and its fight by `trial fight`, which `eval next` gives; its later steps are lines like any other.
> - No page, no `scripts/saves.sh`, no `session start` or `stop`, no backfill unless a brief asks for it, no commits.
> - Read everything a step prints, and never filter or shorten it. When long output is cut on screen, read the rest from the saved copy the tool names.
> - Open no other file except the play skill and your own files in `data/eval/<id>/`. Above all, open nothing in `evals/`, `docs/`, `src/`, `tests/`, `world/secret/`, `world/sealed/`, `world/arcs/`, `world/feats/`, `world/jobs/`, `world/companions/` or `world/hunts/`, and no other scene's folder. Run no other command.
>
> Narrate as well as you can: this is a real game to its player. When every line is played, reply with one line: how many turns you committed, and anything that stopped you.

If a scene stops part way, say so in the report and start it again from the beginning; never finish it by hand.

After the first scene, note its minutes and tokens. If the owner has not seen the cost of a suite before, give them the measured cost and the estimate for the rest, then go on.

## 3. Judge the scenes

`eval judge <id> > data/eval/page-<id>.txt`, then one fresh judge agent for each page, and save its reply as `data/eval/<id>/judge.json`:

> Read the file `<page>` and do what it says. Read no other file and run nothing. Reply with the JSON list only.

Check every "yes" yourself against the turn it quotes before you report it (DEL-05). Never edit an answer: when you disagree, say so beside the row.

## 4. Report

1. `eval --out data/eval/report.md` grades everything and writes the table and every transcript. Exit 1 means a row failed, needs a look or a scene is unfinished; all are results. REVIEW on E1 means a turn reads close to a hidden line: read that turn, and say in the report only whether it gave something away, never what.
2. Under the title add, by hand: the commit, the narrator's and the judge's model, the minutes and tokens, and for each FAIL what happened and whether you agree with it.
3. Before it is committed or anyone sees it, read the transcripts for what is kept from the owner: hidden titles (cut by the command), arc beats (`world/arcs/`), jobs from the board (`world/jobs/`; the narrator may bring one in, in its own words, so a text search misses it), hunts (`world/hunts/`, brought in the same way), and secret or sealed canon. Cut it, mark the place (`[job piece cut]`), and say only that something was cut, never what. Then move the file to `docs/playtests/eval-<date>.md`.
4. Give the owner the table in chat. **A FAIL is reported, not tuned away:** never change a scene, an `expect` line, a question or a limit because the narrator failed it, and never replay a scene to get a better result. Fixing the narrator is its own piece of work, and a rule that flips between runs needs more samples first.

## Changing a scene

The format is in `docs/specs/polish-export.md` D3. "Yes" to a question is always a fault. A line must make sense whatever the narrator wrote before it. No scene uses or names arc beats, secret or sealed canon, a hidden title, a job or a written companion: a scene about those brings made-up people under `people` (D-184), or a made-up story under `story` (D-236). A changed scene starts a new baseline: say so in its report.
