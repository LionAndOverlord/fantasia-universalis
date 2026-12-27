"""Russian names of peoples, groups, languages and dialects: whole words, and texts of the game that agree with them.

In vanilla the Russian name of a culture is a stem (Шведск) and the texts add the ending: [CULTURE.GetName]ая. The map, lists
and many windows show the bare stem. So here the names are whole words (Нагорнооркская, as in "культура"; Оркский, as in
"язык"; Нагорнооркский говор), and generate() rewrites every Russian text of the game that adds an ending:

- a people has its stem in fu_stem_<number>, and a text finds it by the key of the culture;
- a group, a language or a dialect has no key that a text could ask for, so the noun goes first: языка «Оркский»;
- the map of religions shows the bare adjective of a faith, so that is whole too (Ажираитская, as in "религия"), and a faith
  or a pantheon has its stem in fu_creed_<key>."""
import re

from paths import GAME_DIR

FOLDER = "main_menu/localization/russian"
STEM = "fu_stem_"                               # and the place of the people in fu_cultures.txt, which is its key in the game

CREED = "fu_creed_"                             # the same for a faith, fu_creed_group_ for a pantheon: with its place and with its name

# file -> [(what the text says, what it has to say)], where vanilla forgot the ending; \1 is the name without its brackets
X = r"\[((?:TARGET_)?CULTURE(?:_GROUP)?\.GetName(?:WithNoTooltip)?)\]"
TEXTS = {
    "triggers": [(rf"народа {X}(?![а-я])", r"[\1|l]ого народа"),
                 (rf"культуры «?{X}»?(?![а-я])", r"[\1|l]ой культуры"),
                 (rf"к культуре {X}(?![а-я])", r"к [\1|l]ой культуре"),
                 (rf"к культурной группе {X}(?![а-я])", r"к [\1|l]ой культурной группе"),
                 (rf"{X}( НЕ)? является", r"[\1]ая культура\2 является"),
                 (r"исповедующего \[TARGET_RELIGION\.GetAdjective\] религию", "исповедующего [TARGET_RELIGION.GetAdjective|l]ую религию"),
                 (r"последователей \[TARGET_RELIGION\.GetAdjective\] ", "последователей [TARGET_RELIGION.GetAdjective|l]ой религии ")],
    "colonisation": [(r"(страны \[COUNTRY\.GetReligion\.GetAdjective)\] вероисповедания", r"\1|l]ого вероисповедания")],
    "general_tooltips": [(r"с (\$RELIGION_ADJECTIVES\|l\$)ой (\[Concept\('primary_religion', '[^']*'\)\|e\])", r"с \2: \1")],
    "interfaces": [(rf"от численности {X}(?![а-я])", r"от численности [\1|l]ой культуры")],
}

NAME = re.compile(r"(?P<open>#L )?\[(?P<who>[^\[\]]*?)\.(?P<get>GetName(?:WithNoTooltip)?)(?P<form>\|\w+)?\]"
                  r"(?P<end>[а-яё]*)(?P<mark>!)?(?P<close>#!)?"
                  r"(?P<noun> (?:\[Concept\('[^']*', '[^']*'\)(?:\|\w+)?\]|(?:культурн\w+ )?[а-яёА-ЯЁ]+))?(?P<then>\[Select_CString)?")
ADJECTIVE = re.compile(r"\[(?P<who>[^\[\]]*?)\.(?P<get>GetAdjective(?:WithNoTooltip)?)(?P<form>\|\w+)?\](?P<end>[а-яё]*)"
                       r"(?P<then>\[Select_CString)?")
KINDS = [("group", r"culture_?group$"), ("family", r"language_?family$|^getfamily$"), ("people", r"culture$"),
         ("dialect", r"dialect$"), ("language", r"language$")]
