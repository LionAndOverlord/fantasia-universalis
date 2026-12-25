"""Choose raw materials before placing countries, without changing mapdata.locations().

    python tools/raw_goods.py --seed 1
"""
import argparse
import math
from collections import Counter, defaultdict
from heapq import nsmallest

import content
from rng import Rng

FIELDS = ("topography", "vegetation", "climate")


def weight(rule, place):
    """Zero means forbidden. Otherwise the four preferences multiply."""
    for field, values in rule.get("only", {}).items():
        if place[field] not in values:
            return 0
    for field, values in rule.get("exclude", {}).items():
        if place[field] in values:
            return 0
    w = rule["coast"] if place["coast"] else 1
    for field in FIELDS:
        w *= rule[field].get(place[field], 1)
    if not 0 < w < math.inf:
        raise ValueError("use positive raw goods weights and only/exclude for limits")
    return w


def _targets(land, data):
    rules = data["goods"]
    vanilla = Counter(p["goods"] for p in land.values())
    unknown = vanilla.keys() - rules.keys()
    if unknown:
        raise ValueError(f"unknown raw goods: {sorted(unknown)}")
    # A test map or a piece of the world has its own mix of goods.
    if len(land) != data["reference_size"]:
        return Counter({g: vanilla[g] for g in rules if g in vanilla})
    counts = {g: r["count"] for g, r in rules.items()}
    if any(n < 0 for n in counts.values()) or not sum(counts.values()):
        raise ValueError("raw goods counts must be non-negative with a positive sum")
    # Largest remainders let a modder tune one count without balancing the others.
    total = sum(counts.values())
    shares = {g: n * len(land) / total for g, n in counts.items()}
    targets = {g: int(n) for g, n in shares.items()}
    left = len(land) - sum(targets.values())
    for g in sorted(targets, key=lambda g: targets[g] - shares[g])[:left]:
        targets[g] += 1
    return +Counter(targets)


def _make_room(good, weights, out, seen):
    """Move a previously placed good, possibly along a chain, to free a legal spot."""
    seen.add(good)
    for loc, w in weights.items():
        if loc not in out and w[good]:
            out[loc] = good
            return True
    for loc, other in out.items():
        if other not in seen and weights[loc][good] and _make_room(other, weights, out, seen):
            out[loc] = good
            return True
    return False


def _place(rng, counts, weights):
    """Weighted sampling without replacement, giving the tightest limits first pick."""
    out = {}

    def priority(g):
        scores = [w[g] for w in weights.values() if w[g]]
        available = len(scores)
        if available < counts[g]:
            raise ValueError(f"{g} needs {counts[g]} places, only {available} are legal")
        if available == len(weights):
            # Among unrestricted goods, favour narrow habitats (e.g. fish).
            return (1, math.fsum(scores) / max(scores))
        return (0, available / counts[g])

    for g in sorted(counts, key=priority):
        # Independent exponential waiting times. The faster a place's clock, the
        # more likely it is to be among the first count[g] to ring.
        ranked = ((-math.log1p(-rng.random()) / w[g], loc)
                  for loc, w in weights.items() if loc not in out and w[g])
        chosen = nsmallest(counts[g], ranked)
        for _, loc in chosen:
            out[loc] = g
        for _ in range(counts[g] - len(chosen)):
            if not _make_room(g, weights, out, set()):
                raise ValueError(f"no legal assignment for {g} with these counts")
    return out


def _mix(rng, land, weights, out, bonus):
    """Trade pairs, keeping totals exact while making small districts."""
    names = list(weights)

    def gain(a, b, old, new):
        # A shared border between the two being swapped cannot change.
        return sum((out[n] == new) - (out[n] == old)
                   for n in land[a]["neighbours"] if n != b and n in out)

    for _ in range(6 * len(names)):
        a, b = rng.pick(names), rng.pick(names)
        x, y = out[a], out[b]
        if x == y or not weights[a][y] or not weights[b][x]:
            continue
        # Metropolis step: give a small bonus for each extra matching border.
        ratio = weights[a][y] * weights[b][x] / (weights[a][x] * weights[b][y])
        if rng.chance(ratio * bonus ** (gain(a, b, x, y) + gain(b, a, y, x))):
            out[a], out[b] = y, x


