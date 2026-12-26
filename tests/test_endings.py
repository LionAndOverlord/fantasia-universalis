import re

import endings
from paths import GAME_DIR


def test_every_bare_name_of_a_people_gets_its_ending():
    files = endings.generate()
    gui = {k: v for k, v in files.items() if k.endswith(".gui")}
    assert len(gui) > 15
    for rel, text in gui.items():
        assert not endings.NAME.search(text), rel
        plain = text.replace(f"[Localize('{endings.KEY}')]", "")
        assert plain == endings.read(GAME_DIR / rel), rel             # nothing else has changed
        assert "Language.GetName[" not in text
    russian = files["main_menu/localization/russian/fu_endings_l_russian.yml"]
    assert russian.endswith('"ая"\n')


def test_texts_of_the_game_agree():
    text = endings.generate()["main_menu/localization/russian/triggers_l_russian.yml"]
    assert "[TARGET_CULTURE.GetName|l]ого народа" in text and "[CULTURE.GetName]ая культура НЕ является" in text
    assert not re.search(r"\[(TARGET_)?CULTURE(_GROUP)?\.GetName\](?![а-я]|ая)", text)
