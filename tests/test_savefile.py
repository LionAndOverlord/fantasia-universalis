import pytest

from savefile import Multi, Save, many, parse

SAVE = '''SAV0300124e266000051c3200000000
metadata={
	date=2.1.1
	name="a } quoted { brace"
}
speed=5
population={
	database={
1={
type=peasants
size=10.5
}
2={
type=nobles
}
}
}
countries={ tags={ 0=DUMMY } }
'''


def test_sections_without_indentation(tmp_path):
    f = tmp_path / "a.eu5"
    f.write_text(SAVE, encoding="utf-8")
    s = Save(f)
    assert list(s.sections) == ["metadata", "speed", "population", "countries"]
    assert s["speed"] == 5
    assert s["metadata"]["name"] == "a } quoted { brace"
    assert s["population"]["database"][1] == {"type": "peasants", "size": 10.5}
    assert s["countries"]["tags"][0] == "DUMMY"


def test_lists_and_repeated_keys():
    d = parse("a={ 1 2 3 } b=x b=y c={ { q=1 } { q=2 } } e={ }")
    assert d["a"] == [1, 2, 3]
    assert isinstance(d["b"], Multi) and many(d["b"]) == ["x", "y"]
    assert d["c"] == [{"q": 1}, {"q": 2}]
    assert d["e"] == [] and many(d["c"]) == [d["c"]] and many(None) == []


def test_binary_save_is_refused(tmp_path):
    f = tmp_path / "b.eu5"
    f.write_bytes(b"SAV0100\x00\x01\x02 binary")
    with pytest.raises(ValueError):
        Save(f)
