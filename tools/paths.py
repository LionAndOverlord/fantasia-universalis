"""Folders used by every tool."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD_DIR = ROOT.parent                      # .../Europa Universalis V/mod
MOD_SRC = ROOT / "mod_src"
RUN_DIR = ROOT / ".run"                    # git-ignored
USERDIR = RUN_DIR / "userdir"              # the game's user folder for our runs only
RESULTS = RUN_DIR / "results"              # what probe runs left behind

STEAM_EXE = Path(r"C:\Program Files (x86)\Steam\steam.exe")
APP_ID = "3450310"
GAME_ROOT = STEAM_EXE.parent / "steamapps/common/Europa Universalis V"
GAME_DIR = GAME_ROOT / "game"
