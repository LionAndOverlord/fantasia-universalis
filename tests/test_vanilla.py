import re

import pytest

import vanilla
from paths import GAME_DIR
from validate import brace_balance

pytestmark = pytest.mark.skipif(not GAME_DIR.exists(), reason="the game is not installed")

GONE = {"religion": {"catholic", "sunni"}, "culture": {"swedish"}, "c": {"SWE"}, "event": {"flavor_swe.1"},
        "religion_group": {"christian"}, "situation": {"black_death"}}


def rewrite(monkeypatch, text, folder="decisions", **more):
    rel = f"in_game/common/{folder}/test.txt"
    monkeypatch.setattr(vanilla, "load", lambda _: text)
    monkeypatch.setattr(vanilla, "tree", lambda _: vanilla.parse(text))
    out = vanilla.Rewriter(GONE, **more).rewrite(rel)
    return None if out is None else re.sub(r"\s+", " ", out).strip()


def test_parser_keeps_places():
    text = 'a = { b = c # d = {\n e = "x { y" } color = rgb { 1 2 3 } list = { one two } n >= 3'
    nodes = vanilla.parse(text)
    assert [n.key for n in nodes] == ["a", "color", "list", "n"]
    assert [c.key for c in nodes[0].value] == ["b", "e"]
    assert [c.key for c in nodes[2].value] == ["one", "two"] and nodes[3].op == ">="
    assert text[nodes[1].start:nodes[1].end] == "color = rgb { 1 2 3 }"


def test_conditions_become_constant(monkeypatch):
    assert rewrite(monkeypatch, "x = { potential = { religion = religion:catholic } }") == \
        "x = { potential = { always = no } }"
    assert rewrite(monkeypatch, "x = { trigger = { NOT = { c:SWE ?= { at_war = yes } } religion != religion:sunni } }") == \
        "x = { trigger = { NOT = { always = no } always = yes } }"
    assert rewrite(monkeypatch, "x = { potential = { OR = { tag = SWE tag = OUR } } }") == \
        "x = { potential = { OR = { always = no tag = OUR } } }"


def test_conditions_with_arguments_go_as_a_whole(monkeypatch):
    assert rewrite(monkeypatch, "x = { create_visible = { religion_percentage = { religion = religion:sunni value > 1 } } }") == \
        "x = { create_visible = { always = no } }"
    assert rewrite(monkeypatch, "x = { potential = { owner = { religion = religion:sunni } } }") == \
        "x = { potential = { owner = { always = no } } }"


def test_historical_events_do_not_spread(monkeypatch):
    assert rewrite(monkeypatch, "e.1 = { dynamic_historical_event = { tag = SWE from = 1360.1.1 } title = a }") == \
        "e.1 = { title = a }"


def test_effects_are_dropped(monkeypatch):
    assert rewrite(monkeypatch, "x = { effect = { add_gold = 5 change_religion = religion:catholic } }") == \
        "x = { effect = { add_gold = 5 } }"
    assert rewrite(monkeypatch, "x = { effect = { trigger_event_silently = { id = flavor_swe.1 days = 5 } } }") == \
        "x = { effect = { } }"
    assert rewrite(monkeypatch, "x = { effect = { if = { limit = { culture = culture:swedish } add_gold = 1 } } }") == \
        "x = { effect = { if = { limit = { always = no } add_gold = 1 } } }"


def test_effects_after_else_are_effects(monkeypatch):
    assert rewrite(monkeypatch, "x = { effect = { else_if = { limit = { a = b } change_religion = religion:sunni } } }") == \
        "x = { effect = { else_if = { limit = { a = b } } } }"


def test_type_arguments(monkeypatch):
    monkeypatch.setitem(GONE, "special_status", {"elector"})
    text = "= { type = elector add_gold = 1 }"
    assert rewrite(monkeypatch, f"x = {{ effect = {{ every_country_with_special_status_of_type {text} }} }}") == \
        "x = { effect = { } }"
    assert rewrite(monkeypatch, f"x = {{ trigger = {{ any_country_with_special_status_of_type {text} }} }}") == \
        "x = { trigger = { always = no } }"


def test_numbers_become_zero(monkeypatch):
    assert rewrite(monkeypatch, 'x = { ai_will_do = { value = "c:SWE.gold" add = 5 add = "c:SWE.gold" } }') == \
        "x = { ai_will_do = { value = 0 add = 5 } }"


