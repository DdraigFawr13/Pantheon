# Research: things that belong to one affinity, and combination skills (2026-12-23)

## Question and depth

The owner: "I actually like the idea of having some specific resource type skills that are unique to the affinities ... Maybe develop more of those and combination style abilities." Then: "Maybe not all of them need it but something similar ish that makes their affinity feel more unique"; "maybe do some research into games that use combination spells for effects and things like divinity original sin 2"; and "similar to path of ascension where everyone has some sort of uniqueness".

Depth: Standard, chosen by me, one session, no subagents. Pages read 2026-12-23. Status: Proposed.

## Answer

- A resource is worth having when it changes what you do, not when it counts what you already did. Our counts (icicle, tide, height, static, blade, dawn, heat, dread, verse) all fill to 3 and are thrown for 1 hit each, so they fail this. Each needs its own way to fill, its own reason to hold it and its own way to lose it.
- The combinations players praise give a different *effect* for each pair, not more damage.
- Of the two combination styles found, skills that join two schools suit our short fights. Automatic reactions do not: see `docs/specs/affinity-own.md`, "What fell short".

## Findings

| Game | What it does | Source |
|---|---|---|
| Divinity: Original Sin 2 | Surfaces react (fire and water make steam, frost freezes water). Skill books of two schools craft into one skill: "Any two Skill Books can be combined to create something new" | [surfaces](https://www.gamepressure.com/originalsinii/environmental-effects-and-combinations/zea274), [books](https://gamerjournalist.com/divinity-original-sin-2-skill-book-combinations/) |
| The same, criticised | Cursed surfaces are "much too common" | [RPG Codex](https://rpgcodex.net/article.php?id=10848) |
| Magicka | A mark helps and hurts: "Targets soaked will take additional damage from lightning, and also take damage if they try conjuring the lightning element." | [StrategyWiki](https://strategywiki.org/wiki/Magicka/Elements) |
| Guild Wars 2 | Field by finisher: the same finisher gives stealth in smoke, healing in water, might in fire | [wiki](https://wiki.guildwars2.com/wiki/Combo) |
| Genshin Impact | Reactions that are not damage: Crystallize gives an "Elemental shield shard", Frozen "Immobilizes targets, enables Shatter" | [Dot Esports](https://dotesports.com/genshin-impact/guides/elemental-reactions-explainer) |
| Dragon Age: Inquisition | One class marks, another detonates | [wiki](https://dragonage.fandom.com/wiki/Cross-class_combo_(Inquisition)) |
| Darkest Dungeon 2 | A Combo token "Triggers additional Skill effects when targeted." | [wiki](https://darkestdungeon2.wiki.fextralife.com/Combo) |
| Chrono Trigger | Dual techs open when "each character must know the Techs that make it up." | [Gamer Corner](https://guides.gamercorner.net/ct/systems) |
| Final Fantasy XIV | The weak job gauges are those where "mechanics have clearly been added to justify the gauge"; Machinist heat is praised | [Massively OP](https://massivelyop.com/2018/10/22/wisdom-of-nym-evaluating-final-fantasy-xivs-job-gauges/) |
| Slay the Spire 2 | Each character has its own thing: orbs, Stars and Forge, a companion | [Rogueliker](https://rogueliker.com/slay-the-spire-2-character-guide/) |
| Clair Obscur: Expedition 33 | One mechanic for each character: Overload, stances, stains, Foretell, Perfection | [Sportskeeda](https://sportskeeda.com/esports/all-clair-obscur-expedition-33-playable-characters-abilities) |
| The Path of Ascension | The hero's Talent is "rated as detrimental" and turns out to be the reason they win | [Goodreads](https://www.goodreads.com/book/show/226780916) |

## Inputs

`world/data/counts.yaml`, `elements.yaml`, `skills.yaml`, `talents.yaml`; `docs/playtests/kits-2026-12-23.md`; `docs/specs/play-types-2.md`; D-128, D-180, D-197, D-198.

## Not searched

- Bravely Default's saved turns (Space) are from memory: the one page opened did not explain them.
- The Path of Ascension beyond its Goodreads page; no list of its Talents was found (one search).
- Player opinion on Magicka, Darkest Dungeon 2, Clair Obscur or Slay the Spire 2; tabletop combination rules.
