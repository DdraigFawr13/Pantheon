"""Page with the proposed list. python3 gen.py <out.html> <own200.txt> <join200.txt> <tal200.txt> <paths200.txt>"""
import sys,re,html,collections
FIN='''Guild Wars 2 and Genshin Impact also have automatic reactions: strike a foe marked by one affinity with another, and something extra happens. I tried them with 20 pairs of affinities. Our fights are too short for it. In 400 simulated fights against an ordinary foe there were 83 reactions, and only 7 came before the fight was over. Against an elite it was 161 in 400, with 44 before the end. So I recommend skills you choose to use instead. This would change if foes lived longer.'''
from design import OWN,JOIN,TAL,STATE,OLD,JN,TN
from concepts3 import P3,J3
ALL=JOIN+J3
e=html.escape; R={'C':'Common','U':'Uncommon'}
row=re.compile(r'^(.+?)\s{1,}(\d\.\d\d)\s+([\d.]+) ([\d.]+) ([\d.]+) \|\s*(\d+)%\s*(\d+)%\s*(\d+)%')
def read(p): return {m[1].strip():[float(x) for x in m.groups()[1:]] for l in open(p) if (m:=row.match(l))}
own,join,tal,paths=map(read,sys.argv[2:6]); ID=dict(Water='tide'); 
H=dict(Flame='#d4502a',Frost='#5aa9d6',Water='#2f6fb5',Storm='#8a6fd1',Wind='#6fb3a4',Stone='#8b8378',Iron='#6b7480',Growth='#4f9a4a',Beast='#a8703a',Light='#d9a821',Shadow='#5b4a78',Life='#d46a86',Death='#7d8a6a',Mind='#b05bb0',Song='#d67f3c',Binding='#9a4a4a',Space='#3f4fa8',Blood='#a81f35',Spirit='#5fa0a0')
dot=lambda a:f'<i style="background:{H[a]}"></i>'
def bar(a,b): return f'<div class="win"><span>Wins against an elite</span><p><q><b style="width:{a:.0f}%"></b></q><u>{a:.0f}% today</u></p><p class="n"><q><b style="width:{b:.0f}%"></b></q><u>{b:.0f}% with this</u></p></div>'
def mates(a): return ', '.join(f'{n} ({" and ".join(p)})' for p,n,_,_ in ALL if a in p)
o=''
def second(a):
    if a not in P3: return '<p class="dim">One path only.</p>'
    t,rule,why,sk,meet=P3[a]; v=[x for k,x in paths.items() if k.startswith(a.lower()+': ')]
    return f'<div class="two"><h4>Second path: {e(t)}</h4><p>{e(rule)}</p><ul>'+''.join(f'<li><strong>{e(n)}</strong> <span>{R[r]} · {k}</span><p>{e(x)}</p></li>' for n,r,k,x in sk)+f'</ul><p class="why">{e(why)}</p><p><b>With both paths:</b> {e(meet)}</p><p class="dim">Elite wins: {v[0][-1]:.0f}% on this path alone, {v[1][-1]:.0f}% with both, before the line above.</p></div>'
for a,(t,rule,src,sk) in OWN.items():
    i=ID.get(a,a.lower()); x=own[i.upper()+' today'][6-0-1+0] if 0 else own[i.upper()+' today'][-1]
    y=next(v[-1] for k,v in own.items() if k.startswith(i+': '))
    o+=f'<section class="aff" data-a="{a}"><h3>{dot(a)}{a}<em class="{STATE[a][:3]}">{STATE[a]}</em></h3><h4>{e(t)}</h4><p>{e(rule)}</p><ul>'+''.join(f'<li><strong>{e(n)}</strong> <span>{R[r]} · {k}</span><p>{e(x_)}</p></li>' for n,r,k,x_ in sk)+f'</ul>'+(f'<p class="why">{e(src)}</p>' if a in OLD else '')+f'{bar(x,y)}{second(a)}<p class="dim">Joined skills: {e(mates(a))}.'+(f'<br>Was: {e(OLD[a][0])}. {e(OLD[a][1])}' if a in OLD else f'<br>From: {e(src)}.')+'</p></section>'
