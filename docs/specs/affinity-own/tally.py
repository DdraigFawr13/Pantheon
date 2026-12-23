from ownkits import *
from collections import Counter
import pantheon.engine.timeline as T
rules=bench.load_rules(); o=T.Simulation.emit
cnt=Counter()
def e(self,k,d=None,*a,**kw):
    if k=='count_changed' and d['to']>0: cnt[d['count'].split(':')[0]]+=1
    if k=='foe_hit' and d.get('source')=='own': cnt['OWNHIT']+=1
    if k=='skill_used' or k=='exchange_resolved': cnt[str(d.get('skill'))]+=1
    if k=='effect_applied' and d.get('reason'): cnt['why:'+str(d.get('reason'))]+=1
    return o(self,k,d,*a,**kw)
T.Simulation.emit=e
for q,k in RK:
    if q=='own' and not k.today:
        cnt.clear(); K.measure(rules,k,3); print(k.name,{a:b for a,b in cnt.items() if a!='None'})
