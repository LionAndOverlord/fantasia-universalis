from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_folders_from_spec_10_1_exist():
    for name in ["data", "mod_src/common", "mod_src/sim", "mod_src/play", "tools", "worlds", "tests"]:
        assert (ROOT / name).is_dir(), name
