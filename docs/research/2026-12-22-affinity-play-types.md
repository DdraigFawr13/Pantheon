# Research: play types for each affinity (2026-12-22)

## Question and depth

The owner: "Look at DND spells and pathfinder spells and see if you can incorporate elements of those to create a large list of potential play types for each affinity. For now just explore it and report back to me what you find. Look into and research other rpgs and litrpgs to figure out what others are possible. I don't mind a large skill list if it gives a lot of versatility to each affinity". Later the same day: "not every affinityt needs every play type but I want them to have options and to be able to have unique and different play styles".

Depth: Standard, done in one session with no subagents. The owner gave no depth, so I chose it. Cost not measured. Status: Proposed, nothing here is approved or canon.

## Answer

The phone version held the same drafts; they are all under "Play types" below.

- 114 draft play types, 6 for each of the 19 named affinities, no two affinities with the same set. 46 can be built from the 24 effect kinds that exist; 68 need one of 11 new rules.
- More entries alone will not make affinities play differently. All 208 Rare affinity skills carry one of the same 7 Rare-only kinds (D-128), and each kind appears in 12 to 18 affinities.
- Suggested pilot: Spirit, Water and Frost with three rules (more uses outside fights, lasting states, a count you build): 14 of their 18 play types. Classless ruleset only (D-136). Main risk: three rules at once are harder to balance than one.
- Play types are not a choice the player locks in; they come from which skills are learned.
- Alternatives: write only the 46 that work today (cheapest, but keeps the sameness above); build changing the field first (affects every element, but it is the largest rule and D-056 put it after the first version).

### New rules

Sizes are estimates: small about 1 build session, medium 2 to 3, large 4 or more. "Allies with a body" can reuse `engine/companion.py` (D-170) and should be checked against its beast slice.

| Rule | Size | Play types | What it adds |
|---|---|---|---|
| More uses outside fights | Medium | 19 | Spells do 5 things outside a fight today: open, mend, find, cross and persuade. This adds more, such as send, disguise, question, shelter and scout, each with its own check. |
| Lasting states | Medium | 10 | A state you hold, with a good side and a bad side. One at a time, and switching is a choice. |
| Changing the field | Large | 6 | The field itself is wet, icy, burning, dark or overgrown, and every element reacts to it. |
| A count you build | Medium | 6 | Heat, charge, verses, dread. You build it over turns and choose when to spend it. |
| Now or later | Medium | 5 | Effects that land in a few turns, and power you pay for in a few turns. |
| Allies with a body | Medium | 4 | Golems, wolves and raised dead that take blows and can be spent. Today a summoned thing only adds hits. |
| Spare health | Small | 5 | A shell that takes hits before you do, and does something when it breaks. |
| Copy and repeat | Medium | 4 | Repeat your last skill, or borrow a move from a foe or beast you know. |
| Answering a move | Medium | 3 | Foes already show what they'll do next. This lets you bet on it and cancel it. |
| Tied foes | Small | 3 | Two foes share hits or conditions. |
| Holding harm | Medium | 3 | Harm you take is held, spread out, undone or given back. |

## Findings

Pages were read through a summarising fetch tool, so quoted words are as that tool returned them.

1. **D&D schools**: "Divination spells allow the caster to percieves beyond what their normal senses allow." https://rpgbot.net/dnd5/how-to-play/schools-of-magic . Spell names: https://www.aidedd.org/en/rules/spells/ (names only) and https://www.dndbeyond.com/sources/dnd/free-rules/spell-descriptions (effects, A to D only).
2. **Pathfinder kineticist**, a job per element: earth is "Strong on defense, weak on attack." https://paizo.com/threads/rzs43us2 ; element rules https://2e.aonprd.com/Classes.aspx?ID=23&NoRedirect=1 and https://2e.aonprd.com/Elements.aspx
3. **Pathfinder spells**: https://rpgbot.net/p2/characters/remastered-divine-spell-list (ranks 1 to 3) and https://rpgbot.net/p2/characters/remastered-arcane-spell-list (up to rank 2); witch https://2e.aonprd.com/Classes.aspx?ID=38
4. **Ars Magica**: "'Technique' and 'Form' translate roughly into 'Verb' and 'Object' in a kind of statement." https://www.mad-irishman.net/ars/vigil_cavernae/magic_primer.html
5. **Last Epoch** masteries (minions, totems, forms, echoes, shields, runes): https://maxroll.gg/last-epoch/resources/class-and-mastery-introductions
6. **Diablo 4** class mechanics: https://www.pcgamer.com/diablo-4-class-mechanics/
7. **Divinity: Original Sin 2**: "both oil and poison clouds are highly flammable." https://www.gamesradar.com/divinity-original-sin-2-skills
8. **Slay the Spire** orbs and stances: https://twinfinite.net/guides/all-characters-in-slay-the-spire-explained/
9. **World of Warcraft** Atonement: https://method.gg/guides/discipline-priest/playstyle-and-rotation
10. **Cradle**: "A Path is a structured approach to practicing the sacred arts." https://booksofbrilliance.com/2026/12/08/cradle-sacred-arts-explained/
11. **He Who Fights with Monsters**, afflictions stacked then fed on (paraphrase): https://www.novelpantheon.com/novels/he-who-fights-with-monsters/characters/jason-asano
12. **Spheres of Power** builds a spell from a base plus talents: https://tvtropes.org/pmwiki/pmwiki.php/TabletopGame/SpheresOfPower
13. **Mage Errant**, one affinity used many ways: https://tvtropes.org/pmwiki/pmwiki.php/Literature/MageErrant

