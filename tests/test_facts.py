import copy

import pytest

import facts

LAND = {"topography": "hills", "vegetation": "woods", "climate": "oceanic", "goods": "iron", "coast": False, "x": 1, "y": 1,
        "landmass": 9, "region": "here", "straits": []}
PLACES = {"a": {**LAND, "neighbours": ["b"]}, "b": {**LAND, "neighbours": ["a", "c"], "coast": True}, "c": {**LAND, "neighbours": ["b"]}}
COUNTRY = {"race": "orc", "people": 2, "faith": "f1", "rank": "rank_county", "government": {"type": "monarchy"}}
DATA = {
    "seed": 1, "years": 1000, "save_date": "100.1.1", "awake": {"f1_h": "1050.1.1"},
    "countries": {"X01": {**COUNTRY, "old_tag": "X01", "capital": "a", "founded_at": "a"},
                  "N01": {**COUNTRY, "old_tag": "AAA00", "capital": "b", "founded_at": "b"},
                  "N02": {**COUNTRY, "old_tag": "AAA01", "capital": "c", "founded_at": "c"}},
    "locations": {k: {"pops": [["peasants", 10, "orc", "f1", 0, 2], ["nobles", 5, "elf", "f1", 0, 1]], "good": "iron",
                      "rank": "town" if k == "a" else "rural_settlement", "owner": o}
                  for k, o in [("a", "X01"), ("b", "N01"), ("c", "N02")]},
    "events": [[1, 1, 1, "SPAWN", "X01", "", "a", "start"], [20, 1, 1, "SPAWN", "AAA00", "X01", "c", "daughter"],
               [30, 1, 1, "WAR_START", "AAA00", "X01", "a", ""], [50, 1, 1, "HERESY", "f1_h", "f1", "", ""],
               [50, 1, 1, "CONVERT", "X01", "f1_h", "a", "f1"], [60, 1, 1, "SPAWN", "AAA00", "X01", "b", "overseas"]]}
FAITH = {"pantheon": "p", "head": "g", "gods": ["g"], "lifestyle": "horde", "heresy": None, "kind": "active", "parent": None}


@pytest.fixture
def made(monkeypatch):
    world = {"faiths": [{**FAITH, "id": "f1"}, {**FAITH, "id": "f1_h", "kind": "heresy", "parent": "f1"},
                        {**FAITH, "id": "f1_a", "kind": "successor", "parent": "f1"}],
             "gods": [{"id": "g", "name": {"en": "G", "ru": "Г"}, "female": True, "aspects": ["war"], "budget": 1}],
             "pantheons": [{"id": "p", "gods": ["g"]}]}
    monkeypatch.setattr(facts.mapdata, "locations", lambda: PLACES)
    monkeypatch.setattr(facts.simworld, "load", lambda seed: (world, [{"tag": "X01", "race": "orc", "faith": "f1"}]))
    monkeypatch.setattr(facts.placenames, "make", lambda data: ({k: {"en": k, "ru": k} for k in PLACES}, {}))
    return lambda data=DATA: facts.make(copy.deepcopy(data))


def test_a_tag_that_is_used_twice_is_two_countries(made):
    c = made()["countries"]
    assert [(k, v["tag"], v["alive"], v["parent"]) for k, v in c.items()] == [
        ("c1", "X01", True, None), ("c2", "AAA00", False, "c1"), ("c3", "N01", True, "c1"), ("c4", "N02", True, None)]
    assert c["c2"]["wars_begun"] == 1 and c["c3"]["wars_begun"] == 0
    assert c["c3"]["born"] == [1060, 1, 1]
    assert c["c4"]["why"] == "other" and c["c4"]["born"] is None


def test_a_country_that_took_the_tag_of_a_dead_one_without_a_line(made):
    """Its first ruler is much younger than the line, and it began in another place."""
    data = copy.deepcopy(DATA)
    terms = {"type": "monarchy", "terms": [{"character": "x", "start": "1090.2.3", "end": None, "number": 1}]}
    data["countries"]["N01"] |= {"government": terms, "founded_at": "c"}
    c = made(data)["countries"]
    assert not c["c3"]["alive"] and c["c4"]["tag"] == "N01" and c["c4"]["why"] == "other"
    assert c["c4"]["born"] == [1090, 2, 3] and c["c4"]["parent"] is None and c["c4"]["founded_at"] == "c"
    data["countries"]["N01"]["founded_at"] = "b"        # the same place: an old country that lost the names of its first rulers
    assert made(data)["countries"]["c3"]["alive"]


def test_what_a_country_is_like(made):
    c = made()["countries"]["c3"]
    assert (c["people"], c["lifestyle"], c["share_of_main_people"], c["neighbours"]) == ("orc_2", "horde", 0.67, ["c1", "c4"])
    assert c["land"]["topography"] == {"hills": 1} and c["land"]["goods"] == {"iron": 1} and c["land"]["coast"] == 1


