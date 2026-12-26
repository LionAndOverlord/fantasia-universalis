"""Checks of the rules of the simulation (PLAN.md, M3) against what a run left: its log and its saves."""
import re
from collections import Counter, defaultdict
from statistics import median

import accept
import content
import eventlog
import lives
import mapdata
import peoples
import simscript
from paths import RESULTS
from worldread import World

QUICK, TRIAL = "quick", "trial"            # names of runs in .run/results; a finished world is world_<seed>
KINDS = {"plague", "pandemic", "famine", "eruption", "cataclysm", "doom"}


def year_of(file):
    return int(re.search(r"_(\d+)_\d\d_\d\d\.eu5$", file.name)[1])


def saves(name):
    return sorted((RESULTS / name).glob("*.eu5"), key=year_of)


def ends(name):
    """The first and the last save."""
    files = saves(name)
    if not files:
        raise SystemExit(f"no saves in the run {name}")
    return World(files[0]), World(files[-1])


def millions(world):
    return sum(p.get("size", 0) for p in world.pops.values()) / 1000


def people_by_region(world):
    """{region: thousands in owned locations}"""
    land, out = mapdata.locations(), Counter()
    for loc in (loc for locs in world.owned().values() for loc in locs):
        out[land[world.keys[int(loc) - 1]]["region"]] += sum(p.get("size", 0) for p in world.location_pops(loc))
    return out


def check_events(name, types):
    """The events happened, and the save shows what they should have changed."""
    events, bad = eventlog.of_run(name)
    errors = [f"unreadable line: {b}" for b in bad[:3]]
    count = Counter(e.type for e in events)
    errors += [f"no {t} events" for t in types if not count[t]]
    first, last = ends(name)
    of = {t: [e for e in events if e.type == t] for t in types}
    facts = [f"{t} {count[t]}" for t in types]
    if "EXPAND" in types:
        land = sum(map(len, last.owned().values()))
        grew = len({e.who for e in of["EXPAND"]})
        errors += [f"only {grew} countries settled new land"] if grew < 100 else []
        errors += [f"{land} locations are owned"] if land < 1.2 * 600 else []
        facts.append(f"{grew} countries settled land, {land} locations owned in {last.date}")
    if "COLLAPSE" in types:
        born = Counter(e.whom for e in events if e.type == "SPAWN" and e.details.split()[0] == "collapse")
        fell = {e.who for e in of["COLLAPSE"]}
        errors += [] if fell & set(born) else ["no country was born in a collapse"]
        small, large = collapse_rates(name, events)
        errors += [f"large countries collapse in {large:.0%} of cases, small ones in {small:.0%}"] if large <= small else []
        facts.append(f"{large:.0%} of the larger half collapsed, {small:.0%} of the smaller")
        facts.append(f"{sum(born.values())} countries born in collapses")
    if "END" in types:
        found = lives.countries(lives.until(events, [int(x) for x in last.date.split(".")][:3]))
        now = set(lives.living(found).values())
        real = {last.tags[c]: lives.number(last.countries[c]) for c in last.owned() if last.countries[c].get("country_type") == "Real"}
        lost = sorted(tag for tag, n in real.items() if n is not None and n not in now)
        errors += [f"{len(lost)} countries of the save have no life in the log: {lost[:5]}"] if lost else []
        gone = sorted(now - set(real.values()))
        errors += [f"{len(gone)} countries live only in the log: {[found[n]['tag'] for n in gone[:5]]}"] if len(gone) > 0.005 * len(real) else []
        fresh = sum(n is None for n in real.values())
        errors += [f"{fresh} of {len(real)} countries have no number"] if fresh > 0.05 * len(real) else []
        facts.append(f"{fresh} countries of the last year without a number")
        facts.append(f"births {dict(Counter(v['why'] for v in found.values()))}")
        facts.append(f"ends {dict(Counter(v['how'] for v in found.values() if 'ended' in v))}")
    if "DISASTER" in types:
        kinds = {e.details for e in of["DISASTER"]}
        errors += [f"never happened: {k}" for k in sorted(KINDS - kinds)]
        before, after = millions(first), millions(last)
        errors += [f"people fell from {before:.1f} to {after:.1f} million"] if after < 0.5 * before else []
        facts.append(f"{before:.1f} to {after:.1f} million people")
    if "GOD_REL" in types or "MIRACLE" in types:
        a, b = pools(first), pools(last)
        errors += [] if any(b) and a != b else ["the pools of the gods do not change"]
        facts.append(f"power of the gods {min(b, default=0):.0f} to {max(b, default=0):.0f}")
    if "GOD_REL" in types:
        errors += check_grudges((first, last), events, facts)
    if "SCHISM" in types or "HERESY" in types:
        errors += check_reserve(last, facts)
    return errors, ", ".join(facts)


