"""One hands-off run from start to end: launch, copy the log, guard memory, collect the results.

    python tools/segment.py NAME --mods fu_probe --months 300 --saves "2|26"

Everything goes to .run/results/NAME: saves, log copy, the game's own timer, summary.json.
"""
import argparse
import json
import shutil
import time
from pathlib import Path

import build
import game
import logcopy
import watch_run
from paths import RESULTS, USERDIR

LOGS, SAVES = USERDIR / "logs", USERDIR / "save games"


def run(name, mods, months, saves="", load=None, interval=60.0, limit_s=6 * 3600, options=(), priority="BelowNormal",
        settings=(), graphics=False):
    out = RESULTS / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    watch_run.close_reporters()
    for f in LOGS.glob("*.log"):            # leftovers of our own earlier runs
        f.unlink()
    for f in list(LOGS.glob("gametimer*")) + (list(SAVES.glob("scheduled_save*")) if not load else []):
        f.unlink()
    extra = ["-timed_handsoff", months]
    if saves:
        extra += ["-handsoff_save_at_dates", saves]
    if load:                                # a save file; its name goes to the game without the suffix
        load = Path(load)
        SAVES.mkdir(exist_ok=True)
        if load.parent.resolve() != SAVES.resolve():
            shutil.copy2(load, SAVES)
        extra += ["-loadsavehandsoff", load.stem]
    extra += options
    game.prepare_userdir(mods, settings)
    t0 = time.time()
    pid = game.launch(["-debug_mode", "-force_text_save", "-nosounds", "-skip",
                       *([] if graphics else ["-nographics"]),
                       "-userdir", USERDIR, *([] if load else ["-handsoff"]), *extra])
    game.set_priority(pid, priority)
    copier = logcopy.LogCopier(LOGS, out / "log")
    memory, started, polls = [], None, []
    while True:
        state = watch_run.watch(min(interval, 20), pid=pid)
        memory.append(game.private_mb(pid))
        if started is None and list(LOGS.glob("gametimer*")):
            started = time.time()
        if not polls or time.time() - polls[-1][0] >= interval or state != "running":
            polls.append((time.time(), *copier.poll()))
        if state != "running":
            break
        if time.time() - t0 > limit_s:
            game.stop(pid)
            state = "stopped: time limit"
            break
    if watch_run.close_reporters() or not load and state == "exited" and started is None and not list(LOGS.glob("gametimer*")):
        state = "crashed"                       # the game can be gone before its crash window is seen
    end = time.time() + 30
    while game.alive(pid) and state != "running" and time.time() < end:
        time.sleep(1)
    summary = dict(name=name, mods=mods, months=months, state=state, load_s=round((started or time.time()) - t0),
                   total_s=round(time.time() - t0), peak_private_mb=max(memory), log_bytes=sum(p[1] for p in polls),
                   log_gaps=copier.state["gaps"])
    for f in LOGS.glob("*.log"):
        try:
            (shutil.copy2 if game.alive(pid) else shutil.move)(f, out / f.name)     # game.log can reach gigabytes
        except PermissionError:                 # still held by the crash reporter; the copy is already made
            pass
    for f in LOGS.glob("gametimer*"):
        shutil.copy2(f, out)
    for f in SAVES.glob("scheduled_save*") if SAVES.exists() else []:
        if f.stat().st_mtime > t0:
            shutil.move(f, out / f.name)        # saves are large; keep one copy
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("--mods", nargs="*", default=[])
    p.add_argument("--months", type=int, required=True)
    p.add_argument("--saves", default="")
    p.add_argument("--load")
    p.add_argument("--interval", type=float, default=60)
    p.add_argument("--limit", type=float, default=6, help="stop after this many hours")
    p.add_argument("--option", action="append", default=[], help='one more game option, as --option="-seed 7"')
    p.add_argument("--priority", default="BelowNormal", choices=["BelowNormal", "Normal", "AboveNormal", "High"])
    p.add_argument("--setting", action="append", default=[], help="Group.name=value, for this run only")
    p.add_argument("--graphics", action="store_true", help="draw the game")
    p.add_argument("--old-build", action="store_true", help="run although the sources are newer than the build")
    a = p.parse_args()
    changed = {} if a.old_build else {m: found for m in a.mods if (found := build.newer_sources(m))}
    if changed:
        raise SystemExit("\n".join(f"{m} is older than {', '.join(files[:5])}: build it again (validate.py setup {m})"
                                   for m, files in changed.items()))
    print(json.dumps(run(a.name, a.mods, a.months, a.saves, a.load, a.interval, a.limit * 3600,
                         " ".join(a.option).split(), a.priority, a.setting, a.graphics)))
