"""Print the proposed lists as markdown for docs/specs/affinity-own.md."""
from design import JOIN, OWN, TAL
print("| Affinity | Its own thing | The rule | New skills |\n|---|---|---|---|")
for a, (t, rule, _, sk) in OWN.items():
    print(f"| {a} | {t} | {rule} | " + "<br>".join(f"**{n}** ({r}, {k}): {x}" for n, r, k, x in sk) + " |")
print("\n### Joined skills\n\n| Affinities | Skill | Form | What it does |\n|---|---|---|---|")
for p, n, k, x in JOIN:
    print(f"| {' + '.join(p)} | {n} | {k} | {x} |")
print("\n### Talents\n\n| Talent | Sort | What it does | In the test copy |\n|---|---|---|---|")
for n, s, x, k in TAL:
    print(f"| {n} | {s} | {x} | {k or 'not tried'} |")
