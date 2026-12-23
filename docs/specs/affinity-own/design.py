"""The proposed list: one own thing per affinity, joined skills, Talents. Numbers match prototype/own.py."""
# affinity: (own thing, rule, inspired by, [(name, rarity, kind, text)])
OWN={
'Flame':('Heat you can barely hold','Each clean Flame hit adds 1 heat, and each heat adds 5 to your attacks. At 3 it burns you for 4% of your health every turn until you let it go.','the Machinist’s heat in Final Fantasy XIV',[('Heat Burst','U','Bolt','With 2 heat or more, let it all go: 1 extra hit, and every other foe loses 1.')]),
'Frost':('Icicles worth keeping','Each icicle you hold adds 5 to your defence, so throwing them costs you something.','the Defect’s orbs in Slay the Spire',[('Icicle Guard','C','Guard','Break 1 icicle. No blow lands this turn, and whoever swung is chilled.')]),
'Water':('One pool, two uses','Every turn a foe swings at you, 1 water gathers. The same water can hit or heal, never both.','our own Release the Flood, opened up',[('Drain the Pool','C','Ward','Guard, drink all the water, and heal 6% for each.')]),
'Storm':('Charge that never sits still','A clean Storm hit adds 1 charge and guarding loses 1. With 3 held, your next Storm hit overloads: 1 extra hit, and every other foe loses 1.','the Overload meter in Clair Obscur',[('Spark Dodge','C','Move','Spend 1 charge. No blow lands this turn, and you get a second move.')]),
'Wind':('Height you can be knocked out of','A blow that hurts you drops you 1. Stay clear and you keep it.','our own idea',[('Crashing Winds','U','Bolt','Spend all your height: 1 extra hit, and every foe falls for 2 turns.')]),
'Stone':('Rooted (nothing to count)','You answer with patience. Stone rewards the turns you spent taking it.','our own Bastion play type, taken further',[('Hold Firm','C','Guard','A stance. No single turn can take more than 12% of your health. Your attacks lose 5.'),('Waiting Strike','C','Strike','1 extra hit for each turn in a row you just spent guarding, up to 3.')]),
'Iron':('Blades you call back','Blades you throw stay where they land, and they are still yours.','the Regent’s forged blades in Slay the Spire 2',[('Recall Blades','C','Strike','With blades thrown, 1 extra hit as they fly back through the foe and onto your rack.')]),
'Growth':('Rings that grow by themselves','Once planted, you gain 1 ring every turn, up to 4, whatever else you do.','our own idea',[('Grow Rings','C','Ward','Start growing rings for the rest of the fight.'),('Harvest Rings','C','Bolt','Spend all your rings: 1 extra hit for every 2, and heal 3% for each.')]),
'Beast':('Frenzy','Each clean hit adds 1 frenzy, worth 7 on your attacks. One turn without attacking loses all of it.','our own idea',[('Build Frenzy','C','Strike','A hit that adds 2 frenzy instead of 1.'),('Release Frenzy','U','Strike','With 2 frenzy or more, spend it all for 2 extra hits.')]),
'Light':('Guilt on one named foe','You name a foe. Every time it swings at you, its guilt grows by 1, up to 3.','the combo token in Darkest Dungeon 2',[('Mark Guilt','C','Ward','Guard and name a foe. It starts with 1 guilt.'),('Punish Guilt','C','Bolt','1 extra hit for each guilt. No guard stops it.')]),
'Shadow':('Quiet','Each turn nothing hurts you adds 1 quiet, worth 5 on your attacks. One blow that hurts loses all of it.','Perfection in Clair Obscur',[('Quiet Step','C','Move','No blow lands this turn, and your attacks gain 10 for 2 turns.'),('Silent Strike','U','Strike','Spend your quiet: 1 extra hit for each.')]),
'Life':('A heartbeat','Do something different from last turn (strike, guard, move) to keep the beat: heal 3% and gain 1. Do the same thing twice and you lose them all.','our own idea',[('Steady Heartbeat','C','Guard','A guard that always keeps the beat, unless you use it twice running.'),('Surging Heartbeat','C','Bolt','Spend beats: 1 extra hit and 3% healing for each.')]),
'Death':('Last breaths','You catch 1 when a foe falls, and 1 each turn a withered foe is still standing.','our own idea',[('Dying Breath','C','Bolt','A hit that withers the foe for 3 turns.'),('Inhale','C','Ward','Spend your breaths to heal 7% for each.'),('Exhale','U','Bolt','Spend your breaths: 1 extra hit for each.')]),
'Mind':('A thought that grows on its own','You plant it and wait. Two turns later the foe breaks: it loses 1 hit and cannot strike back next turn.','Foretell in Clair Obscur',[('Plant Thought','C','Bolt','A hit that plants the thought.'),('Spread Thought','C','Ward','Every thought comes due a turn sooner, and one spreads to a second foe.')]),
'Song':('Verses that must differ','A Song skill different from your last one adds a verse. Repeating yourself adds nothing (Sing a Verse always adds one).','our own idea',[('Resounding Chorus','U','Bolt','With 2 verses or more, spend them: a hit, and every other foe loses 1.')]),
'Blood':('A debt','You borrow from your own health and must win it back.','our own idea',[('Blood Debt','C','Ward','Pay 8% of your health. Your attacks gain 20 for 3 turns.'),('Collect Debt','C','Strike','A bleeding foe pays back everything you are owed. Any other foe pays half.')]),
'Binding':('Knots (every mark counts)','You do not keep a count. Every different mark on a foe is a knot, whoever put it there.','mark, then detonate, in Dragon Age: Inquisition',[('Fraying Curse','C','Bolt','A hit that curses the foe for the fight and opens its guard for 2 turns.'),('Unravel','U','Bolt','1 extra hit for each different mark, up to 3. The marks end.')]),
'Spirit':('A circle of three guests','They take turns, one each turn: the Aunt blocks part of a blow, the Soldier hits for 1, the Midwife heals 6%.','our own idea',[('Spirit Circle','C','Ward','The guests stay for the fight.'),('Urge Spirits','C','Guard','The guest whose turn it is acts, and so does the next.')]),
'Space':('Saved moments','You put a turn away and take it out later.','saving turns in Bravely Default (from memory, not looked up)',[('Save a Moment','C','Ward','Guard, and save 1 moment, up to 2.'),('Spend a Moment','C','Move','Spend 1 for a second move, with 10 on your attacks for 2 turns.')]),
}
# (affinities, name, kind, text)
JOIN=[
(('Shadow','Wind'),'Blinding Gust','Move','No blow lands this turn, and every foe is blinded for a turn.'),
(('Wind','Growth'),'Scatter Seeds','Bolt','A hit. Every mark on that foe blows onto all the others.'),
(('Storm','Frost'),'Frozen Lightning','Bolt','1 extra hit on a chilled or held foe, and every other chilled or held foe loses 1.'),
(('Water','Storm'),'Electrify Water','Bolt','A hit through the water, and every foe is held for a turn.'),
(('Iron','Flame'),'Molten Blade','Strike','The foe’s guard is gone for the fight, and it burns.'),
(('Stone','Flame'),'Molten Floor','Guard','Whoever swings at you burns for 2 turns.'),
(('Death','Frost'),'Deadly Frost','Bolt','A hit that holds the foe for 2 turns and withers it for 3.'),
(('Life','Water'),'Healing Rain','Ward','Guard, and heal 10%.'),
(('Stone','Growth'),'Wall of Roots','Ward','Whoever swings at you is held, and your defence gains 15 for 2 turns.'),
(('Iron','Binding'),'Chain Two Foes','Strike','The foe beside it loses 1 hit too and falls. The first foe’s guard is gone.'),
(('Beast','Blood'),'Blood Hunt','Strike','1 extra hit on a bleeding foe, and heal 6%.'),
(('Spirit','Beast'),'Ghost Pack','Ward','For 2 turns after this one, the pack takes 1 hit from a foe each turn.'),
(('Light','Mind'),'Cruel Mirror','Bolt','The foe sees what you see: frightened for a turn, confused for 2.'),
(('Life','Light'),'Second Dawn','Ward','Heal 8%, or 25% if you are under 30% health.'),
(('Shadow','Space'),'Shadow Ambush','Strike','Its guard does not help it, and no blow lands on you this turn.'),
(('Binding','Space'),'Pin in Place','Bolt','Held for a turn, and every other mark on the foe lasts 2 turns longer.'),
(('Mind','Song'),'Haunting Tune','Bolt','Confused at once. Two turns later the foe loses 1 hit, and the tune moves to another foe.'),
(('Song','Spirit'),'Spirit Choir','Ward','For 3 turns your attacks gain 15 and you heal 2% a turn.'),
(('Death','Blood'),'Life Harvest','Bolt','If this hit fells the foe, heal 16%.'),
]
# (name, sort, text, prototype key or '')
TAL=[
('Head Start','Plain boost','You start every fight with 1 of your affinity’s own thing: 1 heat, 1 blade, 1 verse.','start'),
('Free Combination','Plain boost','Your first joined skill each fight costs nothing.',''),
('Learn from Misses','In between','A failed attack gives you 1 of your own thing instead of nothing.','badluck'),
('Empty Reserves','In between','While you hold none of it, your attacks and defence gain 5. Spending everything is now a plan.','empty'),
('Repeat Combination','In between','Once a fight, use a joined skill again without waiting.',''),
('Shared Power','Clever','Clean hits from your other affinities fill your own thing too, so a Frost dart can add a blade.','bothhands'),
('Heal Instead','Clever','When you spend it, you may take 8% healing for each instead of the extra hits.','wrongway'),
('Spend Early','Odd','Outside a fight, spend what you would start the next one with, for +10 on one roll.',''),
('Carry Over','Odd','What you still hold when a fight ends waits for you: 1 carries into the next.',''),
]

# Second set (2026-12-23): ten affinities redrawn, Wind settled by the owner, and what leans on them.
from concepts2 import C2,WIND,KEEP,JN,TN
STATE={a:('new idea' if a in C2 else 'settled' if a=='Wind' else 'unchanged') for a in OWN}
OLD={a:v[3:5] for a,v in {**C2,'Wind':WIND}.items()}
for a,v in {**C2,'Wind':WIND}.items(): OWN[a]=(v[0],v[1],v[2],v[5])
JOIN=[(p,n,k,JN.get(n,x)) for p,n,k,x in JOIN]
TAL=[(n,s,TN.get(n,x),k) for n,s,x,k in TAL]
OWN=dict(sorted(OWN.items(),key=lambda kv:['new idea','settled','unchanged'].index(STATE[kv[0]])))
