"""The checks of runs find what they should find."""
import pytest

import eventlog
import history
from eventlog import Event


def test_projection():
    assert history.project(50, 10, 100, 20, 150) == pytest.approx(40)
    assert history.project(50, 10, 100, 10) == pytest.approx(10)
    assert history.project(1, 0, 100, 5) == 0


def test_events_that_never_happened_are_reported(monkeypatch):
    log = [Event((2, 1, 1), "WAR_START", "A0A", "A0B")]
    monkeypatch.setattr(eventlog, "of_run", lambda name: (log, ["broken"]))
    monkeypatch.setattr(history, "ends", lambda name: (None, None))
    errors, facts = history.check_events("x", ["WAR_START", "WAR_END"])
    assert errors == ["unreadable line: broken", "no WAR_END events"]
    assert facts == "WAR_START 1, WAR_END 0"


def test_collapse_rates_compare_the_halves(monkeypatch):
    class Save:
        date = "5.1.1"
        tags = {1: "AAA", 2: "BBB", 3: "CCC", 4: "DDD"}

        def owned(self):
            return {1: [1], 2: [2], 3: [3, 4, 5], 4: [6, 7, 8, 9]}

    monkeypatch.setattr(history, "saves", lambda name: ["one"])
    monkeypatch.setattr(history, "World", lambda file: Save())
    log = [Event((4, 1, 1), "COLLAPSE", "AAA"), Event((9, 1, 1), "COLLAPSE", "DDD")]
    assert history.collapse_rates("x", log) == (0, 0.5)


def test_technology_goes_on_at_the_pace_of_the_later_half(monkeypatch):
    import accept
    saves = {1: accept.Facts(year=1, tech=0), 51: accept.Facts(year=51, tech=1), 101: accept.Facts(year=101, tech=4)}
    monkeypatch.setattr(history, "saves", lambda name: list(saves))
    monkeypatch.setattr(history, "World", lambda file: file)
    monkeypatch.setattr(accept, "measure", saves.get)
    assert history.check_tech("x")[0] == []
    saves[101] = accept.Facts(year=101, tech=2, late_tech=["banking"])
    errors, _ = history.check_tech("x")
    assert errors[0] == "later ages: ['banking']" and "26.7 advances in 1337" in errors[1]
