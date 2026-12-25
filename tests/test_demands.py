import pytest

import checks
import content

LIMIT = 200


def errors(demands):
    """Every aspect has one demand, in both languages, each in its own script and within the limit."""
    known = content.aspects()
    found = [f"{key}: no demand" for key in known if key not in demands]
    found += [f"{key}: unknown aspect" for key in demands if key not in known]
    for key, text in demands.items():
        found += checks.check_text(key, text)
        found += [f"{key}: unknown language '{lang}'" for lang in text or {} if lang not in content.LANGUAGES]
        found += [f"{key}: '{lang}' has {len(value)} characters" for lang, value in (text or {}).items()
                  if isinstance(value, str) and len(value) > LIMIT]
    return found


def test_every_aspect_has_a_demand():
    assert errors(content.load("demands")["demands"]) == []


@pytest.mark.parametrize("change", [
    {"war": None}, {"war": {"en": "Start a war."}}, {"war": {"en": "Start a war.", "ru": ""}},
    {"war": {"en": "Начни войну.", "ru": "Начни войну."}}, {"war": {"en": "Start a war.", "ru": "Start a war."}},
    {"war": {"en": "a" * (LIMIT + 1), "ru": "Начни войну."}}, {"war": {"en": "Start a war.", "ru": "а" * (LIMIT + 1)}},
    {"number_eight": {"en": "Start a war.", "ru": "Начни войну."}}])
def test_a_bad_demand_is_caught(change):
    assert errors({**content.load("demands")["demands"], **change})


def test_a_missing_demand_is_caught():
    demands = dict(content.load("demands")["demands"])
    del demands["war"]
    assert errors(demands) == ["war: no demand"]
