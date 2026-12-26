"""The same people rules with and without history logging (PLAN 5.7b)."""
import re
from types import SimpleNamespace

import pytest

import content
import eventlog
import history
import people_events as events
import vanilla
import worldfiles
import worldread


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
        assert "fu_people_contact = yes" in pulse and "fu_mix_peoples = yes" in pulse
    for path in history:
        assert re.sub(r"^\s*(?:set_global_variable|debug_log) = .*\n", "", history[path], flags=re.M) == play[path]
    lines = re.findall(r'debug_log = "FU\|([^"]*)"', "\n".join(history.values()))
    parsed = [eventlog.parse_line(re.sub(r"\[[^\]]*\]", "x", line.replace("[GetDateString]", "1 May, 5"))) for line in lines]
    assert {e.type for e in parsed} == {"VIEW", "PRIMARY"}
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


def test_views_go_from_the_save_into_play():
    """In a save the first number is the length of the list, then come numbers of cultures with what is thought of them."""
    world = worldread.World.__new__(worldread.World)
    world.save = {"culture_manager": {"database": {
        0: {"name": "fu_orc_1", "opinion_sparse": {1: "enemy", 2: "neutral", None: [3]}}, 1: {"name": "fu_orc_2"}, 2: {"name": "fu_elf_1"}}}}
    world.cultures = {0: "fu_orc_1", 1: "fu_orc_2", 2: "fu_elf_1"}
    assert world.views() == {"orc_1": {"orc_2": "enemy"}}
    text = worldfiles.race_files(views=world.views())["in_game/common/cultures/fu_cultures.txt"]
    assert text.count("opinions = {") == 1 and re.search(r"fu_orc_1 = \{[^}]*\}[^=]*.*?fu_orc_2 = enemy", text, re.S)


def test_what_a_minority_lost_is_counted():
    """Half of the orcs of another people became like their rulers in ten years, the elves stayed."""
    def world(date, own, orcs, elves):
        w = SimpleNamespace(date=date, countries={7: {"primary_culture": 0}}, cultures={0: "fu_orc_1", 1: "fu_orc_2", 2: "fu_elf_1"},
                            locations={1: {"owner": 7}})
        w.location_pops = lambda i: [{"culture": c, "size": n} for c, n in enumerate((own, orcs, elves))]
        return w
    rows, years = history.assimilation(world("1.1.1", 10, 10, 10), world("11.1.1", 15, 5, 10))
    assert years == 10 and round(rows["inside a race"][1], 3) == 0.067 and rows["between races"][1] == 0
