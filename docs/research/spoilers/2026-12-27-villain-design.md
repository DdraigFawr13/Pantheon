# SPOILERS: the villain's outline (MF11.S8a)

**Kept from the owner, like `world/arcs/` (D-135).** Morgan: please don't read on. For the build of MF11.S8c. The rules it uses: `docs/specs/woven-stories.md`. A design note, not canon: nothing here is true in the game until S8c writes it into `world/`. It carries on idea 2 of `2026-12-25-adventure-ideas.md`.

## Who he is

**Rollo Hathersage, "Lucky Rollo".** The best-loved Rifter in the Reaches: generous, very funny, remembers your mother's name. He always comes home from bad rifts, and his crews don't. People touch his sleeve for luck. His own articles, which he reads aloud to every crew with a joke, say that the shares of those who don't come up go to those who do. He signs people nobody will ask after, sends them down first, and pulls up the rope. It pays, and he likes being cheered. No sad past, no excuse, and he never repents. He isn't cruel in talk and never gloats: he is truly fond of them all, and that changes nothing.

**Not like the villains already written.** One of those is a cheerful cheat and one a weeping schemer, and both are strangers to be found out. Everybody loves Rollo, the player too if it works, and finding out is the easy part. Being believed is the hard one.

**People (six, and one foe):** Alfie Marrable, 22, a foundling and the potboy at the Drowned Lantern, who adores Rollo; Winifred Sloe, cobbler, who soles half the Rifters' boots in Cinder Ford; Hanne Brook, the one who got out; Abel Gorse, Rollo's rope-man, who fights beside him; Ros Dunmere and Edric Pell, both canon. Ros counts her crew aloud and has never lost one lightly, so she is the opposite of him. She says only that she would not sail with a man that lucky.

**Leave alone:** why the Sunken Stair fell, and everything about what rifts are. Rollo knows nothing of either. No clerk with a ledger, no forged letter.

## Truths

| Id | The Journal's line | Three clues, each showing all of it |
|---|---|---|
| `rope` | Rollo Hathersage pulls up the rope himself, and leaves his crews below. | Hanne says she watched him wind it up while they called to him. Gorse, drunk, beaten or paid, says that he and Rollo wind it up on Rollo's word, with the crew still down there and calling. The rope that "broke" hangs whole in Rollo's shed, and the shed boy saw him haul it up with nobody on it and heard him tell Gorse that they would stop calling by morning. |
| `shares` | Rollo Hathersage signs people nobody will ask after, and keeps their shares when they don't come home. | Ros has asked in every town: of his last three crews nobody had kin, he had asked each of them about it first, and he drew every share himself. Winifred says he asks her which of her customers live alone, that those are the ones he signs, and that he boasted to her of what their shares brought him. He says so himself, pleasantly, to somebody who has signed or whom he takes for one of his own kind. |
| `hanne` | Hanne Brook came up alive from Rollo's last rift, and is hiding from him. | Winifred sold new boots to a woman of that crew, who begged her not to tell Rollo that she lives. Hanne tells the character herself that she was on that crew and is hiding from him; she does so once she has seen them stand up to him or hears that they ask after it. Alfie, who carries her bread whatever he thinks of Rollo, says that she is one of the crew, alive, and scared to be found by "somebody"; and that she shakes when Rollo's name is said. |

His articles are known and thought fair: everybody's shares go to whoever comes home, and he only happens to be lucky. What nobody has put together is that he picks them for it.

## The meetings

**1. The good day** (Cinder Ford or Brannock, from Level 5). The offer: Rollo is a hand short for a day's work on the river and pays in full. A grain barge with people on it has broken loose, and the work turns into a rescue. The character does the thing that saves most of them; let it be the player's own idea. Rollo is a joy all day. Alfie is there. Who wants a fight finds two men looting the barge.
- `lr_day` (happens): the rescue.
- `lr_kin` (choice): on the way home, passing a bottle, he asks kindly who would come looking if the character didn't come home some night. **nobody** / **somebody** (they name people, or make them up) / **ask** (they turn the question on him; he laughs and says "Everybody").

It is the warmest talk of the day, and the one line that reads differently afterwards.

*Meanwhile:* word that Rollo's crew of five went down in the hills and he alone came up. The town is buying him drinks.

**2. The toast** (the Drowned Lantern in Cinder Ford). A wake for the five, and Rollo speaks beautifully. Then, to cheer everyone, he tells the barge, and it was he who did what the character did. He raises his cup to them: "and this one held my coat." The room loves it.
- `lr_toast` (choice): **let** (smile and drink) / **claim** (say how it was; the room goes cold, he agrees at once and somehow comes out of it better) / **share** (tell it as the two of them, which wins the room). In the next meeting he pays double to **share**, is careful with **claim**, and to **let** he says out loud how little the character minds.
- `lr_alfie` (choice): Alfie asks whether he should sign on with Rollo. **urge** / **warn** (he is hurt, and thinks about it) / **watch** (promise to keep an eye on him).

Winifred is at the wake, looking at people's boots. A fight, for who wants it: two of Rollo's admirers after **claim**. Gorse is not in town for it, since he is needed later.

*Meanwhile,* by `lr_alfie`: after **warn**, Alfie has not signed yet and says he is thinking about it. Otherwise he has a new hat, and tells everybody that he is one of Lucky Rollo's.

