"""Facts about the map of Earth, read from the game files.

    python tools/mapdata.py            counts, for reading

locations() gives {location: {continent, subcontinent, region, area, province, topography,
vegetation, climate, goods, x, y, size, coast, landmass, neighbours, straits}} for every location that can be owned.
Reading the picture of the map takes a while, so the result is kept in .run/cache.
"""
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache

from paths import GAME_DIR, RUN_DIR

MAP = "in_game/map_data"
NOT_OWNABLE = ["sea_zones", "lakes", "impassable_mountains", "non_ownable"]
MIN_BORDER = 3                                  # pixels; less is only a touch of two corners
WIDTH, HEIGHT = 16384, 8192
STRIP = 256                                     # rows read at a time


def strip_comments(text):
    return re.sub(r"#[^\n]*", "", text)


def read(rel):
    return strip_comments((GAME_DIR / rel).read_text(encoding="utf-8-sig", errors="replace"))


@cache
def special():
    """{location: "sea_zones", "lakes", "impassable_mountains" or "non_ownable"}"""
    text, out = read(f"{MAP}/default.map"), {}
    for kind in NOT_OWNABLE:
        for block in re.findall(rf"^{kind}\s*=\s*\{{([^}}]*)\}}", text, re.M):
            out.update(dict.fromkeys(block.split(), kind))
    return out


@cache
def templates():
    """{location: {topography, vegetation, climate, raw_material, ...}}"""
    return {name: dict(re.findall(r"(\w+)\s*=\s*([\w.]+)", body)) for name, body in
            re.findall(r"^(\w+)\s*=\s*\{([^}]*)\}", read(f"{MAP}/location_templates.txt"), re.M)}


@cache
def hierarchy():
    """{location: [continent, subcontinent, region, area, province]}, in file order."""
    out, stack = {}, []
    for name, close, word in re.findall(r"(\w+)\s*=\s*\{|(\})|(\w+)", read(f"{MAP}/definitions.txt")):
        if name:
            stack.append(name)
        elif close:
            stack.pop()
        elif word in templates():               # other words are flags
            out[word] = list(stack)
    return out


def _strip(rgb, top):
    """Sums for the colours of one strip of the picture, and its borders."""
    import numpy as np
    part = rgb[top:top + STRIP + 1].astype(np.int64)
    part = (part[..., 0] << 16) | (part[..., 1] << 8) | part[..., 2]
    rows = part[:STRIP]
    keys, index = np.unique(rows, return_inverse=True)
    index, angle = index.ravel(), np.arange(WIDTH) * (2 * np.pi / WIDTH)
    sums = [np.bincount(index, None if w is None else np.broadcast_to(w, rows.shape).ravel(), len(keys)).tolist()
            for w in (None, np.sin(angle), np.cos(angle), np.arange(top, top + len(rows))[:, None])]
    borders = Counter()
    for a, b in [(rows, np.roll(rows, -1, axis=1)), (part[:-1], part[1:])]:         # the map wraps round
        differ = a != b
        low, high = np.minimum(a[differ], b[differ]), np.maximum(a[differ], b[differ])
        pairs, lengths = np.unique((low << 24) | high, return_counts=True)
        for p, v in zip(pairs.tolist(), lengths.tolist()):
            borders[p >> 24, p & 0xFFFFFF] += v
    return dict(zip(keys.tolist(), zip(*sums))), borders


def _picture():
    """{colour: (size, x, y)} and {(colour, colour): length of the border} from locations.png."""
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    rgb = np.asarray(Image.open(GAME_DIR / MAP / "locations.png"))
    assert rgb.shape == (HEIGHT, WIDTH, 3)
    total, borders = {}, Counter()
    with ThreadPoolExecutor(4) as pool:         # in strips: the whole picture would take gigabytes
        for sums, lengths in pool.map(lambda top: _strip(rgb, top), range(0, HEIGHT, STRIP)):
            borders.update(lengths)
            for k, v in sums.items():
                total[k] = [x + y for x, y in zip(total.get(k, (0, 0, 0, 0)), v)]
    centre = {}
    for k, (n, sin, cos, down) in total.items():    # a mean angle, because a location may lie across the edge
        x = math.atan2(sin, cos) / (2 * math.pi) * WIDTH % WIDTH
        centre[k] = (round(n), round(x), round(HEIGHT - 1 - down / n))
    return centre, borders


