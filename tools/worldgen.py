"""Create the gods and faiths of a world from its seed (SPEC 4).

    python tools/worldgen.py --seed 1 --check-repeat

Writes worlds/<seed>/world.yaml (gods and faiths) and countries.yaml (year 1) for the next tools and
report.md for reading.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from collections import Counter
from itertools import combinations
from pathlib import Path

import yaml

import content
import names
import spawns
import world_report
from paths import ROOT
from rng import Rng

GODS = 14
MAX_ESOTERIC = 4
MAX_PANTHEON = 5
MIN_PANTHEONS = 6                           # 16 faiths need at least 6 pantheons with at most 3 each
FAITHS = (16, 24)
FAITHS_PER_PANTHEON = 3
JOIN = 20                                   # gods with at least this mutual relation join in a pantheon ...
DISLIKE = 0                                 # ... unless two of the members have a mutual relation this low

# Strangeness profiles: how often one is drawn, and the weight of each group of aspects in it.
PROFILES = {
    "mighty": (3, {1: 5, 2: 3, 3: 1}),
    "classical": (3, {1: 1, 2: 5, 3: 2, 4: 1}),
    "mixed": (3, {1: 1, 2: 2, 3: 2, 4: 2, 5: 1}),
    "human": (3, {2: 1, 3: 2, 4: 6, 5: 1}),
    "strange": (2, {3: 1, 4: 2, 5: 8}),
}

TIE_CHANCE = 0.1                            # for each pair of gods
ANTAGONISTS = -10                           # compatibility this low makes two gods antagonists
UNLIKELY_FRIENDS = 0.1                      # for each pair of antagonists
SHARED_ASPECT = 40
SHIFT = 15
WARM, COLD = (20, 50), (-50, -20)
TIES = {"spouses": (2, WARM), "siblings": (3, WARM), "parent": (2, WARM), "friends": (3, WARM),
        "former spouses": (2, COLD), "betrayal": (2, COLD)}


# --- gods ---------------------------------------------------------------------------------------

def draw_aspects(rng, budget, profile):
    """Buy random aspects while there are points for a group that the profile allows."""
    groups = {}
    for a in content.aspects().values():
        groups.setdefault(a["group"], []).append(a)
    left, out = budget, []
    while True:
        weights = {}
        for group, weight in PROFILES[profile][1].items():
            free = [a for a in groups[group] if a["id"] not in out]
            if free and free[0]["price"] <= left + 1e-9:
                weights[group] = weight
        if not weights:
            return out
        group = rng.weighted(weights)
        aspect = rng.pick([a for a in groups[group] if a["id"] not in out])
        out.append(aspect["id"])
        left -= aspect["price"]


def describe_god(aspects, budget):
    """What follows from the aspects of a god."""
    prices = [content.aspects()[a]["price"] for a in aspects]
    strange = sum(p for a, p in zip(aspects, prices) if content.aspects()[a]["group"] == 5)
    return {"spent": round(sum(prices), 2), "audience": round(sum(prices) / len(prices), 3),
            "esoteric": strange > budget / 2 + 1e-9}


def make_gods(seed):
    rng, name_rng = Rng(seed, "gods"), Rng(seed, "god names")
    parts = content.load("names")["gods"]
    gods, taken = [], set()
    while len(gods) < GODS:
        budget = round(min(max(rng.normal(2.5, 0.6), 1), 4), 2)
        profile = rng.weighted({k: weight for k, (weight, _) in PROFILES.items()})
        aspects = draw_aspects(rng, budget, profile)
        facts = describe_god(aspects, budget)
        if facts["esoteric"] and sum(g["esoteric"] for g in gods) == MAX_ESOTERIC:
            continue
        aspects.sort(key=lambda a: (-content.aspects()[a]["price"], content.aspects()[a]["number"]))
        female = name_rng.chance(0.5)
        name = names.make(name_rng, parts, "female" if female else "male", taken)
        taken.add(name["en"])
        gods.append({"id": f"god_{len(gods) + 1:02}", "name": name, "female": female, "budget": budget,
                     **facts, "profile": profile, "aspects": aspects})
    return give_forms(seed, gods)


def give_forms(seed, gods):
    """Most gods look like people. One of each other form in data/god_forms.yaml is chosen by its aspects.

    It draws from a list of random numbers of its own, so nothing else in a world depends on it."""
    rng, data, parts = Rng(seed, "god forms"), content.load("god_forms"), content.load("names")["gods"]
    for g in gods:
        g["form"] = "human"
    forms = [f for f in data if f != "others"]
    for form in forms[:data["others"]]:
        fits = {(g["id"], a): content.aspects()[a]["price"] / g["spent"]
                for g in gods if g["form"] == "human" for a in g["aspects"] if a in data[form]}
        if not fits:
            continue
        chosen, aspect = rng.weighted(fits)
        god = next(g for g in gods if g["id"] == chosen)
        god |= {"form": form, "look": data[form][aspect]}
        if form == "bodiless":
            old = max((e for e in parts["female" if god["female"] else "male"] if god["name"]["en"].endswith(e)), key=len)
            taken = {g["name"]["en"] for g in gods}
            new = [n for e in parts["neuter"] if (n := god["name"]["en"].removesuffix(old) + e) not in taken]
            god |= {"name": {"en": new[0], "ru": names.cyrillic(new[0])}, "female": False}
    return gods


# --- relations ----------------------------------------------------------------------------------

def compatibility(a, b):
    """Average over all pairs of different aspects, from -60 to 40.

    The weight of a pair is the strength of its feeling. In a plain average War against Peace would
    drown among indifferent pairs, and nearly all gods would come out neutral to each other.
    """
    values = [content.compatibility()[x, y] for x in a["aspects"] for y in b["aspects"] if x != y]
    strength = sum(map(abs, values))
    return sum(v * abs(v) for v in values) / strength if strength else 0


def make_relations(seed, gods):
    """(ties, {god: {god: R}}). The outer god is the one who feels."""
    rng = Rng(seed, "relations")
    ties, r, married = [], {g["id"]: {} for g in gods}, set()
    for a, b in combinations(gods, 2):
        ab, ba = a["id"], b["id"]
        base, warmth = compatibility(a, b), {ab: 0, ba: 0}
        tie = None
        if base <= ANTAGONISTS and rng.chance(UNLIKELY_FRIENDS):
            base, tie = 0, "unlikely friends"
            limits = WARM
        elif rng.chance(TIE_CHANCE):
            tie = rng.weighted({k: w for k, (w, _) in TIES.items() if k != "spouses" or not {ab, ba} & married})
            limits = TIES[tie][1]
        if tie:
            if tie == "spouses":
                married |= {ab, ba}
            pair = [ab, ba]
            if tie == "betrayal" and rng.chance(0.5):
                pair.reverse()                                     # the traitor is always the first
            value = rng.integer(*limits)
            for god in pair[1:] if tie == "betrayal" else pair:    # only the betrayed one resents it
                warmth[god] = value
            ties.append({"kind": tie, "gods": pair, "value": value})
        shared = [x for x in a["aspects"] if x in b["aspects"]]
        if shared:
            allies = rng.chance(0.5)
            base += SHARED_ASPECT if allies else -SHARED_ASPECT
            ties.append({"kind": "allies in aspect" if allies else "rivals in aspect", "gods": [ab, ba],
                         "aspects": shared, "value": SHARED_ASPECT if allies else -SHARED_ASPECT})
        for one, other in [(ab, ba), (ba, ab)]:
            value = round(base + warmth[one] + rng.integer(-SHIFT, SHIFT))
            r[one][other] = max(-100, min(100, value))
    order = [g["id"] for g in gods]
    return ties, {a: {b: r[a][b] for b in order if b != a} for a in order}


def attitude(value):
    """The game's opinion between two faiths, from the R of their head gods (SPEC 4.3)."""
    for limit, name in [(-60, "enemy"), (-20, "negative")]:
        if value <= limit:
            return name
    for limit, name in [(60, "kindred"), (20, "positive")]:
        if value >= limit:
            return name
    return "neutral"


