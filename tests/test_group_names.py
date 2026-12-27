"""5.7d: the actual localization keys for pantheons and godless teachings."""
import re

import checks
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
            assert all(re.fullmatch("[А-ЯЁ][а-яё]+[сц]кая", row[key + "_ADJ"]) for key in keys)
            assert [row[k + "_ADJ"] for k in fixed] == ["Безбожническая", "Кровозаветская", "Отступническая"]
        else:
            assert [row[k + "_ADJ"] for k in fixed] == ["Godless", "Bloodsworn", "Apostate"]


def test_validator_checks_godless_adjectives_and_duplicate_group_names():
    world = simworld.load(1)[0]
    called = {f["id"]: (f["name"], {"en": "Devout", "ru": "Набожническ"}, None) for f in world["faiths"]}
    files = worldfiles.faith_files(world, called=called)
    assert checks.check_faith_names(world, files) == []
    path = "main_menu/localization/russian/fu_faiths_l_russian.yml"
    files[path] = files[path].replace("Кровозаветск", "Кровавый Завет").replace("Безбожные учения", "Учение Отступника")
    errors = checks.check_faith_names(world, files)
    assert any("faith_blood" in e and "adjective" in e for e in errors)
    assert any("godless" in e and "faith_apostate" in e for e in errors)
