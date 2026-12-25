import pytest

import eventlog
from eventlog import Event

HEAD = "[10:00:01][jomini_effect_impl.cpp:416]: common/on_action/fu_world.txt:12: "


def line(kind, date="3 February, 214", rest="A0A|B0B|uppsala|why"):
    return f"{HEAD}FU|{date}|{kind}|{rest}\n"


@pytest.mark.parametrize("kind", eventlog.TYPES)
def test_every_type_is_read(kind):
    events, bad = eventlog.parse(line(kind))
    assert events == [Event((214, 2, 3), kind, "A0A", "B0B", "uppsala", "why")] and not bad


def test_there_are_13_types_as_in_the_spec():
    from paths import ROOT
    spec = (ROOT / "SPEC.md").read_text(encoding="utf-8")
    listed = spec.split("Types in v1:")[1].split("\n")[0]
    assert len(eventlog.TYPES) == 13 and all(f"`{t}`" in listed for t in eventlog.TYPES)


def test_repeats_are_removed_and_order_is_kept():
    text = line("SPAWN") + line("EXPAND") + line("SPAWN") + line("SPAWN", date="4 February, 214")
    events, _ = eventlog.parse(text)
    assert [(e.type, e.date[2]) for e in events] == [("SPAWN", 3), ("EXPAND", 3), ("SPAWN", 4)]


def test_other_lines_are_ignored():
    assert eventlog.parse("[10:00:01][x.cpp:1]: something else\n") == ([], [])


@pytest.mark.parametrize("text", ["FU|3 February, 214|PARTY|a|b|c|d", "FU|3 February, 214|SPAWN|a|b|c",
                                  "FU|214.2.3|SPAWN|a|b|c|d", "FU|3 Smarch, 214|SPAWN|a|b|c|d"])
def test_broken_lines_are_reported(text):
    events, bad = eventlog.parse(text)
    assert not events and len(bad) == 1


def test_empty_fields_are_allowed():
    events, bad = eventlog.parse(line("DISASTER", rest="||uppsala|plague"))
    assert events[0].who == "" and events[0].details == "plague" and not bad


def test_a_run_replaces_what_its_predecessor_did_after_the_save():
    first = [Event((y, 1, 1), "SPAWN", str(y)) for y in (1, 24, 25, 26)]
    second = [Event((y, 1, 1), "SPAWN", "new " + str(y)) for y in (25, 27)]
    assert [e.who for e in eventlog.join([first, second])] == ["1", "24", "new 25", "new 27"]


def test_a_dollar_left_by_the_game_is_dropped():
    assert eventlog.parse_line("1 May, 9|MIRACLE|A0B|god_05|nyemo|minor$ paths").details == "minor paths"
