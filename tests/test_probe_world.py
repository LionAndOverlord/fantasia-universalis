import pytest

import build
import probe_world
from paths import GAME_DIR

pytestmark = pytest.mark.skipif(not GAME_DIR.exists(), reason="the game is not installed")


def test_world_is_complete_and_repeatable():
    w = probe_world.world()
    assert len(w) == probe_world.COUNTRIES
    assert len({c["tag"] for c in w}) == len({c["location"] for c in w}) == len(w)
    assert {c["lab"] for c in w} >= set(probe_world.LABS)
    assert {c["race"] for c in w} == set(probe_world.RACES)
    known = set(probe_world.re.findall(r"^(\w+)\s*=", probe_world.read("in_game/map_data/location_templates.txt"),
                                       probe_world.re.M))
    assert {c["location"] for c in w} <= known
    assert probe_world.generate() == probe_world.generate()


def test_bom_rule():
    assert build.needs_bom("in_game/common/cultures/a.txt")
    assert build.needs_bom("main_menu/setup/templates/a.txt")
    assert not build.needs_bom("main_menu/setup/fu_probe/06_pops.txt")
    assert not build.needs_bom(".metadata/metadata.json")
