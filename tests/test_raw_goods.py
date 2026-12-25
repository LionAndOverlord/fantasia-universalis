from collections import Counter, defaultdict
from copy import deepcopy

import pytest

import content
import mapdata
import raw_goods
from paths import GAME_DIR
from rng import Rng


def sample():
    """A strip of five landscapes, with some vanilla sheep even in the mountains."""
    terrain = [("mountains", "sparse"), ("flatland", "grasslands"), ("hills", "woods"),
               ("flatland", "farmland"), ("plateau", "grasslands")]
    goods = ["goods_gold", "wool", "wool", "wheat", "fish", "livestock", "wild_game",
             "iron", "clay", "silver", "fruit", "copper", "horses", "stone", "fur", "legumes"]
    land = {}
    for i in range(1600):
        topo, veg = terrain[i // 320]
        land[str(i)] = dict(topography=topo, vegetation=veg, climate="continental" if i % 3 else "oceanic",
                            coast=i % 4 == 0, region=str(i // 40), goods=goods[i % len(goods)],
                            neighbours=[str((i + d) % 1600) for d in (-1, 1)])
    return land


def check_map(land, made):
    data = content.load("raw_goods")
    assert made.keys() == land.keys()
    assert Counter(made.values()) == Counter(p["goods"] for p in land.values())
    regions = defaultdict(list)
    for k, p in land.items():
        rule = data["goods"][made[k]]
        for field, allowed in rule.get("only", {}).items():
            assert p[field] in allowed, (k, made[k])
        for field, forbidden in rule.get("exclude", {}).items():
            assert p[field] not in forbidden, (k, made[k])
        regions[p["region"]].append(k)
    food = set(data["food"])
    for region, keys in regions.items():
        if len(keys) >= 30:
            assert 2 * sum(made[k] in food for k in keys) >= sum(land[k]["goods"] in food for k in keys), region


def check_bias(land, made):
    def rate(good, topo, veg=None):
        places = [k for k, p in land.items() if p["topography"] == topo and (not veg or p["vegetation"] == veg)]
        return sum(made[k] == good for k in places) / len(places)

    assert rate("goods_gold", "mountains") >= 4 * rate("goods_gold", "flatland") > 0
    assert rate("wool", "flatland", "grasslands") >= 3 * rate("wool", "hills") > 0
    coastal = [p["coast"] for k, p in land.items() if made[k] == "fish"]
    assert 0.65 < sum(coastal) / len(coastal) < 1
    # A random permutation of the very same goods is the no-clustering baseline.
    n = len(made)
    chance = sum(c * (c - 1) for c in Counter(made.values()).values()) / (n * (n - 1))
    pairs = [(a, b) for a, p in land.items() for b in p["neighbours"] if a < b]
    assert sum(made[a] == made[b] for a, b in pairs) / len(pairs) > chance


def test_small_world():
    land = sample()
    original = deepcopy(land)
    one, two = (raw_goods.assign(seed, land) for seed in (1, 2))
    assert one == raw_goods.assign(1, dict(reversed(land.items())))
    assert land == original
    assert sum(one[k] != two[k] for k in land) > len(land) / 2
    for made in (one, two):
        check_map(land, made)
        check_bias(land, made)
        assert all(land[k]["topography"] != "mountains" for k, g in made.items() if g == "wool")
    report = raw_goods.report(land, one)
    assert all(word in report for word in ("vanilla", "mountains", "oceanic", "wool", "goods_gold"))


def test_food_floor_rounds_up_and_keeps_the_donor_fed():
    land = {str(i): dict(region=str(i // 30), topography="flatland", vegetation="grasslands",
                         climate="continental", coast=i >= 30, goods="fish" if i < 29 or i == 30 else "iron",
                         neighbours=[]) for i in range(60)}
    made = raw_goods.assign(3, land)
    check_map(land, made)
    assert sum(made[str(i)] == "fish" for i in range(30)) >= 15


def test_food_can_need_a_three_way_trade():
    # The coastal grassland can donate fish but cannot take lumber in exchange.
    # Move iron there and lumber to the spare forest.
    land = {str(i): dict(region="a" if i < 30 else "b", topography="mountains" if i < 30 else "flatland",
                         vegetation="grasslands" if i == 30 else "forest", climate="continental",
                         coast=i == 30, goods="fish" if i == 0 else "iron" if i == 30 else "lumber",
                         neighbours=[]) for i in range(32)}
    check_map(land, raw_goods.assign(60, land))


def test_impossible_habitat_and_unknown_goods():
    assert raw_goods.assign(1, {}) == {}
    p = sample()["0"]
    for g in ("wool", "unknown"):
        with pytest.raises(ValueError, match=g):
            raw_goods.assign(1, {"somewhere": {**p, "goods": g}})


def test_rules():
    data = content.load("raw_goods")
    rules = data["goods"]
    assert set(data["food"]) <= rules.keys()
    assert len(rules) == 53 and sum(r["count"] for r in rules.values()) == 20893
    limited = {g for g, r in rules.items() if "only" in r or "exclude" in r}
    assert limited == set("wheat millet rice maize potato livestock wool horses olives beeswax lumber wine "
                          "saffron pepper cloves chili cotton sugar tobacco cocoa coffee".split())
    for r in rules.values():
        assert set(r.get("only", {})) | set(r.get("exclude", {})) <= {"topography", "vegetation", "climate"}
        assert r["count"] > 0 and r["coast"] > 0
        for field in ("topography", "vegetation", "climate"):
            assert all(w > 0 for w in r[field].values())


def synthetic_world():
    """All goods and their full counts, on an invented grid. No game files needed."""
    rng = Rng(0, "raw goods test grid")
    data = content.load("raw_goods")
    goods = [g for g, r in data["goods"].items() for _ in range(r["count"])]
    terrain = ["flatland"] * 4 + ["mountains", "hills", "hills", "plateau", "wetlands"]
    cover = ["grasslands", "grasslands", "woods", "woods", "forest", "jungle", "farmland", "desert", "sparse"]
    climate = ["continental", "oceanic", "mediterranean", "tropical", "subtropical",
               "arctic", "arid", "cold_arid", "subpolar", "cold_semi_arid", "hot_semi_arid"]
    land = {}
    for i, g in enumerate(sorted(goods, key=lambda g: rng.random())):
        neighbours = [str(j) for j in (i-145, i-1, i+1, i+145)
                      if 0 <= j < len(goods) and abs(i % 145 - j % 145) <= 1]
        land[str(i)] = dict(region=str(i // 200), topography=rng.pick(terrain), vegetation=rng.pick(cover),
                            climate=rng.pick(climate), coast=rng.chance(0.21), goods=g, neighbours=neighbours)
    return land


def test_all_goods_without_game():
    land = synthetic_world()
    for seed in (1, 2):
        made = raw_goods.assign(seed, land)
        check_map(land, made)
        check_bias(land, made)


@pytest.mark.skipif(not GAME_DIR.exists(), reason="the game is not installed")
def test_real_map():
    land = mapdata.locations()
    vanilla = Counter(p["goods"] for p in land.values())
    assert vanilla == {g: r["count"] for g, r in content.load("raw_goods")["goods"].items()}
    one, two = (raw_goods.assign(seed, land) for seed in (1, 2))
    assert one == raw_goods.assign(1, land)
    assert sum(one[k] != two[k] for k in land) > len(land) / 2
    for made in (one, two):
        check_map(land, made)
        check_bias(land, made)