Spell effects from E to Z in D&D, Spirit Link, Mark of Blood, and sources that name a kind of game rather than a game (berserkers, portals, time mages, damage-storing fighters, magnetism) and Final Fantasy's blue mages are from general knowledge, not a page read here. Ideas only were taken; names and wording are new, and were checked for clashes with names in `world/data/`.

## Play types

### Flame

Fire destroys. It never heals and never blocks.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Slow Burner | Damage | today (`condition`, `spread`, `detonate`) | Set foes alight, keep them alight, then set the whole lot off at once. | Tinderline: burning that jumps to the next foe when one falls; Last Match: use up every turn of burning left for one big burst | Damage-over-time warlocks (Last Epoch) |
| Furnace | Damage | a count you build | Every Flame skill adds Heat, and Heat makes the next one hit harder. Fill up and you must vent it or burn yourself. | Bank the Fire: gain Heat in place of attacking; Vent: spend all Heat as one blast | Orbs you store and spend (Slay the Spire) |
| Fuse-layer | Damage | now or later | Plant fire that goes off turns from now and grows while it waits. You win by staying alive until it lands. | Buried Coal: lands in 3 turns, stronger for each turn waited; Short Fuse: set off a waiting fire early | Delayed Blast Fireball (D&D) |
| Living Torch | Defence | lasting states | Wear the fire. Anyone who hits you burns, but you lose a little health each turn it's lit. | Wickskin: light yourself; foes who strike you burn; Gutter: put yourself out to scorch every foe | Fire Shield (D&D) |
| Smelter | Control | today (`ignore_guard`, `condition`, `steal`) | Heat what they carry until they drop it. Best against armour and weapons. | Glowing Hilt: the foe drops its weapon; Slagged Plate: its guard stops counting for the fight | Heat Metal (D&D) |
| Hearth-reader | Outside fights | more uses outside fights | Fire as a tool: signals, smoke, forging, and seeing what a fire once saw. | Smoke Letter: send a short message to anyone who can see the smoke; What the Ashes Saw: watch the last hour around a dead fire | Ars Magica (know, change, control fire) |

### Frost

Frost slows, then stops, then breaks. It never heals and never hurries.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Long Freeze | Control | today (`condition`, `field`) | Chill, then hold, then chill the next one. Foes barely get to act. | Numbing Air: every foe is chilled each turn; Locked Joints: a chilled foe is held | Cone of Cold (D&D) |
| Icebreaker | Damage | today (`condition`, `extra_hit`, `detonate`) | Freeze a foe solid, then hit it once, very hard. | Hairline: a held foe takes 1 more hit; Break the Ice: end a freeze for a hit per turn left | Freeze and shatter builds (action RPGs) |
| Rink-maker | Control | changing the field | Ice the floor. Foes fall, and everyone's plans change, yours too. | Sheet Ice: foes who attack may fall; Thin Ice: break the floor under one foe | Ice surfaces (Divinity: Original Sin 2) |
| Icicle Rack | Damage | a count you build | Grow icicles one by one and choose when to let them fly. | Grow a Fang: add one icicle; All Teeth: loose every icicle, split as you like | Orbs you store and spend (Slay the Spire) |
| Cold Shell | Defence | spare health | A coat of ice takes the hits first. When it cracks, whoever cracked it is chilled. | Rimecoat: a shell that takes 3 hits; Shed Ice: break your own shell to chill everyone | Ice Armor (Diablo 4) |
| Coldkeeper | Outside fights | more uses outside fights | Stop things changing: food, bodies, poison, a river. | Winter Bridge: freeze a way over water; Hold the Hour: slow a poison or a wound until help comes | Gentle Repose, Shape Water (D&D) |

