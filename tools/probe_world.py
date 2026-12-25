"""Generate the M0 probe world: about 600 one-location countries of 12 races.

Everything is fixed, not random, so that two builds are identical. The first countries are
"labs": each answers one question from SPEC 11, M0.
"""
import re
from collections import Counter

from paths import GAME_DIR

COUNTRIES = 600
RACES = ["orc", "human", "goblin", "dwarf", "halfling", "elf", "kobold", "troll", "ogre",
         "werebeast", "fairy", "vampire"]
GODS = ["fu_god_war", "fu_god_peace"]

# lab name -> (race, faith, [(type, size in thousands, race, faith)])
LABS = {
    # Q3. Foreign races under a locked faith must stay; the same under an open faith is the control.
    "LOCKED": ("orc", "fu_faith_locked", [("peasants", 10, "orc", "fu_faith_locked"),
                                          ("peasants", 10, "elf", "fu_faith_locked"),
                                          ("peasants", 10, "dwarf", "fu_faith_open")]),
    "OPEN": ("orc", "fu_faith_open", [("peasants", 10, "orc", "fu_faith_open"),
                                      ("peasants", 10, "elf", "fu_faith_open"),
                                      ("peasants", 10, "dwarf", "fu_faith_locked")]),
    # Q3, fallback. Assimilation is switched off by a modifier of the faith itself.
    "FIXED_PERCENT": ("orc", "fu_faith_fixed", [("peasants", 10, "orc", "fu_faith_fixed"),
                                                ("peasants", 10, "elf", "fu_faith_fixed"),
                                                ("peasants", 10, "dwarf", "fu_faith_open")]),
    "FIXED_FLAT": ("orc", "fu_faith_flat", [("peasants", 10, "orc", "fu_faith_flat"),
                                            ("peasants", 10, "elf", "fu_faith_flat"),
                                            ("peasants", 10, "dwarf", "fu_faith_open")]),
    # Q4. The dormant faith is enabled in year 2.
    "DORMANT": ("orc", "fu_faith_locked", [("peasants", 20, "orc", "fu_faith_locked")]),
    # Q6. Both built-in currencies.
    "INFLUENCE": ("orc", "fu_faith_influence", [("peasants", 20, "orc", "fu_faith_influence")]),
    "PURITY": ("orc", "fu_faith_purity", [("peasants", 20, "orc", "fu_faith_purity")]),
}


def strip_comments(text):
    return re.sub(r"#[^\n]*", "", text)


def read(rel):
    return strip_comments((GAME_DIR / rel).read_text(encoding="utf-8-sig"))


def geography():
    """[(location, region, area)] for every land location that can be owned, in file order."""
    default_map = read("in_game/map_data/default.map")
    banned = set()
    for key in ["sea_zones", "lakes", "impassable_mountains", "non_ownable"]:
        m = re.search(key + r"\s*=\s*\{([^}]*)\}", default_map)
        banned.update(m[1].split() if m else [])
    places = set(re.findall(r"^(\w+)\s*=", read("in_game/map_data/location_templates.txt"), re.M))
    out, stack = [], []
    for name, close, word in re.findall(r"(\w+)\s*=\s*\{|(\})|(\w+)", read("in_game/map_data/definitions.txt")):
        if name:
            stack.append(name)
        elif close:
            stack.pop()
        elif word in places and word not in banned:         # other words are flags
            out.append((word, stack[2], stack[3]))
    return out


def tags(n):
    used = set()
    for f in (GAME_DIR / "in_game/setup/countries").glob("*.txt"):
        used.update(re.findall(r"^\s*([A-Z][A-Z0-9]{2})\s*=", f.read_text(encoding="utf-8-sig"), re.M))
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    digits = "0123456789"
    free = (a + d + b for a in letters for d in digits for b in letters)
    out = []
    while len(out) < n:
        t = next(free)
        if t not in used:
            out.append(t)
    return out