# --- pantheons ----------------------------------------------------------------------------------

def make_pantheons(gods, r):
    """Join friendly gods, the warmest pairs first; then settle the esoteric gods left alone."""
    by_id = {g["id"]: g for g in gods}
    mutual = {frozenset(p): min(r[p[0]][p[1]], r[p[1]][p[0]]) for p in combinations(by_id, 2)}

    def led(group):
        return any(not by_id[g]["esoteric"] for g in group)

    groups = [[g] for g in by_id]
    for a, b in sorted(combinations(by_id, 2), key=lambda p: -mutual[frozenset(p)]):
        one = next(g for g in groups if a in g)
        two = next(g for g in groups if b in g)
        if mutual[frozenset((a, b))] < JOIN:
            break
        if (one is two or len(one) + len(two) > MAX_PANTHEON or not led(one + two)
                or any(mutual[frozenset((x, y))] <= DISLIKE for x in one for y in two)
                or led(one) and led(two) and sum(map(led, groups)) <= MIN_PANTHEONS):
            continue
        groups.remove(two)
        one += two
    for lone in [g for g in groups if not led(g)]:
        groups.remove(lone)
        homes = [g for g in groups if led(g) and len(g) < MAX_PANTHEON]
        max(homes, key=lambda g: sum(mutual[frozenset((lone[0], x))] for x in g) / len(g)).extend(lone)

    out = []
    for i, group in enumerate(sorted(map(sorted, groups))):
        leaders = [g for g in group if not by_id[g]["esoteric"]]
        head = max(leaders, key=lambda g: (by_id[g]["audience"], by_id[g]["spent"]))
        # The likeliest schism: the two gods, both able to lead, who get on worst.
        rift = min(combinations(leaders, 2), key=lambda p: min(r[p[0]][p[1]], r[p[1]][p[0]]), default=None)
        out.append({"id": f"pantheon_{i + 1:02}", "head": head,
                    "gods": [head] + [g for g in group if g != head], "rift": list(rift) if rift else []})
    return out