def _feed_regions(rng, land, weights, out, food):
    """Trade for food only from regions that can spare it. Round half up."""
    regions = defaultdict(list)
    for loc in weights:
        regions[land[loc]["region"]].append(loc)
    surplus = {}
    for region, places in regions.items():
        before = sum(land[k]["goods"] in food for k in places)
        floor = (before + 1) // 2 if len(places) >= 30 else 0
        surplus[region] = sum(out[k] in food for k in places) - floor
    if all(n >= 0 for n in surplus.values()):
        return
    donors = sorted((k for k in weights if out[k] in food), key=lambda k: rng.random())
    for region, places in regions.items():
        if surplus[region] >= 0:
            continue
        for a in sorted(places, key=lambda k: rng.random()):
            if out[a] in food:
                continue
            for b in donors:
                source = land[b]["region"]
                if surplus[source] <= 0 or out[b] not in food or not weights[a][out[b]]:
                    continue
                displaced = out[a]
                out[a] = out.pop(b)
                if weights[b][displaced]:
                    out[b] = displaced
                # A donor may be unsuitable for the outgoing good. Try a chain
                # of non-food trades, so no other region loses food in the process.
                elif not _make_room(displaced, weights, out, food.copy()):
                    out[b], out[a] = out[a], displaced
                    continue
                surplus[source] -= 1
                surplus[region] += 1
                break
            if surplus[region] == 0:
                break
        if surplus[region] < 0:
            raise ValueError(f"cannot meet food floor in {region} with legal swaps")


def assign(seed, land):
    """Return {location: good} for ownable land only. No writes to land or disk."""
    data = content.load("raw_goods")
    rules = data["goods"]
    rng = Rng(seed, "raw goods")
    counts = _targets(land, data)
    # The same terrain occurs many times. Share its score table between locations.
    scores, weights = {}, {}
    for name in sorted(land):
        p = land[name]
        key = (p["topography"], p["vegetation"], p["climate"], p["coast"])
        if key not in scores:
            scores[key] = {g: weight(rules[g], p) for g in counts}
        weights[name] = scores[key]
    out = _place(rng, counts, weights)
    _mix(rng, land, weights, out, data["neighbour_bonus"])
    _feed_regions(rng, land, weights, out, set(data["food"]))
    return {k: out[k] for k in weights}


def report(land, made, *, all_goods=False):
    """Show the leading goods plus gold and wool, as shares of each terrain or climate."""
    lines = ["Shares in % (generated / vanilla)" + ("" if all_goods else ", top three plus gold and wool")]
    for field in ("topography", "climate"):
        lines.append(field.upper())
        groups = defaultdict(list)
        for k, p in land.items():
            groups[p[field]].append(k)
        for value, keys in sorted(groups.items()):
            n = len(keys)
            before = Counter(land[k]["goods"] for k in keys)
            after = Counter(made[k] for k in keys)
            if all_goods:
                goods = sorted(before.keys() | after.keys())
            else:
                goods = [g for g, _ in after.most_common(3)]
                goods += [g for g in ("goods_gold", "wool") if g not in goods]
            row = "  ".join(f"{g} {100*after[g]/n:.1f}/{100*before[g]/n:.1f}" for g in goods)
            lines.append(f"  {value} ({n})  {row}")
    return "\n".join(lines)


if __name__ == "__main__":
    import mapdata
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--all", action="store_true", help="compare every good in each group")
    args = parser.parse_args()
    land = mapdata.locations()
    print(report(land, assign(args.seed, land), all_goods=args.all))
