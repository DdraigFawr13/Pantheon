"""Check the mix names (D-215): python3 docs/specs/mix-names/check.py, from the repo root.

Counts them and lists any that repeats a name in the game. Names from folders kept from the owner are never
printed: a match there is only counted, with the draft name it hits.
"""

import itertools
import pathlib
import re
import sys

import yaml

HERE = pathlib.Path(__file__).parent
HIDDEN = {"feats", "jobs", "companions", "arcs", "secret", "sealed"}
MAGIC = """azorius dimir rakdos gruul selesnya orzhov izzet golgari boros simic bant esper grixis jund naya
abzan jeskai sultai mardu temur silverquill prismari witherbloom lorehold quandrix""".split()


def norm(name: str) -> str:
    return re.sub("[^a-z]", "", name.lower())


def names(node, out):
    if isinstance(node, dict):
        for key in ("name", "title"):
            if isinstance(node.get(key), str):
                out.append(node[key])
        for value in node.values():
            names(value, out)
    elif isinstance(node, list):
        for value in node:
            names(value, out)
    return out


draft = yaml.safe_load((HERE / "names.yaml").read_text())
listed = yaml.safe_load(pathlib.Path("world/data/affinities.yaml").read_text())
order = listed["basic"] + listed["rare"]
label = {a: listed["names"].get(a, a.title()) for a in order}
pairs = {(a, b): n for a, row in draft["pairs"].items() for b, n in row.items()}
trios = {tuple(k): n for k, n in draft["trios"]}
singles = {a: f"{label[a]} Mage" for a in order}
problems = []
if missing := set(itertools.combinations(order, 2)) ^ set(pairs):
    problems.append(f"pairs missing or out of order: {sorted(missing)}")
if bad := set(trios) - set(itertools.combinations(order, 3)):
    problems.append(f"trios out of order: {sorted(bad)}")
if set(draft["adds"]) != set(order):
    problems.append("adds does not cover every affinity")
all_names = [*pairs.values(), *trios.values(), *singles.values()]
seen = {}
for n in all_names:
    if norm(n) in seen:
        problems.append(f"used twice: {n}")
    seen[norm(n)] = n
    if len(n.split()) > 3:
        problems.append(f"over three words: {n}")
    if any(w.lower() in MAGIC for w in n.split()):
        problems.append(f"Magic's own name: {n}")
for path in sorted(pathlib.Path("world").rglob("*.yaml")) + sorted(pathlib.Path("world").rglob("*.md")):
    text = path.read_text()
    hidden = bool(HIDDEN & set(path.parts))
    if path.suffix == ".yaml":
        for name in names(yaml.safe_load(text), []):
            if norm(name) in seen:
                problems.append(f"{seen[norm(name)]}: already in {'a hidden file' if hidden else path}")
    else:
        for n in all_names:
            if re.search(rf"\b{re.escape(n)}s?\b", text):
                problems.append(f"{n}: capitalised in {'a hidden file' if hidden else path}")
print(f"{len(pairs)} pairs, {len(trios)} trios, {len(singles)} singles, {len(problems)} problems")
print("\n".join(problems))
sys.exit(bool(problems))
