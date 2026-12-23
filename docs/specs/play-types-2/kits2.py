"""MP2 stage A drafts measured with the engine's own kit bench. Run in the scratch copy made by gen.py:
PYTHONPATH=src python kits2.py <runs> [affinity ...]"""
import sys
sys.path[:0]=['scripts','src']
import pantheon; assert pantheon.__file__.startswith('/tmp/'),pantheon.__file__
import balance_kits as K, balance_sim as bench
from balance_kits import Kit,_first,_heavy,_guard,_hit
from pantheon.engine import effects
from concurrent.futures import ProcessPoolExecutor
def has(sim,c): return _first(sim).conditions.get(c,0)>0
def P(*atk,ward=None,every=False,surge=None,dodge=None,mend=None,up=None,stance=None,rack=None,want=3,plain_ward=False):
    """atk: skills or (condition, skill). ward: for a heavy blow. up: a (skill, kind) kept running."""
    def pol(sim,k,mode):
        f=sim.state.fight; m=[]; hv=mode=='fight' and _heavy(sim); s=sim.state
        flee=lambda x:{'move':'flee','stat':k,'skill':x}
        if stance and effects.stance_of(f) is None: return [_guard(k,stance)]
        if mend and mode!='offense' and s.hp*100<50*s.max_hp: m+=[{'move':'cast','stat':k,'skill':x} for x in mend]
        if mode=='defend' or hv:
            if dodge: m.append(flee(dodge) if next(x.form for x in sim.rules.data.skills if x.id==dodge)=='move' else _guard(k,dodge))
            if ward: m+=[_guard(k,w) for w in (ward if isinstance(ward,tuple) else (ward,))]
            if rack: m.append(_guard(k,rack[0]))
            if mode=='defend': return m
            if plain_ward: m.append({'move':'guard','stat':k})
        if up and mode=='fight' and not any(e.kind==up[1] for e in f.self_effects): m.append(_guard(k,up[0]))
        if surge and not f.extra_move: m.append(flee(surge))
        if rack:
            g,t,c=rack; n=f.counts.get(c,0)
            if n<min(want,_first(sim).hits_left-1): return [*m,(flee if next(x.form for x in sim.rules.data.skills if x.id==g)=='move' else lambda x:_guard(k,x))(g),*[_hit(sim,k,a) for a in atk]]
            m.append(_hit(sim,k,t))
        for a in atk:
            if isinstance(a,tuple):
                if has(sim,a[0]): m.append(_hit(sim,k,a[1]))
            else: m.append(_hit(sim,k,a))
        return m
    return pol
def two(sk,off_side,atk):
    """A two-sided stance: the guarding side for a heavy blow, the other to strike."""
    def pol(sim,k,mode):
        now=effects.stance_of(sim.state.fight); turn=_guard(k,sk)
        if now is None: return [turn]
        if mode=='defend': return [turn] if now.name==off_side else []
        if mode=='fight' and _heavy(sim): return [turn]
        if mode=='offense' and now.name!=off_side: return [turn]
        return [_hit(sim,k,a) for a in atk]
    return pol
