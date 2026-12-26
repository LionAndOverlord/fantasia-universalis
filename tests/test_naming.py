"""tools/naming.py on a small invented history: twelve by nine places, about seventy countries, five peoples, eight faiths."""
import copy
import json
import random
import re
import subprocess
import sys

import pytest

import content
import names
import naming

LANDS = [("flatland", "farmland", "continental", "wheat"), ("mountains", "sparse", "subpolar", "iron"), ("hills", "forest", "oceanic", "wild_game"),
         ("flatland", "grasslands", "arid", "horses"), ("wetlands", "woods", "oceanic", "clay"), ("plateau", "desert", "arid", "copper"),
         ("flatland", "woods", "mediterranean", "wine"), ("hills", "grasslands", "continental", "wool")]


def history():
    """The facts of a small world. random.Random is enough here: only the input is drawn, never a name."""
    dice, parts = random.Random(7), content.load("names")["races"]
    places, towns = {}, []
    races = ["human", "orc", "goblin", "vampire", "elf"]
    for x in range(12):
        for y in range(9):
            race = parts[races[x * len(races) // 12]]
            while True:
                town = dice.choice(race["start"]) + dice.choice(race["place"])
                if town not in towns:
                    break
            towns.append(town)
            land = dict(zip(["topography", "vegetation", "climate", "good"], dice.choice(LANDS)))
            places[f"p{x}_{y}"] = {"name": {"en": town, "ru": names.cyrillic(town)}, "x": 3000 + 200 * x, "y": 2000 + 200 * y, **land,
                                   "coast": y == 0, "landmass": 1, "region": "r", "people": 10.0, "neighbours": []}
    countries = {}

    def add(place, why="start", born=1, race=None, alive=True, parent=None, **more):
        key = f"c{len(countries)}"
        here, race = places[place], race or races[int(place[1:].split("_")[0]) * len(races) // 12]
        one = {"tag": key, "born": [born, 1, 1], "why": why, "parent": parent, "founded_at": place, "capital": place, "race": race,
               "faith": "faith_01", "alive": alive, "wars_begun": 0}
        if alive:
            one |= {"people": f"{race}_1", "rank": "rank_county", "government": "monarchy", "lifestyle": "farmers", "locations": 2, "population": 30.0,
                    "share_of_main_people": 0.5, "largest_towns": [[place, 12.0], [place, 10.0]], "neighbours": [],
                    "land": {"topography": {here["topography"]: 1.0}, "vegetation": {here["vegetation"]: 1.0}, "climate": {here["climate"]: 1.0},
                             "goods": {here["good"]: 1.0}, "coast": 1.0 if here["coast"] else 0}}
        countries[key] = one | more
        return key

    dead = add("p0_0", alive=False, ended=[90, 1, 1], most=12)
    orcs = add("p3_3", alive=False, ended=[90, 1, 1], most=12)
    lost = add("p2_2", alive=False)
    for i, place in enumerate(p for p in places if dice.random() < 0.5):
        add(place, "start" if i % 3 else "other", 1 if i % 3 else 100 + i)
    old = [k for k, c in countries.items() if c["why"] == "start" and c["alive"]]
    for i, place in enumerate(dice.sample(list(places), 14)):
        add(place, ["daughter", "overseas", "collapse", "control"][i % 4], 200 + i, parent=dice.choice(old))
    marks = {
        "dead": dead, "orcs": orcs, "lost": lost,
        "of the lost": add("p2_3", "daughter", 150, parent=lost),
        "heir": add("p0_0", "other", 200, race="human"),
        "ruins": add("p3_3", "other", 200, race="human"),
        "committee": add("p5_5", "collapse", 210, race="orc", parent=old[0], faith="faith_apostate", government="republic"),
        "blood": add("p8_5", "collapse", 210, race="vampire", parent=old[0], faith="faith_blood"),
        "horde": add("p4_7", "other", 120, race="orc", government="steppe_horde", lifestyle="horde", share_of_main_people=0.95),
        "crown": add("p11_8", "other", 130, race="elf", rank="rank_kingdom", locations=9),
    }
    peoples = {f"{race}_{n}": {"race": race, "born": None if n == 1 else [n * 50, 1, 1], "home": f"p{2 * i}_{3 * n - 1}", "parent": None, "alive": True,
                               "population": 100.0, "in_towns": 0.2, "lifestyles": {"farmers": 0.5}, "faiths": {"faith_01": 1.0}, "countries": 3,
                               "wars_begun": 0} for i, race in enumerate(races) for n in [1, 2]}
    aspects = list(content.aspects())
    gods = {f"god_{i:02}": {"name": {"en": name, "ru": names.cyrillic(name)}, "female": name[-1] == "a", "aspects": aspects[3 * i:3 * i + 3]}
            for i, name in enumerate(["Ostar", "Ostara", "Sharia", "Zarim"], 1)}

    def faith(head, n, kind="active", parent=None, heresy=None, awake=True):
        return {"kind": kind, "parent": parent, "pantheon": "pantheon_01" if head < "god_03" else "pantheon_02", "head": head, "gods": [head],
                "lifestyle": "farmers", "heresy": heresy, "awake": awake, "population": float(n), "countries": n}

    heresies = list(content.load("heresies")["heresies"])
    faiths = {"faith_01": faith("god_01", 50), "faith_02": faith("god_01", 20), "faith_03": faith("god_02", 10), "faith_04": faith("god_03", 9),
              "faith_05": faith("god_04", 8), "faith_06": faith("god_04", 7),
              "faith_01_a": faith("god_01", 0, "successor", "faith_01", awake=False), "faith_01_b": faith("god_02", 0, "successor", "faith_01", awake=False),
              "faith_04_a": faith("god_03", 3, "successor", "faith_04"), "faith_04_b": faith("god_04", 2, "successor", "faith_04"),
              "faith_01_h": faith("god_01", 1, "heresy", "faith_01", heresies[0]), "faith_05_h": faith("god_04", 0, "heresy", "faith_05", heresies[0], False)}
    facts = {"seed": 5, "from": [1, 1, 1], "now": [300, 1, 1], "countries": countries, "peoples": peoples, "faiths": faiths, "gods": gods,
             "pantheons": {"pantheon_01": ["god_01", "god_02"], "pantheon_02": ["god_03", "god_04"]}, "places": places,
             "town_names": {lang: [p["name"][lang] for p in places.values()] for lang in content.LANGUAGES}}
    return facts, marks


@pytest.fixture(scope="module")
def world():
    return history()


@pytest.fixture(scope="module")
def facts(world):
    return world[0]


@pytest.fixture(scope="module")
def marks(world):
    return world[1]


@pytest.fixture(scope="module")
def result(facts):
    return json.loads(json.dumps(naming.name_all(facts)))


# --- the whole ----------------------------------------------------------------------------------

def test_no_errors(facts, result):
    assert naming.check(facts, result) == []


def test_same_seed_same_names(facts, result):
    assert json.loads(json.dumps(naming.name_all(copy.deepcopy(facts)))) == result
    assert naming.name_all({**facts, "seed": 6})["countries"]["c5"]["en"] != result["countries"]["c5"]["en"]


def test_the_order_of_the_input_means_nothing(facts, result):
    turned = {**facts, "countries": dict(reversed(facts["countries"].items()))}
    assert json.loads(json.dumps(naming.name_all(turned)))["countries"] == result["countries"]


def test_one_more_country_renames_few(facts, result):
    more = copy.deepcopy(facts)
    place = next(p for p in facts["places"] if p not in {c["founded_at"] for c in facts["countries"].values()})
    more["countries"]["new"] = copy.deepcopy(more["countries"]["c10"]) | {"founded_at": place, "capital": place, "born": [299, 1, 1], "why": "other"}
    after = naming.name_all(more)["countries"]
    renamed = [k for k, name in result["countries"].items() if k not in after or after[k]["en"] != name["en"]]
    assert "new" in after and len(renamed) < len(result["countries"]) / 5


def test_only_needed_dead_have_names(facts, marks, result):
    dead = [k for k in result["countries"] if not facts["countries"][k]["alive"]]
    needed = {c["parent"] for c in facts["countries"].values()} | {marks["dead"], marks["orcs"]}
    assert set(dead) <= needed


def test_kinds(facts, marks, result):
    kind = {mark: result["countries"].get(key, {"why": {"kind": None}})["why"]["kind"] for mark, key in marks.items()}
    assert [kind[k] for k in ["committee", "blood", "ruins"]] == ["committee", "blood", "ruins"]
    assert result["countries"][marks["ruins"]]["en"] == "Under" + result["countries"][marks["orcs"]]["en"].lower()


def test_an_heir_counts(facts, marks):
    """Whatever the seed, an heir has the name that lay there."""
    found = 0
    for seed in range(30):
        all_names = naming.name_all({**facts, "seed": seed})["countries"]
        name = all_names[marks["heir"]]
        if name["why"]["kind"] == "heir":
            found += 1
            assert name["en"] == "Second " + all_names[marks["dead"]]["en"]
    assert found


def test_command_line(facts, tmp_path):
    source = tmp_path / "facts.json"
    source.write_text(json.dumps(facts, ensure_ascii=False), encoding="utf-8")
    run = subprocess.run([sys.executable, naming.__file__, source, "--out", tmp_path / "n.json", "--report", tmp_path / "n.md"],
                         stdin=subprocess.DEVNULL, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert len(json.loads((tmp_path / "n.json").read_text(encoding="utf-8"))["countries"]) > 40
    assert "## Kinds of country names" in (tmp_path / "n.md").read_text(encoding="utf-8")


# --- a name does not know the future ---------------------------------------------------------------

def named(facts):
    result = naming.name_all(facts)
    assert naming.check(facts, result) == []
    return result["countries"]


def test_an_added_country_changes_no_other_reason(facts, result):
    more = copy.deepcopy(facts)
    more["countries"]["new"] = more["countries"]["c10"] | {"founded_at": "p7_7", "capital": "p7_7", "born": [299, 1, 1], "why": "other"}
    after = named(more)
    same = [k for k in result["countries"] if k in after and after[k]["en"] == result["countries"][k]["en"]]
    assert len(same) > 50
    parents = {k: more["countries"][k]["parent"] for k in same}
    assert all(after[k]["reason"] == result["countries"][k]["reason"] for k in same if parents[k] is None or parents[k] in same)


def test_a_daughter_of_tomorrow_makes_no_ruins_today(facts, marks):
    now = copy.deepcopy(facts)
    old = now["countries"][marks["orcs"]]
    del old["ended"], old["most"]
    for i, year in enumerate([150, 151, 270]):
        now["countries"][f"d{i}"] = {**old, "founded_at": f"p9_{i}", "capital": f"p9_{i}", "parent": marks["orcs"], "why": "daughter", "born": [year, 1, 1]}
    assert named(now)[marks["ruins"]]["why"]["kind"] != "ruins"
    now["countries"]["d2"]["born"] = [152, 1, 1]
    assert named(now)[marks["ruins"]]["why"]["kind"] == "ruins"


def test_a_dead_committee_was_a_committee(facts, marks):
    now = copy.deepcopy(facts)
    now["countries"]["late"] = {**now["countries"]["c10"], "parent": marks["committee"], "why": "daughter", "born": [250, 1, 1], "founded_at": "p4_5", "capital": "p4_5"}
    before = named(now)
    now["countries"][marks["committee"]] |= {"alive": False, "ended": [295, 1, 1], "most": 9}
    after = named(now)
    assert after.get(marks["committee"], before[marks["committee"]])["why"]["kind"] == "committee"
    assert after["late"]["why"]["kind"] != "family"


def test_no_country_is_called_after_an_unborn_people(facts, marks):
    now = copy.deepcopy(facts)
    now["countries"][marks["horde"]]["people"] = "orc_2"
    now["peoples"]["orc_2"]["born"] = [240, 1, 1]
    assert named(now)[marks["horde"]]["why"]["kind"] != "people"


@pytest.mark.parametrize("change", [
    lambda f, m: f["countries"][m["orcs"]].update(ended=None),
    lambda f, m: f["countries"]["c74"].update(born=None),
    lambda f, m: f["countries"]["c5"].update(locations=5, largest_towns=[[f["countries"]["c5"]["founded_at"], 9.0]]),
    lambda f, m: f["countries"][m["heir"]].update(parent="nobody", why="daughter"),
    lambda f, m: [c.update(alive=False) for c in f["countries"].values()],
    lambda f, m: f["faiths"]["faith_04_b"].update(awake=False, countries=0, population=0.0),
    lambda f, m: f["faiths"].update(faith_apostate={**f["faiths"]["faith_01"], "head": None, "gods": [], "pantheon": None}),
])
def test_missing_facts_do_no_harm(facts, marks, change):
    now = copy.deepcopy(facts)
    change(now, marks)
    result = naming.name_all(now)
    assert naming.check(now, result) == []
    assert naming.report(now, result)


def test_weights_can_be_zero(facts, monkeypatch):
    rules = copy.deepcopy(naming.rules())
    rules["kinds"]["land"]["weight"] = rules["dead"]["land"] = rules["uses"]["kin"] = 0
    monkeypatch.setattr(naming, "rules", lambda: rules)
    assert "land" not in {n["why"]["kind"] for n in named(facts).values()}


def test_a_changed_name_does_not_change_the_words(facts, result):
    first = naming.name_all(facts)
    for name in first["countries"].values():
        name["ru"][1] = "Чужого"
    assert json.loads(json.dumps(naming.name_all(facts))) == result


# --- faiths and peoples -------------------------------------------------------------------------

def test_faiths(result):
    faiths = result["faiths"]
    assert faiths["faith_01"]["en"] == "Ostarianism" and faiths["faith_01"]["ru"][1] == "Остарианства"
    assert faiths["faith_03"]["en"] == "Ostaraism"
    assert faiths["faith_02"]["why"]["kind"] in ["aspect", "object"]
    assert faiths["faith_04"]["why"]["kind"] == "aspect"                # Sharia
    assert not any("Shari" in f["en"] for f in faiths.values())
    one, two = faiths["faith_01_a"], faiths["faith_01_b"]
    assert one["en"].endswith(" Ostarianism") and two["en"].endswith(" Ostaraism")
    assert [one["why"]["side"], two["why"]["side"]] in [p for pair in content.load("naming_words")["side_pairs"] for p in [pair, pair[::-1]]]
    assert faiths["faith_01_h"]["en"] != faiths["faith_05_h"]["en"]


def test_a_god_may_have_a_faith_again(facts, monkeypatch):
    rules = copy.deepcopy(naming.rules())
    rules["faiths"]["gods_without_a_faith"] = []
    monkeypatch.setattr(naming, "rules", lambda: rules)
    assert naming.name_all(facts)["faiths"]["faith_04"]["en"] == "Sharianity"


# --- Russian ------------------------------------------------------------------------------------

@pytest.mark.parametrize("word, gender, cases", [
    ("Второй Орремар", "m", "Второй Орремар, Второго Орремара, Второму Орремару, Второй Орремар, Вторым Орремаром, Втором Орремаре"),
    ("Третья Беравия", "f", "Третья Беравия, Третьей Беравии, Третьей Беравии, Третью Беравию, Третьей Беравией, Третьей Беравии"),
    ("Общее Большинство", "n", "Общее Большинство, Общего Большинства, Общему Большинству, Общее Большинство, Общим Большинством, Общем Большинстве"),
    ("Ночная Печать", "f", "Ночная Печать, Ночной Печати, Ночной Печати, Ночную Печать, Ночной Печатью, Ночной Печати"),
    ("Ничей Лес", "m", "Ничей Лес, Ничьего Леса, Ничьему Лесу, Ничей Лес, Ничьим Лесом, Ничьём Лесе"),
    ("Добрые Соседи", "pl", "Добрые Соседи, Добрых Соседей, Добрым Соседям, Добрых Соседей, Добрыми Соседями, Добрых Соседях"),
    ("Старый Враг", "m", "Старый Враг, Старого Врага, Старому Врагу, Старого Врага, Старым Врагом, Старом Враге"),
    ("Первый Список", "m", "Первый Список, Первого Списка, Первому Списку, Первый Список, Первым Списком, Первом Списке"),
    ("Учение Отступника", "n", "Учение Отступника, Учения Отступника, Учению Отступника, Учение Отступника, Учением Отступника, Учении Отступника"),
    ("Признание Мимо", "n", "Признание Мимо, Признания Мимо, Признанию Мимо, Признание Мимо, Признанием Мимо, Признании Мимо"),
    ("Гавань", "f", "Гавань, Гавани, Гавани, Гавань, Гаванью, Гавани"),
    ("Свеча", "f", "Свеча, Свечи, Свече, Свечу, Свечой, Свече"),
    ("Меч", "m", "Меч, Меча, Мечу, Меч, Мечом, Мече"),
    ("Без Исключений", "n", ", ".join(["Без Исключений"] * 6)),
])
def test_cases(word, gender, cases):
    assert naming.phrase_cases(word, gender) == cases.split(", ")


@pytest.mark.parametrize("en, ru, land, russian", [
    ("Sandestow", "Сандестов", "Sandestowland", "Сандестовье"), ("Halunda", "Халунда", "Halundia", "Халундия"),
    ("Alaburg", "Алабург", "Alaburgia", "Алабургия"),
])
def test_territory(en, ru, land, russian):
    name = naming.territory({"en": en, "ru": ru})
    assert (name["en"], name["ru"][0]) == (land, russian)


def test_every_title_of_a_faith_declines():
    for titles in content.load("faith_names")["aspects"].values():
        for title in titles:
            cases = naming.phrase_cases(title["ru"], title["gender"])
            assert len(cases) == 6 and all(cases), title


def test_the_map_is_round():
    near = naming.Near({"west": (10, 100), "far": (8000, 100), "east": (16000, 100)})
    assert near.nearest((16380, 100), 2) == ["west", "east"]
    assert naming.shift((16380, 0), (10, 0)) == (14, 0)


# --- the data -----------------------------------------------------------------------------------

def test_every_state_has_a_word():
    data = content.load("state_words")
    for government in ["monarchy", "republic", "theocracy", "steppe_horde", "tribe"]:
        for lifestyle in [None, *content.load("lifestyles")["lifestyles"]]:
            for rank in data["ranks"]:
                assert len(data["words"][naming.state_word(government, rank, lifestyle)]["ru"]) == 6


def test_reasons_have_both_languages():
    for group in content.load("naming_reasons")["reasons"].values():
        assert len({s["en"] for s in group}) == len(group)
        for sentence in group:
            assert sentence["en"] and sentence["ru"]


def test_every_true_fact_has_words():
    """What a front word or a landform can prove must have a word in the reasons."""
    things = content.load("naming_reasons")["things"]
    for part, vocabulary in zip(["land", "front"], naming.vocabulary()):
        for word in vocabulary:
            for option in naming.condition((part, word)) or []:
                for axis, wanted in option.items():
                    if axis != "island":
                        assert all(value in things[axis] for value in (wanted if isinstance(wanted, list) else [wanted])), (word, axis)


# --- check() ------------------------------------------------------------------------------------

def first(result, kind):
    return next(k for k, n in result["countries"].items() if n["why"]["kind"] == kind)


def spoil(result, kind, change):
    bad = copy.deepcopy(result)
    change(bad["countries"][first(result, kind)], bad)
    return bad


@pytest.mark.parametrize("kind, change, error", [
    ("made", lambda n, all_: n.update(en=next(iter(all_["countries"].values()))["en"] if n is not next(iter(all_["countries"].values()))
                                      else list(all_["countries"].values())[1]["en"]), "has the name"),
    ("made", lambda n, all_: n["ru"].pop(), "six Russian cases"),
    ("made", lambda n, all_: n.update(stem="слово"), "stem"),
    ("made", lambda n, all_: n.pop("gender"), "no gender"),
    ("made", lambda n, all_: n.pop("why"), "no why"),
    ("made", lambda n, all_: n["why"].update(kind="ghost"), "no such kind"),
    ("made", lambda n, all_: n.update(ru="АБВГДЕ"), "six Russian cases"),
    ("made", lambda n, all_: n.update(en="Yellow Snow"), "makes another name"),
    ("made", lambda n, all_: n.update(adjective="Invented"), "makes another name"),
    ("capital", lambda n, all_: n["long"].update(en="Invented Empire"), "makes another name"),
    ("made", lambda n, all_: n.update(gender="pl"), "makes another name"),
    ("land", lambda n, all_: n["why"].update(words=[]), "cannot be proved"),
    ("land", lambda n, all_: n["why"].update(lacking=1), "other facts"),
    ("family", lambda n, all_: n.pop("root"), "no root"),
    ("capital", lambda n, all_: n["why"].update(town="p1_1"), "another town"),
    ("capital", lambda n, all_: n["long"].update(ru=[""] * 6), "long name"),
    ("made", lambda n, all_: n["reason"].update(en="Because."), "another reason"),
    ("land", lambda n, all_: n["why"].update(rare=["front", "elephant"]), "does not set it apart"),
    ("land", lambda n, all_: n["why"]["words"].append(["front", "elephant"]), "elephant is not true"),
    ("family", lambda n, all_: n["why"].update(front="nonsense"), "reason"),
    ("ruins", lambda n, all_: n["why"].update(old="c5"), "not the country before it"),
])
def test_a_mistake_is_caught(facts, result, kind, change, error):
    assert any(error in text for text in naming.check(facts, spoil(result, kind, change)))


def test_a_bare_town_is_caught(facts, result):
    town = next(iter(facts["places"].values()))["name"]
    bad = spoil(result, "made", lambda n, all_: n.update(en=town["en"]))
    assert any("a town is called" in text for text in naming.check(facts, bad))


def test_a_missing_name_is_caught(facts, result):
    bad = copy.deepcopy(result)
    del bad["countries"][next(k for k, c in facts["countries"].items() if c["alive"])]
    del bad["faiths"]["faith_02"]
    assert len([e for e in naming.check(facts, bad) if "has no name" in e]) == 2


def test_a_full_kind_is_caught(facts, result, monkeypatch):
    rules = copy.deepcopy(naming.rules())
    rules["kinds"]["land"]["limit"] = 0.01
    monkeypatch.setattr(naming, "rules", lambda: rules)
    assert any("more than its limit" in e for e in naming.check(facts, result))


# --- kingdoms and empires -----------------------------------------------------------------------

def crowned(facts, marks, monkeypatch, **more):
    """The crown of the small world moved its seat to p9_7, and the draw for its name is won by the capital."""
    rules = copy.deepcopy(naming.rules())
    rules["capital_weight"]["crown"] = 10 ** 9
    monkeypatch.setattr(naming, "rules", lambda: rules)
    now, key = copy.deepcopy(facts), marks["crown"]
    now["places"]["p9_7"]["name"] = {"en": "Hendaford", "ru": "Хендафорд"}
    now["countries"][key] |= {"capital": "p9_7", "largest_towns": [["p11_8", 30.0], ["p9_7", 5.0]]} | more
    now["countries"]["late"] = {**now["countries"]["c10"], "founded_at": "p4_5", "capital": "p4_5", "born": [200, 1, 1], "why": "daughter", "parent": key}
    return now, key


def test_a_kingdom_after_its_seat_of_today(facts, marks, monkeypatch):
    now, key = crowned(facts, marks, monkeypatch)
    name = named(now)[key]
    assert name["en"] == "Hendafordia" and name["ru"][0] == "Хендафордия"
    assert name["why"]["town"] == "p9_7" and "a kingdom" in name["reason"]["en"] and "Hendaford" in name["reason"]["en"]
    for word in ["began", "First", "130"]:
        assert word not in name["reason"]["en"]
    now["countries"][key]["rank"] = "rank_duchy"
    assert named(now)[key]["why"]["kind"] != "capital"


@pytest.mark.parametrize("capitals, inherits", [
    (None, False), ([[[130, 1, 1], "p11_8"], [[250, 1, 1], "p9_7"]], False), ([[[130, 1, 1], "p11_8"], [[180, 1, 1], "p9_7"]], True),
    ([[[130, 1, 1], "p9_7"], [[150, 1, 1], "p11_8"], [[250, 1, 1], "p9_7"]], False)])
def test_a_daughter_does_not_know_the_later_capital(facts, marks, monkeypatch, capitals, inherits):
    now, key = crowned(facts, marks, monkeypatch, **({"capitals": capitals} if capitals else {}))
    kinds = {named({**now, "seed": seed})["late"]["why"]["kind"] for seed in range(25)}
    assert ("family" in kinds) == inherits


# --- agreement and adjectives -------------------------------------------------------------------

def test_no_russian_verb_agrees_with_a_name():
    """«Началось {old}» is wrong for half of the names. A noun that is always there must carry the verb: «страна {old} распалась»."""
    data = content.load("naming_reasons")
    past = "[а-яё]{2,}(?:л|ла|ло|ли|лся|лась|лось|лись)"
    slots = r"\{(?:old|parent|people|god|race|old_race|kept)\}"
    nouns = "(?:спор внутри веры|страна|страны|страну|вера|вере|город|слово) [«(]?$"
    for sentence in [*data["births"].values(), *(s for group in data["reasons"].values() for s in group)]:
        text = sentence["ru"]
        assert not re.search(rf"\b{past} [«(]?{slots}", text), text
        for found in re.finditer(rf"{slots}[»)]? (?:тоже |уже |ещё не )?{past}\b", text):
            assert re.search(nouns, text[:found.start()].lower()), text


REAL = """польск русск немецк финск датск шведск норвежск турецк греческ чешск венгерск римск гаванск горск французск английск испанск итальянск
индийск китайск японск корейск монгольск татарск персидск иранск иракск арабск египетск африканск американск бразильск кубинск чилийск
мексиканск канадск австрийск швейцарск бельгийск голландск литовск латышск латвийск эстонск украинск белорусск грузинск армянск казахск
узбекск румынск болгарск сербск хорватск боснийск албанск словацк словенск ирландск шотландск исландск португальск тайск вьетнамск
сирийск ливанск израильск еврейск турецк курдск афганск алжирск тунисск ливийск марокканск суданск ганск малийск непальск бирманск
лаосск перуанск панамск саксонск прусск баварск венецианск генуэзск флорентийск неаполитанск казацк донск терск крымск сибирск саамск""".split()


def test_no_adjective_of_a_real_country():
    lands, fronts = naming.vocabulary()
    stems = [n["stem"] for i in lands for n in [*naming.alone(i), *(n for f in fronts for n in naming.join(f, i))]]
    stems += [land.get("word_stem", land["stem"]).lower() for land in lands.values()]
    stems += [x["stem"] for part in ["committee", "blood"] for x in content.load("naming_words")[part]["second"]]
    for race, endings in content.load("country_names")["country_endings"].items():
        stems += [naming.made_word(start, "", e)["stem"] for start in content.load("names")["races"][race]["start"] for e in endings]
    assert set(stems) & set(REAL) == set()


def test_a_land_is_named_after_one_of_its_people(facts):
    """Witches: Witch Land, not Witche Land. The race that is one word for one and many stays as it is."""
    made = naming.Naming(facts)
    singular = {"orc": "Orc", "dwarf": "Dwarf", "elf": "Elf", "fairy": "Fairy", "witch": "Witch", "harpy": "Harpy", "pony": "Pony",
                "naga": "Naga", "undead": "Undead", "glassfolk": "Glass people"}
    made.world.founder = lambda key: key
    for race, one in singular.items():
        made.peoples[race] = made.people_adjective(race, "Mountain", "Горные") | {"why": {"race": race}}
        assert made.country_people(race, None)[0]["en"] == f"Mountain {one} Land"


def test_no_singular_is_a_cut_off_plural():
    for race, data in naming.words()["races"].items():
        assert data.get("one") or not re.search("(ie|ve|che|she|xe)s$", data["en"]) or race == "selkie", race
