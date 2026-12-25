"""M0 checks. Each command reads what a run left in .run/results and exits with 0 on success.

    python tools/probe.py log | date | save | faith | storage | strip | timing [--full]

Runs are made with tools/segment.py; the needed one is named in RUNS.
"""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict

import probe_world
from logcopy import read_copied
from paths import RESULTS
from worldread import World

RUNS = {"main": "run25", "strip": "strip", "flood": "flood", "full": "full"}
FULL_YEARS = 1336


class Report:
    def __init__(self):
        self.ok = True

    def check(self, good, text):
        print("ok  " if good else "FAIL", text)
        self.ok &= bool(good)

    def info(self, text):
        print("    ", text)


def folder(run):
    path = RESULTS / RUNS[run]
    if not (path / "summary.json").exists():
        raise SystemExit(f"no results in {path}; run tools/segment.py {RUNS[run]} first")
    return path


def events(run):
    """[[date, type, who, whom, where, details]] from the copied log."""
    text = read_copied(folder(run) / "log")
    return [m[1].split("|") for m in re.finditer(r"\.txt:\d+: FU\|([^\r\n]*)", text)]


def worlds(run):
    def year(f):
        return int(re.search(r"_(\d+)_\d\d_\d\d\.eu5$", f.name)[1])
    return {year(f): f for f in sorted(folder(run).glob("*.eu5"), key=year)}


def cmd_log(r, a):
    found = events("main")
    r.check(found, f"{len(found)} FU| lines in the copied debug.log")
    r.check(any(e[1] == "SPAWN" for e in found), "the line written at game start is there")


def cmd_date(r, a):
    start = next((e for e in events("main") if e[1] == "SPAWN"), None)
    r.check(start and start[0] == "1 January, 1", f"the game opens on: {start and start[0]}")
    first = World(next(iter(worlds("main").values())))
    late = re.findall(r"\b(\w*(?:date|change))=(13\d\d)\.\d+\.\d+", first.save.text)
    late = [x for x in late if x[0] != "end_date"]
    r.check(not late, f"no dates left over from 1337 in the first save (found {len(late)})")


def cmd_save(r, a):
    year, path = list(worlds("main").items())[-1]
    w = World(path)
    owned = w.owned()
    named = sum(1 for c in owned if c in w.countries)
    people = sum(p.get("size", 0) for p in w.pops.values())
    r.info(f"save of year {year}, date {w.date}, {path.stat().st_size / 1e6:.0f} MB")
    r.check(len(owned) > 10 and named == len(owned), f"{len(owned)} countries that own land, all found by id")
    r.check(sum(map(len, owned.values())) >= len(owned), f"{sum(map(len, owned.values()))} owned locations")
    r.check(people > 1000, f"population {people / 1000:.2f} million in {len(w.pops)} groups")
    c = next(w.countries[i] for i in owned if "government" in w.countries[i])
    for key in ["capital", "primary_culture", "primary_religion", "government", "currency_data", "dynasties"]:
        r.check(key in c, f"a country has '{key}'")
    for key in ["character_db", "dynasty_manager", "building_manager", "diplomacy_manager", "war_manager"]:
        r.check(key in w.save.sections, f"the save has '{key}'")


def labs(run="main"):
    """{lab: {year: {(race, faith): thousands}}} for each lab's starting location."""
    home = {c["lab"]: c for c in probe_world.world() if c["lab"]}
    out = defaultdict(dict)
    for year, path in worlds(run).items():
        w = World(path)
        loc_of = {w.countries[w.by_tag[c["tag"]]]["game_start_capital"]: lab for lab, c in home.items()}
        for loc, lab in loc_of.items():
            out[lab][year] = {(c.removeprefix("fu_"), f.removeprefix("fu_faith_")): v
                              for (c, f), v in w.mix([loc]).items()}
    return out


def share(mix, race):
    return sum(v for (c, _), v in mix.items() if c == race) / max(sum(mix.values()), 1e-9)


def cmd_faith(r, a):
    data = labs()
    for lab in ["LOCKED", "OPEN", "FIXED_PERCENT", "FIXED_FLAT", "DORMANT"]:
        for year, mix in data[lab].items():
            r.info(f"{lab:14} year {year:3}: " + ", ".join(
                f"{c}/{f} {v:.1f}" for (c, f), v in sorted(mix.items()) if v >= 0.05))
    last = {lab: d[4] for lab, d in data.items()}
    r.check(share(last["OPEN"], "elf") < 0.05, "control: under an open faith the elves assimilate")
    r.info(f"culture_locked alone keeps the elves: {'yes' if share(last['LOCKED'], 'elf') > 0.2 else 'NO'}")
    for lab in ["FIXED_PERCENT", "FIXED_FLAT"]:
        good = share(last[lab], "elf") > 0.2 and share(last[lab], "dwarf") > 0.2
        r.info(f"{lab}: races kept: {'yes' if good else 'NO'}")
    kept = [lab for lab in ["LOCKED", "FIXED_PERCENT", "FIXED_FLAT"]
            if share(last[lab], "elf") > 0.2 and share(last[lab], "dwarf") > 0.2]
    r.check(kept, f"race stays put with: {', '.join(kept) or 'nothing'}")
    r.check(any(sum(v for (c, f), v in last[lab].items() if c == "dwarf" and f == "open")
                < 0.5 * sum(v for (c, _), v in last[lab].items() if c == "dwarf") for lab in kept),
            "faith still changes while race stays")
    d = data["DORMANT"]
    size = {y: sum(v for (_, f), v in mix.items() if f == "dormant") for y, mix in d.items()}
    r.check(size[2] == 0 and size[3] > 0, "the dormant faith is empty before and populated after it is enabled")
    r.check(size[4] > size[3], f"it gains followers by itself: {size[3]:.1f} -> {size[4]:.1f} thousand")


