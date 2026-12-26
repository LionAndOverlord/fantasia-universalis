"""Read the hand-written content in data/*.yaml."""
from functools import cache

import yaml

from paths import ROOT

LANGUAGES = ["en", "ru"]


def parse(text):
    """YAML, with the fast parser where it is installed."""
    return yaml.load(text, getattr(yaml, "CSafeLoader", yaml.SafeLoader))


@cache
def load(name):
    """One file of data/, as written. It is shared between callers: do not change it."""
    return parse((ROOT / "data" / f"{name}.yaml").read_text(encoding="utf-8"))


@cache
def aspects():
    """{id: aspect with its price}, in the order of the draft."""
    data = load("aspects")
    return {a["id"]: {**a, "price": data["groups"][a["group"]]["price"]} for a in data["aspects"]}


@cache
def compatibility():
    """{(aspect, aspect): value from -60 to 40}, both ways round. The same aspect twice is left out."""
    spheres = list(load("spheres")["spheres"])
    table = load("spheres")["compatibility"]
    every = aspects()
    out = {(a, b): table[every[a]["sphere"]][spheres.index(every[b]["sphere"])]
           for a in every for b in every if a != b}
    for a, b, value in load("aspect_pairs")["pairs"]:
        out[a, b] = out[b, a] = value
    return out