### Water

Water flows, washes and pulls under. It never makes hard walls.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Drowner | Control | today (`condition`, `detonate`) | Pull them down and keep them there. | Riptide Hook: the foe goes down; Lungful: a downed foe takes a hit per turn left | Watery Sphere (D&D) |
| Washer | Healing | today (`cleanse`, `regrow`, `slip`) | Small, steady healing that also rinses off whatever is wrong with you. | Rinse: end two costs of overreaching; Clear Spring: heal a little each turn | Water as the healing element (Pathfinder kineticist) |
| Ebb and Flood | Tricks | lasting states | Two states. In Ebb you take less harm and store force. In Flood you give it back. | Turn the Tide: switch state; Floodmark: hits harder the longer you were in Ebb | Calm and Wrath stances (Slay the Spire) |
| Rain-caller | Tricks | changing the field | Soak the field first. Wet foes conduct storm, fires die and frost bites deeper. | Cloudburst: the field is wet for the fight; Standing Water: wet foes are pulled off their feet | Water plus air combos (Divinity: Original Sin 2) |
| Millwheel | Defence | today (`slip`, `retaliate`, `trigger`) | Let the blow through and turn its weight on the one who threw it. | Backwash: the first foe to strike you goes down; Round Again: whoever strikes you takes 1 hit back | Redirecting martial styles |
| Riverwise | Outside fights | more uses outside fights | Breathe it, cross it, read it, hide things under it. | Borrowed Gills: breathe under water for an hour; Parted Way: open a dry path for a few breaths | Control Water, Water Breathing (D&D) |

### Storm

Storm is speed and shock. It never heals and never sits still.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Forklight | Damage | today (`chain`, `condition`, `extra_hit`) | One bolt, many foes. Shock them so the next bolt jumps further. | Jumping Spark: hits 1 more foe; Grounding Strike: a held foe takes extra | Chain Lightning (D&D) |
| Stormcell | Damage | a count you build | Every move adds charge. Let it build and the big strike lands on its own. | Static Coat: moving adds charge; Discharge All: spend it on one foe or spread it out | Combo points (Diablo 4 Rogue) |
| First Strike | Damage | today (`extra_move`, `execute`, `bonus`) | Act twice, finish the weakest and be gone before they answer. | Eyeblink: take a second move; Before the Thunder: finish a nearly beaten foe | Haste (D&D) |
| Rodsetter | Allies | allies with a body | Plant metal rods. They draw blows meant for you and spit lightning back. | Set a Rod: a rod that takes 2 hits and strikes each turn; Overload the Rod: blow it up | Storm totems (Last Epoch shaman) |
| Circuit-breaker | Control | answering a move | Watch what the foe is about to do and jolt it at the right moment. | Skip a Beat: stop one heavy blow you saw coming; Short the Arm: guess right and it's held next turn too | Counterspell (D&D) |
| Weatherhand | Outside fights | more uses outside fights | Call weather, wake dead machines, send light across a valley. | Turn the Weather: rain, clear or wind for an hour; Wake the Works: start an old device | Control Weather (D&D) |

### Wind

Wind moves things. It never lingers as harm and never heals.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Skirmisher | Damage | today (`extra_move`, `slip`, `bonus`) | Hit, step out, hit again. You're never where the blow lands. | In and Out: attack, then the next blow misses; Second Wind-step: take another move | Air as the movement element (Pathfinder kineticist) |
| Arrow-turner | Defence | today (`slip`, `retaliate`) | Nothing thrown reaches you, and some of it goes back. | Lee Side: the next 2 blows miss; Return Post: whoever strikes you takes 1 hit | Wind Wall (D&D) |
| Herder | Control | changing the field | Shove foes into whatever is already on the field: fire, ice, water, each other. | Hard Push: move a foe into a hazard; Two Birds: throw one foe into another | Forced movement (Pathfinder kineticist) |
| Skydancer | Defence | lasting states | Fight from the air. Most foes can't reach you, but you hit lighter. | Leave the Ground: take to the air; Stoop: drop on a foe; hits hard and lands you | Fly (D&D) |
| Breath-taker | Control | today (`condition`, `steal`) | Take the air out of them. They swing weakly and can't guard. | Winded: the foe hits weaker; Stolen Breath: its guard fails and yours rises | Life-steal debuffs, as wind |
| Whisper-runner | Outside fights | more uses outside fights | Carry sound and scent, or glide where stairs would be. | Word on the Wind: speak to someone a mile off; Feather Down: fall any height safely | Message, Wind Walk (D&D) |