def world(n=COUNTRIES):
    """[{tag, location, region, race, faith, pops, lab}]"""
    land = geography()
    step = len(land) / n
    spots = [land[int(i * step)] for i in range(n)]
    order = {r: i for i, r in enumerate(dict.fromkeys(r for _, r, _ in spots))}
    areas = {}
    for _, region, area in land:
        areas.setdefault(region, {})[area] = None
    labs = list(LABS.items())
    out = []
    for i, (tag, (loc, region, _)) in enumerate(zip(tags(n), spots)):
        # Q9. Even regions hold one shared race, odd regions a mix of the other eleven.
        race = RACES[0] if order[region] % 2 == 0 else RACES[1 + i % 11]
        faith = "fu_faith_locked"
        lab = None
        pops = [("nobles", 0.1), ("clergy", 0.2), ("burghers", 0.4), ("peasants", 20)]
        pops = [(t, s, race, faith) for t, s in pops]
        if i < len(labs):
            lab, (race, faith, lab_pops) = labs[i]
            pops = [("nobles", 0.1, race, faith), ("clergy", 0.2, race, faith),
                    ("burghers", 0.4, race, faith), *lab_pops]
        out.append(dict(tag=tag, location=loc, region=region, race=race, faith=faith, pops=pops,
                        lab=lab, areas=list(areas[region]), shared=order[region] % 2 == 0))
    return out


# Q9. Neighbouring countries: in two regions all share a race, in two every neighbour differs.
DENSE = {"france_region": True, "italy_region": True, "iberia_region": False, "north_german_region": False}
DENSE_SIZE = 150


def dense_world():
    """600 countries that border each other, so that wars, alliances and unions can happen."""
    land = geography()
    spots = []
    for region in DENSE:
        spots += [(loc, r) for loc, r, _ in land if r == region][:DENSE_SIZE]
    areas = [a for a in dict.fromkeys(a for _, r, a in land if r in DENSE)]
    out = []
    for i, (tag, (loc, region)) in enumerate(zip(tags(len(spots)), spots)):
        shared = DENSE[region]
        race = RACES[0] if shared else RACES[1 + i % 11]
        pops = [(t, s, race, "fu_faith_fixed") for t, s in
                [("nobles", 0.3), ("clergy", 0.3), ("burghers", 0.6), ("soldiers", 0.3), ("peasants", 20)]]
        out.append(dict(tag=tag, location=loc, region=region, race=race, faith="fu_faith_fixed", pops=pops,
                        lab=None, areas=areas, shared=shared))
    return out


def lab_tags(n=COUNTRIES):
    return {c["lab"]: c["tag"] for c in world(n) if c["lab"]}


GOVERNMENT = """starting_technology_level = 0
government = {
	type = monarchy
	heir_selection = cognatic_primogeniture
	centralization_vs_decentralization = 40
	traditionalist_vs_innovative = -50
	spiritualist_vs_humanist = -40
	aristocracy_vs_plutocracy = -60
	serfdom_vs_free_subjects = 0
	mercantilism_vs_free_trade = 0
	belligerent_vs_conciliatory = 0
	quality_vs_quantity = 0
	offensive_vs_defensive = 0
	land_vs_naval = 0
	capital_economy_vs_traditional_economy = 80
	individualism_vs_communalism = 40
	outward_vs_inward = 0
	parliament = { parliament_type = assembly }
	laws = {
		marriage_law = polygyny
		heir_religion_law = heir_same_religion
	}
}
"""


def rgb(i):
    return f"rgb {{ {40 + i * 53 % 200} {40 + i * 97 % 200} {40 + i * 151 % 200} }}"


