import copy
import re

import pytest

import checks
import content
import names

LIMIT = 22
GENDERS = ["m", "f", "n", "pl"]
MAP_KEYS = {
    "topography": "flatland hills plateau mountains wetlands atoll salt_pans",
    "vegetation": "forest grasslands woods sparse jungle desert farmland",
    "climate": "tropical continental subtropical subpolar oceanic arid cold_semi_arid cold_arid hot_semi_arid mediterranean arctic",
    "goods": "lumber livestock wild_game fish wheat fur legumes fruit millet wool fiber_crops rice clay stone cotton iron beeswax "
             "salt horses medicaments maize sand goods_gold copper wine ivory gems silk silver dyes sugar lead coal marble tea "
             "olives tin pearls elephants camels alum pepper saffron chili incense cocoa saltpeter tobacco mercury potato amber "
             "cloves coffee"}
MAP_KEYS = {key: set(values.split()) for key, values in MAP_KEYS.items()}
PURPOSES = set("first count under over beside between young old small large near far upper lower north south east west "
               "colony".split())
NEEDS = {"river", "lake", "spring"}
NUMBERS = {"two", "three", "four", "five", "six", "seven"}

# Starts of data/names.yaml that make rude Russian words and are to be replaced. Empty this set when they are gone.
STARTS_TO_REPLACE = {"Kher", "Akher", "Sik"}


# --- Russian forms ------------------------------------------------------------------------------

def soft_or_hard(form):
    """The six endings of an adjective, by its nominative."""
    before = form[-3]
    hushing = before in "жчшщ"
    if form.endswith(("ые", "ие")):
        vowel = form[-2]
        return form[:-2], [vowel + e for e in ["е", "х", "м", "е", "ми", "х"]]
    if form.endswith("ьи"):                                             # Оленьи, оленьих
        return form[:-1], ["и", "их", "им", "и", "ими", "их"]
    if form.endswith("ья"):                                             # Оленья, оленьей
        return form[:-1], ["я", "ей", "ей", "ю", "ей", "ей"]
    if form.endswith("ье"):                                             # Оленье, оленьего
        return form[:-1], ["е", "его", "ему", "е", "им", "ем"]
    if form.endswith("ая"):
        o = "е" if hushing else "о"                                     # Лучшая, лучшей
        return form[:-2], ["ая", o + "й", o + "й", "ую", o + "й", o + "й"]
    if form.endswith("яя"):
        return form[:-2], ["яя", "ей", "ей", "юю", "ей", "ей"]
    if form.endswith("ое"):
        i = "и" if before in "гкхжчшщ" else "ы"
        return form[:-2], ["ое", "ого", "ому", "ое", i + "м", "ом"]
    if form.endswith("ее"):
        return form[:-2], ["ее", "его", "ему", "ее", "им", "ем"]
    if form in ["Олений", "Овечий"]:                                    # Олений, оленьего
        return form[:-2], ["ий", "ьего", "ьему", "ий", "ьим", "ьем"]
    if form.endswith("ий") and before not in "гкх":
        return form[:-2], ["ий", "его", "ему", "ий", "им", "ем"]        # Дальний, лучший
    if form.endswith(("ый", "ой", "ий")):
        i = "и" if before in "гкхжчшщ" else "ы"
        return form[:-2], [form[-2:], "ого", "ому", form[-2:], i + "м", "ом"]
    raise ValueError(f"cannot decline the adjective '{form}'")


def adjective_cases(form):
    stem, endings = soft_or_hard(form)
    return [stem + e for e in endings]


def noun_cases(word):
    """Made-up words and the joined landforms on -ье."""
    if word.endswith("ье"):
        return [word[:-1] + e for e in ["е", "я", "ю", "е", "ем", "е"]]
    if word.endswith("ия"):
        return [word[:-1] + e for e in ["я", "и", "и", "ю", "ей", "и"]]
    if re.search("[бвдлмнпрт]$", word):
        return [word + e for e in ["", "а", "у", "", "ом", "е"]]
    raise ValueError(f"cannot decline '{word}'")