def _make():
    colours = {}
    for f in sorted((GAME_DIR / MAP / "named_locations").glob("*.txt")):
        for name, colour in re.findall(r"^\s*(\w+)\s*=\s*([0-9a-fA-F]+)", strip_comments(
                f.read_text(encoding="utf-8-sig", errors="replace")), re.M):
            colours[int(colour, 16)] = name
    centre, borders = _picture()
    near = defaultdict(set)
    for (a, b), length in borders.items():
        if a in colours and b in colours and length >= MIN_BORDER:
            near[colours[a]].add(colours[b])
            near[colours[b]].add(colours[a])
    straits = defaultdict(set)
    with open(GAME_DIR / MAP / "adjacencies.csv", encoding="utf-8-sig", errors="replace") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) > 2 and row[2] in ("sea", "canal"):
                straits[row[0]].add(row[1])
                straits[row[1]].add(row[0])

    dry = [x for x in hierarchy() if special().get(x) not in ("sea_zones", "lakes")]
    landmass, sizes = {}, Counter()             # joined by land borders, mountains included
    for start in dry:
        if start in landmass:
            continue
        group, todo = len(sizes), [start]
        landmass[start] = group
        while todo:
            here = todo.pop()
            sizes[group] += here not in special()
            for other in near[here]:
                if other not in landmass and other in hierarchy() and special().get(other) not in ("sea_zones", "lakes"):
                    landmass[other] = group
                    todo.append(other)

    where = {name: centre[c] for c, name in colours.items() if c in centre}
    out = {}
    for name in dry:
        if name in special():
            continue
        t, (continent, subcontinent, region, area, province) = templates()[name], hierarchy()[name]
        size, x, y = where.get(name, (0, 0, 0))
        out[name] = {
            "continent": continent, "subcontinent": subcontinent, "region": region, "area": area,
            "province": province,
            "topography": t.get("topography"), "vegetation": t.get("vegetation"), "climate": t.get("climate"),
            "goods": t.get("raw_material"), "x": x, "y": y, "size": size,
            "coast": any(special().get(o) == "sea_zones" for o in near[name]),
            "landmass": sizes[landmass[name]],  # how many ownable locations it has
            "neighbours": sorted(o for o in near[name] if o in templates() and o in hierarchy() and o not in special()),
            "straits": sorted(o for o in straits[name] if o in hierarchy() and o not in special())}
    return out


@cache
def locations():
    files = [GAME_DIR / MAP / n for n in ["locations.png", "default.map", "definitions.txt", "location_templates.txt",
                                          "adjacencies.csv", "named_locations/00_default.txt"]] + [__file__]
    stamp = hashlib.sha256(b"".join(open(f, "rb").read() for f in files)).hexdigest()
    kept = RUN_DIR / "cache" / "map.json"
    if kept.exists():
        data = json.loads(kept.read_text(encoding="utf-8"))
        if data["stamp"] == stamp:
            return data["locations"]
    out = _make()
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps({"stamp": stamp, "locations": out}), encoding="utf-8")
    return out


def distance(a, b):
    """Pixels between the centres of two locations (dicts); the map wraps round."""
    dx = abs(a["x"] - b["x"])
    return (min(dx, WIDTH - dx) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5


if __name__ == "__main__":
    land = locations()
    print(len(land), "locations")
    for key in ["continent", "topography", "vegetation", "climate", "coast"]:
        print(key, dict(Counter(v[key] for v in land.values()).most_common()))
    print("neighbours", dict(sorted(Counter(len(v["neighbours"]) for v in land.values()).items())))
    print("landmasses", sorted({v["landmass"] for v in land.values()}, reverse=True)[:20])
    print("alone", [k for k, v in land.items() if not v["neighbours"] and v["landmass"] > 1][:20])
    print("no size", [k for k, v in land.items() if not v["size"]][:20])