def test_peoples(made):
    p = made()["peoples"]
    assert set(p) == {"orc_2", "elf_1"} and p["orc_2"]["countries"] == 3 and p["orc_2"]["in_towns"] == 0.33


def numbered():
    """The same world with the numbers of countries and the lives of peoples; slot orc_2 was used twice."""
    data = copy.deepcopy(DATA)
    data["peoples"] = [
        {"slot": "orc_2", "born": [1, 1, 1], "parent": None, "home": "a", "ended": [40, 1, 1], "into": 1},
        {"slot": "orc_1", "born": [1, 1, 1], "parent": None, "home": "c", "ended": [90, 1, 1], "into": None},
        {"slot": "orc_2", "born": [50, 1, 1], "parent": 1, "home": "b"}]
    life = {"faith": "f1", "people": "orc_2"}
    data["lives"] = {
        "1": {**life, "tag": "X01", "born": [1, 1, 1], "why": "start", "parent": None, "capitals": [[[1, 1, 1], "c"], [[9, 1, 1], "a"]]},
        "2": {**life, "tag": "AAA00", "born": [20, 1, 1], "why": "daughter", "parent": 1, "capitals": [[[20, 1, 1], "c"]],
              "ended": [55, 1, 1], "how": "military", "by": 1, "last_people": "orc_1", "last_capital": "b", "most": 7},
        "3": {**life, "tag": "AAA00", "born": [60, 1, 1], "why": "overseas", "parent": 1, "capitals": [[[60, 1, 1], "b"]]},
        "4": {**life, "tag": "AAA01", "born": [70, 1, 1], "why": "other", "parent": None, "capitals": [[[70, 1, 1], "c"]]}}
    for tag, n in [("X01", 1), ("N01", 3), ("N02", 4)]:
        data["countries"][tag]["life"] = n
    data["events"] = [
        [1, 1, 1, "SPAWN", "X01", "", "c", "start 1 orc_2 f1"], [20, 1, 1, "SPAWN", "AAA00", "X01", "c", "daughter 2 orc_2 f1"],
        [30, 1, 1, "WAR_START", "AAA00", "X01", "a", ""], [55, 1, 1, "END", "AAA00", "X01", "b", "military 2 orc_1 7"],
        [60, 1, 1, "SPAWN", "AAA00", "X01", "b", "overseas 3 orc_2 f1"], [65, 1, 1, "WAR_START", "AAA00", "X01", "a", ""]]
    return data


def test_countries_with_numbers(made):
    c = made(numbered())["countries"]
    assert [(v["tag"], v["alive"], v["parent"], v["wars_begun"]) for v in c.values()] == [
        ("X01", True, None, 0), ("AAA00", False, "c1", 1), ("N01", True, "c1", 1), ("N02", True, None, 0)]
    assert c["c1"]["founded_at"] == "c" and c["c1"]["capital"] == "a" and c["c1"]["capitals"][1] == [[1009, 1, 1], "a"]
    assert (c["c2"]["ended"], c["c2"]["how"], c["c2"]["by"], c["c2"]["most"], c["c2"]["capital"]) == ([1055, 1, 1], "military", "c1", 7, "b")
    assert c["c2"]["first_people"] == "orc_2.1" and c["c2"]["people"] == "orc_1.1"      # the slots as they were then
    assert c["c3"]["first_people"] == c["c3"]["people"] == "orc_2"


def test_a_slot_that_is_used_twice_is_two_peoples(made):
    p = made(numbered())["peoples"]
    assert set(p) == {"orc_2.1", "orc_1.1", "orc_2", "elf_1"}
    assert p["orc_2"]["parent"] == "orc_1.1" and p["orc_2"]["home"] == "b" and p["orc_2"]["population"] == 30
    assert p["orc_2.1"]["into"] == "orc_1.1" and p["orc_1.1"]["into"] is None and not p["orc_1.1"]["alive"]


def test_a_world_from_before_the_peoples(made):
    old = copy.deepcopy(DATA)
    for v in old["locations"].values():
        v["pops"] = [p[:5] for p in v["pops"]]
    for c in old["countries"].values():
        del c["people"]
    assert made(old)["countries"]["c1"]["people"] == "orc_1" and set(made(old)["peoples"]) == {"orc_1", "elf_1"}


def test_faiths(made):
    f = made()["faiths"]
    assert f["f1_h"]["born"] == [1050, 1, 1] and f["f1_h"]["place"] == "a" and f["f1_h"]["from"] == "f1"
    assert [f[k]["awake"] for k in ("f1", "f1_h", "f1_a")] == [True, True, False] and f["f1"]["countries"] == 3


def test_every_place_in_use_is_described(made):
    assert set(made()["places"]) == {"a", "b", "c"}
