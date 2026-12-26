import re

import content
import mapdata
import races
import spawns
from paths import GAME_DIR, MOD_SRC

RULES = MOD_SRC / "common/in_game/common/scripted_effects/fu_races.txt"


def test_every_race_knows_its_land():
    land = mapdata.locations().values()
    for key, race in content.load("races")["races"].items():
        home = {f: v for f, v in races.home(race).items() if f != "river"}               # the map tool knows no rivers
        good = [p for p in land if spawns.fits(p, home) == 1]
        bad = [p for p in land if any(p[f] in v for f, v in race["bad"].items())]
        assert not races.home(race) or len(good) > 200, key
        assert len(bad) < len(land) / 2, key
        for where in ({f: v for f, v in home.items() if isinstance(v, list)}, home.get("or", {}), race["bad"]):
            assert all(v in {p[f] for p in land} for f, values in where.items() for v in values), key


def test_land_that_is_not_a_list():
    assert races.condition({"by_sea": True, "climate": ["arid"]}) == ["is_coastal = yes", "OR = { climate = arid }"]
    assert races.condition({"river": True}) == ["has_river = yes"]
    either = " ".join("".join(races.condition({"climate": ["arid"], "or": {"topography": ["hills"]}})).split())
    assert either == "OR = { AND = { OR = { climate = arid } } AND = { OR = { topography = hills } } }"


def test_nobody_multiplies_faster_than_others():
    assert not any("global_population_growth" in r["modifiers"] for r in content.load("races")["races"].values())


def test_modifiers_exist_and_are_used():
    known = set()
    for f in (GAME_DIR / "main_menu/common/modifier_type_definitions").glob("*.txt"):
        known |= set(re.findall(r"^(\w+)\s*=", f.read_text(encoding="utf-8-sig"), re.M))
    made, rules = races.modifiers(), RULES.read_text(encoding="utf-8") + races.crafts()
    assert {a for _, _, _, effects in made.values() for a in effects} <= known
    for k in made:
        assert k in rules or k.startswith("fu_blood_") and f"= {k.removeprefix('fu_blood_')} " in rules, k
    assert set(content.load("race_traits")["crafts"]["of"]) == set(content.load("races")["races"]) - {"human"}


def test_brackets_match():
    for text in [RULES.read_text(encoding="utf-8"), *(v for k, v in races.generate().items() if k.endswith(".txt"))]:
        text = re.sub(r"#[^\n]*", "", text)
        assert text.count("{") == text.count("}")
