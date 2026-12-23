"""PROTOTYPE (scratch only): each affinity's own thing, and finishers. State lives in fight.counts."""
import math
CUR={'aff':None}
FIN=True      # finishers on
OWN=True
G=lambda f,k: f.counts.get(k,0) if f else 0
MAX={'icicle':3,'heat':3,'static':3,'tide':3,'height':3,'blade':3,'verse':3,'ring':4,'frenzy':3,'guilt':3,'quiet':3,'beat':3,'breath':3,'fold':2}
FAM={'heat':('bank_the_fire','vent','flashover'),'icicle':('grow_a_fang','all_teeth','break_it'),
 'static':('static_coat','discharge_all','hop_spark'),'tide':('turn_the_tide','floodmark','drink_flood'),
 'height':('leave_the_ground','stoop','sky_down'),'blade':('hanging_knife','send_them_all','call_home'),
 'verse':('pick_a_verse','bring_it_home','round_room'),'ring':('put_roots','full_bloom'),'frenzy':('worry_at','pull_down'),
 'quiet':('quiet_feet','out_nowhere'),'beat':('keep_beat','strong_heart'),'breath':('last_gasp','borrowed_air','exhale'),
 'guard':('long_coming','bedrock')}
def has(state,c): return any(s in state.usable_skills for s in FAM[c])
def newrule(state,c):  # the new rule on an old count is live only with one of the new skills held (so old kits stay comparable)
    return FAM[c][-1] in state.usable_skills or c not in('heat','icicle','static','tide','height','blade','verse') 
def put(sim,k,to,tag=''):
    f=sim.state.fight
    to=max(0,min(MAX.get(k,10**6),to))
    if f.counts.get(k,0)!=to: sim.emit('count_changed',{'count':k,'to':to,'tag':tag})
def add(sim,k,n): put(sim,k,G(sim.state.fight,k)+n)
def heal(sim,pct,why):
    s=sim.state
    if s.hp<=0 or pct<=0: return
    a=min(math.ceil(s.max_hp*pct/100),s.mendable)
    if a>0: sim.emit('effect_applied',{'kind':'heal','amount':a,'source':'regrow','reason':why})
def lose(sim,pct,why):
    s=sim.state; a=min(math.ceil(s.max_hp*pct/100),s.hp-1)
    if a>0: sim.emit('effect_applied',{'kind':'damage','amount':a,'source':'stance','reason':why})
    return max(a,0)
def attack(state):
    f=state.fight; n=0
    if has(state,'heat') and newrule(state,'heat'): n+=5*G(f,'heat')
    n+=7*G(f,'frenzy')+5*G(f,'quiet')
    return [('own',n)] if n else []
def defence(f): return (5*G(f,'icicle') if G(f,'_ice') else 0)
def ends_hit(sim,foe,n=1,src='own'):
    n=min(n,foe.hits_left)
    if n>0:
        sim.emit('foe_hit',{'foe':foe.id,'name':foe.name,'hits':n,'source':src,'tag':src}); return 0 if foe.hits_left else 1
    return 0
