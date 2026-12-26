"""The names of tools/naming.py in a world that the export makes (PLAN 5.7c, 5.7d), and what the Russian of the game needs.

    python tools/worldnames.py --seed 1 --report names.md

make(data) returns {"countries": {tag: name}, "peoples": {slot: name}, "faiths": {id: name}, "births": {number of the line
in data["events"]: name}}. A name is what tools/naming.py makes: en, adjective, ru (six cases), gender, stem, reason.
The last ones are the countries that had a tag before others, as far as somebody needed their names.
"""
import argparse
import re
from pathlib import Path

import content
import naming
import peoples
import vanilla
from rng import Rng
from worldfiles import block, join, loc_file

GRAMMAR = "in_game/common/customizable_localization/ru_EU5_custom_loc.txt"
FORMS = "main_menu/localization/russian/fu_grammar_l_russian.yml"
RANK_FORMS = "main_menu/localization/russian/fu_rank_forms_l_russian.yml"
CASES = {"CL_GEN": 1, "CL_DAT": 2, "CL_ACC": 3, "CL_INST": 4, "CL_PREP": 5}
# What the verb of a country ends with: he, she, it, they.
ENDINGS = {"end_fem": ["", "а", "о", "и"], "end_enna": ["ен", "ена", "ено", "ены"], "end_assya": ["ся", "ась", "ось", "ись"],
           **{f"end_{one}": [a, a, a, b] for one, a, b in [("etyut", "ет", "ют"), ("etut", "ет", "ут"), ("gegu", "же", "гу"),
                                                          ("itat", "ит", "ат"), ("ityat", "ит", "ят")]}}
PREPOSITIONS = {"predlog_kko": ("к", "ко", "вт|вс"), "predlog_sso": ("с", "со", "[сзшж][^аеёиоуыэюя]|вт|вс|льн|щ"),
                "predlog_obo": ("о", "об", "[аиоуэ]"), "predlog_vvo": ("в", "во", "[вф][^аеёиоуыэюя]")}
FIRST_NUMBER = 3                # DUMMY, PIR and MER of _default.txt come before ours

_last = (None, None)


def make(data, places=None):
    """places: the first half of placenames.make, if it is there already."""
    global _last
    if _last[0] is not data:
        import facts
        known = facts.make(data, places)
        _last = (data, {**sorted_out(data, known, naming.name_all(known)), "facts": known})
    return _last[1]


def sorted_out(data, known, made):
    names = made["countries"]
    births = {i: names[key] for i, key in lives(data).items() if key in names}
    return {"made": made, "births": births, "faiths": made["faiths"],
            "countries": {c["tag"]: names[key] for key, c in known["countries"].items() if c["alive"]},
            "peoples": {key: name for key, name in made["peoples"].items() if known["peoples"][key]["alive"]}}


def lives(data):
    """{number of a SPAWN line: the key of this country in tools/facts.py}"""
    out = {}
    for i, e in enumerate(data["events"]):
        if e[3] == "SPAWN":
            out[i] = f"c{e[7].split()[1]}" if data.get("lives") else f"c{len(out) + 1}"
    return out


def short(name):
    return {"en": name["en"], "ru": name["ru"][0]}


def adjective(name):
    """The game adds the Russian ending itself: Шведск."""
    return {"en": name["adjective"], "ru": naming.capital(name["stem"])}


def cultures(named):
    """{slot: (name, reason)} for worldfiles.race_files. A slot without a living people gets an invented word and no reason."""
    out = {slot: (adjective(n), n["reason"]) for slot, n in named["peoples"].items()}
    taken = {text.lower() for kind in ("countries", "peoples") for n in named[kind].values() for text in (n["en"], n["stem"])}
    for race, count in peoples.slots().items():
        rng, parts = Rng("spare peoples of", race), content.load("names")["races"][race]
        endings = naming.words()["races"][race]["endings"]
        for slot in (f"{race}_{n}" for n in range(1, count + 1)):
            while slot not in out:
                base = rng.pick(parts["start"]) + rng.pick(["", *parts["middle"]]) + rng.pick(endings)
                name = naming.people_word(race, base)
                if not naming.stammers(base) and not {name["en"].lower(), name["stem"].lower()} & taken:
                    taken |= {name["en"].lower(), name["stem"].lower()}
                    out[slot] = ({"en": name["en"], "ru": naming.capital(name["stem"])}, None)
    return out


