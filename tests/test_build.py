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


def test_the_tools_of_a_build_are_known_without_loading_them():
    """tools/facts.py is imported only while fu_play is made, so a list of what is loaded does not have it."""
    play, sim = build.tools_of("fu_play"), build.tools_of("fu_sim")
    assert {"build", "vanilla", "facts", "export", "naming", "worldnames", "goods", "races"} <= play
    assert {"build", "vanilla", "simscript", "years", "goods", "races"} <= sim and not {"playworld", "facts", "chronicle"} & sim
    assert not {"segment", "game", "watch_run", "long_run", "validate"} & (play | sim)
    assert "simworld" not in build.tools_of("fu_dense")
