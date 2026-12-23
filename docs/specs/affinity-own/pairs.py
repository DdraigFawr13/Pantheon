"""The ten strongest single paths in pairs (affinity-own.md, "What could go wrong"; MP3.S11).
pairs.py ROOT RUNS_SINGLE RUNS_PAIR : ranks each path's best kit by elite wins, then offense; plays the ten in pairs,
both orders (whose moves and main stat come first), and prints the better order."""
import sys
R=sys.argv[1]; sys.path[:0]=[R+'/scripts',R+'/src']
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import combinations
import balance_kits as b
def pair(x,y):
    def moves(sim,stat,mode):
        a,c=x.policy(sim,stat,mode),y.policy(sim,stat,mode)
        return [*a,*c] if mode=='defend' or not a else [*a[:-1],*c,a[-1]]
    return replace(x,name=f'{x.name} + {y.name}',skills=tuple(dict.fromkeys((*x.skills,*y.skills))),policy=moves,meals=max(x.meals,y.meals))
def go(a):
    rules,names,runs=a; ks=[next(k for k in b.KITS if k.name==n) for n in names]
    k=ks[0] if len(ks)==1 else pair(*ks)
    return b.measure(rules,k,runs)
def paths(rules,k): return [t.id for t in rules.data.own_things if set(t.skills)&set(k.skills)]
if __name__=='__main__':
    n1,n2=int(sys.argv[2]),int(sys.argv[3]); rules=b.bench.load_rules()
    joined={s.id for s in rules.data.skills if s.joins}
    ks=[k for k in b.KITS if k.path and len(paths(rules,k))==1 and not joined&set(k.skills)]
    key=lambda r:(r['elite'],r['offense'])
    with ProcessPoolExecutor(4) as p:
        rows=dict(zip([k.name for k in ks],p.map(go,[(rules,(k.name,),n1) for k in ks])))
        best={}
        for k in ks:
            i=paths(rules,k)[0]
            if i not in best or key(rows[k.name])>key(rows[best[i].name]): best[i]=k
        rank=sorted(best,key=lambda i:key(rows[best[i].name]),reverse=True)
        for n,i in enumerate(rank): r=rows[best[i].name]; print(n+1,i,'|',best[i].name,f"elite {r['elite']:.3f} minions {r['minions']:.3f} offense {r['offense']:.2f}",flush=True)
        print('paths with no kit:',{t.id for t in rules.data.own_things}-set(best))
        jobs=[(best[i].name,best[j].name) for i,j in combinations(rank[:10],2)]
        out=list(p.map(go,[(rules,o,n2) for x,y in jobs for o in ((x,y),(y,x))]))
        for (x,y),r,s in sorted(zip(jobs,out[::2],out[1::2]),key=lambda t:-max(t[1]['elite'],t[2]['elite'])):
            m=max(r,s,key=key); print(f"{m['elite']:.2f} (other order {min(r['elite'],s['elite']):.2f}) minions {m['minions']:.2f} standard {m['standard']:.2f} off {m['offense']:.2f} def {m['defense']:.1f} sus {m['sustain']:.2f} | {x} + {y}")