def cmd_storage(r, a):
    seen = {(e[2], e[3]) for e in events("main") if e[1] == "PROBE"}
    yes = {True: "yes", False: "NO"}
    r.info(f"variable on a god: {yes[('god_variable', 'kept') in seen]}")
    r.info(f"variable on a religion: {yes[('religion_variable', 'kept') in seen]}")
    r.check(("god_map", "updated") in seen, "fallback: a global map keyed by god can be read and updated")
    for cur in ["religious_influence", "purity"]:
        r.check((cur, "reaches_100") in seen and (cur, "exceeds_100") not in seen, f"{cur} grows to 100 and stops")
    r.check(("purity", "falls_to_0") in seen and ("purity", "below_0") not in seen, "purity stops at 0")


def yearly(path):
    """{year: seconds} from the game's own timer."""
    out = defaultdict(float)
    for f in path.glob("gametimer*.tsv"):
        with open(f, encoding="utf-8") as fh:
            for row in csv.reader(fh, delimiter="\t"):
                if len(row) >= 3 and row[1].strip() == "Day":
                    out[int(row[0].split("_")[0])] += float(row[2])
    return dict(out)


def cmd_timing(r, a):
    run = "full" if a.full else "main"
    path = folder(run)
    s = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    years = yearly(path)
    wall = s["total_s"] - s["load_s"]
    r.info(f"{s['name']}: {s['state']}, load {s['load_s']} s, running {wall} s, peak memory {s['peak_private_mb']} MB")
    for y in range(min(years), max(years) + 1, 25):
        block = [years[i] for i in range(y, y + 25) if i in years]
        r.info(f"years {y}-{y + len(block) - 1}: {sum(block):.0f} s, {sum(block) / len(block):.1f} s per year")
    r.check(s["log_gaps"] == 0, f"log copied without gaps, {s['log_bytes'] / 1e6:.1f} MB")
    if a.full:
        r.check(max(years) >= FULL_YEARS, f"last year reached: {max(years)}")
    else:
        r.check(len(years) >= 25, f"{len(years)} years measured")
        r.info(f"projected 1-1337: {wall / len(years) * FULL_YEARS / 3600:.1f} hours")


def cmd_strip(r, a):
    w = World(list(worlds("strip").values())[-1])
    s = json.loads((folder("strip") / "summary.json").read_text(encoding="utf-8"))
    r.check(s["state"] == "exited", f"the run ended by itself: {s['state']}")
    foreign = [n for n in [*w.cultures.values(), *w.religions.values()] if not n.startswith("fu_")]
    r.check(not foreign, f"no vanilla cultures or religions are left (found {len(foreign)})")
    ours = {c["tag"] for c in probe_world.world()} | {"DUMMY", "PIR", "MER"}
    extra = [t for i, t in w.tags.items() if t not in ours]
    r.info(f"countries: {len(w.tags)}, not ours: {len(extra)} {extra[:8]}")
    r.check(len(w.owned()) > 10, f"{len(w.owned())} countries own land on {w.date}")


def cmd_speed(r, a):
    """Seconds per game year for the same world, seed and years under different options."""
    base = None
    for path in sorted(RESULTS.glob("speed_*")):
        if not (path / "summary.json").exists():
            continue
        s = json.loads((path / "summary.json").read_text(encoding="utf-8"))
        years = yearly(path)
        block = [years[y] for y in range(2, 7) if y in years]       # year 1 has one-off work
        if s["state"] != "exited" or len(block) < 5:
            r.check(False, f"{path.name}: {s['state']}, {len(block)} full years")
            continue
        mean = sum(block) / len(block)
        base = base or mean
        r.info(f"{path.name}: {mean:.2f} s per year ({min(block):.1f}-{max(block):.1f}), "
               f"{100 * (mean / base - 1):+.0f}% time, load {s['load_s']} s")
    r.check(base is not None, "speed runs found")
    phases = RESULTS / "window_phases.txt"              # output of tools/window_phases.py for the runs win_*
    r.check(phases.exists(), "runs with graphics, by option and window state")
    for line in phases.read_text(encoding="utf-8").splitlines() if phases.exists() else []:
        if line.startswith(("==", "visible", "minimized")):
            r.info(line)


COMMANDS = {n[4:]: f for n, f in globals().items() if n.startswith("cmd_")}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=COMMANDS)
    p.add_argument("--full", action="store_true")
    a = p.parse_args(argv)
    r = Report()
    COMMANDS[a.command](r, a)
    print("OK" if r.ok else "FAILED")
    return 0 if r.ok else 1


if __name__ == "__main__":
    sys.exit(main())