### Stone

Stone endures and crushes. It's never fast.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Bastion | Defence | today (`bonus`, `trigger`) | Stand there and refuse to fall. | Dig In: a large defence bonus for 2 turns; Not Today: a blow that would Down you leaves you standing | Stoneskin (D&D) |
| Slow Avalanche | Damage | now or later | Start something heavy. It lands turns later and nothing stops it. | First Pebble: a rockfall that lands in 3 turns; Add Weight: each turn you guard makes it bigger | Delayed Blast Fireball (D&D), turned to rock |
| Ground-shaper | Control | changing the field | Change the field: pits, ridges, cover. Foes fight on your terms. | Raise a Ridge: high ground for you; Open a Pit: the next foe to come at you falls in | Move Earth, Erupting Earth (D&D) |
| Golem-maker | Allies | allies with a body | Build a stone body to stand beside you and take the blows. | Rough Shape: a small golem that takes 3 hits; Mend the Cracks: guard to repair it | Summon Construct (D&D) |
| Statue-maker | Control | today (`condition`, `detonate`, `execute`) | Turn a foe to stone, limb by limb. | Heavy Feet: the foe is held; Last Expression: a nearly beaten foe turns to stone | Flesh to Stone (D&D) |
| Delver | Outside fights | more uses outside fights | Tunnel, shape shelter, and ask old walls what they remember. | Open the Seam: pass through a stone wall; What Walls Keep: learn who last stood here | Meld into Stone, Passwall (D&D) |

### Iron

Iron is weapons and armour. It never heals.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Arms-breaker | Control | today (`condition`, `steal`, `ignore_guard`) | Take their tools apart, then use the pieces. | Shear the Rivets: its guard fails for the fight; Finders Keepers: disarm it and gain attack | Metal's anti-armour aura (Pathfinder kineticist) |
| Rack of Arms | Tricks | lasting states | Carry several weapons and swap mid-fight. Each one plays differently. | Draw Heavy: slow, big hits; Draw Long: foes who close take a hit | Four weapons at once (Diablo 4 Barbarian) |
| Bladecaller | Damage | today (`summon`, `chain`) | Loose blades hang in the air and fight for you. | Hanging Knife: a blade strikes each turn; Send Them All: hit up to 3 foes | Spiritual Weapon (D&D) |
| Lodestone | Control | today (`condition`, `chain`, `extra_hit`) | Pull metal to you, or foes by the metal they wear. | Drag by the Mail: the foe goes down; Clash Together: two armoured foes hit each other | Magnetism powers (superhero RPGs) |
| Plate-shedder | Defence | spare health | Wear armour in layers and throw each layer off as a weapon. | Layer On: add a plate that takes hits; Burst the Buckles: fling every plate outward | Ring of Shields (Last Epoch forge guard) |
| Field Smith | Outside fights | more uses outside fights | Fix, forge, open and test anything made of metal. | Key from Nothing: open a lock with loose iron; True Ring: tell if metal is false, cursed or stolen | Fabricate, Knock (D&D) |

### Growth

Growth is slow and patient. It never bursts.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Bramblehide | Defence | today (`retaliate`, `bonus`) | Let them hit you. They'll regret it. | Bristle: whoever hits you takes 1 hit; Deep Bark: defence that builds while thorns are up | Wall of Thorns (D&D) |
| Spore-farmer | Control | today (`field`, `condition`) | Fill the air and let it work: weak, dizzy, sleepy. | Puffball: every foe is poisoned each turn; Dream Cap: a foe strikes its own side | Infestation, Stinking Cloud (D&D) |
| Seed-sower | Healing | now or later | Plant now, harvest later. Each seed becomes healing, thorns or roots. | Plant a Seed: blooms in 3 turns; Early Harvest: take a smaller bloom now | Goodberry (D&D), stretched over a fight |
| Overgrower | Control | changing the field | The forest takes the field a bit more each turn. Long fights are yours. | Creeping Green: the field gets worse for foes each turn; Swallowed Path: nobody can flee | Spike Growth, Plant Growth (D&D) |
| Barkwarden | Defence | spare health | Grow a skin that takes hits and grows back. | New Bark: a shell that regrows 1 hit a turn; Shade Tree: put your bark on a companion | Wood's borrowed health (Pathfinder kineticist) |
| Green-tongue | Outside fights | more uses outside fights | Ask the trees, feed a camp, find the path. | Ask the Oldest Tree: what passed this way; Set a Table: food for the day from nothing | Speak with Plants, Tree Stride (D&D) |

