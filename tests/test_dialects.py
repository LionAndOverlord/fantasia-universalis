"""The same dialects in both builds, but only living peoples in play get a local trade."""
import re

import mapdata
import peoples
import worldfiles

LANG = "in_game/common/languages/fu_languages.txt"
CULT = "in_game/common/cultures/fu_cultures.txt"


def test_dialects():
    files = worldfiles.race_files()
    assert "location_modifier" not in files[CULT]
    dialects = re.findall(r"^\t\t(\w+_dialect) = \{(.*?)^\t\t\}", files[LANG], re.M | re.S)
    expected = {f"fu_{r}_{n}_dialect" for r, count in peoples.slots().items() for n in range(1, count + 1)}
    assert len(dialects) == len(expected) == len(set(body for _, body in dialects))
    assert {key for key, _ in dialects} == expected == set(re.findall(r"language = (\w+)", files[CULT]))
    for key, body in dialects:
        assert all(f"{kind}_names = " in body for kind in worldfiles.NAMES) and "lowborn = " in body
    for path, text in files.items():
        if path.endswith(".yml"):
            assert set(re.findall(r"^ (\w+_dialect):", text, re.M)) == expected


def test_specialties(monkeypatch):
    steppe = dict(topography="flatland", vegetation="grasslands", climate="continental")
    monkeypatch.setattr(mapdata, "locations", lambda: {"a": steppe, "b": steppe, "c": dict(topography="mountains")})
    def pop(n, size):
        return ["peasants", size, "orc", "faith", 0, n]
    locations = {"a": {"good": "horses", "pops": [pop(1, 4), pop(1, 4), pop(2, 7)]},
                 "b": {"good": "fu_mammoths", "pops": [pop(1, 10), pop(3, 3)]},
                 "c": {"good": "iron", "pops": [pop(2, 2)]}}
    called = {"orc_1": ({"en": "Steppe Orcs", "ru": "Степнооркск"}, None)}
    files = worldfiles.race_files(called, locations)
    assert files[LANG] == worldfiles.race_files()[LANG]
    assert files[CULT].count("location_modifier =") == 3
    for n, good in enumerate(["horses", "iron", "fu_mammoths"], 1):
        body = files[CULT].split(f"fu_orc_{n} = {{")[1].split("\n}")[0]
        assert f"local_{good}_output_modifier = 0.1" in body
    assert 'fu_orc_1_dialect: "Степнооркский говор"' in files["main_menu/localization/russian/fu_races_l_russian.yml"]


def test_court_languages_are_dialects():
    """A language with dialects is no key for the setup of a country."""
    import re
    import simworld
    world, countries = simworld.load(1)
    files = simworld.generate(1)
    spoken = set(re.findall(r"^\t\t(\w+_dialect) = \{", files["in_game/common/languages/fu_languages.txt"], re.M))
    court = re.findall(r"court_language = (\w+)", files[f"{simworld.SETUP}/10_countries.txt"])
    assert len(court) == len(countries) and set(court) <= spoken