def collapse_rates(name, events):
    """Of the countries in the middle save, the parts of the smaller and of the larger half that collapsed later."""
    files = saves(name)
    world = World(files[(len(files) - 1) // 2])
    fell = {e.who for e in events if e.type == "COLLAPSE" and e.date > tuple(map(int, world.date.split(".")))}
    own = sorted(world.owned().items(), key=lambda x: len(x[1]))
    hit = [world.tags.get(c) in fell for c, _ in own]
    half = len(hit) // 2
    return sum(hit[:half]) / max(half, 1), sum(hit[half:]) / max(len(hit) - half, 1)


def deposit_output(world):
    """({rank of a deposit: its output for each worker, 1 is an ordinary place}, number of goods seen).

    The save has the output of a province, so only provinces with one place of that good count."""
    made, alone = {}, defaultdict(list)
    for part in re.split(r"\n(?=\t*\d+=\{\n)", world.save.raw("provinces")):
        key, found = re.match(r"\t*(\d+)=", part), re.search(r"last_month_produced=\{([^}]*)\}", part)
        if key and found:
            made[key[1]] = {g: float(v) for g, v in re.findall(r"(\w+)=([\d.]+)", found[1])}
    for part in re.split(r"\n(?=\t*\d+=\{\n)", world.save.raw("locations")):
        good, province = re.search(r"raw_material=(\w+)", part), re.search(r"\bprovince=(\d+)", part)
        if good and province:
            workers, rank = re.search(r"employed_in_rgo=([\d.]+)", part), re.search(r"\bfu_deposit_(\d)", part)
            alone[province[1], good[1]].append((float(workers[1]) if workers else 0, int(rank[1]) if rank else None))
    each = defaultdict(lambda: defaultdict(list))
    for (province, good), found in alone.items():
        if len(found) == 1 and found[0][0] > 0.05 and made.get(province, {}).get(good):
            each[good][found[0][1]].append(made[province][good] / found[0][0])
    more, goods = defaultdict(list), set()
    for good, ranks in each.items():
        if len(ranks[None]) >= 5:                                       # enough ordinary places to compare with
            for rank in [r for r in ranks if r is not None]:
                more[rank] += [v / median(ranks[None]) for v in ranks[rank]]
                goods.add(good)
    return {rank: median(v) for rank, v in more.items()}, len(goods)


def pools(world):
    """The power of each god, from the global map of the save, which keeps numbers times 100,000."""
    text = world.save.raw("variables") if "variables" in world.save.sections else ""
    m = re.search(r"\bfu_power\b(.*?)(?=\bflag=|\bname=|\Z)", text, re.S)
    return [int(x) / 100000 for x in re.findall(r"type=value\s+identity=(-?\d+)", m[1])] if m else []


def minds(world):
    """{(god, other): {"opinion", "nature", "strife", "grudge"}}, what each god thinks of each other. Older saves have only the opinion."""
    import export
    out = defaultdict(dict)
    for m in world.save["variables"].get("map_data", []):
        found = re.fullmatch(r"fu_(opinion|nature|strife|grudge)_(\d+)", str(m["name"]))
        for x in m["list"] if found else []:
            out[f"god_{found[2]}", export.bare(x["key"]["object"])][found[1]] = export.fixed(x["value"].get("identity", 0))
    return dict(out)


def grown(grudge, dead, rates):
    """A grudge after a battle."""
    limit = rates["grudge_limit"]
    return min(limit, grudge + dead / 1000 * rates["grudge_per_thousand"] * (1 - grudge / limit))


def recounted(start, events, first, last, rates):
    """Grudges at the date `last` from those at the date `first` and the GRUDGE lines between; each January they fade."""
    now, year = dict(start), first[0]
    for e in sorted((e for e in events if first <= e.date < last), key=lambda e: e.date):
        while year < e.year:
            now, year = {k: v * rates["grudge_kept"] for k, v in now.items()}, year + 1
        now[e.who, e.whom] = grown(now.get((e.who, e.whom), 0), float(e.details), rates)
    return {k: v * rates["grudge_kept"] ** (last[0] - year) for k, v in now.items()}


def check_grudges(ends_of_run, events, facts):
    """What the gods hold against each other is what the battles of the log give, and the opinion is the sum of its parts."""
    events, rates = [e for e in events if e.type == "GRUDGE"], simscript.rates()
    worlds = [(w, minds(w)) for w in ends_of_run]
    (a, _), (b, now) = worlds
    if not all("grudge" in v for v in now.values()):
        return ["the last save has no grudges"]
    sums = [k for k, v in now.items() if abs(max(-100, min(100, v["nature"] + v["strife"] - v["grudge"])) - v["opinion"]) > 0.01]
    dates = [tuple(int(n) for n in str(w.date).split(".")) for w in (a, b)]
    began = {k: v.get("grudge", 0) for k, v in worlds[0][1].items()}
    wanted = recounted(began, events, *dates, rates)
    # A save is made before or after the pulse of its January, so one year of forgetting more or less is right as well.
    off = [k for k, v in now.items() if abs(v["grudge"] - wanted.get(k, 0)) > 1 + 0.05 * wanted.get(k, 0)]
    seen = [v["opinion"] for v in now.values()]
    worst = sorted(now, key=lambda k: -now[k]["grudge"])[:3]
    facts.append(f"{len(events)} battles gave a grudge; relations of {len(seen)}: mean {sum(seen) / len(seen):.0f}, "
                 f"{sum(x <= -40 for x in seen)} at -40 or lower, {sum(x <= -99 for x in seen)} at -100; greatest grudges "
                 + ", ".join(f"{x} at {y} {now[x, y]['grudge']:.0f}" for x, y in worst))
    return ([f"{len(sums)} opinions are not the sum of their parts: {sums[:3]}"] if sums else []) + (
        [f"{len(off)} grudges differ from the log: {[(k, round(now[k]['grudge'], 1), round(wanted.get(k, 0), 1)) for k in off[:4]]}"] if off else [])


def check_reserve(world, facts):
    """Dormant faiths woke up and have followers; at least half of them sleep on."""
    seed = 1
    import simworld
    made = simworld.load(seed)[0]
    asleep = [f["id"] for f in made["faiths"] if f["kind"] != "active"]
    people = accept.measure(world).faiths
    awake = [f for f in asleep if people.get(f, 0) > 0]
    facts.append(f"{len(awake)} of {len(asleep)} dormant faiths have followers")
    return ([] if awake else ["no dormant faith has followers"]) + (
        [f"{len(awake)} of {len(asleep)} dormant faiths are awake, more than half"] if len(awake) > len(asleep) / 2 else [])


def check_outcasts(name):
    """Five republics of necromancers came to be, the undead are there, two are left; vampires live."""
    events, _ = eventlog.of_run(name)
    made = [e for e in events if e.type == "CONVERT" and e.whom == "faith_apostate"]
    world = ends(name)[1]
    f = accept.measure(world)
    errors = [f"{len(made)} republics appeared"] if len(made) < 5 else []
    errors += [f"{f.necromancers} republics are left"] if f.necromancers < 2 else []
    kinds = {world.countries[c]["government"]["type"] for c in world.owned()
             if world.religions.get(world.countries[c].get("primary_religion")) == "fu_faith_apostate"}
    errors += [f"governments of necromancers: {sorted(kinds)}"] if kinds - {"republic"} else []
    errors += [f"no people of the race {r}" for r in ["undead", "vampire"] if f.races.get(r, 0) < 1]
    return errors, (f"{len(made)} republics appeared, {f.necromancers} left in {world.date}, "
                    f"undead {f.races.get('undead', 0):.1f} thousand, vampires {f.races.get('vampire', 0):.1f} thousand")


def check_tech(name):
    """The advances known at the end, continued from the pace of the second half of the run; nothing of later ages."""
    facts = [accept.measure(World(f)) for f in saves(name)]
    if len(facts) < 3:
        return [f"{name}: the pace needs at least three saves"], name
    vanilla, reachable = content.load("start_advances")["median"], len(simscript.open_advances("monarchy"))
    middle, last = facts[(len(facts) - 1) // 2], facts[-1]
    pace = (last.tech - middle.tech) / (last.year - middle.year)
    end = simscript.calendar()[1]
    expected = last.tech if last.year >= end else min(reachable, last.tech + pace * (end - last.year))
    errors = [f"later ages: {last.late_tech[:5]}"] if last.late_tech else []
    if not 0.9 * vanilla <= expected <= 1.1 * vanilla:
        errors.append(f"{expected:.1f} advances in {end}, a vanilla country starts with {vanilla}")
    when = f", all of them in about {last.year + (reachable - last.tech) / pace:.0f}" if pace > 0 else ""
    return errors, (f"median {middle.tech:g} in {middle.year}, {last.tech:g} in {last.year}, about {expected:.0f} in {end} "
                    f"(vanilla {vanilla}){when}")


def seconds_per_year(name):
    """From the times at which the saves were written."""
    files = saves(name)
    return (files[-1].stat().st_mtime - files[0].stat().st_mtime) / max(year_of(files[-1]) - year_of(files[0]), 1)


def project(y0, v0, y1, v1, year=None):
    """Steady growth from (y0, v0) to (y1, v1), continued to the end of the history."""
    year = simscript.calendar()[1] if year is None else year
    return v1 * (v1 / v0) ** ((year - y1) / (y1 - y0)) if v0 > 0 and v1 > 0 else 0.0


def strangers(world):
    """Shares of the people whose race, and whose faith, is not that of their country. Another people of its race is no
    stranger here."""
    total, race, faith = 1e-9, 0, 0
    for c, locs in world.owned().items():
        v = world.countries[c]
        for loc in locs:
            for p in world.location_pops(loc):
                n = p.get("size", 0)
                total += n
                race += n * (world.races[p["culture"]] != world.races.get(v.get("primary_culture")))
                faith += n * (p["religion"] != v.get("primary_religion"))
    return race / total, faith / total


def turnover(before, after):
    """Of the locations with an owner in both saves, the share that has another one, per 25 years."""
    a, b = ({loc: c for c, locs in w.owned().items() for loc in locs} for w in (before, after))
    both = a.keys() & b.keys()
    years = int(after.date.split(".")[0]) - int(before.date.split(".")[0])
    return 25 * sum(a[k] != b[k] for k in both) / max(len(both), 1) / max(years, 1)


# Measures that may be out of the limits early in the history: they are judged by where they are heading.
LATER = {"necromancer republics", "people, millions", "technology, median advances", "empty land, %"}


def check_trend(name):
    """A run of about a century: what must hold already holds, and people and land grow fast enough for the end."""
    files = saves(name)
    if len(files) < 2:
        return [f"{name}: a trend needs at least two saves"], name
    worlds = [World(files[0]), World(files[(len(files) - 1) // 2]), World(files[-1])]
    first, middle, last = map(accept.measure, worlds)
    land = [sum(map(len, w.owned().values())) for w in worlds]
    errors = [accept.describe(*row) for row in accept.limits(last) if row[0] not in LATER and not accept.within(*row[1:])]
    low = next(row[2] for row in accept.limits(last) if row[0] == "people, millions")
    people = project(middle.year, middle.people, last.year, last.people)
    if people < low:
        errors.append(f"people grow too slowly: {middle.people:.1f} million in {middle.year}, {last.people:.1f} in {last.year}")
    if land[-1] <= land[0]:
        errors.append("countries do not take new land")
    pace, (start, end) = seconds_per_year(name), simscript.calendar()
    facts = [f"year {last.year}", f"{pace:.1f} s a year, {pace * (end - start) / 3600:.1f} h for the whole history",
             f"countries {first.countries} to {last.countries}", f"locations {land[0]} to {land[-1]}",
             f"people {first.people:.1f} to {last.people:.1f} million", f"advances {last.tech:g}",
             f"non-monarchies {100 * last.non_monarchies:.0f}%", f"living faiths {len(accept.living_faiths(last))}",
             "land with a new owner in 25 years {:.1%}, then {:.1%}".format(*map(turnover, worlds, worlds[1:])),
             "people of another race than their country {:.1%} to {:.1%}, of another faith {:.1%} to {:.1%}".format(
                 *(x for pair in zip(strangers(worlds[0]), strangers(worlds[-1])) for x in pair)),
             "events a year: " + ", ".join(f"{k} {n / max(last.year - first.year, 1):.1f}"
                                           for k, n in sorted(Counter(e.type for e in eventlog.of_run(name)[0]).items()))]
    return errors, ", ".join(facts)


def check_world(name):
    """SPEC 9.5 for a finished world."""
    f = accept.measure(ends(name)[1])
    errors = [f"the last save is of the year {f.year}"] if f.year < simscript.calendar()[1] else []
    return errors + accept.failures(f), "\n   ".join([f"year {f.year}", *(accept.describe(*row) for row in accept.limits(f))])


def assimilation(before, after):
    """How fast people take the people of their country, inside a race and between races: (rows, years).

    Only places that kept their owner, and the owner its people. What such a minority lost in its share of the place is what
    went over; people who move away or in are in it too, so the number is rough."""
    years = int(after.date.split(".")[0]) - int(before.date.split(".")[0])

    def mix(world):
        out = {}
        for i, loc in world.locations.items():
            owner = world.countries.get(loc.get("owner"))
            if owner and "primary_culture" in owner:
                people = Counter()
                for p in world.location_pops(i):
                    people[world.cultures[p["culture"]]] += p.get("size", 0)
                out[i] = (loc["owner"], world.cultures[owner["primary_culture"]], people)
        return out

    then, now, left = mix(before), mix(after), defaultdict(lambda: [0, 0])
    for i in then.keys() & now.keys():
        (owner, main, old), (owner_now, main_now, new) = then[i], now[i]
        if (owner, main) != (owner_now, main_now) or not old or not new:
            continue
        for culture, size in old.items():
            if culture != main and size >= 0.1:
                kind = "inside a race" if peoples.race_of(culture) == peoples.race_of(main) else "between races"
                left[kind][0] += size
                left[kind][1] += min(size * 3, new[culture] * sum(old.values()) / sum(new.values()))
    return {k: (a, 1 - (b / a) ** (1 / years) if a else 0) for k, (a, b) in left.items()}, years


def check_assimilation(name):
    """People change inside a race several times faster than between races (PLAN 5.7b)."""
    files = saves(name)
    if len(files) < 2:
        raise SystemExit(f"{name}: two saves are needed")
    rows, years = assimilation(World(files[-2]), World(files[-1]))
    inside, between = (rows.get(k, (0, 0)) for k in ("inside a race", "between races"))
    text = (f"in {years} years: inside a race {inside[0] / 1000:.2f} million of another people, {inside[1]:.2%} of them a year; "
            f"between races {between[0] / 1000:.2f} million, {between[1]:.2%} a year")
    return [] if inside[1] > 2 * max(between[1], 0) else ["inside a race it is not clearly faster than between races"], text


def check_views(name):
    """Peoples of one race are on different terms (PLAN 5.7b)."""
    world = World(saves(name)[-1])
    alive = {world.cultures[p["culture"]].removeprefix("fu_") for p in world.pops.values()}
    kinds, own = Counter(), Counter()
    for one, others in world.views().items():
        for other, view in others.items():
            if one in alive and other in alive:
                kinds[view] += 1
                own[view] += peoples.race_of(one) == peoples.race_of(other)
    strange = [f"{a} and {b} are kindred of two races" for a, v in world.views().items() for b, x in v.items()
               if x == "kindred" and peoples.race_of(a) != peoples.race_of(b)]
    return ([] if sum(own.values()) and len(own) > 1 else ["the peoples of a race think nothing of each other"]) + strange[:3], (
        f"{len(alive)} peoples; views of others {dict(kinds.most_common())}, of them inside a race {dict(own.most_common())}")
