"""Q9: compare regions where every country shares a race with regions of mixed races.

    python tools/shared_culture.py <save>.eu5 [dense]
"""
import re
import sys
from collections import Counter

import probe_world
from worldread import World

w = World(sys.argv[1])
start = {w.by_tag[c["tag"]]: c for c in (probe_world.dense_world() if "dense" in sys.argv[2:] else probe_world.world())}
group = {i: "shared" if c["shared"] else "mixed" for i, c in start.items()}
size, owned = Counter(group.values()), w.owned()


def pair(a, b):
    x, y = group.get(a), group.get(b)
    return "other" if not x or not y else x if x == y else "across"


print("date", w.date, "countries at start", dict(size))
for g in size:
    alive = [i for i, k in group.items() if k == g and i in owned]
    print(f"{g:7} alive {len(alive)}/{size[g]}, locations {sum(len(owned[i]) for i in alive)}, "
          f"largest {max(len(owned[i]) for i in alive)}")

relations = Counter()
for key, value in w.save["diplomacy_manager"].items():
    for v in value if isinstance(value, list) else [value]:
        if isinstance(v, dict) and "first" in v and "second" in v:
            target = v.get("named_targets") or [{}]
            kind = target[0].get("target", {}).get("object", key) if key == "scripted_mutual" else key
            relations[kind, pair(v["first"], v["second"])] += 1
for union in re.findall(r"\ttype=union\n.*?all_members=\{([\d ]+)\}", w.save.raw("international_organization_manager"), re.S):
    a, b, *_ = map(int, union.split())
    relations["union", pair(a, b)] += 1
for (kind, p), n in sorted(relations.items()):
    print(f"  {kind}: {p} {n}")

changed = [(c["tag"], c["race"], w.cultures.get(w.countries[i].get("primary_culture")), group[i])
           for i, c in start.items() if i in owned]
changed = [c for c in changed if c[2] != "fu_" + c[1]]
print(f"countries that changed their primary race: {len(changed)}", *changed, sep="\n  ")
