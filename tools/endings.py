"""Endings for the Russian names of peoples where the game shows the bare stem.

The Russian name of a culture is a stem (Шведск), and most texts of the game add the ending: [CULTURE.GetName]ая. Its interface
files and a few texts forget it. generate() returns those files with the ending: "ая", as in "культура"; nothing in English."""
import re

from paths import GAME_DIR

KEY = "FU_PEOPLE_ENDING"
OWNER = "(?:Culture|GetCulture|GetDominantCulture|PopCultureItem|PopsByCultureContribution|CultureGroup)"
NAME = re.compile(rf"\[(?:\w+\.)*{OWNER}\.GetName(?:WithNoTooltip)?(?:\|\w+)?\](?!\[Localize)")
FOLDER = "in_game/gui"

# file -> [(what the text says, what it has to say)]; \1 is the name without its brackets
X = r"\[((?:TARGET_)?CULTURE(?:_GROUP)?\.GetName(?:WithNoTooltip)?)\]"
TEXTS = {
    "triggers": [(rf"народа {X}(?![а-я])", r"[\1|l]ого народа"),
                 (rf"культуры «?{X}»?(?![а-я])", r"[\1|l]ой культуры"),
                 (rf"к культуре {X}(?![а-я])", r"к [\1|l]ой культуре"),
                 (rf"к культурной группе {X}(?![а-я])", r"к [\1|l]ой культурной группе"),
                 (rf"{X}( НЕ)? является", r"[\1]ая культура\2 является")],
    "interfaces": [(rf"от численности {X}(?![а-я])", r"от численности [\1|l]ой культуры")],
}


def read(path):
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def generate():
    out = {f"main_menu/localization/{folder}/fu_endings_l_{folder}.yml": f'l_{folder}:\n {KEY}: "{ending}"\n'
           for folder, ending in [("english", ""), ("russian", "ая")]}
    for path in sorted((GAME_DIR / FOLDER).rglob("*.gui")):
        text = read(path)
        new = NAME.sub(lambda m: f"{m[0]}[Localize('{KEY}')]", text)
        if new != text:
            out[path.relative_to(GAME_DIR).as_posix()] = new
    for name, changes in TEXTS.items():
        rel = f"main_menu/localization/russian/{name}_l_russian.yml"
        text = read(GAME_DIR / rel)
        for old, new in changes:
            text, n = re.subn(old, new, text)
            if not n:
                raise ValueError(f"{rel} has changed: nothing like {old}")
        out[rel] = text
    return out