# --- Russian --------------------------------------------------------------------------------------

def preposition(kind, word):
    short_form, long_form, before = PREPOSITIONS[kind]
    return long_form if re.match(before, word.lower()) else short_form


def forms(name):
    """{block of the file of the game: text} for one country."""
    gender = naming.GENDERS.index(name["gender"])
    case = {"predlog_kko": 2, "predlog_sso": 4, "predlog_obo": 5, "predlog_vvo": 5}
    return {**{k: name["ru"][i] for k, i in CASES.items()}, **{k: v[gender] for k, v in ENDINGS.items()},
            **{k: preposition(k, name["ru"][i]) for k, i in case.items()}}


RANKS = "in_game/common/customizable_localization/country_ranks.txt"
SUFFIX = "in_game/common/customizable_localization/ru_EU5_custom_suffix.txt"
ORDER = "in_game/common/customizable_localization/country_name_construction.txt"
TRIGGERS = "in_game/common/scripted_triggers/fu_state_words.txt"


def before_choices(text, selector, choices):
    """Keep the cleaned vanilla choices as fallbacks, including ruler titles and the other selectors in the file."""
    [parent] = [n for n in vanilla.parse(text) if n.key == selector]
    at = next(n.start for n in parent.value if n.key == "text")
    return text[:at] + "\n\t".join([*choices, text[at:]])


def rank_forms(key, word, capital):
    """Suffixes of country_ru_flavor: rank and long-name agreement, with or without a link."""
    gender = word["gender"]
    endings = naming.adjective_cases("Городск" + {"m": "ий", "f": "ая", "n": "ое"}[gender])
    link = "[ROOT.GetCountry.Custom('CL_tt')]"
    out = {}
    for kind, values in ENDINGS.items():
        for what in ("rank", "long"):
            out[f"{key}_{kind.replace('end_', 'end' + what + '_')}"] = values[naming.GENDERS.index(gender)]
    for case, i in CASES.items():
        suffix = case.removeprefix("CL_")
        rank = word["ru"][i]
        out[f"{key}_{suffix}"] = rank
        text = (f"[ROOT.GetCountry.GetAdjectiveWithNoTooltip]{endings[i][len('Городск'):]} {rank}" if capital
                else f"{rank} [ROOT.GetCountry.GetNameWithNoTooltip]")
        out[f"{key}_longnamewntt{suffix}"] = text
        out[f"{key}_longname{suffix}"] = f"#L #ONCLICK:COUNTRY,{link} #TOOLTIP:COUNTRY,{link},X {text}#!#!#!"
    return out


def state_files(names, world, cleaned):
    """The same ordered choices drive the rank, Russian cases, and the gender of Saltford Empire.
    Only the original town is fixed; government, rank and the lifestyle of the state faith are live triggers."""
    data = content.load("state_words")
    capitals = [tag for tag, name in names.items() if "long" in name]
    triggers = [block("fu_has_state_word", "NOR = { country_type = pop country_type = army country_type = building }")]
    if capitals:
        triggers.append(block("fu_named_for_capital", block("OR", *(f"tag = {tag}" for tag in capitals))))
    styles = sorted({f["lifestyle"] for f in world["faiths"]})
    for style in styles:
        tests = [f"religion = religion:fu_{f['id']}" for f in world["faiths"] if f["lifestyle"] == style]
        triggers.append(block(f"fu_state_{style}", block("OR", *tests)))

    ranks, cases, order, texts, forms = [], [], [], {}, {}
    for government in data["states"]:
        for rank in data["ranks"]:
            default = naming.state_word(government, rank, None)
            for style in [*styles, None]:
                title = naming.state_word(government, rank, style)
                if style and title == default:
                    continue
                key = "fu_rank_" + title.lower().replace(" ", "_")
                word = data["words"][title]
                tests = (f"fu_has_state_word = yes government_type = government_type:{government} country_rank = country_rank:{rank}"
                         + (f" fu_state_{style} = yes" if style else ""))
                texts[key] = {"en": title, "ru": word["ru"][0]}
                normal = f"text = {{ localization_key = {key} trigger = {{ {tests} }} }}"
                ranks.append(normal)
                if capitals:
                    city = f"fu_named_for_capital = yes {tests}"
                    cases.append(f"text = {{ localization_key = {key}_city trigger = {{ {city} }} }}")
                    texts[f"{key}_city"] = texts[key]
                    forms.update(rank_forms(f"{key}_city", word, True))
                    gender = word["gender"]
                    ending = {"m": "ий", "f": "ая", "n": "ое"}[gender]
                    order.append(f"text = {{ localization_key = fu_city_{gender} trigger = {{ {city} }} }}")
                    texts[f"fu_city_{gender}"] = {"en": "$ADJ$ $RANK$", "ru": f"$ADJ${ending} $RANK$"}
                    texts[f"fu_city_{gender}_map"] = {"en": "$NAME$", "ru": "$NAME$"}
                cases.append(normal)
                forms.update(rank_forms(key, word, False))
    order.append("text = { localization_key = fu_state_name trigger = { fu_has_state_word = yes } }")
    texts["fu_state_name"] = {"en": "$RANK$ of $NAME$", "ru": "$RANK$ $NAME$"}
    texts["fu_state_name_map"] = {"en": "$NAME$", "ru": "$NAME$"}
    files = loc_file("fu_state_words", texts)
    files[RANK_FORMS] = "l_russian:\n" + "".join(
        f' {k}: "{v}"\n' for k, v in forms.items())
    files[TRIGGERS] = join(triggers)
    for path, selector, choices in [(RANKS, "country_flavor", ranks), (SUFFIX, "country_ru_flavor", cases),
                                    (ORDER, "country_name_construction", order)]:
        files[path] = before_choices(cleaned[path] if path in cleaned else vanilla.load(path), selector, choices)
    return files