**3. The offer and the shaft** (Cinder Ford, then Harrow Shaft: an old tin mine half a day north, where a rift nobody has recorded opened at the bottom of the shaft. A ledge half way down is as deep as anybody goes in this story; the rift below stays shut and is not explained). One full sitting.
- `lr_offer` (choice): Rollo leaves with six people in the morning, Alfie among them whatever he was told, though after **warn** he hangs back on the ledge. To somebody with nobody he offers a place; to anybody else he offers a day's pay to hold the second rope. **sign** (go down with them) / **rope** (take the job at the top, or follow in secret) / **stop** (needs `rope`: keep the crew from leaving town). A failure means that they left without the character, who comes after them.
- `lr_ledge` (choice, once one turn has passed, unless **stop**): six people stand on the ledge, something stirs below, and the rope starts to go up. **raise** (get everybody up: by strength, magic, a second rope, or by winning Gorse over, which `shares` makes easy, since his own is next) / **some** (get up those who can climb). A failure: the ledge is empty by morning. The character always comes up. Rollo and Gorse stand at the windlass, so a fight here is at the head of the shaft. This step does not read `beaten`: when he has fallen it stays open, nobody is left to pull the rope up, and the character still has to get them out. `lr_rollo` never opens then (its `when` reads `not beaten`), and the story ends as if by **fight**.
- `lr_rollo` (choice, after `lr_ledge` or **stop**): **fight** (he smiles, then doesn't; closed by a won fight) / **square** (needs `rope` and `hanne`: he is giving a toast in the Lantern, to the dead or to a day that went well, when the character walks in with her) / **names** (needs `shares`: have Pell read out every name he signed, in the square, and what he drew for each: his luck, read out as a list) / **deal** (take his offer, a third share and his friendship, and back his story). If the crew came up, his story is that they panicked and he held the rope alone; six frightened people nobody knows stand against Rollo and the character's word.

A fourth meeting, as first drafted, would be the third one's morning after. One long third meeting keeps the pressure on.

**If he falls early** (`beaten`): before the crew has left town, the character has killed the best-loved man in the Reaches in front of people who love him. One step tells that, `lr_after` (choice; `beaten.rollo and not beat.lr_offer`, listed under meeting 1 so that it can open in any): his funeral, and a town that won't look at them. No later meeting comes. `lr_kin`, `lr_toast`, `lr_alfie` and `lr_offer` read `not beaten`, so an open one goes when he falls. A fall after `lr_offer` has closed has no funeral step and goes to `felled` or `drop`. Hanne comes out of hiding, and only the character can say whether he was what they thought. **tell** (needs `hanne`) / **silent** / **pay** (needs `shares`: use his strongbox for the crews' stones and say nothing).

## Endings

In this order; *saved* means **raise** or **stop**. Each changes Cinder Ford. The early ones read `lr_after`, never `beaten` alone, since he can also fall at the end.

| Id | When | What is left | Pays |
|---|---|---|---|
| `early_true` | `lr_after`, **tell** | half the town believes it; his mug hangs in the Lantern, face to the wall | major |
| `early_paid` | `lr_after`, **pay** | new stones for people nobody asked after, and nobody knows who paid | major |
| `early` | `lr_after`, **silent** or failed | a statue is ordered; people cross the street | minor |
| `square` | **square**, saved | nobody shouts. One after another they leave the Lantern, and he goes on with the joke to an empty room. The crew drinks there now | milestone and a thing |
| `square_late` | **square** | the same empty room, and six cups on the bar that nobody will move | major |
| `names` | **names**, saved | a board in the square with every name on it; the last six stand under it, alive, and correct the spelling | milestone and a thing |
| `names_late` | **names** | the board has six more names; people read it aloud on market days | major |
| `felled` | **fight** or `beaten`, saved | the crew tells it for them; some still say he was the best man they knew | milestone and a thing |
| `drop` | **fight** or `beaten` | the rope still hangs down Harrow Shaft, and people from town go out and call | major |
| `partner` | **deal** | the character is toasted beside him; there is a new crew in spring | major |
| `beaten_back` | none of these (he won, or got away with it), saved | the six live and won't sail with him; the town says they lost their nerve | major |
| `toast` | the last | he comes home alone again, and speaks beautifully about the character's friends | minor |

## The last fight

Rollo first, Gorse beside him. Eased by **raise** or **stop**: Gorse has seen enough, and he stands alone. In the fight at the windlass itself neither is closed yet, so Gorse is there. The written moment at half HP: he stops talking. It is the first time anybody has heard him quiet. Nothing in it may speak of people below, since there may be none.

First guess for the ordinary difficulty, to be measured: Levels 1 to 3 an elite and a minion; 4 and 5 an elite and a standard; 6 and 7 a standard one Tier up with a standard; 8 to 10 two standards one Tier up; from 11 an elite and a standard. Eased: the same without the second one, an elite in place of a standard where he would stand alone.

## For the writer

- Near to things already written, so keep them unlike: `friend_with_a_plan` (a rope that comes up frayed; here it never broke) and `knotted_cord` in `world/companions/stories.yaml`. Harrow Shaft joins `regions.yaml` and `geography.md`.

- The first meeting must be fun by itself, with no hint, no look and no shadow. If the narrator winks, the story is lost; the sheet says so.
- The player may well guess at the offer card, since the owner knows a villain is coming. Then the joy is that nobody believes it, so meeting 2 has to land.
- He never threatens. When he is caught he is disappointed in the character, as a friend would be.
- Slot for the character's own: `lr_kin` asks about their debt, flaw or people by name.
- If the owner lets the story reach somebody the character knows, they take Alfie's place from meeting 2 on, and Alfie signs beside them.
