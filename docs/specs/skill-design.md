# Designing skills in half the time

- **Status:** Accepted (owner, 2026-12-26: "see how you can improve the speed of any part of it. Your goal is at least half the speed achieved"), read as half the time or less. How it is done is Assumed (D-253).
- **For:** a new affinity's skills and paths, or a batch of skills in the game that get a better rule (D-251). `scripts/skill_design.py` does what every design thread did by hand.

## The steps

One session designs one affinity, or one batch of at most 30 skills.

1. **Read the brief, and nothing else first:** `uv run python scripts/skill_design.py brief <id> --near <ids it must stay apart from>`. It takes each rule from the file that owns it. Open another file only for a question the brief leaves open.
2. **Write the design file:** `… new <id>` makes `docs/specs/designs/<id>.yaml`. Write the two paths first, start their fight test (step 4), then write the rest in one go while it runs. Put anything the build must know about one skill in its `exact`. The form, the spec and the rows for the build all come from it, so nothing is written twice.
3. **Check it:** `… check <file>` finds taken and near names, banned words and missing parts. It can't see that a rule repeats one we have: the brief lists the rules in use, and the fight test names skills with the same one. Fix every ERROR. Change a `look` line or be able to say why it stands.
4. **Start the fight test in the background** as soon as the paths are written, and never sit waiting for it. `… rows <file>` writes the draft as game rows for `scripts/skill_lab.py --draft`. (That script is being built, 2026-12-26; until it is on `main`, test the two paths with a kit as in `scripts/balance_kits.py`, 200 fights each.) Test the paths and what is new in the rules; the build tests the rest.
5. **Have the text read once:** `… write <file> --out <folder>` makes the form, the spec, `reader.md` and `phone.png`. Give a fresh agent `reader.md` alone with 10 to 14 questions on what happens in a turn. Fix wrong and "not settled" answers in the design file.
6. **Finish:** put the fight numbers in the file (`tests`), run `write` again, look at `phone.png`, put the round on the form inbox, commit the design file and the spec, open the PR.

**Don't:** copy the repo, write a form or spec by hand, read whole decisions or old specs, run 1,000 fights before the rule is settled, or run the full test suite for a change to `docs/` alone.

**Many at once:** one session an affinity, three at most (AGENTS.md). Read the other open designs' names first: `check` compares with every file in `docs/specs/designs/`.

## What a good skill is

- It does something no other skill does, or opens a real choice. A simple boost is fine now and then; a renamed copy with other numbers is not (D-251).
- You can name one clever use of it. It goes in the file as `clever`, and the owner reads it on the form. The build also gives the skill its card line `can` (`docs/specs/ability-text.md`, "What it can do").
- A path is what the affinity is at heart, gives a real choice each turn, and can be guessed from its name (D-199).
- An affinity has at least 20 skills, joined ones aside: two paths, skills for fights and for outside them, two that come free, two that are cheap to learn, joined skills, an Epic, and a name for its mix with each other affinity (D-247).

## A batch of skills we have

The same file with `rework: true` and no paths. Each skill names the one it changes (`replaces: <id>`) and its `affinity`. The form shows what the skill does today beside what it would do.
