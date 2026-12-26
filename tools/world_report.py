"""A readable summary of a generated world."""
from collections import Counter

import content
import mapdata

TIE_TEXT = {"spouses": "{0} and {1} are married", "siblings": "{0} and {1} are siblings",
            "parent": "{0} is a parent of {1}", "friends": "{0} and {1} are friends",
            "unlikely friends": "{0} and {1} are friends in spite of their aspects",
            "former spouses": "{0} and {1} used to be married", "betrayal": "{0} betrayed {1}",
            "allies in aspect": "{0} and {1} share {2} as allies", "rivals in aspect": "{0} and {1} are rivals over {2}"}

KINDS = {"beast": "beast", "bodiless": "bodiless"}         # a god like a person is a god or a goddess


def table(head, rows):
    lines = [head, ["---"] * len(head), *rows]
    return ["| " + " | ".join(map(str, row)) + " |" for row in lines] + [""]


def report(world, countries):
    gods = {g["id"]: g for g in world["gods"]}
    aspects = content.aspects()
    styles, heresies = content.load("lifestyles")["lifestyles"], content.load("heresies")["heresies"]

    def en(god):
        return gods[god]["name"]["en"]

    out = [f"# World {world['seed']}", "", "Made by `tools/worldgen.py`. A is how wide a range of emotions feeds the god.",
           "", "## Gods", ""]
    out += table(["God", "", "Aspects", "Budget", "Spent", "A", "Note"], [
        [f"**{g['name']['en']}** {g['name']['ru']}", KINDS.get(g["form"]) or ("goddess" if g["female"] else "god"),
         "; ".join(aspects[a]["name"]["en"] for a in g["aspects"]), f"{g['budget']:.2f}", f"{g['spent']:.2f}",
         f"{g['audience']:.2f}", ", ".join(["esoteric"] * g["esoteric"] + ([g["look"]["en"]] if "look" in g else []))] for g in gods.values()])

    out += ["## Pantheons and faiths", ""]
    for p in world["pantheons"]:
        others = ", ".join(en(g) for g in p["gods"][1:])
        out += [f"### {en(p['head'])}" + (f" with {others}" if others else ""), ""]
        if p["rift"]:
            a, b = p["rift"]
            out += [f"Likeliest schism: {en(a)} against {en(b)} "
                    f"({world['relations'][a][b]:+} and {world['relations'][b][a]:+}).", ""]
        rows = []
        for f in world["faiths"]:
            if f["pantheon"] != p["id"] or f["kind"] != "active":
                continue
            family = [d for d in world["faiths"] if d["parent"] == f["id"]]
            heirs = "; ".join(d["name"]["en"] + ("" if d["lifestyle"] == f["lifestyle"] else
                                                f" ({styles[d['lifestyle']]['name']['en']})")
                              for d in family if d["kind"] == "successor")
            heresy = next(d for d in family if d["kind"] == "heresy")
            rows.append([f"**{f['name']['en']}** {f['name']['ru']}", styles[f["lifestyle"]]["name"]["en"], heirs,
                         heresy["name"]["en"]])
        out += table(["Faith", "Lifestyle", "Dormant successors", "Dormant heresy"], rows)

    land = mapdata.locations()
    out += [f"## {len(countries)} countries of year 1", ""]
    continents = ["europe", "asia", "africa", "america", "oceania"]
    kinds = {"race": {k: r["name"]["en"] for k, r in content.load("races")["races"].items()},
             "faith": {f["id"]: f["name"]["en"] for f in world["faiths"]}
             | {k: f["name"]["en"] for k, f in content.load("outcasts")["faiths"].items()},
             "government": {}}
    for kind, titles in kinds.items():
        rows = Counter(c[kind] for c in countries)
        place = Counter((c[kind], land[c["location"]]["continent"]) for c in countries)
        out += table([kind.title(), "Countries", *map(str.title, continents)],
                     [[f"**{titles.get(k, k)}**", n, *(place[k, x] or "" for x in continents)]
                      for k, n in rows.most_common()])

    out += ["## Ties", ""]
    for t in world["ties"]:
        shared = "; ".join(aspects[a]["name"]["en"] for a in t.get("aspects", []))
        out.append(f"- {TIE_TEXT[t['kind']].format(*map(en, t['gods']), shared)} ({t['value']:+})")
    out += ["", "## Relations", "", "How the god in the row feels about the god in the column, from -100 to 100.", ""]
    out += table(["", *map(en, gods)], [[f"**{en(a)}**", *("" if a == b else world["relations"][a][b] for b in gods)]
                                        for a in gods])
    out += ["## Teachings of the heresies", ""]
    out += [f"- **{h['name']['en']}**: {h['desc']['en']}" for k, h in heresies.items()
            if any(f["heresy"] == k for f in world["faiths"])]
    return "\n".join(out) + "\n"