# --- faiths -------------------------------------------------------------------------------------

def lifestyle_weights(gods):
    """How well each lifestyle suits the aspects of these gods; dear aspects count for more."""
    chosen = [content.aspects()[a] for g in gods for a in g["aspects"]]
    total = sum(a["price"] for a in chosen)
    return {key: (sum(a["price"] * style["spheres"].get(a["sphere"], 1) for a in chosen) / total) ** 2
            for key, style in content.load("lifestyles")["lifestyles"].items()}


def make_faiths(seed, gods, r, pantheons):
    rng, name_rng = Rng(seed, "faiths"), Rng(seed, "faith names")
    by_id = {g["id"]: g for g in gods}
    styles, heresies = content.load("lifestyles")["lifestyles"], content.load("heresies")["heresies"]
    used = set()

    def name(word, god):
        used.add((word["en"], god))
        god = by_id[god]["name"]
        return {"en": f"{word['en']} of {god['en']}", "ru": f"{word['ru']} {names.genitive(god['ru'])}"}

    def style_name(style, god):
        return name(name_rng.pick([w for w in styles[style]["faith_names"] if (w["en"], god) not in used]), god)

    total = rng.integer(max(FAITHS[0], len(pantheons)), min(FAITHS[1], FAITHS_PER_PANTHEON * len(pantheons)))
    count = {p["id"]: 1 for p in pantheons}
    while sum(count.values()) < total:      # a god with a wide audience gathers more faiths
        count[rng.weighted({p["id"]: by_id[p["head"]]["audience"] for p in pantheons
                            if count[p["id"]] < FAITHS_PER_PANTHEON})] += 1

    active, dormant = [], []
    for p in pantheons:
        weights = lifestyle_weights([by_id[g] for g in p["gods"]])
        teachings = dict.fromkeys(heresies, 1)
        for style in draw(rng, weights, count[p["id"]]):
            key = f"faith_{len(active) + 1:02}"
            faith = {"id": key, "kind": "active", "parent": None, "pantheon": p["id"], "head": p["head"],
                     "gods": p["gods"], "lifestyle": style, "heresy": None, "name": style_name(style, p["head"])}
            active.append(faith)
            if p["rift"]:                   # the gods part, the way of life stays
                heirs = [(leader, camp, style) for leader, camp in camps(p, r)]
            else:                           # one possible leader: the same gods, other ways of life
                others = {k: w for k, w in weights.items() if k != style}
                heirs = [(p["head"], p["gods"], other) for other in draw(rng, others, 2)]
            for letter, (leader, camp, heir_style) in zip("ab", heirs):
                dormant.append({**faith, "id": f"{key}_{letter}", "kind": "successor", "parent": key, "head": leader,
                                "gods": camp, "lifestyle": heir_style, "name": style_name(heir_style, leader)})
            [teaching] = draw(rng, teachings, 1)
            del teachings[teaching]
            dormant.append({**faith, "id": f"{key}_h", "kind": "heresy", "parent": key, "heresy": teaching,
                            "name": name(heresies[teaching]["name"], p["head"])})
    return active + dormant


