"""Kits already in the game, with the new rules off and on. PYTHONPATH=src python oldkits.py <runs>"""
from ownkits import *
from ownkits import ORIG
from pantheon.engine import own as O
IDS={i for c in('heat','icicle','static','tide','height','blade','verse') for i in O.FAM[c]}
KS=[k for k in ORIG if not k.today and set(k.skills)&IDS]
_n=O.newrule
_q=None
def go(a):
    global _q
    if _q is None: _q=bench.load_rules()
    i,on,runs=a; O.newrule=(lambda s,c:True) if on else _n; O.FIN=False; O.settal(None)
    return K.measure(_q,KS[i],runs)
if __name__=='__main__':
    n=int(sys.argv[1]); J=[(i,on,n) for i in range(len(KS)) for on in(0,1)]
    with ProcessPoolExecutor(4) as p: R_=list(p.map(go,J))
    for (i,on,_),r in zip(J,R_): print(f"{KS[i].name+(' NEW' if on else ' now'):34} {r['offense']:.2f} {r['defense']:5.1f} {r['control']:.2f} {r['sustain']:.2f} | "+' '.join(f'{r[f]:4.0%}' for f in K.FIGHTS))