def adjective(word, data):
    """The stem of the adjective of a made-up word or a town."""
    for ending, new in data["adjective_endings"]:
        if word.endswith(ending):
            return word[:len(word) - len(ending)] + new
    raise ValueError(f"no adjective for '{word}'")


def adjective_forms(stem):
    return [stem + e for e in ["ий", "ая", "ое", "ие", "ого", "ой", "ому", "им", "ом", "ую", "их", "ими"]]


# --- names from two words -----------------------------------------------------------------------

def good_seam(front, back):
    return front[-1].lower() != back[0].lower()


def english(front, land):
    first, second = front["en"], land["many"] if front["id"] in NUMBERS else land["en"]
    if first.endswith("-") or second.startswith("-"):
        return first.rstrip("-") + second.lstrip("-").lower()
    return f"{first} {second}"


def partners(front, land):
    return (front["id"] in land.get("with", [front["id"]]) and land["id"] in front.get("with", [land["id"]])
            and land["id"] not in front.get("not_with", []) and (front["id"] not in NUMBERS or "many" in land))


def combinations(data):
    """(English, six Russian cases, stem) for every pair of words, joined and apart. A pair that cannot be used is left out."""
    famous = data["bad_fragments"]["names"]
    for front in data["front_words"]:
        for land in data["landforms"]:
            en = english(front, land) if partners(front, land) else None
            if en is None or en in famous["en"]:
                continue
            left, right = front["ru"].rstrip("-"), land["ru"].lstrip("-")
            if good_seam(left, right) and left + right not in famous["ru"]:
                ends = land["cases"] if "cases" in land else noun_cases(right)
                yield front["id"], land["id"], en, [left + e for e in ends], left + land["stem"]
            if "apart" in front:
                noun = land["word"]
                first = adjective_cases(front["apart"][GENDERS.index(noun["gender"])])
                name = [f"{a} {b}" for a, b in zip(first, noun["cases"])]
                if name[0] not in famous["ru"]:
                    yield front["id"], land["id"], en, name, land.get("word_stem", land["stem"]).lower()


def made_up(data):
    """(race, start, English, six Russian cases, stem) for every made-up country word."""
    for race, endings in data["country_endings"].items():
        for start in content.load("names")["races"][race]["start"]:
            for ending in endings:
                word = names.cyrillic(start + ending)
                yield race, start, start + ending, noun_cases(word), adjective(word, data)


def towns():
    return {name for parts in content.load("names")["races"].values() for name in names.every(parts, "place")}


def all_peoples(data):
    p = data["peoples"]
    return p["land"] + [word for group in p["lifestyles"].values() for word in group] + p["nicknames"]


def bad(text, lang, data):
    """The bad fragments in a text."""
    plain = text.lower().replace("ё", "е")
    return [f for f in data["bad_fragments"][lang] if f in plain]


# --- the checks ---------------------------------------------------------------------------------