### Beast

Beast is body and instinct. It never fights with spells at range.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Quarry-hunter | Damage | today (`condition`, `execute`, `bonus`) | Pick one foe and never let go. | Blood Scent: the foe bleeds and can't hide; Run It Down: finish a nearly beaten foe | Hunter's Mark (D&D) |
| Pack-leader | Allies | allies with a body | Fight as a pack. Beasts take blows, flank and answer your calls. | Come to Heel: a wolf that takes hits and bites; At the Throat: the whole pack strikes one foe | Companions (Last Epoch beastmaster) |
| Many-shapes | Tricks | lasting states | Change shape for the moment: bear to endure, wolf to hunt, bird to escape. | Bear's Weight: tougher, slower; Hawk's Eye: hard to hit, light blows | Animal forms (Last Epoch druid) |
| Red Mist | Damage | today (`extra_move`, `overdrive`, `extra_hit`) | Attack faster and faster and stop caring about defence. | No Leash: two attacks, guard drops; Taste of It: pay health, hit much harder | Berserkers (many RPGs) |
| Skin-thief | Tricks | copy and repeat | Learn a trick from each kind of beast you beat, and carry a few at a time. | Learn the Bite: take one move from a creature you know well; Wear the Trick: use it once a fight | Blue mages (Final Fantasy) |
| Beast-speaker | Outside fights | more uses outside fights | Talk to animals, borrow their eyes, send them on errands. | Errand Crow: send a bird with a message; Low Voices: ask an animal what it saw | Speak with Animals, Animal Messenger (D&D) |

### Light

Light reveals and judges. It never hides.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Judge | Damage | today (`condition`, `extra_hit`, `execute`) | Blind the guilty, then pass sentence. | Harsh Noon: the foe is blinded; Sentence: a blinded foe takes 1 more hit | Divine Smite (D&D) |
| Mirror-smith | Damage | today (`retaliate`, `chain`) | Bend light: split it between foes or throw their blows back. | Split Beam: hits 2 more foes; Bright Shield: a blow on you returns 1 hit | Prismatic Wall (D&D) |
| Sunbearer | Defence | lasting states | Carry an aura. While it's lit your side is stronger and you can't hide. | Raise the Lamp: you and your companion fight better; Unblinking: swap it for one that burns shadow and the dead | Holy Aura (D&D; Last Epoch paladin) |
| Dawnkeeper | Damage | a count you build | Gather light from first light to noon, then let the day break. | First Light: gather one measure; Noonfall: spend it all; every foe is blinded | Sunbeam (D&D), as a build-up |
| Champion | Defence | answering a move | Call out a foe, see its blow coming and step into it. | Face Me: one foe must come at you; Seen It: meet the right blow and it lands on nothing | Marked challengers (tabletop RPGs) |
| Truth-seer | Outside fights | more uses outside fights | See lies, hidden doors and what really happened. | Plain Speech: nobody nearby can lie for a minute; Bare Wall: hidden things show their edges | Zone of Truth, True Seeing (D&D) |

### Shadow

Shadow hides, frightens and takes. It never heals.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Backstabber | Damage | today (`bonus`, `extra_hit`, `execute`) | Vanish, strike once from nowhere, vanish again. | Unseen: your next attack lands far better; One Clean Cut: finish a nearly beaten foe | Backstab rogues (Divinity: Original Sin 2) |
| Terror | Control | today (`condition`, `field`, `detonate`) | Make them too scared to fight. | Something Behind You: the foe won't attack; Lights Going Out: every foe is afraid each turn | Fear (D&D) |
| Second Shadow | Tricks | copy and repeat | Your shadow repeats what you did a moment later. | Loose the Shadow: it repeats your next skill, weaker; Trade Places: it takes the next blow | Shadows that copy skills (Last Epoch rogue) |
| Nightfall | Control | changing the field | Darken the field bit by bit. The darker it is, the stronger you are. | Snuff: put out every light; Full Dark: foes blinded, you unseen | Darkness (D&D) |
| Strength-thief | Tricks | today (`steal`, `drain`) | Take what makes them good and wear it. | Lift the Nerve: its guard fails and yours grows; Pocketed Speed: it slows and you gain attack | Curses that weaken and feed you |
| Faceless | Outside fights | more uses outside fights | Go where you shouldn't, as someone you're not. | Borrow a Face: look like someone for an hour; Door in the Dark: step from one shadow to another nearby | Disguise Self (D&D); shadow walking (He Who Fights with Monsters) |

