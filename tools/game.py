"""Start the game through Steam in hands-off mode, in its own user folder.

The game has built-in options for unattended runs (found in eu5.exe):
  -handsoff                 run without a player
  -timed_handsoff N         stop after N months
  -handsoff_save_at_dates   "25|50|75"
  -loadsavehandsoff NAME    continue from a save
  -force_text_save          write saves as text
  -userdir PATH             separate settings, saves and logs
"""
import ctypes
import shutil
import subprocess
import time

from paths import APP_ID, STEAM_EXE, USERDIR


def pids():
    out = subprocess.run(["tasklist", "/fi", "imagename eq eu5.exe", "/fo", "csv", "/nh"],
                         capture_output=True, text=True, errors="replace").stdout
    return [int(line.split('","')[1]) for line in out.splitlines() if line.lower().startswith('"eu5.exe"')]


def launch(args, timeout=90):
    """Start the game and return its process id."""
    if pids():
        raise SystemExit("eu5.exe is already running; close it first")
    (USERDIR / "mod").mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(STEAM_EXE), "-applaunch", APP_ID, *map(str, args)])
    end = time.time() + timeout
    while time.time() < end:
        found = pids()
        if found:
            return found[0]
        time.sleep(1)
    raise SystemExit("the game did not start; Steam may be waiting for a click or a sign-in")


def alive(pid):
    return pid in pids()


def stop(pid):
    """Close only the process that we started."""
    subprocess.run(["taskkill", "/pid", str(pid), "/f"], capture_output=True)


def memory_mb(pid):
    out = subprocess.run(["tasklist", "/fi", f"pid eq {pid}", "/fo", "csv", "/nh"],
                         capture_output=True, text=True, errors="replace").stdout
    digits = "".join(c for c in out.strip().split('","')[-1] if c.isdigit()) if '","' in out else "0"
    return int(digits or 0) // 1024


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (n, ctypes.c_ulonglong) for n in ["total", "free", "commit_total", "commit_free", "vt", "vf", "ve"]]


def free_memory_mb():
    """(free physical memory, memory the system can still promise to programs)"""
    m = _MemoryStatus()
    m.size = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.free >> 20, m.commit_free >> 20


def headroom_mb():
    """Memory that can still be promised, counting how far Windows may grow the page file.

    A system-managed page file grows up to 3 x RAM or 1/8 of the disk, whichever is smaller.
    12 GB of the disk is left alone: with 20, another program that filled 13 GB for a few minutes ended two runs.
    """
    m = _MemoryStatus()
    m.size = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    disk = shutil.disk_usage("C:\\")
    page_file = m.commit_total - m.total
    growth = min(3 * m.total, disk.total // 8) - page_file
    growth = max(0, min(growth, disk.free - (12 << 30)))
    return (m.commit_free + growth) >> 20


def set_priority(pid, level="BelowNormal"):
    """BelowNormal lets the user's own programs go first."""
    subprocess.run(["powershell", "-NoProfile", "-c",
                    f"(Get-Process -Id {pid}).PriorityClass = '{level}'"], capture_output=True)


def prepare_userdir(mods, extra_settings=()):
    """Write settings and a playset with only the given mod folders.

    extra_settings: "Group.name=value" for this run only.
    """
    import json
    from paths import MOD_DIR
    USERDIR.mkdir(parents=True, exist_ok=True)
    settings = {
        "Game": {"skip_welcome_new_game": True, "first_time_playing": False,
                 "num_game_times_opened": 3, "autosave": "never"},
        "Interface": {"skip_agenda": True, "warning_wrong_playset": False},
        "System": {"language": "l_english"},
        "Graphics": {"maximize_tick_speed": True},      # 8% faster in M0
    }
    for item in extra_settings:
        name, value = item.split("=")
        group, key = name.split(".")
        settings.setdefault(group, {})[key] = json.loads(value)
    (USERDIR / "pdx_settings.json").write_text(json.dumps(settings, indent="\t"), encoding="utf-8")
    playset = {"name": "fu", "isActive": True, "isAutomaticallySorted": False, "DLC": [],
               "orderedListMods": [{"path": (MOD_DIR / m).as_posix() + "/", "isEnabled": True} for m in mods]}
    (USERDIR / "playsets.json").write_text(
        json.dumps({"file_version": "1.0.0", "playsets": [playset]}, indent="\t"), encoding="utf-8")


def private_mb(pid):
    """Memory promised to the game; this is what counts against the system limit."""
    out = subprocess.run(["powershell", "-NoProfile", "-c", f"(Get-Process -Id {pid}).PrivateMemorySize64"],
                         capture_output=True, text=True, errors="replace").stdout.strip()
    return int(out or 0) >> 20
