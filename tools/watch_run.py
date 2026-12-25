"""Wait until the running game exits, crashes, prints a pattern, or time runs out.

    python tools/watch_run.py --seconds 50 --until "FU|"
"""
import argparse
import subprocess
import time

import game
from logcopy import open_shared
from paths import USERDIR

MIN_HEADROOM_MB = 5000      # below this other programs may start to crash

LOGS = USERDIR / "logs"
SAVES = USERDIR / "save games"


def crash_reporter(pids):
    """True when one of the given processes has crashed; other games use the same reporter program."""
    out = subprocess.run(["tasklist", "/fi", "imagename eq CrashReporter.exe", "/fo", "csv", "/nh"],
                         capture_output=True, text=True, errors="replace").stdout
    if "crashreporter" not in out.lower():
        return False
    parents = subprocess.run(["powershell", "-NoProfile", "-c",
                              "(Get-CimInstance Win32_Process -Filter \"Name='CrashReporter.exe'\").ParentProcessId"],
                             capture_output=True, text=True, errors="replace").stdout.split()
    return any(str(p) in parents for p in pids)


def close_reporters():
    """Close the crash windows of our own runs: they keep the logs locked. Those of other games stay open."""
    out = subprocess.run(["powershell", "-NoProfile", "-c", "Get-CimInstance Win32_Process -Filter \"Name='CrashReporter.exe'\""
                          " | ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }"],
                         capture_output=True, text=True, errors="replace").stdout
    mine = [line.split("|", 1)[0] for line in out.splitlines() if str(USERDIR).lower() in line.lower()]
    for pid in mine:
        subprocess.run(["taskkill", "/pid", pid, "/f"], capture_output=True)
    return len(mine)


def read(path):
    """Read without blocking the game's log rotation."""
    with open_shared(path) as f:
        return f.read()


def found(pattern):
    for name in ["debug.log", "debug.1.log"]:
        if (LOGS / name).exists() and pattern.encode() in read(LOGS / name):
            return name
    return None


def watch(seconds, until=None, pid=None):
    """Watch one run. Only the process with the given id is ever stopped."""
    end = time.time() + seconds
    while True:
        mine = [pid] if pid else game.pids()
        if crash_reporter(mine):
            return "crashed"
        if not set(mine) & set(game.pids()):
            return "exited"
        if pid and game.headroom_mb() < MIN_HEADROOM_MB:
            game.stop(pid)
            return "stopped by the memory guard"
        if until and (hit := found(until)):
            return f"found in {hit}"
        if time.time() >= end:
            return "running"
        time.sleep(3)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seconds", type=float, default=50)
    p.add_argument("--until")
    a = p.parse_args()
    state = watch(a.seconds, a.until)
    print(time.strftime("%H:%M:%S"), state, "| free MB (physical, commit):", game.free_memory_mb(),
          "headroom:", game.headroom_mb())
    for pid in game.pids():
        print("pid", pid, "in memory", game.memory_mb(pid), "MB, private", game.private_mb(pid), "MB")
    for f in sorted(SAVES.glob("*")) if SAVES.exists() else []:
        print("save", f.name, f.stat().st_size)
    log = LOGS / "debug.log"
    if log.exists():
        print(*[ascii(line[:200].decode("utf-8", "replace")) for line in read(log).splitlines()[-3:]], sep="\n")
