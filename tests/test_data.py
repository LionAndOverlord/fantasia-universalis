import pytest

import checks
import content
import names
from rng import Rng


@pytest.mark.parametrize("check", [checks.check_aspects, checks.check_spheres, checks.check_races])
def test_data_files(check):
    assert check()[0] == []


def test_a_wrong_name_price_or_sphere_is_caught(monkeypatch):
    data = content.load("aspects")
    for change in [{"name": {"en": "Life", "ru": "Жызнь"}}, {"name": {"en": "Live", "ru": "Жизнь"}},
                   {"sphere": "war"}, {"group": 2}, {"desc": {"en": "Growth."}}]:
        broken = {**data, "aspects": [{**data["aspects"][0], **change}, *data["aspects"][1:]]}
        monkeypatch.setattr(content, "load", lambda name, d=broken, load=content.load: d if name == "aspects" else load(name))
        assert checks.check_aspects()[0], change
        monkeypatch.undo()


def test_manual_pairs_override_the_table():
    c = content.compatibility()
    assert c["war", "peace"] == c["peace", "war"] == -60
    assert c["knowledge", "oblivion"] == -60
    assert c["fire", "water"] == -60 and c["fire", "wind"] == 30      # the same sphere, only one pair by hand


@pytest.mark.parametrize("latin, russian", [
    ("Akhuna", "Ахуна"), ("Eldan", "Эльдан"), ("Yarimia", "Яримия"), ("Zharoth", "Жарот"), ("Vaelaia", "Ваэлая"),
    ("Tilleredale", "Тиллередейл"), ("Byorgod", "Бёргод"), ("Lykor", "Ликор"), ("Orgai", "Оргай")])
def test_russian_spelling(latin, russian):
    assert names.cyrillic(latin) == russian


@pytest.mark.parametrize("name, whose", [
    ("Варун", "Варуна"), ("Мелика", "Мелики"), ("Ариша", "Ариши"), ("Галена", "Галены"), ("Карения", "Карении"), ("Велькудо", "Велькудо")])
def test_genitive(name, whose):
    assert names.genitive(name) == whose


def test_random_choices():
    rng = Rng(1, "test")
    assert {rng.integer(1, 3) for _ in range(200)} == {1, 2, 3}
    assert {rng.weighted({"a": 1, "b": 0, "c": 1}) for _ in range(200)} == {"a", "c"}
    assert [Rng(1, "x").random() for _ in range(2)] == [Rng(1, "x").random()] * 2
    assert Rng(1, "x").random() != Rng(1, "y").random()
