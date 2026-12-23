"""Drafts for MP2 stage A: writes skill, effect, count, condition and purpose rows into a scratch copy.
Run: python gen.py <scratch repo root>   (never the real repo)"""
import sys,re,yaml
# affinity: [play type, [(id,name,form,rarity,cooldown,fx,[(kind,params)...]) ...]]
C=lambda c,n,**w:('condition',{'condition':c,'exchanges':n,**({'when':w} if w else {})})
SP=lambda c,n:('spread',{'condition':c,'foes':n})
X=lambda n,c=None:('extra_hit',{'hits':n,'when':{'target_has':c} if c else {}})
B=lambda s,a,n:('bonus',{'stat':s,'amount':a,'exchanges':n})
RT=lambda h,n:('retaliate',{'hits':h,'exchanges':n})
SL=lambda n:('slip',{'blows':n})
CH=lambda c,n=1:('charge',{'count':c,'add':n})
RL=lambda c:('release',{'count':c})
DR=lambda p,c=None:('drain',{'percent':p,**({'when':{'target_has':c}} if c else {})})
RG=lambda p,n:('regrow',{'percent':p,'exchanges':n})
IG=('ignore_guard',{}); XM=('extra_move',{}); SU=('sustain',{}); SF=('sure_flee',{}); BP=('blood_price',{'hits':1})
CL=lambda n:('cleanse',{'count':n}); TE=('tether',{'hits':1}); CN=lambda n:('chain',{'foes':n})
ST=lambda *s:('stance',{'sides':list(s)})
S=lambda name,d=0,a=0,**k:{'name':name,'gives':{**({'defence':d} if d else {}),**({'attack':a} if a else {})},**k}
c,u='common','uncommon'
D={
'shadow':[
 ('Backstabber',[('unseen','Unseen','move',c,3,'Vanish: for 1 turn no blow lands on you, and your next attack gets +20',[SL(1),B('attack',20,1)]),
  ('one_clean_cut','One Clean Cut','strike',u,2,"Hit, and +1 hit",[X(1)])]),
 ('Terror',[('something_behind_you','Something Behind You','bolt',c,2,'Hit; the foe is too frightened to strike, 2 turns',[C('frightened',2)]),
  ('scared_stiff','Scared Stiff','strike',c,0,'Hit; +1 hit on a frightened foe',[X(1,'frightened')]),
  ('lights_going_out','Lights Going Out','bolt',u,3,'Hit; every foe is too frightened to strike, 2 turns',[C('frightened',2),SP('frightened',3)])]),
 ('Strength-thief',[('lift_the_nerve','Lift the Nerve','ward',c,0,"Guard; whoever strikes you hits weaker, 2 turns, and you get +10 attack, 2 turns",[C('dismayed',2),B('attack',10,2)])]),
 ('Faceless',[('borrow_a_face','Borrow a Face','shape',c,0,'Outside fights: look like someone you have seen',[]),
  ('door_in_the_dark','Door in the Dark','shape',c,0,'Outside fights: put your head through one shadow and look out of another',[])])],
'wind':[
 ('Skirmisher',[('in_and_out','In and Out','move',c,3,'For 1 turn no blow lands on you, and you take a second move',[SL(1),XM])]),
 ('Arrow-turner',[('lee_side','Lee Side','ward',c,3,'Guard; for 1 turn no blow lands on you, and your next attack gets +10',[SL(1),B('attack',10,1)]),
  ('return_post','Return Post','ward',u,2,'Guard; for 2 turns whoever strikes you takes 1 hit back; whoever strikes you this turn is thrown down, 2 turns',[RT(1,2),C('prone',2)])]),
 ('Breath-taker',[('winded','Winded','bolt',c,0,'Hit; the foe is winded and strikes weaker, 3 turns',[C('winded',3)]),
  ('stolen_breath','Stolen Breath','strike',u,0,"Hit; +1 hit on a winded foe",[X(1,'winded')])]),
 ('Skydancer',[('leave_the_ground','Leave the Ground','ward',c,0,'Guard, and take to the air: +15 defence, −5 attack, a sure escape, and height each turn (up to 3) for Stoop',[ST(S('Aloft',15,-5,gain='height',sure_flee=True))]),
  ('stoop','Stoop','strike',c,0,'Drop on a foe: hit, +1 hit for each height you need',[RL('height')])]),
 ('Whisper-runner',[('word_on_the_wind','Word on the Wind','sense',c,0,'Outside fights: ask the wind what was said here today',[])])],
'storm':[
 ('Forklight',[('jumping_spark','Jumping Spark','bolt',c,2,'Hit; the foe and 1 more are held by the shock, 2 turns',[C('held',2),SP('held',1)]),
  ('grounding_strike','Grounding Strike','strike',c,0,'Hit; +1 hit on a held foe',[X(1,'held')])]),
 ('Stormcell',[('static_coat','Static Coat','move',c,2,'Gain 1 charge (up to 3) for Discharge All, and take a second move',[CH('static'),XM]),
  ('discharge_all','Discharge All','bolt',c,0,'Hit, +1 hit for each charge you need',[RL('static')])]),
 ('First Strike',[('eyeblink','Eyeblink','move',u,3,'Take a second move; attacks get +20 this turn and next',[XM,B('attack',20,1)]),
  ('before_the_thunder','Before the Thunder','bolt',c,0,'Hit through any guard',[IG])]),
 ('Weatherhand',[('turn_the_weather','Turn the Weather','shape',c,0,'Outside fights: turn aside one kind of weather until you rest',[])])],
'stone':[
 ('Bastion',[('dig_in','Dig In','guard',c,0,'Guard; +15 defence, 2 turns',[B('defence',15,2)]),
  ('not_today','Not Today','ward',u,3,'Guard; +10 defence, 3 turns, and once a fight a blow that would Down you leaves 1 HP',[SU,B('defence',10,3)])]),
 ('Statue-maker',[('heavy_feet','Heavy Feet','strike',c,2,"Hit; the foe's feet turn to stone: held, 2 turns",[C('held',2)]),
  ('last_expression','Last Expression','strike',u,0,'Hit; +2 hits on a held foe',[X(2,'held')])]),
 ('Delver',[('open_the_seam','Open the Seam','shape',c,0,'Outside fights: part a stone wall a finger wide and look through',[])])],
'iron':[
 ('Arms-breaker',[('shear_the_rivets','Shear the Rivets','strike',c,0,"Hit; its guard does nothing, 3 turns",[C('sundered',3)]),
  ('finders_keepers','Finders Keepers','strike',u,0,'Hit; +1 hit on a foe whose guard you broke, with what fell off it',[X(1,'sundered')])]),
 ('Rack of Arms',[('change_arms','Change Arms','guard',c,0,'Guard, and change your weapon: Long is +20 defence; Heavy is +20 attack, no guarding',[ST(S('Long',20,0),S('Heavy',0,20,bars=['guard']))])]),
 ('Bladecaller',[('hanging_knife','Hanging Knife','ward',c,0,'Guard, and hang a blade in the air (up to 3) for Send Them All',[CH('blade')]),
  ('send_them_all','Send Them All','bolt',u,0,'Hit, +1 hit for each blade you need; the foe bleeds, 1 turn',[RL('blade'),C('bleeding',1)])]),
 ('Lodestone',[('drag_by_the_mail','Drag by the Mail','bolt',c,0,'Hit; the foe is dragged down and its blows are halved, 2 turns',[C('prone',2)]),
  ('clash_together','Clash Together','bolt',u,0,'Hit; the foe falls, 2 turns; jumps to 2 more foes that already suffer something',[CN(2),C('prone',2)])]),
 ('Field Smith',[('true_ring','True Ring','sense',c,0,'Outside fights: strike metal and hear who carried it last',[])])],
'growth':[
 ('Bramblehide',[('bristle','Bristle','ward',u,2,'Guard; whoever strikes you takes 2 hits back, 2 turns',[RT(2,2)]),
  ('deep_bark','Deep Bark','guard',c,0,'Guard; +10 defence and heal a little each turn, 3 turns',[B('defence',10,3),RG(2,3)])]),
 ('Spore-farmer',[('puffball','Puffball','bolt',c,0,'Hit; the foe and 1 more are poisoned, 3 turns',[C('poisoned',3),SP('poisoned',1)]),
  ('dream_cap','Dream Cap','bolt',u,2,'Hit; every foe is confused and may lose its blow, 3 turns',[C('confused',3),SP('confused',3)])]),
 ('Green-tongue',[('ask_the_oldest_tree','Ask the Oldest Tree','sense',c,0,'Outside fights: ask an old tree what has passed this way',[]),
  ('set_a_table','Set a Table','shape',c,0,'Outside fights: grow enough that hunger cannot hurt you until you rest',[])])],
'beast':[
 ('Quarry-hunter',[('blood_scent','Blood Scent','move',c,3,'Take a second move; attacks get +10 this turn and next',[XM,B('attack',10,1)]),
  ('run_it_down','Run It Down','strike',c,0,'Hit; +1 hit on a bleeding foe, such as after Rending Claws',[X(1,'bleeding')])]),
 ('Many-shapes',[('change_skin','Change Skin','ward',c,0,'Guard, and change shape: the Boar is +20 defence; the Wolf is +15 attack, +5 defence and a sure escape. No other skill that costs mana',[ST(S('Boar',20,0,bars=['mana']),S('Wolf',5,15,bars=['mana'],sure_flee=True))])]),
 ('Red Mist',[('no_leash','No Leash','ward',c,0,'Guard, and let go: +20 attack, no guarding',[ST(S('Rage',0,20,bars=['guard']))]),
  ('taste_of_it','Taste of It','strike',u,0,'Paid in HP: hit, +1 hit, and the foe bleeds, 1 turn',[BP,C('bleeding',1)])]),
 ('Beast-speaker',[('errand_crow','Errand Crow','sense',c,0,'Outside fights: send a bird ahead to look',[]),
  ('low_voices','Low Voices','sense',c,0,'Outside fights: ask an animal what it saw',[])])],
'light':[
 ('Judge',[('harsh_noon','Harsh Noon','bolt',u,2,'Hit; every foe is blinded, 2 turns',[C('blinded',2),SP('blinded',3)]),
  ('sentence','Sentence','strike',c,0,'Hit; +1 hit on a blinded foe',[X(1,'blinded')])]),
 ('Mirror-smith',[('split_beam','Split Beam','bolt',u,0,'Hit; the foe is blinded, 2 turns; jumps to 2 more foes that already suffer something',[CN(2),C('blinded',2)]),
  ('bright_shield','Bright Shield','ward',c,2,'Guard; whoever strikes you takes 1 hit back, and is blinded, 2 turns',[RT(1,1),C('blinded',2)])]),
 ('Dawnkeeper',[('first_light','First Light','ward',c,0,'Guard, and gather a measure of light (up to 3) for Noonfall',[CH('dawn')]),
  ('noonfall','Noonfall','bolt',u,0,'Hit, +1 hit for each light you need; the foe is blinded, 2 turns',[RL('dawn'),C('blinded',2)])]),
 ('Truth-seer',[('plain_speech','Plain Speech','sense',c,0,'Outside fights: one person speaks plainly to you for a minute',[])])],
'life':[
 ('Field Healer',[('steady_pulse','Steady Pulse','ward',c,2,'Guard, and heal each turn, 4 turns',[RG(5,4)]),
  ('clean_hands','Clean Hands','mend',u,2,'A strong heal that ends 2 backlash costs, and +20 defence, 1 turn',[B('defence',20,1),CL(2)])]),
 ('Battle-mender',[('give_and_take','Give and Take','strike',c,0,'Hit; heal a little for each hit you deal',[DR(4)]),
  ('bright_blow','Bright Blow','bolt',u,0,'Hit; heal more for each hit you deal; through any guard',[DR(6),IG])]),
 ("Won't Stay Down",[('one_more','One More','guard',c,3,'Guard; once a fight a blow that would Down you leaves 1 HP',[SU]),
  ('back_on_your_feet','Back on Your Feet','ward',u,3,'Guard, and heal well each turn, 3 turns',[RG(6,3)])]),
 ('Physician',[('name_the_sickness','Name the Sickness','sense',c,0,'Outside fights: read what ails someone, and what would cure it',[]),
  ('strong_stomach','Strong Stomach','shape',c,0,'Outside fights: one sickness or poison cannot hurt you until you rest',[])])],
'death':[
 ('Reaper',[('gleaning','Gleaning','strike',c,0,'Hit; heal for each hit you deal to a withered foe, such as after Witherhand Blow',[DR(5,'withered')]),
  ('call_time','Call Time','strike',u,0,'Hit; +1 hit on a withered foe, and heal a little for each hit',[X(1,'withered'),DR(3)])]),
 ('Witherer',[('grey_touch','Grey Touch','bolt',c,0,'Hit; the foe and 1 more wither, 4 turns',[C('withered',4),SP('withered',1)]),
  ('years_at_once','Years at Once','bolt',u,2,'Hit; +2 hits on a withered foe',[X(2,'withered')])]),
 ('Gravespeaker',[('three_questions','Three Questions','sense',c,0,'Outside fights: sit with the dead and ask',[]),
  ('still_watch','Still Watch','sense',c,0,'Outside fights: look through dead eyes at a place ahead',[])])],
'mind':[
 ('Puppeteer',[('wrong_friend','Wrong Friend','bolt',c,0,'Hit; the foe is confused and may lose its blow, 2 turns',[C('confused',2)]),
  ('idle_hands','Idle Hands','bolt',u,2,'Hit; every foe drops its weapon and its blows are halved, 3 turns',[C('disarmed',3),SP('disarmed',3)])]),
 ('Illusionist',[('three_of_me','Three of Me','ward',u,3,'Guard; for 2 turns every blow hits a false you',[SL(2)]),
  ('crowded_room','Crowded Room','ward',c,0,'Guard; whoever strikes you is confused and may lose its next blow, 2 turns',[C('confused',2)])]),
 ('Nightmare-weaver',[('plant_a_doubt','Plant a Doubt','ward',c,0,'Guard, and feed its fear (up to 3 dread) for Wake Screaming',[CH('dread')]),
  ('wake_screaming','Wake Screaming','bolt',c,0,'Hit, +1 hit for each dread you need',[RL('dread')])]),
 ('Dreamwalker',[('surface_thoughts','Surface Thoughts','sense',c,0,'Outside fights: hear what someone is trying not to say',[])])],
'song':[
 ('Versemaker',[('pick_a_verse','Pick a Verse','ward',c,0,'Guard, and sing a verse (up to 3) for Bring It Home; your next attack gets +10',[CH('verse'),B('attack',10,1)]),
  ('bring_it_home','Bring It Home','bolt',c,0,'The chorus: hit, +1 hit for each verse you need',[RL('verse')])]),
 ('Lullabist',[('hush_now','Hush Now','bolt',c,2,'Hit; the foe sleeps until it is hit, 3 turns',[C('lulled',3)]),
  ('everybody_down','Everybody Down','bolt',u,3,'Hit; every foe sleeps until it is hit, 3 turns',[C('lulled',3),SP('lulled',3)])]),
 ('Bellringer',[('strike_the_bell','Strike the Bell','strike',c,0,'Hit; the foe is shaken and its guard does nothing, 3 turns',[C('shaken',3)]),
  ('right_note','Right Note','bolt',c,0,'Hit; +1 hit on a shaken foe',[X(1,'shaken')])]),
 ('Crowd-mover',[('everyone_listen','Everyone Listen','shape',c,0,'Outside fights: hold a crowd so nobody looks where you do not want them to',[]),
  ('catchy_tune','Catchy Tune','sense',c,0,'Outside fights: loose a tune, and hear the gossip it brings back',[])])],
'binding':[
 ('Jinx-layer',[('crossed_stars','Crossed Stars','bolt',c,0,'Hit; the foe and 1 more are cursed for the fight',[C('cursed','fight'),SP('cursed',1)]),
  ('everything_at_once','Everything at Once','bolt',u,2,'Hit; +2 hits on a cursed foe',[X(2,'cursed')])]),
 ('Same Rope',[('shared_skin','Shared Skin','strike',c,0,'Hit, and tie it to you: when you are hurt it loses 1 hit',[TE]),
  ('pull_the_knot','Pull the Knot','guard',u,2,'Guard; whoever strikes you takes 1 hit back and is pulled down, 2 turns',[RT(1,2),C('prone',2)])]),
 ('Seal-setter',[('sealed_step','Sealed Step','wall',c,3,'Guard; whoever strikes you steps on a seal and is held, 2 turns',[C('held',2)]),
  ('written_ring','Written Ring','wall',u,3,'Guard; +15 defence for 3 turns, and whoever strikes you is cursed',[B('defence',15,3),C('cursed','fight')])]),
 ('Deal-maker',[('fair_terms','Fair Terms','sense',c,0,'Outside fights: ask one question at a price both sides must honour',[])])],
'space':[
 ('Blink-fighter',[('half_a_step_out','Half a Step Out','move',c,3,'For 1 turn no blow lands on you, and whoever tried is confused, 2 turns',[SL(1),C('confused',2)]),
  ('behind_you','Behind You','strike',u,0,'Hit, and knock the foe flat: its blows are halved, 2 turns',[C('prone',2)])]),
 ('Doorkeeper',[('bad_door','Bad Door','ward',c,0,'Guard; this turn, whoever strikes you takes 1 hit back',[RT(1,1)]),
  ('maze_of_doors','Maze of Doors','wall',u,3,'Guard; whoever comes at you is lost in the doors: held, 3 turns',[C('held',3)])]),
 ('Wayfarer',[('familiar_door','Familiar Door','shape',c,0,'Outside fights: open a door a finger wide on the place ahead',[]),
  ('deep_pocket','Deep Pocket','shape',c,0,'Outside fights: hide a thing where no search will find it',[])])],
'blood':[
 ('Bleeder',[('paper_cuts','Paper Cuts','bolt',c,0,'Hit; the foe and 1 more bleed, 2 turns',[C('bleeding',2),SP('bleeding',1)]),
  ('pull_the_thread','Pull the Thread','strike',u,2,'Hit; +2 hits on a bleeding foe',[X(2,'bleeding')])]),
 ('Blood-payer',[('pay_up_front','Pay Up Front','strike',c,2,'Paid in HP: hit, +2 hits',[('blood_price',{'hits':2})])]),
 ('Feaster',[('drink_deep','Drink Deep','strike',c,0,'Hit; heal for each hit you deal to a bleeding foe',[DR(6,'bleeding')]),
  ('fresh_vigour','Fresh Vigour','ward',u,3,'Guard; whoever strikes you bleeds, 1 turn, and you heal each turn, 3 turns',[C('bleeding',1),RG(4,3)])]),
 ('Kin-tracker',[('follow_the_drop','Follow the Drop','sense',c,0,'Outside fights: see where the one who bled this went',[])])],
'flame':[
 ('Slow Burner',[('tinderline','Tinderline','bolt',c,0,'Hit; the foe and 1 more burn, 2 turns',[C('burning',2),SP('burning',1)]),
  ('last_match','Last Match','bolt',u,2,'Hit; +2 hits on a burning foe',[X(2,'burning')])]),
 ('Furnace',[('bank_the_fire','Bank the Fire','ward',c,0,'Guard, and bank 2 heat (up to 3) for Vent; whoever strikes you burns, 1 turn',[CH('heat',2),C('burning',1)]),
  ('vent','Vent','bolt',c,0,'Hit, +1 hit for each heat you need; the foe burns, 1 turn',[RL('heat'),C('burning',1)])]),
 ('Smelter',[('glowing_hilt','Glowing Hilt','bolt',c,0,'Hit; the foe drops its weapon and its blows are halved, 2 turns',[C('disarmed',2)]),
  ('slagged_plate','Slagged Plate','strike',u,0,'Hit; its guard does nothing for the fight, and it burns, 1 turn',[C('sundered','fight'),C('burning',1)])]),
 ('Hearth-reader',[('what_the_ashes_saw','What the Ashes Saw','sense',c,0,'Outside fights: watch the last hour around a dead fire',[])])],
}
COUNTS={'height':('Height','height','climbs higher'),'static':('Charge','charge',None),'blade':('Blades','blade',None),'dawn':('Light','light',None),'dread':('Dread','dread',None),'verse':('Verses','verse',None),'heat':('Heat','heat',None)}
USES={'speak':['word_on_the_wind','true_ring','ask_the_oldest_tree','low_voices','plain_speech','name_the_sickness','three_questions','surface_thoughts','catchy_tune','fair_terms','what_the_ashes_saw'],
 'scout':['door_in_the_dark','open_the_seam','errand_crow','still_watch','familiar_door','follow_the_drop'],
 'endure':['turn_the_weather','set_a_table','strong_stomach']}