def grammar(names, world=None):
    """{path: text}: the file of the game with cases and endings for our countries instead of its own.

    names: {tag: name} in the order of the file with the countries, because CL_tt is the number of a country."""
    cleaned = vanilla.generate()["files"]
    text = cleaned[GRAMMAR]             # without what the mod removes; pirates and mercenaries stay
    rows, out = [], []
    for part in re.split(r"^(?=\w+ = \{)", text, flags=re.M):
        kind = part.split(" ", 1)[0]
        if "type = country\n" not in part:
            out.append(part)                                            # ranks of places, unions
            continue
        if kind != "CL_tt" and kind not in forms(next(iter(names.values()))):
            raise ValueError(f"{GRAMMAR} has a new block {kind}")
        default = re.search(r"localization_key = (\w+) fallback = yes", part)[1]
        kept = re.findall(r"text = \{ localization_key = \w+ trigger = \{ tag = \w+ \} \}", part)
        out.append(block(kind, "type = country", "log_loc_errors = no", *kept,
                         *(f"text = {{ localization_key = {tag}_FU_{kind} trigger = {{ tag = {tag} }} }}" for tag in names),
                         f"text = {{ localization_key = {default} fallback = yes }}", "if_invalid_loc = return_empty") + "\n")
    for i, (tag, name) in enumerate(names.items()):
        rows += [f' {tag}_FU_{kind}: "{form}"\n' for kind, form in {"CL_tt": i + FIRST_NUMBER, **forms(name)}.items()]
    files = state_files(names, world, cleaned) if world is not None else {}
    return {**files, GRAMMAR: "".join(out), FORMS: "l_russian:\n" + "".join(rows)}


def faith_names(named):
    """The names, adjectives and reasons consumed by worldfiles.faith_files."""
    return {k: (short(n), adjective(n), n["reason"]) for k, n in named["faiths"].items()}


# --- the check ------------------------------------------------------------------------------------

def check(data, places):
    """(errors, summary): the names are true, and no country, people or faith is called like a place of any kind."""
    named = make(data, places)
    errors = naming.check(named["facts"], named["made"])
    errors += [f"{tag}: no name" for tag in data["countries"] if tag not in named["countries"]]
    kinds = {}
    for n in named["countries"].values():
        kinds[n["why"]["kind"]] = kinds.get(n["why"]["kind"], 0) + 1
    return errors, (f"{len(named['countries'])} countries, {len(named['peoples'])} peoples, {len(named['faiths'])} faiths; "
                    + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    import export
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    world = make(export.load(a.seed))
    a.report.write_text(naming.report(world["facts"], world["made"]), encoding="utf-8")
    print(f"{len(world['countries'])} countries, {len(world['peoples'])} peoples, {len(world['faiths'])} faiths: {a.report}")
