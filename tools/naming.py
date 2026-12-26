"""Names for the countries, peoples and faiths of a finished history, in English and Russian.

    python tools/naming.py FACTS.json --out names.json --report names.md

The input is the JSON of the facts, nothing else: no save, no log, no files of the game. The words are in data/country_names,
faith_names, naming_words, naming_reasons and state_words, all weights and limits in data/naming_rules.

Order: peoples, then countries from the oldest to the youngest, then faiths. What a name says is true at the birth: it comes
from the first place of a country, its parent, its people. The facts of today only change how likely a kind of name is.
Every choice has a random number of its own, by the place and the date of the birth. So a new country in the input changes
only names that compete with it. A dead country gets a name when somebody needs it: a daughter, or an heir on its land.
"""
import argparse
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

import content
import names
from rng import Rng

LANGUAGES, GENDERS = content.LANGUAGES, ["m", "f", "n", "pl"]
SPECIAL = ["committee", "blood", "ruins"]
AXES = {"topography": "topography", "vegetation": "vegetation", "climate": "climate", "goods": "good", "coast": "coast"}
CASES = ["", "_gen", "_dat", "_acc", "_ins", "_prep"]


def rules():
    return content.load("naming_rules")


def words():
    return content.load("naming_words")


def plain(text):
    """What must differ between two names: ё counts as е."""
    return text.casefold().replace("ё", "е")


# --- Russian ------------------------------------------------------------------------------------

def agree(adjective, gender):
    """Временный: Временная, Временное, Временные. Only for masculine forms on -ый, -ий, -ой."""
    if isinstance(adjective, list):                                     # all four are written out
        return adjective[GENDERS.index(gender)]
    root, before = adjective[:-2], adjective[-3]
    soft = adjective.endswith("ий") and before not in "гкхжчшщ"
    endings = {"m": adjective[-2:], "f": "яя" if soft else "ая", "n": "ее" if soft or before in "жчшщ" and adjective[-2:] != "ой" else "ое",
               "pl": "ие" if soft or before in "гкхжчшщ" else "ые"}
    return root + endings[gender]


def adjective_cases(form, animate=False):
    """Six cases of an adjective or a participle, by its nominative in any gender."""
    root, end, before = form[:-2], form[-2:], form[-3]
    hushing, hard_i = before in "жчшщ", "и" if before in "гкхжчшщ" else "ы"
    if form in ["Третий", "Олений", "Овечий"]:
        ends = ["ий", "ьего", "ьему", "ий", "ьим", "ьем"]
    elif end == "ья":
        root, ends = form[:-1], ["я", "ей", "ей", "ю", "ей", "ей"]
    elif end == "ье":
        root, ends = form[:-1], ["е", "его", "ему", "е", "им", "ем"]
    elif end == "ьи":
        root, ends = form[:-1], ["и", "их", "им", "и", "ими", "их"]
    elif end == "ая":
        o = "е" if hushing and form != "Чужая" else "о"
        ends = ["ая", o + "й", o + "й", "ую", o + "й", o + "й"]
    elif end == "яя":
        ends = ["яя", "ей", "ей", "юю", "ей", "ей"]
    elif end == "ое":
        ends = ["ое", "ого", "ому", "ое", hard_i + "м", "ом"]
    elif end == "ее":
        ends = ["ее", "его", "ему", "ее", "им", "ем"]
    elif end in ["ые", "ие"]:
        ends = [end, end[0] + "х", end[0] + "м", end[0] + "х" if animate else end, end[0] + "ми", end[0] + "х"]
    elif end == "ий" and before not in "гкх":
        ends = ["ий", "его", "ему", "ий", "им", "ем"]
    elif end in ["ый", "ой", "ий"]:
        ends = [end, "ого", "ому", end, hard_i + "м", "ом"]
    else:
        raise ValueError(f"cannot decline the adjective '{form}'")
    return [root + e for e in ends]


def noun_cases(word, gender):
    """Six cases of a noun of the simple patterns; the others are written out in data/naming_words.yaml."""
    irregular = words()["irregular"]
    if word in irregular:
        return [word, *irregular[word]]
    root, last = word[:-1], word[-1]
    if word.endswith("ия"):
        ends = ["я", "и", "и", "ю", "ей", "и"]
    elif word.endswith("ие"):
        ends = ["е", "я", "ю", "е", "ем", "и"]
    elif word.endswith("ье"):
        ends = ["е", "я", "ю", "е", "ем", "е"]
    elif last == "а":
        o = "е" if word[-2] in "жчшщц" else "о"
        ends = ["а", "и" if word[-2] in "гкхжчшщ" else "ы", "е", "у", o + "й", "е"]
    elif last == "я":
        ends = ["я", "и", "е", "ю", "ей", "е"]
    elif last == "о":
        ends = ["о", "а", "у", "о", "ом", "е"]
    elif last == "е":                                                   # Солнце
        ends = ["е", "а" if word[-2] in "цжчшщ" else "я", "у" if word[-2] in "цжчшщ" else "ю", "е", "ем", "е"]
    elif last == "ь" and gender == "f":
        ends = ["ь", "и", "и", "ь", "ью", "и"]
    elif last == "ь":
        ends = ["ь", "я", "ю", "ь", "ем", "е"]
    elif last == "й":
        ends = ["й", "я", "ю", "й", "ем", "е"]
    elif gender == "m":
        root, ends = word, ["", "а", "у", "", "ем" if last in "жчшщц" else "ом", "е"]
    else:
        raise ValueError(f"cannot decline '{word}'")
    return [root + e for e in ends]


def is_adjective(word):
    return re.search("(ый|ий|ой|ая|яя|ое|ее|ые|ие|ья|ье)$", word) is not None and len(word) > 3


def phrase_cases(title, gender):
    """Leading adjectives and the first noun change, what follows stays: Стук В Полночь, Стука В Полночь."""
    if title in words()["phrases"]:
        return [title] * 6
    if title in words()["irregular"]:
        return [title, *words()["irregular"][title]]
    parts, done = title.split(), []
    while len(parts) > 1 and (is_adjective(parts[0]) or parts[0] == "Ничей"):
        first = parts.pop(0)
        done.append(noun_cases(first, gender) if first == "Ничей" else adjective_cases(first))
    noun = noun_cases(parts[0], gender)
    animate = noun[3] == noun[1] != noun[0] and gender in ["m", "pl"]
    if animate:
        done = [adjective_cases(d[0], True) if gender == "pl" else [*d[:3], d[1], *d[4:]] for d in done]
    return [" ".join([*(d[i] for d in done), noun[i], *parts[1:]]) for i in range(6)]


def two(first, noun):
    """An adjective in six cases before a noun in six cases."""
    return [f"{a} {b}" for a, b in zip(first, noun)]


def town_stem(ru):
    """Сандестов: сандестовск-; the stem of the adjective of a town or a made-up word."""
    if ru.endswith("кк"):
        return (ru[:-1] + "ск").lower()
    for ending, new in content.load("country_names")["adjective_endings"]:
        if ru.endswith(ending):
            return (ru[:len(ru) - len(ending)] + new).lower()


def capital(text):
    return text[0].upper() + text[1:]


# --- the facts ----------------------------------------------------------------------------------

