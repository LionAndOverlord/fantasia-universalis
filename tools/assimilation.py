"""Matched minorities in the M0 world, with the actual peoples and assimilation settings of M5.

    python tools/build.py fu_assimilation
    python tools/segment.py assim_m5 --mods fu_assimilation --months 73 --saves "2|3|5|7" --option=-seed --option=1
    python tools/assimilation.py assim_m5
"""
from statistics import median

import content
import peoples
import probe_world
import worldfiles
from blocks import block, join, modifiers


def generate():
    countries = probe_world.world(90)
    for i, c in enumerate(countries):
        faith = "fu_faith_fixed" if i % 3 == 2 else "fu_faith_open"
        # Equal minorities in the same location: same control, growth, faith, occupation and ruler.
        pops = [("nobles", 0.1, "orc_1", faith), ("clergy", 0.2, "orc_1", faith), ("burghers", 0.4, "orc_1", faith),
                ("peasants", 20, "orc_1", faith), ("peasants", 10, "orc_2", faith), ("peasants", 10, "elf_1", faith)]
        c.update(lab=None, race="orc", faith=faith, pops=pops)
    files = probe_world.generate(countries) | worldfiles.race_files()
    path = "in_game/setup/countries/fu_countries.txt"
    files[path] = files[path].replace("culture_definition = fu_orc\n", "culture_definition = fu_orc_1\n")
    files["loading_screen/common/defines/fu_defines.txt"] += peoples.defines()
    speed = content.load("peoples")["assimilation"]
    path = "in_game/common/religions/fu_religions.txt"
    for faith, rate in [("open", speed["faiths"]), ("fixed", speed["never"])]:
        key = f"fu_faith_{faith} = {{"
        before, rest = files[path].split(key, 1)
        _, after = rest.split("\n}", 1)
        files[path] = before + block(f"fu_faith_{faith}", "color = rgb { 90 130 180 }",
            "group = fu_faiths", "language = fu_orc_language", "tags = { abrahamic_gfx }",
            modifiers("definition_modifier", {"global_pop_assimilation_speed_modifier": rate})) + after
    files["in_game/common/scripted_effects/fu_mix.txt"] = peoples.assimilation("religion = religion:fu_faith_open")
    files["in_game/common/on_action/fu_mix.txt"] = join([
        "yearly_country_pulse = { on_actions = { fu_mix_year } }",
        "fu_mix_year = { effect = { fu_mix_peoples = yes } }"])
    return files


def shares(world):
    out = {}
    for owner, locs in world.owned().items():
        country = world.countries[owner]
        if world.cultures.get(country.get("primary_culture")) != "fu_orc_1":
            continue
        faith = world.religions[country["primary_religion"]]
        for loc in locs:
            pops = world.location_pops(loc)
            total = sum(p.get("size", 0) for p in pops)
            if total and all(world.religions[p["religion"]] == faith for p in pops):
                out[world.tags[owner], loc, faith] = tuple(
                    sum(p.get("size", 0) for p in pops if world.cultures[p["culture"]] == culture) / total
                    for culture in ("fu_orc_2", "fu_elf_1"))
    return out


def losses(first, last, faith):
    pairs = [k for k in first.keys() & last.keys() if k[2] == faith and min(first[k]) > 0]
    return len(pairs), [median(1 - last[k][i] / first[k][i] for k in pairs) for i in range(2)]


if __name__ == "__main__":
    import sys
    import history
    start, *later = history.saves(sys.argv[1])
    if not later:
        raise SystemExit("need an initial and a later save")
    first = shares(history.World(start))
    for path in later:
        last = shares(history.World(path))
        for faith in ("fu_faith_open", "fu_faith_fixed"):
            n, (inside, between) = losses(first, last, faith)
            print(f"year {history.year_of(path)}, {faith}, {n} pairs: median loss of share {inside:.2%} inside, {between:.2%} between")