def language_errors(data):
    """Both languages are filled in, each in its own script, with all the forms."""
    errors = []
    for part in ["landforms", "front_words"]:
        for word in data[part]:
            errors += checks.check_text(word.get("id"), word)
    for word in all_peoples(data):
        errors += checks.check_text("peoples", word)
        if not re.fullmatch("[А-ЯЁ][а-яё]+(ые|ие)", word.get("ru") or ""):
            errors.append(f"peoples: '{word.get('ru')}' is not a plural adjective")
    for land in data["landforms"]:
        noun = land.get("word") or {}
        if len(noun.get("cases", [])) != 6 or noun.get("gender") not in GENDERS or land.get("gender") not in GENDERS[:3]:
            errors.append(f"{land['id']}: needs a gender and six cases")
        if not isinstance(land.get("alone"), bool) or not (land.get("when") or land.get("needs")):
            errors.append(f"{land['id']}: needs 'alone' and a condition")
        if "cases" not in land and (land["gender"], land["ru"][-2:]) != ("n", "ье"):
            errors.append(f"{land['id']}: does not decline by the rule for -ье")
    for word in data["front_words"]:
        if not word["ru"].endswith("-") or not (word.get("when") or word.get("for")):
            errors.append(f"{word['id']}: needs a hyphen, and a condition or a purpose")
    forms = [(w["id"], w["apart"]) for w in data["front_words"] if "apart" in w] + [(b["en"], b["ru"]) for b in data["boasts"]]
    for key, words in forms:
        if len(words) != 4:
            errors.append(f"{key}: needs four forms")
            continue
        for word, endings in zip(words, [("ый", "ий", "ой"), ("ая", "яя", "ья"), ("ое", "ее", "ье"), ("ые", "ие", "ьи")]):
            if not re.fullmatch("[А-ЯЁ][а-яё]+", word) or not word.endswith(endings):
                errors.append(f"{key}: bad form '{word}'")
    return errors


def repeats(data):
    lists = {"landforms": data["landforms"], "front words": data["front_words"], "peoples": all_peoples(data)}
    found = []
    for where, words in lists.items():
        for key in ["id", "en", "ru"]:
            values = [w[key] for w in words if key in w]
            found += [f"{where}: '{v}' repeats" for v in sorted({v for v in values if values.count(v) > 1})]
    for lang in content.LANGUAGES:
        values = [b[lang] if lang == "en" else b[lang][0] for b in data["boasts"]]
        found += [f"boasts: '{v}' repeats" for v in sorted({v for v in values if values.count(v) > 1})]
    for race, endings in data["country_endings"].items():
        if len(set(endings)) != len(endings):
            found.append(f"{race}: an ending repeats")
    return found


def key_errors(data):
    """Conditions use only the keys of the map, and references lead somewhere."""
    errors = []
    for word in data["landforms"] + data["front_words"] + all_peoples(data):
        name, when = word["en"], word.get("when", [])
        for condition in when if isinstance(when, list) else [when]:
            for key, values in condition.items():
                if key in ["coast", "island"]:
                    errors += [] if values is True else [f"{name}: {key} must be true"]
                elif key not in MAP_KEYS or not isinstance(values, list) or not values or set(values) - MAP_KEYS[key]:
                    errors.append(f"{name}: unknown {key}: {values}")
        if word.get("needs", "river") not in NEEDS or word.get("for", "first") not in PURPOSES:
            errors.append(f"{name}: unknown 'needs' or 'for'")
    fronts, lands = {w["id"] for w in data["front_words"]}, {w["id"] for w in data["landforms"]}
    for words, others in [(data["front_words"], lands), (data["landforms"], fronts)]:
        for word in words:
            errors += [f"{word['id']}: unknown partner {p}" for p in set(word.get("with", []) + word.get("not_with", [])) - others]
    if set(data["peoples"]["lifestyles"]) != set(content.load("lifestyles")["lifestyles"]) | {"towns"}:
        errors.append("the ways of life differ from data/lifestyles.yaml")
    if set(data["country_endings"]) != set(content.load("names")["races"]):
        errors.append("the races differ from data/names.yaml")
    return errors


def name_errors(where, en, cases, stem, data, taken):
    """What is wrong with one name of a country, in any of its forms."""
    errors = [f"{where}: {f}" for f in bad(en, "en", data)]
    errors += [f"{where}: '{f}' in {form}" for form in cases + adjective_forms(stem) for f in bad(form, "ru", data)]
    if len(cases) != 6 or not all(re.fullmatch("[А-ЯЁ][а-яё]+( [А-ЯЁ][а-яё]+)?", c) for c in cases):
        errors.append(f"{where}: bad cases {cases}")
    if not re.search("[а-яё][сц]к$", stem) or re.search("ссск|цск|ьь", stem):
        errors.append(f"{where}: bad adjective {stem}")
    if max(len(en), len(cases[0])) > LIMIT:
        errors.append(f"{where}: too long: {en}, {cases[0]}")
    if en in taken or cases[0] in taken:
        errors.append(f"{where}: is also a town: {en}, {cases[0]}")
    return errors


