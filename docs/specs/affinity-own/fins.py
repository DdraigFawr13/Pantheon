from ownkits import *
from balance_kits import _first
from collections import Counter
TOT=Counter()
rules=bench.load_rules(); o=own.finish; cnt=Counter()
def f(sim,foe,skill,marks):
    if marks: cnt['fins']+=1; cnt['foe still up']+=foe.hits_left>0; cnt['others up']+=len([x for x in F(sim).standing if x.id!=foe.id])>0; cnt['fight goes on']+=len(F(sim).standing)>0
    return o(sim,foe,skill,marks)
own.finish=f
fights=[s for s in bench.scenarios_for(rules.data) if s.id in K.FIGHTS]
for q,k in RK:
    if q=='pair' and 'finisher' in k.name:
        out=[]
        for sc in fights:
            cnt.clear()
            def pol(sim,st,mode): return [*k.policy(sim,st,mode),{'move':'attack','stat':st,'target':_first(sim).id},{'move':'guard','stat':st}]
            for seed in range(1,21): bench.fight_once(K.build(rules,k,seed),sc,k.stat,pol)
            TOT[sc.id+' fights']+=20; TOT[sc.id+' reactions']+=cnt['fins']; TOT[sc.id+' fight still going']+=cnt['fight goes on']
            out.append(f"{sc.id}: {cnt['fins']} fins/20, goes on {cnt['fight goes on']}")
        print(k.name,out)
print(dict(TOT))
