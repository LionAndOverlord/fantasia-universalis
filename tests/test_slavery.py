"""SPEC 4.6: what the gods think of slavery."""
import re

import pytest

import content
import simworld
import worldfiles
from paths import GAME_DIR


def view(**gods):
    """The first god is the head."""
    faith = {"gods": sorted(gods), "head": next(iter(gods))}
    return worldfiles.slavery(faith, {k: {"aspects": v} for k, v in gods.items()})


def test_the_head_of_the_pantheon_has_the_last_word():
    views = content.load("slavery")["views"]
    assert view(b=["justice", "dreams"], a=["war"]) == views["forbidden"]
    assert view(b=["war"], a=["justice"]) == views["captives"]
    assert view(b=["war"], a=["debt"]) == views["captives"] | views["own_people"]
    assert view(b=["dreams"], a=["names"]) == views["forbidden"]        # a head without a view leaves it to the others
    assert view(b=["dreams"]) == {}


def test_of_one_god_the_dearest_aspect_speaks():
    assert view(a=["debt", "love"]) == content.load("slavery")["views"]["forbidden"]


def test_only_the_world_in_play_knows_the_views():
    world = simworld.load(1)[0]
    religions = "in_game/common/religions/fu_religions.txt"
    history, play = worldfiles.faith_files(world)[religions], worldfiles.faith_files(world, slaves=True)[religions]
    assert "slave" not in history
    for word in ("slavery_blocked = yes", "any_pop_can_be_slave = yes", "auto_slave_raid_different_religion = yes"):
        assert word in play


@pytest.mark.skipif(not GAME_DIR.exists(), reason="needs the game")
def test_the_game_knows_the_modifiers():
    text = "\n".join(f.read_text(encoding="utf-8-sig")
                     for f in (GAME_DIR / "main_menu/common/modifier_type_definitions").glob("*.txt"))
    known = set(re.findall(r"^(\w+)\s*=\s*\{", text, re.M))
    assert {k for view in content.load("slavery")["views"].values() for k in view} <= known
