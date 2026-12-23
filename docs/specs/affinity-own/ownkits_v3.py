"""PROTOTYPE kits for the affinities' own things and finishers. PYTHONPATH=src python ownkits.py <runs> own|pair [filter ...]"""
import sys
sys.path[:0]=['scripts','src','docs/specs/play-types-2']
import balance_kits as K; ORIG=K.KITS
import kits2 as B, balance_sim as bench
from balance_kits import Kit,_first,_heavy,_guard,_hit
from pantheon.engine import own, effects
from concurrent.futures import ProcessPoolExecutor
F=lambda s:s.state.fight
C=lambda s,k:F(s).counts.get(k,0)
has=lambda c:(lambda s:_first(s).conditions.get(c,0)>0)
need=lambda s:_first(s).hits_left
def flee(k,x): return {'move':'flee','stat':k,'skill':x}
def R(*rules,ward=(),heavy=()):
    """rules: skill or (test, skill), best first. ward: heavy blow answers (test, skill)|skill. Moves by form."""
    def mv(sim,k,x):
        if x=='plain': h=_hit(sim,k,'glare'); h.pop('skill'); return h
        if x=='guard': return {'move':'guard','stat':k}
        fo=next(s.form for s in sim.rules.data.skills if s.id==x)
        return flee(k,x) if fo=='move' else _guard(k,x) if fo in('ward','guard') else _hit(sim,k,x)
    def pol(sim,k,mode):
        out=[]; forms={s.id:s.form for s in sim.rules.data.skills}
        ok=lambda r:(r[0](sim),r[1]) if isinstance(r,tuple) else (True,r)
        if mode=='defend' or (mode=='fight' and _heavy(sim)):
            for r in ward:
                y,x=ok(r)
                if y: out.append(mv(sim,k,x))
            if mode=='defend': return out
        for r in rules:
            y,x=ok(r)
            if y: out.append(mv(sim,k,x))
        return [*out,{'move':'guard','stat':k}]
    pol.r,pol.w=rules,ward
    return pol
