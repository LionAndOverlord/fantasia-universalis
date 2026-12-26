"""The same people rules with and without history logging (PLAN 5.7b)."""
import re

import pytest

import content
import eventlog
import people_events as events
import vanilla


@pytest.fixture
def scripts(monkeypatch):
    # Exercise the actual action file without rebuilding the cache of every vanilla database.
    rules = vanilla.plan(["race"])
    cleaned = vanilla.Rewriter({}, rules["drop"], rules["disable"]).rewrite(events.ACTION)
    monkeypatch.setattr(vanilla, "generate", lambda: {"files": {events.ACTION: cleaned}})
    return cleaned, events.generate(history=True), events.generate()


def test_yearly_in_history_and_play(scripts):
    _, history, play = scripts
    assert history.keys() == play.keys()
    for files in (history, play):
        for text in files.values():
            assert vanilla.parse(text)
        pulse = files["in_game/common/on_action/fu_people_year.txt"]
        assert pulse.count("yearly_country_pulse") == 1 and "monthly" not in pulse
        assert "fu_people_contact = yes" in pulse and "fu_persecute = yes" in pulse
    for path in history:
        assert re.sub(r"^\s*(?:set_global_variable|debug_log) = .*\n", "", history[path], flags=re.M) == play[path]
    lines = re.findall(r'debug_log = "FU\|([^"]*)"', "\n".join(history.values()))
    parsed = [eventlog.parse_line(re.sub(r"\[[^\]]*\]", "x", line.replace("[GetDateString]", "1 May, 5"))) for line in lines]
    assert {e.type for e in parsed} == {"VIEW", "PRIMARY", "PERSECUTION"}
    assert {e.details for e in parsed if e.type == "VIEW"} == {"up", "down"}


def test_only_the_primary_action_is_replaced(scripts):
    cleaned, history, _ = scripts
    text = history[events.ACTION]
    def other_actions(source):
        return [source[n.start:n.end] for n in vanilla.parse(source) if n.key != "change_primary_culture"]
    assert other_actions(cleaned) == other_actions(text) and other_actions(text)
    [node] = [n for n in vanilla.parse(text) if n.key == "change_primary_culture"]
    action = text[node.start:node.end]
    assert "always = no" not in action and "can_change_primary_culture" in action
    assert "dominant_culture" in action and "at_war = no" in action
    selection, effect = action.split("effect = {")
    for part, target in [(selection, "root"), (effect, "scope:target")]:
        assert f"has_shared_culture_group = {target}" in part
        assert f"NOT = {{ culture = {target} }}" in part
        assert f"culture_population_in_country = {{ culture = {target} value > 0 }}" in part
    assert effect.index("exists = scope:target") < effect.index("has_shared_culture_group") < effect.index("change_culture = scope:target")
    assert "add_accepted_culture = scope:fu_former" in effect


def test_contacts_are_limited_and_war_never_improves_views():
    data = content.load("peoples")["relations"]
    assert 0 < data["other_faith"] < data["shared_faith"] < 100
    war, peace = events.relations(data, False).split("random_neighbor_country")
    assert "random_country_at_war_with" in war and "change = 1" not in war
    assert "value > enemy" in war and "change = -1" in war
    assert "religion = root.religion" in peace and "value < kindred" in peace
    for part in (war, peace):
        assert "NOT = { culture = root.culture }" in part
    assert peace.count("random_list") == 2


def test_persecution_moves_real_people_only():
    data = content.load("peoples")["persecution"]
    text = events.persecution(data, False)
    assert all(0 < data[k] < 1 for k in ("killed", "flee", "settlers"))
    assert "reverse_cultural_view = { target = root.culture value < neutral }" in text
    assert "NOT = { is_primary_or_accepted_in = root }" in text and "NOT = { is_tolerated_in = root }" in text
    assert text.count(events.ORDINARY) == text.count(events.LIVING) == 2
    assert "any_pop = { culture = root.culture }" in text
    assert text.index("clear_saved_scope = fu_asylum") < text.index("has_primary_or_accepted_culture = scope:fu_victim")
    assert text.index("add_pop_size") < text.index("exists = scope:fu_asylum") < text.index("split_pop")
    assert "NOT = { location = scope:fu_district }" in text
    assert text.count("split_pop") == 2 and "add_pop =" not in text and "change_pop_culture" not in text