### Life

Life heals and sustains. Too much of it burns the dead.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Field Healer | Healing | today (`regrow`, `cleanse`, `bonus`) | The best plain healing in the game. | Warm Hands: a strong heal; Steady Pulse: heal a little each turn | Cure Wounds, Regenerate (D&D) |
| Battle-mender | Healing | today (`drain`, `extra_hit`) | Heal by hitting. Stopping to heal is never your best move. | Give and Take: hits heal you; Bright Blow: more against the dead | Atonement (World of Warcraft priest) |
| Brimming | Defence | spare health | Heal past full and the extra stays on you as a living shield. | Overfull: extra healing becomes a shell; Spill Over: break the shell to heal a companion | False Life (D&D) |
| Burden-bearer | Allies | holding harm | Take the hurt meant for a companion, and pay it off slowly. | Give It Here: their wound becomes yours, spread over turns; Set It Down: guard to shed what's left | Warding Bond, Life Transference (D&D) |
| Won't Stay Down | Defence | today (`sustain`, `trigger`, `regrow`) | You drop and you get up again. | One More: a blow that would Down you leaves 1 HP; Back on Your Feet: come back with a quarter of your health | Death Ward (D&D) |
| Physician | Outside fights | more uses outside fights | Cure sickness, read a body, quicken a field. | Name the Sickness: know what ails someone and what cures it; Good Soil: a field recovers in a night | Lesser Restoration (D&D) |

### Death

Death takes. It never truly heals.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Reaper | Damage | today (`execute`, `drain`, `extra_hit`) | Weak foes simply stop. Each one feeds you. | Call Time: finish a nearly beaten foe; Gleaning: take health from the hit | Finger of Death (D&D) |
| Raiser | Allies | allies with a body | Every foe you drop can stand up for you. Spend them before they rot. | Up You Get: a fallen foe fights for you; Burst the Bones: spend one to hit everyone | Animate Dead (D&D); Book of the Dead (Diablo 4) |
| Witherer | Control | today (`condition`, `field`, `detonate`) | Let time do the work. They weaken each turn. | Grey Touch: the foe hits weaker; Years at Once: cash in the withering for hits | Blight (D&D) |
| Bone-wearer | Defence | spare health | Build armour from the fallen. The longer the fight, the thicker it gets. | Gather Bones: each fallen foe adds to your shell; Rattle: throw it all at one foe | Bone armour (Divinity: Original Sin 2) |
| Cold One | Tricks | lasting states | Step halfway into death. Nothing can heal you, and little can hurt you. | Hold Your Breath: most harm slides off, no healing; Come Back: end it with one draining blow | Reaper Form (Last Epoch lich) |
| Gravespeaker | Outside fights | more uses outside fights | The dead know things and mostly want to talk. | Three Questions: ask a body three things; Still Watch: a corpse warns you of visitors | Speak with Dead, Alarm (D&D) |

### Mind

Mind reads, tricks and foresees. It never does bodily harm.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Puppeteer | Control | today (`condition`, `steal`) | Make them fight each other. | Wrong Friend: the foe strikes its own side; Idle Hands: it drops its weapon | Dominate Person, Compulsion (D&D) |
| Illusionist | Defence | today (`slip`, `summon`, `field`) | Fill the room with things that aren't there. | Three of Me: the next 3 blows hit fakes; Crowded Room: every foe is confused | Mirror Image (D&D) |
| Chess-player | Tricks | answering a move | Bet on the foe's next move. Guess right and you take the turn off it. | Call It: name its next move; right, and it fails; Two Ahead: see its next two moves | Foresight (D&D) |
| Nightmare-weaver | Damage | a count you build | Feed one foe's fear a little at a time until it breaks. | Plant a Doubt: add one dread; Wake Screaming: at full dread, it's out of the fight | Phantasmal Killer (D&D) |
| Hive | Control | tied foes | Join their minds. What one feels, all feel. | Shared Thought: two foes share conditions; Echo in the Skull: scare one, scare both | Telepathic Bond (D&D), turned hostile |
| Dreamwalker | Outside fights | more uses outside fights | Read a room, visit a dream, find a lost memory. | Surface Thoughts: hear what someone is trying not to say; Sleep Visit: talk to someone in their dream | Detect Thoughts, Dream (D&D) |

