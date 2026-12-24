# Rarer abilities, 2026-12-24

Written by `scripts/balance_talents.py` (MT.S2, D-197), rules 2026.12.120: 200 seeds a fight, a level-5 character on the affinity ruleset, no armour, rank 1 skills. The best older Talent adds +6.8% wins; a new one wins too much past +11.8%. A win that leaves the character Downed is not counted. A kit that wins nearly every fight cannot show a gain, so most rows use the weakest kit.

| Talent | Kit | 3 minions | 1 elite | 2 standard foes | 3 standard foes | All | Wins added | HP left | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| None | Iron | 99% | 89% | 100% | 75% | 90.6% | +0.0% | 65% |  |
| None | Mind | 80% | 72% | 64% | 16% | 58.4% | +0.0% | 33% |  |
| Opening Spark (older) | Mind | 80% | 72% | 64% | 16% | 58.4% | +0.0% | 33% |  |
| Stubborn Heart (older) | Mind | 85% | 81% | 73% | 22% | 65.1% | +6.8% | 33% |  |
| Follow Through (older) | Mind | 83% | 76% | 72% | 23% | 63.4% | +5.0% | 37% |  |
| Turned Edge (older) | Mind | 84% | 75% | 70% | 20% | 62.4% | +4.0% | 37% |  |
| Practised Form (older) | Mind | 80% | 72% | 64% | 16% | 58.4% | +0.0% | 33% |  |
| Hunter's Read (older) | Mind | 80% | 72% | 64% | 16% | 58.4% | +0.0% | 33% |  |
| Iron Answer (older) | Iron | 100% | 92% | 100% | 81% | 92.9% | +2.2% | 68% |  |
| None | Mind, never guards | 99% | 78% | 84% | 30% | 73.0% | +0.0% | 43% |  |
| Pocket Embers | Mind | 100% | 74% | 66% | 18% | 64.5% | +6.1% | 43% | ok |
| Pocket Embers | Mind, never guards | 100% | 78% | 81% | 26% | 71.4% | -1.6% | 46% | ok |

Open Hand and Quiet Exit are not here: one settles a foe instead of beating it, the other leaves. Nor are Paid in Silver and Red Ink: mana does not run out in one fight, so they change nothing. Equal Strength changes what may be learned, not a fight; Always Another Way, Master for a Day and Learn What Hurts You act outside one.

**Policies.** The kit's attack, and its guard for a heavy blow; then:

- Pocket Embers: throws one as the first move of the fight.

**Tuning, Pocket Embers** (D-208, MF4.S1; the same 200 seeds a fight, wins added the usual way and never guarding):

| Rule tried | Usual way | Never guards |
|---|---|---|
| On top of a move, 3 in a fight (as approved) | +41.6% | +27.0% |
| On top of a move, once a fight | +20.4% | +16.2% |
| The same, and a foe on its guard is not hurt | +17.1% | +13.5% |
| The same, and only one foe is hit | +14.0% | +10.5% |
| On top of a move that is no attack, 3 in a fight | +39.6% | +0.0% |
| On top of a move that is no attack, once a fight | +19.5% | +0.0% |
| The whole move, 3 in a fight | +41.6% | +27.0% |
| **The whole move, once a fight (built)** | +6.1% | -1.6% |
