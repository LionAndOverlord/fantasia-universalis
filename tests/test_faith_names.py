import copy
import re

import pytest

import checks
import content
import names

LIMIT = 24
ENOUGH_SIDES = 8            # words for the sides of a schism that must fit even the longest name of a god
GENDERS = ["m", "f", "n", "pl"]
SIDE_ENDINGS = {"m": ("ый", "ий", "ой"), "f": ("ая", "яя"), "n": ("ое", "ее"), "pl": ("ые", "ие")}


# --- names after a god --------------------------------------------------------------------------

def god_names():
    """Every possible name of a god, in both languages."""
    parts = content.load("names")["gods"]
    return [{"en": n, "ru": names.cyrillic(n)} for n in sorted(names.every(parts, "male") | names.every(parts, "female") | names.every(parts, "neuter"))]


def after_god(god, data):
    """The noun and the adjective of a faith named after a god, and the gender of the noun."""
    out = {"noun": {}, "adjective": {}}
    for lang in content.LANGUAGES:
        rule = next(r for r in data["gods"] if god[lang].endswith(r["after"][lang]))
        root = god[lang][:len(god[lang]) - len(rule["after"][lang])]
        out["noun"][lang] = root + rule["noun"][lang]
        out["adjective"][lang] = root + rule["adjective"][lang]
        out["gender"] = rule["gender"]                                  # content.LANGUAGES ends with "ru"
    out["adjective"]["ru"] = out["adjective"]["ru"].lower()
    return out


# --- the checks ---------------------------------------------------------------------------------

def form_errors(where, word):
    """The gender and the adjective stem of a Russian name."""
    errors = []
    if word.get("gender") not in GENDERS:
        errors.append(f"{where}: bad gender '{word.get('gender')}'")
    if not re.fullmatch("[а-яё]+к", word.get("stem") or ""):
        errors.append(f"{where}: bad stem '{word.get('stem')}'")
    return errors


def length_errors(where, text):
    return [f"{where}: '{text[lang]}' has {len(text[lang])} characters" for lang in content.LANGUAGES
            if len(text.get(lang) or "") > LIMIT]


def aspect_errors(data):
    """One or two names for every aspect, of one to three words, with all the forms."""
    known, found = content.aspects(), data["aspects"]
    errors = [f"{key}: no name" for key in known if not found.get(key)]
    errors += [f"{key}: unknown aspect" for key in found if key not in known]
    for key, words in found.items():
        if len(words or []) > 2:
            errors.append(f"{key}: more than two names")
        for word in words or []:
            errors += checks.check_text(key, word) + form_errors(key, word) + length_errors(key, word)
            errors += [f"{key}: '{word[lang]}' has more than three words" for lang in content.LANGUAGES
                       if len((word.get(lang) or "").split()) > 3]
    return errors


def side_errors(data):
    errors = []
    for side in data["sides"]:
        if not re.fullmatch("[A-Z][a-z]+", side["en"] if isinstance(side["en"], str) else ""):
            errors.append(f"sides: bad word '{side['en']}'")
        if len(side["ru"]) != 4:
            errors.append(f"{side['en']}: needs four forms")
            continue
        for gender, form in zip(GENDERS, side["ru"]):
            if not re.fullmatch("[А-ЯЁ][а-яё]+", form) or not form.endswith(SIDE_ENDINGS[gender]):
                errors.append(f"{side['en']}: bad form '{form}' for {gender}")
        if len({form[:-2] for form in side["ru"]}) != 1:
            errors.append(f"{side['en']}: the forms are of different words")
    return errors


def other_errors(data):
    """The heresies and the outcasts have their forms, by the ids of their own files."""
    outcasts = content.load("outcasts")
    wanted = {"heresies": set(content.load("heresies")["heresies"]), "outcasts": {*outcasts["faiths"], "group"}}
    errors = []
    for part, keys in wanted.items():
        errors += [f"{part}: {key} is missing or unknown" for key in sorted(keys ^ set(data[part]))]
        for key, word in data[part].items():
            errors += form_errors(key, word)
    return errors


def named_elsewhere():
    """The objects of the ways of life, the heresies and the outcasts."""
    objects = [w for style in content.load("lifestyles")["lifestyles"].values() for w in style["faith_names"]]
    outcasts = content.load("outcasts")
    teachings = [*content.load("heresies")["heresies"].values(), *outcasts["faiths"].values(), outcasts["group"]]
    return objects + [t["name"] for t in teachings]


def repeats(data):
    """No name twice, in this file or together with the names of other files, and no adjective twice."""
    words = [word for pair in data["aspects"].values() for word in pair or []]
    lists = {lang: [w[lang] for w in words + named_elsewhere()] for lang in content.LANGUAGES}
    lists["stem"] = [w["stem"] for w in words + list(data["heresies"].values()) + list(data["outcasts"].values())]
    lists["side en"] = [s["en"] for s in data["sides"]]
    lists["side ru"] = [form for s in data["sides"] for form in s["ru"]]
    found = []
    for where, values in lists.items():
        plain = [str(v).lower().replace("ё", "е") for v in values]
        found += [f"{where}: '{v}' repeats" for v in sorted({v for v in plain if plain.count(v) > 1})]
    return found


def sides_that_fit(made, data):
    """The full names of the sides of a schism that are not too long."""
    full = [{"en": f"{side['en']} {made['noun']['en']}",
             "ru": f"{side['ru'][GENDERS.index(made['gender'])]} {made['noun']['ru']}"} for side in data["sides"]]
    return [name for name in full if not length_errors("", name)]


