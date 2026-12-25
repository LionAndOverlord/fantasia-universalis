"""Start one hands-off run and return at once.

    python tools/run_game.py --mods fu_probe -- -timed_handsoff 3
"""
import argparse

import game
from paths import USERDIR

BASE = ["-debug_mode", "-handsoff", "-force_text_save", "-nosounds", "-nographics", "-skip", "-userdir", USERDIR]


def start(mods, extra=()):
    game.prepare_userdir(mods)
    pid = game.launch([*BASE, *extra])
    game.set_priority(pid)
    return pid


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mods", nargs="*", default=[])
    p.add_argument("extra", nargs="*")
    a = p.parse_args()
    print(start(a.mods, a.extra))
