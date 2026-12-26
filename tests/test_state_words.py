"""Live state words, without a build or save."""
import copy
import re

import checks
import content
import naming
import vanilla
import worldnames as wn


def choices(script, key):
    parent = next(n for n in vanilla.parse(script) if n.key == key)
    return [(n.value[0].value, {c.key: c.value for c in n.value[1].value}) for n in parent.value
            if n.key == "text" and n.value[0].value.startswith("fu_")]


def test_titles_follow_rank_government_and_all_lifestyles():
    styles = list(content.load("lifestyles")["lifestyles"])
    faiths = [{"id": f"faith_{i}", "lifestyle": s} for i, s in enumerate(styles)]
    files = wn.state_files({"A01": {"long": {}}, "A02": {}}, {"faiths": faiths}, {})
    triggers = files[wn.TRIGGERS]
    assert "tag = A01" in triggers and "tag = A02" not in triggers
    for f in faiths:
        assert f"religion = religion:fu_{f['id']}" in triggers
    assert "country_flavor_ruler_male" in files[wn.RANKS]
    ranks, cases, order = (choices(files[path], key) for path, key in [
        (wn.RANKS, "country_flavor"), (wn.SUFFIX, "country_ru_flavor"), (wn.ORDER, "country_name_construction")])
    texts = dict(re.findall(r'^ (\w+): "(.*)"$', files["main_menu/localization/russian/fu_state_words_l_russian.yml"], re.M))
    forms = dict(re.findall(r'^ (\w+): "(.*)"$', files[wn.RANK_FORMS], re.M))
    data = content.load("state_words")
    for government in data["states"]:
        for rank in data["ranks"]:
            for style in [*styles, None]:
                facts = {"government_type": "government_type:" + government, "country_rank": "country_rank:" + rank,
                         "fu_has_state_word": "yes", f"fu_state_{style}": "yes"}
                def first(rows):
                    return next(key for key, tests in rows if tests.items() <= facts.items())
                word = data["words"][naming.state_word(government, rank, style)]
                key = first(ranks)
                assert first(cases) == key and texts[key] == word["ru"][0]
                assert texts[first(order)] == "$RANK$ $NAME$"
                assert forms[key + "_GEN"] == word["ru"][1]
                assert forms[key + "_endrank_fem"] == {"m": "", "f": "а", "n": "о"}[word["gender"]]
                facts["fu_named_for_capital"] = "yes"
                assert first(cases) == key + "_city"
                assert first(order) == "fu_city_" + word["gender"]
                assert texts[first(order) + "_map"] == "$NAME$"
                assert forms[first(cases) + "_longnamewnttINST"].endswith(word["ru"][4])


def test_lifestyle_exceptions_and_no_capitals():
    files = wn.state_files({}, {"faiths": [{"id": "faith_01", "lifestyle": "traders"}]}, {})
    assert "fu_named_for_capital" not in "".join(files.values())
    assert "fu_rank_trade_league" in files[wn.RANKS]
    assert naming.state_word("republic", "rank_duchy", "traders") == "Trade League"
    assert naming.state_word("republic", "rank_duchy", None) == "Republic"
    assert naming.state_word("theocracy", "rank_county", "temple") == "Cloister"
    assert naming.state_word("steppe_horde", "rank_duchy", "horde") == "Horde"


def test_validation_checks_default_titles_and_cases(monkeypatch):
    assert checks.check_state_words() == []
    load = content.load
    data = copy.deepcopy(load("state_words"))
    monkeypatch.setattr(content, "load", lambda key: data if key == "state_words" else load(key))
    data["states"]["monarchy"]["default"][0] = "-"
    data["words"]["Cloister"]["ru"].pop()
    errors = checks.check_state_words()
    assert any("monarchy default" in e for e in errors)
    assert any("Cloister" in e for e in errors)
