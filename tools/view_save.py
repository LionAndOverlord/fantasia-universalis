"""Open a save in the game with graphics, to look at a world or play on.

    python tools/view_save.py .run/results/full/<save>.eu5 --mods fu_probe

The game opens a copy, in our own user folder. The original save is not changed.
"""
import argparse
import shutil
from pathlib import Path

import game
from paths import USERDIR

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("save")
    p.add_argument("--mods", nargs="*", default=[])
    p.add_argument("--name", default="fu_view")
    p.add_argument("--language", default="l_russian")
    a = p.parse_args()
    if game.pids():
        raise SystemExit("eu5.exe is already running; close it first")
    saves = USERDIR / "save games"
    saves.mkdir(parents=True, exist_ok=True)
    shutil.copy2(Path(a.save), saves / f"{a.name}.eu5")
    game.prepare_userdir(a.mods, [f'System.language="{a.language}"'])
    print("pid", game.launch(["-debug_mode", "-userdir", USERDIR, "-loadsave", a.name]))