@pytest.fixture(scope="module")
def data():
    return content.load("country_names")


@pytest.fixture(scope="module")
def taken():
    english_towns = towns()
    return english_towns | {names.cyrillic(t) for t in english_towns}


def test_both_languages_are_complete(data):
    assert language_errors(data) == []


def test_no_doubles(data):
    assert repeats(data) == []


def test_only_known_keys(data):
    assert key_errors(data) == []


def test_every_combination_is_a_good_name(data, taken):
    errors, fronts, lands = [], {}, {}
    for front, land, en, cases, stem in combinations(data):
        errors += name_errors(f"{front} + {land}", en, cases, stem, data, taken)
        joined = " " not in cases[0]
        if joined and re.search(r"(.)\1", cases[0][len(cases[0]) - len(cases[0].lstrip()):]) and front != "stone":
            seam = [w for w in data["front_words"] if w["id"] == front][0]["ru"].rstrip("-")
            if cases[0][len(seam) - 1] == cases[0][len(seam)]:
                errors.append(f"{front} + {land}: bad seam in {cases[0]}")
        fronts.setdefault(front, set()).add(land)
        lands.setdefault(land, set()).add(front)
    assert errors == []
    # Every word can be used, and with enough others.
    assert {w["id"]: len(fronts.get(w["id"], [])) for w in data["front_words"] if len(fronts.get(w["id"], [])) < 5} == {}
    assert {w["id"]: len(lands.get(w["id"], [])) for w in data["landforms"] if len(lands.get(w["id"], [])) < 5} == {}


def test_different_pairs_have_different_names(data):
    seen = {}
    for front, land, en, cases, _ in combinations(data):
        for name in [en, cases[0]]:
            assert seen.setdefault(name, (front, land)) == (front, land), name


def test_landforms_alone_are_good_names(data, taken):
    errors = []
    for land in data["landforms"]:
        if land["alone"]:
            errors += name_errors(land["id"], land["en"], land["word"]["cases"], land.get("word_stem", land["stem"]), data, taken)
    assert errors == []


def test_made_up_words(data, taken):
    """No town, nothing rude, no double in the world, and no word that ends like a town."""
    town_endings = tuple({e for parts in content.load("names")["races"].values() for e in parts["place"]})
    errors, seen = [], {}
    for race, start, en, cases, stem in made_up(data):
        found = name_errors(f"{race} {en}", en, cases, stem, data, taken)
        errors += [] if start in STARTS_TO_REPLACE else found
        if en.lower().endswith(town_endings):
            errors.append(f"{en} ends like a town")
        # Thor and Tor, Bhum and Boom are the same start in Russian; only one of the two can be used in a world.
        for name in [en, cases[0]]:
            if seen.setdefault(name, names.cyrillic(start)) != names.cyrillic(start):
                errors.append(f"{en}, {cases[0]} repeats")
    assert errors == []
    assert all(len(endings) == 16 for endings in data["country_endings"].values())


@pytest.mark.parametrize("boast", content.load("country_names")["boasts"], ids=lambda b: b["en"])
def test_boasts_fit_before_every_made_up_word(data, boast):
    errors, forms = [], {feminine: adjective_cases(boast["ru"][feminine]) for feminine in (False, True)}
    for race, start, en, cases, stem in made_up(data):
        if start not in STARTS_TO_REPLACE:
            name = [f"{a} {b}" for a, b in zip(forms[cases[0].endswith("я")], cases)]
            errors += name_errors(boast["en"], f"{boast['en']} {en}", name, stem, data, set())
    assert errors == []