### Song

Song is rhythm and nerve. It's never silent.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Ballad-keeper | Allies | lasting states | Hold one song at a time. It gets better the longer you keep it going. | Strike Up: start a song of attack or defence; Change Key: swap songs without losing the build | Bardic songs (D&D, Pathfinder) |
| Versemaker | Damage | a count you build | Three verses, then a chorus. Which verses you sang decides what the chorus does. | Pick a Verse: each adds its own note; Bring It Home: the finish, shaped by your three | Runes that combine into a spell (Last Epoch runemaster) |
| Lullabist | Control | today (`condition`, `field`, `steal`) | Send them to sleep one by one and choose who wakes. | Hush Now: the foe sleeps until hit; Everybody Down: every foe drowses each turn | Sleep (D&D) |
| Bellringer | Damage | today (`condition`, `extra_hit`, `detonate`) | Find the note that cracks things: stone, nerves, armour. | Strike the Bell: its guard fails; Right Note: a shaken foe takes more | Shatter (D&D) |
| Round-singer | Tricks | copy and repeat | Sing it once and the room sings it back. | In the Round: your last song skill repeats next turn; Join In: a companion echoes it too | Void Knight echoes (Last Epoch) |
| Crowd-mover | Outside fights | more uses outside fights | Hold a tavern, start a rumour, turn a mob. | Everyone Listen: a crowd can't look away; Catchy Tune: a rumour spreads by morning | Enthrall, Suggestion (D&D) |

### Binding

Binding ties, curses and collects debts. It's never raw force.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Jinx-layer | Control | today (`condition`, `field`, `detonate`) | Stack bad luck on them until everything they try goes wrong. | Crossed Stars: cursed for the fight; Everything at Once: end the curse for a burst of hits | Hex, Bane, Bestow Curse (D&D) |
| Same Rope | Damage | today (`tether`, `retaliate`) | Tie yourself to a foe. What hurts you hurts it. | Shared Skin: it loses hits when you're hurt; Pull the Knot: a blow on you returns | Hellish Rebuke (D&D) |
| Knot-maker | Control | tied foes | Tie foes to each other. Hit one and the rest feel it. | Tied Ankles: two foes share every hit; Tight Circle: tie a third | Spirit Link (Pathfinder) |
| Borrower | Tricks | now or later | Take the power now. The bill comes in three turns. | On Account: a huge boost; you pay in 3 turns; Pass It On: move your bill to a foe | Bargains with a patron (Pathfinder witch) |
| Seal-setter | Defence | today (`trigger`, `field`, `condition`) | Prepare the ground with seals and let them walk in. | Sealed Step: the first foe to strike you is held; Written Ring: every foe is cursed each turn | Glyph of Warding (D&D) |
| Deal-maker | Outside fights | more uses outside fights | Locks, wards and fair bargains with teeth. | Only My Hand: a door opens for you alone; Fair Terms: you both know if a deal is broken | Arcane Lock (D&D) |

### Space

Space is distance. It folds, skips and goes around.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Blink-fighter | Damage | today (`ignore_guard`, `slip`, `sure_flee`) | Appear behind them, cut past the guard, and be elsewhere. | Behind You: the hit ignores guard; Half a Step Out: the next blow misses | Misty Step, Blink (D&D) |
| Doorkeeper | Control | today (`retaliate`, `condition`, `field`) | Open small doors in the wrong places. Their blows arrive somewhere else. | Bad Door: a blow aimed at you hits its owner; Maze of Doors: every foe is confused | Portals (many games) |
| Exiler | Control | now or later | Put one foe out of the world for a while. Everything you set up lands when it returns. | Away With You: gone for 2 turns; Welcome Back: every hit you saved lands at once | Banishment, Maze (D&D) |
| Weightless | Tricks | lasting states | Switch between light and heavy. Light, you can't be pinned. Heavy, nobody else can stand. | Go Light: hard to hit, weak blows; Go Heavy: foes near you fall | Reverse Gravity (D&D) |
| Rewinder | Defence | holding harm | Undo a blow a turn after it lands, if you still can. | Take It Back: the last blow never happened; Bank the Hurt: hold one wound off for 3 turns | Undoing magic (time mages) |
| Wayfarer | Outside fights | more uses outside fights | Carry a room with you, reach across a wall, shorten a road. | Deep Pocket: hide things nobody can find; Familiar Door: return to a place you've marked | Teleportation Circle (D&D) |