T={ # affinity: (today policy+skills, stat, kits)
'shadow':('agility',('pinch_of_night','veil_of_soot'),P('pinch_of_night',ward='veil_of_soot'),[
 ('Backstabber',('pinch_of_night','unseen','one_clean_cut'),P('one_clean_cut','pinch_of_night',dodge='unseen')),
 ('Backstabber, Common',('pinch_of_night','unseen'),P('pinch_of_night',dodge='unseen')),
 ('Terror',('something_behind_you','scared_stiff','lights_going_out'),P(('frightened','scared_stiff'),'lights_going_out','something_behind_you','scared_stiff')),
 ('Terror, Common',('something_behind_you','scared_stiff'),P(('frightened','scared_stiff'),'something_behind_you','scared_stiff')),
 ('Strength-thief',('pinch_of_night','lift_the_nerve'),P('pinch_of_night',ward='lift_the_nerve'))]),
'wind':('agility',('hard_gust',),P('hard_gust'),[
 ('Skirmisher',('hard_gust','in_and_out'),P('hard_gust',surge='in_and_out',dodge='in_and_out')),
 ('Arrow-turner',('hard_gust','lee_side','return_post'),P('hard_gust',dodge='lee_side',ward='return_post')),
 ('Arrow-turner, Common',('hard_gust','lee_side'),P('hard_gust',dodge='lee_side')),
 ('Breath-taker',('winded','stolen_breath'),P(('winded','stolen_breath'),'winded')),
 ('Skydancer',('hard_gust','leave_the_ground','stoop'),P('hard_gust',stance='leave_the_ground',rack=None,plain_ward=True)),
 ('Skydancer, Stoop',('hard_gust','leave_the_ground','stoop'),None)]),
'storm':('agility',('spark_bolt','static_skin'),P('spark_bolt',ward='static_skin'),[
 ('Forklight',('jumping_spark','grounding_strike'),P(('held','grounding_strike'),'jumping_spark','grounding_strike')),
 ('Stormcell',('spark_bolt','static_coat','discharge_all'),P('spark_bolt',surge='static_coat',rack=('static_coat','discharge_all','static'),want=1)),
 ('First Strike',('before_the_thunder','eyeblink'),P('before_the_thunder',surge='eyeblink')),
 ('First Strike, Common',('spark_bolt','before_the_thunder'),P('before_the_thunder'))]),
'stone':('vigor',('rock_fist','granite_hide'),P('rock_fist',ward='granite_hide'),[
 ('Bastion',('rock_fist','dig_in','not_today'),P('rock_fist',ward=('not_today','dig_in'))),
 ('Bastion, Common',('rock_fist','dig_in'),P('rock_fist',ward='dig_in')),
 ('Statue-maker',('heavy_feet','last_expression','rock_fist'),P(('held','last_expression'),'heavy_feet','rock_fist')),]),
'iron':('vigor',('tempered_edge','iron_skin'),P('tempered_edge',ward='iron_skin'),[
 ('Arms-breaker',('shear_the_rivets','finders_keepers'),P(('sundered','finders_keepers'),'shear_the_rivets')),
 ('Arms-breaker, Common',('shear_the_rivets',),P('shear_the_rivets')),
 ('Rack of Arms',('tempered_edge','change_arms'),two('change_arms','Heavy',['tempered_edge'])),
 ('Bladecaller',('tempered_edge','hanging_knife','send_them_all'),P('tempered_edge',rack=('hanging_knife','send_them_all','blade'))),
 ('Lodestone',('drag_by_the_mail','clash_together'),P(('prone','clash_together'),'drag_by_the_mail')),
 ('Lodestone, Common',('drag_by_the_mail',),P('drag_by_the_mail'))]),
'growth':('presence',('thorn_spray','barkskin'),P('thorn_spray',ward='barkskin'),[
 ('Bramblehide',('thorn_spray','bristle','deep_bark'),P('thorn_spray',ward=('bristle','deep_bark'),up=('bristle','retaliate'))),
 ('Bramblehide, Common',('thorn_spray','deep_bark'),P('thorn_spray',ward='deep_bark')),
 ('Spore-farmer',('puffball','dream_cap'),P('dream_cap','puffball')),
 ('Spore-farmer, Common',('puffball',),P('puffball'))]),
'beast':('vigor',('rending_claws','thick_hide'),P('rending_claws',ward='thick_hide'),[
 ('Quarry-hunter',('rending_claws','blood_scent','run_it_down'),P(('bleeding','run_it_down'),'rending_claws',surge='blood_scent')),
 ('Many-shapes',('rending_claws','change_skin'),two('change_skin','Wolf',['rending_claws'])),
 ('Red Mist',('rending_claws','no_leash','taste_of_it'),P('taste_of_it','rending_claws',stance='no_leash')),
 ('Red Mist, Common',('rending_claws','no_leash'),P('rending_claws',stance='no_leash'))]),
'light':('resolve',('glare','bright_ward'),P('glare',ward='bright_ward'),[
 ('Judge',('glare','sentence','harsh_noon'),P(('blinded','sentence'),'harsh_noon','glare')),
 ('Judge, Common',('glare','sentence'),P(('blinded','sentence'),'glare')),
 ('Mirror-smith',('glare','split_beam','bright_shield'),P(('blinded','split_beam'),'glare',ward='bright_shield')),
 ('Mirror-smith, Common',('glare','bright_shield'),P('glare',ward='bright_shield')),
 ('Dawnkeeper',('glare','first_light','noonfall'),P('glare',rack=('first_light','noonfall','dawn')))]),
'life':('resolve',('lifesear','hearthward'),P('lifesear',ward='hearthward'),[
 ('Field Healer',('lifesear','steady_pulse','clean_hands'),P('lifesear',ward='steady_pulse',mend=('clean_hands',))),
 ('Field Healer, Common',('lifesear','steady_pulse'),P('lifesear',ward='steady_pulse')),
 ('Battle-mender',('give_and_take','bright_blow'),P('bright_blow','give_and_take')),
 ('Battle-mender, Common',('give_and_take',),P('give_and_take')),
 ("Won't Stay Down",('lifesear','one_more','back_on_your_feet'),P('lifesear',ward=('back_on_your_feet','one_more'))),
 ("Won't Stay Down, Common",('lifesear','one_more'),P('lifesear',ward='one_more'))]),
'death':('resolve',('grave_chill','grave_shroud'),P('grave_chill',ward='grave_shroud'),[
 ('Reaper',('grave_chill','gleaning','call_time'),P(('withered','call_time'),'grave_chill')),
 ('Reaper, Common',('grave_chill','gleaning'),P(('withered','gleaning'),'grave_chill')),
 ('Witherer',('grey_touch','years_at_once'),P(('withered','years_at_once'),'grey_touch')),
 ('Witherer, Common',('grey_touch',),P('grey_touch'))]),
'mind':('intellect',('dread_word','foreseen_blow'),P('dread_word',ward='foreseen_blow'),[
 ('Puppeteer',('wrong_friend','idle_hands'),P('idle_hands','wrong_friend')),
 ('Puppeteer, Common',('wrong_friend',),P('wrong_friend')),
 ('Illusionist',('dread_word','three_of_me','crowded_room'),P('dread_word',dodge='three_of_me',ward='crowded_room')),
 ('Illusionist, Common',('dread_word','crowded_room'),P('dread_word',ward='crowded_room')),
 ('Nightmare-weaver',('dread_word','plant_a_doubt','wake_screaming'),P('dread_word',rack=('plant_a_doubt','wake_screaming','dread')))]),
'song':('presence',('cracking_note','steady_note'),P('cracking_note',ward='steady_note'),[
 ('Versemaker',('cracking_note','pick_a_verse','bring_it_home'),P('cracking_note',rack=('pick_a_verse','bring_it_home','verse'))),
 ('Lullabist',('cracking_note','hush_now','everybody_down'),P('everybody_down','hush_now','cracking_note')),
 ('Lullabist, Common',('cracking_note','hush_now'),P('hush_now','cracking_note')),
 ('Bellringer',('strike_the_bell','right_note'),P(('shaken','right_note'),'strike_the_bell'))]),
'binding':('intellect',('knotted_spite','debt_ward'),P('knotted_spite',ward='debt_ward'),[
 ('Jinx-layer',('crossed_stars','everything_at_once'),P(('cursed','everything_at_once'),'crossed_stars')),
 ('Jinx-layer, Common',('crossed_stars',),P('crossed_stars')),
 ('Same Rope',('shared_skin','pull_the_knot'),P('shared_skin',ward='pull_the_knot')),
 ('Same Rope, Common',('shared_skin',),P('shared_skin')),
 ('Seal-setter',('knotted_spite','sealed_step','written_ring'),P('knotted_spite',ward=('sealed_step','written_ring'))),
 ('Seal-setter, Common',('knotted_spite','sealed_step'),P('knotted_spite',ward='sealed_step'))]),
'space':('agility',('rend','bent_path'),P('rend',ward='bent_path'),[
 ('Blink-fighter',('rend','half_a_step_out','behind_you'),P('behind_you',dodge='half_a_step_out')),
 ('Blink-fighter, Common',('rend','half_a_step_out'),P('rend',dodge='half_a_step_out')),
 ('Doorkeeper',('rend','bad_door','maze_of_doors'),P('rend',ward=('maze_of_doors','bad_door'))),
 ('Doorkeeper, Common',('rend','bad_door'),P('rend',ward='bad_door'))]),
'blood':('vigor',('blood_lash','thick_blood'),P('blood_lash',ward='thick_blood'),[
 ('Bleeder',('paper_cuts','pull_the_thread'),P(('bleeding','pull_the_thread'),'paper_cuts')),
 ('Bleeder, Common',('paper_cuts',),P('paper_cuts')),
 ('Blood-payer',('bloodletting_cut','pay_up_front'),P('pay_up_front','bloodletting_cut')),
 ('Feaster',('bloodletting_cut','drink_deep','fresh_vigour'),P(('bleeding','drink_deep'),'bloodletting_cut',ward='fresh_vigour')),
 ('Feaster, Common',('bloodletting_cut','drink_deep'),P(('bleeding','drink_deep'),'bloodletting_cut'))]),
'flame':('intellect',('cinder_shot','ember_mantle'),P('cinder_shot',ward='ember_mantle'),[
 ('Slow Burner',('tinderline','last_match'),P(('burning','last_match'),'tinderline')),
 ('Slow Burner, Common',('tinderline',),P('tinderline')),
 ('Furnace',('cinder_shot','bank_the_fire','vent'),P('cinder_shot',rack=('bank_the_fire','vent','heat'))),
 ('Smelter',('glowing_hilt','slagged_plate'),P(('disarmed','slagged_plate'),'glowing_hilt')),
 ('Smelter, Common',('glowing_hilt',),P('glowing_hilt'))]),
}
def stoop(sim,k,mode):
    f=sim.state.fight; n=f.counts.get('height',0)
    if effects.stance_of(f) is None: return [_guard(k,'leave_the_ground')]
    if mode=='defend' : return []
    if mode=='fight' and _heavy(sim) and n<3: return [{'move':'guard','stat':k}]
    return [_hit(sim,k,'stoop' if n and n>=min(3,_first(sim).hits_left-1) else 'hard_gust')]
