import pytest

import assimilation
import content


def test_matched_losses_ignore_changed_owners_and_missing_minorities():
    a, b, c, d = [(tag, 1, "open") for tag in "ABCD"]
    n, rates = assimilation.losses({a: (.2, .2), b: (.2, .2), c: (0, .2)},
                                    {a: (.18, .19), d: (0, 0), c: (.1, .2)}, "open")
    assert n == 1
    assert rates == pytest.approx([.1, .05])


def test_assimilation_probe_uses_production_peoples_and_rate():
    files = assimilation.generate()
    cultures = files["in_game/common/cultures/fu_cultures.txt"]
    assert all(f"{key} = {{" in cultures for key in ("fu_orc_1", "fu_orc_2", "fu_elf_1"))
    text = files["in_game/common/scripted_effects/fu_mix.txt"]
    assert "has_shared_culture_group = root.culture" in text
    assert "religion = religion:fu_faith_open" in text
    assert "any_pop = { culture = root.culture }" in text
    speed = content.load("peoples")["assimilation"]
    assert f"fraction = {speed['annual']} culture = root.culture" in text
    faiths = files["in_game/common/religions/fu_religions.txt"]
    for k in ("faiths", "never"):
        assert f"global_pop_assimilation_speed_modifier = {speed[k]}" in faiths
