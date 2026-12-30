# Testing a skill

How a new or changed skill is tested, from the first draft to the merge. It replaces writing a test kit by hand for each skill (D-255). The measure of a good skill is D-251's; `scripts/skill_lab.py` helps you judge by it and does not replace it.

## The steps

| When | Command | Time (4 cores, 2026-12-26) |
|---|---|---|
| While you write the draft, as often as you like | `uv run python scripts/skill_lab.py --draft my.yaml --quick` | about half a second a skill |
| Once the draft reads well, in the background | `uv run python scripts/skill_lab.py --draft my.yaml` | about 6 s a skill: 2 min 33 s for Frost's 25, 2 min for the 18 of MF16.S5's draft |
| In the build, before the PR | `uv run python scripts/skill_lab.py --changed` | the same; a changed skill counts twice, old and new |
| A path, before the PR | a kit in `scripts/own_kits/`, then `uv run python scripts/balance_sim.py --kits --only <affinity> --runs 200 --date <today> --jobs 4` | about 2 s a kit |
| At the end of a milestone | `… skill_lab.py --all --quick`, and the full `--kits` report | 2 min 30 s for all 834 skills, and 10 to 30 min |

Name ids to test skills already in the game, or `--affinity frost` for all of one affinity's.

## A draft

A YAML file shaped like those of `world/data/adapted/` (`skills`, `effects`, `changes`, `counts`, `conditions` …). Other tables of the game's may be named too, such as `own_things`. Nothing in the game changes. A skill the game has is shown twice, as it is now and as drafted. Two more keys:

- `with: {my_skill: [other_skill, …]}` names the skills it is played beside. Give this for a skill that spends what another builds. Without it the lab takes the smallest kit that holds the skill, or its affinity's plain attack and ward and what it needs.
- `rules: my_rules.py` is a Python file beside the draft, for what the engine has no rule for yet. Its `RULES` map a skill id or a path id to a rule, as the modules of `engine/own/` do. They run for the draft alone. For what no hook of the engine can do, a `patch()` in it may change the engine; it stays on for the whole run, so it must leave every other skill as it is.

## What the report says

- **Look at**: what the lab found. A crash, a refusal that left a trace, events that don't replay, and an id or a wrong plural in what the player reads are faults: fix them. An effect that "never changed anything" is a fault if no rule keeps its word. The lab also tries it on foes on guard, of each affinity and under each common condition, so check only whether it needs something else: a helper, a condition on you, or a skill the hand lacks (name one with `with`). "Same rule as", "not worth a turn", "one button" and "strong" are questions: change the skill, or be able to say why it stands. Some skills stay simple (D-251).
- **Best, close, worse**: at moments taken from real fights, how often the skill was surely the best move, too close to tell, or surely worse. A good choice is best at some moments and worse at others.
- **Strong**: it wins over 85 % against two elites, the line for too strong (D-251); the floor is 75 % against one. The lab plays 40 fights a kind, so check a number near the line over 1,000 (`balance_kits.pair_wins`), and give a kit the lab's plan where that wins more.
- **Best when**: what those moments have in common. This is where you see whether the skill has a use of its own.
- **Wins** and **Adds**: whole fights with the skill and without it. Below the ± margin it is noise.
- **How each was played**: the plan the lab found by trying changes and keeping the better ones. If you can see a cleverer line than that, the numbers are too low for the skill: name a better hand with `with`, or write a kit.

## What it can't tell

- **Clever use outside a fight, or by the narrator.** Sense can be tested in combat. Shape belongs outside combat. For each skill write one sentence that starts "You could use this to…" with something its form alone does not do; a skill with no such sentence goes back.
- Whether it is fun, or its name and text are good.
- Ordinary fights can miss prerequisites. A separate sample checks selected skills with a companion, an earlier victory, strain, a marked foe or enemy magic. Compare the ordinary and prepared counts separately. Neither can judge how often a player finds those situations in a campaign.
- Paths: a path's band (D-199) is still held by its kit and `tests/test_balance_kits.py`, whose fights run with `uv run pytest -n auto -m kit_fights` (D-251 "S16 as built"). The lab's plan may be weaker or stronger than a kit's own.
- Any one number: these are samples. Before a choice rests on a gap near its margin, test the skill in a kit at 200 seeds.


## Reproducing the Table follow-up

Run `.venv/bin/pytest @docs/audit/skill-trigger-tests.txt` from the root for the 28 skills that need a more specific test than removing a single effect row. The [lab sample](audit/skill-cases.md) gives the quick command. The automatic comparison watches events with the same seed. If removing an effect breaks the comparison, the lab now reports that uncertainty. Story effects need a separate check of the player card and narrator brief.

When adding a prepared situation, use a fresh character for each seed. Set up the people and history the action needs, including an NPC record for a companion who can be hurt. Test acceptance and event replay. An accepted action can still miss on its roll.