def generate(w=None, setup="fu_probe"):
    """{path in the mod: text}"""
    w = w or world()
    lab = {c["lab"]: c for c in w if c["lab"]}
    f = {}
    f["in_game/common/languages/fu_languages.txt"] = "".join(
        f"fu_{r}_language = {{\n\tcolor = {rgb(i)}\n"
        f"\tmale_names = {{ {r.title()}ak {r.title()}on {r.title()}ur }}\n"
        f"\tfemale_names = {{ {r.title()}a {r.title()}ia {r.title()}ena }}\n"
        f"\tdynasty_names = {{ {r.title()}id {r.title()}or {r.title()}an }}\n\tlowborn = {{ }}\n}}\n"
        for i, r in enumerate(RACES))
    f["in_game/common/culture_groups/fu_culture_groups.txt"] = "".join(f"fu_{r}_group = {{ }}\n" for r in RACES)
    f["in_game/common/cultures/fu_cultures.txt"] = "".join(
        f"fu_{r} = {{\n\tlanguage = fu_{r}_language\n\tcolor = {rgb(i)}\n\ttags = {{ european_gfx }}\n"
        + ("\tcountry_modifier = { global_pop_assimilation_speed = 0.2 global_pop_conversion_speed = 0.2 }\n"
           "\tlocation_modifier = { local_population_growth = 0.01 }\n" if r == "orc" else "")
        + f"\tculture_groups = {{ fu_{r}_group }}\n}}\n" for i, r in enumerate(RACES))
    f["in_game/common/religion_groups/fu_religion_groups.txt"] = f"fu_faiths = {{\n\tcolor = {rgb(3)}\n}}\n"
    faiths = {
        "fu_faith_locked": "culture_locked = yes",
        "fu_faith_open": "",
        "fu_faith_fixed": "definition_modifier = { global_pop_assimilation_speed_modifier = -10 }",
        "fu_faith_flat": "definition_modifier = { global_pop_assimilation_speed = -10 }",
        "fu_faith_dormant": "culture_locked = yes\n\tenable = 9999.1.1",
        "fu_faith_influence": "culture_locked = yes\n\thas_religious_influence = yes",
        "fu_faith_purity": "culture_locked = yes\n\thas_purity = yes",
    }
    f["in_game/common/religions/fu_religions.txt"] = "".join(
        f"{k} = {{\n\tcolor = {rgb(i + 5)}\n\tgroup = fu_faiths\n\tlanguage = fu_orc_language\n\t{v}\n"
        "\ttags = { abrahamic_gfx }\n}\n" for i, (k, v) in enumerate(faiths.items()))
    f["in_game/common/gods/fu_gods.txt"] = "".join(
        f"{g} = {{\n\ticon = god_folk_red\n\treligion = {{ religion = fu_faith_locked name_key = {g} }}\n"
        "\tcountry_modifier = { global_max_literacy = 5 }\n}\n" for g in GODS)
    f["in_game/setup/countries/fu_countries.txt"] = "".join(
        f"{c['tag']} = {{\n\tcolor = {rgb(i)}\n\tcolor2 = {rgb(i + 1)}\n"
        f"\tculture_definition = fu_{c['race']}\n\treligion_definition = {c['faith']}\n}}\n"
        for i, c in enumerate(w))

    base = f"main_menu/setup/{setup}/"
    f["main_menu/setup/templates/fu_start.txt"] = GOVERNMENT
    f[base + "06_pops.txt"] = "locations = {\n" + "".join(
        f"{c['location']} = {{\n" + "".join(
            f"\tdefine_pop = {{ type = {t} size = {s} culture = fu_{r} religion = {fa} }}\n"
            for t, s, r, fa in c["pops"]) + "}\n" for c in w) + "}\n"
    f[base + "10_countries.txt"] = "current_age = age_1_traditions\ncountries = {\n\tcountries = {\n" + "".join(
        f"\t{c['tag']} = {{\n\t\town_control_core = {{ {c['location']} }}\n\t\tcapital = {c['location']}\n"
        f"\t\tinclude = \"fu_start\"\n\t\tgovernment = {{ ruler = random }}\n"
        f"\t\tdiscovered_areas = {{ {' '.join(c['areas'])} }}\n"
        f"\t\tcourt_language = fu_{c['race']}_language\n\t}}\n" for c in w) + "\t}\n}\n"
    f[base + "03_markets.txt"] = "market_manager = {\n" + "".join(
        f"\tadd_market = {c['location']}\n" for c in w[::20]) + "}\n"
    f["main_menu/localization/english/fu_probe_l_english.yml"] = "l_english:\n" + "".join(
        [f' fu_{r}: "{r.title()}"\n fu_{r}_language: "{r.title()}"\n fu_{r}_group: "{r.title()}"\n' for r in RACES]
        + [f' {k}: "{k}"\n' for k in [*faiths, "fu_faiths", *GODS]]
        + [f' {c["tag"]}: "{c["lab"] or c["race"]} {c["tag"]}"\n {c["tag"]}_ADJ: "{c["tag"]}"\n' for c in w])

    # Dates of laws and the like are counted from this define, not from the bookmark.
    f["loading_screen/common/defines/fu_defines.txt"] = 'NGame = {\n\tSTART_DATE = "1.1.1"\n}\n'
    f["main_menu/common/bookmarks/00_bookmarks.txt"] = (
        "# Same name as the vanilla file, so it replaces the 1337 bookmark.\n"
        "fu_bookmark_probe = {\n\tstart_date = 1.1.1\n\tend_date = 1337.4.1\n"
        f"\tsetup_folder = \"setup/{setup}\"\n}}\n")
    if not lab:
        return f

    L = {k: c["tag"] for k, c in lab.items()}
    loc = {k: c["location"] for k, c in lab.items()}
    f["in_game/common/on_action/fu_probe_on_action.txt"] = f"""on_game_start = {{ on_actions = {{ fu_probe_on_start }} }}
yearly_country_pulse = {{ on_actions = {{ fu_probe_yearly }} }}

fu_probe_on_start = {{
	effect = {{
		debug_log = "FU|[GetDateString]|SPAWN|start|||"
		god:{GODS[0]} = {{ set_variable = {{ name = fu_power value = 100 }} }}
		god:{GODS[1]} = {{ set_variable = {{ name = fu_power value = 7 }} }}
		add_to_global_variable_map = {{ name = fu_power_map key = god:{GODS[0]} value = 55 }}
		religion:fu_faith_locked = {{ set_variable = {{ name = fu_faith_var value = 5 }} }}
		if = {{
			limit = {{ religion:fu_faith_dormant = {{ is_religion_enabled = yes }} }}
			debug_log = "FU|[GetDateString]|PROBE|dormant|enabled_at_start||"
		}}
		else = {{ debug_log = "FU|[GetDateString]|PROBE|dormant|disabled_at_start||" }}
	}}
}}

fu_probe_yearly = {{
	trigger = {{ OR = {{ {" ".join(f"this = c:{t}" for t in L.values())} }} }}
	effect = {{
		if = {{
			limit = {{ this = c:{L['LOCKED']} }}
			debug_log = "FU|[GetDateString]|PROBE|year|||"
			god:{GODS[0]} = {{
				change_variable = {{ name = fu_power add = 1 }}
				if = {{
					limit = {{ var:fu_power >= 101 }}
					debug_log = "FU|[GetDateString]|PROBE|god_variable|kept||[THIS.GetVariable('fu_power').GetValue]"
				}}
			}}
			# Q5, fallback. Add 1 to the entry of one god and write it back.
			set_local_variable = {{ name = fu_new value = "global_variable_map(fu_power_map|god:{GODS[0]})" }}
			change_local_variable = {{ name = fu_new add = 1 }}
			remove_from_global_variable_map = {{ name = fu_power_map key = god:{GODS[0]} }}
			add_to_global_variable_map = {{ name = fu_power_map key = god:{GODS[0]} value = local_var:fu_new }}
			if = {{
				limit = {{ "global_variable_map(fu_power_map|god:{GODS[0]})" >= 56 }}
				debug_log = "FU|[GetDateString]|PROBE|god_map|updated||"
			}}
			religion:fu_faith_locked = {{
				change_variable = {{ name = fu_faith_var add = 1 }}
				if = {{ limit = {{ var:fu_faith_var >= 6 }} debug_log = "FU|[GetDateString]|PROBE|religion_variable|kept||" }}
			}}
		}}
		if = {{
			limit = {{ this = c:{L['DORMANT']} religion:fu_faith_dormant = {{ is_religion_enabled = no }} current_year >= 2 }}
			religion:fu_faith_dormant = {{ enable_religion = yes }}
			if = {{
				limit = {{ religion:fu_faith_dormant = {{ is_religion_enabled = yes }} }}
				debug_log = "FU|[GetDateString]|SCHISM|fu_faith_dormant|enabled||"
			}}
			location:{loc['DORMANT']} = {{
				every_pop = {{ limit = {{ pop_type = pop_type:peasants }} split_pop = {{ fraction = 0.5 religion = religion:fu_faith_dormant }} }}
			}}
			change_religion = religion:fu_faith_dormant
			debug_log = "FU|[GetDateString]|CONVERT|DORMANT|fu_faith_dormant||"
		}}
		if = {{
			limit = {{ this = c:{L['INFLUENCE']} }}
			add_religious_influence = 1000
			debug_log = "FU|[GetDateString]|PROBE|religious_influence|after_adding_1000||"
			if = {{ limit = {{ religious_influence >= 99 }} debug_log = "FU|[GetDateString]|PROBE|religious_influence|reaches_100||" }}
			if = {{ limit = {{ religious_influence > 101 }} debug_log = "FU|[GetDateString]|PROBE|religious_influence|exceeds_100||" }}
		}}
		if = {{
			limit = {{ this = c:{L['PURITY']} }}
			add_purity = 1000
			if = {{ limit = {{ purity >= 99 }} debug_log = "FU|[GetDateString]|PROBE|purity|reaches_100||" }}
			if = {{ limit = {{ purity > 101 }} debug_log = "FU|[GetDateString]|PROBE|purity|exceeds_100||" }}
			add_purity = -1000
			if = {{ limit = {{ purity <= 1 }} debug_log = "FU|[GetDateString]|PROBE|purity|falls_to_0||" }}
			if = {{ limit = {{ purity < 0 }} debug_log = "FU|[GetDateString]|PROBE|purity|below_0||" }}
		}}
	}}
}}
"""
    return f