j=''
jk=list(join)
for idx,(p,n,k,t) in enumerate(JOIN):
    b,c=join[jk[2*idx]],join[jk[2*idx+1]]
    j+=f'<li data-a="{" ".join(p)}"><strong>{e(n)}</strong> <span>{dot(p[0])}{p[0]} + {dot(p[1])}{p[1]} · {k}</span><p>{e(t)}</p><small>{"Reworded to fit the new ideas; the numbers are from before. " if n in JN else ""}Elite wins {b[-1]:.0f}% without it, {c[-1]:.0f}% with it. Offense {b[0]:.2f} to {c[0]:.2f}.</small></li>'
for p,n,k,t in J3: j+=f'<li data-a="{" ".join(p)}"><strong>{e(n)}</strong> <span>{dot(p[0])}{p[0]} + {dot(p[1])}{p[1]} · {k}</span><p>{e(t)}</p><small>New, not tried yet.</small></li>'
D=collections.defaultdict(dict)
for k,v in tal.items(): b,t=k.rsplit(' -',1); D[t][b]=v
def tl(key):
    if not key: return 'Not tried yet: it acts on costs, waits or outside fights.'
    base=D['none']; d=[v[-1]-base[b][-1] for b,v in D[key].items()]
    return f'Against an elite: {sum(d)/len(d):+.1f} points on average, from {min(d):+.0f} to {max(d):+.0f}, over {len(d)} kits.'+(' Tried with healing forced every time; as a choice it should cost nothing.' if key=='wrongway' else '')
T=''.join(f'<li><strong>{e(n)}</strong> <span>{s}</span><p>{e(t)}</p><small>{tl(k)}</small></li>' for n,s,t,k in TAL)
n=sum(len(v[3]) for v in OWN.values())+sum(len(v[3]) for v in P3.values())
wheel=''; import math
P={a:(180+140*math.sin(2*math.pi*q/19),180-140*math.cos(2*math.pi*q/19)) for q,a in enumerate(OWN)}
for p,nm,_,_ in ALL:
    (x1,y1),(x2,y2)=P[p[0]],P[p[1]]; wheel+=f'<path d="M{x1:.0f} {y1:.0f}Q180 180 {x2:.0f} {y2:.0f}"/>'
for a,(x,y) in P.items():
    dx=(x-180)/140; an='middle' if abs(dx)<.25 else 'start' if dx>0 else 'end'
    wheel+=f'<circle cx="{x:.0f}" cy="{y:.0f}" r="9" fill="{H[a]}"/><text x="{x+dx*15:.0f}" y="{y+5+(y-180)/140*14:.0f}" text-anchor="{an}">{a}</text>'