### Blood

Blood pays in health for power. Nothing is free.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Bleeder | Damage | today (`condition`, `detonate`, `extra_hit`) | Many small cuts, then open them all. | Paper Cuts: the foe bleeds; Pull the Thread: all the bleeding at once | Necromancer bleeds (Divinity: Original Sin 2) |
| Blood-payer | Damage | today (`overdrive`, `blood_price`) | Spend your own health for blows nobody else can throw. | Pay Up Front: spend health, double the skill; Red Bargain: health in place of mana | Health-spending lich (Last Epoch) |
| Feaster | Healing | today (`drain`, `condition`, `steal`) | Take it back from them. You're safest in the middle of a fight. | Drink Deep: heal from a bleeding foe; Fresh Vigour: it weakens and you gain attack | Vampiric Touch (D&D) |
| Scarred | Tricks | holding harm | Remember every wound. One day, give them all back. | Keep Count: harm you take is stored; Settle Up: return it all to one foe | Damage-storing fighters (many games) |
| Blood-twin | Control | tied foes | Make two foes kin. Wound one and the other bleeds. | Same Vein: two foes share bleeding; Cut the Weak One: hits on one reach the other | Blood magic, as sympathetic wounds |
| Kin-tracker | Outside fights | more uses outside fights | One drop tells you who, where and whose child. | Follow the Drop: track someone from their blood; Whose Line: know if two people are kin | Mark of Blood (Pathfinder) |

### Spirit

Spirit is souls and ancestors. It never makes solid walls.

| Play type | Role | Needs | How it plays | Sample moves | Idea from |
|---|---|---|---|---|---|
| Exorcist | Damage | today (`extra_hit`, `condition`, `execute`) | Unmake ghosts and the walking dead. Still useful on the living. | Out With You: 1 more hit on the dead; Name the Guest: a possessed foe loses its guard | Dispel Evil and Good (D&D) |
| Caller | Allies | today (`summon`, `bonus`, `slip`) | Ask an ancestor to fight for you for a few turns. | Old Soldier: a spirit strikes each turn; Aunt's Warning: the next blow misses | Spiritual Weapon, Spirit Guardians (D&D) |
| Ghostwalker | Defence | today (`slip`, `ignore_guard`, `sure_flee`) | Step half out of your body. Blows pass through, and so do yours. | Thin: the next 2 blows pass through you; Cold Hand: hits past any guard | Etherealness (D&D) |
| Host | Tricks | lasting states | Let a spirit in. Each one fights its own way and wants something for it. | Let the Bear In: tough and stubborn; Let the Thief In: quick and light-fingered | Spirit animals (Diablo 4 druid) |
| Memory-wearer | Tricks | copy and repeat | Borrow one skill from someone who died here. | Who Fell Here: learn one move from a fallen foe; Last Lesson Given: use it once, then let them go | Soul-learning powers (progression fantasy) |
| Medium | Outside fights | more uses outside fights | Speak for the dead, settle a haunting, leave your body to look around. | Sit With Them: talk to a ghost calmly; Leave the Chair: scout as a spirit | Astral Projection, Speak with Dead (D&D) |

## Inputs

Counts at `main` 302cb6c from `world/data/skills.yaml` and `effects.yaml`: 820 skills not cut, 675 with an affinity, 208 of those Rare. "Learnable" leaves out path and evolution skills. The limits ("never heals") are the owner-approved element identities (D-098). Scripts and source list: project files `pantheon-plan/tools/play-types/` (`stats.py`, `src.txt`, `build.py`). Sealed and secret canon, hidden titles and arc text were not read.

## Not searched

- D&D spell effects past D, and Pathfinder spells above rank 3 or on the occult and primal lists: the pages were cut off or empty, and Archives of Nethys spell pages returned no entries.
- Path of Ascension, The Primal Hunter, Defiance of the Fall and Dungeon Crawler Carl: their pages failed to load or searches gave nothing on how powers play.
- Licences: only ideas are used, no text. If spell text were ever copied, the SRD and ORC terms would need reading first.
- Papers, GitHub issues, and pricing: no method, library or service is being chosen.
- Morgan's other repos' LESSONS: not searched.
- Balance: no play type was simulated.