KITS=[]
for a,(st,sk,pol,ks) in T.items():
    KITS.append(Kit(a.upper()+' today',a,sk,pol,'',stat=st,today=True))
    KITS+=[Kit(a+': '+n,a,s,p or stoop,'',stat=st) for n,s,p in ks]
K.KITS=tuple(KITS)
_rules=None
def one(a):
    global _rules
    if _rules is None: _rules=bench.load_rules()
    i,runs=a; return K.measure(_rules,KITS[i],runs)
if __name__=='__main__':
    runs=int(sys.argv[1]); only=sys.argv[2:]
    idx=[i for i,k in enumerate(KITS) if not only or k.affinity in only]
    with ProcessPoolExecutor(4) as p: rows=dict(zip(idx,p.map(one,[(i,runs) for i in idx])))
    today={KITS[i].affinity:rows[i] for i in idx if KITS[i].today}
    for i in idx:
        r,k=rows[i],KITS[i]; print(f"| {k.name} | {r['offense']:.2f} | {r['defense']:.1f} | {r['control']:.2f} | {r['sustain']:.2f} | "+' | '.join(f'{r[f]:.0%}' for f in K.FIGHTS)+' | '+('baseline' if k.today else '; '.join(K.problems(k,r,today[k.affinity])) or 'yes')+' |',flush=True)