def test_adjectives_of_all_towns(data):
    """Like Москва, московский: every possible town gives a stem on -ск or -цк."""
    for town in towns():
        stem = adjective(names.cyrillic(town), data)
        assert re.search("[а-яё][сц]к$", stem) and not re.search("ссск|цск|[аеиоуыэюя]{3}ск|ьь", stem), stem


def test_words_for_peoples(data):
    """All cases, and the feminine singular for «Нежить»."""
    for word in all_peoples(data):
        ru = word["ru"]
        feminine = ru[:-2] + ("ая" if ru.endswith("ые") or ru[-3] in "гкхжчшщ" else "яя")
        for form in adjective_cases(ru) + adjective_cases(feminine):
            assert bad(form, "ru", data) == [], form
        assert bad(word["en"], "en", data) == []
        assert max(len(word["en"]), len(ru)) <= LIMIT


@pytest.mark.parametrize("name, cases", [
    ("Дальний", "Дальний Дальнего Дальнему Дальний Дальним Дальнем"), ("Морской", "Морской Морского Морскому Морской Морским Морском"),
    ("Высокая", "Высокая Высокой Высокой Высокую Высокой Высокой"), ("Лучшая", "Лучшая Лучшей Лучшей Лучшую Лучшей Лучшей"),
    ("Олений", "Олений Оленьего Оленьему Олений Оленьим Оленьем"), ("Оленья", "Оленья Оленьей Оленьей Оленью Оленьей Оленьей"),
    ("Белое", "Белое Белого Белому Белое Белым Белом"), ("Синие", "Синие Синих Синим Синие Синими Синих")])
def test_adjectives_decline(name, cases):
    assert adjective_cases(name) == cases.split()


@pytest.mark.parametrize("town, stem", [
    ("Сандестов", "Сандестовск"), ("Арвалеск", "Арвалеск"), ("Арваниц", "Арваницк"), ("Алова", "Аловск"), ("Далория", "Далорийск"),
    ("Аэлатил", "Аэлатильск"), ("Анкаменти", "Анкаментийск")])
def test_town_adjective(data, town, stem):
    assert adjective(town, data) == stem


def change(data, path, value):
    data = copy.deepcopy(data)
    place = data
    for key in path[:-1]:
        place = place[key]
    place[path[-1]] = value
    return data


@pytest.mark.parametrize("check, path, value", [
    (language_errors, ("landforms", 0, "en"), ""), (language_errors, ("landforms", 0, "word", "cases"), ["Поле"]),
    (language_errors, ("front_words", 0, "apart"), ["Железный", "Железный", "Железное", "Железные"]),
    (language_errors, ("peoples", "nicknames", 0, "ru"), "Early"), (language_errors, ("peoples", "nicknames", 0, "ru"), "Ранний"),
    (repeats, ("landforms", 1, "ru"), "-полье"), (repeats, ("peoples", "nicknames", 0, "ru"), "Горные"),
    (key_errors, ("landforms", 0, "when"), {"vegetation": ["swamp"]}), (key_errors, ("landforms", 0, "when"), {"river": True}),
    (key_errors, ("front_words", 0, "for"), "fun"), (key_errors, ("front_words", 0, "not_with"), ["ocean"])])
def test_a_mistake_is_caught(data, check, path, value):
    assert check(change(data, path, value))


@pytest.mark.parametrize("en, ru, stem", [
    ("Sandestow", "Сандестов", "сандестовск"), ("Kheremor", "Херемор", "хереморск"), ("Cockat", "Кокат", "кокатск"),
    ("Norevan", "Нореван", "нореванн"), ("A Name That Is Much Too Long", "Имя", "имяск")])
def test_a_bad_name_is_caught(data, taken, en, ru, stem):
    assert name_errors("test", en, noun_cases(ru) if ru != "Имя" else [ru] * 6, stem, data, taken)