OWN_NOUN = {"group": r"групп", "language": r"язык", "dialect": r"диалект"}
BESIDE = {"group": "группы", "language": "языка", "dialect": "диалекта"}            # after any other noun
ALONE = {"ом": "языке", "им": "языком", "ого": "языка", "ой": "страной языка"}      # nothing after the name
WHOLE = {"people": ("ая",), "group": ("ая",), "language": ("ий",), "dialect": ("ий",)}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def kind_of(who):
    """What the name belongs to, by the last word of the expression: ROOT.GetCountry.GetCulture, SCOPE.sCulture('target')."""
    last = re.sub(r"\(.*", "", who.split(".")[-1]).lower()
    return next((k for k, pattern in KINDS if re.search(pattern, last)), None)


def stem(who, get, form):
    text = f"[Localize(Concatenate('{STEM}',{who}.GetKey)){form or ''}]"
    return text if get.endswith("NoTooltip") else f"#TOOLTIP:CULTURE,[{who}.GetID], #L {text}#!#!"


def capital(noun):
    """The noun at the start of a sentence, also inside [Concept('dialect', 'диалект')|e]."""
    return re.sub(r"^(\[Concept\('[^']*', ')?(.)", lambda m: (m[1] or "") + m[2].upper(), noun)


def agree(m):
    kind, end, noun, then = kind_of(m["who"]), m["end"], m["noun"] or "", m["then"] or ""
    opened, marked, closed = m["open"] or "", m["mark"] or "", m["close"] or ""
    if kind in (None, "family"):
        return m[0]
    name = f"[{m['who']}.{m['get']}{m['form'] or ''}]"
    if kind == "people":
        if end in WHOLE[kind] or not end and not (then and not noun):
            return f"{opened}{name}{marked}{closed}{noun}{then}"
        return f"{opened}{stem(m['who'], m['get'], m['form'])}{end}{marked}{closed}{noun}{then}"
    word = re.search(r"'([^']*)'\)", noun)
    own = re.search(OWN_NOUN[kind], (word[1] if word else noun).lower()) is not None
    if not end and not (kind == "dialect" and own) or end in WHOLE[kind] and not (kind == "dialect" and own):
        return f"{opened}{name}{marked}{closed}{noun}{then}"
    quoted = f"{opened}«[{m['who']}.{m['get']}]»{closed}"
    noun = noun.strip()
    if not noun:
        return f"{ALONE[end]} {quoted}{marked}{then}"
    noun = noun if m["form"] == "|l" else capital(noun)
    return f"{noun} {quoted}{then}" if own else f"{noun} {BESIDE[kind]} {quoted}{then}"


def creed(m):
    """The adjective of a faith or of a pantheon. The other adjectives of the game are those of countries."""
    who, end = m["who"], m["end"]
    last = re.sub(r"\(.*", "", who.split(".")[-1]).lower()
    group = re.search(r"religion_?group$", last) or last == "getgroup" and "religion" in who.lower()
    if not group and not last.endswith("religion") or end in ("", "ая") and not m["then"]:
        return m[0].removesuffix("ая") if group or last.endswith("religion") else m[0]
    text = f"[Localize(Concatenate('{CREED}{'group_' if group else ''}',{who}.GetKey)){m['form'] or ''}]"
    if not group and not m["get"].endswith("NoTooltip"):
        text = f"#TOOLTIP:RELIGION,[{who}.GetID], #L {text}#!#!"
    return f"{text}{end}{m['then'] or ''}"


def convert(text):
    # "групп населения" is not a cultural group
    text = re.sub(r"(их#!|их) групп населения", r"\1 населения", text)
    return ADJECTIVE.sub(creed, NAME.sub(agree, text))


def generate():
    out = {}
    for path in sorted((GAME_DIR / FOLDER).rglob("*.yml")):
        text = old = read(path)
        for before, after in TEXTS.get(path.name.removesuffix("_l_russian.yml"), []):
            text, n = re.subn(before, after, text)
            if not n:
                raise ValueError(f"{path.name} has changed: nothing like {before}")
        text = convert(text)
        if text != old:
            out[path.relative_to(GAME_DIR).as_posix()] = text
    return out
