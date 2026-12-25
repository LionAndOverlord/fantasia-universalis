from copy import deepcopy

import pytest

import checks
import spawns
import world_report
import worldfiles
import worldgen

SEEDS = range(1, 101)


@pytest.fixture(scope="module")
def worlds():
    return [worldgen.make_world(seed) for seed in SEEDS]


def test_faiths_follow_the_rules(worlds):
    for w in worlds:
        assert checks.check_faiths(w) == [], w["seed"]


def test_every_lifestyle_is_used(worlds):
    count = {}
    for w in worlds:
        for f in w["faiths"]:
            if f["kind"] == "active":
                count[f["lifestyle"]] = count.get(f["lifestyle"], 0) + 1
    assert len(count) == 6 and min(count.values()) > max(count.values()) / 2


def test_lifestyle_follows_the_aspects():
    def best(*aspects):
        weights = worldgen.lifestyle_weights([{"aspects": aspects}])
        return max(weights, key=weights.get)

    assert best("war", "revenge") == "warriors"
    assert best("fertility", "life") == "farmers"
    assert best("trade", "roads") == "traders"
    assert best("chaos", "wind") == "horde"
    assert best("craft", "order") == "artisans"
    assert best("belief_in_other_gods", "dreams", "memory") == "temple"


def test_the_sides_of_a_schism_are_not_friends(worlds):
    """SPEC 8, phase 3: they go to war. The other faiths of a pantheon keep their opinions."""
    seen = set()
    for w in worlds:
        for one in w["faiths"]:
            for other in w["faiths"]:
                if one is other or one["pantheon"] != other["pantheon"]:
                    continue
                kinds, same_head = {one["kind"], other["kind"]}, one["head"] == other["head"]
                result = worldfiles.opinion(one, other, w["relations"])
                if kinds == {"successor"} and not same_head:
                    enemies = w["relations"][one["head"]][other["head"]] <= -60
                    assert result == ("enemy" if enemies else "negative"), (w["seed"], one["id"], other["id"])
                    seen.add("sides")
                else:
                    assert result == ("negative" if "heresy" in kinds else "kindred"), (w["seed"], one["id"], other["id"])
                    seen.add("one head" if kinds == {"successor"} else "others")
        for p in w["pantheons"]:
            heads = {f["head"] for f in w["faiths"] if f["pantheon"] == p["id"] and f["kind"] == "successor"}
            assert heads == set(p["rift"]) if p.get("rift") else len(heads) <= 1, (w["seed"], p["id"])
    assert seen == {"sides", "one head", "others"}


def test_opinions_of_the_sides_follow_their_gods():
    a, b = ({"kind": "successor", "pantheon": "p", "head": h} for h in "ab")
    relations = {"a": {"b": -80}, "b": {"a": 30}}               # relations may be one-sided (SPEC 4.3)
    assert worldfiles.opinion(a, b, relations) == "enemy"
    assert worldfiles.opinion(b, a, relations) == "negative"


def test_mistakes_are_caught(worlds):
    def broken(change):
        w = deepcopy(worlds[0])
        change(w["faiths"])
        return checks.check_faiths(w)

    assert broken(lambda faiths: faiths.pop())
    assert broken(lambda faiths: faiths[1].update(name=faiths[0]["name"]))
    assert broken(lambda faiths: faiths[0].update(head="god_01" if faiths[0]["head"] != "god_01" else "god_02"))
    assert broken(lambda faiths: next(f for f in faiths if f["kind"] == "successor").update(gods=[]))


def test_the_same_seed_gives_the_same_files(worlds):
    assert worldgen.files(5) == worldgen.files(5)
    assert worldgen.files(5) != worldgen.files(6)


def test_report_names_every_god_and_faith(worlds):
    text = world_report.report(worlds[0], spawns.make_countries(worlds[0]))
    for thing in worlds[0]["gods"] + worlds[0]["faiths"]:
        assert thing["name"]["en"] in text


def test_a_played_world_is_not_overwritten(tmp_path):
    worldgen.write(1, tmp_path)
    (tmp_path / "saves").mkdir()
    worldgen.write(1, tmp_path)                    # the same gods: nothing is lost
    with pytest.raises(SystemExit):
        worldgen.write(2, tmp_path)