def draw(rng, weights, n):
    """n different keys."""
    weights, out = dict(weights), []
    for _ in range(n):
        out.append(rng.weighted(weights))
        del weights[out[-1]]
    return out


def camps(pantheon, r):
    """The two sides of a schism: every other god follows the leader it likes better."""
    a, b = sorted(pantheon["rift"], key=lambda g: g != pantheon["head"])
    sides = {a: [a], b: [b]}
    for god in pantheon["gods"]:
        if god not in sides:
            sides[a if r[god][a] >= r[god][b] else b].append(god)
    return list(sides.items())


# --- the whole world ----------------------------------------------------------------------------

def make_world(seed):
    gods = make_gods(seed)
    ties, relations = make_relations(seed, gods)
    pantheons = make_pantheons(gods, relations)
    return {"seed": seed, "gods": gods, "ties": ties, "relations": relations, "pantheons": pantheons,
            "faiths": make_faiths(seed, gods, relations, pantheons)}


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def files(seed):
    """{file name: contents}"""
    world = make_world(seed)
    countries = spawns.make_countries(world)

    def dump(data, flow):
        head = f"# Made by tools/worldgen.py from seed {seed}. Do not edit.\n"
        return (head + yaml.dump(data, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=flow,
                                 default_flow_style=None)).encode("utf-8")

    return {"world.yaml": dump(world, 120), "countries.yaml": dump(countries, 300),
            "report.md": world_report.report(world, countries).encode("utf-8")}


def write(seed, folder):
    made = files(seed)
    played = any((folder / d).exists() for d in ["saves", "log"])
    if played and any((folder / f).exists() and (folder / f).read_bytes() != made[f]
                      for f in ["world.yaml", "countries.yaml"]):
        raise SystemExit(f"{folder} has a simulated history of other gods; move it away first")
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in made.items():
        (folder / name).write_bytes(data)
    return made


def repeats(seed, made):
    """Make the world again in new processes. The hash seed changes the order of sets between processes."""
    for hash_seed in ["1", "2"]:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, __file__, "--seed", str(seed), "--out", tmp], check=True,
                           stdout=subprocess.DEVNULL, env={**os.environ, "PYTHONHASHSEED": hash_seed})
            if {f.name: f.read_bytes() for f in Path(tmp).iterdir()} != made:
                return False
    return True


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--check-repeat", action="store_true", help="make the world again and compare the files")
    p.add_argument("--out", type=Path, help="instead of worlds/<seed>")
    a = p.parse_args(argv)
    folder = a.out or ROOT / "worlds" / str(a.seed)
    made = write(a.seed, folder)
    world = yaml.safe_load(made["world.yaml"])
    kinds = Counter(f["kind"] for f in world["faiths"])
    print(f"{folder}: {len(world['gods'])} gods, {len(world['pantheons'])} pantheons, {kinds['active']} faiths")
    if a.check_repeat:
        same = repeats(a.seed, made)
        print("OK the same seed gives identical files" if same else "FAILED the files differ")
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
