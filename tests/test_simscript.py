"""The script of the simulation: every name it uses exists."""
import re

import pytest

import accept
import content
import simscript
import simworld
from paths import GAME_DIR, MOD_SRC

SIM = MOD_SRC / "sim"


@pytest.fixture(scope="module")
def made():
    return simscript.generate(simworld.load(1)[0])


@pytest.fixture(scope="module")
def script(made):
    """All script of ours: written by hand and generated."""
    by_hand = [f.read_text(encoding="utf-8") for f in sorted(SIM.rglob("*.txt"))]
    text = "\n".join(by_hand + [t for f, t in made.items() if "/fu_" in f and f.endswith(".txt")])
    return re.sub(r"#[^\n]*", "", text)


def test_numbers_are_defined_and_used(script):
    data = content.load("simulation")
    assert set(data["quick"]) <= set(data["rates"])
    for name in data["rates"]:
        assert len(re.findall(rf"\bfu_{name}\b", script)) >= 2, name


def test_effects_exist(script):
    defined = set(re.findall(r"^(fu_\w+) = \{", script, re.M))
    called = set(re.findall(r"^\s+(?:.*\{ )?(fu_\w+) = (?:yes|\{)", script, re.M))
    assert called and called <= defined, called - defined


def test_modifiers_exist(script, made):
    keys = set()
    for f in (GAME_DIR / "main_menu/common/modifier_type_definitions").glob("*.txt"):
        keys.update(re.findall(r"^(\w+)\s*=", f.read_text(encoding="utf-8-sig"), re.M))
    assert {m for effects in simscript.SPHERES.values() for m in effects} <= keys
    static = made["main_menu/common/static_modifiers/fu_miracles.txt"] + (
        SIM / "main_menu/common/static_modifiers/fu_sim.txt").read_text(encoding="utf-8")
    texts = made["main_menu/localization/english/fu_sim_l_english.yml"]
    for name in set(re.findall(r"\bmodifier = (fu_\w+)", script)) | set(re.findall(r"^(fu_\w+) = \{", static, re.M)):
        assert f"{name} = {{" in static and f"STATIC_MODIFIER_NAME_{name}:" in texts


def test_a_parameter_never_touches_a_bar(script):
    """The game reads "map|$key$" wrongly: the argument is lost."""
    assert not re.search(r"\$\||\|\$\w+\$[^|\"]*\)", re.sub(r'"FU\|[^"]*"', "", script))


def test_at_least_half_of_the_reserve_sleeps_on(made):
    world = simworld.load(1)[0]
    asleep = sum(f["kind"] != "active" for f in world["faiths"])
    limit = int(re.search(r"fu_awake_limit value = (\d+)", made["in_game/common/scripted_effects/fu_world.txt"])[1])
    assert limit + 1 <= asleep / 2                      # a schism wakes two faiths at once


def test_log_lines_follow_the_format(script):
    import eventlog
    lines = re.findall(r'debug_log = "FU\|([^"]*)"', script)
    assert len(lines) >= 13
    seen = set()
    for line in lines:
        flat = re.sub(r"\[[^\]]*\]", "x", line).replace("$tier$", "x").replace("$why$", "x")
        parts = flat.split("|")
        assert len(parts) == 6 and parts[1] in eventlog.TYPES, line
        assert "SCOPE" not in line and "ROOT" not in line and "|$" not in line     # the game loses these
        seen.add(parts[1])
    assert seen == set(eventlog.TYPES)


def test_only_advances_of_the_vanilla_start_are_open(made):
    text = made["in_game/common/advances/0_age_of_traditions.txt"]
    for name, body in re.findall(r"^(\w+) = \{(.*?)^\}", text, re.M | re.S):
        if accept.advances()[name] == "age_1_traditions":
            assert ("always = no" in body) != (name in simscript.open_advances()), name
