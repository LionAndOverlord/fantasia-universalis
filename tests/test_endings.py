import re

import endings
import peoples
import simworld
import worldfiles
from paths import GAME_DIR

ENDINGS = "ая|ой|ую|ые|ие|их|ого|ое|ий|им|ими|ому|ом|о"


def test_no_text_adds_an_ending_to_a_whole_name():
    files = endings.generate()
    assert len(files) > 90
    for path in sorted((GAME_DIR / endings.FOLDER).rglob("*.yml")):
        text = files.get(path.relative_to(GAME_DIR).as_posix()) or endings.read(path)
        for m in re.finditer(rf"\[([^\[\]]*)\.GetName(?:WithNoTooltip)?(?:\|\w+)?\](?:#!)?(?:{ENDINGS})(?![а-яё])", text):
            assert endings.kind_of(m[1]) in (None, "family"), f"{path.name}: {m[0]}"


def test_only_names_change():
    """Lines, keys and marks of colour stay as they were."""
    for rel, text in endings.generate().items():
        old = endings.read(GAME_DIR / rel)
        keys = [re.findall(r"^ *([\w.]+):", x, re.M) for x in (old, text)]
        assert keys[0] == keys[1], rel
        for a, b in zip(old.split("\n"), text.split("\n")):
            if a != b:
                assert b.count("[") == b.count("]") and b.count('"') == a.count('"'), b
                opened = [len(re.findall(r"#(?!!)[A-Za-z]+[ :;]", x)) - x.count("#!") for x in (a, b)]
                assert opened[0] == opened[1], b


def test_examples():
    c = endings.convert
    stem = "[Localize(Concatenate('fu_stem_',{}.GetKey)){}]"
    assert c('"[CULTURE.GetName]ая культура"') == '"[CULTURE.GetName] культура"'
    assert c("из [target_culture.GetNameWithNoTooltip|l]ой культуры") == f"из {stem.format('target_culture', '|l')}ой культуры"
    assert c("#L [X.GetCulture.GetName|l]ий#! народ") == \
        f"#L #TOOLTIP:CULTURE,[X.GetCulture.GetID], #L {stem.format('X.GetCulture', '|l')}#!#!ий#! народ"
    assert c("говорит на #L [LANGUAGE.GetName|l]ом#! языке хорошо") == "говорит на языке #L «[LANGUAGE.GetName]»#! хорошо"
    assert c("[LANGUAGE.GetName]ий язык") == "[LANGUAGE.GetName] язык"
    assert c('"[DIALECT.GetName]ий диалект"') == '"Диалект «[DIALECT.GetName]»"'
    assert c("из #L [CULTURE_GROUP.GetName|l]их#! групп населения") == "из населения группы #L «[CULTURE_GROUP.GetName]»#!"
    creed = "[Localize(Concatenate('fu_creed_{}',{}.GetKey))|l]"
    assert c("[RELIGION.GetAdjectiveWithNoTooltip|l]ой") == creed.format("", "RELIGION") + "ой"
    assert c("[X.GetReligion.GetAdjective|l]ую") == f"#TOOLTIP:RELIGION,[X.GetReligion.GetID], #L {creed.format('', 'X.GetReligion')}#!#!ую"
    assert c("[X.GetReligion.GetGroup.GetAdjective|l]ой") == creed.format("group_", "X.GetReligion.GetGroup") + "ой"
    assert c("[RELIGION.GetAdjective]ая вера") == "[RELIGION.GetAdjective] вера"
    assert c("[COUNTRY.GetAdjective|l]ой") == "[COUNTRY.GetAdjective|l]ой"


def test_the_names_are_whole_and_every_people_has_its_stem():
    last = peoples.slots()["orc"]
    files = worldfiles.race_files({f"orc_{last}": ({"en": "Bold Orc", "ru": "Смелооркск"}, {"en": "Why.", "ru": "Почему."})})
    text = files["main_menu/localization/russian/fu_races_l_russian.yml"]
    assert f' fu_orc_{last}: "Смелооркская"' in text and ' fu_orc_group: "Оркская"' in text and ' fu_orc_language: "Оркский"' in text
    order = re.findall(r"^(fu_\w+) = \{", files["in_game/common/cultures/fu_cultures.txt"], re.M)
    assert f' fu_stem_{order.index(f"fu_orc_{last}")}: "Смелооркск"' in text
    assert len(re.findall(r"^ fu_stem_\d+:", text, re.M)) == len(order)


def test_the_map_shows_whole_names_of_faiths():
    world = simworld.load(1)[0]
    files = worldfiles.faith_files(world)
    text = files["main_menu/localization/russian/fu_faiths_l_russian.yml"]
    order = re.findall(r"^(fu_\w+) = \{", files["in_game/common/religions/fu_religions.txt"], re.M)
    whole = dict(re.findall(r'^ (fu_\w+)_ADJ: "(.*)"', text, re.M))
    stems = dict(re.findall(r'^ fu_creed_(\w+): "(.*)"', text, re.M))
    for i, key in enumerate(order):
        assert whole[key] == stems[str(i)] + "ая" == stems[key] + "ая"
    groups = re.findall(r"^(fu_\w+) = \{", files["in_game/common/religion_groups/fu_religion_groups.txt"], re.M)
    assert all(whole[key] == stems[f"group_{i}"] + "ая" for i, key in enumerate(groups))
