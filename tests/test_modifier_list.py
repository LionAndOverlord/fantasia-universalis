"""The list of modifiers: our selection names only what the game knows, and numbers are written as the interface writes them."""
import pytest

import modifier_list
from paths import GAME_DIR

PERCENT = {"percent": "yes", "already_percent": None, "boolean": None}


def test_numbers_and_texts():
    assert modifier_list.shown(0.1, PERCENT) == "+10%"
    assert modifier_list.shown(-0.5, {**PERCENT, "percent": None}) == "-0.5"
    assert modifier_list.shown(5, {**PERCENT, "percent": None, "already_percent": "yes"}) == "+5%"
    assert modifier_list.shown(True, PERCENT) == "да"
    assert modifier_list.plain("Влияет на [Concept('siege', 'осаду')|e] #TOOLTIP:GOODS,glass,X #L стекла#!#!.") == "Влияет на осаду стекла."
    assert modifier_list.usual({"laws": ["9"], "gods": ["1", "2", "yes", "6"]}) == (2, 1, 6)


def test_definitions():
    found = modifier_list.definitions("a={\n\tpercent=yes\n\tgame_data={\n\t\tcategory=country\n\t}\n}\nb = {\n\tcolor = bad\n}\n")
    assert found["a"]["percent"] == "yes" and found["a"]["category"] == "country" and found["b"]["color"] == "bad"


def test_ideas_are_well_formed():
    ideas = modifier_list.ideas()
    keys = [i[1] for i in ideas]
    assert len(keys) == len(set(keys))
    for theme, key, value, who, spheres, note in ideas:
        assert who and set(who) <= set(modifier_list.KINDS) and set(spheres) <= set(modifier_list.SPHERES) and note, key
        assert spheres or who == "c" or set(who) == {"t", "c"}, f"{key}: an aspect needs a sphere"


@pytest.mark.skipif(not GAME_DIR.exists(), reason="needs the game")
def test_the_game_knows_every_idea():
    table = modifier_list.rows()
    assert {i[1] for i in modifier_list.ideas()} <= {r["key"] for r in table}
    assert all(r["ru"] and "$" not in r["ru"] for r in table if r["theme"])
    food = next(r for r in table if r["key"] == "global_monthly_food_modifier")
    assert food["usual"].endswith("%"), "the game writes this one as a named number"
    text = modifier_list.page(table)
    assert "</script></html>" in text and text.count("<script>") == 1