REL={'verdict':'guilt','out_nowhere':'quiet','strong_heart':'beat','exhale':'breath'}
def extra(sim,foe,skill,base):
    """hits a clean hit adds, spending."""
    f=sim.state.fight
    if skill is None or not base: return 0
    need=max(0,foe.hits_left-base); i=skill.id
    if i in REL:
        c=REL[i]; have=G(f,c) if c!='guilt' or G(f,'_named:'+foe.id) else 0; n=min(have,need)
        if n: put(sim,c,G(f,c)-n)
        if i=='strong_heart': heal(sim,3*n,'heart')
        return n
    if i=='full_bloom':
        r=G(f,'ring'); n=min(r//2,need); put(sim,'ring',0); heal(sim,3*r,'bloom'); return n
    if i=='pull_down' and G(f,'frenzy')>=2:
        put(sim,'frenzy',0); return 2
    if i=='flashover' and G(f,'heat')>=2: return 1
    if i=='long_coming': return min(3,G(f,'_guards'))
    if i=='sky_down' and G(f,'height'): return 1
    if i=='call_home' and G(f,'_thrown'): 
        t=G(f,'_thrown'); put(sim,'_thrown',0); add(sim,'blade',t); return 1
    if i=='pull_thread': 
        n=min(3,sum(v>0 for v in foe.conditions.values()))
        for c in [c for c,v in foe.conditions.items() if v>0]: sim.emit('condition_ended',{'foe':foe.id,'name':foe.name,'condition':c})
        return n
    if skill.affinity=='storm' and newrule(sim.state,'static') and has(sim.state,'static') and G(f,'static')>=3 and i!='discharge_all':
        put(sim,'static',0); put(sim,'_arc',1); return 1
    return 0
def clean(sim,foe,skill):
    """after a clean hit landed."""
    from pantheon.engine.magic import apply_condition
    s=sim.state; f=s.fight; d=0
    if skill is None: 
        if has(s,'frenzy'): add(sim,'frenzy',1); put(sim,'_fz',1)
        return 0
    i=skill.id; others=[x for x in f.standing if x.id!=foe.id]
    if has(s,'heat') and newrule(s,'heat') and skill.affinity=='flame' and i not in('vent','flashover'): add(sim,'heat',1)
    if has(s,'static') and newrule(s,'static') and skill.affinity=='storm' and i!='discharge_all':
        if G(f,'_arc'):
            put(sim,'_arc',0)
            for x in others: d+=ends_hit(sim,x)
        else: add(sim,'static',1)
    if has(s,'frenzy') and i!='pull_down': add(sim,'frenzy',2 if i=='worry_at' else 1)
    if i=='flashover' and G(f,'heat')>=2:
        put(sim,'heat',0)
        for x in others: d+=ends_hit(sim,x)
    if i=='round_room' and G(f,'verse')>=2:
        put(sim,'verse',0)
        for x in others: d+=ends_hit(sim,x)
    if i=='sky_down' and G(f,'height'):
        put(sim,'height',0)
        for x in f.standing: apply_condition(sim,x,'prone',2)
    if i=='small_thought' and foe.hits_left: put(sim,'_th:'+foe.id,3)
    if i=='collect':
        o=G(f,'_owed')
        if o:
            if foe.conditions.get('bleeding',0)<=0: o=o//2
            a=min(o,s.mendable); put(sim,'_owed',0)
            if a>0: sim.emit('effect_applied',{'kind':'heal','amount':a,'source':'regrow','reason':'owed'})
    return d
def cast(sim,skill,hitters):
    from pantheon.engine import effects
    from pantheon.engine.magic import apply_condition
    s=sim.state; f=s.fight; i=skill.id
    def slip(): sim.emit('self_effect_applied',{'effect':'own_unseen','name':skill.name,'kind':'slip','left':1,'params':{'blows':1},'skill':i,'tag':skill.name})
    def atk(n,t): sim.emit('self_effect_applied',{'effect':'own_unseen_2','name':skill.name,'kind':'bonus','left':t,'params':{'stat':'attack','amount':n,'exchanges':t},'skill':i,'tag':skill.name})
    if i=='break_it' and G(f,'icicle'):
        add(sim,'icicle',-1); slip()
        for x in hitters: apply_condition(sim,x,'chilled',2)
    if i=='hop_spark': add(sim,'static',-1); slip()
    if i=='spend_moment': add(sim,'fold',-1); atk(10,2)
    if i=='quiet_feet': slip(); atk(10,2)
    if i=='drink_flood': n=G(f,'tide'); put(sim,'tide',0); heal(sim,6*n,'flood')
    if i=='borrowed_air': n=G(f,'breath'); put(sim,'breath',0); heal(sim,7*n,'air')
    if i=='put_roots': put(sim,'_roots',1)
    if i=='weigh_them' and not any(G(f,'_named:'+x.id) for x in f.standing):
        x=f.standing[0]; put(sim,'guilt',1); put(sim,'_named:'+x.id,1)
    if i=='fold_moment': add(sim,'fold',1)
    if i=='red_loan': put(sim,'_owed',G(f,'_owed')+lose(sim,8,'loan')); atk(20,3)
    if i=='open_circle' and not G(f,'_guest'): put(sim,'_guest',1); put(sim,'_new',1)
    if i=='ask_again': put(sim,'_again',1)
    if i=='let_grow':
        for x in f.standing:
            t=G(f,'_th:'+x.id)
            if t>1: put(sim,'_th:'+x.id,t-1)
        y=next((x for x in f.standing if not G(f,'_th:'+x.id)),None)
        if y: put(sim,'_th:'+y.id,3)
def block(f):  # the Aunt's turn
    return 40 if G(f,'_guest')==1 and not G(f,'_new') else 0
def cap(state): 
    return 12 if any(e.name=='Bedrock' and e.left>0 for e in state.fight.self_effects) else None
def end(sim,move,skill,damage,hitters,dropped):
    """exchange's end, before conditions tick. returns foes brought down."""
    from pantheon.engine.magic import apply_condition
    s=sim.state; f=s.fight; d=0
    if s.downed: return 0
    i=skill.id if skill else None
    if has(s,'icicle') and newrule(s,'icicle'): put(sim,'_ice',1)
    if has(s,'heat') and newrule(s,'heat') and G(f,'heat')>=3: lose(sim,4,'heat')
    if has(s,'static') and newrule(s,'static') and move=='guard': add(sim,'static',-1)
    if has(s,'tide') and newrule(s,'tide') and hitters: add(sim,'tide',1)
    if has(s,'height') and newrule(s,'height') and damage: add(sim,'height',-1)
    if has(s,'verse') and newrule(s,'verse') and skill is not None and skill.affinity=='song' and i not in('bring_it_home','round_room'):
        h=abs(hash(i))%10**6 if False else sum(map(ord,i))
        if G(f,'_last')!=h and i!='pick_a_verse': add(sim,'verse',1)
        put(sim,'_last',h)
    if G(f,'_roots'): add(sim,'ring',1)
    if has(s,'frenzy') and move!='attack': put(sim,'frenzy',0)
    if has(s,'quiet'): put(sim,'quiet',0) if damage else add(sim,'quiet',1)
    if has(s,'beat'):
        k={'attack':1,'guard':2}.get(move,3)
        if i=='keep_beat': k=4 if G(f,'_beatlast')!=4 else 5
        if G(f,'_beatlast') and G(f,'_beatlast')!=k: add(sim,'beat',1); heal(sim,3,'beat')
        elif G(f,'_beatlast'): put(sim,'beat',0)
        put(sim,'_beatlast',k)
    if has(s,'breath'):
        n=dropped+ (1 if any(x.conditions.get('withered',0)>0 for x in f.standing) else 0)
        if n: add(sim,'breath',n)
    if G(f,'guilt') and any(G(f,'_named:'+x.id) for x in hitters): add(sim,'guilt',1)
    put(sim,'_guards',G(f,'_guards')+1 if move=='guard' else 0)
    if G(f,'_guest'):
        if G(f,'_new'): put(sim,'_new',0)
        else:
            for k in range(1+G(f,'_again')):
                g=G(f,'_guest')
                if g==2 and f.standing: d+=ends_hit(sim,f.standing[0])
                if g==3: heal(sim,6,'midwife')
                put(sim,'_guest',g%3+1)
        if G(f,'_again'): put(sim,'_again',0)
    for x in list(f.standing):
        t=G(f,'_th:'+x.id)
        if t:
            put(sim,'_th:'+x.id,t-1)
            if t==1:
                d+=ends_hit(sim,x)
                if x.hits_left: apply_condition(sim,x,'held',2)
    return d
# Finishers ---------------------------------------------------------------------------------------------------
AFF=['flame','frost','tide','storm','wind','stone','iron','growth','beast','light','shadow','life','death','mind','song','spirit','binding','space','blood']
def marked(sim,foe,cond):  # called when a condition is applied
    f=sim.state.fight; a=CUR['aff']
    if a in AFF: put(sim,f'_s:{foe.id}:{cond}',AFF.index(a)+1)
def ready(state,foe,aff):
    f=state.fight
    return [c for c,v in foe.conditions.items() if v>0 and G(f,f'_s:{foe.id}:{c}') not in (0,AFF.index(aff)+1)]
def finish(sim,foe,skill,marks):
    """`marks`: conditions of another affinity seen before the hit."""
    from pantheon.engine.magic import apply_condition as ac
    s=sim.state; f=s.fight; a=skill.affinity; d=0
    if not FIN or not marks: return 0
    put(sim,'_fins',G(f,'_fins')+1)
    for c in marks: put(sim,f'_s:{foe.id}:{c}',0)     # each mark is finished once
    others=[x for x in f.standing if x.id!=foe.id]
    me=lambda kind,left,**p: sim.emit('self_effect_applied',{'effect':{'slip':'own_unseen','regrow':'growth_regrow'}.get(kind,'own_unseen_2'),'name':'Finisher','kind':kind,'left':left,'params':p,'skill':skill.id,'tag':'fin'})
    alive=foe.hits_left>0
    if a=='flame':
        for x in others: ac(sim,x,'burning',1)
        if alive: ac(sim,foe,'burning',2)
    elif a=='frost' and alive: ac(sim,foe,'held',2)
    elif a=='tide' and alive: ac(sim,foe,'prone',3)
    elif a=='storm': 
        for x in others[:1]: d+=ends_hit(sim,x)
    elif a=='wind':
        for x in others:
            for c in marks: ac(sim,x,c,max(2,foe.conditions.get(c,0)))
    elif a=='stone': me('bonus',2,stat='defence',amount=15,exchanges=2)
    elif a=='iron' and alive: ac(sim,foe,'sundered',99)
    elif a=='growth': me('regrow',3,percent=2,exchanges=3)
    elif a=='beast': me('bonus',2,stat='attack',amount=20,exchanges=2)
    elif a=='light' and alive: ac(sim,foe,'blinded',3)
    elif a=='shadow': me('slip',1,blows=1)
    elif a=='life': heal(sim,8,'fin')
    elif a=='death':
        sim.emit('exchange_pool',{}) if False else None
        put(sim,'_free',1)
    elif a=='mind' and alive: ac(sim,foe,'confused',2)
    elif a=='song': me('bonus',3,stat='attack',amount=10,exchanges=3)
    elif a=='blood' and alive: ac(sim,foe,'bleeding',1)
    elif a=='spirit' and alive: ac(sim,foe,'frightened',2)
    elif a=='binding' and alive:
        for c in marks:
            if c not in('held','frightened','lulled','burning','bleeding','drowning'): ac(sim,foe,c,99)
        ac(sim,foe,'cursed',99)
    elif a=='space' and not G(f,'_second'): put(sim,'_second',1); put(sim,'_go',1)
    return d
# Joined skills and Talents ---------------------------------------------------------------------------------
TAL=None
COUNT={'flame':'heat','frost':'icicle','storm':'static','tide':'tide','wind':'height','iron':'blade','growth':'ring','beast':'frenzy','light':'guilt','shadow':'quiet','life':'beat','death':'breath','song':'verse','space':'fold'}
_clean=clean; _cast=cast; _end=end; _extra=extra; _attack=attack; _defence=defence
def mine(state): 
    for i in state.usable_skills:
        for c,f in FAM.items():
            if i in f and c!='guard': return c
    return 'guilt' if 'verdict' in state.usable_skills else 'fold' if 'fold_moment' in state.usable_skills else None
def hit_all(sim,foes,n=1): return sum(ends_hit(sim,x,n) for x in foes)
def extra(sim,foe,skill,base):
    n=_extra(sim,foe,skill,base)
    if skill is not None and base:
        c=foe.conditions
        if skill.id=='j_cold_snap' and (c.get('chilled',0)>0 or c.get('held',0)>0): n+=1
        if skill.id=='j_smell': n+=1 if c.get('bleeding',0)>0 else 0
    if TAL=='wrongway' and n and mine(sim.state):   # what it spends mends you instead of adding hits
        heal(sim,8*n,'wrongway'); return 0
    return n
def clean(sim,foe,skill):
    from pantheon.engine.magic import apply_condition as ac
    s=sim.state; f=s.fight; put(sim,'_ok',1)
    d=_clean(sim,foe,skill); i=skill.id if skill else ''; up=foe.hits_left>0; others=[x for x in f.standing if x.id!=foe.id]
    if TAL=='bothhands' and skill is not None and mine(s) and skill.affinity!=next((a for a,c in COUNT.items() if c==mine(s)),None): add(sim,mine(s),1)
    if i=='j_seeds':
        for x in others: 
            for c in [c for c,v in foe.conditions.items() if v>0] or ['bleeding']: ac(sim,x,c,2)
        if up: ac(sim,foe,'bleeding',2)
    if i=='j_cold_snap':
        d+=hit_all(sim,[x for x in others if x.conditions.get('chilled',0)>0 or x.conditions.get('held',0)>0])
    if i=='j_pool':
        for x in f.standing: ac(sim,x,'held',1)
    if i=='j_forge' and up: ac(sim,foe,'burning',2); ac(sim,foe,'sundered',99)
    if i=='j_ground' and up: ac(sim,foe,'held',2); ac(sim,foe,'withered',3)
    if i=='j_chain':
        if up: ac(sim,foe,'sundered',99)
        d+=hit_all(sim,others[:1])
        for x in others[:1]: 
            if x.hits_left: ac(sim,x,'prone',2)
    if i=='j_smell': heal(sim,6,'smell')
    if i=='j_mirror' and up: ac(sim,foe,'confused',2); ac(sim,foe,'frightened',1)
    if i=='j_shadow_door': put(sim,'_dodge',1)
    if i=='j_same_spot' and up: ac(sim,foe,'held',1); [ac(sim,foe,c,v+2) for c,v in list(foe.conditions.items()) if v>0 and c in('chilled','withered','cursed','sundered','prone')]
    if i=='j_earworm' and up: put(sim,'_worm:'+foe.id,3)
    if i=='j_owed' : 
        if not up: heal(sim,16,'owed')
    return d
def cast(sim,skill,hitters):
    from pantheon.engine.magic import apply_condition as ac
    _cast(sim,skill,hitters); f=sim.state.fight; i=skill.id
    me=lambda n,st,t: sim.emit('self_effect_applied',{'effect':'own_unseen_2','name':skill.name,'kind':'bonus','left':t,'params':{'stat':st,'amount':n,'exchanges':t},'skill':i,'tag':skill.name})
    if i=='j_lights':
        for x in f.standing: ac(sim,x,'blinded',1)
    if i=='j_molten': 
        for x in hitters: ac(sim,x,'burning',2)
    if i=='j_rain': 
        for c in [c for c,v in sim.state.conditions.items()] if isinstance(getattr(sim.state,'conditions',None),dict) else []: pass
        heal(sim,10,'rain')
    if i=='j_roots': 
        for x in hitters or f.standing[:1]: ac(sim,x,'held',1)
        me(15,'defence',2)
    if i=='j_pack': put(sim,'_pack',3)
    if i=='j_morning': heal(sim,25 if sim.state.hp*100<30*sim.state.max_hp else 8,'morning')
    if i=='j_choir': put(sim,'_choir',3); me(15,'attack',3)
def attack(state):
    o=_attack(state); m=mine(state)
    if TAL=='empty' and m and not G(state.fight,m): o=o+[('Empty Hands',5)]
    return o
def defence(f): return _defence(f)+(5 if TAL=='empty' and not any(G(f,c) for c in COUNT.values()) else 0)
def end(sim,move,skill,damage,hitters,dropped):
    from pantheon.engine.magic import apply_condition as ac
    s=sim.state; f=s.fight; d=0
    if s.downed: return 0
    if TAL=='badluck' and move=='attack' and not G(f,'_ok') and mine(s): add(sim,mine(s),1)
    put(sim,'_ok',0)
    d+=_end(sim,move,skill,damage,hitters,dropped)
    if G(f,'_pack'):
        add(sim,'_pack',-1)
        if G(f,'_pack')<2 and f.standing: d+=ends_hit(sim,f.standing[-1])
    if G(f,'_choir'): add(sim,'_choir',-1); heal(sim,2,'choir')
    for x in list(f.standing):
        w=G(f,'_worm:'+x.id)
        if w:
            put(sim,'_worm:'+x.id,w-1)
            if w==1: 
                d+=ends_hit(sim,x)
                y=next((z for z in f.standing if z.id!=x.id and not G(f,'_worm:'+z.id)),None)
                if y: put(sim,'_worm:'+y.id,3)
            elif w==3: ac(sim,x,'confused',2)
    if TAL=='overfull':
        m=mine(s)
        if m and G(f,m)>3: lose(sim,4,'overfull')
    return d
def started(sim):
    m=mine(sim.state)
    if TAL=='start' and m: add(sim,m,1)
def settal(t):
    global TAL
    TAL=t
    for k in MAX: MAX[k]={'fold':2,'ring':4}.get(k,3)
    if t=='deep': 
        for k in MAX: MAX[k]+=1
    if t=='overfull':
        for k in MAX: MAX[k]+=2

# V2 (owner, 2026-12-23: height was dumb): ten affinities redrawn. State still lives in fight.counts. ------------
NEW={'flame':('stoke','heat_burst2'),'frost':('deep_chill','cold_wave'),'tide':('undertow','floodmark'),'iron':('forge_blade','forge_armour'),
 'growth':('plant_seed','harvest2'),'light':('reveal_weak','read_blow'),'shadow':('slip_away','unseen_strike'),'spirit':('call_spirits','all_spirits'),
 'space':('open_portal','step_through'),'binding':('tighten','snap_knot'),'wind':('sky_down2',)}
MAX.update(fire=3,metal=3,edge=18,plate=18,seed=8,portal=2,mom=3,wtr=3,hidden=1,knot=3)
on=lambda st,a:any(s in st.usable_skills for s in NEW[a]) and (a!='tide' or 'undertow' in st.usable_skills)
_o_attack,_o_def,_o_extra,_o_clean,_o_cast,_o_block,_o_end,_o_start=attack,defence,extra,clean,cast,block,end,started
cold=lambda f,x:G(f,'_c:'+x.id)
def chill(sim,x,n):
    from pantheon.engine.magic import apply_condition as ac
    f=sim.state.fight
    if not x.hits_left or G(f,'_ice:'+x.id): return
    c=min(3,cold(f,x)+n); put(sim,'_c:'+x.id,c)
    if c==3: put(sim,'_ice:'+x.id,1); put(sim,'_c:'+x.id,0); ac(sim,x,'held',2)
def attack(state):
    f=state.fight; o=_o_attack(state); n=G(f,'edge')
    if on(state,'tide'): n+=5*(3-G(f,'wtr'))
    return o+([('own2',n)] if n else [])
def defence(f):
    n=_o_def(f)+G(f,'plate')+5*G(f,'wtr')+10*G(f,'mom')
    if f.standing: n+=round(10*sum(cold(f,x) for x in f.standing)/len(f.standing))
    n+=10*G(f,'knot') if any(G(f,'_t:'+x.id) for x in f.standing) else 0
    return n+(15 if G(f,'hidden') else 0)
def extra(sim,foe,skill,base):
    s=sim.state; f=s.fight; n=_o_extra(sim,foe,skill,base); i=skill.id if skill else ''
    if not base: return n
    if G(f,'_ice:'+foe.id) and foe.conditions.get('held',0)>0: put(sim,'_ice:'+foe.id,0); n+=2
    if G(f,'hidden'): n+=2 if i=='unseen_strike' else 1; put(sim,'_amb',1)
    if G(f,'_weak:'+foe.id): put(sim,'_weak:'+foe.id,0); put(sim,'_used',1); n+=1
    need=max(0,foe.hits_left-base)
    if i=='floodmark' and on(s,'tide'): k=min(G(f,'wtr'),need); put(sim,'wtr',0); n+=k
    if i=='harvest2': k=min(3,G(f,'seed')//2,need); heal(sim,2*G(f,'seed'),'harvest'); put(sim,'seed',0); n+=k
    if i=='snap_knot' and G(f,'_t:'+foe.id): put(sim,'_snap',1); n+=min(G(f,'knot'),need); put(sim,'knot',0)
    if i=='heat_burst2' and G(f,'fire')>=2: n+=1
    if i=='sky_down2' and G(f,'mom'): n+=1
    if i=='step_through' and G(f,'portal'): add(sim,'portal',-1); put(sim,'_dodge',1); n+=1
    return n
def tie(sim,foe):
    f=sim.state.fight; y=next((x for x in f.standing if x.id!=foe.id),None)
    if y: put(sim,'_t:'+foe.id,1); put(sim,'_t:'+y.id,1)
    else: put(sim,'_t:'+foe.id,2)
def clean(sim,foe,skill):
    from pantheon.engine.magic import apply_condition as ac
    s=sim.state; f=s.fight; d=_o_clean(sim,foe,skill); i=skill.id if skill else ''; a=skill.affinity if skill else ''
    others=[x for x in f.standing if x.id!=foe.id]; put(sim,'_did',1)
    if on(s,'flame') and a=='flame':
        if i=='heat_burst2' and G(f,'fire')>=2:
            put(sim,'fire',0)
            for x in others: d+=ends_hit(sim,x)
        else: add(sim,'fire',1)
        put(sim,'_fed',1)
    if on(s,'frost') and a=='frost':
        chill(sim,foe,2 if i=='deep_chill' else 1)
        if i=='cold_wave':
            for x in others: chill(sim,x,1)
    if on(s,'tide') and a=='tide' and i!='floodmark': add(sim,'wtr',-1)
    if on(s,'light') and a=='light':
        if not G(f,'_used') or i=='reveal_weak':
            for x in ([foe,*others] if i=='reveal_weak' else [foe]):
                if x.hits_left: put(sim,'_weak:'+x.id,1)
    put(sim,'_used',0)
    if G(f,'_amb'): put(sim,'_amb',0); put(sim,'hidden',0 if foe.hits_left else 1)
    if on(s,'binding'):
        if i=='tie_two' : tie(sim,foe)
        elif G(f,'_t:'+foe.id):
            for x in others:
                if G(f,'_t:'+x.id): d+=ends_hit(sim,x); add(sim,'knot',1); break
        if G(f,'_snap'):
            put(sim,'_snap',0)
            for x in f.standing:
                if G(f,'_t:'+x.id): ac(sim,x,'held',1); put(sim,'_t:'+x.id,0)
    if i=='sky_down2' and G(f,'mom'):
        put(sim,'mom',0)
        for x in f.standing: ac(sim,x,'prone',2)
    return d
def cast(sim,skill,hitters):
    _o_cast(sim,skill,hitters); s=sim.state; f=s.fight; i=skill.id
    if i=='undertow': n=3-G(f,'wtr'); put(sim,'wtr',3); heal(sim,4*n,'undertow')
    if i=='forge_armour': add(sim,'plate',6*G(f,'metal')); put(sim,'metal',0)
    if i=='tighten' and f.standing:
        if not any(G(f,'_t:'+x.id) for x in f.standing): put(sim,'_t:'+f.standing[0].id,2)
        add(sim,'knot',1)
    if i=='read_blow': put(sim,'_see',1)
    if i=='slip_away': put(sim,'hidden',1)
    if i=='call_spirits' and not G(f,'_ask'): put(sim,'_ask',1)
    if i=='all_spirits': put(sim,'_all',1)
    if i=='open_portal': add(sim,'portal',1); put(sim,'_pn',1)
def block(f):
    return max(_o_block(f), 40 if (G(f,'_all') or (G(f,'_ask')==2 and G(f,'_gd'))) else 0)
def portal(sim,percent,hitters):
    f=sim.state.fight
    if percent>0 and G(f,'portal') and not G(f,'_pn') and hitters:
        add(sim,'portal',-1); put(sim,'_pt',1); return percent*(len(hitters)-1)//len(hitters)
    return percent
def end(sim,move,skill,damage,hitters,dropped):
    s=sim.state; f=s.fight; d=0
    if s.downed: return 0
    d+=_o_end(sim,move,skill,damage,hitters,dropped); i=skill.id if skill else ''; a=skill.affinity if skill else ''; did=G(f,'_did')
    if on(s,'flame'):
        if G(f,'fire') and not G(f,'_fed'): add(sim,'fire',-1)
        put(sim,'_fed',0)
        if G(f,'fire')>=3:
            for x in list(f.standing): d+=ends_hit(sim,x)
            lose(sim,6,'wildfire')
    if on(s,'tide') and move=='guard' and i!='undertow': add(sim,'wtr',1)
    if on(s,'iron'):
        if i=='forge_blade': add(sim,'edge',6*G(f,'metal')); put(sim,'metal',0)
        if did or (move=='guard' and hitters): add(sim,'metal',1)
    if G(f,'seed') and a=='growth' and i not in('plant_seed','harvest2'): put(sim,'seed',2*G(f,'seed'))
    elif i=='plant_seed': put(sim,'seed',2*G(f,'seed') or 1)
    put(sim,'_new2',0)
    if G(f,'_see'): put(sim,'_see',0); put(sim,'_dodge',1)
    if on(s,'binding') and damage:
        for x in list(f.standing):
            if G(f,'_t:'+x.id)==2: d+=ends_hit(sim,x); add(sim,'knot',1)
    if on(s,'wind'):
        fl=any(e.name=='Leave the Ground' and e.left>0 for e in f.self_effects)
        if move=='guard' and not fl: put(sim,'mom',0)
        elif move!='guard': add(sim,'mom',1)
        if damage: add(sim,'mom',-1)
    if G(f,'_pt'):
        put(sim,'_pt',0)
        if f.standing: d+=ends_hit(sim,f.standing[0])
    put(sim,'_pn',0)
    q=G(f,'_ask')
    if q and i!='call_spirits':
        def boon(k):
            nonlocal d
            if k==1 and f.standing: d+=ends_hit(sim,f.standing[0])
            if k==3: heal(sim,8,'midwife')
        if G(f,'_all'): boon(1); boon(3)
        elif (q==1 and move=='attack') or (q==2 and move=='guard') or (q==3 and skill is None): boon(q); put(sim,'_ask',q%3+1)
    put(sim,'_all',0); put(sim,'_did',0)
    return d
def started(sim):
    _o_start(sim)
    if on(sim.state,'tide'): put(sim,'wtr',3)

# V3: second paths ----------------------------------------------------------------------------------------------
P2={'flame':('scatter_embers','wake_embers'),'frost':('preserve','thaw'),'storm':('call_thunder','roll_thunder'),'wind':('sweep_up','set_down'),
 'iron':('pull_in','push_away'),'growth':('feeding_vine','choke'),'beast':('devour','savage_bite'),'light':('prism','white_light'),'shadow':('wake_shadow','trade_places'),
 'life':('fill_up','pour_out'),'death':('name_hour','hasten_hour'),'mind':('predict_blow','predict_guard'),'song':('hold_note','let_ring'),'blood':('cut_deep','stay_edge'),
 'binding':('swear_oath','oath_due'),'spirit':('leave_body','snap_back'),'space':('push_far','pull_near')}
on2=lambda st,a:any(s in st.usable_skills for s in P2[a])
MAX.update(meal=3,over=3,note=3,oath=3,fed=3,col=3)
b_attack,b_def,b_extra,b_clean,b_cast,b_block,b_end,b_heal=attack,defence,extra,clean,cast,block,end,heal
def heal(sim,pct,why):
    s=sim.state
    if s.fight and on2(s,'life') and s.max_hp-s.hp<s.max_hp*pct/100: add(sim,'over',1)
    b_heal(sim,pct,why)
def attack(state):
    f=state.fight; n=10*G(f,'meal')+5*G(f,'note')+5*G(f,'oath')
    if on2(state,'blood') and state.hp*2<state.max_hp: n+=10
    return b_attack(state)+([('own3',n)] if n else [])
def defence(f): return b_def(f)+5*G(f,'over')+5*G(f,'oath')+(20 if any(G(f,'_vine:'+x.id) for x in f.standing) else 0)
def block(f): return max(b_block(f),40 if G(f,'_sh')==2 and G(f,'_shon') else 0)
def extra(sim,foe,skill,base):
    s=sim.state; f=s.fight; n=b_extra(sim,foe,skill,base); i=skill.id if skill else ''; a=skill.affinity if skill else ''
    if not base: return n
    need=max(0,foe.hits_left-base); up=lambda k:min(k,need)
    if i=='wake_embers': n+=up(G(f,'_e:'+foe.id)); put(sim,'_e:'+foe.id,0)
    if i=='thaw': n+=up(min(3,sum(v>0 for v in foe.conditions.values())))
    if i=='set_down': n+=up(1 if G(f,'_caught') else 0)
    if i=='pull_in' and G(f,'_mag:'+foe.id): n+=1
    if i=='choke' and G(f,'_vine:'+foe.id): n+=up(G(f,'fed')); put(sim,'fed',0)
    if on2(s,'light') and a=='light':
        if i=='prism': n+=up(G(f,'col')); 
        elif G(f,'_lastaff') and G(f,'_lastaff')!=AFF.index('light')+1: n+=1
    if i=='pour_out': n+=up(G(f,'over')); put(sim,'over',0)
    if G(f,'_called'): put(sim,'_called',0); n+=1
    if i=='let_ring': n+=up(G(f,'note')); put(sim,'note',0); put(sim,'_hold',0)
    if i=='cut_deep': lose(sim,8,'cut'); n+=1
    if on2(s,'blood') and a=='blood' and s.hp*2<s.max_hp: n+=1
    if i=='oath_due': n+=up(G(f,'oath')); put(sim,'oath',0); put(sim,'_sworn',0)
    if G(f,'_out'): n+=1
    if i=='pull_near' and G(f,'_far:'+foe.id): n+=2; put(sim,'_far:'+foe.id,0)
    return n
def clean(sim,foe,skill):
    from pantheon.engine.magic import apply_condition as ac
    s=sim.state; f=s.fight; d=b_clean(sim,foe,skill); i=skill.id if skill else ''; a=skill.affinity if skill else ''
    oth=[x for x in f.standing if x.id!=foe.id]; put(sim,'_did3',1)
    if on2(s,'flame') and a=='flame':
        if i!='wake_embers': put(sim,'_e:'+foe.id,min(3,G(f,'_e:'+foe.id)+1))
        else:
            for x in oth:
                e_=G(f,'_e:'+x.id); put(sim,'_e:'+x.id,0); d+=ends_hit(sim,x,e_)
        if i=='scatter_embers':
            for x in oth: put(sim,'_e:'+x.id,min(3,G(f,'_e:'+x.id)+1))
        if not foe.hits_left and oth: put(sim,'_e:'+oth[0].id,min(3,G(f,'_e:'+oth[0].id)+G(f,'_e:'+foe.id)))
    if on2(s,'frost') and a=='frost' and foe.hits_left:
        for c,v in list(foe.conditions.items()):
            if v>0: ac(sim,foe,c,v+2)
    if on2(s,'storm') and a=='storm': put(sim,'_st',1)
    if on2(s,'iron') and a=='iron':
        if i=='pull_in' and G(f,'_mag:'+foe.id):
            for x in oth:
                if G(f,'_mag:'+x.id): d+=ends_hit(sim,x); ac(sim,x,'prone',2) if x.hits_left else None; break
        put(sim,'_mag:'+foe.id,1)
    if i=='feeding_vine' and foe.hits_left: put(sim,'_vine:'+foe.id,1)
    if G(f,'_vine:'+foe.id) and not foe.hits_left and oth: put(sim,'_vine:'+oth[0].id,1)
    if on2(s,'beast') and not foe.hits_left: put(sim,'_food',1)
    if i=='savage_bite' : heal(sim,4,'bite'); add(sim,'meal',1) if not foe.hits_left else None
    if i=='hasten_hour' and G(f,'_hr:'+foe.id): put(sim,'_hr:'+foe.id,max(1,G(f,'_hr:'+foe.id)-2))
    if G(f,'_hr:'+foe.id): put(sim,'_hr:'+foe.id,max(1,G(f,'_hr:'+foe.id)-1))
    if i=='name_hour' and foe.hits_left and not G(f,'_hr:'+foe.id): put(sim,'_hr:'+foe.id,4)
    if i=='set_down' and G(f,'_caught'):
        put(sim,'_caught',0)
        if foe.hits_left: ac(sim,foe,'winded' if False else 'blinded',2); ac(sim,foe,'prone',2)
    if on2(s,'wind') and (any(v>0 for v in foe.conditions.values()) and not foe.hits_left): put(sim,'_caught',1)
    if on2(s,'light') and skill is not None:
        k=AFF.index(a)+1 if a in AFF else 0
        if a!='light' and not G(f,'_col:'+a): put(sim,'_col:'+a,1); add(sim,'col',1)
    return d
def cast(sim,skill,hitters):
    from pantheon.engine.magic import apply_condition as ac
    b_cast(sim,skill,hitters); s=sim.state; f=s.fight; i=skill.id
    if i=='preserve': put(sim,'_keep',3)
    if i=='call_thunder': put(sim,'_th2',1)
    if i=='sweep_up': put(sim,'_caught',1)
    if i=='push_away' and any(G(f,'_mag:'+x.id) for x in hitters): put(sim,'_dodge',1)
    if i=='devour' and G(f,'_food'): put(sim,'_food',0); add(sim,'meal',1); heal(sim,8,'meal')
    if i=='white_light': heal(sim,4*(1+G(f,'col')),'white')
    if i=='wake_shadow': put(sim,'_shon',1)
    if i=='trade_places': put(sim,'_twice',1)
    if i=='fill_up': heal(sim,8,'fill')
    if i=='predict_blow': put(sim,'_pred',2)
    if i=='hold_note': put(sim,'_hold',1)
    if i=='stay_edge': put(sim,'_edge',2)
    if i=='swear_oath': put(sim,'_sworn',1); put(sim,'_swnew',1)
    if i=='leave_body': put(sim,'_out',1); put(sim,'_away',0)
    if i=='snap_back' and G(f,'_out'): put(sim,'_out',0); put(sim,'_dodge',1); heal(sim,3*G(f,'_away'),'back')
    if i=='push_far' and f.standing: x=f.standing[-1]; ac(sim,x,'held',2); put(sim,'_far:'+x.id,1)
def end(sim,move,skill,damage,hitters,dropped):
    from pantheon.engine.magic import apply_condition as ac
    s=sim.state; f=s.fight
    if s.downed: return 0
    d=b_end(sim,move,skill,damage,hitters,dropped); i=skill.id if skill else ''; a=skill.affinity if skill else ''; did=G(f,'_did3')
    if G(f,'_keep'):
        add(sim,'_keep',-1)
        for x in f.standing:
            for c,v in list(x.conditions.items()):
                if v>0: ac(sim,x,c,v+1)
    if on2(s,'storm'):
        if G(f,'_th2') and f.standing:
            if G(f,'_st'):
                for x in list(f.standing): d+=ends_hit(sim,x)
            else: ac(sim,f.standing[0],'sundered',2); ac(sim,f.standing[0],'held',1)
        put(sim,'_th2',1 if G(f,'_st') or i=='roll_thunder' or G(f,'_roll') else 0)
        if i=='roll_thunder': put(sim,'_roll',2)
        elif G(f,'_roll'): add(sim,'_roll',-1)
        put(sim,'_st',0)
    if any(G(f,'_vine:'+x.id) for x in f.standing): add(sim,'fed',1); heal(sim,3,'vine')
    if on2(s,'light') and skill is not None: put(sim,'_lastaff',AFF.index(a)+1 if a in AFF else 0)
    if G(f,'_shon'):
        for _ in range(1+G(f,'_twice')):
            if G(f,'_sh')==1 and f.standing: d+=ends_hit(sim,f.standing[0])
        put(sim,'_twice',0); put(sim,'_sh',1 if did else 2 if move=='guard' else 0)
    for x in list(f.standing):
        h=G(f,'_hr:'+x.id)
        if h:
            put(sim,'_hr:'+x.id,h-1)
            if h==1: d+=ends_hit(sim,x,3)
    p=G(f,'_pred')
    if p==2: put(sim,'_pred',1); put(sim,'_dodge',1)
    elif p==1: put(sim,'_pred',0); put(sim,'_called',1)
    if G(f,'_hold') and i!='hold_note':
        if skill is None: add(sim,'note',1)
        else: put(sim,'note',0); put(sim,'_hold',0)
    if G(f,'_hold'): heal(sim,2*G(f,'note'),'note')
    if G(f,'_sworn'):
        if G(f,'_swnew'): put(sim,'_swnew',0); add(sim,'oath',1)
        elif move=='guard': put(sim,'oath',0); put(sim,'_sworn',0); lose(sim,8,'oath')
        else: add(sim,'oath',1)
    if G(f,'_out') and move=='guard' and i!='leave_body': put(sim,'_out',0)
    if G(f,'_out'): add(sim,'_away',1)
    put(sim,'_did3',0)
    return d