class World:
    """The facts with everything that is asked about them many times."""

    def __init__(self, facts):
        self.facts, self.seed = facts, facts["seed"]
        self.countries, self.peoples = facts["countries"], facts["peoples"]
        self.faiths, self.places = facts["faiths"], facts["places"]
        self.living = [k for k, c in self.countries.items() if c["alive"]]
        self.daughters = Counter(c["parent"] for c in self.countries.values() if c.get("parent"))
        self.towns = {lang: {plain(t) for t in facts["town_names"][lang]} for lang in LANGUAGES}
        self.uid, seen = {}, Counter()
        for key in sorted(self.countries, key=number):                  # not the number: it moves when a line is added
            c = self.countries[key]
            uid = f"{c['founded_at']}|{c.get('born')}|{c.get('why')}"
            seen[uid] += 1
            self.uid[key] = uid if seen[uid] == 1 else f"{uid}|{seen[uid]}"
        self.began = defaultdict(list)                                  # place: [the dead countries that began or ended there]
        for key, c in self.countries.items():
            if not c["alive"]:
                for place in {c["founded_at"], c["capital"] if "ended" in c else c["founded_at"]}:
                    self.began[place].append(key)
        self.all_places = Near({p: (v["x"], v["y"]) for p, v in self.places.items()})
        self.seats = Near({k: self.at(self.countries[k]["founded_at"]) for k in self.living})

    def rng(self, *key):
        return Rng(self.seed, "naming", *key)

    def at(self, place):
        return self.places[place]["x"], self.places[place]["y"]

    def age(self, key):
        """Sorts from the oldest; those without a date come last."""
        c = self.countries[key]
        return (c.get("born") or [9999, 1, 1], self.uid[key])

    def year(self, key):
        born = self.countries[key].get("born")
        return born and born[0]

    def founder(self, key, field="people"):
        """The people at the birth; a history that does not know it has only the last one."""
        c = self.countries[key]
        return c.get(f"first_{field}", c.get(field))

    @cache
    def race(self, key):
        """(race, whether the facts name it). For a dead country without a race: that of its nearest known ancestor."""
        seen, at = set(), key
        while at and at not in seen:
            seen.add(at)
            people = self.countries[at].get("first_people")
            race = self.peoples[people]["race"] if people in self.peoples else self.countries[at].get("race")
            if race:
                return race, at == key
            at = self.countries[at].get("parent")
        return speech_of(self.places[self.countries[key]["founded_at"]]["name"]["en"]), False

    @cache
    def around(self, place):
        return self.all_places.nearest(self.at(place), rules()["nearest"]["places"], place)

    @cache
    def lacking(self, place, word_key):
        """(how many of the nearest places do not fit a word, how many were compared)"""
        near = self.around(place)
        return sum(not fits(self.places[p], condition(word_key)) for p in near), len(near)

    def distinct(self, place, word_key):
        """Whether the place fits the word and nearly none of the places around it does."""
        if condition(word_key) is None or not fits(self.places[place], condition(word_key)):
            return False
        lacking, compared = self.lacking(place, word_key)
        return compared > 2 and compared - lacking <= rules()["nearest"]["share"] * compared


