# Bug hunt on the new skills, 2026-12-24

Before the owner's own playtest, the skills, joined skills, paths and Talents of MP2 and MP3 (D-198, D-199) were played by script on separate test saves, to find bugs. Strength was not judged. No live run or live page was touched, and no model narrated: the prose was filler. The scripts were scratch work and are not in the repo.

## What was played

- **Random fights:** 2,000 random characters with up to 3 fights each, before the fixes, and 1,200 new ones after. Between them they used more than 500 skills. Each turn was checked for a crash, a wrong replay, odds that differ from the roll, and ids in the text.
- **Whole characters:** 48 through `pantheon session`, 5 fights and full rests each, over every affinity, both rites and chosen second affinities. Every save replays to the same state.
- **The Table page:** 18 characters at 390 px wide, played by taps on the page itself (setup form, Talent and skill picks, moves), with joined skills, changed ground, path swaps and 11 Talents picked on purpose. About 1,180 screens of the 48 were also opened at 360 px, on every tab.
- **Offers:** what 500 new characters are offered over 14 rests, and what 300 Wind characters are offered over 20.

## Fixed (D-202, rules 2026.12.112)

1. **Four Talents broke the page.** Warding Hand, Hunter's Read, Kind Hands and Watchful Step add a small ward or read to other skills. Their Ledger line crashed after the turn was saved, so the page could not be drawn again.
2. **Watchful Step did nothing in ordinary play.** It reads a foe on every clean Move, but a Move is aimed at nobody. It now reads the first foe in reach that is not read yet.
3. **Five Common skills were never offered at a rest:** Wind Drop, Harvest Growth, Spill Over, Collect Debt and Snap Back. Each needs another skill first, and its path's one offer was spent before that one was known. Of 300 Wind characters who knew Wind Catch, 61 ever got Wind Drop, by luck; now all 300 do. Characters already in play get the offer at their next full rest.
4. **Ids instead of names:** HP paid for a skill, an Injury from overspending, the `?` detail of a move, and Senses, which said "against f1".
5. "a Uncommon" in a Talent's text.
6. **An old move could be played again.** The narrator hands each move to the game in a file. When writing that file failed, the game read the turn before's move from it (found by the narrator check, D-201). The game now refuses a file it has already used.

## Not bugs, left as they are

- **Choosing which two paths to carry has no button.** After a full rest the player types it, such as "carry Hidden and Momentum". The page marks each path as carried or not. A button would be a new feature (`ask-after-play.md`).
- The skill list on the Character tab gets long: about 5,000 px at phone width for one character with many skills.
- Uncommon path skills come only from level-ups, shards and teachers, once the affinity's value is high enough (D-199).

## Not covered

- A real narrator with these skills; the narrator's test scenes are checked in another thread.
- Tier 2 and above, and long play over many days.
- Two characters were cut short when the script suggested moves that the engine rightly refused; one was played again in full.