open(sys.argv[1],'w').write(f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Affinities of their own</title>
<meta name="claude:search" content="The list for the Pantheon game: one thing that belongs only to each affinity, skills built on it, skills that join two affinities, and Talents that bend them. Shows simulated win rates for each. Has a filter by affinity. Also a skill catalogue or combo list.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Alegreya:wght@600;700&family=Alegreya+Sans:wght@400;500;700&display=swap">
<style>:root{{color-scheme:light dark;--bg:light-dark(#fff,#15121c);--ink:light-dark(#1d1728,#ece8f4);--dim:light-dark(#625a70,#a9a1b8);--line:light-dark(#e2deea,#332d40);--top:light-dark(#35284f,#241b38);--old:light-dark(#cdc5da,#4a4260);--new:light-dark(#b98a00,#f4c95d)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:var(--bg);color:var(--ink);font:17px/1.45 "Alegreya Sans",system-ui,sans-serif;overflow-x:clip}}
header{{background:var(--top);color:#fff}}header,.band{{padding:28px max(5vw,16px)}}.hero{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:8px 40px;align-items:center;max-width:1240px}}
h1,h2,h3{{font-family:Alegreya,Georgia,serif;line-height:1.1;margin:0}}h1{{font-size:clamp(32px,6vw,46px)}}h2{{font-size:28px}}h3{{font-size:23px;display:flex;align-items:center;gap:9px}}h4{{margin:4px 0 0;font-size:18px}}
i{{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:4px}}h3 i{{width:16px;height:16px;margin:0}}
svg{{width:100%;max-width:440px;margin:auto;display:block}}svg path{{fill:none;stroke:#f4c95d;stroke-width:1.6;opacity:.8}}svg text{{fill:#fff;font-size:14px}}
nav{{display:flex;flex-wrap:wrap;gap:4px 20px}}nav a{{color:#fff;min-height:44px;display:flex;align-items:center}}
select{{font:inherit;min-height:44px;margin-left:8px;padding:0 10px;border-radius:8px;border:1px solid #fff8;background:var(--bg);color:var(--ink)}}
.band+.band{{border-top:1px solid var(--line)}}.band>p{{margin:4px 0 0;max-width:68ch;color:var(--dim)}}.grid,.band>ul{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,320px),1fr));gap:28px 36px;margin-top:22px;max-width:1240px}}
.aff{{border-top:1px solid var(--line);padding-top:14px}}.aff p{{margin:3px 0 0}}ul{{list-style:none;margin:0;padding:0}}.aff li{{margin-top:10px}}li strong{{font-size:18px}}li span,small,.dim{{color:var(--dim);font-size:15px}}li p{{margin:2px 0 0}}.dim{{margin-top:8px!important}}.two{{margin-top:16px;padding:12px 14px;border-radius:10px;background:light-dark(#f6f3fa,#1f1a2a)}}
.win{{margin-top:12px;font-size:14px}}.win span{{color:var(--dim)}}.win p{{display:grid;grid-template-columns:minmax(0,1fr) 92px;align-items:center;gap:8px}}.win q{{quotes:none;background:var(--line);border-radius:3px}}.win b{{display:block;height:10px;border-radius:3px;background:var(--old)}}.win .n b{{background:var(--new)}}.win u{{text-decoration:none;white-space:nowrap}}
em{{font:500 14px 'Alegreya Sans',sans-serif;padding:2px 9px;border-radius:9px;border:1px solid var(--line);color:var(--dim)}}em.new{{background:var(--new);color:#1d1728;border:0}}.why{{margin-top:10px!important;font-weight:500}}[hidden]{{display:none!important}}</style></head><body>
<header><div class="hero"><div><h1>Affinities of their own</h1><p>You approved all of this on December 23, and it is being built, two affinities at a time. Wind’s momentum is in the game already. {len(P3)} of the 19 also get a second path. {n} new skills in all, {len(ALL)} that join two affinities (the gold lines), and {len(TAL)} Talents that bend the rules.</p>
<nav><a href="#own">Own things</a><a href="#joined">Joined skills</a><a href="#talents">Talents</a><a href="#finishers">What fell short</a></nav><label>Affinity<select id="pick"><option value="">All</option>{"".join(f"<option>{a}</option>" for a in OWN)}</select></label></div>
<svg viewBox="-45 0 450 365" role="img" aria-label="The 19 affinities in a ring, with a line for each joined skill">{wheel}</svg></div></header>
<section class="band" id="own"><h2>One or two paths each</h2><p>Numbers come from a rough copy of the fight engine: 200 fights a kit at level 5, with moves I scripted. Your play will differ. Each one is tuned as it is built, so numbers will change. You carry two paths into a fight and can swap them at a full rest. A second path opens once you know two skills of the first.</p><div class="grid">{o}</div></section>
<section class="band" id="joined"><h2>Joined skills</h2><p>You need both affinities awake. All are Uncommon with a wait of 3 turns. The idea comes from the crafted books in Divinity: Original Sin 2 and the dual techs in Chrono Trigger. “Offense” is how fast the kit brings foes down; higher is faster.</p><ul>{j}</ul></section>
<section class="band" id="talents"><h2>Talents that bend it</h2><p>From plain boosts to odd ones, after The Path of Ascension. “A step” is 1 cold, 1 portal, 1 momentum and so on. The numbers are from the first set of ideas.</p><ul>{T}</ul></section>
<section class="band" id="finishers"><h2>What fell short</h2><p>@@FIN@@</p></section>
<script>{{const p=document.getElementById('pick');p.addEventListener('change',()=>document.querySelectorAll('[data-a]').forEach(x=>x.hidden=p.value&&!x.dataset.a.split(' ').includes(p.value)))}}</script></body></html>'''.replace('@@FIN@@',FIN))
