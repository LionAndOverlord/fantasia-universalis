"""Switch the running game's window between visible and minimized, and measure the speed of each phase.

    python tools/window_phases.py --years 2      (start it while the game is loading)
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import time
from collections import defaultdict

import game
from logcopy import open_shared
from paths import USERDIR

user32 = ctypes.windll.user32
SHOW, MINIMIZE = 4, 7           # show or minimize without taking the keyboard from the user


def window(pid):
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(h, _):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(h) and user32.GetWindowTextLengthW(h):
            found.append(h)
        return True

    user32.EnumWindows(each, 0)
    return found[0] if found else None


def rows():
    files = list((USERDIR / "logs").glob("gametimer*"))
    if not files:
        return []
    with open_shared(files[0]) as f:
        lines = [r.split("\t") for r in f.read().decode("utf-8", "replace").splitlines()[1:]]
    return [(r[0], float(r[2])) for r in lines if len(r) == 3 and r[1].strip() == "Day" and r[2].strip()]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--years", type=int, default=2)
    p.add_argument("--phases", type=int, default=4)
    a = p.parse_args()
    while not game.pids() or len(rows()) < 365:         # year 1 has one-off work
        time.sleep(1)
    pid = game.pids()[0]
    hwnd = window(pid)
    for n in range(a.phases):
        name = "minimized" if n % 2 else "visible"
        user32.ShowWindow(hwnd, MINIMIZE if n % 2 else SHOW)
        time.sleep(1)
        begin, front, polls = len(rows()), 0, 0
        while len(rows()) < begin + 365 * a.years and pid in game.pids():
            front += user32.GetForegroundWindow() == hwnd
            polls += 1
            time.sleep(0.5)
        part = [s for _, s in rows()[begin:begin + 365 * a.years]]
        print(f"{name}: {365 * sum(part) / max(1, len(part)):.1f} s per year from {rows()[begin][0]}, "
              f"in front {100 * front // max(1, polls)}% of the time", flush=True)
    user32.ShowWindow(hwnd, SHOW)
