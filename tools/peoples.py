"""Peoples inside the races (SPEC 3.2): a race is a culture group of the game, a people is a culture in it.

Cultures cannot be made in a running game, so each race gets a number of slots, fu_orc_1, fu_orc_2 and so on. The first
ones live in year 1, each around a home of its own; the others wait for peoples that are born in the history.
"""
import re
from functools import cache

import content
import mapdata


def key(race, number):
    return f"fu_{race}_{number}"


def group(race):
    return f"fu_{race}_group"


def is_of(race):
    """A condition on a culture: root.culture = <this>"""
    return f"{{ has_culture_group = culture_group:{group(race)} }}"


def race_of(culture):
    """The race of a culture of the game, with or without fu_. Saves made before the peoples have the race itself there."""
    return re.sub(r"_\d+$", "", culture.removeprefix("fu_"))


def number_of(culture):
    m = re.search(r"_(\d+)$", culture)
    return int(m[1]) if m else 1


@cache
def in_year_1():
    """{race: peoples that live in year 1}, in proportion to the share of the race, at least one."""
    data, races = content.load("peoples"), content.load("races")["races"]
    total = sum(r["share"] for r in races.values())
    return {k: 1 if k in data["one_people"] else max(1, round(data["in_year_1"] * r["share"] / total)) for k, r in races.items()}


@cache
def slots():
    """{race: number of its cultures}"""
    data = content.load("peoples")
    return {k: 1 if k in data["one_people"] else max(data["least_slots"], n * (1 + data["spare"])) for k, n in in_year_1().items()}


def homes(places, count):
    """{place: number of its people from 1 to count}. The homes of the peoples lie as far from each other as they can, and
    every place belongs to the nearest one, so a people is a region and not a scattering."""
    land = mapdata.locations()
    places = sorted(places)
    count = min(count, len(places))
    chosen = places[:1]
    if not chosen:
        return {}
    gap = {p: mapdata.distance(land[p], land[chosen[0]]) for p in places}
    chosen = [max(places, key=lambda p: (gap[p], p))]           # begin at an edge, not at the first letter
    gap = {p: mapdata.distance(land[p], land[chosen[0]]) for p in places}
    while len(chosen) < count:
        chosen.append(max(places, key=lambda p: (gap[p], p)))
        gap = {p: min(gap[p], mapdata.distance(land[p], land[chosen[-1]])) for p in places}
    return {p: 1 + min(range(count), key=lambda i: (mapdata.distance(land[p], land[chosen[i]]), i)) for p in places}


def of_countries(countries):
    """{tag: culture} for the countries of year 1."""
    out = {}
    for race, count in in_year_1().items():
        mine = {c["location"]: c["tag"] for c in countries if c["race"] == race}
        out |= {mine[place]: key(race, n) for place, n in homes(mine, count).items()}
    return out


def first_homes(countries):
    """{culture: place} of year 1: the place nearest to all the others of its people."""
    land, of = mapdata.locations(), of_countries(countries)
    places = {}
    for c in countries:
        places.setdefault(of[c["tag"]], []).append(c["location"])
    return {culture: min(sorted(mine), key=lambda p: sum(mapdata.distance(land[p], land[q]) for q in mine))
            for culture, mine in sorted(places.items())}


def start_effects(countries):
    """The slots of year 1 are in use from the first day."""
    from worldfiles import block, join              # which needs the keys of this module
    lines = [f"culture:{key(r, n)} = {{ set_variable = {{ name = fu_id value = flag:{r}_{n} }} }}"
             for r, count in slots().items() for n in range(1, count + 1)]
    lines += [f"culture:{culture} = {{ set_variable = {{ name = fu_home value = location:{home} }} }}"
              for culture, home in first_homes(countries).items()]
    return {"in_game/common/scripted_effects/fu_slots.txt": join([block("fu_prepare_peoples", *lines)])}


def defines():
    """How much a shared race speeds assimilation up; in the history and in play."""
    return (f"NCulture = {{\n\tASSIMILATION_SHARED_CULTURE_GROUPS_MODIFIER = "
            f"{content.load('peoples')['assimilation']['shared_race']}\n}}\n")