PASS=['borrow_a_face','everyone_listen','deep_pocket']  # purpose `pass`; each slice adds its own
def rows():
    sk,ef=[],[]
    for a,types in D.items():
        for t,ss in types:
            for (i,n,f,r,cd,fx,es) in ss:
                e=[]
                for k,(kind,p) in enumerate(es):
                    eid=f'own_{i}'+('' if k==0 else f'_{k+1}'); e.append(eid)
                    ef.append({'id':eid,'affinity':a,'name':n,'kind':kind,'params':p})
                row={'id':i,'name':n,'affinity':a,'form':f,'rarity':r,'pool':'stamina' if f in('strike','guard') else 'mana','cost':5 if r==c else 8}
                if cd: row['cooldown']=cd
                row.update({'fx':fx,'classes':[]}); 
                if e: row['effects']=e
                sk.append(row)
    return sk,ef
if __name__=='__main__':
    import json
    root=sys.argv[1]; assert root.startswith('/tmp/')
    sk,ef=rows(); p=root+'/world/data/'
    names={x['name'].lower() for f in('skills','talents','items') for x in yaml.safe_load(open(p+f+'.yaml')) if isinstance(x,dict) and 'name' in x}; ids={x['id'] for x in yaml.safe_load(open(p+'skills.yaml'))}
    print('clash',[s['name'] for s in sk if s['name'].lower() in names or s['id'] in ids])
    j=lambda d:'- '+json.dumps(d,ensure_ascii=False)+'\n'
    open(p+'skills.yaml','a').write('\n'+''.join(map(j,sk))); open(p+'effects.yaml','a').write('\n'+''.join(map(j,ef)))
    open(p+'conditions.yaml','a').write('\n- {id: winded, name: winded, effect: weakened, blow_cut: 10, check_bonus: 10}\n')
    open(p+'counts.yaml','a').write('\n'+''.join(f'{k}: '+json.dumps({'name':v[0],'one':v[1],'max':3,**({'gains':v[2]} if v[2] else {}),**({} if k=='height' else {'start':1})})+'\n' for k,v in COUNTS.items()))
    t=open(p+'purposes.yaml').read()
    for k,v in USES.items(): t,n=re.subn(rf'(id: {k}, .*?skills: \[[^\]]*)\]',lambda m:m[1]+', '+', '.join(v)+']',t); assert n==1
    open(p+'purposes.yaml','w').write(t)
    print(len(sk),'skills',sum(s['rarity']==c for s in sk),'common', {a:sum(len(x[1]) for x in v) for a,v in D.items()}, sum(len(v) for v in D.values()),'types')
