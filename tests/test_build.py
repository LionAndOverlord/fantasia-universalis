import os

import build
import years


def test_good_and_bad_years_are_only_in_history():
    calendar = years.generate()
    assert calendar.keys().isdisjoint(build.GENERATED["common"]())
    assert calendar.items() <= build.GENERATED["sim"]().items()


def test_a_build_older_than_its_sources_is_noticed(tmp_path):
    """A run of 30 years once tested rules that were not in the build."""
    marker = tmp_path / "fu_sim" / build.MARKER
    marker.parent.mkdir()
    marker.write_text("x", encoding="utf-8")
    assert build.newer_sources("fu_sim", tmp_path) == []
    os.utime(marker, (0, 0))
    changed = build.newer_sources("fu_sim", tmp_path)
    assert {"fu_lands.txt", "simulation.yaml", "simscript.py"} <= set(changed)
    assert build.newer_sources("fu_sim", tmp_path / "nothing") == []
