# Owner's fight playtest: Ddraig in the Stair (2026-12-01)

The owner played from the Table page on a phone; Claude Code narrated through `pantheon session` (D-041). Save: the `saves` branch. Character: Ddraig Fawr, an old pre-D-059 save (Human Elementalist, Enchanter, Turning Tide sworn), Level 1 at turn 6. Tuning form: https://claude.ai/artifact/9howyQFanX3HSMhBRCmQip (collection `fight1`); answers in D-080.

## Pacing (for `scripts/pacing_sim.py --turns-per-hour`)

- Session start 20:29Z (the move "Ok continue"); choices before the first move: attunement 20:31, Talent 20:37, move 20:39 (the Talent name was skipped).
- Turns played: 7 (turn 7's scene and exchanges 1 to 6), from 20:39Z to 20:56Z: 17 minutes, about 25 turns an hour. Fight alone: 6 exchanges, 20:44Z to 20:56Z.
- After the fight: 2 free points and a skill pick, 20:58Z (the page sent one point; the second needs another round trip).

## What happened (engine output)

- Turn 7: Routine Vigor climb down, 59 %, rolled 82, failure: -18 HP (70 to 52). Fight starts: Stair-crawler x2 (Tier 1 minion), Stair-crawler matriarch (Tier 1 standard). No spell yet (the old save never got its Level 1 pick), so every move was an unarmed Vigor attack at 59 %; flee 38 %.
- Exchange 1: success, crawler down; heavy blow + strike land for 32 HP, Tide +4: 24/70.
- Exchange 2: triumph, crawler down (the second hit was wasted); strike 11 HP, Tide +4: 17/70.
- Exchange 3: success on the matriarch while she showed a heavy blow: 1 hit, and no blow landed (the hit cancelled it). Tide +4: 21/70.
- Exchange 4: failure; 11 HP; she shows a guarded stance. 14/70.
- Exchange 5: attack into her guard, failure; no blow either way (a dead turn). 18/70.
- Exchange 6: success at cost, matriarch down; 11 HP: 7 HP before mending.
- Rewards: +565 XP for the three foes (127 + 127 + 311), Level 1 to Level 3 (418/520). Loot: 2 cp, 4 cp, 1 sp 10 cp. The narrator also granted +161 XP (major) for the win: a double payment (LESSONS, narrator).

## Findings

1. Foe XP is not counted in the per-turn XP cap (`tools.py` `_grant_xp` counts only `grant_xp` and training), so the turn paid 726 XP against a cap of 460.
2. Minions hit as hard as standard foes: intents are a share of max HP with no threat scaling.
3. A Triumph's second hit is lost on a 1-hit foe.
4. The menu shows the same odds for every move and none of the rules behind them: a hit cancels a heavy blow, a successful guard blocks every blow, attacking a guard did nothing.
5. The engine's fight summary gives HP before Turning Tide's mending, so the prose's number was 4 HP behind the sheet.
6. Three blocking choices came before the first move (attunement, Talent, Talent name), and the offer included Cold Fire (Flame) for a Storm and Tide character.
7. The old save never got its Level 1 skill pick; the first spell came at Level 3, after the fight.
8. Senna (an ally) joined mid-fight, but fights have no ally slot.
9. Kill XP and loot arrive only as one block at the end.

## Owner's words (form notes)

- "Felt good. A little cluttered on screen with too much extra information added. Maybe put that information below my choice so I can read it easier."
- "The number of strikes thing works for these enemies but eventually I want to fight things with HP."
- "I want spell descriptions when picking them as well as trait descriptions for the free points. I also want to get rid of percentages shown and just have a scale of like unlikely likely possible certain type of thing."
- On Talent offers: "Talents should be the first thing picked and will likely shape the character."
