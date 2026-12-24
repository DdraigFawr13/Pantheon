# Fight Talents, 2026-12-24

Written by `scripts/balance_talents.py` (MT.S2, D-197), rules 2026.12.116: 200 seeds a fight, a level-5 character on the affinity ruleset, no armour, rank 1 skills. The best older Talent adds +6.8% wins; a new one wins too much past +11.8%. A win that leaves the character Downed is not counted. A kit that wins nearly every fight cannot show a gain, so most rows use the weakest kit.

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
| Morning Gift | Mind | 88% | 76% | 73% | 28% | 66.0% | +7.6% | 40% | ok |
| Morning Gift | Mind, never guards | 100% | 79% | 87% | 36% | 75.4% | +2.4% | 45% | ok |
| Morning Gift (attack) | Mind | 85% | 76% | 74% | 26% | 65.5% | +7.1% | 39% | ok |
| Morning Gift (attack) | Mind, never guards | 100% | 83% | 89% | 46% | 79.2% | +6.2% | 48% | ok |
| Foes Become Friends | Mind | 84% | 82% | 75% | 22% | 65.9% | +7.5% | 41% | ok |
| Foes Become Friends | Mind, never guards | 100% | 89% | 92% | 48% | 81.9% | +8.9% | 55% | ok |
| Chosen by a Beast (quick) | Mind | 82% | 94% | 64% | 29% | 67.5% | +9.1% | 49% | ok |
| Chosen by a Beast (quick) | Mind, never guards | 97% | 95% | 78% | 32% | 75.5% | +2.5% | 50% | ok |
| Saved Luck (20) | Mind | 84% | 89% | 74% | 22% | 67.4% | +9.0% | 36% | ok |
| Saved Luck (20) | Mind, never guards | 99% | 90% | 88% | 38% | 78.5% | +5.5% | 45% | ok |

Open Hand and Quiet Exit are not here: one settles a foe instead of beating it, the other leaves. Nor are Paid in Silver and Red Ink: mana does not run out in one fight, so they change nothing. Equal Strength changes what may be learned, not a fight; Always Another Way, Master for a Day and Learn What Hurts You act outside one.

**Policies.** The kit's attack, and its guard for a heavy blow; then:

- Morning Gift: uses what the night lent if it is an attack or a guard.
- Morning Gift (attack): the same, when every night lends an attack skill.
- Foes Become Friends: runs by itself, as if a foe gave in just before every fight.
- Chosen by a Beast (quick): runs by itself, with a beast that knows Quick.
- Saved Luck (20): spends a middling good roll on the first attack below half HP.
