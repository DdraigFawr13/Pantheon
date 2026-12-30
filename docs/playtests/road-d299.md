# Two fights on the towpath

## A choice at the slipway

Written example for a disposable character. The player is buying Pell time to launch a skiff and has just stopped a guard's swing.

> The guard's club hits the rim of your shield. For a moment you can see straight down the wet planks between his boots. Pell has the skiff afloat. She's leaning over the stern with both hands in the water.
>
> “What's caught?” you call.
>
> “My net. I've got half of it round the rudder.”
>
> The guard hears her. He looks down at the cork floats strung along the planks, then lifts his boot off the mesh. The current takes up the slack. Down by the stern, Pell goes in up to her shoulder.
>
> He drops the club. “Pell, let go! I'll buy you another bloody net.”
>
> For the first time you hear the family resemblance. He has the same little whistle through his front teeth. He holds both hands out to you, palms up. “Can I get past?”
>
> You're between him and the skiff. The last few feet of net are sliding past your boots.

**What do you do?** Let him through, pin the mesh under your shield to take the strain off Pell, or try something else. The guard has yielded. Pell's safety is still in play.

**If you escaped up the bank instead**, the bend in the towpath puts a shoulder of earth between you and the guard. You can still hear Pell calling from the water. From here you can reach the landing downstream by the steps beside you. What do you do?

## Controlled runs

Run `python -m scripts.road_trials` from the project root. There are seven combinations of starting character and tactics, each with seeds 1 through 25. Each of the 175 first fights forks into three independent copies with the same recorded state and dice. That gives 525 follow-up fights. Replay checks cover both encounters. All first fights reached the intended exit and all follow-ups ended in victory. No character went down.

Each fight has one standard opponent of the character's tier. The level 1 twin uses basic attacks in fight two. The Sellsword follows the same policy in both fights, either basic attacks or the trained routine that guards heavy blows and uses Shoulder In when available. The later levels come from a compressed progression route. The story above illustrates how to use an opening. The simulator does not adjudicate Pell's rescue.

| Level and first approach | Mean decisions in first fight | Final wounds, straight through | After hour break | After overnight break | Total XP earned | Mean copper change |
|---|---:|---:|---:|---:|---:|---:|
| 1 attack | 2.40 | 12.96 | 10.72 | 6.84 | 622 | +424.52 |
| 1 negotiate | 2.12 | 14.04 | 11.80 | 7.56 | 622 | +261.48 |
| 1 escape | 1.92 | 16.20 | 13.32 | 7.56 | 311 | +261.48 |
| 9 attack | 1.40 | 3.96 | 2.16 | 2.16 | 622 | +401.88 |
| 9 trained | 1.80 | 4.68 | 2.08 | 1.80 | 622 | +401.88 |
| 11 attack | 2.12 | 24.00 | 17.56 | 8.64 | 1060 | +1160.68 |
| 11 trained | 1.84 | 19.20 | 14.60 | 9.60 | 1060 | +1160.68 |

All wound columns measure the end of fight two. Safe breaks cost 60 or 1,440 minutes at this starting hour. XP sums the awards across level changes. No purchases were made. Changing the first approach can change which dice the second fight uses. Only the recovery branches within an approach start from identical post-fight dice.

The level 11 trained routine saved 4.8 wounds on average when pushing straight through, leaving 35.04 stamina spent. After an overnight break basic attacks finished slightly healthier. This is too narrow a sample to recommend one routine for every fight. At level 9 a lone guard often offers little time to react. For a serious encounter, give the player something worth protecting or an opponent with a complementary threat. Leave easy encounters quick.

The [mixed encounters](paired-orders-d297.md) and these runs test different pressures. Live pacing, freeform objectives, optimized builds and spending over a longer route remain open.
