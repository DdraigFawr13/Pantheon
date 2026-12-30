# The same guard twice

In an early control, a Wayfinder talked down 36 patrols in 160 turns and stayed at level 1. Every opponent had the same name, “Patrol guard.” Under D-189 a person who yields pays settlement XP once. The engine treated those encounters as rematches.

Both narrator paths now ask for consistent names for returning people and distinct identifying details for different people. When the engine records a repeat settlement, the narration instructions flag it. Keep the established names even if the player would earn more by changing them. An old generic label by itself is weak evidence that two people share a history.

## How to play the difference

On the first crossing, the guard with the split shield let Wren take a handcart down the ramp. A week later she tries to bring a horse through.

> The split in the shield had been stitched shut with copper wire. The guard saw Wren looking and tapped the repair with a knuckle.
>
> “Your cart was the easy one,” he said. “Yesterday a mare put her hoof straight through.”
>
> He moved his shield aside so she could see the hole. Someone had laid a loose plank across it. Under the plank, daylight showed all the way down to the river.
>
> “If you want to walk him round by the ford, I'll watch your bags.”

The guard remembers the cart. The broken ramp gives him a fresh reason to stop the horse. Wren can inspect the repair, take the offer or try something else. A different guard would need a reason to know about the cart.

## Results for 260 turns per character

| Character and policy | Outcomes | Tier 2 entry | Final level | Shard bought | Copper left | Peak estimated input at checkpoints |
|---|---|---:|---:|---|---:|---:|
| Sellsword, guard heavy blows and use Shoulder In when possible | 60 victories | 227 | 11 | Turn 167 | 7,177 | 6,200 |
| Wayfinder, negotiate | 58 settlements | 257 | 11 | None | 1,200 | 6,165 |
| Conjuring and Arcane twin, Mana Blade | 71 victories | 203 | 13 | Turn 134 | 10,033 | 6,911 |

The Wayfinder faced a setback on turn 244 and the twin a breaking on turn 188. Both recovered and passed the next Trial. Each purchase cost 10,000 copper. The Wayfinder kept the starting purse. On this route nobody paid wages and peaceful opponents kept their property. Before tuning rewards, test a route with paid work and negotiated objectives where helping someone can earn a fee.

All 47 reloads matched. At 44 checkpoints after the promise closed, both ordinary and trimmed prompts retained the right outcome. All three pairs of scene and chapter summaries preserved it too. The Sellsword and twin returned the oar. The Wayfinder refused. The input column covers ordinary checkpoint estimates before the extra filler.

## Paid work comparison

A fourth 260-turn history repeats the Wayfinder policy and adds work and training at roughly 30-turn intervals after returning to the ferry. The initial attempt to train Lore indefinitely hit its rank cap. The final run chooses the first legal training option on the week's card.

Eight work weeks earned 6,922 copper gross. After lodging and training the purse grew by 1,322 copper to 2,522. The Wayfinder settled 56 fights, passed the Trial on turn 247 and finished at level 11. All 14 reloads and 13 post-resolution comparisons passed. Peak ordinary input at checkpoints was 6,265 estimated tokens. Training changes the character and uses game time, so an earlier Trial pass in this run cannot establish a speed advantage.

Across the four routes, 1,040 turns produced 61 reload checks and 57 comparisons after resolving the promise. Test a paid quest with an explicit peaceful objective before changing the rewards. The cost of training buys progression in its own right.

## Reproduction

Run `python -m scripts.campaign_recall` from the repository root with the development dependencies installed. Each character has a temporary SQLite save. This deliberately repetitive route isolates settlement, combat, progression and recall. The runner uses distinct labels for separate patrols. It resolves one combat move or Trial step per turn, rests between encounters, chooses available upgrades automatically and buys one eligible Common skill shard when affordable. It grants no test XP, equipment or money and forces no dice. Level picks favor Vigor on all three routes.

The runner registers a promise to Marrow before the first fight and resolves it at the next quiet opportunity from turn 30. Both the covering scene and chapter must agree with the engine. At every nineteenth turn, each Trial outcome and the last turn it closes and reopens the save, compares the saved random streams and state, replays the full event log, then continues from the restored state.

Each checkpoint asks about Marrow. A second input adds 12,000 characters of filler to each recent narration to force trimming. The dossier must still fit. After resolution the two inputs must contain the right outcome and exclude its opposite. Input estimates exclude the system prefix and tool definitions.

These are scripted engine turns with fallback summaries. The example above is written separately. Freeform choices, live voice, provider retries and cost still require live testing. The builds also differ in starting conditions and tactics, so the results cannot rank the classes.
