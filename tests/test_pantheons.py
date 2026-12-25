from copy import deepcopy
from itertools import combinations

import pytest

import checks
import worldgen

SEEDS = range(1, 101)


@pytest.fixture(scope="module")
def worlds():
    return [worldgen.make_world(seed) for seed in SEEDS]


def test_pantheons_follow_the_rules(worlds):
    for w in worlds:
        assert checks.check_pantheons(w) == [], w["seed"]
    assert {len(p["gods"]) for w in worlds for p in w["pantheons"]} == {1, 2, 3, 4, 5}


def test_relations_are_varied_and_can_be_one_sided(worlds):
    values = [v for w in worlds for row in w["relations"].values() for v in row.values()]
    assert min(values) < -60 and max(values) > 60
    assert {worldgen.attitude(v) for v in values} == {"enemy", "negative", "neutral", "positive", "kindred"}
    assert any(w["relations"][a][b] >= 0 and w["relations"][b][a] <= -40
               for w in worlds for a, b in combinations(w["relations"], 2))


def test_attitude_limits():
    names = {-60: "enemy", -59: "negative", -20: "negative", -19: "neutral", 19: "neutral", 20: "positive",
             59: "positive", 60: "kindred"}
    assert {v: worldgen.attitude(v) for v in names} == names


def god(*aspects, id="x"):
    return {"id": id, "aspects": list(aspects)}


def test_compatibility_of_aspects():
    assert worldgen.compatibility(god("war"), god("peace")) == -60
    assert worldgen.compatibility(god("war"), god("war")) == 0            # a shared aspect is counted separately
    mixed = worldgen.compatibility(god("war", "names"), god("peace", "roads"))
    assert -60 < mixed < -30                                              # the feud is not drowned by weak feelings


def small_world(n, relation, esoteric=()):
    gods = [{"id": f"g{i}", "esoteric": i in esoteric, "audience": 0.9 - i / 100, "spent": 2} for i in range(n)]
    r = {a["id"]: {b["id"]: relation(i, j) for j, b in enumerate(gods) if i != j} for i, a in enumerate(gods)}
    return gods, r


def test_a_pantheon_holds_at_most_five_friends():
    made = worldgen.make_pantheons(*small_world(14, lambda i, j: 50))
    assert max(len(p["gods"]) for p in made) == 5 and len(made) == 6


def test_one_sided_love_or_an_enemy_inside_prevents_joining():
    assert len(worldgen.make_pantheons(*small_world(8, lambda i, j: 50 if i < j else 0))) == 8
    # g0 and g2 are both friends of g1, but not of each other
    friends = {(0, 1): 60, (1, 2): 40, (0, 2): -30}
    made = worldgen.make_pantheons(*small_world(8, lambda i, j: friends.get((min(i, j), max(i, j)), 5)))
    assert ["g0", "g1"] in [p["gods"] for p in made]


def test_a_lone_esoteric_god_joins_the_pantheon_it_likes_best():
    made = worldgen.make_pantheons(*small_world(8, lambda i, j: 10 if {i, j} == {0, 3} else -40, esoteric=[0]))
    assert [p["gods"] for p in made if "g0" in p["gods"]] == [["g3", "g0"]]


def test_mistakes_are_caught(worlds):
    def broken(change):
        w = deepcopy(next(w for w in worlds if any(g["esoteric"] for g in w["gods"])
                          and any(p["rift"] for p in w["pantheons"])))
        change(w)
        return checks.check_pantheons(w)

    strange = next(g["id"] for g in next(w for w in worlds if any(g["esoteric"] for g in w["gods"]))["gods"]
                   if g["esoteric"])

    def esoteric_head(w):
        next(p for p in w["pantheons"] if strange in p["gods"])["head"] = strange

    assert broken(esoteric_head)
    assert broken(lambda w: w["relations"]["god_01"].update(god_02=101))
    assert broken(lambda w: w["relations"]["god_01"].pop("god_02"))
    assert broken(lambda w: w["pantheons"][0]["gods"].append(w["pantheons"][1]["gods"][0]))
    assert broken(lambda w: next(p for p in w["pantheons"] if p["rift"]).update(rift=[]))
