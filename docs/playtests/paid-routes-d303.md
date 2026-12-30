# Peaceful work and job memory

A starting Wayfinder earned an average of **849 copper and 34.01 XP per accepted job** in this sample. The first eligible offer on each of 100 boards produced 80 payments and 20 failures. The 281 rolls averaged 2.81 per accepted job. The averages include zero awards on failures.

| Rank | Accepted |
|---|---:|
| F | 31 |
| D | 39 |
| C | 21 |
| B | 9 |

The earlier [negotiation route](campaign-recall-d302.md) measured settlements with no employer. Here, players can earn money by taking work that has a payer. These samples show a viable source of income. They do not settle whether peaceful and violent play are equally rewarding over a campaign. Keep existing rewards until comparable routes include board availability, travel, time spent, costs and equipment.

## Reproduce

From the project root with the [test environment](../TESTING.md) installed, run the following.

```bash
.venv/bin/python -m scripts.paid_routes
.venv/bin/python -m pytest -o addopts='' -q tests/narrator/test_job_memory_d303.py tests/test_memory_s1.py tests/engine/test_jobs.py tests/narrator/test_changed_recall_d301.py --tb=short
```

Use one fresh, identically built Wayfinder per seed, 1 through 100. Seed the simulation after character creation. Accept the first posting requiring checks without travel, combat or a rift. A board without a match contributes to the board count only. Use Vigor at the required tier and minimum difficulty, once per turn, with the engine's dice and normal limit on failures. This fixed approach controls the comparison. A narrator still has to decide which approach the fiction supports.

The runner tries to claim payment before proof, verifies the purse is unchanged during checks, resolves the job, attempts another claim and replays the events against the initial state. A successful claim must match the listed price and grant positive job XP. For a failed job the claim must be refused. The script prints aggregates only. Assertions require normal Python execution with optimization disabled.

## What changed

Four checks failed against the original fallback summary. It could remember taking work while omitting proof, payment, failure or expiry. The backup summary now records those states. If a job is proved and closed in the same summary, only its closing status appears. The posted job ID keeps a second unpaid job separate. The tests use invented labels. Expiry and simultaneous jobs have dedicated synthetic coverage.

Only newly generated fallback summaries change. Existing saves, earlier prose and reward rules stay intact. A live narrator should let the character finish the immediate action before raising payment. The fact that a receipt exists does not make it the subject of the next conversation.
