"""World facts taken from a save: countries, owners, population."""
from collections import defaultdict

import peoples
from savefile import Save


def entries(section):
    """The entries of a manager. An empty one, such as the wars of a year of peace, reads as a list."""
    database = section["database"]
    return {k: v for k, v in database.items() if isinstance(v, dict)} if isinstance(database, dict) else {}


def bare(key):
    """Races, faiths and gods are written without fu_, as in data/ and world.yaml."""
    return key.removeprefix("fu_") if isinstance(key, str) else key


def fixed(stored):
    """A number of a variable map. The save keeps it times 100,000, and one below zero as 2**64 minus it."""
    return (stored - 2**64 if stored >= 2**63 else stored) / 100000


def order(date):
    """(year, month, day) of a date such as 31.1.1"""
    return tuple(map(int, date.split(".")))


class World:
    def __init__(self, path):
        s = self.save = Save(path)
        self.date = str(s["metadata"]["date"])
        self.pops = entries(s["population"])
        self.locations = {k: v for k, v in s["locations"]["locations"].items() if isinstance(v, dict)}
        self.keys = s["metadata"]["compatibility"]["locations"]     # location 1 is the first of them
        countries = s["countries"]
        self.tags = countries["tags"]
        self.by_tag = {v: k for k, v in self.tags.items()}
        self.countries = entries(countries)
        self.cultures = {k: v["name"] for k, v in entries(s["culture_manager"]).items()}
        self.races = {k: peoples.race_of(v) for k, v in self.cultures.items()}
        self.religions = {k: v["key"] for k, v in entries(s["religion_manager"]).items()}

    def views(self):
        """{slot of a people: {slot of another: what it thinks of it}}, without the neutral ones."""
        slot = {k: v.removeprefix("fu_") for k, v in self.cultures.items()}
        out = {}
        for k, v in entries(self.save["culture_manager"]).items():
            known = v.get("opinion_sparse")
            mine = {slot[o]: str(x) for o, x in known.items() if o in slot and x != "neutral"} if isinstance(known, dict) else {}
            if mine:
                out[slot[k]] = dict(sorted(mine.items()))
        return dict(sorted(out.items()))

    def location_pops(self, loc_id):
        return [self.pops[i] for i in self.locations[loc_id].get("population", {}).get("pops") or [] if i in self.pops]

    def goods(self):
        """{location key: its raw good}"""
        return {self.keys[int(i) - 1]: loc["raw_material"] for i, loc in self.locations.items() if "raw_material" in loc}

    def owned(self):
        out = defaultdict(list)
        for i, loc in self.locations.items():
            if loc.get("owner") is not None:
                out[loc["owner"]].append(i)
        return out

    def real(self):
        """owned() without pirates, mercenaries and the like."""
        return {c: locs for c, locs in self.owned().items() if self.countries[c].get("country_type") == "Real"}

    def mix(self, loc_ids):
        """{(race, faith): thousands}, both without fu_ in the race"""
        out = defaultdict(float)
        for i in loc_ids:
            for p in self.location_pops(i):
                out[self.races[p["culture"]], self.religions[p["religion"]]] += p.get("size", 0)
        return dict(out)