def test_whitelists_stay_closed(monkeypatch):
    assert rewrite(monkeypatch, "x = { allowed_culture = swedish allow = { a = b } }") == \
        "x = { allow = { always = no a = b } }"
    assert "allow = { always = no }" in rewrite(monkeypatch, "x = { allowed_culture = swedish }")
    assert rewrite(monkeypatch, "x = { allowed_culture = swedish allowed_culture = ours }") == \
        "x = { allowed_culture = ours }"


def test_a_statement_gets_a_new_value(monkeypatch):
    change = {"in_game/common/decisions/test.txt": {"x": {"ai_will_do": "{ value = 100 }", "ai_tick": "monthly"}}}
    assert rewrite(monkeypatch, "x = { a = b ai_will_do = { value = -1000 } } y = { ai_will_do = { value = -1000 } }", change=change) == \
        "x = { ai_tick = monthly a = b ai_will_do = { value = 100 } } y = { ai_will_do = { value = -1000 } }"


def test_text_is_replaced_and_must_be_there(monkeypatch):
    rel = "in_game/common/decisions/test.txt"
    assert rewrite(monkeypatch, "x = { limit = { owner = root } }", replace={rel: {"owner = root": "owner ?= root"}}) == \
        "x = { limit = { owner ?= root } }"
    with pytest.raises(ValueError):
        rewrite(monkeypatch, "x = { a = b }", replace={rel: {"owner = root": "owner ?= root"}})


def test_other_things_stay(monkeypatch):
    assert rewrite(monkeypatch, "x = { potential = { religion = religion:ours } # religion:catholic\n }") is None
    assert "change_culture" not in rewrite(monkeypatch, "x = { effect = { change_culture = culture:ours } }",
                                           drop=["change_culture"])
    assert rewrite(monkeypatch, "x = { a = b }", disable={"in_game/common/decisions/test.txt": ["x"]}) == \
        "x = {potential = { always = no } a = b }"
    assert rewrite(monkeypatch, "x = { trigger = { a = b } }", "on_action",
                   disable={"in_game/common/on_action/test.txt": ["x"]}) == "x = { trigger = { always = no a = b } }"


@pytest.fixture(scope="module")
def made():
    return vanilla.generate()


def test_rewritten_files_are_whole(made):
    for rel, text in made["files"].items():
        if not text.startswith("# Removed"):
            assert brace_balance(text) == brace_balance(vanilla.load(rel)), rel


def test_no_reference_is_left(made):
    p = vanilla.plan()
    again = vanilla.Rewriter(vanilla.missing(p["folders"], set(p["files"])))
    for rel, text in made["files"].items():
        for prefix, name in again.links.findall(re.sub(r"#[^\n]*", "", text)):
            assert name not in again.gone.get(prefix, ()), f"{rel}: {prefix}:{name}"


def test_ai_tribes_may_settle_like_hordes(made):
    actions = {n.key: {c.key: c for c in n.value} for n in
               vanilla.parse(made["files"]["in_game/common/generic_actions/government_conversions.txt"]) if n.op}
    horde, tribe = actions["steppe_horde_to_monarchy"], actions["tribal_to_monarchy"]
    assert [tribe[k].value for k in ("ai_tick", "ai_tick_frequency")] == [horde[k].value for k in ("ai_tick", "ai_tick_frequency")]
    assert [c.value for c in tribe["ai_will_do"].value] == [c.value for c in horde["ai_will_do"].value] == ["100"]
    assert [c.value for c in actions["monarchy_to_republic"]["ai_will_do"].value] == ["-1000"]


def test_nothing_changes_a_race(made):
    for rel, f in vanilla.sources().items():
        if not vanilla.in_folder(rel, made["folders"]) and "localization" not in rel:
            text = made["files"].get(rel) or vanilla.load(rel)
            assert not re.search(r"^[^#\n]*\bchange_culture\s*=\s*[^{\s]", text, re.M), rel


def test_no_condition_becomes_empty(made):
    """An emptied condition would be true for everyone."""
    def blocks(nodes, path=()):
        for n in nodes:
            if isinstance(n.value, list):
                yield from blocks(n.value, path + (n.key,))
                if vanilla.TRIGGERS.match(n.key) and not n.value:
                    yield path + (n.key,)

    for rel, text in made["files"].items():
        if not text.startswith("# Removed"):
            assert set(blocks(vanilla.parse(text))) <= set(blocks(vanilla.tree(rel))), rel