def generate_dense():
    return generate(dense_world())


def generate_flood():
    """Write numbered lines quickly, to see how the game cuts debug.log (Q7)."""
    line = "FU|[GetDateString]|FLOOD|[GetGlobalVariable('fu_seq').GetValue|0]|" + "x" * 60 + "||"
    return {"in_game/common/on_action/fu_flood_on_action.txt": f"""on_game_start = {{ on_actions = {{ fu_flood_start }} }}
monthly_country_pulse = {{ on_actions = {{ fu_flood_monthly }} }}
fu_flood_start = {{ effect = {{ set_global_variable = {{ name = fu_seq value = 0 }} }} }}
fu_flood_monthly = {{
	effect = {{
		while = {{
			count = 10
			change_global_variable = {{ name = fu_seq add = 1 }}
			debug_log = "{line}"
		}}
	}}
}}
"""}


def generate_strip():
    """What a world without vanilla countries, cultures and religions still needs."""
    default = (GAME_DIR / "in_game/setup/countries/_default.txt").read_text(encoding="utf-8-sig")
    templates = (GAME_DIR / "in_game/map_data/location_templates.txt").read_text(encoding="utf-8-sig")
    templates = re.sub(r"religion = \w+", "religion = fu_faith_locked", templates)
    templates = re.sub(r"culture = \w+", "culture = fu_orc", templates)
    return {
        "in_game/setup/countries/_default.txt": default,        # pirates, mercenaries, dummy
        "in_game/map_data/location_templates.txt": templates,
    }


if __name__ == "__main__":
    w = world()
    print(len(w), "countries;", Counter(c["race"] for c in w).most_common(3), lab_tags())
