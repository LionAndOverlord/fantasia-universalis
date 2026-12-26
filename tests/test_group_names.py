"""5.7d: the actual localization keys for pantheons and godless teachings."""
import re

import naming
import simworld
import worldfiles


def test_a_pantheon_has_an_adjective_not_the_genitive_of_its_god():
    name, adjective = naming.pantheon({"en": "Ostar", "ru": "Остар"})
    assert name == {"en": "Pantheon of Ostar", "ru": "Пантеон Остара"}
    assert adjective == {"en": "Ostarian", "ru": "Остарианск"}


def test_both_languages_have_all_groups_and_both_outcasts_even_while_asleep():
    world = simworld.load(1)[0]
    files = worldfiles.faith_files(world)
    for folder in ("english", "russian"):
        text = files[f"main_menu/localization/{folder}/fu_faiths_l_{folder}.yml"]
        row = dict(re.findall(r'^ fu_(\w+): "(.+)"$', text, re.M))
        fixed = ["godless", "faith_blood", "faith_apostate"]
        keys = fixed + [p["id"] for p in world["pantheons"]]
        assert len({row[key] for key in keys}) == len(keys)
        assert all(row[key + "_ADJ"] != row[key] for key in keys)
        if folder == "russian":
            assert all(re.fullmatch("[А-ЯЁ][а-яё]+[сц]к", row[key + "_ADJ"]) for key in keys)
            assert [row[k + "_ADJ"] for k in fixed] == ["Безбожническ", "Кровозаветск", "Отступническ"]
        else:
            assert [row[k + "_ADJ"] for k in fixed] == ["Godless", "Bloodsworn", "Apostate"]