more=lambda c,n=1:(lambda s:C(s,c)>=n)
less=lambda c,n:(lambda s:C(s,c)<n)
fin=lambda c,base=1:(lambda s:C(s,c)>=1 and C(s,c)+base>=need(s))   # enough to finish it
hurt=lambda p:(lambda s:s.state.hp*100<p*s.state.max_hp)
crowd=lambda s:len(F(s).standing)>1
A=lambda *t:(lambda s:all(x(s) for x in t))
N=lambda t:(lambda s:not t(s))
OWNK=[
('flame','Heat','intellect',('cinder_shot','ember_mantle','flashover'),R((A(more('heat',2),lambda s:need(s)>1 or crowd(s)),'flashover'),'cinder_shot',ward=('ember_mantle',))),
('frost','Icicles','intellect',('rime_dart','grow_a_fang','all_teeth','break_it'),R((A(fin('icicle')),'all_teeth'),'rime_dart',(less('icicle',1),'grow_a_fang'),ward=((more('icicle'),'break_it'),'grow_a_fang'))),
('storm','Charge','agility',('spark_bolt','static_skin','hop_spark'),R((A(more('static',1),lambda s:not F(s).extra_move and C(s,'static')<3),'hop_spark'),'spark_bolt',ward=((more('static'),'hop_spark'),'static_skin'))),
('tide','Gathered water','intellect',('water_lash','drink_flood','floodmark'),R((A(fin('tide')),'floodmark'),(A(more('tide',2),hurt(60)),'drink_flood'),'water_lash',ward=((more('tide',1),'drink_flood'),))),
('wind','Height','agility',('hard_gust','leave_the_ground','stoop','sky_down'),R((lambda s:effects.stance_of(F(s)) is None,'leave_the_ground'),(A(fin('height')),'stoop'),(A(more('height'),lambda s:not has('prone')(s)),'sky_down'),'hard_gust',ward=('guard',))),
('stone','Rooted','vigor',('rock_fist','bedrock','long_coming'),R((more('_guards'),'long_coming'),'rock_fist','long_coming',ward=('bedrock',))),
('iron','Blades','vigor',('tempered_edge','hanging_knife','send_them_all','call_home'),R((more('_thrown'),'call_home'),(fin('blade'),'send_them_all'),(A(less('blade',1),lambda s:need(s)>1),'hanging_knife'),'tempered_edge','call_home',ward=('hanging_knife',))),
('growth','Rings','presence',('thorn_spray','put_roots','full_bloom'),R((N(more('_roots')),'put_roots'),(lambda s:C(s,'ring')>=2 and 1+C(s,'ring')//2>=need(s),'full_bloom'),'thorn_spray',ward=((N(more('_roots')),'put_roots'),(more('ring',2),'full_bloom')))),
('beast','Frenzy','vigor',('rending_claws','worry_at','pull_down'),R((A(more('frenzy',2),lambda s:need(s)>1),'pull_down'),'worry_at','rending_claws')),
('light','Guilt','resolve',('glare','weigh_them','verdict'),R((lambda s:C(s,'_named:'+_first(s).id) and 1+C(s,'guilt')>=need(s),'verdict'),(A(lambda s:not any(C(s,'_named:'+x.id) for x in F(s).standing),lambda s:need(s)>1),'weigh_them'),'glare','verdict',ward=('weigh_them',))),
('shadow','Quiet','agility',('pinch_of_night','quiet_feet','out_nowhere'),R((lambda s:C(s,'quiet')+1>=need(s),'out_nowhere'),'pinch_of_night','out_nowhere',ward=('quiet_feet',))),
('life','Heartbeat','resolve',('lifesear','keep_beat','strong_heart'),R((A(fin('beat')),'strong_heart'),(lambda s:C(s,'_beatlast')==1 and C(s,'beat')<2,'keep_beat'),'lifesear','strong_heart',ward=('keep_beat',))),
('death','Last breaths','resolve',('last_gasp','borrowed_air','exhale'),R((A(more('breath',2),hurt(60)),'borrowed_air'),(A(fin('breath')),'exhale'),'last_gasp','exhale',ward=((more('breath',2),'borrowed_air'),))),
('mind','A thought','intellect',('dread_word','small_thought','let_grow'),R((lambda s:not C(s,'_th:'+_first(s).id) and need(s)>1,'small_thought'),(lambda s:crowd(s) and not all(C(s,'_th:'+x.id) for x in F(s).standing),'let_grow'),'dread_word','small_thought',ward=('let_grow',))),
('song','Verses','presence',('cracking_note','steady_note','bring_it_home','round_room'),R((A(more('verse',2),crowd),'round_room'),(fin('verse'),'bring_it_home'),'cracking_note','bring_it_home',ward=('steady_note',))),
('blood','Debt','vigor',('paper_cuts','red_loan','collect'),R((lambda s:C(s,'_owed') and has('bleeding')(s),'collect'),(A(N(more('_owed')),lambda s:not hurt(40)(s) and need(s)>1),'red_loan'),'paper_cuts','collect')),
('binding','Knots','intellect',('loose_end','pull_thread','debt_ward'),R((lambda s:1+min(3,sum(v>0 for v in _first(s).conditions.values()))>=need(s)>1,'pull_thread'),'loose_end','pull_thread',ward=('debt_ward',))),
('spirit','The circle','resolve',('y_ghost_touch','open_circle','ask_again'),R((N(more('_guest')),'open_circle'),'y_ghost_touch',ward=((A(more('_guest'),hurt(80)),'ask_again'),))),
('space','Saved moments','agility',('rend','fold_moment','spend_moment'),R((A(more('fold'),lambda s:not F(s).extra_move),'spend_moment'),'rend',ward=('fold_moment',))),
]

V1={k[0]:k for k in OWNK}
wait=lambda x:(lambda s:True)
cd=lambda s:(_first(s).conditions.get('held',0)>0)
tied=lambda s:C(s,'_t:'+_first(s).id)>0
hid=more('hidden')
OWNK=[
('flame','Wildfire','intellect',('cinder_shot','ember_mantle','heat_burst2'),R((A(more('fire',2),lambda s:need(s)==2 or hurt(25)(s)),'heat_burst2'),'cinder_shot',ward=())),
('frost','Deep cold','intellect',('rime_dart','deep_chill','cold_wave'),R((lambda s:C(s,'_ice:'+_first(s).id) and cd(s),'rime_dart'),(crowd,'cold_wave'),'deep_chill','rime_dart',ward=('guard',))),
('tide','The tide','intellect',('water_lash','undertow','floodmark'),R((lambda s:1+C(s,'wtr')>=need(s)>1,'floodmark'),(lambda s:C(s,'wtr')==0 and hurt(70)(s),'undertow'),'water_lash',ward=((less('wtr',2),'undertow'),))),
('wind','Momentum','agility',('hard_gust','sky_down2'),R((A(more('mom',2),lambda s:need(s)>1),'sky_down2'),'hard_gust')),
('iron','Forging','vigor',('tempered_edge','forge_blade','forge_armour'),R((more('metal',2),'forge_blade'),'tempered_edge',ward=('forge_armour',))),
('growth','A seed','presence',('thorn_spray','plant_seed','harvest2'),R((N(more('seed')),'plant_seed'),(lambda s:C(s,'seed')>=2 and 1+C(s,'seed')//2>=need(s),'harvest2'),'thorn_spray',ward=((more('seed',4),'harvest2'),))),
('light','Seen truly','resolve',('glare','read_blow','reveal_weak'),R((crowd,'reveal_weak'),'glare','reveal_weak',ward=('read_blow',))),
('shadow','Hidden','agility',('pinch_of_night','slip_away','unseen_strike'),R((hid,'unseen_strike'),(lambda s:need(s)>1,'slip_away'),'pinch_of_night',ward=('slip_away',))),
('spirit','Wishes','resolve',('y_ghost_touch','call_spirits','all_spirits'),R((N(more('_ask')),'call_spirits'),'y_ghost_touch',ward=(('all_spirits'),))),
('space','Portals','agility',('rend','open_portal','step_through'),R((A(more('portal'),lambda s:need(s)>1),'step_through'),(less('portal',1),'open_portal'),'rend',ward=('open_portal',))),
('binding','Knot','intellect',('crossed_stars','tie_two','tighten','snap_knot'),R((lambda s:C(s,'knot')>=1 and tied(s) and 1+C(s,'knot')>=need(s),'snap_knot'),(A(N(tied),crowd),'tie_two'),(A(N(tied),lambda s:need(s)>1),'tighten'),(lambda s:tied(s) and C(s,'knot')>=3,'snap_knot'),'crossed_stars','tie_two',ward=('tighten',))),
]

CH={k[0] for k in OWNK}
OWNK=OWNK+[k for a,k in V1.items() if a not in CH]
if any(a in sys.argv for a in ('tal','join')): OWNK=OWNK+[V1['iron']]
fl=lambda k:(lambda s:C(s,k+_first(s).id)>0)
PATH2=[
('flame','Embers','intellect',('cinder_shot','ember_mantle','scatter_embers','wake_embers'),R((lambda s:fl('_e:')(s) and 1+C(s,'_e:'+_first(s).id)>=need(s),'wake_embers'),(crowd,'scatter_embers'),'cinder_shot','scatter_embers',ward=('ember_mantle',))),
('frost','Kept on ice','intellect',('rime_dart','frost_ward','preserve','thaw'),R((lambda s:1+sum(v>0 for v in _first(s).conditions.values())>=need(s)>1,'thaw'),'rime_dart','thaw',ward=('preserve','guard'))),
('storm','Thunder','agility',('spark_bolt','static_skin','call_thunder','roll_thunder'),R((lambda s:need(s)>1,'roll_thunder'),'spark_bolt',ward=('static_skin','call_thunder'))),
('wind','On the wind','agility',('hard_gust','sweep_up','set_down'),R((more('_caught'),'set_down'),'hard_gust',ward=('sweep_up',))),
('iron','Magnet','vigor',('tempered_edge','pull_in','push_away'),R('pull_in','tempered_edge',ward=((lambda s:any(C(s,'_mag:'+x.id) for x in F(s).standing),'push_away'),'guard'))),
('growth','A vine that feeds','presence',('thorn_spray','feeding_vine','choke'),R((lambda s:fl('_vine:')(s) and 1+C(s,'fed')>=need(s),'choke'),(A(N(fl('_vine:')),lambda s:need(s)>1),'feeding_vine'),'thorn_spray','feeding_vine',ward=('guard',))),
('beast','Hunger','vigor',('rending_claws','devour','savage_bite'),R((lambda s:need(s)==1,'savage_bite'),'rending_claws','savage_bite',ward=((more('_food'),'devour'),'guard'))),
('light','Coloured light','resolve',('glare','cinder_shot','prism','white_light'),R((lambda s:need(s)==1,'cinder_shot'),(lambda s:C(s,'_lastaff') in(0,10),'cinder_shot'),'glare','cinder_shot','prism',ward=('white_light',))),
('shadow','Your shadow','agility',('pinch_of_night','wake_shadow','trade_places'),R((N(more('_shon')),'wake_shadow'),'pinch_of_night',ward=('trade_places','wake_shadow'))),
('life','Overflow','resolve',('lifesear','fill_up','pour_out'),R((more('over'),'pour_out'),'lifesear','pour_out',ward=('fill_up',))),
('death','The hour','resolve',('last_gasp','name_hour','hasten_hour'),R((A(N(fl('_hr:')),lambda s:need(s)>2),'name_hour'),(fl('_hr:'),'hasten_hour'),'last_gasp','hasten_hour',ward=('guard',))),
('mind','Read ahead','intellect',('dread_word','predict_blow'),R('dread_word',ward=('predict_blow',))),
('song','A note you hold','presence',('cracking_note','hold_note','let_ring'),R((lambda s:C(s,'note')>=1 and 1+C(s,'note')>=need(s),'let_ring'),(more('_hold'),'plain'),(lambda s:need(s)>1,'hold_note'),'cracking_note',ward=('hold_note',))),
('blood','On the edge','vigor',('paper_cuts','cut_deep'),R((lambda s:need(s)>1 and not hurt(25)(s),'cut_deep'),'paper_cuts','cut_deep',ward=('guard',))),
('binding','An oath','intellect',('crossed_stars','swear_oath','oath_due'),R((N(more('_sworn')),'swear_oath'),(lambda s:1+C(s,'oath')>=need(s)>1,'oath_due'),'crossed_stars')),
('spirit','Out of body','resolve',('y_ghost_touch','leave_body','snap_back'),R((A(N(more('_out')),N(hurt(50))),'leave_body'),'y_ghost_touch','plain',ward=((more('_out'),'snap_back'),'guard'))),
('space','Near and far','agility',('rend','push_far','pull_near'),R((lambda s:C(s,'_far:'+_first(s).id),'pull_near'),(lambda s:crowd(s) or need(s)>1,'push_far'),'rend','pull_near',ward=('push_far','guard'))),
]

TOD={k.affinity:k for k in ORIG if k.today}
BASIC={a:(k.skills[0],k.stat) for a,k in TOD.items()}
MARK={'flame':('hard_gust' ,)}
import yaml
SK={s['id']:s for s in yaml.safe_load(open('world/data/skills.yaml'))}
EF={e['id']:e for e in yaml.safe_load(open('world/data/effects.yaml'))}
def cond(i): return next((EF[e]['params'].get('condition') for e in SK[i].get('effects',()) if EF[e]['kind']=='condition'),None)
# marker skills: (skill, condition) that another affinity leaves
PAIRS=[('storm','frost'),('storm','flame'),('wind','shadow'),('wind','growth'),('frost','death'),('tide','life'),('life','tide'),('stone','growth'),('iron','binding'),('beast','blood'),('beast','spirit'),('light','mind'),('shadow','flame'),('space','binding'),('mind','flame'),('song','flame'),('spirit','flame'),('death','flame'),('blood','flame'),('growth','flame'),('flame','frost'),('binding','death')]
MK={'frost':'rime_dart','flame':'tinderline','shadow':'something_behind_you','growth':'thorn_spray','death':'grey_touch','life':'lifesear','tide':'water_lash','binding':'loose_end','blood':'paper_cuts','spirit':'y_ghost_touch','mind':'dread_word'}
RK=[]
for a,k in TOD.items(): RK.append(('own',Kit(a.upper()+' today',a,k.skills,k.policy,'',stat=k.stat,today=True)))
for a,n,st,sk,p in OWNK: RK.append(('own',Kit(a+': '+n,a,sk,p,'',stat=TOD[a].stat)))
for a,n,st,sk,p in PATH2:
    sk=tuple(x for x in sk if x in SK); RK.append(('p2',Kit(a+': '+n,a,sk,p,'',stat=TOD[a].stat)))
ONE={a:(sk,p) for a,n,st,sk,p in OWNK}
for a,n,st,sk,p in PATH2:
    if a not in ONE: continue
    s1,p1=ONE[a]; T=lambda rs:[r for r in rs if isinstance(r,tuple)]
    base=[r for r in p1.r if not isinstance(r,tuple)][:1]
    both=R(*T(p1.r),*T(p.r),*base,ward=(*p1.w,*p.w))
    RK.append(('both',Kit(a+': both',a,tuple(dict.fromkeys(x for x in (*s1,*sk) if x in SK)),both,'',stat=TOD[a].stat)))
def ownmark(sim): 
    f=_first(sim); return any(v>0 for v in f.conditions.values())
for a,b in PAIRS:
    m=MK[b]; h=BASIC[a][0]; c=cond(m)
    if c is None: print('no condition on',m,file=sys.stderr); continue
    for on in (0,1):
        # mark first, then finish while the mark is fresh
        test=(lambda s,on=on,c=c: _first(s).conditions.get(c,0)>0 and (C(s,f"_s:{_first(s).id}:{c}") or C(s,'_x')))
        RK.append(('pair',Kit(f"{b}>{a} {'finisher' if on else 'off'}",a+('' if on else '!'),(m,h),R((has(c),h),m,h),'',stat=BASIC[a][1])))
JP=[('wind','shadow','j_lights'),('wind','growth','j_seeds'),('storm','frost','j_cold_snap'),('storm','tide','j_pool'),('flame','iron','j_forge'),('flame','stone','j_molten'),('frost','death','j_ground'),('tide','life','j_rain'),('stone','growth','j_roots'),('iron','binding','j_chain'),('beast','blood','j_smell'),('beast','spirit','j_pack'),('light','mind','j_mirror'),('light','life','j_morning'),('shadow','space','j_shadow_door'),('space','binding','j_same_spot'),('mind','song','j_earworm'),('song','spirit','j_choir'),('death','blood','j_owed')]
ready=lambda x:(lambda s:True)
EARLY={'j_forge':N(has('sundered')),'j_ground':A(N(has('held')),lambda s:need(s)>1),'j_cold_snap':lambda s:has('chilled')(s) or has('held')(s),'j_smell':has('bleeding'),'j_owed':lambda s:need(s)==1,'j_earworm':lambda s:need(s)>1 and not C(s,'_worm:'+_first(s).id),'j_pack':lambda s:not C(s,'_pack') and need(s)>1,'j_choir':lambda s:not C(s,'_choir') and need(s)>1,'j_chain':lambda s:need(s)>1 or crowd(s),'j_seeds':crowd}
WARD={'j_lights','j_molten','j_rain','j_roots','j_morning'}
for a,b,j in JP:
    x,y=BASIC[a][0],BASIC[b][0]; st=BASIC[a][1]
    base=((A(N(lambda s:any(v>0 for v in _first(s).conditions.values())),lambda s:need(s)>1),y),x,y)
    RK.append(('join',Kit(f"{a}+{b} without",j,(x,y),R(*base),'',stat=st,today=True)))
    r=base if j in WARD else ((EARLY.get(j,lambda s:need(s)>1),j),*base)
    if j in('j_rain','j_morning'): r=((hurt(45),j),*base)
    RK.append(('join',Kit(f"{a}+{b} {j}",j,(x,y,j),R(*r,ward=((j,) if j in WARD else (j,) if j=='j_shadow_door' else ())),'',stat=st)))
TL=['start','badluck','empty','wrongway']
for q,k in list(RK):
    if q=='own' and not k.today and any(k.name.endswith(z) for z in('Heat','Icicles','Charge','Height','Blades','Frenzy','Quiet','breaths','Verses','Heartbeat')):
        RK.append(('tal',Kit(k.name+' -none',k.affinity,k.skills,k.policy,'',stat=k.stat)))
        for t_ in TL: RK.append(('tal',Kit(k.name+' -'+t_,k.affinity,k.skills,k.policy,'',stat=k.stat)))
for a,b in (('iron','frost'),('death','mind'),('song','light'),('storm','tide')):
    k=next(k for q,k in RK if q=='own' and k.affinity==a and not k.today)
    # opens with the other affinity's attack, then plays its own kit
    def pp(sim,st,mode,k=k,b=b,a=a): return [*([_hit(sim,st,BASIC[b][0])] if mode!='defend' and C(sim,own.COUNT[a])<1 and need(sim)>1 else []),*k.policy(sim,st,mode)]
    for t_ in ('none','bothhands'): RK.append(('tal',Kit(f'{a} kit with {b} -{t_}',a,(*k.skills,BASIC[b][0]),pp,'',stat=k.stat)))
from pantheon.engine.timeline import Simulation
_emit=Simulation.emit
def _e(self,k,*a,**kw):
    o=_emit(self,k,*a,**kw)
    pass
    return o
Simulation.emit=_e
_r=None
def one(a):
    global _r
    if _r is None: _r=bench.load_rules()
    i,runs=a; k=RK[i][1]; own.FIN=k.name.endswith('finisher'); own.settal(k.name.split(' -')[1].replace('none','') or None if ' -' in k.name else None)
    try: return K.measure(_r,k,runs)
    except AssertionError as e: print('FAIL',k.name,e,flush=True); return dict(offense=0,defense=0,control=0,sustain=0,standard=0,minions=0,elite=0)
if __name__=='__main__':
    runs=int(sys.argv[1]); kind=sys.argv[2]; only=sys.argv[3:]
    idx=[i for i,(q,k) in enumerate(RK) if q==kind and (not only or k.affinity.strip('!') in only)]
    idx.sort(key=lambda i:(RK[i][1].affinity.strip('!'),i)) if kind=='own' else None
    with ProcessPoolExecutor(4) as p: rows=dict(zip(idx,p.map(one,[(i,runs) for i in idx])))
    today={RK[i][1].affinity:rows[i] for i in idx if RK[i][1].today}
    for i in idx:
        r,k=rows[i],RK[i][1]; pr=K.problems(k,r,today[k.affinity]) if kind in('own','join') and not k.today else []
        over=[c for c,b in (('offense',2*1.325),('defense',2*10.905),('control',2*.2678),('sustain',2*1.9949)) if r[c]>b]
        print(f"{k.name:28} {r['offense']:.2f} {r['defense']:5.1f} {r['control']:.2f} {r['sustain']:.2f} | "+' '.join(f'{r[f]:4.0%}' for f in K.FIGHTS),'; '.join(pr),('OVER '+','.join(over)) if over else '',flush=True)
