import re,yaml,glob
M={'Flashover':'Heat Burst','Break It on Them':'Icicle Guard','Drink the Flood':'Drain the Pool','Hop the Spark':'Lightning Step','Bring the Sky Down':'Crashing Winds','Bedrock':'Hold Firm','A Long Time Coming':'Waiting Strike','Call Them Home':'Recall Blades','Put Down Roots':'Grow Rings','Full Bloom':'Harvest Rings','Worry at It':'Build Frenzy','Pull It Down':'Release Frenzy','Weigh Them':'Mark Guilt','The Verdict':'Punish Guilt','Quiet Feet':'Quiet Step','Out of Nowhere':'Silent Strike','Keep the Beat':'Steady Heartbeat','Strong Heart':'Surging Heartbeat','Last Gasp':'Dying Breath','On Borrowed Air':'Inhale','A Small Thought':'Plant Thought','Let It Grow':'Spread Thought','Round the Room':'Resounding Chorus','Red Loan':'Blood Debt','Collect':'Collect Debt','Loose End':'Fraying Curse','Pull Every Thread':'Unravel','Open the Circle':'Spirit Circle','Ask Again':'Urge Spirits','Fold the Moment':'Save a Moment','Spend the Moment':'Spend a Moment',
'Lights Blown Out':'Blinding Gust','Seeds on the Wind':'Scatter Seeds','Cold Snap':'Frozen Lightning','Standing in It':'Electrify Water','Fresh from the Forge':'Molten Blade','Hard Ground':'Deadly Frost','Rain on the Wounded':'Healing Rain','Roots Through the Rock':'Wall of Roots','Chained Together':'Chain Two Foes','Smell It on Them':'Blood Hunt','The Pack That Was':'Ghost Pack','Look at Yourself':'Cruel Mirror','A Second Morning':'Second Dawn','Out of Its Own Shadow':'Shadow Ambush','Tied to This Spot':'Pin in Place','Stuck in Its Head':'Haunting Tune','Choir of the Dead':'Spirit Choir','What Was Owed':'Life Harvest',
'Already Warm':'Head Start','Better Together':'Free Combination','Every Miss Counts':'Learn from Misses','Nothing in My Hands':'Empty Reserves','Second Helping':'Repeat Combination','Both Hands Learn':'Shared Power','Spend It on Me':'Heal Instead','Out the Door':'Spend Early','Left on the Floor':'Carry Over'}
names={}
for f in glob.glob('/home/claude/Pantheon/world/data/*.yaml'):
    for n in re.findall(r"\bname: ['\"]?([^,}'\"\n]+)",open(f).read()): names.setdefault(n.strip().lower(),f.split('/')[-1])
key=lambda s:frozenset(w.rstrip('s') for w in s.lower().split() if w not in('a','the','of','in'))
K={key(n):(n,f) for n,f in names.items()}
new=list(M.values())+['Molten Floor','Exhale']
for n in new:
    if key(n) in K: print('CLASH',n,K[key(n)])
assert len(set(map(key,new)))==len(new)
t=open('design.py').read()
for a,b in M.items():
    assert t.count(f"('{a}'")+t.count(f",'{a}'")>=1 or f"'{b}'" in t,a
    t=t.replace(f"'{a}'",f"'{b}'")
open('design.py','w').write(t)
