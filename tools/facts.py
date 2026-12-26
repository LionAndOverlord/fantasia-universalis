"""What names can be made of: the lives of countries, peoples and faiths, and the places in them (PLAN 5.7c).

    python tools/facts.py --seed 1 --out facts.json

make(data) takes the world of tools/export.py. tools/naming.py reads the result and nothing else about the world, so
it needs neither the game nor a save. Races, faiths and gods are written without fu_, dates as [year, month, day]
in the years of the game. A tag can belong to several countries in a history, so every life has an id of its own.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import content
import mapdata
import peoples
import placenames
import simworld

LAND = ["topography", "vegetation", "climate"]
TOWNS = {"town", "city", "megalopolis"}         # ranks of a location that is not the countryside
TOP_GOODS = 3


def slot(race, rest):
    """The people of a pop or a country. In a world from before the peoples a race is a single one."""
    return f"{race}_{rest[0] if rest else 1}"


def shares(counter, least=0.1):
    """{key: share}, the largest first, without the small ones."""
    total = sum(counter.values())
    return {k: round(n / total, 2) for k, n in sorted(counter.items(), key=lambda x: (-x[1], str(x[0]))) if n / total >= least}


class Facts:
    def __init__(self, data, places=None):
        self.data, self.years, self.land = data, data["years"], mapdata.locations()
        self.world, start = simworld.load(data["seed"])
        self.start = {c["tag"]: c for c in start}
        self.faith = {f["id"]: f for f in self.world["faiths"]}
        self.names = places or placenames.places(data)
        self.lands = defaultdict(list)
        for place, v in data["locations"].items():
            if "owner" in v:
                self.lands[v["owner"]].append(place)
        # A living people has the name of its slot, one that is gone also the number of its life: orc_2, orc_2.1
        self.lives, turn = data.get("peoples") or [], Counter()
        for one in self.lives:
            turn[one["slot"]] += 1
            one["id"] = f"{one['slot']}.{turn[one['slot']]}" if "ended" in one else one["slot"]

    def date(self, event):
        return [event[0] + self.years, event[1], event[2]]

    def people_in(self, place):
        return sum(p[1] for p in self.data["locations"].get(place, {"pops": []})["pops"])

    def people_at(self, slot_of, date):
        """The people that had this slot on that day."""
        fits = [one["id"] for one in self.lives if one["slot"] == slot_of and one["born"] <= date <= one.get("ended", date)]
        return fits[-1] if fits else slot_of

    # --- countries ------------------------------------------------------------------------------

    def countries(self):
        """Living and dead, the oldest first."""
        out = self.numbered() if self.data.get("lives") else self.guessed()
        alive = {key: tag for tag, key in self.now.items()}
        for key, one in out.items():
            one |= {"alive": key in alive, "wars_begun": self.wars[key]}
            if key in alive:
                one |= {"tag": alive[key], **self.living(alive[key])}
        return out

    def numbered(self):
        """Every country has a number in the log, whatever tag it had."""
        lives, out = {int(n): v for n, v in self.data["lives"].items()}, {}
        for n, v in sorted(lives.items()):
            one = {"tag": v["tag"], "born": self.date(v["born"]), "why": v["why"], "parent": v["parent"] and f"c{v['parent']}",
                   "founded_at": v["capitals"][0][1], "capital": v["capitals"][-1][1],
                   "race": peoples.race_of(v["people"]), "first_people": self.people_at(v["people"], v["born"]),
                   "first_faith": v["faith"], "faith": v["faith"],
                   "capitals": [[self.date(d), place] for d, place in v["capitals"]]}
            one["people"] = one["first_people"]
            if "ended" in v:
                one |= {"ended": self.date(v["ended"]), "how": v["how"], "by": v["by"] and f"c{v['by']}", "most": v["most"],
                        "people": self.people_at(v["last_people"], v["ended"]), "capital": v["last_capital"] or one["capital"]}
            out[f"c{n}"] = one
        self.now = {tag: f"c{c['life']}" for tag, c in self.data["countries"].items()}
        holder, self.wars = {}, Counter()
        for e in self.data["events"]:                   # who had the tag at that time
            kind, who, details = e[3], e[4], e[7].split()
            if kind == "SPAWN" and len(details) == 4:
                holder[who] = f"c{details[1]}"
            elif kind == "END":
                holder.pop(who, None)
            elif kind == "WAR_START" and who in holder:
                self.wars[holder[who]] += 1
        return out

    def guessed(self):
        """A log from before the numbers: a new birth under a tag is taken for the end of the one before. The log knows
        a country by its tag of the save, the export gives new ones."""
        out, last, living = {}, {}, {c["old_tag"]: tag for tag, c in self.data["countries"].items()}
        self.wars = Counter()
        for e in self.data["events"]:
            kind, who, whom, where, details = e[3:]
            if kind == "SPAWN":
                key = f"c{len(out) + 1}"
                out[key] = {"tag": who, "born": self.date(e), "why": details or None, "parent": last.get(whom),
                            "founded_at": where, "capital": where}
                if details == "start" and who in self.start:
                    out[key] |= {k: self.start[who][k] for k in ("race", "faith")}
                last[who] = key
            elif kind == "WAR_START" and who in last:
                self.wars[last[who]] += 1
        for old, tag in living.items():                 # made by the game without a line in the log, some under a used tag
            c = self.data["countries"][tag]
            first = [int(x) for x in c["government"]["terms"][0]["start"].split(".")] if c["government"].get("terms") else None
            known = out.get(last.get(old))
            if not known or first and first[0] > known["born"][0] + 1 and c["founded_at"] != known["founded_at"]:
                last[old] = key = f"c{len(out) + 1}"
                out[key] = {"tag": old, "born": first, "why": "other", "parent": None, "founded_at": c["founded_at"]}
        self.now = {tag: last[old] for old, tag in living.items()}
        return out

    def living(self, tag):
        c, mine = self.data["countries"][tag], self.lands[tag]
        peoples, towns = Counter(), sorted(((self.people_in(p), p) for p in mine), reverse=True)
        for p in mine:
            for _, size, race, _, _, *rest in self.data["locations"][p]["pops"]:
                peoples[slot(race, rest)] += size
        main, total = f"{c['race']}_{c.get('people', 1)}", sum(peoples.values())
        return {
            "race": c["race"], "people": main, "faith": c["faith"], "rank": c["rank"], "capital": c["capital"],
            "government": c["government"]["type"], "lifestyle": self.faith.get(c["faith"], {}).get("lifestyle"),
            "locations": len(mine), "population": round(total, 1),
            "share_of_main_people": round(peoples[main] / total, 2) if total else 0,
            "largest_towns": [[p, round(n, 1)] for n, p in towns[:3]], "land": self.about(mine)}

    def neighbours(self, countries):
        """Living countries that touch each other by land or across a strait."""
        owner = {p: self.now[t] for t, mine in self.lands.items() for p in mine}
        for key in countries:
            if countries[key]["alive"]:
                near = {owner[o] for p in self.lands[countries[key]["tag"]]
                        for o in self.land[p]["neighbours"] + self.land[p]["straits"] if o in owner}
                countries[key]["neighbours"] = sorted(near - {key}, key=lambda k: int(k[1:]))

    # --- peoples --------------------------------------------------------------------------------

    def peoples(self, countries):
        where, styles, towns, faiths = (defaultdict(Counter) for _ in range(4))
        for place, v in self.data["locations"].items():
            for _, size, race, faith, _, *rest in v["pops"]:
                key = slot(race, rest)
                where[key][place] += size
                faiths[key][faith] += size
                styles[key][self.faith.get(faith, {}).get("lifestyle")] += size
                towns[key][v["rank"] in TOWNS] += size
        out = {}
        for one in self.lives:
            out[one["id"]] = {"race": peoples.race_of(one["slot"]), "born": self.date(one["born"]), "home": one["home"],
                              "parent": None if one["parent"] is None else self.lives[one["parent"]]["id"], "alive": "ended" not in one}
            if "ended" in one:
                into = one.get("into")
                out[one["id"]] |= {"ended": self.date(one["ended"]), "into": None if into is None else self.lives[into]["id"]}
        for key, places in sorted(where.items()):
            first = {"race": peoples.race_of(key), "born": None, "home": max(sorted(places), key=places.get), "parent": None, "alive": True}
            ruled = [k for k, c in countries.items() if c.get("people") == key]
            out[key] = {
                **out.get(key, first),
                "population": round(sum(places.values()), 1), "in_towns": shares(towns[key], 0).get(True, 0),
                "lifestyles": shares(styles[key]), "faiths": shares(faiths[key]), "land": self.about(places),
                "countries": len(ruled), "wars_begun": sum(countries[k]["wars_begun"] for k in ruled)}
        return out

    def about(self, places):
        """What the land is like; places: a list, or {place: weight}."""
        weight = places if isinstance(places, dict) else dict.fromkeys(places, 1)
        count = {k: Counter() for k in LAND}
        goods, coast = Counter(), Counter()
        for p, n in weight.items():
            for k in LAND:
                count[k][self.land[p][k]] += n
            goods[self.data["locations"][p]["good"]] += n
            coast[self.land[p]["coast"]] += n
        out = {k: shares(v) for k, v in count.items()}
        return out | {"goods": dict(list(shares(goods).items())[:TOP_GOODS]), "coast": shares(coast, 0).get(True, 0)}

    # --- faiths and gods ------------------------------------------------------------------------

    def faiths(self, countries):
        size, rulers = Counter(), Counter(c["faith"] for c in countries.values() if c["alive"])
        for v in self.data["locations"].values():
            for p in v["pops"]:
                size[p[3]] += p[1]
        born, awake = {}, self.data["awake"]
        for e in self.data["events"]:
            if e[3] == "SCHISM":
                born |= {side: {"born": self.date(e), "how": "schism", "from": e[7]} for side in (e[4], e[5])}
            elif e[3] == "HERESY":
                born[e[4]] = {"born": self.date(e), "how": "heresy", "from": e[5]}
            elif e[3] == "CONVERT" and e[5] in born and "place" not in born[e[5]]:
                born[e[5]]["place"] = e[6]              # the first country that followed
        out = {}
        for key, f in self.faith.items():
            out[key] = {k: f[k] for k in ("kind", "parent", "pantheon", "head", "gods", "lifestyle", "heresy")}
            out[key] |= {"awake": f["kind"] == "active" or key in awake, "population": round(size[key], 1),
                         "countries": rulers[key], **born.get(key, {})}
        return out

    # --- all of it ------------------------------------------------------------------------------

    def places(self, keys):
        out = {}
        for p in sorted(keys):
            v = self.land[p]
            out[p] = {"name": self.names[p], "x": v["x"], "y": v["y"], **{k: v[k] for k in LAND},
                      "good": self.data["locations"].get(p, {}).get("good") or v["goods"], "coast": v["coast"],
                      "landmass": v["landmass"], "region": v["region"], "people": round(self.people_in(p), 1),
                      "neighbours": v["neighbours"]}
        return out

    def result(self):
        countries = self.countries()
        self.neighbours(countries)
        peoples = self.peoples(countries)
        used = {p for c in countries.values() for p in (c["founded_at"], c.get("capital")) if p}
        used |= {p for c in countries.values() for p, _ in c.get("largest_towns", [])} | {p["home"] for p in peoples.values()}
        return {"seed": self.data["seed"], "from": self.date([1, 1, 1]), "now": self.date(list(map(int, self.data["save_date"].split(".")))),
                "countries": countries, "peoples": peoples, "faiths": self.faiths(countries),
                "gods": {g["id"]: {k: g[k] for k in ("name", "female", "aspects")} for g in self.world["gods"]},
                "pantheons": {p["id"]: p["gods"] for p in self.world["pantheons"]},
                "places": self.places(used & set(self.land)),
                "town_names": {lang: sorted({self.names[p][lang] for p in self.land}) for lang in content.LANGUAGES}}


def make(data, places=None):
    """places: the names of tools/placenames.py, if they are there already."""
    return Facts(data, places).result()


def dump(facts):
    """JSON with one line for each country, people, faith and place."""
    def line(x):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    parts = [f'"{k}":{{\n' + ",\n".join(f"{line(a)}:{line(b)}" for a, b in v.items()) + "}"
             if isinstance(v, dict) and v else f'"{k}":{line(v)}' for k, v in facts.items()]
    return "{" + ",\n".join(parts) + "}\n"


if __name__ == "__main__":
    import export
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    made = make(export.load(a.seed))
    a.out.write_text(dump(made), encoding="utf-8", newline="\n")
    print(", ".join(f"{len(made[k])} {k}" for k in ("countries", "peoples", "faiths", "places")))
