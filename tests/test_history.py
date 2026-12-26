"""The checks of runs find what they should find."""
import pytest

import eventlog
import history
import simscript
from eventlog import Event


def test_projection():
    assert history.project(50, 10, 100, 20, 150) == pytest.approx(40)
    assert history.project(50, 10, 100, 10) == pytest.approx(10)
    end = simscript.calendar()[1]
    assert history.project(end - 200, 10, end - 100, 20) == pytest.approx(40)
    assert history.project(1, 0, 100, 5) == 0


def test_events_that_never_happened_are_reported(monkeypatch):
    log = [Event((2, 1, 1), "WAR_START", "A0A", "A0B")]
    monkeypatch.setattr(eventlog, "of_run", lambda name: (log, ["broken"]))
    monkeypatch.setattr(history, "ends", lambda name: (None, None))
    errors, facts = history.check_events("x", ["WAR_START", "WAR_END"])
    assert errors == ["unreadable line: broken", "no WAR_END events"]
    assert facts == "WAR_START 1, WAR_END 0"


def test_dormant_faiths_are_those_of_the_world_of_the_run(monkeypatch):
    worlds = {1: ["a", "b"], 2: ["b", "c"]}
    monkeypatch.setattr(history.simworld, "load", lambda seed: ({"faiths": [{"id": f, "kind": "heresy"} for f in worlds[seed]]}, []))
    monkeypatch.setattr(history.accept, "measure", lambda world: history.accept.Facts(year=100, faiths={"c": 5.0}))
    monkeypatch.setattr(eventlog, "of_run", lambda name: ([Event((2, 1, 1), "HERESY", "A0A")], []))
    monkeypatch.setattr(history, "ends", lambda name: (None, None))
    assert history.check_events("x", ["HERESY"], seed=2) == ([], "HERESY 1, 1 of 2 dormant faiths have followers")
    assert history.check_events("x", ["HERESY"], seed=1)[0] == ["no dormant faith has followers"]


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
    end = simscript.calendar()[1]
    known = {end - 200: 0, end - 150: 10, end - 100: 35}
    saves = {y: accept.Facts(year=y, tech=n) for y, n in known.items()}
    monkeypatch.setattr(history, "saves", lambda name: list(saves))
    monkeypatch.setattr(history, "World", lambda file: file)
    monkeypatch.setattr(accept, "measure", saves.get)
    assert history.check_tech("x")[0] == []                     # half an advance a year; the open ones are soon used up
    saves[end - 100] = accept.Facts(year=end - 100, tech=15, late_tech=["banking"])
    errors, _ = history.check_tech("x")
    assert errors[0] == "later ages: ['banking']" and f"25.0 advances in {end}" in errors[1]
