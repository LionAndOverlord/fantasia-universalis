from copy import deepcopy

import pytest

import checks
import content
import worldgen
from rng import Rng

SEEDS = range(1, 101)


@pytest.fixture(scope="module")
def worlds():
    return [worldgen.make_world(seed) for seed in SEEDS]


def test_gods_follow_the_rules(worlds):
    for w in worlds:
        assert checks.check_gods(w) == [], w["seed"]


def test_budgets_follow_the_distribution(worlds):
    budgets = [g["budget"] for w in worlds for g in w["gods"]]
    mean = sum(budgets) / len(budgets)
    deviation = (sum((b - mean) ** 2 for b in budgets) / len(budgets)) ** 0.5
    assert abs(mean - 2.5) < 0.05 and abs(deviation - 0.6) < 0.05


def test_gods_differ(worlds):
    """Few strong aspects or about a dozen strange ones, as in the draft."""
    gods = [g for w in worlds for g in w["gods"]]
    assert any(len(g["aspects"]) <= 3 and g["audience"] >= 0.8 for g in gods)
    assert any(len(g["aspects"]) >= 10 and g["esoteric"] for g in gods)
    assert {g["female"] for g in gods} == {True, False}


@pytest.mark.parametrize("profile", worldgen.PROFILES)
def test_no_affordable_aspect_is_left(profile):
    for i in range(50):
        budget = 1 + i * 0.06
        bought = worldgen.draw_aspects(Rng(i, "test"), budget, profile)
        left = budget - sum(content.aspects()[a]["price"] for a in bought)
        cheapest = min(content.load("aspects")["groups"][g]["price"] for g in worldgen.PROFILES[profile][1])
        assert -1e-6 <= left < cheapest


def test_mistakes_are_caught(worlds):
    def broken(change):
        w = deepcopy(worlds[0])
        change(w["gods"])
        return checks.check_gods(w)

    assert broken(lambda gods: gods.pop())
    assert broken(lambda gods: gods[0].update(budget=5))
    assert broken(lambda gods: gods[0]["aspects"].append(gods[0]["aspects"][0]))
    assert broken(lambda gods: gods[0].update(aspects=list(content.aspects())[:5]))
    assert broken(lambda gods: gods[0].update(esoteric=not gods[0]["esoteric"]))
    assert broken(lambda gods: gods[0].update(name=gods[1]["name"]))