def god_errors(data, gods):
    """Every god gives a good noun and adjective, enough names for a schism, and never the names of another god."""
    errors, seen = [], {}
    for god in gods:
        try:
            made = after_god(god, data)
        except StopIteration:
            errors.append(f"{god['en']}: no rule")
            continue
        where = god["en"]
        errors += checks.check_text(where, made["noun"]) + checks.check_text(where, made["adjective"])
        errors += form_errors(where, {"gender": made["gender"], "stem": made["adjective"]["ru"]})
        errors += length_errors(where, made["noun"])
        if made["gender"] in GENDERS and len(sides_that_fit(made, data)) < ENOUGH_SIDES:
            errors.append(f"{where}: too few words for a schism")
        for part in ["noun", "adjective"]:
            for lang in content.LANGUAGES:
                other = seen.setdefault((lang, made[part][lang]), god["en"])
                if other != god["en"]:
                    errors.append(f"{god['en']} and {other}: both have '{made[part][lang]}'")
    return errors


# --- tests --------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def data():
    return content.load("faith_names")


@pytest.fixture(scope="module")
def gods():
    return god_names()


def test_every_aspect_has_good_names(data):
    assert aspect_errors(data) == []


def test_sides_have_all_genders(data):
    assert side_errors(data) == []


def test_heresies_and_outcasts_have_forms(data):
    assert other_errors(data) == []


def test_nothing_repeats(data):
    assert repeats(data) == []


def test_every_god_can_name_a_faith(data, gods):
    assert god_errors(data, gods) == []


def test_no_name_of_a_god_inside(data, gods):
    words = {w for pair in data["aspects"].values() for name in pair for lang in content.LANGUAGES
             for w in re.findall("[a-zа-яё]+", name[lang].lower())}
    assert words & {god[lang].lower() for god in gods for lang in content.LANGUAGES} == set()


@pytest.mark.parametrize("god, noun_en, noun_ru, adjective_en, stem, gender", [
    ("Ostar", "Ostarianism", "Остарианство", "Ostarian", "остарианск", "n"),
    ("Velkan", "Velkanism", "Вельканизм", "Velkanist", "вельканск", "m"),
    ("Ostion", "Ostionism", "Остионизм", "Ostionist", "остионск", "m"),
    ("Azhira", "Azhiraism", "Ажираизм", "Azhiraite", "ажираитск", "m"),
    ("Selmia", "Selmianity", "Сельмианизм", "Selmianite", "сельмийск", "m")])
def test_names_after_gods(data, god, noun_en, noun_ru, adjective_en, stem, gender):
    assert after_god({"en": god, "ru": names.cyrillic(god)}, data) == {
        "noun": {"en": noun_en, "ru": noun_ru}, "adjective": {"en": adjective_en, "ru": stem}, "gender": gender}


def change(data, path, value):
    data = copy.deepcopy(data)
    place = data
    for key in path[:-1]:
        place = place[key]
    place[path[-1]] = value
    return data


GOOD = {"en": "Test", "ru": "Проверка", "gender": "f", "stem": "проверочниск"}


@pytest.mark.parametrize("check, path, value", [
    (aspect_errors, ("aspects", "war"), []), (aspect_errors, ("aspects", "war"), [GOOD] * 3),
    (aspect_errors, ("aspects", "number_eight"), [GOOD]),
    (aspect_errors, ("aspects", "war", 0, "en"), ""), (aspect_errors, ("aspects", "war", 0, "ru"), "Last"),
    (aspect_errors, ("aspects", "war", 0, "en"), "a" * (LIMIT + 1)), (aspect_errors, ("aspects", "war", 0, "ru"), "а" * (LIMIT + 1)),
    (aspect_errors, ("aspects", "war", 0, "ru"), "Раз Два Три Пять"),
    (aspect_errors, ("aspects", "war", 0, "en"), "The Very Last Word"),
    (aspect_errors, ("aspects", "war", 0, "gender"), None), (aspect_errors, ("aspects", "war", 0, "stem"), "доводн"),
    (side_errors, ("sides", 0, "ru"), ["Истинный"]), (side_errors, ("sides", 0, "ru", 1), "Истинное"),
    (side_errors, ("sides", 0, "ru", 1), "Иная"), (side_errors, ("sides", 0, "en"), True),
    (other_errors, ("heresies",), {}), (other_errors, ("outcasts", "group", "stem"), "безбожн"),
    (repeats, ("aspects", "war", 0, "en"), "Cold Dish"), (repeats, ("aspects", "war", 0, "ru"), "Горн"),
    (repeats, ("aspects", "war", 0, "ru"), "Тихая Молитва"), (repeats, ("aspects", "war", 0, "stem"), "колыбельск"),
    (repeats, ("sides", 0, "en"), "Other")])
def test_a_mistake_is_caught(data, check, path, value):
    assert check(change(data, path, value))


@pytest.mark.parametrize("path, value", [
    (("gods",), []), (("gods", 3, "adjective", "ru"), "ианн"), (("gods", 1, "gender"), "x"),
    (("gods", 1, "noun"), {"en": "ianism", "ru": "ианство"}),            # Ostar and Ostara
    (("gods", 3, "noun", "ru"), "ианствование"), (("sides",), [])])
def test_a_bad_rule_for_gods_is_caught(data, gods, path, value):
    assert god_errors(change(data, path, value), gods)