class Near:
    """The nearest points on a map that is round from west to east."""
    CELL = 256

    def __init__(self, points):
        self.points, self.width = points, rules()["map_width"]
        self.columns, self.cells = max(1, self.width // self.CELL), defaultdict(list)
        for key, (x, y) in points.items():
            self.cells[int(x % self.width // self.CELL), int(y // self.CELL)].append(key)

    def distance(self, a, b):
        return math.hypot(*shift(a, b))

    def nearest(self, at, n, but=None):
        column, row, ring, found = int(at[0] % self.width // self.CELL), int(at[1] // self.CELL), 0, []
        while ring <= self.columns:
            wide = range(-ring, ring + 1) if 2 * ring + 1 <= self.columns else range(self.columns)
            for dx in wide:
                for dy in range(-ring, ring + 1):
                    if max(abs(dx), abs(dy)) == ring or 2 * ring + 1 > self.columns:
                        found += self.cells.get(((column + dx) % self.columns, row + dy), [])
            close = [k for k in set(found) if k != but and self.distance(at, self.points[k]) <= ring * self.CELL]
            if len(close) >= n:
                break
            ring += 1
        every = {k for k in found if k != but}
        return sorted(every, key=lambda k: (self.distance(at, self.points[k]), k))[:n]


def shift(a, b):
    """How far b lies east and north of a, the short way round."""
    width = rules()["map_width"]
    return (b[0] - a[0] + width / 2) % width - width / 2, b[1] - a[1]


# --- the words of the land ----------------------------------------------------------------------

@cache
def vocabulary():
    """(landforms, front words) by id, without those that the facts cannot prove."""
    data, unused = content.load("country_names"), rules()["unused_fronts"]
    lands = {w["id"]: w for w in data["landforms"] if "needs" not in w}
    return lands, {w["id"]: w for w in data["front_words"] if w["id"] not in unused}


@cache
def condition(word_key):
    """What the land must have for a word; word_key is ("land" or "front", id)."""
    when = vocabulary()[word_key[0] == "front"][word_key[1]].get("when")
    if when is None:
        return None
    return when if isinstance(when, list) else [when]


def fits(place, options):
    return witness(place, options) is not None


def witness(place, options):
    """The facts of a place that make a condition true, [[axis, value], ...], or None."""
    for option in options:
        found = []
        for axis, wanted in option.items():
            value = place.get(AXES.get(axis))                           # "island" is not in the facts
            if value is None or value is not wanted and (wanted is True or value not in wanted):
                break
            found.append([axis, value])
        else:
            return found
    return None


@cache
def join(front_id, land_id):
    """The two words as a name, joined or apart: [{en, ru, gender, stem}], the better one first. Empty if they do not go together."""
    data, (lands, fronts) = content.load("country_names"), vocabulary()
    front, land = fronts[front_id], lands[land_id]
    if (front_id not in land.get("with", [front_id]) or land_id not in front.get("with", [land_id])
            or land_id in front.get("not_with", []) or front_id == land_id):
        return []
    glued = front["en"].endswith("-") or land["en"].startswith("-")
    en = front["en"].rstrip("-") + land["en"].lstrip("-").lower() if glued else f"{front['en']} {land['en']}"
    left, right, out = front["ru"].rstrip("-"), land["ru"].lstrip("-"), []
    if left[-1] != right[0]:
        cases = [left + c for c in land["cases"]] if "cases" in land else noun_cases(left + right, land["gender"])
        out.append({"en": en, "ru": cases, "gender": land["gender"], "stem": (left + land["stem"]).lower()})
    if "apart" in front:
        noun = land["word"]
        cases = two(adjective_cases(front["apart"][GENDERS.index(noun["gender"])]), noun["cases"])
        out.append({"en": en, "ru": cases, "gender": noun["gender"], "stem": land.get("word_stem", land["stem"]).lower()})
        seam = left[-1] in "аеёиоу" and right[0] in "аеёиоу"            # Медоуступье
        seam = seam or land_id in rules()["apart"]["lands"] or front_id in rules()["apart"]["fronts"]
        if len(out) == 2 and (seam or len(out[0]["ru"][0]) > rules()["longest_joined"]):
            out.reverse()
    famous = {plain(n) for source in [data["bad_fragments"]["names"], words()["earth"]] for lang in LANGUAGES for n in source[lang]}
    return [n for n in out if not {plain(n["en"]), plain(n["ru"][0])} & famous]


@cache
def alone(land_id):
    land = vocabulary()[0][land_id]
    if not land["alone"]:
        return []
    return [{"en": land["en"], "ru": land["word"]["cases"], "gender": land["word"]["gender"],
             "stem": land.get("word_stem", land["stem"]).lower()}]


@cache
def speech():
    """{start of a town: race}"""
    return {start: race for race, parts in content.load("names")["races"].items() for start in parts["start"]}


def speech_of(town):
    """The race whose word a town has: Sandestow is human."""
    return next((race for start, race in sorted(speech().items(), key=lambda x: -len(x[0])) if town.startswith(start)), "human")


def made_word(start, middle, ending):
    en = start + middle + ending
    ru = names.cyrillic(en)
    gender = "f" if ru.endswith("ия") else "m"
    return {"en": en, "ru": noun_cases(ru, gender), "gender": gender, "stem": town_stem(ru)}


def stammers(word):
    """Grukukan, Shagagan, Thrundorund"""
    return re.search(r"(\w\w)\1|(\w{3})\w{0,2}\2", word.lower()) is not None


def syllables(word):
    return len(re.findall("[aeiouy]+", word.lower()))


def nearly(word):
    """What all words have in common that differ from this one in one letter: *aremar, B*remar..."""
    return {word[:i] + "*" + word[i + 1:] for i in range(len(word))}


def territory(town):
    """Сандестов: Сандестовье. The land of a town, or None."""
    out = {}
    for lang in LANGUAGES:
        ending, new = next(rule for rule in words()["territory"][lang] if town[lang].endswith(rule[0]))
        if new is None or len(town[lang]) > rules()["capital_rules"]["longest_town"] or syllables(town["en"]) >= rules()["most_syllables"]:
            return None
        out[lang] = town[lang][:len(town[lang]) - len(ending)] + new
    gender = "n" if out["ru"].endswith("ье") else "f"
    return {"en": out["en"], "ru": noun_cases(out["ru"], gender), "gender": gender, "stem": town_stem(town["ru"])}


def under(name):
    """Гиммар: Подгиммарье. None if the old name is not one simple word."""
    ru = name["ru"][0]
    if " " in name["en"] or " " in ru or name["gender"] == "n" or name["gender"] == "pl":
        return None
    root = ru.removesuffix("ия")
    if root[-1] in "аеиоуыэюяйь" or root[0] in "АЕЁИОУЭЮЯ":
        return None
    new = "Под" + root.lower() + "ье"
    return {"en": "Under" + name["en"].lower(), "ru": noun_cases(new, "n"), "gender": "n", "stem": town_stem("Под" + root.lower())}


def state_word(government, rank, lifestyle):
    """The word of the state in English, by data/state_words.yaml."""
    data = content.load("state_words")
    rows = data["states"].get(government) or data["states"]["monarchy"]
    column = data["ranks"].index(rank) if rank in data["ranks"] else 0
    word = rows.get(lifestyle, rows["default"])[column]
    return rows["default"][column] if word == "-" else word


# --- the choice of names ------------------------------------------------------------------------

class Naming:
    def __init__(self, facts):
        self.world = World(facts)
        self.taken = {lang: set() for lang in LANGUAGES}                # besides the towns
        self.countries, self.peoples, self.faiths = {}, {}, {}
        self.uses, self.nearly = Counter(), set()                       # of made-up countries

    # --- used by all ---

    def free(self, name, longest=None):
        return (plain(name["en"]) not in self.taken["en"] and plain(name["en"]) not in self.world.towns["en"]
                and plain(name["ru"][0]) not in self.taken["ru"] and plain(name["ru"][0]) not in self.world.towns["ru"]
                and max(len(name["en"]), len(name["ru"][0])) <= (longest or rules()["longest"]))

    def take(self, name):
        for lang, text in [("en", name["en"]), ("ru", name["ru"][0])]:
            self.taken[lang].add(plain(text))

    def run(self):
        self.name_peoples()
        self.name_countries()
        self.name_faiths()
        return {"seed": self.world.seed, "countries": self.countries, "peoples": self.peoples, "faiths": self.faiths}

    # --- peoples ---

    def name_peoples(self):
        w, p = self.world, rules()["peoples"]
        order = sorted(w.peoples, key=lambda k: (w.peoples[k].get("born") or [0, 1, 1], number(k)))
        limits, count, used, seen = p["limits"], Counter(), set(), Counter()
        for key in order:
            one, r = w.peoples[key], w.rng("people", key, w.peoples[key].get("born"))
            race, options = one["race"], {}
            for kind in ["land", "town", "lifestyle"]:
                if count[kind] < math.ceil(limits[kind] * len(order)):
                    found = getattr(self, f"people_{kind}")(one, used, r)
                    if found:
                        options[kind] = found
            while True:
                kind = r.weighted({k: p["weights"][k] for k in options}) if options else "made"
                name, evidence, mark = options.pop(kind) if options else self.people_made(one, r)
                if self.free(name):
                    break
            if mark:
                used.add((race, mark))
            count[kind] += 1
            self.take(name)
            evidence |= {"kind": kind, "race": race, "later": seen[race] > 0}
            seen[race] += 1
            if r.chance(p["nickname"]):
                left = [n for n in content.load("country_names")["peoples"]["nicknames"] if (race, n["en"]) not in used]
                if left:
                    nick = r.pick(left)
                    used.add((race, nick["en"]))
                    name["nickname"] = {"en": nick["en"], "ru": nick["ru"]}
            self.peoples[key] = self.finish("people", key, name, evidence)

    def people_adjective(self, race, en, ru, stem=None):
        """Горные орки, Горная нежить."""
        data = words()["races"][race]
        if data.get("gender") == "f":
            ru = ru[:-2] + ("ая" if ru.endswith("ые") or ru[-3] in "гкхжчшщ" else "яя")
        root = ru[:-2].lower()
        front = root + ("е" if ru[-2:] in ["ие", "яя"] and root[-1] not in "гкх" else "о")
        return {"en": f"{en} {data['en']}", "ru": two(adjective_cases(ru, True), data["ru"]), "gender": data.get("gender", "pl"),
                "stem": stem or front + data["stem"]}

    def people_land(self, one, used, r):
        """The first people of its race on such land."""
        place, land = self.world.places[one["home"]], one.get("land")
        found = []
        for word in content.load("country_names")["peoples"]["land"]:
            facts = witness(place, [word["when"]])
            if facts and (land is None or all(share_of(land, axis, word["when"][axis]) >= rules()["peoples"]["land"] for axis, _ in facts)):
                found.append((word, facts))
        # Words with the same condition are one claim: after Mountain Orcs no Crag Orcs.
        found = [(w, f) for w, f in found if (one["race"], str(f[0])) not in used]
        if not found:
            return None
        first = min(range(len(found)), key=lambda i: (["topography", "coast", "vegetation", "climate"].index(found[i][1][0][0])
                                                      + 4 * (found[i][1][0][1] == "flatland"), self.uses["people", found[i][0]["en"]], i))
        word, facts = found[first]
        self.uses["people", word["en"]] += 1
        return self.people_adjective(one["race"], word["en"], word["ru"]), {"word": word["en"], "facts": facts}, str(facts[0])

    def people_town(self, one, used, r):
        if (one.get("in_towns") or 0) < rules()["peoples"]["town"] and not one.get("parent"):
            return None
        town = self.world.places[one["home"]]["name"]
        stem = town_stem(town["ru"])
        return self.people_adjective(one["race"], town["en"], capital(stem) + "ие", stem), {"town": one["home"]}, None

    def people_lifestyle(self, one, used, r):
        style, share = max(one.get("lifestyles", {}).items(), key=lambda x: x[1], default=(None, 0))
        if share < rules()["peoples"]["lifestyle"] or style in [None, "None", "null"] or (one["race"], style) in used:
            return None
        word = r.pick(content.load("country_names")["peoples"]["lifestyles"][style])
        return self.people_adjective(one["race"], word["en"], word["ru"]), {"word": word["en"], "lifestyle": style}, style

    def people_made(self, one, r):
        race, data = one["race"], words()["races"][one["race"]]
        parts = content.load("names")["races"][race]
        for attempt in range(2000):
            middle = "" if attempt < 30 else r.pick(parts["middle"])
            start, ending = r.pick(parts["start"]), r.pick(data["endings"])
            base, ru = start + middle + ending, names.cyrillic(start + middle + ending)
            if data.get("gender") == "f":
                stem = town_stem(ru)
                name = {"en": f"{base} Undead", "ru": two(adjective_cases(capital(stem) + "ая"), data["ru"]), "gender": "f", "stem": stem}
            else:
                i = "и" if ru[-1] in "гкх" else "ы"
                name = {"en": base + "s", "ru": [ru + e for e in [i, "ов", "ам", "ов", "ами", "ах"]], "gender": "pl", "stem": town_stem(ru)}
            if self.free(name) and not stammers(base) and self.uses["start", start] < 1 + attempt // 40:
                break
        self.uses["start", start] += 1
        return name, {"start": start, "end": middle + ending, "base": [base, ru]}, None

    # --- countries: which kind ---

    def prepare(self):
        """The nearest living countries of each one, and the one country that each people can name: a horde first, then the oldest."""
        w = self.world
        self.near = {k: w.seats.nearest(w.seats.points[k], rules()["neighbours"], k) for k in w.living}
        first = {}
        for key in sorted((k for k in w.living if self.is_one_people(k)), key=lambda k: (not self.is_horde(k), w.age(k))):
            first.setdefault(w.founder(key), key)
        self.people_country = set(first.values())

    def name_countries(self):
        w = self.world
        self.prepare()
        plan = self.plan()
        needed, queue = set(), [self.source(k, kinds) for k, kinds in plan.items()]
        while queue:                                                    # the dead whose names somebody needs
            key = queue.pop()
            if key and key not in plan and key not in needed:
                needed.add(key)
                plan[key] = self.plan_dead(key)
                queue.append(self.source(key, plan[key]))
        settled = set()
        for key in sorted(plan, key=w.age):
            stack = [key]                                               # a parent of the same day comes first
            while stack:
                source = self.source(stack[-1], plan[stack[-1]])
                if source and source not in settled and source not in stack:
                    stack.append(source)
                    continue
                one = stack.pop()
                if one not in settled:
                    settled.add(one)
                    self.name_country(one, plan[one])

    def source(self, key, kinds):
        """The country whose name the first choice needs."""
        if kinds[0] == "family":
            return self.world.countries[key]["parent"]
        return self.older(key) if kinds[0] in ["heir", "ruins"] else None

    def kinds_of(self, key):
        """{kind: weight} of everything that the facts allow for this country."""
        w, c, r = self.world, self.world.countries[key], rules()
        out, race = {"made": 1}, w.race(key)[0]
        if w.founder(key, "faith") == "faith_apostate" and c.get("government") == "republic":
            out["committee"] = 1
        elif race == "vampire" and w.founder(key, "faith") == "faith_blood":
            out["blood"] = 1
        if self.older(key):
            foreign = w.race(self.older(key)) != (race, True) and w.race(self.older(key))[1]
            out["ruins" if foreign and w.race(key)[1] else "heir"] = 1
        if c.get("parent") in w.countries and w.age(c["parent"]) <= w.age(key):
            out["family"] = r["family_weight"].get(c["why"], 0)
        if key in self.people_country:
            out["people"] = r["people_horde"] if self.is_horde(key) else 1
        out["capital"] = self.capital_weight(key)
        if self.land_words(c["founded_at"]):
            now = c.get("land")
            facts = {tuple(f) for front, land in self.land_words(c["founded_at"]) for f in self.claims(c["founded_at"], front, land)}
            kept = now is None or any(share_of(now, axis, [value]) > 0 for axis, value in facts)
            out["land"] = 1 if kept else r["lost_land"]
        return {k: v * r["kinds"][k]["weight"] for k, v in out.items() if v}

    def plan(self):
        """{living country: its kinds in the order in which it takes them}. A full kind keeps those who want it most.

        Each country and kind has one number, -ln(u) / weight: the smallest one wins, for the country and for the kind.
        """
        w, r = self.world, rules()["kinds"]
        wish = {}
        for key in w.living:
            wish[key] = {kind: -math.log(1 - w.rng("kind", w.uid[key], kind).random()) / weight for kind, weight in self.kinds_of(key).items()}
        order = {key: sorted(kinds, key=kinds.get) for key, kinds in wish.items()}
        self.room = {kind: math.floor(k["limit"] * len(w.living)) for kind, k in r.items()}
        step, inside, queue = dict.fromkeys(order, 0), defaultdict(set), sorted(order, key=w.age, reverse=True)
        while queue:
            key = queue.pop()
            kind = order[key][step[key]]
            inside[kind].add(key)
            if len(inside[kind]) > self.room[kind]:
                out = max(inside[kind], key=lambda k: (wish[k][kind], w.uid[k]))
                inside[kind].remove(out)
                step[out] += 1                                          # "made" has no limit, so there is always a next one
                queue.append(out)
        self.promised = Counter({kind: len(keys) for kind, keys in inside.items()})
        return {key: order[key][step[key]:] for key in order}

    def plan_dead(self, key):
        possible, dead = self.kinds_of(key), rules()["dead"]
        weights = {k: dead[k] for k in possible if k in dead}
        return sorted(weights, key=lambda kind: -math.log(1 - self.world.rng("kind", self.world.uid[key], kind).random()) / weights[kind])

    @cache
    def older(self, key):
        """The dead country that began, or had its last capital, where this one was founded, if it was worth an heir."""
        w, c, r = self.world, self.world.countries[key], rules()["worth_an_heir"]
        family, at = set(), c.get("parent")
        while at in w.countries and at not in family:
            family.add(at)
            at = w.countries[at].get("parent")
        found = []
        for o in w.began.get(c["founded_at"], []):
            old = w.countries[o]
            if o == key or o in family or not old.get("born") or not c.get("born"):
                continue
            if "ended" in old:
                known = old["ended"] < c["born"] and (old.get("most") or 0) >= r["most"]
            else:
                known = w.daughters[o] >= r["daughters"] and old["born"][0] + r["years"] <= c["born"][0]
            if known:
                found.append(o)
        return max(found, key=w.age) if found else None

    def is_one_people(self, key):
        c = self.world.countries[key]
        return (c.get("share_of_main_people") or 0) >= rules()["least_share_of_people"] and self.world.founder(key) == c.get("people")

    def is_horde(self, key):
        c = self.world.countries[key]
        return c.get("government") == "steppe_horde" or c.get("lifestyle") == "horde"

    def capital_weight(self, key):
        c, r = self.world.countries[key], rules()
        first = c["capitals"][0][1] if c.get("capitals") else c["founded_at"]
        towns = c.get("largest_towns")
        if not c["alive"] or not towns or c["capital"] != first or towns[0][0] != first or not territory(self.world.places[first]["name"]):
            return 0
        if c["locations"] == 1:
            return r["capital_weight"]["single"]
        if c.get("rank") in r["crowns"]:
            return r["capital_weight"]["crown"]
        large = c["locations"] >= r["capital_rules"]["locations"]
        return r["capital_weight"]["towers"] if large and towns[0][1] >= r["capital_rules"]["times"] * towns[1][1] else 0

    # --- countries: the words ---

    def name_country(self, key, kinds):
        w = self.world
        living = w.countries[key]["alive"]
        for i, kind in enumerate(kinds):
            if i and kind != "made":                                    # a second choice needs room, and a name that is there already
                if living and self.promised[kind] >= self.room[kind] or self.source(key, [kind]) and self.source(key, [kind]) not in self.countries:
                    continue
            made = getattr(self, f"country_{kind}")(key, w.rng("word", w.uid[key], kind))
            if made:
                break
        else:
            made, kind = self.country_made(key, w.rng("word", w.uid[key], "last")), "made"
        if living and kind != kinds[0]:
            self.promised[kinds[0]] -= 1
            self.promised[kind] += 1
        name, evidence = made
        self.take(name)
        evidence["kind"] = kind
        if living:
            for word in evidence.get("words", []):
                self.uses[tuple(word)] += 1
        if living and kind == "family":
            self.uses["root", name["root"]["key"]] += 1
        self.countries[key] = self.finish("country", key, name, evidence)

    def open(self, key, word):
        """Whether a word is not used too often in the world, nor by a neighbour."""
        if not self.world.countries[key]["alive"]:
            return True
        limit = rules()["uses"].get(word[0])
        if limit and self.uses[word] >= math.ceil(limit * len(self.world.living)):
            return False
        return all(list(word) not in self.countries[n]["why"].get("words", []) for n in self.near[key] if n in self.countries)

    @cache
    def land_words(self, place):
        """Pairs of a front word and a landform that are true here, one of them nowhere near; None is a landform alone."""
        w, (lands, fronts), here = self.world, vocabulary(), self.world.places[place]
        good_lands = [i for i in lands if fits(here, condition(("land", i)))]
        good_fronts = [i for i in fronts if condition(("front", i)) and fits(here, condition(("front", i)))]
        rare = {(part, i) for part, ids in [("land", good_lands), ("front", good_fronts)] for i in ids if w.distinct(place, (part, i))}
        pairs = [(f, i) for f in good_fronts for i in good_lands if (("front", f) in rare or ("land", i) in rare) and join(f, i)]
        return pairs + [(None, i) for i in good_lands if ("land", i) in rare and alone(i)]

    def claims(self, place, front, land):
        """The facts of the word that is rare here; the front word first."""
        keys = [k for k in [("front", front), ("land", land)] if k[1] and self.world.distinct(place, k)]
        return witness(self.world.places[place], condition(keys[0])) if keys else []

    def country_land(self, key, r):
        w, place = self.world, self.world.countries[key]["founded_at"]
        pairs = list(self.land_words(place))
        if w.countries[key].get("why") == "start" and w.countries[key].get("born"):
            pairs += [("first", i) for f, i in pairs if f is None and join("first", i)]
        order = sorted(pairs, key=lambda pair: (r.random() + (3 if pair[0] is None else 0)
                                                + 2 * (self.uses["landform", pair[1]] + self.uses["front", pair[0]]) / max(20, len(w.living) * 0.02)))
        for front, land in order:
            used = [("landform", land)] + ([("front", front)] if front else [])
            if not all(self.open(key, word) for word in used):
                continue
            for form in join(front, land) if front else alone(land):
                if self.free(form):
                    rare = ("front", front) if front and front != "first" and w.distinct(place, ("front", front)) else ("land", land)
                    lacking, compared = w.lacking(place, rare)
                    name = {**form, "root": {"key": f"land {land}", "land": land}}
                    return name, {"words": listed(used), "rare": list(rare), "facts": witness(w.places[place], condition(rare)),
                                  "place": place, "lacking": lacking, "places": compared}
        return None

    @cache
    def endings(self, race, start):
        """Every start has endings of its own, or a world has a Baremar, a Daremar, a Garemar and a Taremar."""
        every = content.load("country_names")["country_endings"][race]
        return sorted(every, key=lambda e: self.world.rng("ending", race, start, e).random())[:rules()["endings_of_a_start"]]

    def country_made(self, key, r):
        w, race = self.world, self.world.race(key)[0]
        parts = content.load("names")["races"][race]
        for attempt in range(5000):                                     # a free short word, then one with a middle, then with two
            start = r.pick(parts["start"])
            ending, middle = r.pick(self.endings(race, start)), r.pick(parts["middle"]) if attempt >= 60 else ""
            if attempt >= 3000:
                middle += r.pick(parts["middle"])
            name = made_word(start, middle, ending)
            used = [("start", start), ("ending", ending)]
            if not name["ru"][0].startswith(names.cyrillic(start)[:-1]):    # Dalevan would be Дейлван, and Dalia Далия
                continue
            twin = start[-1].lower() == ending[1] or attempt < 2000 and nearly(name["en"]) & self.nearly
            if self.free(name) and not twin and not stammers(name["en"]) and all(self.open(key, word) for word in used):
                name["root"] = {"key": name["en"], "word": [name["en"], name["ru"][0]]}
                self.nearly |= nearly(name["en"])
                return name, {"words": listed(used), "start": start, "end": middle + ending, "race": race}
        raise ValueError(f"no words are left for the {race}")

    def country_family(self, key, r):
        w, c = self.world, self.world.countries[key]
        parent = self.countries.get(c["parent"])
        if not parent or "root" not in parent:
            return None
        root = parent["root"]
        if c["alive"] and self.uses["root", root["key"]] >= rules()["family_rules"]["per_root"]:
            return None
        place = w.places[c["founded_at"]]
        fronts = vocabulary()[1]
        relations = self.relations(key)
        choices = []                                                    # [(how good, front word or kin word, forms)]
        if "land" in root:
            true = [f for f in fronts if condition(("front", f)) and fits(place, condition(("front", f)))]
            for f in dict.fromkeys(true + relations):
                rank = 0 if w.distinct(c["founded_at"], ("front", f)) or f == "sea" and c["why"] == "overseas" else 1
                choices.append((rank + r.random(), f, join(f, root["land"])))
        base = self.base(root)
        for word in words()["kin"] if "land" not in root else []:
            if c["why"] in word["for"]:
                choices.append((r.random(), word["id"], [spaced(word["en"], word["ru"], base)]))
        if "land" not in root:
            for f in relations:
                choices.append((r.random() + (f == "new"), f, [spaced(fronts[f]["en"], fronts[f]["apart"], base)]))
        for _, f, forms in sorted(choices, key=lambda x: x[0]):
            used = ("front", f) if f in fronts else ("kin", f)
            if not self.open(key, used):
                continue
            for form in forms:
                if self.free(form):
                    return {**form, "root": root}, {"words": listed([used]), "parent": c["parent"], "front": f}
        return None

    def base(self, root):
        """The bare word that a family hands down."""
        if "land" in root:
            land = vocabulary()[0][root["land"]]
            return {"en": land["en"].lstrip("-").capitalize(), "ru": land["word"]["cases"], "gender": land["word"]["gender"],
                    "stem": land.get("word_stem", land["stem"]).lower()}
        en, ru = root["word"]
        gender = root.get("gender") or ("f" if ru.endswith("ия") else "m")
        return {"en": en, "ru": noun_cases(ru, gender), "gender": gender, "stem": root.get("stem") or town_stem(ru)}

    def relations(self, key):
        """Front words for where a daughter lies, seen from the first town of its parent."""
        w, c, r = self.world, self.world.countries[key], rules()["family_rules"]
        a, b = w.at(w.countries[c["parent"]]["founded_at"]), w.at(c["founded_at"])
        east, north = shift(a, b)
        far, out = math.hypot(east, north), ["new"]
        if far >= r["far"]:
            out.append("far")
        if 0 < far <= r["near"]:
            out.append("near")
        if far >= r["direction"]:
            if abs(north) >= 2 * abs(east):
                out.append("north" if north > 0 else "south")
            if abs(east) >= 2 * abs(north):
                out.append("east" if east > 0 else "west")
        return out

    def country_heir(self, key, r):
        old = self.countries.get(self.older(key))
        if not old or "word" not in old.get("root", {}) or " " in old["root"]["word"][0]:
            return None
        base, nth = self.base(old["root"]), old["why"].get("nth", 1) + 1
        for n in range(nth, rules()["ordinals"] + 1):
            word = words()["ordinals"][n - 2]
            name = spaced(word["en"], word["ru"], base)
            if self.free(name):
                if n > nth:                                             # somebody else already is the second one
                    return None
                return {**name, "root": old["root"]}, {"old": self.older(key), "nth": n}
        return None

    def country_ruins(self, key, r):
        old = self.countries.get(self.older(key))
        name = old and under(old)
        if not name or not self.free(name):
            return None
        return name, {"old": self.older(key)}                           # no root: "Near Undergimmar" says too much at once

    def country_people(self, key, r):
        """Груканы: Грукания. Горные орки: Земля Горных Орков."""
        people = self.world.founder(key)
        one = self.peoples[people]
        if "base" in one["why"]:
            en, ru = one["why"]["base"]
            name = {"en": en + "ia", "ru": noun_cases(ru + "ия", "f"), "gender": "f", "stem": one["stem"],
                    "root": {"key": en + "ia", "word": [en + "ia", ru + "ия"], "stem": one["stem"]}}
        else:
            of = " ".join(map(capital, one["ru"][1].split()))
            singular = one["en"].replace("wolves", "wolf").removesuffix("s")
            singular = {"Fairie": "Fairy", "Elve": "Elf", "Dwarve": "Dwarf"}.get(singular.split()[-1], singular.split()[-1])
            en = " ".join([*one["en"].split()[:-1], singular, "Land"])
            name = {"en": en, "ru": [f"{form} {of}" for form in noun_cases("Земля", "f")], "gender": "f", "stem": one["stem"]}
        return (name, {"people": people}) if self.free(name, 28) else None

    def country_capital(self, key, r):
        w, c = self.world, self.world.countries[key]
        town = w.places[c["founded_at"]]["name"]
        name = territory(town)
        if not name or not self.free(name):
            return None
        name["root"] = {"key": name["en"], "word": [name["en"], name["ru"][0]], "gender": name["gender"], "stem": name["stem"]}
        name["long"] = long_name(town, name["stem"], state_word(c.get("government"), c.get("rank"), c.get("lifestyle")))
        return name, {"town": c["founded_at"]}

    def country_committee(self, key, r):
        return self.pair("committee", key, r)

    def country_blood(self, key, r):
        return self.pair("blood", key, r)

    def pair(self, part, key, r):
        """An adjective and a noun, those that were used least."""
        data = words()[part]
        order = sorted(((a, b) for a in data["first"] for b in data["second"]),
                       key=lambda x: (not all(self.open(key, (part, one["en"])) for one in x), self.uses[part, x[0]["en"]] + self.uses[part, x[1]["en"]], r.random()))
        for a, b in order:
            name = {"en": f"{a['en']} {b['en']}", "ru": two(adjective_cases(agree(a["ru"], b["gender"])), noun_cases(b["ru"], b["gender"])),
                    "gender": b["gender"], "stem": b["stem"]}
            if self.free(name):
                return name, {"words": listed([(part, a["en"]), (part, b["en"])])}
        return None

    # --- faiths ---

    def name_faiths(self):
        w, r = self.world, rules()["faiths"]
        faiths, order = w.faiths, sorted(w.faiths, key=lambda k: (not w.faiths[k]["awake"], w.faiths[k].get("born") or [0, 1, 1], k))
        blocked, self.phrases, self.aspect_uses = set(r["gods_without_a_faith"]), Counter(), Counter()
        self.side_words = defaultdict(set)
        fixed = [k for k in order if k in content.load("outcasts")["faiths"]]
        for key in fixed:
            text = content.load("outcasts")["faiths"][key]["name"]
            form = content.load("faith_names")["outcasts"][key]
            self.put_faith(key, {**text, **form}, {"kind": "fixed"})
        heads = defaultdict(list)
        for key in order:
            if faiths[key]["awake"] and not faiths[key]["heresy"] and key not in fixed:
                heads[faiths[key]["head"]].append(key)
        rest = [k for k in order if k not in fixed]
        for head, own in heads.items():
            if self.god(head)["en"] in blocked:
                continue
            key = min(own, key=lambda k: (-faiths[k]["population"], -faiths[k]["countries"], k))
            self.put_faith(key, self.after_god(head), {"kind": "god", "god": head})
        for key in rest:
            if key not in self.faiths and faiths[key]["heresy"]:
                self.name_heresy(key)
        sides = [k for k in rest if k not in self.faiths and faiths[k]["kind"] == "successor"]
        others = [k for k in rest if k not in self.faiths and k not in sides]
        wanted, given = math.floor(r["objects"] * len(others) + 0.5), 0
        for key in sorted(others, key=lambda k: w.rng("object", k).random()):
            if given < wanted and self.god(faiths[key]["head"])["en"] not in blocked:
                given += self.name_object(key)
        for key in others:
            if key not in self.faiths and not self.name_aspect(key):
                self.name_object(key, last=True)
        for key in sides:                                               # last: their reasons speak of the faith that they left
            self.name_side(key, self.god(faiths[key]["head"])["en"] in blocked)

    def god(self, key):
        return self.world.facts["gods"][key]["name"]

    def put_faith(self, key, name, evidence):
        """A name of one form in each language gets its cases here."""
        ru = name["ru"] if isinstance(name["ru"], list) else phrase_cases(name["ru"], name["gender"])
        name = {**name, "ru": ru}
        if not self.free(name, rules()["faiths"]["longest"]):
            return False
        self.take(name)
        self.phrases[self.world.faiths[key]["pantheon"]] += ru[0] in words()["phrases"]
        self.faiths[key] = self.finish("faith", key, name, evidence)
        return True

    def after_god(self, god):
        """Остар: Остарианство."""
        data, name, noun, stem = content.load("faith_names")["gods"], self.god(god), {}, {}
        for lang in LANGUAGES:
            rule = next(r for r in data if name[lang].endswith(r["after"][lang]))
            root = name[lang][:len(name[lang]) - len(rule["after"][lang])]
            noun[lang], stem[lang], gender = root + rule["noun"][lang], root + rule["adjective"][lang], rule["gender"]
        return {"en": noun["en"], "ru": noun_cases(noun["ru"], gender), "gender": gender, "stem": stem["ru"].lower(), "adjective": stem["en"]}

    def name_heresy(self, key):
        """The first heresy of a teaching has its plain name, the next ones speak of the same thing in other words."""
        what = self.world.faiths[key]["heresy"]
        first = {**content.load("heresies")["heresies"][what]["name"], **content.load("faith_names")["heresies"][what]}
        first["ru"] = " ".join(map(capital, first["ru"].split()))       # like all other names of faiths
        others = [{**v, "stem": first["stem"]} for v in words()["teachings"][what]]
        objects = self.objects(key)
        forge = [{"en": f"{first['en']} of the {o['en']}", "ru": [f"{c} {noun_cases(o['ru'], gender_of(o['ru']))[1]}"
                  for c in phrase_cases(first["ru"], first["gender"])], "gender": first["gender"], "stem": first["stem"]} for o in objects]
        if not any(self.put_faith(key, name, {"kind": "heresy", "heresy": what}) for name in [first, *others, *forge]):
            raise ValueError(f"no name is left for the heresy {key}")

    def name_side(self, key, blocked):
        """The two sides of a schism get two words that answer each other."""
        w, faith, data = self.world, self.world.faiths[key], content.load("faith_names")
        parent = faith["parent"]
        sister = next((k for k in w.faiths if k != key and w.faiths[k]["parent"] == parent and w.faiths[k]["kind"] == "successor"), None)
        r, pairs = w.rng("side", parent), words()["side_pairs"]
        turn = r.integer(0, len(pairs) - 1)
        taken = self.faiths.get(sister, {}).get("why", {}).get("side")
        answer = [b if a == taken else a for a, b in pairs if taken in [a, b]]
        order = answer + [word for i in range(len(pairs)) for word in pairs[(turn + i) % len(pairs)]] + [s["en"] for s in data["sides"]]
        if blocked:                                                     # no god in the name, so a thing of the god instead
            bases = [{**t, "ru": phrase_cases(t["ru"], t["gender"])} for a in self.strange(key) for t in data["aspects"][a]
                     if t["ru"] not in words()["phrases"]]
        else:
            bases = [self.after_god(faith["head"])]
        for base in bases:
            for word in dict.fromkeys(order):
                side = next(s for s in data["sides"] if s["en"] == word)
                name = {**spaced(word, side["ru"], base), "adjective": base.get("adjective", base["en"])}
                if word != taken and self.put_faith(key, name, {"kind": "side", "side": word, "parent": parent, "god": faith["head"], "blocked": blocked}):
                    return
        self.name_aspect(key)

    def objects(self, key):
        style = self.world.faiths[key]["lifestyle"]
        every = content.load("lifestyles")["lifestyles"]
        found = list(every[style]["faith_names"]) if style in every else [o for s in every.values() for o in s["faith_names"]]
        return sorted(found, key=lambda o: self.world.rng("object", key, o["en"]).random())

    def name_object(self, key, last=False):
        head, faith = self.god(self.world.faiths[key]["head"]), self.world.faiths[key]
        stem, adjective = (self.after_god(faith["head"])[k] for k in ["stem", "adjective"])
        for o in self.objects(key):
            cases = noun_cases(o["ru"], gender_of(o["ru"]))
            name = {"en": f"{o['en']} of {head['en']}", "ru": [f"{c} {names.genitive(head['ru'])}" for c in cases],
                    "gender": gender_of(o["ru"]), "stem": stem, "adjective": adjective}
            if self.put_faith(key, name, {"kind": "object", "object": o["en"], "god": faith["head"]}):
                return True
        if last:
            raise ValueError(f"no name is left for the faith {key}")
        return False

    def strange(self, key):
        """The aspects of the gods of a faith, the strangest first."""
        r, gods = rules()["faiths"], self.world.facts["gods"]
        owners, every = Counter(a for g in gods.values() for a in g["aspects"]), content.aspects()
        mine = dict.fromkeys(a for g in self.world.faiths[key]["gods"] for a in gods[g]["aspects"])
        return sorted(mine, key=lambda a: (self.aspect_uses[a], r["groups"].index(every[a]["group"]), a not in r["odd"], owners[a],
                                           self.world.rng("aspect", key, a).random()))

    def name_aspect(self, key):
        limit, pantheon = rules()["faiths"]["phrases_per_pantheon"], self.world.faiths[key]["pantheon"]
        full = limit is not None and self.phrases[pantheon] >= limit
        for aspect in self.strange(key):
            titles = [t for t in content.load("faith_names")["aspects"][aspect] if not (full and t["ru"] in words()["phrases"])]
            for title in sorted(titles, key=lambda t: self.world.rng("title", key, t["en"]).random()):
                god = next(g for g in self.world.faiths[key]["gods"] if aspect in self.world.facts["gods"][g]["aspects"])
                if self.put_faith(key, title, {"kind": "aspect", "aspect": aspect, "god": god}):
                    self.aspect_uses[aspect] += 1
                    return True
        return False

    # --- the reason ---

    def finish(self, domain, key, name, why):
        out = {"en": name["en"], "adjective": name.get("adjective", name["en"]), "ru": name["ru"], "gender": name["gender"], "stem": name["stem"]}
        out |= {k: name[k] for k in ["long", "nickname", "root"] if k in name}
        out["why"] = why
        sentences = possible_reasons(self.world, self, domain, key, out)
        r = self.world.rng("reason", self.world.uid[key] if domain == "country" else key)
        uses = [(self.uses["reason", s["en"]], r.random(), i) for i, s in enumerate(sentences)]
        chosen = sentences[min(uses)[2]]
        self.uses["reason", chosen["en"]] += 1
        why["sentence"] = chosen["en"]
        out["reason"] = fill(chosen, reason_slots(self.world, self, domain, key, out))
        return out


def number(key):
    """orc_10.2 comes after orc_2."""
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", key)]


def listed(pairs):
    return [list(p) for p in pairs]


def gender_of(noun):
    """Of the objects in data/lifestyles.yaml."""
    if noun in ["Весы"]:
        return "pl"
    if noun in ["Плеть"] or noun[-1] in "ая":
        return "f"
    return "n" if noun[-1] in "оеё" else "m"


def share_of(land, axis, wanted):
    """How much of a land has one of these values."""
    if axis == "coast":
        return land.get("coast", 0)
    return sum(land.get(axis, {}).get(v, 0) for v in wanted) if isinstance(wanted, list) else 0


def spaced(en, ru, base):
    """A word before a name: Second Orremar, Второй Орремар. ru: the masculine form, or all four."""
    return {"en": f"{en} {base['en']}", "ru": two(adjective_cases(agree(ru, base["gender"])), base["ru"]), "gender": base["gender"], "stem": base["stem"]}


def long_name(town, stem, word):
    """Sandestow Empire, Сандестовская Империя."""
    state = content.load("state_words")["words"][word]
    adjective = {"m": "ий", "f": "ая", "n": "ое"}[state["gender"]]
    return {"en": f"{town['en']} {word}", "ru": two(adjective_cases(capital(stem) + adjective), state["ru"]), "gender": state["gender"], "word": word}


# --- the sentences ------------------------------------------------------------------------------

def reason_slots(world, all_names, domain, key, name):
    """{slot: {en, ru}} of everything that a sentence about this name may use. Only from the facts and other names."""
    why, out = name["why"], {}
    texts, races = content.load("naming_reasons"), words()["races"]

    def put(slot, en, ru):
        out[slot] = {"en": str(en), "ru": str(ru)}

    def put_name(slot, other):
        for case, form in zip(CASES, other["ru"]):
            put(slot + case, other["en"], form)

    def put_race(slot, race):
        for case, form in zip(CASES, races[race]["ru"]):
            put(slot + case, races[race]["en"].lower(), form)

    if domain == "country":
        c = world.countries[key]
        if world.year(key):
            put("year", world.year(key), world.year(key))
        town = world.places[c["founded_at"]]["name"]
        put("town", town["en"], town["ru"])
        put_race("race", why.get("race") or world.race(key)[0])
        parent = all_names.countries.get(c.get("parent"))
        # The parent is spoken of only if it was named before its daughter, so a second run finds the same sentences.
        if parent and world.age(c["parent"]) <= world.age(key) and c["parent"] != key:
            put_name("parent", parent)
        birth = texts["births"].get(c.get("why"))
        if birth and all(s in out for s in slots_in(birth)) and (c.get("born") or c["why"] != "start"):
            put("how", *fill(birth, out).values())
            if c["why"] in ["daughter", "overseas"]:
                put("left", "", "")
        if why["kind"] == "land":
            thing = [texts["things"][axis][value] for axis, value in why["facts"]]
            put("thing", " and ".join(t["en"] for t in thing), " и ".join(t["ru"] for t in thing))
            put("places", *(texts["numbers"][lang][why["places"]] for lang in LANGUAGES))
            put("lacking", *(texts["numbers"][lang][why["lacking"]] for lang in LANGUAGES))
        if why["kind"] == "made":
            put_parts(put, why)
            if "land" not in all_names.kinds_of(key):
                put("plain", "", "")
        if why["kind"] in ["heir", "ruins"]:
            put_name("old", all_names.countries[why["old"]])
            put("old_year", world.year(why["old"]), world.year(why["old"]))
            put_race("old_race", world.race(why["old"])[0])
        if why["kind"] == "people":
            put_name("people", all_names.peoples[why["people"]])
    elif domain == "people":
        put_race("race", why["race"])
        if "town" in why:
            put("town", *world.places[why["town"]]["name"].values())
        if why["kind"] == "made":
            put_parts(put, why)
        if why["later"]:
            put("later", "", "")
    else:
        faith = world.faiths[key]
        if "god" in why:
            god = all_names.god(why["god"])
            for case, form in zip(CASES, noun_cases(god["ru"], "f" if god["ru"][-1] in "ая" else "m")):
                put("god" + case, god["en"], form)
        if "aspect" in why:
            put("aspect", *(content.aspects()[why["aspect"]]["name"][lang] for lang in LANGUAGES))
        if why["kind"] == "object":
            style = content.load("lifestyles")["lifestyles"].get(faith["lifestyle"])
            if style:
                put("lifestyle", style["name"]["en"].lower(), style["name"]["ru"].lower())
        if why["kind"] == "side" and why["parent"] in all_names.faiths:
            put_name("parent", all_names.faiths[why["parent"]])
        if why["kind"] == "heresy":
            put("teaching", *(content.load("heresies")["heresies"][why["heresy"]]["desc"][lang] for lang in LANGUAGES))
        if why["kind"] == "fixed":
            put("teaching", *(content.load("outcasts")["faiths"][key]["desc"][lang] for lang in LANGUAGES))
    return out


def put_parts(put, why):
    put("start", why["start"], names.cyrillic(why["start"]))
    whole = names.cyrillic(why["start"] + why["end"])
    put("end", why["end"], whole[len(names.cyrillic(why["start"])):])


def slots_in(sentence):
    return set(re.findall(r"\{(\w+)\}", sentence["en"] + sentence["ru"])) | {sentence.get("if")} - {None}


def fill(sentence, slots):
    """Both languages with the slots filled in."""
    out = {}
    for lang in LANGUAGES:
        text = re.sub(r"\{(\w+)\}", lambda m: slots[m[1]][lang], sentence[lang])
        out[lang] = capital(text)
    return out


def possible_reasons(world, all_names, domain, key, name):
    why, slots = name["why"], reason_slots(world, all_names, domain, key, name)
    group = why["kind"]
    if domain == "country" and group == "land":
        group = "land_only" if why["lacking"] == why["places"] else "land_rare"
    elif domain == "people":
        group = f"people_{group}"
    elif domain == "faith":
        group = "faith_" + {"side": "side" if world.faiths[key]["awake"] else "side_asleep", "fixed": "heresy"}.get(group, group)
    return [s for s in content.load("naming_reasons")["reasons"][group] if slots_in(s) <= set(slots)]


# --- the check ----------------------------------------------------------------------------------

def check(facts, result):
    """Every error in the names of a history, as sentences. It looks at the facts again and trusts nothing in the names."""
    out, all_names = [], Naming(facts)
    w, r = all_names.world, rules()
    for part in ["countries", "peoples", "faiths"]:
        setattr(all_names, part, result[part])
        known = getattr(w, part)
        out += [f"{part}: {key} is not in the facts" for key in result[part] if key not in known]
        must = w.living if part == "countries" else known
        out += [f"{part}: {key} has no name" for key in must if key not in result[part]]
    if out:
        return out
    all_names.prepare()
    seen = {lang: {} for lang in LANGUAGES}
    for part, domain in [("countries", "country"), ("peoples", "people"), ("faiths", "faith")]:
        for key, name in result[part].items():
            where = f"{part}: {key} {name.get('en')}"
            wrong = check_forms(name)
            if wrong:
                out += [f"{where}: {text}" for text in wrong]
                continue
            for lang, text in [("en", name["en"]), ("ru", name["ru"][0])]:
                if plain(text) in w.towns[lang]:
                    out.append(f"{where}: a town is called {text}")
                if plain(text) in seen[lang]:
                    out.append(f"{where}: {seen[lang][plain(text)]} has the name {text} too")
                seen[lang][plain(text)] = key
            try:
                wrong = check_reason(all_names, domain, key, name)
            except (KeyError, IndexError, TypeError, ValueError, StopIteration) as error:
                wrong = [f"the reason cannot be proved: {error!r}"]
            out += [f"{where}: {text}" for text in wrong]
    living, uses = [k for k in w.living], Counter()
    kinds = Counter(result["countries"][k]["why"]["kind"] for k in living)
    out += [f"countries: {n} are of the kind {kind}, more than its limit" for kind, n in kinds.items()
            if n > r["kinds"][kind]["limit"] * len(living)]
    kinds = Counter(p["why"]["kind"] for p in result["peoples"].values())
    out += [f"peoples: {n} are of the kind {kind}, more than its limit" for kind, n in kinds.items()
            if n > math.ceil(r["peoples"]["limits"].get(kind, 1) * len(result["peoples"]))]
    for key in living:
        own = {tuple(word) for word in result["countries"][key]["why"].get("words", [])}
        uses.update(own)
        for near in all_names.near[key]:
            both = own & {tuple(word) for word in result["countries"][near]["why"].get("words", [])}
            if both and w.age(near) < w.age(key):
                out.append(f"countries: {key} and its neighbour {near} have the same word {sorted(both)}")
    out += [f"countries: {n} have the word {word}" for word, n in uses.items()
            if word[0] in r["uses"] and n > math.ceil(r["uses"][word[0]] * len(living))]
    roots = Counter(result["countries"][k]["root"]["key"] for k in living if result["countries"][k]["why"]["kind"] == "family")
    out += [f"countries: {n} of the family {root}" for root, n in roots.items() if n > r["family_rules"]["per_root"]]
    phrases = Counter(w.faiths[k]["pantheon"] for k, n in result["faiths"].items() if n["ru"][0] in words()["phrases"])
    most = r["faiths"]["phrases_per_pantheon"]
    return out + [f"faiths: {n} names of {pantheon} are phrases" for pantheon, n in phrases.items() if most is not None and n > most]


def check_forms(name):
    out = [f"no {field}" for field in ["en", "adjective", "ru", "gender", "stem", "why", "reason"] if not name.get(field)]
    if out:
        return out
    if len(name["ru"]) != 6 or not all(re.fullmatch("[А-Яа-яЁё «»-]+", form) for form in name["ru"]):
        out.append("not six Russian cases")
    if not re.fullmatch("[A-Za-z '-]+", name["en"]):
        out.append("strange letters")
    if name["gender"] not in GENDERS:
        out.append("no such gender")
    if not re.fullmatch("[а-яё-]+[сц]к|[а-яё]+ческ", name["stem"]):
        out.append(f"the stem {name['stem']} does not end in -ск or -цк")
    if "long" in name and (len(name["long"]["ru"]) != 6 or not name["long"]["en"]):
        out.append("the long name is not complete")
    if not name["reason"].get("en") or not name["reason"].get("ru"):
        out.append("no reason")
    return out


def check_reason(all_names, domain, key, name):
    """What is false in the reason of a name."""
    w, why, r = all_names.world, name["why"], rules()
    out, kind = [], why["kind"]
    sentence = next((s for s in possible_reasons(w, all_names, domain, key, name) if s["en"] == why["sentence"]), None)
    if not sentence:
        out.append(f"the facts do not allow the sentence “{why['sentence']}”")
    elif fill(sentence, reason_slots(w, all_names, domain, key, name)) != name["reason"]:
        out.append("the facts give another reason")
    if domain == "country":
        c = w.countries[key]
        place = c["founded_at"]
        if kind not in all_names.kinds_of(key) and kind != "made":
            out.append(f"the facts do not allow the kind {kind}")
        if kind == "land":
            rare = tuple(why["rare"])
            if why["place"] != place or not w.distinct(place, rare) or w.lacking(place, rare) != (why["lacking"], why["places"]):
                out.append(f"{rare[1]} does not set it apart")
            if why["facts"] != witness(w.places[place], condition(rare)):
                out.append("the land has other facts")
            for part, word in why["words"]:
                if word == "first":
                    if c["why"] != "start":
                        out.append("it was not the first")
                elif not fits(w.places[place], condition(("front" if part == "front" else "land", word))):
                    out.append(f"{word} is not true")
        if kind == "family":
            front, parent = why["front"], c["parent"]
            if parent != why["parent"] or name["root"] != all_names.countries[parent]["root"]:
                out.append("this is not the name of its parent")
            kin = next((k for k in words()["kin"] if k["id"] == front), None)
            true = c["why"] in kin["for"] if kin else front in all_names.relations(key) or fits(w.places[place], condition(("front", front)) or [])
            if not true:
                out.append(f"{front} is not true")
        if kind in ["heir", "ruins"]:
            if why["old"] != all_names.older(key):
                out.append("this is not the country before it")
            elif kind == "heir" and (why["nth"] != all_names.countries[why["old"]]["why"].get("nth", 1) + 1
                                     or name["root"] != all_names.countries[why["old"]]["root"]):
                out.append("the count is wrong")
        if kind == "people" and why["people"] != w.founder(key):
            out.append("this is another people")
    elif domain == "people":
        one = w.peoples[key]
        if one["race"] != why["race"] or "town" in why and why["town"] != one["home"]:
            out.append("this is another people")
        if kind == "land" and any(w.places[one["home"]].get(axis) != value for axis, value in why["facts"]):
            out.append("its first land was another")
        if kind == "lifestyle" and one["lifestyles"].get(why["lifestyle"], 0) < r["peoples"]["lifestyle"]:
            out.append("it lives in another way")
    else:
        faith, gods = w.faiths[key], w.facts["gods"]
        if "god" in why and why["god"] not in [faith["head"], *faith["gods"]]:
            out.append("this is not its god")
        if kind == "god":
            larger = [k for k, f in w.faiths.items() if f["head"] == why["god"] and f["awake"] and not f["heresy"]
                      and k not in content.load("outcasts")["faiths"] and f["population"] > faith["population"]]
            if larger or not faith["awake"] or why["god"] != faith["head"]:
                out.append("it is not the largest faith of its god")
        blocked = [g for g in gods.values() if g["name"]["en"] in r["faiths"]["gods_without_a_faith"]]
        if kind == "aspect" and why["aspect"] not in gods[why["god"]]["aspects"]:
            out.append("its god has no such aspect")
        if kind == "side" and (faith["kind"] != "successor" or why["parent"] != faith["parent"]):
            out.append("it is no side of a schism")
        if kind == "heresy" and why["heresy"] != faith["heresy"]:
            out.append("it teaches something else")
        if any(g["name"]["en"][:-1] in name["en"] for g in blocked) and kind != "heresy":
            out.append("this god has no name to give")
    return out


# --- the report ---------------------------------------------------------------------------------

def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head), *("| " + " | ".join(str(x) for x in row) + " |" for row in rows), ""]


def report(facts, result):
    """All names with their reasons, for the author."""
    w, r = World(facts), rules()
    living = [k for k in w.living]
    by_kind = defaultdict(list)
    for key in sorted(living, key=w.age):
        by_kind[result["countries"][key]["why"]["kind"]].append(key)
    dead = [k for k in result["countries"] if not w.countries[k]["alive"]]
    out = [f"# Names of the world {facts['seed']}", "",
           f"{len(living)} living countries, {len(dead)} dead ones whose names were needed, {len(result['peoples'])} peoples, "
           f"{len(result['faiths'])} faiths.", "", "## Kinds of country names", ""]
    limits = {k: "—" if v["limit"] == 1 else f"{v['limit']:.0%}" for k, v in r["kinds"].items()}
    out += table(["kind", "countries", "share", "limit"], [[k, len(by_kind[k]), f"{len(by_kind[k]) / len(living):.1%}", limits[k]] for k in r["kinds"]])
    if len(by_kind["made"]) > r["made_warning"] * len(living):
        out += ["**More made-up names than wanted: the facts of this history name too few countries.**", ""]

    def line(name):
        nick = f" ({name['nickname']['en']} / {name['nickname']['ru']})" if "nickname" in name else ""
        long = f" ({name['long']['en']} / {name['long']['ru'][0]})" if "long" in name else ""
        return [name["en"] + nick + long, name["ru"][0], f"{name['reason']['en']}<br>{name['reason']['ru']}"]

    for title, groups in [("Countries", by_kind), ("Dead countries", {"all": sorted(dead, key=w.age)})]:
        for kind in [k for k in [*r["kinds"], "all"] if groups.get(k)]:
            out += [f"## {title}: {kind}", ""]
            out += table(["born", "English", "Russian", "reason"], [[w.year(k) or "?", *line(result["countries"][k])] for k in groups[kind]])
    for title, part, field in [("Peoples", "peoples", "race"), ("Faiths", "faiths", "pantheon")]:
        for group in dict.fromkeys(one[field] for one in getattr(w, part).values()):
            out += [f"## {title}: {group}", ""]
            rows = [[*([result[part][k]["why"]["kind"]]), *line(result[part][k])] for k, one in getattr(w, part).items() if one[field] == group]
            out += table(["kind", "English", "Russian", "reason"], rows)
    return "\n".join(out)


def name_all(facts):
    return Naming(facts).run()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("facts", type=Path)
    parser.add_argument("--out", type=Path, help="all names as JSON")
    parser.add_argument("--report", type=Path, help="the names with their reasons, for reading")
    args = parser.parse_args()
    facts, begin = json.loads(args.facts.read_text(encoding="utf-8")), time.time()
    result = name_all(facts)
    if args.out:
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.report:
        args.report.write_text(report(facts, result), encoding="utf-8")
    print(f"{len(result['countries'])} countries, {len(result['peoples'])} peoples, {len(result['faiths'])} faiths in {time.time() - begin:.1f} s")
    errors = check(facts, result)
    print("\n".join(errors) or "no errors")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
